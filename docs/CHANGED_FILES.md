# UniSync AI — Comprehensive Audit of Modified and Created Files

This document provides a complete audit of all source code files, templates, datasets, tests, and documentation files modified or created during the UniSync AI development phase.

---

## 1. Application Core & Persistence

| File Path | Status | Key Changes & Responsibilities |
|---|---|---|
| `app/__init__.py` | Modified | Application factory (`create_app`), CSRF token protection, security headers (`CSP`, `X-Frame-Options: DENY`, `HSTS`), template context processors, unified error handler rendering `errors/error.html`. |
| `app/config.py` | Modified | Configuration management for Flask secret keys, database paths, file upload directories, and 10 MB upload limits. |
| `app/database.py` | Modified | Implementation of `SQLiteStore` (`instance/unisync.sqlite3`) with WAL mode and foreign key enforcement. Implemented schema tables (`users`, `records`, `schools`, `campuses`, `school_aliases`, `directory_requests`, `uploads`, `auth_attempts`), atomic transactions (`atomic_v2`), and idempotent legacy migration (`import_firebase_user`). |
| `app/school_directory.py` | Modified | Loader for CHED Philippine higher education institutions (`data/schools.json`), campus enrichment mapping (BatStateU 11 campuses), satellite institution alias mapping to parent `ched-04071`, and search aliases into SQLite. |

---

## 2. Business Logic, Algorithms & Service Modules

| File Path | Status | Key Changes & Responsibilities |
|---|---|---|
| `app/utils/validators.py` | Modified / Consolidated | Centralized field validation: `text()` length/sanitization, `record()` schema enforcement, `json_object()` payload guard, `personal_information()` (Step 1), `academic_information()` (Step 2), and `financial_information()` (Step 4). |
| `app/algorithms/core.py` | Modified | Pure math algorithms: `number()` finite/bound checks, `weighted_grade()`, `target_score()`, `budget()` daily limits, `urgency()`, compound `priority()`, schedule `conflicts()`, and study slot `allocate()`. |
| `app/services/document_extraction_service.py` | Repaired / Enhanced | Resolved overlapping code blocks. Implemented vector table extraction via PyMuPDF `find_tables()`, bounded text-first PDF extraction, local OCR fallback via RapidOCR (`rapidocr_onnxruntime`) and Tesseract, EXIF orientation correction, 10 MB file size limit, and structured `ExtractionError` codes. |
| `app/services/schedule_import_service.py` | Repaired / Enhanced | Resolved overlapping code blocks. Implemented `parse_timetable_matrix()` for 2D schedule grids, 30-minute interval resolution, continuation marker detection (`-do-`, `"`), unresolved subject flagging, multiline cell reconstruction, compound day normalization (`MWF`, `TTH`), 12h/24h time range normalizer (`normalize_time_pair`), and `confirm()` supporting course subject mappings for atomic schedule saving. |
| `app/services/finance_service.py` | Modified | Authoritative integer centavo currency parser (`money()`), double-entry transactions, transfers, loan/debt tracking, partial repayments, category budgets, and net worth overview. |
| `app/services/schema_service.py` | Modified | Non-destructive V1 to V2 schema normalizer (`normalize()`), standard task and transaction categories with accessible color palettes, and centavo converters (`cents()`). |
| `app/services/subject_service.py` | Modified | Academic subject management, weekly class sessions, and schedule conflict detection (`conflict()`). |
| `app/services/task_service.py` | Modified | Task creation, subtasks, circular dependency detection, priority ranking (`ranking()`), and recurring task generation (`recur_task()`). |
| `app/services/auth_service.py` | Modified | Session cookie verification (`verify_session()`), `@login_required` route decorator, and onboarding destination resolver. |
| `app/services/v2_store.py` | Modified | Event-sourced state store, atomic mutations, timestamp stamping, and SHA-256 state digest calculation. |
| `app/services/commute_service.py` | Modified | Transit route management, midnight-boundary departure calculations, and transit time estimates. |
| `app/services/receipt_service.py` | Modified | Local receipt OCR parsing, itemization, and linking to existing ledger transactions. |
| `app/services/workspace_service.py` | Modified | Dashboard data aggregator compiling class schedules, high-priority tasks, and financial summaries into a unified presentation model. |

---

## 3. Route Handlers & Controllers

| File Path | Status | Key Changes & Responsibilities |
|---|---|---|
| `app/routes/auth.py` | Modified | Local password login (`/auth/password`), registration (`/auth/register`), session creation (`/auth/session`), logout (`/auth/logout`), password reset, same-origin Google OAuth redirect proxy helper (`/__/auth/<path>`), and IP rate limiting (`rate_limit`). |
| `app/routes/onboarding.py` | Modified | 5-step mandatory onboarding controller (`/onboarding`), step progression enforcement, CHED school search API with satellite campus filtering, campus lookup API, directory correction requests, schedule extraction API (`/api/onboarding/extract`) supporting table matrices, draft recovery, and atomic schedule confirmation (`/api/onboarding/confirm`) with course title mapping propagation and uncorrected unresolved subject guard. |
| `app/routes/workspace.py` | Modified | Authenticated dashboard views: `/app` (overview), `/app/schedule`, `/app/tasks`, `/app/finances`, `/app/grades`, `/app/commute`, and `/app/settings`. |
| `app/routes/api.py` | Modified | Core REST API for collection CRUD, subject approvals, and task completion. |
| `app/routes/v2.py` | Modified | V2 state mutation endpoint (`/api/v2/state`), document extraction, receipt linking, manual parsing, data export, and privacy account deletion. |
| `app/routes/public.py` | Modified | Public landing page (`/`), legal notices (`/privacy`, `/terms`), and service worker endpoints. |

