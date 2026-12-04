# Test report — 2026-11-30

## Automated verification
Latest command: `.venv\Scripts\python.exe -m pytest -q -p no:cacheprovider`.
**114 passed in 6.86 seconds.** Initial continuation baseline: 109 passed.
Added regressions cover transaction edit identity and balance reversal, loan due-date preservation, SQLite rollback for invalid loan corrections and cross-user access, stable manual-class retries and metadata preservation, and local authentication/session persistence with Firebase prohibited. Changing a local password invalidates existing sessions.

## Actual browser verification
Isolated QA app: http://127.0.0.1:5001; database `instance/qa.sqlite3`; Firebase disabled. No production records used.
- Local signup, mandatory onboarding, real CHED institution autocomplete, Batangas State University / Alangilan Campus selection.
- Uploaded actual `C:/Users/Ken/Downloads/download.pdf` (same SHA256 as repository fixture).
- Extracted 18 meetings, 10 identified subjects plus one unresolved Sunday subject. Review correctly requested corrections. In this disposable account, used explicit QA course titles and corrected the unresolved code and first Monday start to 08:15.
- Confirmed 11 reviewed subjects / 18 meetings, weekly allowance 1000, final setup and dashboard calendar.
- Created a subject-linked task, edited its title and completed it.
- Created QA Wallet with opening 1000; expense 125.50 produced 874.50. Browser exposed a transaction edit retry-token bug; fixed and retested: expense 100.25 produced 899.75, removal restored 1000.
- Created weighted assessment 88 at 100% weight; edited to 90; dashboard displayed 90%.
- Restarted QA server preserving SQLite and session, then verified corrected ledger. Logged out and back in with local password; dashboard retained reviewed schedule (08:15), balance 1000 and grade 90%.

- Further browser checks: manual class created Sunday 14:00–15:00, edited to 14:15; project created, task linked to project, completed/open subtasks saved and reopened correctly.
- Responsive task page checked at 1440×900 and 768×1024; task dialog at 390×844. No page-width overflow observed; mobile dialog scrolls with Save/Cancel visible. Temporary viewport override reset.

## Limits and pending verification
Live Google OAuth, SMTP delivery and legacy Firebase migration require external configuration and were not exercised. Google sign-in remains implemented. Responsive task layouts were checked; all-page responsive certification remains pending. Loan UI, grade/task/class archive and all planner/commute combinations are not yet browser-certified. Backend tests are not substitutes for those checks.
Disconnected-browser queued sync and native Android app are not implemented. No claim of complete nationwide campus coverage or fully normalized module SQL schema.

## Resume milestone: archive integrity
Implemented explicit protection for active task dependencies, incomplete project tasks, wallet balances, unsettled wallet loans, linked savings goals and referenced commute locations. Archives retain history and update record timestamps. No schema or production database changes.
Modified: app/services/archive_service.py (new), app/routes/v2.py, tests/test_archive.py.
Automated verification: full suite result recorded in TEST_REPORT.md. Browser verification for these new guards remains pending.
Exact next task: browser-test loan/budget and archive workflows on isolated QA, then implement staged relational integrity migration and configurable grading/personal events. Do not repeat the baseline audit.

## Grading-policy milestone
Implemented per-subject user-defined passing thresholds and percentage/custom equivalents, with incomplete-weight handling and scale validation. Stored in existing userSettings records; no schema migration or production data alteration. Modified grading_service.py, v2.py, workspace_service.py, grades.html; added test_grading_policy.py.
Latest full suite: **122 passed in 10.29 seconds** (archive milestone: 116 passed). New policy browser verification is pending. Next: verify policy dialog and persistence in QA, then personal events and relational migration.

## Personal-event implementation checkpoint
Added owned, dated personal events with create/edit/archive controls on Academic Schedule, Asia/Manila times, class/event overlap rejection and planner exclusion. Existing records schema retained; personalEvents is an additional collection. No production database changes. Added event_service.py and tests/test_events.py; modified schema_service.py, archive_service.py, subject_service.py, workspace_service.py, routes/v2.py and schedule.html.
Grading browser test passed: 90% maps to user-configured 1.0 / Passing; policy reopened with all bands intact. Event browser verification pending. Latest completed suite before planner/reverse-conflict follow-up: 124 passed; rerun needed for follow-up.

## Staged database-integrity milestone
Added composite-owner foreign keys for task/project and dependency links, explicit retryable migration, SQLite backup command, count validation and rollback tests on a database copy. JSON remains authoritative during this stage; this is not full normalization. No production migration executed. New files: app/relational.py, scripts/migrate_task_integrity.py, tests/test_relational.py, docs/DATABASE_MIGRATION_STAGE1.md; database.py initializes empty integrity tables and synchronizes opted-in users during atomic writes. Legacy direct mutation compatibility remains a rollout gate.

