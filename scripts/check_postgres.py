"""Read-only checks of the configured runtime and migration endpoints; no secrets printed."""
import os
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from dotenv import load_dotenv
load_dotenv()
from app.database import PostgresStore


def main():
    failed = False
    for name in ('DATABASE_URL', 'DATABASE_URL_UNPOOLED'):
        dsn = os.getenv(name, '').strip()
        if not dsn:
            print(f'{name}: missing')
            failed = True
            continue
        try:
            store = PostgresStore(dsn, initialize=False)
            with store.connect() as db:
                db.execute('SET TRANSACTION READ ONLY')
                row = db.execute("SELECT current_setting('transaction_read_only') AS readonly, current_setting('server_version') AS version").fetchone()
                tables = db.execute("SELECT count(*) AS total FROM information_schema.tables WHERE table_schema='public'").fetchone()
                print(f"{name}: connected; PostgreSQL {row['version']}; read-only={row['readonly']}; public tables={tables['total']}")
        except Exception as exc:
            print(f'{name}: connection failed ({type(exc).__name__}); check credentials/network')
            failed = True
    return int(failed)


if __name__ == '__main__':
    raise SystemExit(main())
