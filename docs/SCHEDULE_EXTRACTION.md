# UniSync AI — Smart Schedule Extraction & OCR Pipeline

## 1. Overview & Extraction Philosophy

UniSync AI features an offline-capable, local document extraction pipeline for college class schedules, registration forms, enrollment certificates, and tabular timetable matrices.

### Core Architecture Rules:
1. **Zero External AI / Zero Cloud APIs:** Documents are never sent to external paid AI services or cloud recognition APIs. All processing runs locally on the host machine.
2. **Table- & Text-First Processing:** High-speed vector table extraction (`page.find_tables()`) and embedded selectable text extraction are attempted first using PyMuPDF. Optical Character Recognition (OCR) is invoked only when selectable text is missing or unreadable.
3. **Dual Parser Architecture:** Supports both list-based schedules (standard enrollment assessment forms) and two-dimensional timetable matrices (weekly schedule grids with half-hour intervals and multi-column day slots).
4. **Mandatory Editable Review:** Extracted rows are **never saved directly to the database**. All extracted subjects must be reviewed, verified, edited, or resolved by the student inside the redesigned review modal before committing.
5. **Atomic Commit:** Confirmed schedule rows and subject records commit inside a single atomic SQLite transaction. If any database constraint fails, all changes roll back completely.

---

## 2. Document Processing Pipeline

```mermaid
flowchart TD
    Upload([Student Uploads Document]) --> Validate{Size <= 10MB & Ext in PDF, PNG, JPG?}
    Validate -- No --> RejectErr[Throw ExtractionError HTTP 400]
    Validate -- Yes --> CheckType{Document Type}
    
    CheckType -- PDF --> PyMuPDFOpen[Open via PyMuPDF fitz.open]
    PyMuPDFOpen --> CheckPass{Password Protected?}
    CheckPass -- Yes --> ErrPass[Throw PASSWORD_PROTECTED]
    CheckPass -- No --> TableCheck[Extract Vector Tables via page.find_tables]
    TableCheck --> PageLoop[Iterate Pages max 5]
    PageLoop --> TryText[Extract Selectable Text page.get_text]
    TryText --> HasText{Text Length >= 20 chars?}
    HasText -- Yes --> CollectText[Append Page Text]
    HasText -- No --> RenderPix[Render Pixmap 2x resolution] --> RunOCR[Execute run_local_ocr] --> CollectText
    
    CheckType -- PNG / JPG / JPEG --> PILOpen[Decode Image via Pillow]
    PILOpen --> FixOrientation[Auto-orient via ImageOps.exif_transpose]
    FixOrientation --> RunImgOCR[Execute run_local_ocr] --> CollectText
    
    TableCheck --> MatrixCheck{Is Timetable Matrix?<br/>Tables with Day Columns & Time Slots}
    MatrixCheck -- Yes --> ParseMatrix[Call parse_timetable_matrix]
    MatrixCheck -- No --> ParseLines[Call schedule_import_service.line_parser]
    CollectText --> ParseLines
    
    ParseMatrix --> DetectIntervals[Process 30-min intervals & merge continuation -do-]
    DetectIntervals --> FlagUnresolved[Flag unresolved rows e.g. Sunday meeting]
    ParseLines --> NormalizeDays[Normalize Compound Days MWF, TTH]
    NormalizeDays --> NormalizeTimes[Normalize 12h/24h Time Ranges]
    
    FlagUnresolved --> SaveDraft[Save Draft in uploads table]
    NormalizeTimes --> SaveDraft
    SaveDraft --> OpenReviewModal([Open Redesigned Review Modal])
    
    OpenReviewModal --> SubjectTitles[Enter Course Name once per Subject Code]
    OpenReviewModal --> ResolveAlerts[Resolve Highlighted Action Required Rows]
    ResolveAlerts --> ConfirmBtn[Click Confirm & Save Schedule]
    ConfirmBtn --> ValidateGuard{Any Unresolved Codes?}
    ValidateGuard -- Yes --> ShowErr[Prompt Student to Resolve Code]
    ValidateGuard -- No --> AtomicSave[store.atomic_v2: Save Subjects & ClassSessions]
    AtomicSave --> MarkConfirmed[UPDATE uploads SET confirmed=1]
    MarkConfirmed --> NextStep([Redirect to Step 4 Financials])
```

