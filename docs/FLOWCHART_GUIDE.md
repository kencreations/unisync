> Revision note (2026-11-30): historical line ranges below predate recent repairs. Use [FUNCTION_REFERENCE.md](FUNCTION_REFERENCE.md), regenerated from the current AST, for authoritative locations. Native sessions now validate a password-hash version; changing a password invalidates previous sessions. Ledger corrections retain the original transaction ID and run inside SQLite atomic_v2. Conceptual diagrams below must not be treated as live-test evidence.

# UniSync AI — Line-by-Line Flowchart Guide for Defense & System Architecture

## 1. Introduction & Defense Standards

This document is specifically authored for academic defense panels, technical reviewers, and student software engineers. It maps the actual Python source code line by line into standardized ANSI/ISO flowchart symbols and provides full Mermaid diagrams for the **15 major workflows** of UniSync AI.

### Standard Flowchart Symbols:
- **Terminator (Oval):** Start and End of a function or procedure.
- **Input / Output (Parallelogram):** Receiving external input (HTTP requests, form data, uploaded files) or returning responses (JSON, HTML templates, redirects).
- **Processing (Rectangle):** Internal variable assignment, mathematical calculation, string formatting, or state transformation.
- **Decision (Diamond):** Conditional branching (`if`, `elif`, `else`, `try/except`).
- **Database (Cylinder):** SQL queries, transactions, inserts, updates, or deletes on SQLite.
- **Predefined Process (Double-bordered Rectangle):** Call to another defined modular function or service method.

---

## 2. The 15 Major System Workflows

```mermaid
graph TD
    Flow1[1. Main Application Flow] --> Flow2[2. Student Registration]
    Flow1 --> Flow3[3. Email / Password Login]
    Flow1 --> Flow4[4. Google Authentication]
    Flow1 --> Flow5[5. Logout & Session Management]
    
    Flow2 --> Flow7[7. Onboarding Step Management]
    Flow3 --> Flow7
    Flow4 --> Flow7
    
    Flow7 --> Flow6[6. Shared Field Validation]
    Flow7 --> Flow8[8. School & Campus Selection]
    Flow7 --> Flow9[9. Class Schedule Extraction]
    Flow9 --> Flow10[10. Schedule Review & Confirmation]
    
    Flow7 --> Flow15[15. Dashboard Summaries]
    Flow15 --> Flow11[11. Standard CRUD Operations]
    Flow15 --> Flow12[12. Academic Management]
    Flow15 --> Flow13[13. Task Management]
    Flow15 --> Flow14[14. Financial Management]
```

---

## Workflow 1: Main Application Flow

### Source-to-Flowchart Mapping Table
- **Function:** `create_app`
- **Source File:** `app/__init__.py` (Lines 7–67)
- **Purpose:** Boots WSGI application, binds SQLite, configures security headers and routing.

| Source Line | Source Operation | Flowchart Symbol | Flowchart Text |
|---|---|---|---|
| L7 | `def create_app(config_overrides=None):` | Terminator | Start: Initialize Flask Application |
| L8–L15 | Initialize Flask instance, load configurations | Rectangle | Load environment configs & Secret Key |
| L16–L25 | Register database store (`SQLiteStore`) | Cylinder / Process | Connect SQLiteStore (`unisync.sqlite3`) |
| L26–L35 | Register Blueprints (`auth`, `onboarding`, `workspace`, etc.) | Predefined Process | Register application route blueprints |
| L36–L47 | `@app.before_request def security():` | Decision / Process | Check request: Verify CSRF token & Origin |
| L48–L52 | `@app.context_processor def context():` | Rectangle | Inject CSRF token & branding into templates |
| L53–L59 | `@app.after_request def headers(response):` | Rectangle | Attach Security Headers (CSP, X-Frame-Options) |
| L64–L66 | `@app.errorhandler def error(exc):` | Input/Output | Handle uncaught errors & render error.html |
| L67 | `return app` | Terminator | End: Return configured WSGI App |

