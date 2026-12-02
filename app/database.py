"""SQLite & PostgreSQL persistence. Existing record IDs and payloads survive migrations."""
import json
import re
import sqlite3
from pathlib import Path
from uuid import uuid4
from contextlib import contextmanager
from app.services.schema_service import COLLECTIONS, normalize

SCHEMA = """
PRAGMA foreign_keys=ON;
CREATE TABLE IF NOT EXISTS users (
 uid TEXT PRIMARY KEY, email TEXT COLLATE NOCASE UNIQUE,
 password_hash TEXT, google_id TEXT UNIQUE, profile TEXT NOT NULL DEFAULT '{}');
CREATE TABLE IF NOT EXISTS records (
 uid TEXT NOT NULL REFERENCES users(uid), kind TEXT NOT NULL, id TEXT NOT NULL,
 data TEXT NOT NULL, PRIMARY KEY(uid,kind,id));
CREATE TABLE IF NOT EXISTS schools (
 id TEXT PRIMARY KEY, official_name TEXT NOT NULL, normalized_name TEXT NOT NULL,
 institution_type TEXT, region TEXT, source_reference TEXT NOT NULL, retrieved_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS campuses (
 id TEXT PRIMARY KEY, school_id TEXT NOT NULL REFERENCES schools(id), official_name TEXT NOT NULL,
 province TEXT, city_or_municipality TEXT, source_reference TEXT NOT NULL, retrieved_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS school_aliases (
 school_id TEXT REFERENCES schools(id), alias TEXT NOT NULL, PRIMARY KEY(school_id,alias));
CREATE TABLE IF NOT EXISTS directory_requests (
 id INTEGER PRIMARY KEY, uid TEXT NOT NULL REFERENCES users(uid), details TEXT NOT NULL,
 created_at TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS uploads (
 id TEXT PRIMARY KEY, uid TEXT NOT NULL REFERENCES users(uid), filename TEXT NOT NULL,
 fingerprint TEXT NOT NULL, draft TEXT NOT NULL, confirmed INTEGER NOT NULL DEFAULT 0,
 UNIQUE(uid,fingerprint));
CREATE TABLE IF NOT EXISTS auth_attempts (key TEXT PRIMARY KEY, started REAL NOT NULL, count INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS campus_locations (
 campus_id TEXT PRIMARY KEY, school_id TEXT NOT NULL, latitude REAL NOT NULL,
 longitude REAL NOT NULL, formatted_address TEXT NOT NULL DEFAULT '',
 geo_source TEXT NOT NULL DEFAULT 'user_confirmed',
 verification_status TEXT NOT NULL DEFAULT 'confirmed',
 verified_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);
"""

