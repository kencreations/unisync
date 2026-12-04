# Development handover — 2026-11-30

## Current checkpoint
Continuing approved development, not a new application. No database reset or user-record deletion. Latest user supplied actual sample: `C:/Users/Ken/Downloads/download.pdf` (142,986 bytes). Repository also contains `tests/fixtures/download.pdf` with matrix-parser regressions.

## Completed this continuation
- Baseline: 109 pytest tests passed before this continuation's repairs.
- Removed Firebase remote lookup from local registration. Local signup/password hashing/SQLite session flow now functions with `FIREBASE_WEB={}`.
- Replaced corrupt nested/duplicate task, schedule, finance, grade and commute forms with shared Jinja dialog macros, retaining purple/mint design and weekly calendar.
- Replaced conflicting dashboard event handlers with one backend submit handler, record editing, archive, task completion, schedule/receipt review and financial corrections.
- Added `revise_transaction` and `/api/v2/transaction-revise`: atomic balance corrections, voided history and protection against deleting repaid loans or reducing principal below repayments. Further regression coverage pending.
- Added backend grade target endpoint, subject weight validation and corrected cross-subject dashboard average.
- Settings allowance now uses integer-centavo preference validation. Removed false Firestore-offline claim.

## Browser and runtime
QA app: `instance/qa_server.py`, localhost:5001, isolated `instance/qa.sqlite3`, Firebase disabled. Production `instance/unisync.sqlite3` remains untouched. Browser is signed into disposable qa.nov30@example.test, currently on Tasks & Projects. Actual sample upload, review/edit, 18-meeting confirmation, onboarding completion, task create/edit/complete, ledger create/edit/remove, grade create/edit, logout/login and restart persistence are verified. See TEST_REPORT.md for exact evidence.

## Further fixes and latest tests
- Fixed ledger edit form retry token replacing original transaction ID; preserves history and loan due dates, releases replaced receipts.
- Removed duplicated final-onboarding review summary and links.
- Static service worker cache version bumped; assets refresh from network with cached fallback.
- Native sessions track password credential version, invalidating prior sessions after reset or account removal. Existing unversioned local sessions must sign in once after upgrade.
- Fixed manual class creation with stable client IDs; retries remain idempotent, partial edits retain instructor/term metadata.
- Latest automated suite: **114 passed**. Added actual SQLite rollback and ownership tests.

## Important remaining work
1. Browser-test class archive, loan/budget forms, grade/task archive and all planner/commute flows. Manual class create/edit and project/subtask save/reopen now passed.
2. Expand responsive checks beyond Tasks & Projects. Desktop/tablet tasks and mobile task dialog passed.
3. Restored project/subtask/dependency controls and calendar-card editing hook. Configurable institution grading and personal-event UI remain gaps. Dependency UI and calendar-card click need further browser verification.
4. Live Google/SMTP and legacy migration are unverified; do not simulate successful integrations.
5. Module records remain per-user JSON rows with service-level reference validation; no full normalized SQL migration claim. Offline queued browser synchronization and native Android are absent.
6. FUNCTION_REFERENCE.md regenerated from current AST; older flowchart guide explicitly flags historical line ranges. TEST_REPORT.md is authoritative for current test status.

## Commands
`.venv\Scripts\python.exe -m pytest -q -p no:cacheprovider`
`.venv\Scripts\python.exe instance/qa_server.py`
Production entry: `run.py`. Preserve databases and existing changes.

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

## 2026-12-01 Grades module redesign milestone
Redesigned `/app/grades` into a subject-based academic gradebook connected to Flask and SQLite (`records` table), preserving all existing databases and offline sync work.
- **Modified files**: `app/services/schema_service.py` (added `gradingTemplates` collection), `app/services/archive_service.py` (added `gradingTemplates` archive support), `app/services/grading_service.py` (starter & custom grading templates, exact `Decimal` 100% category weight validation, category deletion protection, raw-score assessment entry with backend percentage calculation, `total_points` / `equal_weight` / `custom_weighted` methods, provisional standing vs confirmed final grade, subject-aware target calculator, legacy migration with backup), `app/routes/v2.py` (`grading-template`, `grading-template-duplicate`, `grading-template-default`, `grades`, `grades-migrate-legacy`, `/grade-target`, `/grades/overview`), `app/services/workspace_service.py`, `app/routes/workspace.py`, `app/templates/dashboard/index.html`, `app/templates/dashboard/grades.html`, `app/static/js/dashboard.js`, `app/static/js/grades.js` (new), `app/static/css/base.css`, `tests/test_gradebook_v2.py` (new).
- **Automated verification**: **138 passed in 9.97s** (`pytest`), including 5 new comprehensive unit & SQLite integration tests in `tests/test_gradebook_v2.py`.
- **Browser verification**: Live Flask server running at `http://127.0.0.1:5000`; interactive browser walkthrough on `/app/grades` pending Chrome remote debugging.
- **Exact next task**: Complete interactive browser checklist (Section 19) on `/app/grades` using an isolated QA account.

