# UniSync AI — Backend Architecture & Overview

## 1. System Identity & Architectural Philosophy

**UniSync AI** is an offline-first student lifestyle management and intelligent planning system built with Python Flask and SQLite. The backend is designed with an explicit academic and engineering requirement: **flowchart-friendly, procedural, highly readable, and maintainable Python code** with zero convoluted abstraction layers.

Every critical algorithmic decision, financial calculation, and document parsing task is authoritative in Python, ensuring clear traceability for academic project defense and program flowcharts.

---

## 2. Technology Stack

| Layer | Component | Version / Specification | Purpose |
|---|---|---|---|
| **Language** | Python | 3.11+ / 3.14+ | Primary language for backend logic, routing, algorithms, and OCR |
| **Web Framework** | Flask | 3.x | Lightweight WSGI web framework, modular blueprints |
| **Database** | SQLite 3 | Embedded (WAL mode) | Primary local relational store (`instance/unisync.sqlite3`), zero external DB dependencies |
| **Document Processing** | PyMuPDF (fitz) | 1.25+ | High-performance digital PDF text & vector extraction |
| **OCR Engine** | RapidOCR & Pillow | rapidocr-onnxruntime, PIL | On-device offline scanned PDF and image optical character recognition |
| **Security & Auth** | Werkzeug & itsdangerous | werkzeug.security | Secure password hashing (`scrypt`/`pbkdf2`), signed session cookies, CSRF tokens |
| **Cloud Bridge** | Firebase Admin SDK | Optional / Legacy | Compatibility layer for existing accounts and Google Auth token verification |
| **Frontend** | Jinja2, HTML5, CSS3, JS | Vanilla ES Modules | Responsive light SaaS interface (`#D6FFF6` / `#231651`), zero heavy JS build steps |

---

## 3. Directory Structure

```text
unisync/
├── app/
│   ├── __init__.py                # Flask application factory (create_app), CSRF, security hooks
│   ├── config.py                  # Environment-driven configuration (SECRET_KEY, DB paths, limits)
│   ├── database.py                # SQLiteStore: connection management, schema initialization, atomic transactions
│   ├── school_directory.py        # CHED Philippine higher education institutions & campus directory loader
│   ├── algorithms/
│   │   ├── __init__.py
│   │   └── core.py                # Pure mathematical functions: GPA projection, budget allocations, task priority
│   ├── routes/
│   │   ├── __init__.py
│   │   ├── api.py                 # Core V1 REST API endpoints
│   │   ├── auth.py                # Authentication routes (local login, signup, Google proxy helper, sessions)
│   │   ├── onboarding.py          # 5-step mandatory onboarding flow & schedule extraction API
│   │   ├── public.py              # Landing page, legal, terms, service worker assets
│   │   ├── v2.py                  # V2 state mutation, document ingestion, receipts, data export
│   │   └── workspace.py           # Authenticated student dashboard views (/app, /app/schedule, etc.)
│   ├── services/
│   │   ├── __init__.py
│   │   ├── ai_service.py          # Local heuristic task prioritization and explanation logic
│   │   ├── attachment_service.py  # Local filesystem storage for uploaded student documents
│   │   ├── auth_service.py        # Session validation decorator (@login_required) and redirection logic
│   │   ├── commute_service.py     # Departure estimation and transit route scheduling
│   │   ├── document_extraction_service.py # Digital PDF text extraction & OCR pipeline
│   │   ├── finance_service.py     # Integer centavo financial ledger, balances, budgets, loans, obligations
│   │   ├── firebase_service.py    # Legacy Firebase Firestore connector for backward compatibility
│   │   ├── planning_engine.py     # Intelligent study slot recommendation algorithm
│   │   ├── receipt_service.py     # Financial receipt OCR parser & ledger linking
│   │   ├── schedule_import_service.py # Compound day/time parser and schedule normalization engine
│   │   ├── schema_service.py      # Schema normalization and data cleansing
│   │   ├── subject_service.py     # Academic subjects and weekly class session conflict detection
│   │   ├── task_service.py        # Tasks, subtasks, dependencies, and recurring task generation
│   │   ├── v2_store.py            # Event-sourced JSON state store and atomic mutation runner
│   │   └── workspace_service.py   # Dashboard presentation data aggregator
│   ├── static/                    # CSS (base.css), JS modules (auth, dashboard, onboarding), icons, manifest
│   ├── templates/                 # Jinja2 templates (auth/, dashboard/, onboarding/, components/, base.html)
│   └── utils/
│       ├── __init__.py
│       └── validators.py          # Centralized input validators for onboarding, fields, and records
├── docs/                          # Architecture, schema, migration, and flowchart documentation
├── instance/                      # Local SQLite database (unisync.sqlite3) and runtime instance data
├── tests/                         # Pytest automated test suite (98 tests covering all modules)
├── run.py                         # Application entrypoint
└── requirements.txt               # Pinned Python package dependencies
```