```mermaid
flowchart TD
    Start([Start: create_app]) --> Config[Load Environment Config & Secret Key]
    Config --> InitDB[(Initialize SQLiteStore instance/unisync.sqlite3)]
    InitDB --> RegBP[Register Blueprints: auth, onboarding, workspace, api, v2]
    RegBP --> Hooks[Register before_request CSRF & after_request Security Headers]
    Hooks --> End([Return Flask WSGI Instance])
```

---

## Workflow 2: Student Registration

### Source-to-Flowchart Mapping Table
- **Function:** `register`
- **Source File:** `app/routes/auth.py` (Lines 150–190)

| Source Line | Source Operation | Flowchart Symbol | Flowchart Text |
|---|---|---|---|
| L150 | `def register():` | Terminator | Start: Handle POST /auth/register |
| L151–L153 | `data = request.get_json()` | Input/Output | Receive JSON payload |
| L154–L162 | Validate password length and password match | Decision | Does password match confirm_password? |
| L163–L170 | `store.connect()` query existing email | Cylinder | Query `SELECT uid FROM users WHERE email=?` |
| L171–L174 | Check if email is already taken | Decision | Does account already exist? |
| L175–L178 | Hash password via `generate_password_hash` | Rectangle | Compute salted scrypt/pbkdf2 hash |
| L179–L184 | Insert new user row into `users` table | Cylinder | `INSERT INTO users (uid, email, password_hash, profile)` |
| L185–L188 | Set `unisync_session` cookie | Process | Generate signed session cookie |
| L189–L190 | Return JSON redirect to `/onboarding?step=1` | Input/Output | Return HTTP 200 `{ "redirect": "/onboarding?step=1" }` |

```mermaid
flowchart TD
    Start([Start: Student Submits Registration]) --> InData[/Receive JSON: email, password, confirm_password, names/]
    InData --> CheckMatch{Passwords Match & Length >= 8?}
    CheckMatch -- No --> Ret400Match[/Return HTTP 400: Passwords do not match/]
    CheckMatch -- Yes --> QueryEmail[(SELECT uid FROM users WHERE email=?)]
    QueryEmail --> EmailExists{Email in Database?}
    EmailExists -- Yes --> Ret400Email[/Return HTTP 400: Email already registered/]
    EmailExists -- No --> HashPwd[Generate Salted Password Hash]
    HashPwd --> InsertUser[(INSERT INTO users with uid, email, hash)]
    InsertUser --> GenCookie[Generate Signed 'unisync_session' Cookie]
    GenCookie --> RetOk[/Return HTTP 200: Redirect /onboarding?step=1/]
    RetOk --> End([End: Registration Complete])
```

---

## Workflow 3: Email / Password Login

### Source-to-Flowchart Mapping Table
- **Function:** `password_login`
- **Source File:** `app/routes/auth.py` (Lines 42–56)

| Source Line | Source Operation | Flowchart Symbol | Flowchart Text |
|---|---|---|---|
| L42 | `def password_login():` | Terminator | Start: Handle POST /auth/password |
| L43–L44 | Check IP rate limiting via `rate_limit()` | Predefined Process | Enforce rate limit (max 20 attempts/5m) |
| L45–L46 | `data = request.get_json()` | Input/Output | Receive email & password |
| L47–L49 | Query `users` table for email | Cylinder | `SELECT uid, password_hash, profile FROM users WHERE email=?` |
| L50–L51 | Verify password hash via `check_password_hash` | Decision | Is password hash valid? |
| L52–L54 | Inspect onboarding status in user profile | Decision | Has student completed onboarding? |
| L55–L56 | Set signed session cookie & return redirect | Input/Output | Return HTTP 200 `{ "redirect": "/app" or "/onboarding" }` |