## Browser and offline implementation checkpoint
Browser verified personal event create/edit (20:00 then 20:15), loan 300, partial repayment 100, rejection of 201 overpayment, final repayment 200, paid status and wallet restored to 1000. Budget create 500/edit 600/archive verified.
Implemented opt-in IndexedDB snapshot and durable task/event queue in a separate offline workspace. Added ownership-bound /api/v2/sync-context and /sync, stable operation receipts, version conflicts and read-only offline finance/schedule/grade snapshots. Logout clears local data; account mismatch clears snapshot. No financial mutations allowed offline. New files: sync_service.py, offline.js, offline-workspace.html, test_sync.py; modified v2.py, schema_service.py, dashboard/index.html, dashboard.js, sw.js. Actual disconnected-browser verification is NEXT and is not yet claimed. Start with Save offline workspace, stop isolated QA server, create task, refresh, restart and synchronize; verify SQLite and conflict/account-switch behavior.

## 2026-12-01 offline recovery checkpoint
Recovered interrupted browser tab 4 with backend stopped and one pending task. Added offline modification of existing task and a personal event; refresh retained all three queued operations and cached records. Reconnection persisted both tasks. Event exposed hidden form ID/version reset bug; fixed reset handling, retained rejected operation, explicitly recreated QA event and removed only superseded disposable operation. Verified SQLite contains exactly one each: QA offline refresh task, QA task edited while disconnected, QA offline appointment recovered. Queue now zero. Service-worker skipWaiting/clients.claim fixed stale shell; disconnected refresh succeeded without clearing storage.
Changes: offline.js adds reset fix, cross-tab write locks, transient authorization/server retry behavior, logout warning, queue export, broadcast clearing. offline-workspace.html marks financial snapshots potentially outdated. sw.js cache v4; dashboard.js checks pending operations before logout. sync_service.py now requires operation ID. Added API CSRF/ownership/session-expiry and archived/deleted-record tests. Latest full baseline 128 passed in 22.29s; targeted sync tests 4 passed in 0.39s after changes (full rerun pending).
NEXT: stop QA server again and verify fixed new event + task edit offline, real two-session conflict, backend restart persistence, logout/account-switch clearing. QA server session 49153, localhost5001. No production records changed. Do not repeat initial audit.

## 2026-12-01 offline milestone verified
Actual two-client conflict test: endpoint5001 stopped; queued task edit and a new event; endpoint5002 (same isolated QA SQLite) saved a newer task version. Offline refresh retained both operations. Reconnecting5001 rejected the stale task with an explicit conflict and retained it; resolving the disposable conflict in favor of the server allowed the event to synchronize. SQLite verified the newer task and event exactly once. New-record reset fix verified during the disconnected event flow. Logout on another5001 tab cleared IndexedDB and immediately removed all cached records from the already-open offline tab (BroadcastChannel). No financial changes queued. Second QA endpoint5002 stopped after test. Primary QA remains session97823.
Remaining offline caveats: multi-tab queue locks implemented but stress testing pending; pending-change logout confirmation/export implemented but its cancellation flow not yet browser-tested; account-switch and expired-session behavior has API tests but additional browser coverage remains. Offline scope is task title/deadline and event create/edit; finance, grades and schedules are snapshot-only. No native Android claim.
NEXT: finish staged migration cycle detection and legacy mutation integrity, then planner/commute/archive browser certification. Preserve production database. Full regression rerun after remaining fixes.

## 2026-12-01 Grades module redesign verification
- **Command**: `.\.venv\Scripts\python.exe -m pytest`
- **Result**: **138 passed in 9.97s** (including `tests/test_gradebook_v2.py` and `tests/test_grading_policy.py`).
- **Covered**:
  - Reusable grading templates (1.00-highest, higher-is-better, percentage, letter, pass/fail, custom; duplicate, default, archive, invalid boundaries).
  - Exact `Decimal` category weight validation (100% total, decimal weights like `12.5%`, 90%/110% rejection, duplicate name rejection, subject independence).
  - Raw-score assessment calculation (`45/50 = 90%`), `total_points` (`87%`, `13.05/15`), `equal_weight` (`86.67%`, `13.0/15`), `custom_weighted`, genuine zero scores, ungraded categories, invalid max/over-max score rejection.
  - Provisional current standing (`86.75%`) vs confirmed final grade, category renaming preservation, category deletion protection with explicit reassignment/archival.
  - Subject-aware target calculator (achievable, unachievable `>100%`, secured, no remaining weight, scale equivalents), legacy assessment migration with `legacyBackup`, ownership isolation, SQLite persistence across app restart, and `/app` + `/app/grades` rendering.
- **Browser status**: Pending interactive Chrome walkthrough (Chrome remote debugging not active in current session).

