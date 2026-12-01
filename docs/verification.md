# Build Verification & Testing Report — November 15, 2026 (Asia/Manila)
# UniSync AI V2 — Verification, Quality Assurance & Handoff Report

- **78 Python tests passed**, including:
  - **12 algorithm tests** (weighted grades, grade projections, numeric ranges, budgets, urgency, priority, conflicts, capacity, multi-task allocation).
  - **7 auth tests** (session cookie exchange, old auth rejection, missing config, JSON array rejection, personalization requirement, production secrets, owner boolean completion).
  - **35 route tests** (public pages, login/signup/privacy/terms, base styles and scripts, service worker, private auth redirects, CSRF enforcement, onboarding lifecycle, all 10 modules rendering HTTP 200: Overview, Schedule, Tasks, Finances, Grades, Planner, Commute, AI, Analytics, Settings, CRUD identity isolation, conflict rejection, logout cache policy).
  - **24 V2 system tests** (multi-session subjects, subject renaming without breaking foreign keys, invalid schedule time rejection, line parser and OCR uncertainty warnings, duplicate imported schedule detection, personal task category reassignment without data loss, cyclic dependency detection in tasks, explainable priority ranking, atomic multi-account transfers conserving total balance, idempotency and replay protection, loan issuance, partial repayments without income contamination, full loan settlement and overpayment rejection, integer-centavo budgeting, receipt total candidate scoring and OCR linkage, departure calculations with DST & timezone guards, PDF limits and bounding, legacy unreconciled expense preservation, V2 authorization boundaries, recurring task generation, commute route/estimate lifecycle, bill payment lifecycle, export JSON endpoint, and privacy deletion request).
**Date:** November 15, 2026 (Asia/Manila)  
**Test Suite Status:** 82 passed in ~6.2 seconds (`pytest -v`)  
**Architecture:** Python Flask backend, Firebase Auth / Firestore, RapidOCR local ONNX engine, Jinja2 semantic templates, Vanilla JS modern UI, CSS design system (`#D6FFF6` Frozen Water / `#231651` Dark Amethyst).

- **UI/UX SaaS Redesign Completed:**
  - Academic Schedule: Modern weekly timetable grid (Monday–Sunday, 7:00–21:00), class cards with subject color accents, lecture/laboratory distinctions, day/week/list view switcher, and accessible modal workflows.
  - Smart Schedule Importer: Multi-format PDF and OCR image extraction with an interactive review table for user verification before persistence.
  - Tasks & Projects: List, Kanban Board (To Do, In Progress, Blocked, Done), and Calendar views, custom categories with color indicators, subject selectors, subtask checklist builder, and explainable Python priority scoring.
  - Financial Management: Multi-account balance cards, total liquid balance, income vs. expense tracking, budget progress bars, savings targets, loan/obligation tracking (money owed to me vs. money I owe), recent transaction ledger, and legacy expense preservation banner.
  - Smart Receipt Scanner: Document upload, local candidate amount scoring, and receipt-to-transaction attachment.
  - Commute & Arrival Planner: Saved dorm/campus locations, transit mode selection, departure time calculation based on class start minus commute minus arrival buffer, and one-click commute fare expense recording.
  - Grades & Study Planner: Per-subject gradebooks with component weights and interactive target grade calculator; study planner displaying allocated study blocks from Python `allocate` engine with plan approval workflow.
  - UniSync AI Assistant: Structured lifestyle and academic insights synthesizing schedule conflicts, commute warnings, budget runway, and urgent tasks.
---

- **Offline & Cross-Platform Preparation:**
  - Android architecture and shared data contracts fully documented in `docs/android-api-contracts.md`.
  - Service worker and trusted-device client persistence supported.
  - All operations use stable entity IDs and immutable ledger conventions.
## 1. Executive Summary & Quality Pass Results

This pass resolved critical bugs in the Smart Schedule Importer, eliminated competing duplicate action buttons across all primary modules, overhauled the dialog/modal design system into a refined SaaS component pattern, and validated the system through automated test coverage and manual workflow simulation.

---

## 2. Priority 1 — Smart Schedule Importer & OCR Architecture Repair

### Root Causes of Previous Failure
1. **Missing OCR Binary:** The system had no system-level `tesseract.exe` installed on PATH, causing `pytesseract` to throw unhandled `TesseractNotFoundError` on all scanned documents or screenshots.
2. **Blanket Exception Masking:** `document_extraction_service.py` intercepted all decoding, PDF parsing, and OCR errors with a generic message: `"The document could not be safely read. Try a new export or manual entry."`, concealing actionable error details.
3. **MIME/Container Type Mismatch:** Rigid image format validation (`image.format != expected`) caused valid screenshot uploads (e.g. JPEG inside `.png` extensions or multi-picture format photos) to be rejected prematurely.
4. **BOM & Leading Whitespace in PDFs:** Strict check `not content.startswith(b'%PDF-')` failed on university portal PDF exports containing UTF byte-order marks or whitespace within the first 1024 bytes.
5. **Rigid Single-Token Day Parser:** `schedule_import_service.py` could only detect single day letters (`M`, `W`, `F`), completely failing on standard university portal notation such as `MWF`, `TTH`, `T-TH`, `T/TH`, `Mon to Fri`, or `Monday–Wednesday`.