```mermaid
flowchart TD
    Start([Start: POST /auth/password]) --> RateCheck{Attempts in 5 min <= 20?}
    RateCheck -- No --> 429[/HTTP 429 Too Many Requests/]
    RateCheck -- Yes --> InCreds[/Receive email, password/]
    InCreds --> QueryUser[(SELECT uid, password_hash, profile FROM users WHERE email=?)]
    QueryUser --> UserFound{User Found in SQLite?}
    UserFound -- No --> CheckFirebase{Legacy Firebase Account?}
    CheckFirebase -- Yes --> MigrateUser[Migrate Account & Verify]
    CheckFirebase -- No --> 401[/HTTP 401 Invalid Credentials/]
    UserFound -- Yes --> CheckHash{check_password_hash matches?}
    CheckHash -- No --> IncRate[Increment failed attempt counter] --> 401
    CheckHash -- Yes --> CheckOnboard{onboarding_complete == 1?}
    CheckOnboard -- No --> RetOnboard[/Set Session Cookie & Redirect /onboarding/]
    CheckOnboard -- Yes --> RetApp[/Set Session Cookie & Redirect /app/]
```

---

## Workflow 4: Google Authentication

### Source-to-Flowchart Mapping Table
- **Functions:** `google_auth_helper`, `session_login`
- **Source File:** `app/routes/auth.py` (Lines 59–119, Lines 129–147)

| Source Line | Source Operation | Flowchart Symbol | Flowchart Text |
|---|---|---|---|
| L129–L147 | `google_auth_helper(helper_path)` | Predefined Process | Reverse-proxy Google OAuth redirect helper (same-origin) |
| L59–L65 | Receive Firebase ID Token in `POST /auth/session` | Input/Output | Receive `{ "idToken": "..." }` |
| L66–L85 | Verify ID token with Firebase Admin SDK | Predefined Process | Execute `auth.verify_id_token(id_token)` |
| L86–L95 | Check SQLite `users` for `google_id` or `email` | Cylinder | `SELECT uid, profile FROM users WHERE google_id=? OR email=?` |
| L96–L105 | Link Google ID to existing account or insert row | Cylinder | `INSERT INTO users ... ON CONFLICT(uid) DO UPDATE` |
| L106–L119 | Issue session cookie and return redirect target | Input/Output | Return HTTP 200 `{ "redirect": target }` |

```mermaid
flowchart TD
    Start([Start: Google Sign-In Flow]) --> Helper[/Proxy Google OAuth redirect through same-origin /__auth/ helper/]
    Helper --> ClientToken[/Client obtains Google ID Token/]
    ClientToken --> PostSession[/POST /auth/session with idToken/]
    PostSession --> VerifyToken[Firebase Admin: verify_id_token]
    VerifyToken --> TokenValid{Token Signature Valid?}
    TokenValid -- No --> 401[/Return HTTP 401 Unauthorized/]
    TokenValid -- Yes --> CheckLocal[(SELECT uid, profile FROM users WHERE google_id=? OR email=?)]
    CheckLocal --> MatchFound{Account Exists?}
    MatchFound -- Yes --> UpdateGoogleId[(UPDATE users SET google_id=?)]
    MatchFound -- No --> InsertGoogleUser[(INSERT INTO users with uid, email, google_id)]
    UpdateGoogleId --> IssueCookie[Issue signed 'unisync_session' cookie]
    InsertGoogleUser --> IssueCookie
    IssueCookie --> Done([Redirect to /app or /onboarding])
```

---

## Workflow 5: Logout & Session Management

### Source-to-Flowchart Mapping Table
- **Function:** `logout`
- **Source File:** `app/routes/auth.py` (Lines 122–126)

| Source Line | Source Operation | Flowchart Symbol | Flowchart Text |
|---|---|---|---|
| L122 | `def logout():` | Terminator | Start: Handle POST /auth/logout |
| L123–L124 | Clear session dictionary (`session.clear()`) | Process | Destroy Flask server-side session |
| L125 | Expire response cookie `unisync_session` | Rectangle | Set cookie expiry to epoch (1970) |
| L126 | Return JSON confirmation | Input/Output | Return HTTP 200 `{ "ok": true }` |

```mermaid
flowchart TD
    Start([Start: POST /auth/logout]) --> ClearSession[Clear session dictionary]
    ClearSession --> ExpireCookie[Set 'unisync_session' cookie to Max-Age=0]
    ExpireCookie --> RetOk[/Return HTTP 200 { 'ok': true }/]
    RetOk --> End([Client redirects to /login])
```

