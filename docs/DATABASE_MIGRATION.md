# UniSync AI — Database Migration & Backward Compatibility Guide

## 1. Migration Purpose & Strategy

UniSync AI transitions from an external Cloud Firestore dependency to a local, high-speed, embedded **SQLite 3** architecture (`instance/unisync.sqlite3`). 

The migration was engineered to satisfy three non-negotiable rules:
1. **Zero Data Loss:** Existing user records, schedules, tasks, and historical finances must survive intact with their exact original UUIDs and identifiers preserved.
2. **Idempotent Single-Pass Execution:** Once an account is imported into SQLite, subsequent reads or logins never overwrite newer local modifications.
3. **Graceful V1 to V2 Schema Evolution:** Legacy V1 unstructured records are automatically upgraded into normalized V2 schemas on access via `app/services/schema_service.py`.

---

## 2. The Migration Pipeline

```mermaid
flowchart TD
    Start([User Logs In via Firebase]) --> CheckLocal{Account Exists in SQLite?}
    CheckLocal -- Yes & Not Pending --> SkipMigration[Use Local SQLite Data Directly]
    CheckLocal -- No or Pending --> ReadFirestore[Fetch User Profile & Collections from Firestore]
    ReadFirestore --> BeginTx[BEGIN IMMEDIATE Transaction]
    BeginTx --> InsertUser[INSERT INTO users with uid, email, profile]
    InsertUser --> LoopCollections[Iterate over 23 Supported Collections]
    LoopCollections --> InsertRecords[INSERT INTO records with original ID and JSON payload]
    InsertRecords --> SetFlag[Set migration_pending = False]
    SetFlag --> CommitTx[COMMIT Transaction]
    CommitTx --> Done([User Session Active on SQLite])
```

---

## 3. Implementation Breakdown: `import_firebase_user()`

The migration process is encapsulated in `SQLiteStore.import_firebase_user(source, uid)` in `app/database.py`:

```python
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
```

### Safety Guarantees:
- **`BEGIN IMMEDIATE` Lock:** Obtains an exclusive SQLite write lock immediately, preventing write race conditions.
- **`migration_pending` Guard:** Accounts marked `migration_pending: False` will immediately exit early on any subsequent call.
- **Original Key Preservation:** The Firestore document key `value['id']` is directly stored into `records.id`.

---

## 4. V1 to V2 Data Normalization (`schema_service.py`)

When records are loaded from SQLite for business processing or mutations (`atomic_v2`), they pass through `normalize(raw)` in `app/services/schema_service.py`:

### 4.1 Schedules to Class Sessions
- Legacy V1 stored schedule records in a flat `schedules` dictionary (keys: `day`, `start`, `end`, `subject`).
- V2 normalizes each into a structured `classSessions` entry (`id = 'legacy-' + key`).
- If a subject name matches an existing subject, its `subjectId` is linked; otherwise, a placeholder subject record is generated.
- `schemaVersion` is stamped to `2`.

### 4.2 Tasks & Projects
- Legacy V1 tasks had basic fields: `importance` (1–5), `due`, `hours`, `cost`, `completed`.
- V2 upgrades them with:
  - `categoryId`: defaulted to `'academic'`
  - `priority`: mapped from legacy `importance`
  - `estimatedCostCents`: converted via exact integer centavos: `cents(item.get('cost', 0))`
  - `actualHours`: initialized to `0`
  - `subtasks`, `dependencies`, `reminders`: initialized to empty arrays `[]`
  - `progress`: `100` if completed, else `0`

### 4.3 Finances & Centavos
- Legacy V1 had unassigned expense amounts that used floating-point values.
- V2 creates a dedicated reconciliation account:
  - `id`: `'legacy-unassigned'`
  - `name`: `'Legacy expenses · reconcile opening balance'`
  - `type`: `'cash'`
  - `openingBalanceCents`: `0`
- Legacy expenses are mapped to:
  - `accountId`: `'legacy-unassigned'`
  - `amountCents`: `cents(item.get('amount', 0))`
  - `legacyUnreconciled`: `True`

---

## 5. Backup & Recovery Procedures

### 5.1 Performing an Online Backup
SQLite supports online hot backups while the web server is running:

```bash
# Using the sqlite3 CLI online backup command:
sqlite3 instance/unisync.sqlite3 ".backup 'instance/backups/unisync_backup_$(date +%Y%m%d_%H%M%S).sqlite3'"
```

In Python:
```python
import sqlite3

def backup_database(src_path="instance/unisync.sqlite3", dest_path="instance/unisync_backup.sqlite3"):
    with sqlite3.connect(src_path) as src, sqlite3.connect(dest_path) as dest:
        src.backup(dest)
```

### 5.2 Restoring from Backup
1. Stop the application server:
   ```bash
   taskkill /F /IM python.exe  # On Windows
   ```
2. Verify integrity of the backup file:
   ```bash
   sqlite3 instance/unisync_backup.sqlite3 "PRAGMA integrity_check;"
   ```
3. Copy the backup file over `instance/unisync.sqlite3`.
4. Restart the Flask application.

### 5.3 Database Integrity Verification
Run periodic integrity checks:
```sql
PRAGMA integrity_check;
PRAGMA foreign_key_check;
```
Both queries must return `ok` and empty results respectively.