## 2026-12-01 Mobile-first UI & Complete Finances Redesign milestone
Implemented mobile-first navigation, strict financial integrity backend, complete personal-finance UI redesign, Tasks & Projects redesign, and Grades responsive polish.
- **Modified/New files**: `app/templates/components/sidebar.html` (mobile bottom nav + More drawer + backdrop), `app/static/js/ui.js`, `app/static/css/base.css` (mobile bottom sheets, 2-col stats, finance hero/wallet cards/tabs, compact tasks/grades responsive rules), `app/services/finance_service.py` (no-negative-wallet policy, funded budget allocation & `available_unallocated_cents`, budget overspend warning/override, savings contribute/withdraw, allowance period & duplicate guard, category/wallet analytics, atomic revision/reversal protection), `app/routes/v2.py` (`savings-contribute`, `savings-withdraw`, `receive-allowance`), `app/services/workspace_service.py`, `app/templates/dashboard/finances.html`, `app/static/js/finances.js` (new — 7 finance tabs, balance visibility toggle, dynamic transaction form clearing hidden fields + live balance preview, wallet detail modal, date-grouped filtered transaction history), `app/templates/dashboard/tasks.html` (compact summary, Tasks/Projects/Archived tabs, overdue/today/upcoming/no-date grouping, natural priority labels, project progress & detail modal), `app/templates/dashboard/grades.html` + `app/static/js/grades.js` (deduplicated heading/badge, mobile collapsed category toggle), `tests/test_finance_integrity_v2.py` (new).
- **Automated verification**: **142 passed in 12.48s** (`pytest`), including 4 new comprehensive finance integrity & UI route tests.
- **Browser verification**: Live Flask server running at `http://127.0.0.1:5000`; interactive multi-viewport browser QA (1440px, 1366px, 768px, 390px, 360px) pending Chrome remote debugging.
- **Exact next task**: Run interactive browser QA across `/app/finances`, `/app/tasks`, and `/app/grades` at desktop, tablet, and mobile viewports.

## 2026-12-01 Smart Commute Overview & Global 12h AM/PM milestone
Removed standalone Commute Planner navigation, integrated Smart Commute into Overview, moved Commute Settings to Settings, and standardized 12-hour AM/PM time formatting + chronological schedule sorting.
- **Modified/New files**: `app/services/calendar_service.py` (`format_time_ampm`, `format_time_range_ampm`), `app/static/js/time_format.js` (new), `app/__init__.py` (removed `commute` from `nav`, registered `ampm`/`ampm_range` filters), `app/database.py` (`campus_locations` table), `app/services/commute_service.py` (campus resolution, Google Maps Routes API v2 integration with `GOOGLE_MAPS_API_KEY` env var, throttling/cache, vicinity detection, status intelligence, deduplicated notifications), `app/services/workspace_service.py` (chronological class sorting), `app/routes/workspace.py` (`/app/commute` -> `/app#smart-commute` redirect), `app/routes/v2.py` (`/commute/estimate`, `/commute/prefs`, `/commute/confirm-campus`, `/commute/notifications/read`, `/push/subscribe`), `app/routes/api.py` (`time_format` preference), `app/templates/dashboard/overview.html`, `app/static/js/smart_commute.js` (new), `app/templates/dashboard/settings.html`, `app/templates/dashboard/index.html`, `app/templates/dashboard/schedule.html`, `app/templates/dashboard/planner.html`, `app/templates/dashboard/ai.html`, `app/static/sw.js` (cache v5 + push listener), `app/static/css/base.css`, `tests/test_routes.py`, `tests/test_smart_commute_v2.py` (new).
- **External API requirement**: Live traffic routing requires `GOOGLE_MAPS_API_KEY` in server environment; when unset, clearly displays manual/fallback mode without fabricating traffic.
- **Automated verification**: **146 passed in 13.16s** (`pytest`).
- **Browser verification**: Live Flask server running at `http://127.0.0.1:5000`; interactive Chrome QA pending Chrome remote debugging.
- **Exact next task**: Complete interactive browser checklist across Overview Smart Commute, Settings, and 12h AM/PM time displays.