## 2026-12-01 Mobile-first UI & Finance Integrity verification
- **Command**: `.\.venv\Scripts\python.exe -m pytest`
- **Result**: **142 passed in 12.48s** (including `tests/test_finance_integrity_v2.py`).
- **Covered**:
  - Strict no-negative-wallet policy: negative opening balance, expense/transfer/loan/repayment overdraws, and income deletion driving a wallet negative are all rejected atomically.
  - Transfer accounting: same-wallet transfers rejected; valid transfers leave total liquid balance unchanged and are excluded from income/expense.
  - Funded budget allocation: rejects allocations exceeding available unallocated funds, excludes current budget when editing, releases reservations on archive, warns on overspending with explicit override, and tracks actual overspent amounts.
  - Savings goals (reserved & transfer modes), loan payable/receivable separation, allowance period duplicate guard, account isolation, SQLite rollback, and `/app/finances`, `/app/tasks`, `/app/grades` route rendering with mobile bottom nav.
- **Browser status**: Pending interactive multi-viewport Chrome QA (1440px, 1366px, 768px, 390px, 360px).

## 2026-12-01 Smart Commute & 12h Time Format verification
- **Command**: `.\.venv\Scripts\python.exe -m pytest`
- **Result**: **146 passed in 13.16s** (including `tests/test_smart_commute_v2.py` and updated `tests/test_routes.py`).
- **Covered**:
  - Global 12-hour AM/PM formatting (`07:00` -> `7:00 AM`, `12:00` -> `12:00 PM`, `00:00` -> `12:00 AM`, plus `24h` preference).
  - Chronological class sorting (3:00 PM renders before 5:00 PM on Overview).
  - Automatic campus resolution (BatStateU Alangilan vs Pablo Borbon, missing coordinates `needs_confirmation`, one-time confirmation), invalid coordinate rejection.
  - Next-class detection (online classes, cancelled occurrences, late arrival detection, campus vicinity detection), mocked Google Routes API traffic-aware departure (`1:10 PM` for `2:00 PM` class), routing failure stale fallback, notification deduplication, and `/app/commute` redirect.
- **External API note**: `GOOGLE_MAPS_API_KEY` is not set in local dev environment; live Google Routes API traffic was not exercised against Google servers (mocked in unit tests).

## 2026-12-01 Active Commute Session & Lifecycle verification
- **Command**: `.\.venv\Scripts\python.exe -m pytest`
- **Result**: **147 passed in 12.34s** (including `tests/test_smart_commute_v2.py::test_active_commute_session_lifecycle_persistence_and_guards`).
- **Covered**: Commute session creation in SQLite (`commuteSessions`), duplicate click prevention, invalid occurrence rejection, active session persistence across app restart, active UI rendering (`Commute in progress`, `I've arrived`, `End commute`), location/mode updates, user ownership isolation, arrival completion, invalid double-complete/cancel transitions, and commute cancellation.
- **External configuration**: `GOOGLE_MAPS_API_KEY` remains unset locally (`Manual estimate (API key unset)` is displayed accurately).

## 2026-12-01 Smart Commute Arrival Confirmation & State Management Regression Run
- **Command**: `.\.venv\Scripts\python.exe -m pytest`
- **Result**: **148 passed in 13.55s** (0 failed, 0 skipped).
- **Added/Updated Coverage (`tests/test_smart_commute_v2.py`)**:
  - Updated `test_active_commute_session_lifecycle_persistence_and_guards` for `status == 'arrived'` and idempotent duplicate `POST /api/v2/commute/arrive` (`200`, `duplicate: True`).
  - Added `test_arrival_persistence_same_campus_reuse_undo_accuracy_and_rounding` verifying arrived-state `/app` rendering (`Arrived at Campus` present, `#sc-start-trip` absent), `POST /api/v2/commute/undo-arrival`, `currentClass` in-progress detection, same-campus same-day reuse (`already_at_campus_same_day`), tomorrow's recurring class isolation, different-campus commute requirement, `212m` accuracy guard (`low_accuracy`), and unified `lateByMinutes == abs(arrivalMarginMinutes)` rounding.
- **Interactive browser QA**: Not executed in this session (Chrome remote debugging / `DevToolsActivePort` not active).

## 2026-12-01 Production PostgreSQL & Vercel Readiness Regression Run
- **Command**: `.\.venv\Scripts\python.exe -m pytest`
- **Result**: `155 passed, 1 skipped in 18.32s` (0 failed; `test_live_postgres_store_roundtrip` skipped pending `TEST_DATABASE_URL`).
- **Added Coverage (`tests/test_postgres_compat.py`)**:
  - `test_production_requires_database_url`: Verified `RuntimeError` when `PRODUCTION=True` without `DATABASE_URL`.
  - `test_sql_translation_handles_placeholders_email_and_pragmas`: Verified `?` -> `%s` outside quotes, `LOWER(email)`, `BEGIN`, and `PRAGMA` handling.
  - `test_postgres_schema_contains_required_tables_and_indexes`: Verified `schema_migrations`, `users_email_lower_idx`, `records`, `campus_locations`, `tasks_v2`.
  - `test_vercel_wsgi_entrypoint_imports_without_starting_server`: Verified `app.py` exports `app` and serves `/login` (`200`).

