"""Idempotent PostgreSQL schema initializer and optional local SQLite -> PostgreSQL migrator.

Usage:
  # Initialize schema + load CHED school directory only:
  python scripts/migrate_postgres.py --init-only

  # Optional: transfer local SQLite records into PostgreSQL (requires explicit --sqlite-path):
  python scripts/migrate_postgres.py --sqlite-path instance/unisync.sqlite3
"""
import argparse
import os
import sqlite3
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.database import PostgresStore  # noqa: E402
from app.school_directory import load_directory  # noqa: E402


def main():
    parser = argparse.ArgumentParser(description='Initialize Neon PostgreSQL schema and optionally migrate SQLite data.')
    parser.add_argument('--database-url', default=os.getenv('DATABASE_URL', ''), help='PostgreSQL connection URL')
    parser.add_argument('--init-only', action='store_true', help='Only create schema and seed public CHED school directory')
    parser.add_argument('--sqlite-path', default='', help='Optional local SQLite path to copy user records from')
    args = parser.parse_args()

    if not args.database_url:
        raise SystemExit('ERROR: DATABASE_URL is required (pass --database-url or set DATABASE_URL).')

    pg = PostgresStore(args.database_url)
    with pg.connect() as db:
        has_schools = db.execute('SELECT 1 FROM schools LIMIT 1').fetchone()
    if not has_schools:
        load_directory(pg)
    print('PostgreSQL schema and CHED school directory verified.')

    if args.init_only or not args.sqlite_path:
        return

    src_path = Path(args.sqlite_path)
    if not src_path.is_file():
        raise SystemExit(f'ERROR: SQLite file not found: {src_path}')

    src = sqlite3.connect(str(src_path))
    src.row_factory = sqlite3.Row
    try:
        with pg.connect() as db:
            for row in src.execute('SELECT uid, email, password_hash, google_id, profile FROM users'):
                db.execute(
                    'INSERT INTO users(uid, email, password_hash, google_id, profile) VALUES(?, ?, ?, ?, ?) '
                    'ON CONFLICT(uid) DO UPDATE SET email=EXCLUDED.email, password_hash=EXCLUDED.password_hash, '
                    'google_id=EXCLUDED.google_id, profile=EXCLUDED.profile',
                    (row['uid'], row['email'], row['password_hash'], row['google_id'], row['profile']),
                )
            for row in src.execute('SELECT uid, kind, id, data FROM records'):
                db.execute(
                    'INSERT INTO records(uid, kind, id, data) VALUES(?, ?, ?, ?) '
                    'ON CONFLICT(uid, kind, id) DO UPDATE SET data=EXCLUDED.data',
                    (row['uid'], row['kind'], row['id'], row['data']),
                )
            for row in src.execute('SELECT campus_id, school_id, latitude, longitude, formatted_address, geo_source, verification_status FROM campus_locations'):
                db.execute(
                    'INSERT INTO campus_locations(campus_id, school_id, latitude, longitude, formatted_address, geo_source, verification_status) '
                    'VALUES(?, ?, ?, ?, ?, ?, ?) ON CONFLICT(campus_id) DO NOTHING',
                    (row['campus_id'], row['school_id'], row['latitude'], row['longitude'], row['formatted_address'], row['geo_source'], row['verification_status']),
                )
        print(f'Migrated records from {src_path} to PostgreSQL.')
    finally:
        src.close()


if __name__ == '__main__':
    main()