## 2026-12-01 Active Commute Tracking & Session Persistence milestone
Diagnosed and fixed the nonfunctional "On the way" button and geolocation state regressions.
- **Root cause**: `#sc-start-trip` previously only toggled `activeTripSessionId` in `userSettings['commute-prefs']` with no persistent `commuteSessions` table/collection, no active trip UI, no arrival/cancel endpoints, and geolocation errors immediately overwrote valid coordinates with `Unavailable`. `GOOGLE_MAPS_API_KEY` is unset in the local environment, so live traffic routing falls back to user-configured manual duration.
- **Modified files**: `app/services/schema_service.py` (added `commuteSessions`), `app/services/commute_service.py` (`start_commute_session`, `get_active_commute_session`, `update_commute_session`, `complete_commute_session`, `cancel_commute_session`, arrival margin calculations, departure reminder suppression on active commute), `app/routes/v2.py` (`/commute/start`, `/commute/active`, `/commute/update`, `/commute/arrive`, `/commute/cancel`), `app/templates/dashboard/overview.html` (active commute interface, removed `Campus Coordinates` card, expandable route map, optional post-commute fare logging modal), `app/static/js/smart_commute.js` (single `watchPosition` lifecycle, last-known location retention in `sessionStorage`, button loading/error states, stop tracking on arrival/cancel/logout), `tests/test_smart_commute_v2.py`.
- **Automated verification**: **147 passed in 12.34s** (`pytest`).
- **Browser verification**: Live Flask server running at `http://127.0.0.1:5000`; interactive browser QA pending Chrome remote debugging.
- **Exact next task**: Exercise the 22-step Section 16 browser QA workflow on `/app` using an isolated QA account.

### 2026-12-01 Smart Commute Arrival Confirmation & Lifecycle State Management
- **Root cause fixed**: `complete_commute_session()` previously saved `status = 'completed'`, while `build_smart_commute()` only checked `get_active_commute_session()` (`status == 'in_progress'`). Confirming arrival caused `/app` to fall back to the pre-departure planning interface (`At risk of being late` / `I'm on my way`). Additionally, `next_classes()` skipped currently in-progress classes, location accuracy treated `<= 250m` as accurate, and integer floor division (`// 60`) caused 1-minute ETA/lateness mismatches.
- **Modified files**:
  - `app/services/commute_service.py`: Added `current_in_progress_class()`, `find_arrived_session()`, `find_same_campus_arrival_today()`, `_location_state_label()`, and `undo_arrival_session()`. Updated `complete_commute_session()` to persist `status = 'arrived'` idempotently, store arrival metrics, and invalidate pre-departure notifications for the occurrence. Updated `build_smart_commute()` to return `currentClass`, enforce `<= 150m` accuracy for automatic campus arrival, honor per-session `campusId`, reuse same-campus arrivals for same-day classes (`already_at_campus_same_day`), and unify rounding (`round(...)`).
  - `app/routes/v2.py`: Passed `profile=g.profile` to `complete_commute_session()` in `POST /api/v2/commute/arrive` and added `POST /api/v2/commute/undo-arrival`.
  - `app/templates/dashboard/overview.html` & `app/static/js/smart_commute.js`: Added the `CLASS IN PROGRESS` banner, dedicated **Arrived at Campus** card (hiding pre-departure ETA / `I'm on my way` controls), `#sc-undo-arrival` ("Correct arrival status") handler, and `<= 50m` Precise / `<= 150m` Approximate / `> 150m` Low accuracy labels.
- **Automated verification**: **148 passed in 13.55s** (`pytest`).
- **Browser verification**: Live Flask server restarted at `http://127.0.0.1:5000`; interactive Chrome QA pending Chrome remote debugging.