---

## Workflow 6: Shared Field Validation

### Source-to-Flowchart Mapping Table
- **Functions:** `personal_information`, `academic_information`, `financial_information`
- **Source File:** `app/utils/validators.py` (Lines 39–96)

| Source Line | Source Operation | Flowchart Symbol | Flowchart Text |
|---|---|---|---|
| L39–L57 | `personal_information()` | Predefined Process | Validate names, email regex, session match |
| L59–L79 | `academic_information()` | Predefined Process | Verify school/campus foreign keys & year level |
| L81–L96 | `financial_information()` | Predefined Process | Validate allowance frequency & cents conversion |
| L34–L37 | `class FieldErrors(ValueError)` | Decision | If errors dictionary not empty, raise FieldErrors |

```mermaid
flowchart TD
    Start([Start: Field Validation]) --> CheckStep{Step Validation Function}
    
    CheckStep -- Step 1 --> V1[Validate first_name, last_name, email format]
    CheckStep -- Step 2 --> V2[Query DB: Verify school_id & campus.school_id match]
    CheckStep -- Step 4 --> V4[Validate allowance_frequency & convert amount via money]
    
    V1 --> CollectErr{Any Field Errors?}
    V2 --> CollectErr
    V4 --> CollectErr
    
    CollectErr -- Yes --> ThrowErr[Raise FieldErrors with dictionary] --> Ret400[/Render notice banner / HTTP 400/]
    CollectErr -- No --> RetClean[/Return sanitized fields dictionary/] --> End([Continue Pipeline])
```

---

## Workflow 7: Onboarding Step Management

### Source-to-Flowchart Mapping Table
- **Functions:** `get_onboarding_step`, `require_step`, `onboarding`
- **Source File:** `app/routes/onboarding.py` (Lines 31–107)

| Source Line | Source Operation | Flowchart Symbol | Flowchart Text |
|---|---|---|---|
| L31–L48 | `get_onboarding_step(profile, subjects, meetings)` | Process | Calculate active step based on profile state |
| L50–L52 | `require_step(target_step)` | Decision | Enforce that student cannot bypass incomplete steps |
| L64–L75 | GET `/onboarding` | Input/Output | Render step template with progress bar (Step/5 * 100%) |
| L76–L100 | POST `/onboarding` | Decision | Dispatch submission to active step validator |
| L101–L107 | Save step results to `users.profile` | Cylinder | `store.save_profile(uid, cleaned_data)` |

```mermaid
flowchart TD
    Start([Start: Request /onboarding]) --> LoadProfile[(SELECT profile FROM users WHERE uid=?)]
    LoadProfile --> CalcStep[Calculate active step: 1 to 5]
    CalcStep --> IsBypass{Requested Step > Active Step?}
    IsBypass -- Yes --> RedirectActive[Redirect to /onboarding?step=active]
    IsBypass -- No --> CheckMethod{HTTP Method}
    CheckMethod -- GET --> RenderForm[/Render Step Jinja2 Template/]
    CheckMethod -- POST --> ValidateInput[Validate Step Submission]
    ValidateInput --> InputValid{Valid?}
    InputValid -- No --> ReRender[/Render Template with Error Notice/]
    InputValid -- Yes --> SaveProg[(Update users SET profile=?)]
    SaveProg --> IsStep5{Is Step 5 Review?}
    IsStep5 -- Yes --> MarkComplete[(Set onboarding_complete=1)] --> ToApp[/Redirect to /app/]
    IsStep5 -- No --> ToNext[/Redirect to next step/]
```

---

## Workflow 8: School & Campus Selection

### Source-to-Flowchart Mapping Table
- **Functions:** `search_schools`, `get_campuses`
- **Source File:** `app/routes/onboarding.py` (Lines 111–123)