---

## 4. Templates & Frontend Assets

| File Path | Status | Key Changes & Responsibilities |
|---|---|---|
| `app/templates/onboarding/index.html` | Modified | Accessible 5-step onboarding UI with progress bar, school combobox autocomplete, drag-and-drop schedule upload, harmonized button heights, removal of developer reconciliation notices, and redesigned `<dialog id="schedule-review">` modal featuring Course Subject Titles grid and Class Meetings table. |
| `app/templates/auth/index.html` | Modified | Unified authentication view for login, registration, and password reset matching `#D6FFF6` / `#231651` design tokens. |
| `app/static/js/onboarding.js` | Modified | Client-side controller for 5-step onboarding, debounced institution search, file validation, redesigned review modal management with Course Subject Titles grid, Class Meetings table, action required alerts, dynamic row addition/deletion, and confirmation submission. |
| `app/static/js/auth.js` | Modified | Client authentication script handling local password login, registration, and Google OAuth redirect flows with decoupled loading states and a 2-minute safety expiration guard. |
| `app/static/css/base.css` | Verified | Master stylesheet (35 KB) containing modern SaaS design system, responsive breakpoints, accessible typography, color tokens, and modal styles. |

---

## 5. Datasets

| File Path | Status | Key Changes & Responsibilities |
|---|---|---|
| `data/schools.json` | Created / Imported | Verified dataset containing 2,692+ CHED-listed Philippine higher education institutions with official names, regions, and retrieval metadata. |
| `data/campus-enrichment.json` | Modified | Curated institutional campus mappings, including Batangas State University's 11 standardized campuses, satellite campus branch IDs, and search aliases (`"BatStateU"`, `"BSU"`, satellite branch full names). |

---

## 6. Automated Test Suites

| File Path | Status | Key Changes & Responsibilities |
|---|---|---|
| `tests/test_algorithms.py` | Verified (12 tests) | Numerical bounds, grade projection, weighted averages, task urgency/priority, schedule conflicts. |
| `tests/test_auth.py` | Verified (9 tests) | Session cookies, rate limiting, JSON payload validation, onboarding completion requirements, Google OAuth. |
| `tests/test_onboarding_v2.py` | Verified (14 tests) | 5-step onboarding lifecycle, step bypass prevention, CHED directory search, upload ownership, atomic rollback, and integer centavos. |
| `tests/test_routes.py` | Verified (36 tests) | Public routes, static assets, authorization guards, returning redirects, empty module states, CRUD isolation, custom 404. |
| `tests/test_timetable_matrix.py` | Created (5 tests) | Timetable matrix parsing on real university timetable (`download.pdf`), continuation marker merging, unanchored Sunday meeting flagging, upload-to-confirmation lifecycle, BatStateU parent-satellite alias search. |
| `tests/test_v2.py` | Verified (27 tests) | Multi-session subjects, OCR fixtures, compound days, debt repayment, exact centavo budgets, commute calculations, and data export. |

---

## 7. Documentation Suite (`docs/`)

| File Path | Status | Content Overview |
|---|---|---|
| `docs/BACKEND_OVERVIEW.md` | Created | Architectural philosophy, technology stack, directory layout, request lifecycle sequence diagram, and security controls. |
| `docs/DATABASE_SCHEMA.md` | Created | SQLite schema specification, ER diagram, table columns, constraints, composite keys, and profile JSON structure. |
| `docs/DATABASE_MIGRATION.md` | Created | Firestore-to-SQLite migration pipeline, `import_firebase_user()`, V1 to V2 schema normalization, online backup and recovery commands. |
| `docs/AUTHENTICATION_SETUP.md` | Created | Dual-mode authentication, local password hashing, Google redirect helper proxy, session cookies, rate limiting, and environment variable configuration. |
| `docs/SCHOOL_DIRECTORY.md` | Created | CHED dataset retrieval details, institution counts (2,843 schools, 2,853 campuses, 2,867 aliases), BatStateU 11 campuses, and directory correction requests. |
| `docs/SCHEDULE_EXTRACTION.md` | Created | Local PDF text-first extraction, RapidOCR/Tesseract fallback, compound day normalization (`MWF`, `TTH`), review modal behavior, and atomic saving. |
| `docs/FIELD_VALIDATION.md` | Created | Centralized validators in `validators.py`, Step 1–4 validation rules, `FieldErrors`, integer centavo enforcement, and step bypass prevention. |
| `docs/FUNCTION_REFERENCE.md` | Created | Exhaustive line-by-line reference of all authoritative backend functions, line ranges, inputs, outputs, and exceptions. |
| `docs/FLOWCHART_GUIDE.md` | Created | Defense-ready flowchart tables with actual source lines, standard ANSI/ISO symbols, and Mermaid diagrams for all 15 major system workflows. |
| `docs/TEST_REPORT.md` | Created | Comprehensive test execution report detailing all 98 automated tests, fixtures, and assertions with 100% pass rate. |
| `docs/CHANGED_FILES.md` | Created | Complete audit catalog of all modified and newly created files across the repository. |