---

## 3. Supported Formats & Constraints

| Parameter | Limit / Specification | Enforcement Point |
|---|---|---|
| **Supported File Types** | `.pdf`, `.png`, `.jpg`, `.jpeg` | `ALLOWED_EXTENSIONS` check in `document_extraction_service.py` |
| **Maximum File Size** | 10 MB (10,485,760 bytes) | `MAX_BYTES` check |
| **Maximum PDF Pages** | 5 pages | `MAX_PAGES` check |
| **Maximum Image Resolution** | 25,000,000 pixels | `MAX_PIXELS` / Pillow DecompressionBomb check |
| **Timeouts** | 90s frontend abort, 15s OCR timeout | Client `AbortSignal` and engine timeout |

---

## 4. Optical Character Recognition (OCR) Engine

The local OCR subsystem is defined in `app/services/document_extraction_service.py` (`run_local_ocr`):

### 4.1 Strategy 1: RapidOCR (Primary Local Engine)
- Uses `rapidocr_onnxruntime`.
- Operates on pre-trained ONNX models locally without requiring any installed native system packages or external binaries.
- Converts Pillow RGB images to NumPy arrays and extracts text lines with bounding confidence scores.

### 4.2 Strategy 2: Tesseract OCR (Fallback Engine)
- If RapidOCR encounters an environmental exception, the engine falls back to `pytesseract`.
- Configurable binary path via the `TESSERACT_CMD` environment variable.

#### Tesseract Installation Guide:
- **Windows:** Download and install the UB-Mannheim installer from GitHub (`https://github.com/UB-Mannheim/tesseract/wiki`). Add `C:\Program Files\Tesseract-OCR\tesseract.exe` to system `PATH` or set `TESSERACT_CMD` in `.env`.
- **Linux (Ubuntu/Debian):** `sudo apt-get update && sudo apt-get install -y tesseract-ocr`
- **macOS (Homebrew):** `brew install tesseract`

---

## 5. Schedule Parsing & Normalization Algorithms

Located in `app/services/schedule_import_service.py`:

### 5.1 Day Normalization & Compound Day Expansion
Handles single days and compound schedules:
- **Compound Days:**
  - `MWF` $\rightarrow$ `['Monday', 'Wednesday', 'Friday']`
  - `TTH` $\rightarrow$ `['Tuesday', 'Thursday']`
  - `MW` $\rightarrow$ `['Monday', 'Wednesday']`
  - `TF` $\rightarrow$ `['Tuesday', 'Friday']`
  - `FS` $\rightarrow$ `['Friday', 'Saturday']`
  - `MTWTHF` $\rightarrow$ `['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday']`
  - `Monday-Wednesday` or `M, W, F` parsed into individual meetings.
- **Single Days:** `M`, `T`, `W`, `TH`, `F`, `S`, `SUN`, and full words.

### 5.2 Time Range Normalization
Handles 12-hour AM/PM formats, 24-hour military formats, and missing meridiem context:
- `7:00 AM - 8:30 AM` $\rightarrow$ `('07:00', '08:30')`
- `07:00 - 08:30` $\rightarrow$ `('07:00', '08:30')`
- `1:00 PM - 4:00 PM` $\rightarrow$ `('13:00', '16:00')`
- Contextual AM/PM inference: If `1:00 - 4:00` follows morning classes, PM is inferred automatically.

