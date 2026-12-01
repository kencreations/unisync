"""Bounded local PDF/image extraction; uploads are never executed or sent to AI."""
from io import BytesIO
from pathlib import Path
import hashlib
import logging
import os
logger = logging.getLogger(__name__)
MAX_BYTES = 10 * 1024 * 1024
MAX_PAGES = 5
MAX_PIXELS = 25_000_000
ALLOWED_EXTENSIONS = {'.pdf', '.png', '.jpg', '.jpeg'}
class ExtractionError(ValueError):
    """Structured extraction exception carrying human-readable message and API error code."""
    def __init__(self, message: str, code: str = 'EXTRACTION_ERROR'):
        super().__init__(message)
        self.message = message
        self.code = code

def run_local_ocr(image) -> tuple[str, list[str]]:
    """Execute local OCR using RapidOCR (ONNX) or pytesseract fallback.
    Returns (extracted_text, warnings)."""
    warnings = []
    text_result = ''
    
    # Strategy 1: RapidOCR (pure local ONNX runtime, no external binaries required)
    try:
        from rapidocr_onnxruntime import RapidOCR
        import numpy as np
        ocr_engine = RapidOCR()
        rgb_img = image.convert('RGB')
        img_array = np.array(rgb_img)
        res, _ = ocr_engine(img_array)
        if res:
            lines = [item[1] for item in res if item and len(item) > 1 and item[1]]
            text_result = '\n'.join(lines).strip()
            return text_result, warnings
    except Exception as exc:
        logger.warning("RapidOCR attempt failed: %s. Falling back to pytesseract if present.", exc)

    # Strategy 2: Tesseract OCR (if installed or TESSERACT_CMD configured)
    try:
        import pytesseract
        cmd = os.getenv('TESSERACT_CMD')
        if cmd:
            pytesseract.pytesseract.tesseract_cmd = cmd
        text_result = pytesseract.image_to_string(image.convert('RGB'), timeout=15).strip()
        if text_result:
            return text_result, warnings
    except Exception as exc:
        logger.info("Tesseract not available or failed: %s", exc)

    warnings.append('Local OCR engine could not recognize text from this image. You can enter or correct schedule rows manually.')
    return text_result, warnings

def extract(content: bytes, filename: str) -> dict:
    if not content:
        raise ExtractionError('The uploaded file is empty. Please select a valid document.', 'EMPTY_FILE')
    
    from flask import current_app, has_app_context
    maximum = current_app.config.get('UPLOAD_MAX_MB', 10) * 1024 * 1024 if has_app_context() else MAX_BYTES
    if len(content) > maximum:
        raise ExtractionError(f'File exceeds upload limit (maximum {maximum // (1024 * 1024)} MB).', 'FILE_TOO_LARGE')

    suffix = Path(filename or '').suffix.lower()
    if suffix not in ALLOWED_EXTENSIONS:
        raise ExtractionError(
            f'Unsupported file format "{suffix}". Supported formats are PDF, PNG , JPG, JPEG.',
            'UNSUPPORTED_FORMAT'
        )

    from PIL import Image, ImageOps, UnidentifiedImageError
    Image.MAX_IMAGE_PIXELS = MAX_PIXELS
    warnings = []
    texts = []
    ocr_used = False

    try:
        if suffix == '.pdf':
            if not content[:1024].lstrip().startswith(b'%PDF-'):
                raise ExtractionError('File content is not a PDF.', 'INVALID_PDF')
            import pymupdf
            try:
                document = pymupdf.open(stream=content, filetype='pdf')
            except Exception as exc:
                logger.error("PyMuPDF failed to parse stream: %s", exc)
                raise ExtractionError('PDF document could not be decoded. The file may be corrupted.', 'CORRUPTED_PDF') from exc

            with document:
                if document.needs_pass:
                    raise ExtractionError('This PDF is password-protected. Please upload an unprotected copy.', 'PASSWORD_PROTECTED')

                page_count = len(document)
                if page_count < 1:
                    raise ExtractionError('The PDF document contains no pages.', 'EMPTY_PDF')
                if page_count > MAX_PAGES:
                    raise ExtractionError(
                        f'PDF has {page_count} pages. UniSync schedule importer supports up to {MAX_PAGES} pages.',
                        'TOO_MANY_PAGES'
                    )

                page_tables = []
                for page_idx, page in enumerate(document):
                    # 0. Extract vector table structures if present
                    try:
                        found_tabs = page.find_tables()
                        if found_tabs and found_tabs.tables:
                            for t in found_tabs.tables:
                                extracted_tab = t.extract()
                                if extracted_tab:
                                    page_tables.append(extracted_tab)
                    except Exception as tab_err:
                        logger.debug("Table detection error: %s", tab_err)

                    # 1. Try embedded selectable text
                    page_text = page.get_text('text', sort=True)
                    
                    # 2. If no useful selectable text, render page and run local OCR
                    if len(page_text.strip()) < 20:
                        ocr_used = True
                        if page.rect.width * page.rect.height * 4 > MAX_PIXELS:
                            raise ExtractionError(f'PDF page {page_idx + 1} dimensions are too large to process safely.', 'DIMENSIONS_TOO_LARGE')
                        pix = page.get_pixmap(matrix=pymupdf.Matrix(2, 2), alpha=False)
                        with Image.open(BytesIO(pix.tobytes('png'))) as page_img:
                            ocr_text, ocr_warn = run_local_ocr(page_img)
                            warnings.extend(ocr_warn)
                            page_text = ocr_text

                    texts.append(page_text[:50000])

        else:
            # Image processing (PNG, JPG, JPEG, WEBP)
            try:
                with Image.open(BytesIO(content)) as image:
                    expected = {'.png': 'PNG', '.jpg': 'JPEG', '.jpeg': 'JPEG'}[suffix]
                    if image.format != expected:
                        raise ExtractionError('Image content does not match its extension.', 'INVALID_IMAGE')
                    image.load()
                    # Fix phone screenshot orientation from EXIF
                    try:
                        image = ImageOps.exif_transpose(image)
                    except Exception:
                        pass

                    if image.width * image.height > MAX_PIXELS:
                        raise ExtractionError('Image resolution is too high (exceeds 25 megapixels).', 'DIMENSIONS_TOO_LARGE')

                    ocr_used = True
                    ocr_text, ocr_warn = run_local_ocr(image)
                    warnings.extend(ocr_warn)
                    texts.append(ocr_text[:50000])

            except (UnidentifiedImageError, Image.DecompressionBombError, Image.DecompressionBombWarning) as exc:
                raise ExtractionError('The uploaded image is invalid, corrupted, or oversized.', 'INVALID_IMAGE') from exc
            except ExtractionError:
                raise
            except Exception as exc:
                logger.error("Image decoding failed: %s", exc)
                raise ExtractionError('Could not decode the image file. Ensure it is a valid PNG, JPG, or WEBP.', 'DECODE_ERROR') from exc

    except ExtractionError:
        raise
    except Exception as exc:
        logger.warning('Document decode failed (%s)', type(exc).__name__)
        raise ExtractionError('The document could not be decoded. Upload a clean export.', 'DECODE_ERROR') from exc
    return {'text': '\n'.join(texts)[:100000], 'tables': page_tables if suffix == '.pdf' else [],
            'fingerprint': hashlib.sha256(content).hexdigest(),
            'warnings': list(dict.fromkeys(warnings)), 'ocrUsed': ocr_used}