class SQLiteStore:
    ready = True

    def __init__(self, path):
        self.path = str(path)
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        with self.connect() as db:
            db.executescript(SCHEMA)
            if "created_at" not in {row[1] for row in db.execute("PRAGMA table_info(uploads)")}:
                db.execute("ALTER TABLE uploads ADD COLUMN created_at TEXT NOT NULL DEFAULT ''")
            from app.relational import SCHEMA as RELATIONAL_SCHEMA
            db.executescript(RELATIONAL_SCHEMA)

    @contextmanager
    def connect(self):
        db = sqlite3.connect(self.path, timeout=15)
        db.row_factory = sqlite3.Row
        db.execute('PRAGMA foreign_keys=ON')
        try:
            yield db
            db.commit()
        except Exception:
            db.rollback()
            raise
        finally:
            db.close()

    def profile(self, uid):
        with self.connect() as db:
            row = db.execute('SELECT profile FROM users WHERE uid=?', (uid,)).fetchone()
            return json.loads(row['profile']) if row else {}

    def save_profile(self, uid, data):
        with self.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            row = db.execute('SELECT profile FROM users WHERE uid=?', (uid,)).fetchone()
            profile = json.loads(row['profile']) if row else {}
            profile.update(data)
            db.execute('INSERT INTO users(uid,profile) VALUES(?,?) ON CONFLICT(uid) DO UPDATE SET profile=excluded.profile',
                       (uid, json.dumps(profile)))

    def list(self, uid, collection):
        with self.connect() as db:
            return [dict(json.loads(row['data']), id=row['id']) for row in db.execute(
                'SELECT id,data FROM records WHERE uid=? AND kind=?', (uid, collection))]

    def add(self, uid, collection, data):
        key = uuid4().hex
        with self.connect() as db:
            db.execute('INSERT INTO records VALUES(?,?,?,?)', (uid, collection, key, json.dumps(data)))
        return key

    def delete(self, uid, collection, identifier):
        with self.connect() as db:
            db.execute('DELETE FROM records WHERE uid=? AND kind=? AND id=?', (uid, collection, identifier))

    def atomic_v2(self, uid, change, profile_update=None, upload_id=None):
        with self.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            row = db.execute('SELECT profile FROM users WHERE uid=?', (uid,)).fetchone()
            if not row:
                raise ValueError('Account not found.')
            profile = json.loads(row['profile'])
            if profile.get('deletionRequested'):
                raise ValueError('Account deletion is in progress.')
            raw = {kind: {} for kind in COLLECTIONS}
            for record in db.execute('SELECT kind,id,data FROM records WHERE uid=?', (uid,)):
                if record['kind'] in raw:
                    raw[record['kind']][record['id']] = dict(json.loads(record['data']), id=record['id'])
            state = normalize(raw)
            result = change(state)
            for kind, records in state.items():
                for key in raw[kind].keys() - records.keys():
                    db.execute('DELETE FROM records WHERE uid=? AND kind=? AND id=?', (uid, kind, key))
                for key, value in records.items():
                    if raw[kind].get(key) == value:
                        continue
                    db.execute('INSERT INTO records VALUES(?,?,?,?) ON CONFLICT(uid,kind,id) DO UPDATE SET data=excluded.data',
                               (uid, kind, key, json.dumps(value)))
            profile.update(profile_update or {})
            if db.execute('SELECT 1 FROM integrity_migrations WHERE uid=?', (uid,)).fetchone():
                from app.relational import sync_links
                sync_links(db, uid, state['tasks'])
            db.execute('UPDATE users SET profile=? WHERE uid=?', (json.dumps(profile), uid))
            if upload_id:
                cursor = db.execute('UPDATE uploads SET confirmed=1 WHERE id=? AND uid=?', (upload_id, uid))
                if cursor.rowcount != 1:
                    raise ValueError('Upload belongs to another account or no longer exists.')
            return result

    def import_firebase_user(self, source, uid):
        """Read legacy data once. Never overwrite an account already migrated."""
        existing = self.profile(uid)
        if existing and not existing.get('migration_pending'):
            return
        profile = source.profile(uid)
        records = {kind: source.list(uid, kind) for kind in COLLECTIONS} if profile else {}
        with self.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            local = db.execute('SELECT profile FROM users WHERE uid=?', (uid,)).fetchone()
            if local and not json.loads(local['profile']).get('migration_pending'):
                return
            profile['migration_pending'] = False
            db.execute('INSERT INTO users(uid,email,profile) VALUES(?,?,?) ON CONFLICT(uid) DO UPDATE SET profile=excluded.profile',
                       (uid, profile.get('email'), json.dumps(profile)))
            for kind, values in records.items():
                for value in values:
                    db.execute('INSERT INTO records VALUES(?,?,?,?)', (uid, kind, value['id'], json.dumps(value)))