### 5.3 Timetable Matrix Parser (`parse_timetable_matrix`)
For 2D timetable matrices commonly exported by university portals:
- **Vector Table Extraction:** Uses `page.find_tables()` from PyMuPDF to extract exact cell borders, column alignment, and multiline text.
- **Header Structure Detection:** Detects weekday headers (`Mon` ... `Sun`) across rows 0–3, followed by subcolumns for Subject (`Subj`) and Room (`Room`).
- **30-Minute Interval Extraction:** Parses time rows (e.g. `07:00 AM-07:30 AM`, `07:30 AM-08:00 AM`) into standardized 24-hour start and end intervals.
- **Continuation Marker Merging:** Consecutive 30-minute intervals containing continuation markers (`-do-`, `- do -`, `do.`, `"`, `''`, `〃`, etc.) or matching subject/room strings are dynamically merged into continuous multi-hour class meetings.
- **Multiline Cell Reconstruction:** Splits and cleanly normalizes multiline text in table cells (e.g., `CpE\n201` $\rightarrow$ `CpE 201`, `ENGG\n104` $\rightarrow$ `ENGG 104`, `RM 201\n(CICS)` $\rightarrow$ `RM201 (CICS)`).
- **Unresolved Subject Flagging:** If an interval begins with a continuation marker without a preceding subject (such as a Sunday meeting starting with `-do-`), the parser flags it as `unresolved: True` with code `'Unresolved'` and generates a specific warning prompt for the student.

---

## 6. Redesigned Schedule Review Modal & Student Confirmation

Once text or timetable matrices are parsed, `<dialog id="schedule-review">` opens automatically in `app/templates/onboarding/index.html`:

```html
<dialog id="schedule-review" class="onboarding-review modal-xl" aria-labelledby="review-title">
  <!-- Header: Status Pill, Title, Filename, Count -->
  <span id="review-status-pill" class="pill">TIMETABLE EXTRACTION</span>
  <h2 id="review-title">Review your class schedule</h2>
  <p id="review-document"></p>
  <p id="review-count"></p>
  
  <!-- Warnings Container -->
  <div id="review-warnings" class="notice" role="alert" style="display:none;"></div>

  <div class="review-scroll-area">
    <!-- Section 1: Course Subject Titles Grid -->
    <div id="review-subjects">
      <!-- Unique subject code cards where students enter the official course title ONCE -->
    </div>

    <!-- Section 2: Class Meetings Table -->
    <table>
      <thead>
        <tr><th>Subject Code</th><th>Day</th><th>Start</th><th>End</th><th>Room</th><th>Details</th><th>Action</th></tr>
      </thead>
      <tbody id="review-rows">
        <!-- Rendered class meeting rows with action required badges on unresolved rows -->
      </tbody>
    </table>
  </div>
  
  <!-- Footer Actions -->
  <button type="button" id="reupload">Re-upload document</button>
  <button type="button" id="confirm-schedule">Confirm & save schedule ↗</button>
</dialog>
```

### Student Review Capabilities:
1. **Single-Entry Course Titles:** In the **Course Subject Titles** section, students enter the full course title once per unique course code (e.g. `CpE 201` $\rightarrow$ `Computer Engineering Drafting and Design`). The backend automatically applies this name across every meeting of that subject.
2. **Action Required Highlighting:** Unresolved rows (such as meetings missing codes or beginning with `-do-`) are rendered with amber backgrounds (`.unresolved-row`) and prominent `⚠️ Action Required` badges.
3. **Strict Confirmation Guard:** The frontend and backend prevent confirming any schedule that contains unresolved rows until the student assigns a valid course code.
4. **Collapsible Meeting Details:** Secondary fields (`section`, `instructor`, `sessionType`) are cleanly organized inside collapsible `<details>` blocks per row.
5. **Delete & Add Class Meetings:** Students can remove erroneous rows or manually add meetings with automatic subject re-indexing.
6. **Atomic Save:** Clicking **Confirm & save schedule** submits `POST /api/onboarding/confirm`, executing atomic persistence to `subjects` and `classSessions` via `store.atomic_v2`.

---

## 7. Known Extraction Limitations & Mitigations

| Limitation | Impact | Mitigation Strategy |
|---|---|---|
| **Low-resolution photo / severe blur** | Character distortion in subject codes | Review dialog highlights unparsed text in warnings; student easily corrects codes in input fields. |
| **Skewed / rotated phone photos** | Text lines misaligned across columns | Automatic EXIF orientation normalization via `ImageOps.exif_transpose()`. |
| **Non-tabular artistic watermarks** | Background noise detected as text | Regular expression filter discards non-schedule strings; student can delete erroneous rows with one click. |
| **Unanchored `-do-` Continuation Markers** | Meeting begins with ditto mark without preceding subject on same column | Parser tags row with `unresolved: True` and prompts student in review modal before allowing commit. |