| Source Line | Source Operation | Flowchart Symbol | Flowchart Text |
|---|---|---|---|
| L111 | `def search_schools():` | Terminator | Start: Handle GET /api/onboarding/schools?q=... |
| L112–L115 | Search `schools` and `school_aliases` | Cylinder | `SELECT DISTINCT s.id, s.official_name FROM schools s ...` |
| L116–L117 | Return top matching institutions | Input/Output | Return JSON `{ "items": [...] }` |
| L121–L123 | `def get_campuses():` | Cylinder / IO | Query `SELECT id, official_name FROM campuses WHERE school_id=?` |

```mermaid
flowchart TD
    Start([Start: Student Types in School Search]) --> Debounce[Wait 250ms Debounce]
    Debounce --> QueryAPI[/GET /api/onboarding/schools?q=query/]
    QueryAPI --> SQLSearch[(Search schools & aliases WHERE name LIKE ?)]
    SQLSearch --> RetSchools[/Return JSON list of matching HEIs/]
    RetSchools --> SelectSchool[Student selects an institution]
    SelectSchool --> LoadCampuses[/GET /api/onboarding/campuses?school_id=id/]
    LoadCampuses --> SQLCampuses[(SELECT id, official_name FROM campuses WHERE school_id=?)]
    SQLCampuses --> RetCampuses[/Populate Campus Dropdown/]
```

---

## Workflow 9: Class Schedule Extraction

### Source-to-Flowchart Mapping Table
- **Functions:** `extract_schedule`, `extract`, `parse`, `parse_timetable_matrix`
- **Source Files:** `app/routes/onboarding.py` (L143–L171), `app/services/document_extraction_service.py` (L55–L152), `app/services/schedule_import_service.py` (L283–L501)

| Source Line | Source Operation | Flowchart Symbol | Flowchart Text |
|---|---|---|---|
| L149–L152 | Receive uploaded file (`request.files['file']`) | Input/Output | Ingest schedule document upload |
| L60–L66 | Validate extension & size ($\le 10$ MB) | Decision | Is file format and size valid? |
| L79–L88 | PyMuPDF table extraction via `page.find_tables()` | Process | Extract vector table bounding boxes & cells |
| L89–L115 | PyMuPDF text-first extraction | Decision / Process | Has selectable text? If not, run RapidOCR |
| L118–L130 | PIL image decoding & OCR fallback | Predefined Process | Auto-transpose EXIF & run OCR |
| L454–L475 | Layout inspection via `is_timetable_matrix()` | Decision | Is document a 2D timetable matrix? |
| L283–L452 | Matrix parser (`parse_timetable_matrix`) | Predefined Process | Map 30-min intervals, merge continuation `-do-`, flag unresolved |
| L136–L230 | Line parser (`line_parser`) | Predefined Process | Extract subject codes, compound days, times |
| L166–L170 | Save draft in `uploads` table | Cylinder | `INSERT INTO uploads (id, uid, fingerprint, draft)` |
| L171 | Return extracted rows and upload ID | Input/Output | Return JSON `{ "upload_id": id, "rows": [...], "subjects": [...] }` |

```mermaid
flowchart TD
    Start([Start: Upload Schedule Document]) --> CheckSize{Size <= 10MB & Valid Ext?}
    CheckSize -- No --> ErrSize[/HTTP 400 ExtractionError/]
    CheckSize -- Yes --> IsPDF{Is PDF?}
    
    IsPDF -- Yes --> FitzOpen[PyMuPDF: Open Stream]
    FitzOpen --> FindTables[Extract Vector Tables: page.find_tables]
    FindTables --> HasText{Page has >= 20 chars text?}
    HasText -- Yes --> ReadText[Extract embedded selectable text]
    HasText -- No --> RenderPage[Render page at 2x resolution] --> LocalOCR[Execute local RapidOCR]
    
    IsPDF -- No --> DecodeImg[Decode PNG/JPG with Pillow]
    DecodeImg --> FixOrientation[Auto-orient via EXIF]
    FixOrientation --> LocalOCR
    
    FindTables --> CheckMatrix{is_timetable_matrix?<br/>Table has Weekday Columns & Time Intervals}
    CheckMatrix -- Yes --> ParseMatrix[schedule_import_service.parse_timetable_matrix]
    CheckMatrix -- No --> ParseLines[schedule_import_service.line_parser]
    ReadText --> ParseLines
    LocalOCR --> ParseLines
    
    ParseMatrix --> MergeCont[Merge 30-min continuation -do- slots]
    MergeCont --> FlagUnresolved[Flag unanchored -do- as unresolved: True]
    ParseLines --> NormalDays[Resolve compound days: MWF, TTH]
    NormalDays --> NormalTimes[Resolve 12h/24h time ranges]
    
    FlagUnresolved --> SaveDraft[(INSERT INTO uploads draft JSON)]
    NormalTimes --> SaveDraft
    SaveDraft --> RetJSON[/Return JSON: upload_id, rows, subjects, warnings/]
```