### 2026-12-01 Global Offline Header Popover & Commute Expense Linking
- **Root causes fixed**:
  1. **Offline footer layout**: `app/templates/dashboard/index.html` rendered `<div class="notice">` inside `{% block scripts %}` outside `<div class="app-layout">`, causing it to extend full-width underneath the fixed desktop sidebar and occupy permanent vertical space at the bottom of every page.
  2. **Duplicate commute expense logging**: `#commute-expense-form` posted standalone `expense-transportation` transactions without `commuteSessionId` linkage, redirected to `/app/finances`, and left the `Log transportation expense` button visible on Overview.
- **Modified files**:
  - `app/templates/dashboard/index.html`, `app/static/js/ui.js`, `app/static/js/offline.js`, `app/static/css/base.css`: Removed the permanent offline footer; converted `#sync-status` into an interactive header status button + `#sync-popover` displaying backend availability (probed via `/api/v2/sync-context`), last sync time, pending change count, conflict/error alerts, contextual offline notice, and actions (`Retry synchronization`, `Save offline snapshot`, `Open Offline Workspace`), plus global `overflow-x: hidden` and mobile popover positioning.
  - `app/services/finance_service.py`: Added `commuteSessionId` validation, atomic linkage (`commuteSessions[id].expenseTransactionId`), duplicate-expense guard per active commute session (while preserving idempotent retries and unrestricted regular Finances transportation expenses), and automatic unlink on transaction voiding (`revise_transaction` with `delete=True`).
  - `app/services/commute_service.py`: Added `get_commute_expense()` resolving the authoritative non-voided transaction from SQLite for `loggedExpense`.
  - `app/services/workspace_service.py` & `app/routes/workspace.py`: Added `_build_recent_activity()` for descriptive Overview Recent Activity items with 12-hour AM/PM timestamps and `View all ↗`.
  - `app/templates/dashboard/overview.html` & `app/static/js/smart_commute.js`: Replaced `Log transportation expense` with the persistent **Transportation expense logged** confirmation card (`PHP X.XX · Wallet · Time` + `View transaction ↗`) when `sc.loggedExpense` exists, added double-submit protection (`#ce-submit-btn`), and reloaded `/app` on confirmation.
- **Automated verification**: **150 passed in 15.68s** (`pytest`).
- **Browser verification**: Live Flask server restarted at `http://127.0.0.1:5000`; interactive Chrome QA pending Chrome remote debugging.

### 2026-12-01 Mobile UI V2, Responsive Redesign & Transaction Timestamps
- **Modified files**:
  - `app/templates/components/sidebar.html`, `app/templates/dashboard/index.html`, `app/static/js/ui.js`, `app/static/css/base.css`: Removed the duplicate mobile top hamburger button (`.sidebar-toggle` hidden on `<= 800px`), added `#mobile-more-sheet` slide-up bottom sheet for secondary modules (Grades, Study Planner, AI, Analytics, Settings, Log out), compacted the mobile header (removed `My workspace / ` breadcrumb, kept notifications/connection/avatar, hid duplicate module headings on mobile), removed redundant `Tasks & Deadlines` and `#btn-add-transaction` heading buttons, and added lightweight CSS transitions/animations (`prefers-reduced-motion` compliant) + `unisyncToast`.
  - `app/templates/dashboard/overview.html`: Removed the standalone `CLASS IN PROGRESS` banner, compacted State C (`At campus` / `Arrived at Campus`) without 4 large metric boxes, made all 4 daily summary stat cards clickable links, and filtered `Upcoming Classes` to exclude ongoing/ended classes and the featured next class.
  - `app/templates/dashboard/schedule.html`: Added mobile-first 7-day selector + chronological Daily Agenda + `#class-detail-modal` tap-to-inspect/edit/archive + consolidated `+ Add ▾` menu + `Daily Agenda` / `Week Grid` toggle, while hiding the duplicate mobile Class Meetings list and preserving the desktop weekly calendar.
  - `app/services/finance_service.py`, `app/templates/dashboard/finances.html`, `app/static/js/finances.js`: Added `occurredAt` & `hasExplicitTime` tracking (without breaking `requestFingerprint` idempotency or fabricating times for legacy/backdated entries), deterministic newest-first `sort_transactions_newest_first()`, readable date group headings (`Today, ...`, `Yesterday, ...`) with 12-hour AM/PM times, and improved mobile wallet carousel / tab fade containment.
  - `app/templates/dashboard/tasks.html` & `app/static/sw.js`: Added compact mobile `⋯` task row action menu and bumped SW static cache to `unisync-static-v6`.