---

## 4. HTTP Request Lifecycle

```mermaid
sequenceDiagram
    autonumber
    actor User as Student Browser
    participant WSGI as Flask App (create_app)
    participant Sec as Security & CSRF Hook
    participant Route as Blueprint Router
    participant Auth as Auth Service (@login_required)
    participant Svc as Business Service Layer
    participant DB as SQLiteStore (PRAGMA foreign_keys)
    
    User->>WSGI: HTTP Request (e.g., POST /api/onboarding/confirm)
    WSGI->>Sec: before_request hook
    Note over Sec: Verifies CSRF Token<br/>Applies Security Headers
    Sec->>Route: Match URL pattern to Blueprint
    Route->>Auth: Verify session cookie ('unisync_session')
    alt Invalid / Missing Session on Protected Route
        Auth-->>User: 302 Redirect to /login (or 401 JSON)
    else Authenticated Identity Verified
        Auth->>Route: Pass verified user dict
        Route->>Svc: Call business logic (validators, parsers)
        Svc->>DB: Atomic SQL Transaction (WAL mode)
        DB-->>Svc: Commit / Integrity check
        Svc-->>Route: Return structured result
        Route-->>User: 200 OK JSON / Rendered Jinja2 Template
    end
```

### Lifecycle Stages:
1. **Entry & Hook Execution:** Requests entering `run.py` trigger Flask `before_request` hooks (`app/__init__.py`), enforcing HTTPS security headers, anti-clickjacking (`X-Frame-Options: DENY`), strict MIME-type sniffing prevention, and CSRF token verification for all non-safe HTTP methods.
2. **Session Authentication:** `@login_required` decorator (`app/services/auth_service.py`) unpacks the signed `unisync_session` cookie. If valid, the corresponding user profile is loaded from SQLite `users`.
3. **Onboarding Gate:** If `onboarding_complete` is `0`, any attempt to navigate to `/app/*` is immediately redirected to `/onboarding`. Conversely, completed users visiting `/onboarding` are redirected to `/app`.
4. **Validation & Business Services:** Route handlers delegate raw inputs to centralized validators (`app/utils/validators.py`) and specialized services (`finance_service.py`, `schedule_import_service.py`, etc.).
5. **Atomic Data Persistence:** Mutations execute inside `store().atomic_v2()` transactions in `app/database.py`, ensuring ACID guarantees with rollback on failure.
6. **Response Rendering:** Public and dashboard routes render unified Jinja2 templates extending `app/templates/base.html`, while API endpoints return structured JSON.

---

## 5. Security & Isolation Controls

1. **Local Password Hashing:** Werkzeug `generate_password_hash` with secure salt hashing. Passwords are never stored in plain text.
2. **Rate Limiting:** `auth_attempts` table tracks failed authentication attempts by hashed client IP. If 20 attempts are exceeded within 5 minutes, requests are blocked with HTTP 429.
3. **Cross-Account Isolation:** Every database record (`records`, `uploads`, `subjects`, `classSessions`) requires and verifies foreign key `user_id` / `owner_id`. Multi-tenant leakage is strictly rejected at the database query level.
4. **Integer Centavo Financials:** All money values are strictly converted to non-negative integer centavos (`amountCents`) in Python to completely eliminate IEEE 754 floating-point rounding errors.
5. **Sandboxed File Ingestion:** Schedule uploads are validated against MIME type, extension (`.pdf`, `.png`, `.jpg`, `.jpeg`), and a strict 10 MB file size limit before reaching disk or OCR parsing.