POSTGRES_SCHEMA = """
CREATE TABLE IF NOT EXISTS schema_migrations (
 version INTEGER PRIMARY KEY,
 name TEXT NOT NULL,
 applied_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE TABLE IF NOT EXISTS users (
 uid TEXT PRIMARY KEY,
 email TEXT,
 password_hash TEXT,
 google_id TEXT UNIQUE,
 profile TEXT NOT NULL DEFAULT '{}'
);
CREATE UNIQUE INDEX IF NOT EXISTS users_email_lower_idx ON users (LOWER(email));
CREATE TABLE IF NOT EXISTS records (
 uid TEXT NOT NULL REFERENCES users(uid),
 kind TEXT NOT NULL,
 id TEXT NOT NULL,
 data TEXT NOT NULL,
 PRIMARY KEY(uid,kind,id)
);
CREATE TABLE IF NOT EXISTS schools (
 id TEXT PRIMARY KEY,
 official_name TEXT NOT NULL,
 normalized_name TEXT NOT NULL,
 institution_type TEXT,
 region TEXT,
 source_reference TEXT NOT NULL,
 retrieved_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS campuses (
 id TEXT PRIMARY KEY,
 school_id TEXT NOT NULL REFERENCES schools(id),
 official_name TEXT NOT NULL,
 province TEXT,
 city_or_municipality TEXT,
 source_reference TEXT NOT NULL,
 retrieved_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS school_aliases (
 school_id TEXT REFERENCES schools(id),
 alias TEXT NOT NULL,
 PRIMARY KEY(school_id,alias)
);
CREATE TABLE IF NOT EXISTS directory_requests (
 id SERIAL PRIMARY KEY,
 uid TEXT NOT NULL REFERENCES users(uid),
 details TEXT NOT NULL,
 created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE TABLE IF NOT EXISTS uploads (
 id TEXT PRIMARY KEY,
 uid TEXT NOT NULL REFERENCES users(uid),
 filename TEXT NOT NULL,
 fingerprint TEXT NOT NULL,
 draft TEXT NOT NULL,
 confirmed INTEGER NOT NULL DEFAULT 0,
 UNIQUE(uid,fingerprint)
);
CREATE TABLE IF NOT EXISTS auth_attempts (
 key TEXT PRIMARY KEY,
 started DOUBLE PRECISION NOT NULL,
 count INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS campus_locations (
 campus_id TEXT PRIMARY KEY,
 school_id TEXT NOT NULL,
 latitude DOUBLE PRECISION NOT NULL,
 longitude DOUBLE PRECISION NOT NULL,
 formatted_address TEXT NOT NULL DEFAULT '',
 geo_source TEXT NOT NULL DEFAULT 'user_confirmed',
 verification_status TEXT NOT NULL DEFAULT 'confirmed',
 verified_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE TABLE IF NOT EXISTS projects_v2 (
 uid TEXT NOT NULL REFERENCES users(uid),
 id TEXT NOT NULL,
 title TEXT NOT NULL,
 status TEXT NOT NULL DEFAULT 'active',
 due_date TEXT NOT NULL DEFAULT '',
 archived_at TEXT NOT NULL DEFAULT '',
 updated_at TEXT NOT NULL DEFAULT '',
 PRIMARY KEY(uid,id)
);
CREATE TABLE IF NOT EXISTS tasks_v2 (
 uid TEXT NOT NULL REFERENCES users(uid),
 id TEXT NOT NULL,
 title TEXT NOT NULL,
 status TEXT NOT NULL DEFAULT 'todo',
 due_date TEXT NOT NULL DEFAULT '',
 project_id TEXT,
 archived_at TEXT NOT NULL DEFAULT '',
 updated_at TEXT NOT NULL DEFAULT '',
 PRIMARY KEY(uid,id),
 FOREIGN KEY(uid,project_id) REFERENCES projects_v2(uid,id) ON DELETE RESTRICT
);
CREATE TABLE IF NOT EXISTS task_dependencies_v2 (
 uid TEXT NOT NULL REFERENCES users(uid),
 task_id TEXT NOT NULL,
 depends_on_id TEXT NOT NULL,
 PRIMARY KEY(uid,task_id,depends_on_id),
 CHECK(task_id != depends_on_id),
 FOREIGN KEY(uid,task_id) REFERENCES tasks_v2(uid,id) ON DELETE CASCADE,
 FOREIGN KEY(uid,depends_on_id) REFERENCES tasks_v2(uid,id) ON DELETE RESTRICT
);
CREATE TABLE IF NOT EXISTS integrity_migrations (
 uid TEXT PRIMARY KEY REFERENCES users(uid),
 migrated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
"""


class _NoOpCursor:
    rowcount = 0
    def fetchone(self): return None
    def fetchall(self): return []
    def __iter__(self): return iter(())


def _translate_sql(sql: str) -> str | None:
    stripped = sql.strip()
    upper = stripped.upper()
    if upper == 'BEGIN IMMEDIATE':
        return 'BEGIN'
    if upper.startswith('PRAGMA '):
        return None
    # Case-insensitive email matching equivalent to SQLite COLLATE NOCASE
    sql = re.sub(r'\bWHERE\s+email\s*=\s*\?', 'WHERE LOWER(email)=LOWER(?)', sql, flags=re.IGNORECASE)
    sql = re.sub(r"\binstr\(", "strpos(", sql, flags=re.IGNORECASE)
    sql = sql.replace("%", "%%")  # psycopg parameter syntax also parses literal percent signs.
    # Replace ? placeholders outside single-quoted literals with %s
    out = []
    in_quote = False
    i = 0
    while i < len(sql):
        ch = sql[i]
        if ch == "'":
            in_quote = not in_quote
            out.append(ch)
        elif ch == '?' and not in_quote:
            out.append('%s')
        else:
            out.append(ch)
        i += 1
    return ''.join(out)


