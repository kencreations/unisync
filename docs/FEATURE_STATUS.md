# Feature status — continuation checkpoint

| Module | Implementation/backend | Automated tests | Browser verification | Offline | Next task / dependencies |
|---|---|---|---|---|---|
| Local authentication/onboarding | Implemented and verified | Passing baseline | Verified prior checkpoint | Not implemented | Preserve; expand reset tests |
| Schedule extraction | Implemented and verified | Actual PDF regression | Actual PDF upload verified | Not implemented | Preserve parser |
| Tasks/projects | Implemented and backend-verified | Dependencies/cycles/archive covered; UI route tested | Redesign ready (grouped tasks, tabs, project detail modal) | Tasks queue offline | Browser-verify new Tasks/Projects tabs & mobile drawer |
| Ledger/loans/budgets | Implemented and backend-verified | Strict no-negative-wallet, funded budgets, savings, allowance, loans, SQLite rollback pass (`test_finance_integrity_v2.py`) | Redesign ready (7 tabs, wallet cards, dynamic transaction modal) | Snapshots read-only (online-only safety preserved) | Browser-verify all 7 transaction types & responsive viewports |
| Archive integrity | Implemented but unverified | New SQLite rollback tests | Pending | Not implemented | Browser guard/error tests |
| Configurable grading | Implemented and backend-verified | 11 grading & gradebook tests pass (`test_grading_policy.py` + `test_gradebook_v2.py`) | Redesign ready; interactive browser walkthrough pending | Snapshots read-only | Run Section 19 browser QA checklist on `/app/grades` |
| Personal events | Implemented but unverified | Create/edit/archive and conflict tests | Create/edit verified; archive pending | Not implemented | Events currently listed below weekly grid |
| Deployment & DB | SQLite local + Neon PostgreSQL (`PostgresStore`) + Vercel (`server.py`, `vercel.json`) ready | 6 PG/Vercel compat tests pass; 158 passed, 2 skipped; Playwright 5-viewport QA passed | V3 UI/UX + Vercel entrypoint collision fixed (`server.py`) pushed to `kencreations/unisync` (`main`) | Local SQLite fallback in dev only | Verify live `https://unisync-beryl.vercel.app` |
| Google/SMTP/legacy migration | Blocked by external configuration | Mocked/local coverage only | No live verification | Not implemented | Audit configuration presence without exposing secrets |
| Relational migration | Partially implemented | Stage-one copy/retry/count/FK rollback tests | Not applicable | Not applicable | Audit legacy writes before production rollout; JSON still authoritative |
| Offline queue/synchronization | Implemented but unverified | Idempotency/conflict/financial rejection tests | Disconnected refresh, task/event sync, SQLite persistence, two-client conflict and cross-tab logout clearing verified | Tasks/events queue; other snapshots read-only | Pending-logout cancellation/export and multi-tab stress tests remain |
| PWA | Partially implemented | Assets/manifest exist | Install/startup pending | Offline shell startup verified | Verify installation and supported offline startup |
| Native Android | Not implemented | None | None | Not implemented | Document deployable PWA architecture first |
| Production readiness | Partially implemented | Security regression baseline | Startup smoke pending | Not applicable | Deployment, backups, errors and full certification |

No production data reset. No Git metadata exists in this checkout. See TEST_REPORT.md for exact evidence; implemented does not mean browser-certified.


## 2026-12-01 Neon deployment compatibility revision (verification pending)

- Pooled runtime / unpooled schema initialization separated; runtime no longer runs DDL. Schema version 2 adds task integrity compatibility and durable private attachments. SQL upserts, dictionary-row counts, duplicate identity errors, and rate-limit locking support PostgreSQL.
- Migration script cannot import SQLite records. Local SQLite remains the default even if Neon URLs are saved. Google sign-in retained; service-account JSON supported in token verification; legacy Firestore import disabled by default. SMTP_PASSWORD and APP_BASE_URL are the canonical reset settings.
- Vercel build publishes static assets and initializes schema/public directory only. Python 3.12, production secure cookies, and a 4 MiB upload cap are configured. See DEPLOYMENT.md for exact environment names and provider setup.
- Local regression: **158 passed, 2 skipped in 18.21s**. Both skips require TEST_DATABASE_URL on a disposable separate Neon endpoint. The WSGI test uses a temporary SQLite database and never opens personal records.
- Live connection/schema/build verification is pending: the workspace .env exists but is empty at the latest check. No production writes or personal-data import performed. No GitHub push yet; external Google/SMTP end-to-end tests remain pending.
- Audited all 4 fetched published commits (457 unique blob/path pairs): no private-key, credential-bearing PostgreSQL URL, or GitHub-token pattern matches. The private tests/fixtures/download.pdf was already in origin/main history. Removed it from current tracking while retaining the local file; historical removal requires separately authorized history rewriting. No new private data is staged. Pattern scanning is not a guarantee that arbitrary secrets are absent.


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