## 2026-12-01 UI/UX Redesign V3 Regression Run
- **Command**: `.\.venv\Scripts\python.exe -m pytest`
- **Result**: `156 passed, 1 skipped in 15.19s` (0 failed; `test_live_postgres_store_roundtrip` skipped pending `TEST_DATABASE_URL`).
- **Added Coverage (`tests/test_smart_commute_v2.py`)**:
  - `test_v3_redesign_delete_terminology_and_module_views`: Verified removal of duplicate `#btn-add-class`, presence of `#manage-subjects-modal`, `#sched-add-sheet`, `#task-filter-modal`, `#trash-modal`, `completed` tab (no `archived` tab), `.v3-progress-strip` in Planner, `#ai-chat-feed` in AI, `#an-panel-academics` in Analytics, and `#settings-commute-modal` in Settings.

## 2026-12-01 UI V3 Refinement Regression Run
- **Command**: `.\.venv\Scripts\python.exe -m pytest`
- **Result**: `156 passed, 1 skipped in 24.05s` (0 failed; `test_live_postgres_store_roundtrip` skipped pending `TEST_DATABASE_URL`).
- **Verified**: `duration_hm` (`81` -> `1h 21m`), `#trip-details-modal` on `/app`, `Fare logged · ₱24.00` compact confirmation, and explicit `/api/v2/commute/link-expense` reconciliation (rejecting non-transportation expenses).

## 2026-12-01 Mobile Shell, Deduplication & Multi-Viewport Playwright QA
- **Pytest**: `158 passed, 2 skipped in 11.29s` (added P4/P5 deduplication, UTC vs `+08:00` Recent Activity epoch sorting, and `short_date` assertions in `tests/test_smart_commute_v2.py`).
- **Playwright Chromium QA (`360×800`, `390×844`, `430×932`, `768×1024`, `1440×900`)**:
  - `docOverflow: false` across all 20 viewport × route checks (`/app`, `/app/schedule`, `/app/tasks`, `/app/finances`).
  - `430×932` measured `bodyWidth: 430`, `heroWidth: 398` (`16px` side padding), `topbarFixed: true`, `navVisible: true`.
  - Visual screenshots inspected: fixed topbar at top, fixed bottom nav at bottom, December 2026 calendar dates accurate (`Mon 30`, `Tue 1`, ..., `Sun 6`).

## 2026-12-01 Mobile UI V2 & Transaction Timestamp Regression Run
- **Command**: `.\.venv\Scripts\python.exe -m pytest`
- **Result**: `151 passed in 20.56s` (0 failed, 0 skipped).
- **Added Coverage (`tests/test_smart_commute_v2.py`)**:
  - `test_mobile_ui_v2_shell_schedule_overview_and_tx_timestamps`: Verified `#mobile-more-sheet`, removal of `Tasks & Deadlines`, `CLASS IN PROGRESS`, and `#btn-add-transaction` redundancies, mobile Schedule daily agenda (`#sched-agenda-panel`, `.day-strip`, `#class-detail-modal`), deterministic newest-first transaction ordering across same-day transactions (`2:30 PM` before `9:00 AM` before `2025-10-01`), unfabricated legacy timestamps (`timeLabel == ''`), and timestamp preservation after `transaction-revise` across app restart.
- **Interactive browser QA**: Not executed in this session (Chrome remote debugging / `DevToolsActivePort` not active).

## 2026-12-01 Production PostgreSQL & Vercel Readiness Regression Run
- **Command**: `.\.venv\Scripts\python.exe -m pytest`
- **Result**: `155 passed, 1 skipped in 18.32s` (0 failed; `test_live_postgres_store_roundtrip` skipped pending `TEST_DATABASE_URL`).
- **Added Coverage (`tests/test_postgres_compat.py`)**:
  - `test_production_requires_database_url`: Verified `RuntimeError` when `PRODUCTION=True` without `DATABASE_URL`.
  - `test_sql_translation_handles_placeholders_email_and_pragmas`: Verified `?` -> `%s` outside quotes, `LOWER(email)`, `BEGIN`, and `PRAGMA` handling.
  - `test_postgres_schema_contains_required_tables_and_indexes`: Verified `schema_migrations`, `users_email_lower_idx`, `records`, `campus_locations`, `tasks_v2`.
  - `test_vercel_wsgi_entrypoint_imports_without_starting_server`: Verified `app.py` exports `app` and serves `/login` (`200`).