- **Automated verification**: **151 passed in 20.56s** (`pytest`).
- **Browser verification**: Live Flask server restarted at `http://127.0.0.1:5000`; interactive Chrome emulation QA at 360×800, 390×844, 430×932, 768×1024, 1366×768, 1440×900 pending Chrome remote debugging.

### 2026-12-01 Production Deployment Readiness (PostgreSQL + Vercel + GitHub)
- **Modified/Added files**:
  - `app/database.py`, `app/config.py`, `app/__init__.py`: Added `PostgresStore` with `FOR UPDATE` per-user row locking in `atomic_v2`, `_translate_sql()` (`?` -> `%s`, `WHERE email=?` -> `LOWER(email)=LOWER(%s)`, `BEGIN IMMEDIATE` -> `BEGIN`, `PRAGMA` no-op), `POSTGRES_SCHEMA` with `schema_migrations`, and production fail-fast if `DATABASE_URL` is missing when `PRODUCTION=True`.
  - `app.py`, `vercel.json`, `.vercelignore`, `requirements.txt`, `requirements-local.txt`: Added Vercel Flask entry point (`app = create_app()`), `/sw.js` headers, lean serverless `requirements.txt` (moving heavy local OCR `rapidocr_onnxruntime` / `pytesseract` / `waitress` to `requirements-local.txt`), and `/tmp` fallback in `app/services/attachment_service.py` + `FIREBASE_SERVICE_ACCOUNT_JSON` env support in `app/services/firebase_service.py`.
  - `.gitignore`, `.env.example`, `docs/verification.md`: Tightened secret/DB/scratch exclusions and sanitized local paths.
  - `scripts/migrate_postgres.py`, `tests/test_postgres_compat.py`, `docs/DEPLOYMENT.md`, `docs/DATABASE_ARCHITECTURE.md`, `README.md`.
- **Automated verification**: **155 passed, 1 skipped** (live PG roundtrip skipped without `TEST_DATABASE_URL`) in `18.32s`.

### 2026-12-01 Complete Professional UI/UX Redesign V3
- **Modified/Added files**:
  - `app/static/css/base.css`, `app/templates/components/sidebar.html`, `app/templates/components/forms.html`, `app/templates/dashboard/index.html`: Established V3 design tokens (`#25164D`, `#7962C3`, `#B8F3E4`, `#F5F4F9`), `.v3-hero-card`, `.v3-list`, `.v3-fab`, `.v3-progress-strip`, `.v3-chat-wrap`, renamed bottom nav to `Home` / `Finance`, replaced user-facing `Archive` buttons with `Delete`, and removed duplicate Schedule/Tasks top buttons on mobile.
  - `app/templates/dashboard/overview.html`: Redesigned Overview around the `.v3-hero-card` Next Class hero, removed empty containers and redundant sections.
  - `app/templates/dashboard/schedule.html`: Fixed 7-day calendar date calculation (`mondayBase + weekOffset * 7 + idx`) so weekday chips show actual calendar dates, replaced inline `Manage Subjects` with `#manage-subjects-modal`, added mobile `.v3-fab` + `#sched-add-sheet`, and deduplicated identical subject code/name labels.
  - `app/templates/dashboard/tasks.html`: Replaced 4-card summary with `.v3-progress-strip`, moved filters to `#task-filter-modal`, changed tabs to `Tasks / Projects / Completed` + `#trash-modal`, and added contextual `.v3-fab`.
  - `app/templates/dashboard/grades.html`, `app/static/js/grades.js`, `app/templates/dashboard/planner.html`, `app/templates/dashboard/ai.html`, `app/templates/dashboard/analytics.html`, `app/templates/dashboard/settings.html`: Updated `Archive` -> `Delete`, rebuilt Planner/AI/Analytics/Settings with V3 compact layouts, conversational AI bubbles, tabbed analytics, and grouped settings modals.
  - `docs/DESIGN_SYSTEM.md`, `docs/UI_UX_REVIEW.md`, `tests/test_smart_commute_v2.py`.
- **Automated verification**: **156 passed, 1 skipped in 15.19s** (`pytest`).