---

## Workflow 10: Schedule Review & Confirmation

### Source-to-Flowchart Mapping Table
- **Function:** `save_schedule`
- **Source File:** `app/routes/onboarding.py` (Lines 180–240)

| Source Line | Source Operation | Flowchart Symbol | Flowchart Text |
|---|---|---|---|
| L180 | `def save_schedule():` | Terminator | Start: Handle POST /api/onboarding/confirm |
| L184–L188 | Receive `{ "upload_id": id, "rows": [...], "subjects": {...} }` | Input/Output | Receive student-reviewed schedule and subjects map |
| L195–L208 | Propagate subject names from `subjects` map to rows | Process | Assign course title once per unique subject code |
| L212–L216 | Validate resolution guard | Decision | Is any row 'Unresolved' or missing subject code? |
| L217–L222 | Validate meeting session schema & time overlaps | Decision | Are days, times, and intervals valid and non-overlapping? |
| L226–L238 | Execute `store.atomic_v2` | Cylinder / Process | Commit subjects & classSessions atomically |
| L239–L240 | Update profile: `schedule_confirmed=True`, `step=4` | Cylinder | Persist confirmed state to student profile |
| L240 | Return redirect to Step 4 | Input/Output | Return HTTP 200 `{ "redirect": "/onboarding?step=4" }` |

```mermaid
flowchart TD
    Start([Start: Student clicks Confirm & Save]) --> InRows[/Receive upload_id, rows, subjects map/]
    InRows --> MapTitles[Apply Course Subject Titles to matching meetings]
    MapTitles --> CheckUnresolved{Any meeting unresolved<br/>or missing subject code?}
    CheckUnresolved -- Yes --> Ret400Unres[/Return HTTP 400: Resolve the subject code before confirming/]
    CheckUnresolved -- No --> ValidateRows{Are all rows valid?<br/>Times, Days, Non-overlapping}
    ValidateRows -- No --> Ret400Fields[/Return HTTP 400 Field Errors/]
    ValidateRows -- Yes --> AtomicTx[(BEGIN IMMEDIATE TRANSACTION)]
    AtomicTx --> SaveSubjects[(Insert/Update subjects table)]
    SaveSubjects --> SaveSessions[(Insert/Update classSessions table)]
    SaveSessions --> MarkUpload[(UPDATE uploads SET confirmed=1 WHERE uid=?)]
    MarkUpload --> UpdateProfile[(UPDATE profile: schedule_confirmed=1, step=4)]
    UpdateProfile --> CommitTx[(COMMIT TRANSACTION)]
    CommitTx --> TxOk{Transaction Successful?}
    TxOk -- No --> Rollback[(ROLLBACK)] --> RetFail[/Return HTTP 500 Save Failed/]
    TxOk -- Yes --> RetSuccess[/Return HTTP 200: Redirect /onboarding?step=4/]
```

---

## Workflow 11: Standard CRUD Operations

### Source-to-Flowchart Mapping Table
- **Functions:** `records`, `delete`
- **Source File:** `app/routes/api.py` (Lines 11–26)