## 2026-12-01 UI/UX Redesign V3 Regression Run
- **Command**: `.\.venv\Scripts\python.exe -m pytest`
- **Result**: `156 passed, 1 skipped in 15.19s` (0 failed; `test_live_postgres_store_roundtrip` skipped pending `TEST_DATABASE_URL`).
- **Added Coverage (`tests/test_smart_commute_v2.py`)**:
  - `test_v3_redesign_delete_terminology_and_module_views`: Verified removal of duplicate `#btn-add-class`, presence of `#manage-subjects-modal`, `#sched-add-sheet`, `#task-filter-modal`, `#trash-modal`, `completed` tab (no `archived` tab), `.v3-progress-strip` in Planner, `#ai-chat-feed` in AI, `#an-panel-academics` in Analytics, and `#settings-commute-modal` in Settings.

## 2026-12-01 UI V3 Refinement Regression Run
- **Command**: `.\.venv\Scripts\python.exe -m pytest`
- **Result**: `156 passed, 1 skipped in 24.05s` (0 failed; `test_live_postgres_store_roundtrip` skipped pending `TEST_DATABASE_URL`).
- **Verified**: `duration_hm` (`81` -> `1h 21m`), `#trip-details-modal` on `/app`, `Fare logged · ₱24.00` compact confirmation, and explicit `/api/v2/commute/link-expense` reconciliation (rejecting non-transportation expenses).

## 2026-12-01 Mobile Shell, Deduplication & Multi-Viewport Playwright QA
- **Pytest**: `158 passed, 2 skipped in 11.29s` (added P4/P5 deduplication, UTC vs `+08:00` Recent Activity epoch sorting, and `short_date` assertions in `tests/test_smart_commute_v2.py`).
- **Playwright Chromium QA (`360×800`, `390×844`, `430×932`, `768×1024`, `1440×900`)**:
  - `docOverflow: false` across all 20 viewport × route checks (`/app`, `/app/schedule`, `/app/tasks`, `/app/finances`).
  - `430×932` measured `bodyWidth: 430`, `heroWidth: 398` (`16px` side padding), `topbarFixed: true`, `navVisible: true`.
  - Visual screenshots inspected: fixed topbar at top, fixed bottom nav at bottom, December 2026 calendar dates accurate (`Mon 30`, `Tue 1`, ..., `Sun 6`).

## 2026-12-01 Global Offline Header & Commute Expense Linking Regression Run
- **Command**: `.\.venv\Scripts\python.exe -m pytest`
- **Result**: `150 passed in 15.68s` (0 failed, 0 skipped).
- **Added Coverage (`tests/test_smart_commute_v2.py`)**:
  - `test_header_offline_popover_and_no_permanent_footer`: Verified `#sync-status`, `#sync-popover`, and `#enable-offline` are in the shared header across `/app`, `/app/tasks`, `/app/finances`, `/app/grades`, and `/app/settings`, and the permanent bottom `<div class="notice">` footer is removed.
  - `test_commute_expense_linking_duplicate_guard_edit_void_and_rollback`: Verified insufficient wallet balance rollback, funded budget warning guard, atomic `commuteSessionId` linkage, Overview `Transportation expense logged` confirmation + hidden `#sc-open-expense-modal`, descriptive Recent Activity (`Transportation expense — ₱25.00`), idempotent retry vs duplicate rejection, cross-user isolation, transaction edit propagation (`PHP 35.00`), voiding reset & re-logging, and independent expense logging for separate commute sessions.
- **Interactive browser QA**: Not executed in this session (Chrome remote debugging / `DevToolsActivePort` not active).

## 2026-12-01 Production PostgreSQL & Vercel Readiness Regression Run
- **Command**: `.\.venv\Scripts\python.exe -m pytest`
- **Result**: `155 passed, 1 skipped in 18.32s` (0 failed; `test_live_postgres_store_roundtrip` skipped pending `TEST_DATABASE_URL`).
- **Added Coverage (`tests/test_postgres_compat.py`)**:
  - `test_production_requires_database_url`: Verified `RuntimeError` when `PRODUCTION=True` without `DATABASE_URL`.
  - `test_sql_translation_handles_placeholders_email_and_pragmas`: Verified `?` -> `%s` outside quotes, `LOWER(email)`, `BEGIN`, and `PRAGMA` handling.
  - `test_postgres_schema_contains_required_tables_and_indexes`: Verified `schema_migrations`, `users_email_lower_idx`, `records`, `campus_locations`, `tasks_v2`.
  - `test_vercel_wsgi_entrypoint_imports_without_starting_server`: Verified `app.py` exports `app` and serves `/login` (`200`).