### 2026-12-01 UI V3 Refinement: Fixed Mobile Header, Compact Commute Card & Trip Details Modal
- **Modified files**:
  - `app/static/css/base.css`: Locked mobile `.app-layout` to `100dvh` with fixed `.topbar` header (`env(safe-area-inset-top)`), fixed bottom nav, and single scrollable `.workspace-body` (`min-height: 0; overflow-y: auto`), plus `.v3-hero-btn-sm` and `.v3-hero-fare-pill` compact hero styles.
  - `app/__init__.py`: Added `duration_hm` Jinja filter (`81` -> `1h 21m`).
  - `app/services/commute_service.py` & `app/routes/v2.py`: Added `link_existing_commute_expense()` (`POST /api/v2/commute/link-expense`) for explicit reconciliation of unlinked transportation expenses from today (never auto-linking silently).
  - `app/templates/dashboard/overview.html` & `app/static/js/smart_commute.js`: Compacted the Next-Class hero card (using `duration_hm`, compact `Log Fare` / `✓ Fare logged · ₱X.XX` pill, and `|peso` comma-grouped balance formatting), moved Trip Details into `#trip-details-modal` (no inline card expansion), and added optional existing-fare linking in `#commute-expense-modal`.
- **Automated verification**: **156 passed, 1 skipped in 24.05s** (`pytest`).

### 2026-12-01 Mobile Shell Grid, Width Fix, Duplicate Arrival & Activity Timestamp Sorting
- **Root causes fixed**:
  1. **Narrow mobile content & margins**: `.workspace-body` had `margin: auto` inside a flex column `.workspace`, causing it to shrink to intrinsic width instead of `100%`; `.mobile-bottom-nav` also appeared in Grid Row 1 before `.workspace` until explicit `grid-row: 1` / `grid-row: 2` placement.
  2. **Duplicate arrival activity**: `HFg9uzwD9oPqv4u4Z86lXpAZELa2` had 2 legacy `completed` `commuteSessions` for the same `occurrenceKey` 6s apart, and `_build_recent_activity()` emitted both.
  3. **Recent Activity ordering**: Transactions stored UTC (`+00:00`) `createdAt` while commutes stored Manila (`+08:00`) `arrivedAt`, so raw string sorting put `14:50+08:00` above `06:52+00:00` (`14:52+08:00`).
- **Modified files**:
  - `app/static/css/base.css`: Fixed 3-region mobile grid (`grid-row: 1` `.workspace`, `grid-row: 2` `.mobile-bottom-nav`, `width: 100%; margin: 0;` on `.workspace-body`, `100dvh`).
  - `app/services/workspace_service.py`: Added `_parse_sort_epoch()` for timezone-aware epoch sorting and deduplicated arrived `commuteSessions` by `occurrenceKey`.
  - `app/services/commute_service.py`: Guarded `start_commute_session()` against creating duplicate sessions for already-arrived occurrences.
  - `app/__init__.py` & `app/templates/dashboard/overview.html`: Added `short_date` filter (`Today`, `Tomorrow`, `Dec 1`), added icons to the 4 summary cards, and added `View all ↗` on Recent Activity.
- **Playwright Multi-Viewport QA (clean Chromium)**: Verified `0` horizontal overflow and exact widths (`360px`→`328px` hero, `390px`→`358px`, `430px`→`398px`, `768px`→`736px`, `1440px`→`1132px`) with fixed topbar and bottom nav across `/app`, `/app/schedule`, `/app/tasks`, and `/app/finances`.
- **Automated verification**: **158 passed, 2 skipped in 11.29s** (`pytest`).

### 2026-12-01 Vercel Entrypoint Import Collision Fix (`app.py` -> `server.py`)
- **Root cause**: Root `app.py` was loaded by Vercel as module `app`, shadowing the `app/` package and causing `ImportError: cannot import name 'create_app' from 'app' (/var/task/app.py)`.
- **Fix**: Removed root `app.py`, kept `server.py` (`from app import create_app; app = create_app()`), updated `vercel.json` (`functions["server.py"]` + `rewrites` to `/server.py` excluding `/static/*`, `/sw.js`, `/favicon.ico`), updated `tests/test_postgres_compat.py`, and verified clean `import server` + `158 passed, 2 skipped in 12.12s`.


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
