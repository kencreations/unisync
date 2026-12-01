# UniSync AI — Production Deployment Guide (GitHub + Neon PostgreSQL + Vercel)

## 1. Architecture Overview
- **Runtime**: Python Flask (`app.py` exporting `app = create_app()`) on Vercel Serverless Functions.
- **Database**: Neon PostgreSQL via `DATABASE_URL` in production (`PostgresStore` in `app/database.py`); local development uses SQLite (`instance/unisync.sqlite3`) when `DATABASE_URL` is unset.
- **PWA & Offline**: Service worker (`/sw.js` with `Service-Worker-Allowed: /`, `Cache-Control: no-cache, no-store, must-revalidate` in `vercel.json`) + IndexedDB outbox (`app/static/js/offline.js`).
- **Uploads**: Ephemeral serverless temporary storage (`/tmp/unisync-private-documents`) for PDF/image schedule extraction (`PyMuPDF` + `Pillow`). Note: local OCR engines (`rapidocr_onnxruntime`, `pytesseract`) are kept in `requirements-local.txt` to stay within Vercel's 250 MB Python bundle limit.

## 2. Required Environment Variables (Vercel)
| Variable | Required | Purpose |
|---|---|---|
| `APP_ENV` | Yes | Set to `production` |
| `SECRET_KEY` | Yes | Long random secret for Flask session cookies & CSRF |
| `DATABASE_URL` | Yes | Neon PostgreSQL connection string (`postgresql://...?sslmode=require`) |
| `APP_BASE_URL` | Recommended | Public HTTPS URL (e.g., `https://unisync.vercel.app`) |
| `FIREBASE_PROJECT_ID` | Optional | Firebase project ID for Google OAuth |
| `FIREBASE_API_KEY` | Optional | Public Firebase Web API key |
| `FIREBASE_AUTH_DOMAIN` | Optional | Firebase Auth domain |
| `FIREBASE_APP_ID` | Optional | Firebase Web App ID |
| `FIREBASE_SERVICE_ACCOUNT_JSON` | Optional | Firebase Admin service account JSON string |
| `GOOGLE_MAPS_API_KEY` | Optional | Google Maps Routes API v2 key for live traffic commute estimates |
| `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASS`, `SMTP_FROM` | Optional | Password reset email delivery |
| `VAPID_PUBLIC_KEY`, `VAPID_PRIVATE_KEY`, `VAPID_SUBJECT` | Optional | Web Push notifications |

> Production startup fails fast with `RuntimeError` if `SECRET_KEY` or `DATABASE_URL` is missing when `APP_ENV=production`.

## 3. Neon PostgreSQL Setup & Migration
1. Create a free-tier Neon project and copy the pooled `DATABASE_URL` (`?sslmode=require`).
2. Initialize the schema and public CHED school directory:
   ```bash
   DATABASE_URL="postgresql://..." python scripts/migrate_postgres.py --init-only
   ```
3. Optional local SQLite -> Neon migration (only if you intentionally want to transfer local records):
   ```bash
   DATABASE_URL="postgresql://..." python scripts/migrate_postgres.py --sqlite-path instance/unisync.sqlite3
   ```

## 4. Vercel Setup & Continuous Deployment
1. Import `kencreations/unisync` (branch `main`) in Vercel.
2. Framework Preset: **Flask** (or Other/Python — `app.py` is auto-detected).
3. Root Directory: `./`.
4. Add the environment variables above for **Production** (and a separate Neon branch/database for **Preview** deployments so previews never touch production student data).
5. Future pushes to `main` automatically trigger production deployments; feature branches trigger isolated preview deployments.

## 5. Known Limitations & External Services
- **Background Notifications**: Vercel Serverless Functions do not run permanent Python background threads; high-frequency departure reminders require an external cron/worker calling a scheduled trigger if Web Push is enabled.
- **Persistent Document Storage**: Serverless `/tmp` is ephemeral across cold starts; durable receipt storage across invocations requires external object storage (e.g., S3 / Vercel Blob / R2).
- **Google OAuth**: Add your production Vercel domain to Firebase Console → Authentication → Settings → Authorized domains.

## 6. Backup & Recovery
- Use Neon's built-in point-in-time restore / branching in the Neon Console.
- Periodic logical backups:
  ```bash
  pg_dump "$DATABASE_URL" -Fc -f unisync-backup.dump
  ```