## 2026-12-01 UI/UX Redesign V3 Regression Run
- **Command**: `.\.venv\Scripts\python.exe -m pytest`
- **Result**: `156 passed, 1 skipped in 15.19s` (0 failed; `test_live_postgres_store_roundtrip` skipped pending `TEST_DATABASE_URL`).
- **Added Coverage (`tests/test_smart_commute_v2.py`)**:
  - `test_v3_redesign_delete_terminology_and_module_views`: Verified removal of duplicate `#btn-add-class`, presence of `#manage-subjects-modal`, `#sched-add-sheet`, `#task-filter-modal`, `#trash-modal`, `completed` tab (no `archived` tab), `.v3-progress-strip` in Planner, `#ai-chat-feed` in AI, `#an-panel-academics` in Analytics, and `#settings-commute-modal` in Settings.

## 2026-12-01 UI V3 Refinement Regression Run
- **Command**: `.\.venv\Scripts\python.exe -m pytest`
- **Result**: `156 passed, 1 skipped in 24.05s` (0 failed; `test_live_postgres_store_roundtrip` skipped pending `TEST_DATABASE_URL`).
- **Verified**: `duration_hm` (`81` -> `1h 21m`), `#trip-details-modal` on `/app`, `Fare logged · ₱24.00` compact confirmation, and explicit `/api/v2/commute/link-expense` reconciliation (rejecting non-transportation expenses).

## 2026-12-01 Mobile Shell, Deduplication & Multi-Viewport Playwright QA
- **Pytest**: `158 passed, 2 skipped in 11.29s` (added P4/P5 deduplication, UTC vs `+08:00` Recent Activity epoch sorting, and `short_date` assertions in `tests/test_smart_commute_v2.py`).
- **Playwright Chromium QA (`360×800`, `390×844`, `430×932`, `768×1024`, `1440×900`)**:
  - `docOverflow: false` across all 20 viewport × route checks (`/app`, `/app/schedule`, `/app/tasks`, `/app/finances`).
  - `430×932` measured `bodyWidth: 430`, `heroWidth: 398` (`16px` side padding), `topbarFixed: true`, `navVisible: true`.
  - Visual screenshots inspected: fixed topbar at top, fixed bottom nav at bottom, December 2026 calendar dates accurate (`Mon 30`, `Tue 1`, ..., `Sun 6`).

## 2026-12-01 Mobile UI V2 & Transaction Timestamp Regression Run
- **Command**: `.\.venv\Scripts\python.exe -m pytest`
- **Result**: `151 passed in 20.56s` (0 failed, 0 skipped).
- **Added Coverage (`tests/test_smart_commute_v2.py`)**:
  - `test_mobile_ui_v2_shell_schedule_overview_and_tx_timestamps`: Verified `#mobile-more-sheet`, removal of `Tasks & Deadlines`, `CLASS IN PROGRESS`, and `#btn-add-transaction` redundancies, mobile Schedule daily agenda (`#sched-agenda-panel`, `.day-strip`, `#class-detail-modal`), deterministic newest-first transaction ordering across same-day transactions (`2:30 PM` before `9:00 AM` before `2025-10-01`), unfabricated legacy timestamps (`timeLabel == ''`), and timestamp preservation after `transaction-revise` across app restart.
- **Interactive browser QA**: Not executed in this session (Chrome remote debugging / `DevToolsActivePort` not active).

## 2026-12-01 Production PostgreSQL & Vercel Readiness Regression Run
- **Command**: `.\.venv\Scripts\python.exe -m pytest`
- **Result**: `155 passed, 1 skipped in 18.32s` (0 failed; `test_live_postgres_store_roundtrip` skipped pending `TEST_DATABASE_URL`).
- **Added Coverage (`tests/test_postgres_compat.py`)**:
  - `test_production_requires_database_url`: Verified `RuntimeError` when `PRODUCTION=True` without `DATABASE_URL`.
  - `test_sql_translation_handles_placeholders_email_and_pragmas`: Verified `?` -> `%s` outside quotes, `LOWER(email)`, `BEGIN`, and `PRAGMA` handling.
  - `test_postgres_schema_contains_required_tables_and_indexes`: Verified `schema_migrations`, `users_email_lower_idx`, `records`, `campus_locations`, `tasks_v2`.
  - `test_vercel_wsgi_entrypoint_imports_without_starting_server`: Verified `app.py` exports `app` and serves `/login` (`200`).

## 2026-12-01 UI/UX Redesign V3 Regression Run
- **Command**: `.\.venv\Scripts\python.exe -m pytest`
- **Result**: `156 passed, 1 skipped in 15.19s` (0 failed; `test_live_postgres_store_roundtrip` skipped pending `TEST_DATABASE_URL`).
- **Added Coverage (`tests/test_smart_commute_v2.py`)**:
  - `test_v3_redesign_delete_terminology_and_module_views`: Verified removal of duplicate `#btn-add-class`, presence of `#manage-subjects-modal`, `#sched-add-sheet`, `#task-filter-modal`, `#trash-modal`, `completed` tab (no `archived` tab), `.v3-progress-strip` in Planner, `#ai-chat-feed` in AI, `#an-panel-academics` in Analytics, and `#settings-commute-modal` in Settings.

