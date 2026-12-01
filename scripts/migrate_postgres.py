"""Initialize the existing Neon database. Never imports local student records."""
import argparse
import os
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from dotenv import load_dotenv
load_dotenv()
from app.database import PostgresStore
from app.school_directory import load_directory


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--init-only',action='store_true',help='Compatibility flag: initialization is always schema/public-directory only')
    parser.parse_args()
    dsn=os.getenv('DATABASE_URL_UNPOOLED','').strip()
    if not dsn:
        raise SystemExit('DATABASE_URL_UNPOOLED is required for schema migrations; credentials must stay in environment variables.')
    from urllib.parse import urlsplit
    if '-pooler' in (urlsplit(dsn).hostname or ''):
        raise SystemExit('DATABASE_URL_UNPOOLED must use the direct Neon endpoint, not its pooler.')
    try:
        pg=PostgresStore(dsn)
        with pg.connect() as db:
            seeded=db.execute('SELECT 1 FROM schools LIMIT 1').fetchone()
        if not seeded:load_directory(pg)
        with pg.connect() as db:
            count=db.execute('SELECT COUNT(*) AS total FROM schools').fetchone()['total']
        print(f'PostgreSQL schema version 3 ready; {count} public school records. No student records imported.')
    except Exception as exc:
        # Driver exceptions can contain hostnames/usernames; never print the DSN.
        raise SystemExit(f'Database initialization failed ({type(exc).__name__}). The failing transaction was rolled back. Check configuration and retry safely.') from None


if __name__=='__main__':main()
