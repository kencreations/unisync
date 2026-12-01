"""Usage: python scripts/migrate_task_integrity.py DATABASE --backup NEW_BACKUP_PATH."""
import argparse
import sqlite3
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.database import SQLiteStore
from app.relational import migrate


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('database', type=Path)
    parser.add_argument('--backup', type=Path, required=True)
    args = parser.parse_args()
    if not args.database.is_file() or args.backup.exists() or args.database.resolve() == args.backup.resolve():
        parser.error('Choose an existing database and a new, different backup path.')
    with sqlite3.connect(args.database) as source, sqlite3.connect(args.backup) as backup:
        source.backup(backup)
    print(migrate(SQLiteStore(args.database)))


if __name__ == '__main__':
    main()