| Source Line | Source Operation | Flowchart Symbol | Flowchart Text |
|---|---|---|---|
| L11–L13 | Check `@login_required` identity | Decision | Is student session verified? |
| L14–L18 | Handle GET `/api/<collection>` | Cylinder / IO | Query `SELECT id, data FROM records WHERE uid=? AND kind=?` |
| L19–L20 | Handle POST `/api/<collection>` | Cylinder / IO | Validate record & `INSERT INTO records VALUES(uid, kind, id, data)` |
| L23–L26 | Handle DELETE `/api/<collection>/<id>` | Cylinder / IO | `DELETE FROM records WHERE uid=? AND kind=? AND id=?` |

```mermaid
flowchart TD
    Start([Start: Client API Request]) --> AuthCheck{Session Verified?}
    AuthCheck -- No --> 401[/Return HTTP 401 Unauthorized/]
    AuthCheck -- Yes --> Method{HTTP Method}
    
    Method -- GET --> QueryList[(SELECT id, data FROM records WHERE uid=? AND kind=?)]
    QueryList --> RetList[/Return JSON Array of Records/]
    
    Method -- POST --> ValidRec[Validate record schema in validators.py]
    ValidRec --> InsertRec[(INSERT INTO records uid, kind, id, json_data)]
    InsertRec --> RetCreated[/Return HTTP 201 Created with record ID/]
    
    Method -- DELETE --> DeleteRec[(DELETE FROM records WHERE uid=? AND kind=? AND id=?)]
    DeleteRec --> RetDel[/Return HTTP 200 { 'ok': true }/]
```

---

## Workflow 12: Academic Management

### Source-to-Flowchart Mapping Table
- **Function:** `save_class`
- **Source File:** `app/services/subject_service.py` (Lines 37–54)

| Source Line | Source Operation | Flowchart Symbol | Flowchart Text |
|---|---|---|---|
| L37–L40 | Receive subject & meeting session details | Input/Output | Receive subject payload |
| L41–L45 | Check for schedule conflicts via `conflict()` | Decision | Does meeting time overlap an existing class? |
| L46–L50 | Insert/update `subjects` and `classSessions` | Process | Stamp subject ID and session records |
| L51–L54 | Return saved subject identifier | Input/Output | Return `{ "id": subject_id }` |

```mermaid
flowchart TD
    Start([Start: Save Course Subject]) --> InSubj[/Receive Subject Name, Code, Meetings/]
    InSubj --> CheckOverlap{Time Overlap with existing classes?}
    CheckOverlap -- Yes --> OverlapErr[/Throw ValueError: Schedule conflict detected/]
    CheckOverlap -- No --> UpdateState[Assign subjectId and stamp schemaVersion: 2]
    UpdateState --> Persist[(Commit state to records store)]
    Persist --> RetSubj[/Return updated subject record/]
```

---

## Workflow 13: Task Management & Scheduling

### Source-to-Flowchart Mapping Table
- **Functions:** `save_task`, `ranking`, `recur_task`
- **Source File:** `app/services/task_service.py` (Lines 25–85)

| Source Line | Source Operation | Flowchart Symbol | Flowchart Text |
|---|---|---|---|
| L25–L35 | Validate task title, due date, category | Predefined Process | Enforce ISO date and category ID |
| L36–L45 | Detect dependency cycles in task graph | Decision | Does dependency graph contain cycles? |
| L46–L61 | Compute priority score & save task | Process | Priority = urgency * 0.6 + importance * 8 |
| L63–L71 | Sort active tasks by rank | Process | Rank tasks by priority & dependency order |
| L73–L85 | Handle task completion & recurrence generation | Process | If recurring, create next task instance |

```mermaid
flowchart TD
    Start([Start: Save Task / Complete Task]) --> InTask[/Receive task payload/]
    InTask --> CheckDep{Circular Dependencies in Task Graph?}
    CheckDep -- Yes --> ErrCycle[/Throw ValueError: Dependency cycle detected/]
    CheckDep -- No --> CalcPri[Calculate Priority: Urgency * 0.6 + Importance * 8]
    CalcPri --> SaveTaskRec[(Save task in records table)]
    SaveTaskRec --> IsComplete{Marked Done & Recurring?}
    IsComplete -- Yes --> GenNext[recur_task: Compute next recurrence date] --> SaveNext[(Save new task instance)]
    IsComplete -- No --> Done([End: Task State Updated])
    SaveNext --> Done
```