## 2026-12-01 UI V3 Refinement Regression Run
- **Command**: `.\.venv\Scripts\python.exe -m pytest`
- **Result**: `156 passed, 1 skipped in 24.05s` (0 failed; `test_live_postgres_store_roundtrip` skipped pending `TEST_DATABASE_URL`).
- **Verified**: `duration_hm` (`81` -> `1h 21m`), `#trip-details-modal` on `/app`, `Fare logged · ₱24.00` compact confirmation, and explicit `/api/v2/commute/link-expense` reconciliation (rejecting non-transportation expenses).

## 2026-12-01 Mobile Shell, Deduplication & Multi-Viewport Playwright QA
- **Pytest**: `158 passed, 2 skipped in 11.29s` (added P4/P5 deduplication, UTC vs `+08:00` Recent Activity epoch sorting, and `short_date` assertions in `tests/test_smart_commute_v2.py`).
- **Playwright Chromium QA (`360×800`, `390×844`, `430×932`, `768×1024`, `1440×900`)**:
  - `docOverflow: false` across all 20 viewport × route checks (`/app`, `/app/schedule`, `/app/tasks`, `/app/finances`).
  - `430×932` measured `bodyWidth: 430`, `heroWidth: 398` (`16px` side padding), `topbarFixed: true`, `navVisible: true`.
  - Visual screenshots inspected: fixed topbar at top, fixed bottom nav at bottom, December 2026 calendar dates accurate (`Mon 30`, `Tue 1`, ..., `Sun 6`).


## 2026-12-01 Neon deployment compatibility revision (verification pending)

- Pooled runtime / unpooled schema initialization separated; runtime no longer runs DDL. Schema version 2 adds task integrity compatibility and durable private attachments. SQL upserts, dictionary-row counts, duplicate identity errors, and rate-limit locking support PostgreSQL.
- Migration script cannot import SQLite records. Local SQLite remains the default even if Neon URLs are saved. Google sign-in retained; service-account JSON supported in token verification; legacy Firestore import disabled by default. SMTP_PASSWORD and APP_BASE_URL are the canonical reset settings.
- Vercel build publishes static assets and initializes schema/public directory only. Python 3.12, production secure cookies, and a 4 MiB upload cap are configured. See DEPLOYMENT.md for exact environment names and provider setup.
- Local regression: **158 passed, 2 skipped in 18.21s**. Both skips require TEST_DATABASE_URL on a disposable separate Neon endpoint. The WSGI test uses a temporary SQLite database and never opens personal records.
- Live connection/schema/build verification is pending: the workspace .env exists but is empty at the latest check. No production writes or personal-data import performed. No GitHub push yet; external Google/SMTP end-to-end tests remain pending.
- Audited all 4 fetched published commits (457 unique blob/path pairs): no private-key, credential-bearing PostgreSQL URL, or GitHub-token pattern matches. The private tests/fixtures/download.pdf was already in origin/main history. Removed it from current tracking while retaining the local file; historical removal requires separately authorized history rewriting. No new private data is staged. Pattern scanning is not a guarantee that arbitrary secrets are absent.


## 2026-12-01 Production routing correction

Live baseline: /, /login, /signup, /app and /api/v2/state all returned HTML 404 while static CSS, manifest and service worker returned 200. Flask's URL map already contained all routes. The rewrite to /server.py discarded the original path; removed it and selected native framework=flask (server.py is supported). No duplicate Flask routes or security bypass added.

Added HTTPS production-entrypoint regressions covering landing/auth, registration and login, onboarding enforcement, dashboard refreshes, API auth/404s, static assets, service worker and manifest. Fixed PostgreSQL instr/percent-literal adaptation and replaced SQLite-only upload rowid ordering with a migration-added timestamp (schema v3); existing uploads and records are retained. Both existing Neon endpoints passed read-only connectivity checks. Live post-deployment verification will be recorded after deployment.

Live follow-up: registration and full onboarding succeeded, but dashboard GET exceeded the 45-second HTTP test timeout. Found one Neon connection per collection in read_state; replaced with one owner-scoped snapshot query. Isolation/query-count regression added. Rechecking the deployed dashboard after this correction.


## 2026-12-02 resumed production checkpoint
- Commit 7789d8c is committed, pushed to main and successfully deployed by Vercel; working tree was clean on resume. No interrupted changes were lost.
- Single-query owner-scoped read_state optimization and query-count/isolation regression are present. Latest full suite: 163 passed, 2 isolated-PostgreSQL tests skipped.
- Live HTTP checks completed: all nine dashboard modules and API state returned 200 on navigation and repeat GET; logout redirects to login; fresh session/password login retained the imported synthetic schedule. Earlier live registration and full mandatory onboarding also passed. Browser landing-to-login navigation was verified.
- Next: browser module interactions, actual persistent synthetic academic/grade/finance/commute operations, measured cold/warm timings, offline and mobile checks. No destructive production tests, personal-data imports, database resets, or Android work.
- Per-request timings/connection counts and external integration checks are not yet established. HTTP route checks alone are not claimed as full browser functionality verification.