class PostgresConnection:
    """Thin DB-API wrapper giving routes/services the same interface as sqlite3.Connection."""
    def __init__(self, conn):
        self._conn = conn

    def execute(self, sql, params=()):
        if sql.strip().upper()=='BEGIN IMMEDIATE':
            return _NoOpCursor()  # psycopg begins/commits the surrounding transaction.
        if sql.strip().upper()=='PRAGMA FOREIGN_KEY_CHECK':
            self.execute('SET CONSTRAINTS ALL IMMEDIATE')
            return _NoOpCursor()
        translated = _translate_sql(sql)
        if translated is None:
            return _NoOpCursor()
        import psycopg
        from time import perf_counter
        from app.telemetry import measure
        started = perf_counter()
        try:
            return self._conn.execute(translated, params)
        except psycopg.IntegrityError as exc:
            # Existing callers share the DB-API integrity error contract.
            raise sqlite3.IntegrityError('Database integrity constraint rejected the operation.') from exc
        finally:
            measure('db_queries')
            measure('db_query', started)

    def executemany(self, sql, seq_of_params):
        translated = _translate_sql(sql)
        if translated is None:
            return _NoOpCursor()
        with self._conn.cursor() as cur:
            cur.executemany(translated, seq_of_params)
            return cur

    def executescript(self, sql):
        for stmt in sql.split(';'):
            s = stmt.strip()
            if s:
                self.execute(s)


