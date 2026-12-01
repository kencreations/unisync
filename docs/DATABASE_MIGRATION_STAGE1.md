# Stage-one task relationship integrity

The application still stores module payloads in per-user JSON records. It is not fully normalized. This stage adds relational task-project and task-dependency links with composite foreign keys that include the owner UID. Original IDs, payloads, accounts and ledger history remain unchanged.

Run on a representative copy first, with the application stopped:

```powershell
.venv\Scripts\python.exe scripts/migrate_task_integrity.py instance/qa.sqlite3 --backup instance/qa-before-task-integrity.sqlite3
```

The backup path must not exist. SQLite backup creates a consistent copy. The migration runs in one transaction, validates record counts and foreign keys, and can be retried. Invalid references abort without changing original records or applying migration markers. Do not repair missing links by inventing records.

After migration, atomic_v2 synchronizes relationship tables inside the same transaction; an invalid link rolls back the entire write. Migration markers apply per existing user. New accounts are not automatically opted into this stage. Legacy direct record endpoints are not fully migrated; their relationship writes must be audited before enabling this stage in production.

Recovery: stop the application; retain the failed/current file for diagnosis; restore the verified pre-migration backup to a new database path and configure the application to use it. Do not overwrite the only copy. Changes made after the backup require separate reconciliation. No production migration has been executed.

Tests exercise migration on a database copy, retries, unchanged counts, invalid legacy links, and rollback after deleting a referenced task. Future stages: authoritative relational academic and financial tables, and retirement of legacy mutation endpoints after compatibility tests.
