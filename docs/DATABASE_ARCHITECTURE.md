# UniSync AI — Database Architecture

## 1. Dual-Backend Strategy
- **Local Development & Automated Tests**: `SQLiteStore` (`instance/unisync.sqlite3`), zero external setup.
- **Production (Vercel Serverless)**: `PostgresStore` (`app/database.py`) backed by Neon PostgreSQL via `DATABASE_URL` (`psycopg[binary]`).

## 2. Schema & Migrations
- `schema_migrations(version, name, applied_at)` tracks idempotent schema versions.
- Core tables: `users`, `records`, `schools`, `campuses`, `school_aliases`, `directory_requests`, `uploads`, `auth_attempts`, `campus_locations`.
- Relational integrity tables (`app/relational.py`): `task_project_links`, `task_dependency_links`, `integrity_migrations`. Earlier unused `projects_v2` / `tasks_v2` / `task_dependencies_v2` tables are retained non-destructively.
- Case-insensitive email uniqueness: `COLLATE NOCASE` in SQLite; `CREATE UNIQUE INDEX users_email_lower_idx ON users (LOWER(email))` + `LOWER(email)=LOWER(%s)` translation in PostgreSQL.

## 3. Financial Integrity & Concurrency
- All currency values are stored as **integer centavos** (`amountCents`).
- `PostgresStore.atomic_v2(uid, change, ...)` acquires a row-level lock on the user row (`SELECT profile FROM users WHERE uid=%s FOR UPDATE`) inside a single PostgreSQL transaction, serializing concurrent mutations per user to enforce:
  - Nonnegative wallet balances (`balances(state)`).
  - Funded budget validation.
  - Idempotency (`requestFingerprint` + `idempotencyKey`).
  - One active transportation expense per `commuteSessionId`.
  - Atomic rollback on any validation or persistence error.

## Neon deployment revision
Runtime uses the pooled URL without DDL. Build migrations require DATABASE_URL_UNPOOLED, apply schema versions 1 and 2, and seed only public directory data. Durable private attachments use owner-scoped PostgreSQL BYTEA rows. Local development stays SQLite unless explicitly configured otherwise. See DEPLOYMENT.md for exact configuration and isolated regression testing.