class PostgresStore:
    """PostgreSQL persistence for Vercel / Neon production deployments."""
    ready = True

    def __init__(self, dsn: str, initialize=True):
        from urllib.parse import urlsplit
        if urlsplit(dsn).scheme not in ('postgres','postgresql'):
            raise ValueError('DATABASE_URL must be a PostgreSQL connection URL.')
        self.dsn = dsn
        if initialize:self._ensure_schema()

    @contextmanager
    def connect(self):
        import psycopg
        from psycopg.rows import dict_row
        from urllib.parse import urlsplit
        from time import perf_counter
        from flask import g, has_request_context
        from app.telemetry import measure
        tls={} if urlsplit(self.dsn).hostname in ('localhost','127.0.0.1','::1') else {'sslmode':'require'}
        scoped = has_request_context()
        connections = g.setdefault('_postgres_connections', {}) if scoped else {}
        conn = connections.get(id(self))
        if conn is None or conn.closed:
            started = perf_counter()
            conn = psycopg.connect(self.dsn, row_factory=dict_row, connect_timeout=10,
                                   prepare_threshold=None, autocommit=True, **tls)
            measure('db_connections')
            measure('db_connect', started)
            connections[id(self)] = conn
        try:
            # Each unit of work retains its commit/rollback boundary. Nested calls
            # use psycopg savepoints rather than committing an outer transaction.
            with conn.transaction():
                db = PostgresConnection(conn)
                db.execute("SET LOCAL statement_timeout = '25000ms'")
                yield db
        except psycopg.IntegrityError as exc:
            raise sqlite3.IntegrityError('Database integrity constraint rejected the transaction.') from exc
        finally:
            if not scoped:
                conn.close()

    def _ensure_schema(self):
        with self.connect() as db:
            db.execute('SELECT pg_advisory_xact_lock(76432019)')
            db.executescript(POSTGRES_SCHEMA)
            from app.relational import SCHEMA as RELATIONAL_SCHEMA
            db.executescript(RELATIONAL_SCHEMA)
            db.execute("ALTER TABLE uploads ADD COLUMN IF NOT EXISTS created_at TEXT NOT NULL DEFAULT ''")
            db.execute('INSERT INTO schema_migrations(version,name) VALUES(?,?) ON CONFLICT(version) DO NOTHING', (3,'upload_creation_order'))
            db.execute('ALTER TABLE integrity_migrations ADD COLUMN IF NOT EXISTS version INTEGER NOT NULL DEFAULT 1')
            db.execute('CREATE TABLE IF NOT EXISTS private_attachments (uid TEXT NOT NULL REFERENCES users(uid), id TEXT NOT NULL, content BYTEA NOT NULL, PRIMARY KEY(uid,id))')
            db.execute(
                "INSERT INTO schema_migrations(version, name) VALUES(?, ?) ON CONFLICT(version) DO NOTHING",
                (1, 'initial_postgres_schema'),
            )
            db.execute('INSERT INTO schema_migrations(version,name) VALUES(?,?) ON CONFLICT(version) DO NOTHING', (2,'task_integrity_and_private_attachments'))

    def profile(self, uid):
        with self.connect() as db:
            row = db.execute('SELECT profile FROM users WHERE uid=?', (uid,)).fetchone()
            return json.loads(row['profile']) if row else {}

    def save_profile(self, uid, data):
        with self.connect() as db:
            db.execute('SELECT pg_advisory_xact_lock(hashtext(?))', (uid,))
            row = db.execute('SELECT profile FROM users WHERE uid=? FOR UPDATE', (uid,)).fetchone()
            profile = json.loads(row['profile']) if row else {}
            profile.update(data)
            db.execute(
                'INSERT INTO users(uid,profile) VALUES(?,?) ON CONFLICT(uid) DO UPDATE SET profile=EXCLUDED.profile',
                (uid, json.dumps(profile)),
            )

    def list(self, uid, collection):
        with self.connect() as db:
            return [
                dict(json.loads(row['data']), id=row['id'])
                for row in db.execute('SELECT id,data FROM records WHERE uid=? AND kind=?', (uid, collection))
            ]

    def add(self, uid, collection, data):
        key = uuid4().hex
        with self.connect() as db:
            db.execute('INSERT INTO records(uid,kind,id,data) VALUES(?,?,?,?)', (uid, collection, key, json.dumps(data)))
        return key

    def delete(self, uid, collection, identifier):
        with self.connect() as db:
            db.execute('DELETE FROM records WHERE uid=? AND kind=? AND id=?', (uid, collection, identifier))

    def atomic_v2(self, uid, change, profile_update=None, upload_id=None):
        with self.connect() as db:
            row = db.execute('SELECT profile FROM users WHERE uid=? FOR UPDATE', (uid,)).fetchone()
            if not row:
                raise ValueError('Account not found.')
            profile = json.loads(row['profile'])
            if profile.get('deletionRequested'):
                raise ValueError('Account deletion is in progress.')
            raw = {kind: {} for kind in COLLECTIONS}
            for record in db.execute('SELECT kind,id,data FROM records WHERE uid=?', (uid,)):
                if record['kind'] in raw:
                    raw[record['kind']][record['id']] = dict(json.loads(record['data']), id=record['id'])
            state = normalize(raw)
            result = change(state)
            for kind, records in state.items():
                for key in raw[kind].keys() - records.keys():
                    db.execute('DELETE FROM records WHERE uid=? AND kind=? AND id=?', (uid, kind, key))
                for key, value in records.items():
                    if raw[kind].get(key) == value:
                        continue
                    db.execute(
                        'INSERT INTO records(uid,kind,id,data) VALUES(?,?,?,?) '
                        'ON CONFLICT(uid,kind,id) DO UPDATE SET data=EXCLUDED.data',
                        (uid, kind, key, json.dumps(value)),
                    )
            profile.update(profile_update or {})
            if db.execute('SELECT 1 FROM integrity_migrations WHERE uid=?', (uid,)).fetchone():
                from app.relational import sync_links
                sync_links(db, uid, state['tasks'])
            db.execute('UPDATE users SET profile=? WHERE uid=?', (json.dumps(profile), uid))
            if upload_id:
                cursor = db.execute('UPDATE uploads SET confirmed=1 WHERE id=? AND uid=?', (upload_id, uid))
                if cursor.rowcount != 1:
                    raise ValueError('Upload belongs to another account or no longer exists.')
            return result

    def import_firebase_user(self, source, uid):
        """Read legacy data once. Never overwrite an account already migrated."""
        existing = self.profile(uid)
        if existing and not existing.get('migration_pending'):
            return
        profile = source.profile(uid)
        records = {kind: source.list(uid, kind) for kind in COLLECTIONS} if profile else {}
        with self.connect() as db:
            local = db.execute('SELECT profile FROM users WHERE uid=? FOR UPDATE', (uid,)).fetchone()
            if local and not json.loads(local['profile']).get('migration_pending'):
                return
            profile['migration_pending'] = False
            db.execute(
                'INSERT INTO users(uid,email,profile) VALUES(?,?,?) ON CONFLICT(uid) DO UPDATE SET profile=EXCLUDED.profile',
                (uid, profile.get('email'), json.dumps(profile)),
            )
            for kind, values in records.items():
                for value in values:
                    db.execute(
                        'INSERT INTO records(uid,kind,id,data) VALUES(?,?,?,?) ON CONFLICT(uid,kind,id) DO NOTHING',
                        (uid, kind, value['id'], json.dumps(value)),
                    )