---

## Workflow 14: Financial Management & Centavo Ledger

### Source-to-Flowchart Mapping Table
- **Functions:** `money`, `post_transaction`, `overview`
- **Source File:** `app/services/finance_service.py` (Lines 9–117)

| Source Line | Source Operation | Flowchart Symbol | Flowchart Text |
|---|---|---|---|
| L9–L13 | `money(value)` | Predefined Process | Convert input to exact integer centavos |
| L32–L45 | Validate transaction type & accounts | Decision | Is type valid & account ID present? |
| L46–L58 | Handle transfers (atomic debit/credit) | Process | Deduct source account & credit destination |
| L59–L72 | Handle loans & repayments (prevent overpay) | Decision | Does repayment exceed remaining debt? |
| L89–L117 | Calculate net worth, daily burn, runway days | Process | Compute totals without float precision loss |

```mermaid
flowchart TD
    Start([Start: Post Financial Transaction]) --> InTx[/Receive amount, type, accountId, date/]
    InTx --> ConvCent[money: Convert amount to integer Centavos]
    ConvCent --> TxType{Transaction Type}
    
    TxType -- Expense / Income --> AdjustBal[Update account balance]
    TxType -- Transfer --> CheckDest{Destination Account Exists?}
    CheckDest -- No --> ErrDest[/Throw ValueError: Invalid destination account/]
    CheckDest -- Yes --> DoubleEntry[Debit source account & Credit destination]
    
    TxType -- Loan / Repayment --> CheckDebt{Repayment <= Remaining Principal?}
    CheckDebt -- No --> ErrDebt[/Throw ValueError: Overpayment rejected/]
    CheckDebt -- Yes --> RecordRepay[Update obligation remaining principal]
    
    AdjustBal --> CheckBudgets[Evaluate category spending against active budgets]
    DoubleEntry --> SaveLedger[(INSERT INTO records kind='transactions')]
    RecordRepay --> SaveLedger
    CheckBudgets --> SaveLedger
    SaveLedger --> RecalcOverview[Recalculate total net worth & runway days]
    RecalcOverview --> Done([Transaction Saved])
```

---

## Workflow 15: Dashboard Summaries

### Source-to-Flowchart Mapping Table
- **Function:** `presentation`
- **Source File:** `app/services/workspace_service.py` (Lines 8–45)

| Source Line | Source Operation | Flowchart Symbol | Flowchart Text |
|---|---|---|---|
| L8–L12 | Load normalized user state dictionary | Cylinder | Retrieve records for authenticated user |
| L13–L20 | Compute upcoming classes for today | Predefined Process | Filter `classSessions` matching current day |
| L21–L28 | Query top ranked priority tasks | Predefined Process | Call `task_service.ranking(state)` |
| L29–L35 | Calculate financial runway & daily spending | Predefined Process | Call `finance_service.overview(state)` |
| L36–L45 | Return aggregated dashboard presentation model | Input/Output | Render `dashboard/overview.html` |

```mermaid
flowchart TD
    Start([Start: GET /app Dashboard]) --> LoadState[(Load all user collections from records)]
    LoadState --> NormState[schema_service.normalize: Ensure V2 schema version]
    NormState --> TodayClasses[Filter today's class schedule & sort by start time]
    NormState --> TopTasks[task_service.ranking: Get top pending priority tasks]
    NormState --> FinOverview[finance_service.overview: Calculate net worth & runway]
    NormState --> StudySlots[planning_engine.recommend: Allocate study recommendations]
    TodayClasses --> Aggregate[Assemble unified presentation dictionary]
    TopTasks --> Aggregate
    FinOverview --> Aggregate
    StudySlots --> Aggregate
    Aggregate --> RenderDashboard[/Render dashboard/overview.html template/]
    RenderDashboard --> End([Student views personalized dashboard])
```
