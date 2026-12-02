# UniSync deployment: existing Neon + Vercel

Use the existing `unisync` Neon integration and Vercel project. No local student data is imported. Android development is outside this deployment.

## Vercel environment variables

Configure these in Project Settings → Environment Variables for Production, then redeploy. Preview deployments must use a separate Neon branch and their own base URL and secret; do not expose production data to previews.

| Name | Value / requirement |
|---|---|
| `DATABASE_URL` | Existing Neon **pooled** URL; runtime operations only. Keep the integration value. |
| `DATABASE_URL_UNPOOLED` | Existing Neon **direct** URL; schema initialization only. Keep the integration value. |
| `APP_ENV` | `production` (Vercel also automatically activates secure production behavior). |
| `SECRET_KEY` | A persistent randomly generated secret of at least 32 random bytes. Keep it stable across deployments. |
| `APP_BASE_URL` | Your actual canonical HTTPS origin, without a trailing slash. Used for password reset links. |
| `FIREBASE_PROJECT_ID` | Existing Firebase project ID; required for retained Google sign-in. |
| `FIREBASE_API_KEY` | Firebase web application's API key. |
| `FIREBASE_AUTH_DOMAIN` | `<firebase-project-id>.firebaseapp.com`, the upstream auth helper domain. Do not use the Vercel domain here. |
| `FIREBASE_APP_ID` | Existing Firebase web application's app ID. |
| `FIREBASE_SERVICE_ACCOUNT_JSON` | Complete Firebase Admin service-account JSON as a secret environment value, including its escaped private-key newlines. Never commit the JSON file. |
| `SMTP_HOST` | SMTP host for password reset delivery. |
| `SMTP_PORT` | `587`; the implementation uses STARTTLS. |
| `SMTP_USER` | SMTP username. |
| `SMTP_PASSWORD` | SMTP password/app password. **Not** `SMTP_PASS`. |
| `SMTP_FROM` | Sender address authorized by the SMTP provider. |

Generate SECRET_KEY locally with `python -c "import secrets; print(secrets.token_hex(32))"` and save it only in Vercel's secret settings. SMTP is required for working password recovery, though basic sign-in works without it. `GOOGLE_MAPS_API_KEY` is optional for live traffic routes. VAPID variables are not currently consumed by Flask and are not deployment prerequisites. `GOOGLE_APPLICATION_CREDENTIALS` is unnecessary when using the JSON variable. Leave `LEGACY_FIREBASE_IMPORT_ENABLED` unset: legacy personal-data import is disabled by default.

## Build and initialization

Keep Root Directory at the repository root, framework Flask, Python 3.12 (`.python-version`), and Build Command `python scripts/build_vercel.py` (provided by `vercel.json`). The project already exists; do not create another project or database.

The build copies public application assets into `public/static` and `public/sw.js`, then calls `scripts/migrate_postgres.py`. That command requires the **unpooled** URL and initializes versioned schema and the public school directory only. It has no SQLite import option. Schema DDL is transactional and serialized with an advisory lock; retries preserve existing records. Runtime startup never runs schema DDL. Receipt bytes are stored privately in PostgreSQL with owner-scoped reads, not ephemeral Vercel disk.

For manual initialization after saving the ignored local `.env`:

```powershell
.venv/Scripts/python.exe scripts/check_postgres.py
.venv/Scripts/python.exe scripts/migrate_postgres.py --init-only
```

The connection checker runs read-only transactions on both endpoints and prints no credentials. Local development remains SQLite by default even when the Neon variables are present. Only an explicit local `DATABASE_BACKEND=postgres` switches it; leave this unset to preserve local development behavior.

## Google sign-in configuration

Enable Google in Firebase Authentication → Sign-in method. Add the actual Vercel/custom domain under Authentication → Settings → Authorized domains. In the Google OAuth web client, add `https://YOUR_DOMAIN` to authorized JavaScript origins and `https://YOUR_DOMAIN/__/auth/handler` to authorized redirect URIs. The application proxies `/__/auth/*` to the configured Firebase auth domain and uses its own HTTPS host in the browser. Google identities still require mandatory onboarding; duplicate password accounts are never silently merged.

Follow [Firebase's proxy guidance](https://firebase.google.com/docs/auth/web/redirect-best-practices). Test Google sign-in and password reset delivery on the deployed HTTPS origin; mocked authentication tests do not establish those external integrations work.

## Tests and privacy

Run `.venv/Scripts/python.exe -m pytest -q`. For destructive PostgreSQL regression tests, create a **disposable branch of the existing Neon project**, put its direct URL in ignored `.env` as `TEST_DATABASE_URL`, and run `pytest -q tests/test_postgres_live.py`. Tests refuse the production endpoint, use a unique temporary schema, and drop only that test schema. Do not set TEST_DATABASE_URL in Vercel. Never use the production database for destructive tests.

The private timetable PDF is retained locally but excluded from Git and deployment. Two local PDF tests skip when it is absent. An already-published historical PDF requires a separately authorized history rewrite and GitHub cache cleanup; removing the current file does not erase prior commits. No local databases, credentials, or student records should be uploaded.

## Deployment checks and limits

After deploying, check `/login`, `/static/css/app.css` (or an asset referenced by the login page), `/sw.js`, signup → mandatory onboarding, Google sign-in, password reset email, and an authenticated receipt download after a cold start. Check deployment logs without printing environment values.

Production uploads are capped at 4 MiB plus bounded multipart overhead, under Vercel's default 4.5 MB body limit. Local uploads remain 10 MiB. Digital PDFs work; scanned-document OCR engines are local-only dependencies and manual correction remains necessary on Vercel. There is no permanent background worker in this deployment. Large account exports can also encounter Vercel's response limit.

References: [Flask on Vercel](https://vercel.com/docs/frameworks/backend/flask), [function payload limits](https://vercel.com/docs/errors/function_payload_too_large), [Neon pooling](https://neon.com/docs/connect/connection-pooling).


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