### Key Fixes Implemented
- **RapidOCR Integration:** Installed and integrated `rapidocr_onnxruntime>=1.2.3` in [requirements.txt](file:///c:/Users/Ken/Desktop/unisync/requirements.txt) and [app/services/document_extraction_service.py](file:///c:/Users/Ken/Desktop/unisync/app/services/document_extraction_service.py). RapidOCR operates 100% locally with ONNX models in Python, requires zero system binary installation, and transmits zero private student data to external APIs.
- **Orientation & EXIF Correction:** Added `PIL.ImageOps.exif_transpose` to normalize portrait/landscape mobile screenshots before OCR.
- **Selectable Text First Pipeline:**
  - PDFs check for embedded digital text first across up to 5 pages.
  - If selectable text contains >= 20 characters, it skips OCR entirely for maximum speed and zero artifact noise (`ocrUsed: False`).
  - If text is sparse (scanned document or image container), PyMuPDF renders 150 DPI page pixmaps and feeds them directly to RapidOCR.
- **Comprehensive Day & Time Parser:**
  - Compound day patterns: `MWF`, `TTH`, `T-TH`, `T/TH`, `MW`, `TF`, `FS`, `MTWTHF`.
  - Day ranges: `Monday–Wednesday`, `Mon to Fri`.
  - Single tokens: `M`, `T`, `W`, `Th`, `F`, `S`, `Sun`.
  - Time formats: `7:00 AM–8:30 AM`, `7:00–8:30 AM`, `1:00 PM–4:00 PM`, `10:00–1:00 PM`, `07:00–08:30`, `13:00–16:00`.
  - OCR text normalization: automatically inserts spaces when OCR concatenates codes, day tokens, or times (e.g. `MATH21TTH13:00-14:30RM302` -> `MATH 21 TTH 13:00-14:30 RM 302`).
  - Extracts subject code, subject name, day of week, start time, end time, room, instructor, and session type (`Lecture`, `Laboratory`, `Seminar`, `Tutorial`).
- **Interactive Editable Review Table:**
  - Extracted schedules are **never** auto-persisted without confirmation.
  - Students can edit subject codes, rename generic codes into recognizable course titles, adjust days, start/end times, session types, rooms, and instructor names.
  - **Live Schedule Conflict Detection:** Real-time JavaScript validation highlights overlapping class times on the same day with a dedicated warning banner.
  - Students can add additional rows manually or delete spurious lines.
  - Full support for starting over or cancelling.
- **Structured Error Reporting & Server Logging:**
  - Introduced `ExtractionError` with machine-readable codes: `UNSUPPORTED_FORMAT`, `FILE_TOO_LARGE`, `INVALID_PDF`, `TOO_MANY_PAGES`, `PASSWORD_PROTECTED`, `INVALID_IMAGE`, `CORRUPTED_PDF`, `OCR_UNAVAILABLE`, `EMPTY_FILE`.
  - Server logs technical stack traces and codes via Python `logging.getLogger('unisync.document_extraction')` without storing confidential document data.
  - Client surfaces specific, actionable user guidance based on error code.

---

## 3. Priority 2 — Deduplication of Competing Action Buttons

Every module workspace was audited and restructured according to an authoritative hierarchy:
1. **Top Header Primary Action:** Exactly one prominent button per module in `index.html`.
2. **Secondary Toolbar:** Specialized secondary/auxiliary tools (view switchers, filter pills, imports, manager drawers).
3. **Empty States:** Outline / secondary buttons only when the view is truly clear.

| Module | Primary Header Action | Secondary Toolbar Actions | Empty State Button |
| :--- | :--- | :--- | :--- |
| **Academic Schedule** | `+ Add Class` | Week/Day/List view, Session pills, `Import Schedule`, `Manage Subjects` | `Import from file` (outline), `+ Add Class` (outline) |
| **Tasks & Projects** | `+ New Task` | List/Board/Calendar view, Category filter pills, `⚙ Categories` | `+ Create your first task` (outline) |
| **Commute Planner** | `+ Add Route` | Departure board title, `⚲ Manage Locations` (outline) | `Add Location` (outline), `Add Route` (outline) |
| **Grades** | `+ Add Assessment` | Subject gradebook title, weighting rule notice | `+ Add your first assessment` (outline) |
| **Finances** | `+ Add Transaction` | `🧾 Scan Receipt`, `⇄ Transfer Accounts`, `+ Add Account` | `+ Create your first account` (outline) |

---

## 4. Priority 3 — Modal Design & Dialog Architecture

- **Eliminated Browser-Default Borders:** Removed thick black borders on `<dialog>` elements; styled with `border: 1px solid #e3deec !important`, subtle border-radius (16px), soft SaaS elevation (`box-shadow: 0 25px 70px rgba(35,22,81,0.22)`), and backdrop blur (`backdrop-filter: blur(5px); background: rgba(23,16,43,0.6)`).
- **Standardized Three-Part Modal Structure:**
  - `.modal-header`: Title, contextual subtitle, top-right styled `.modal-close-btn` (`×`).
  - `.modal-body`: Form fields with `.form-group`, `.form-label`, and `.form-control`, with responsive vertical scrolling.
  - `.modal-footer`: Pinned bottom action bar with Cancel button (`.btn.btn-ghost`) and Submit button (`.btn.btn-primary`).
- **Responsive Standard Sizes:**
  - `.modal-sm` (max 440px): Simple confirmations and single prompts.
  - `.modal-md` (max 560px): Standard entity forms (Categories, Locations, Subjects, Transfers, Budgets, Repayments, Goals).
  - `.modal-lg` (max 720px): Multi-field forms (Add Class, Add Task, Add Transaction, Add Route, Receipt Scanner).
  - `.modal-xl` (max 940px): High-density workflows (Smart Schedule Importer & Editable Review).
- **Interaction Guarantees:**
  - Clicking outside the dialog (on the backdrop) dismisses the modal.
  - Pressing `Escape` closes the modal.
  - Unsaved change guard: warns the student if the dialog has dirty input before closing.
  - Automatically focuses the first interactive field upon opening.

---

## 5. Priority 4 & 5 — Design System & Timetable Visual Grid

- Standardized CSS classes: `.btn`, `.btn-primary`, `.btn-secondary`, `.btn-outline`, `.btn-ghost`, `.btn-sm`, `.tabs`, `.tab`, `.segmented-control`, `.seg-btn`, `.filter-chip`, `.filter-pill`, `.status-message`, `.empty-state`.
- Colors preserved: `#D6FFF6` (Frozen Water), `#231651` (Dark Amethyst).
- Fonts: Plus Jakarta Sans for headings, Inter for body typography.
- Weekly Timetable Grid: 7 day columns (Monday–Sunday) + time column (07:00–21:00), 980px minimum width with horizontal scroll protection, class cards positioned via minute offsets (`top: (mins - 420) * 1.0 px`), lecture/lab indicators, and subject color border accents.

---

## 6. Verification & Automated Test Suite

Ran `.\.venv\Scripts\python -m pytest -v`:
```
============================= test session starts =============================
platform win32 -- Python 3.14.3, pytest-9.2.0, pluggy-1.7.0
rootdir: <repo-root>
plugins: anyio-4.16.0
collected 82 items

tests\test_algorithms.py ............                                    [ 14%]
tests\test_auth.py .......                                               [ 23%]
tests\test_routes.py ...................................                 [ 65%]
tests\test_v2.py ............................                            [100%]

============================= 82 passed in 6.18s ==============================
```

### Key Test Coverage Added
1. `test_extraction_error_codes`: Tests `EMPTY_FILE`, `FILE_TOO_LARGE`, `UNSUPPORTED_FORMAT`, `CORRUPTED_PDF`, and `TOO_MANY_PAGES`.
2. `test_ocr_scanned_pdf_and_image`: Tests local RapidOCR extraction on synthetic PIL images and image-only scanned PDFs without selectable text.
3. `test_schedule_day_and_time_formats`: Tests compound codes (`MWF`, `TTH`), day ranges (`Monday-Wednesday`), 12-hour AM/PM conversions, and laboratory session detection.
4. `test_extract_api_error_code_response`: Verifies API error responses contain both user-friendly `error` string and machine-readable `code`.

---

## 7. Portal Format Compatibility & User Sample Guidance

The schedule parser currently recognizes:
- Standard multi-column formats with subject code, title, day, time, and room.
- Filipino and international university day formats (`M`, `T`, `W`, `TH`, `F`, `S`, `MWF`, `TTH`, `Monday-Wednesday`, etc.).
- 12-hour AM/PM and 24-hour military time formats.

*Note on custom university portal layouts:* Because university portals vary widely (tabular grids, block tables, matrix timetables), if a student uploads an atypical grid layout, the editable review table allows the student to immediately review whatever text was extracted, add missing rows with 1 click (`+ Add another row`), adjust days/times, and confirm. If a user provides an actual sample export from an unsupported portal format, custom regex or column tokenizers can be registered in `app/services/schedule_import_service.py` under `PARSERS`.
