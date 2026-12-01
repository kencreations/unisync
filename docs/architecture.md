# Architecture and data contract

Browser → Flask Blueprints → Python services/algorithms → Firebase Admin SDK → Cloud Firestore.

Jinja renders every page. Browser JavaScript manages auth, form submissions, navigation, cache opt-in, and status; Python owns financial calculations, grades, priorities, conflict checks, scheduling, and approval. Shared partials define the brand/sidebar. Configured font stacks prefer Plus Jakarta Sans and Inter when installed and otherwise use system fonts; no runtime font downloads.

## Paths and fields

Profile lives directly at `users/{uid}`. Fields: name, email, school, level, allowance (PHP), currency, study_hours, personalization (boolean), onboarding_step (1–6), onboarding_complete (boolean).

Subcollections use `users/{uid}/{collection}/{id}`:

| Collection | V1 fields |
| --- | --- |
| subjects | title |
| schedules | title, day (English weekday), start/end (HH:MM), subject |
| tasks | title, due (ISO date), hours, importance (1–5), cost, subject, completed |
| transactions | title, amount (nonnegative PHP expense), date |
| grades | title, score (0–100), weight (0–100) |
| studySessions | title, date, day, start, end, hours |

API-created records also have created_at (UTC ISO timestamp). Projects currently use task records with estimated costs and hours. Future `projects`, `budgets`, `recommendations`, and `settings` collections are reserved, owner-readable but not client-writable; do not create conflicting profile subdocuments. Future project records should reference task IDs, budgets should carry period_start/period_end/currency/limit, and recommendations should carry proposed_actions/status/computed_at.

## APIs

- POST `/auth/session`: Firebase ID token exchange (CSRF required).
- POST `/auth/logout`: local server logout (CSRF required).
- GET/POST `/api/records/{subjects|schedules|tasks|transactions|grades}`: list/create own records.
- PATCH `/api/records/tasks/{id}`: set a boolean completion state.
- DELETE `/api/records/{kind}/{id}`: delete own record.
- POST `/api/settings`: validated student preferences.
- POST `/api/plan/approve`: recompute and atomically replace the authorized student's approved plan.

Private JSON responses use 401 for missing authentication and 403 for incomplete onboarding. Page routes redirect. Cookie-authenticated mutations require CSRF. The mobile client must initially follow this contract or gain a separately verified bearer-token authentication adapter; no client UID is an authorization mechanism.

## Programming Logic and Design

`core.py` demonstrates arithmetic, boolean comparisons, branches, loops, searching calendar slots, sorting priorities, lists/dictionaries, validation, exception handling, and pure functions. `planning_engine.py` integrates calculations without coupling them to route handlers. Unit tests use fixed dates and boundary cases. The allocator reports unallocated effort honestly instead of promising infeasible deadlines.

## Scale and concurrency limits

V1 targets small student workspaces. List reads load all records; implement pagination and aggregate totals before large imports. Plans are capped at 200 sessions so atomic replacement stays within batch limits. Class conflict checking is currently read-then-write, so concurrent requests can race; production multi-client scheduling needs transactional conflict enforcement. Onboarding uses deterministic IDs for the first subject/class. Plan replacement is atomic, but concurrent schedule changes after calculation can make a plan stale; versioned approval is a future hardening item. These limits should be addressed before large-scale deployment.