### Request-scoped connection milestone (2026-12-02, pending commit)
Observed live baseline on 7789d8c: dashboard 9590 ms / 9266 ms; state API 7088 ms (client wall time). Browser verified authenticated overview, notifications, imported schedule, Manage Subjects, and creation of a task with two subtasks. No console errors observed on overview.
Implemented one PostgreSQL connection per request with independent transaction contexts and nested savepoints; teardown closes connections. Added privacy-safe Server-Timing measurements for app init, first-instance request, connection/query timing and counts. No SQL or credentials are logged. Added request-isolation, rollback-boundary and telemetry tests. Next: deploy and measure, then continue browser/finance/grade/commute/offline checks.


### Changed-record write milestone (2026-12-02)
fa159a2 is pushed and Vercel-deployed. Live state request measured 4346 ms wall / 4061.56 ms app / 1359 ms connection / 1351.23 ms SQL, 1 connection and 6 instrumented SQL statements. Task writes measured 11929–12557 ms wall with 42–43 statements because atomic_v2 rewrote unchanged records. Updated both SQL stores to persist only changed records while retaining full validation and one atomic transaction. Latest suite: 166 passed, 2 skipped (101.37s on a busy local host).
Browser at 390x844 verified no horizontal overflow, retained top/bottom shell, module navigation, and grade standing 84% (quiz 90% at 40% -> 36 points; exam 80% at 60% -> 48 points), no grade console errors. Live synthetic wallet income/expense/transfer passed; insufficient funds and unfunded budget rejected. Commute/persistence/offline checks remain in progress. Next: deploy changed-record writes and finish remaining verification.


## 2026-12-04 urgent authentication repair (local verified)

- Local server uses SQLite, not Neon. Secure ignored backup: `instance/backups/auth-before-20261204-143811.sqlite3`. Compared every original users/records/uploads row against the backup: all 18 users, 178 records and 2 uploads unchanged. No personal data imported or accounts deleted.
- Root causes in code: Firebase UID/email precheck ran before stable Google identity resolution; missing local passwords triggered Firebase fallback by default; frontend did not coordinate password/Google submissions. Password login now remains local by default. Explicit legacy import remains opt-in.
- Added transactional identity resolution preserving the original internal UID. Existing Google provider subject can recover after a Firebase UID change. Email matches alone cannot claim an account; linking requires a verified recent Google token and the original local password. Different linked identities are rejected. Recovery UI supports password proof, recovery links and cancel; stale errors clear and concurrent submits are guarded.
- Actual Firebase admin lookup succeeded using local application-default credentials. The inspected existing Google account currently has the same Firebase UID and stable Google subject; a recreated UID is a tested scenario, not a confirmed diagnosis for that account.
- Full regression: **174 passed, 2 skipped in 24.36s**. Skips require an isolated PostgreSQL test database. Google token exchange/linking/recovery tests mock Firebase verification; these are not evidence of a live browser OAuth success. PostgreSQL SQL adapter supports the transactional statements used; live destructive PostgreSQL tests were not run.
- Real browser: normal disposable local signup, mandatory onboarding, synthetic PDF upload/confirmation, Overview, Academic Schedule, Tasks & Projects, Grades, Finances, logout, incorrect password, stale-error clearing and successful password login passed. Restarted Flask and reloaded the authenticated dashboard: session and imported schedule retained.
- Presentation procedure: run `.venv/Scripts/python.exe run.py` from the repository; open http://127.0.0.1:5000/login. Disposable credentials are in ignored `instance/presentation-qa-account.json`; synthetic schedule is `instance/presentation-synthetic-schedule.pdf`. Use the local password method. The account has completed onboarding and its dashboard is ready.
- Live Google browser sign-in also passed: the normal Google popup completed backend verification and opened the existing account dashboard with its original records. All original database rows were rechecked unchanged after this login. Secure linking and recreated-UID recovery are covered by automated tests; the interactive linking form has not been exercised with a second real Google account. Production OAuth configuration is unchanged. SMTP recovery delivery and isolated Neon regression are not newly verified.


Deployment follow-up: commits 91aa8ec and 766cd64 pushed to main; Vercel status success. Actual deployed auth.js contains the correction. HTTPS landing/login/signup returned 200; the existing synthetic QA account logged in with its password and reached /app. Overview, schedule, tasks, grades, finances and /api/v2/state returned 200. Static CSS, the actual manifest /static/manifest.json and /sw.js returned 200. A nonexistent URL returned 404. No production records reset, imported or deleted. Live Google browser success was verified locally, not repeated on production.
