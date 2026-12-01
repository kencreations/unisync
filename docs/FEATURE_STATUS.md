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
| Deployment & DB | SQLite local + Neon PostgreSQL (`PostgresStore`) + Vercel (`app.py`, `vercel.json`) ready | 4 PG/Vercel compat tests pass (`test_postgres_compat.py`); 156 passed, 1 skipped | V3 UI/UX + fixed mobile header + compact Next-Class hero pushed to `kencreations/unisync` (`main`) | Local SQLite fallback in dev only | Provision Neon `DATABASE_URL` and import `kencreations/unisync` in Vercel |
| Google/SMTP/legacy migration | Blocked by external configuration | Mocked/local coverage only | No live verification | Not implemented | Audit configuration presence without exposing secrets |
| Relational migration | Partially implemented | Stage-one copy/retry/count/FK rollback tests | Not applicable | Not applicable | Audit legacy writes before production rollout; JSON still authoritative |
| Offline queue/synchronization | Implemented but unverified | Idempotency/conflict/financial rejection tests | Disconnected refresh, task/event sync, SQLite persistence, two-client conflict and cross-tab logout clearing verified | Tasks/events queue; other snapshots read-only | Pending-logout cancellation/export and multi-tab stress tests remain |
| PWA | Partially implemented | Assets/manifest exist | Install/startup pending | Offline shell startup verified | Verify installation and supported offline startup |
| Native Android | Not implemented | None | None | Not implemented | Document deployable PWA architecture first |
| Production readiness | Partially implemented | Security regression baseline | Startup smoke pending | Not applicable | Deployment, backups, errors and full certification |

No production data reset. No Git metadata exists in this checkout. See TEST_REPORT.md for exact evidence; implemented does not mean browser-certified.
