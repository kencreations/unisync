# UniSync AI — Database Schema Reference

## 1. Overview & Architecture

UniSync AI uses an embedded **SQLite 3** relational database located at `instance/unisync.sqlite3`.
The database engine is configured with:
- **`PRAGMA foreign_keys = ON;`** — Strict relational integrity between parent and child records.
- **Write-Ahead Logging (WAL mode)** — High-concurrency reads and crash-resilient writes.
- **Timeout (15 seconds)** — Prevents transient lock collisions during concurrent operations.
- **Strict User Ownership** — Every student document, record, and upload references `users(uid)` as a mandatory foreign key.

---

## 2. Table Definitions

```mermaid
erDiagram
    users ||--o{ records : owns
    users ||--o{ uploads : submits
    users ||--o{ directory_requests : files
    schools ||--o{ campuses : has
    schools ||--o{ school_aliases : known_as
    
    users {
        TEXT uid PK
        TEXT email UK "COLLATE NOCASE"
        TEXT password_hash
        TEXT google_id UK
        TEXT profile "JSON object"
    }
    
    records {
        TEXT uid FK
        TEXT kind "Collection name"
        TEXT id "Record ID"
        TEXT data "JSON payload"
    }
    
    schools {
        TEXT id PK "e.g. ched-04071"
        TEXT official_name
        TEXT normalized_name
        TEXT institution_type
        TEXT region
        TEXT source_reference
        TEXT retrieved_at
    }
    
    campuses {
        TEXT id PK "e.g. batstateu-alangilan"
        TEXT school_id FK
        TEXT official_name
        TEXT province
        TEXT city_or_municipality
        TEXT source_reference
        TEXT retrieved_at
    }
    
    school_aliases {
        TEXT school_id FK
        TEXT alias PK
    }
    
    uploads {
        TEXT id PK
        TEXT uid FK
        TEXT filename
        TEXT fingerprint
        TEXT draft "JSON rows & warnings"
        INTEGER confirmed "0 or 1"
    }
    
    directory_requests {
        INTEGER id PK "AUTOINCREMENT"
        TEXT uid FK
        TEXT details
        TEXT created_at
    }
    
    auth_attempts {
        TEXT key PK "Hashed IP/target"
        REAL started "Unix timestamp"
        INTEGER count "Failed attempt count"
    }
```

---

## 3. Detailed Table Specifications

### 3.1 `users`
Stores student accounts, credential hashes, Google SSO links, and profile settings.

| Column | Type | Constraints | Description |
|---|---|---|---|
| `uid` | `TEXT` | `PRIMARY KEY` | Unique student account identifier (e.g. Firebase UID or UUID4 hex) |
| `email` | `TEXT` | `UNIQUE COLLATE NOCASE` | Student email address (case-insensitive unique index) |
| `password_hash` | `TEXT` | `NULLABLE` | Secure Werkzeug scrypt/pbkdf2 salted password hash |
| `google_id` | `TEXT` | `UNIQUE NULLABLE` | Google Subject Identifier for federated Google Sign-In |
| `profile` | `TEXT` | `NOT NULL DEFAULT '{}'` | JSON serialization of profile metadata (see schema below) |

#### User `profile` JSON Schema:
- `first_name` (`str`): Student first name.
- `last_name` (`str`): Student last name.
- `school_id` (`str`): Foreign key matching `schools.id`.
- `school` (`str`): Resolved official institution name.
- `campus_id` (`str`): Foreign key matching `campuses.id`.
- `campus` (`str`): Resolved campus name.
- `degree_program` (`str`): Enrolled degree program.
- `year_level` (`int`): Academic year level (1 to 5).
- `allowance_frequency` (`str`): `'Daily'`, `'Weekly'`, `'Monthly'`, or `'No regular allowance'`.
- `allowance_cents` (`int`): Stored financial budget preference in Philippine Centavos.
- `onboarding_complete` (`bool`): Gate controlling access to the dashboard.
- `schedule_confirmed` (`bool`): Indicates official schedule was reviewed and confirmed.

---

### 3.2 `records`
Generic event-sourced record store for user lifestyle, academic, and financial collections.

| Column | Type | Constraints | Description |
|---|---|---|---|
| `uid` | `TEXT` | `NOT NULL REFERENCES users(uid)` | Owning student identifier |
| `kind` | `TEXT` | `NOT NULL` | Collection kind (see list of 23 collections below) |
| `id` | `TEXT` | `NOT NULL` | Unique record ID within collection |
| `data` | `TEXT` | `NOT NULL` | JSON serialization of record data |

- **Composite Primary Key:** `PRIMARY KEY (uid, kind, id)`
- **Supported Collections (`COLLECTIONS`):**
  1. `subjects`: Academic course subjects.
  2. `schedules`: Legacy schedule records.
  3. `classSessions`: Individual weekly lecture/lab meetings with start/end time.
  4. `tasks`: Academic, work, freelance, and personal tasks.
  5. `projects`: High-level milestone projects.
  6. `taskCategories`: Standardized task groupings (Academic, Personal, Work, etc.).
  7. `accounts`: Financial accounts (Cash, Bank, E-Wallet, Savings).
  8. `transactions`: Income, expense, and transfer ledger entries.
  9. `transactionCategories`: Income and expense categorization tags.
  10. `budgets`: Spending limits scoped to category, start date, and end date.
  11. `obligations`: Loans, debts, and receivables.
  12. `repayments`: Partial and full debt payments.
  13. `receipts`: Ingested receipt OCR records and itemization.
  14. `grades`: Course subject grades and weighted components.
  15. `studySessions`: Logged and planned study blocks.
  16. `savedLocations`: Campus and home commute transit landmarks.
  17. `commuteRoutes`: Route configurations, transit modes, and buffer estimates.
  18. `commuteRecords`: Actual commute logs and variance records.
  19. `recommendations`: Local AI-generated study recommendations.
  20. `userSettings`: UI preferences (dark/light, notifications).
  21. `savingsGoals`: Targeted savings accounts and deadlines.
  22. `bills`: Recurring bills, due dates, and payment history.
  23. `imports`: File import audit logs.

---

### 3.3 `schools`
Official CHED-verified Philippine Higher Education Institutions.

| Column | Type | Constraints | Description |
|---|---|---|---|
| `id` | `TEXT` | `PRIMARY KEY` | Official CHED identifier (e.g. `ched-04071`) |
| `official_name` | `TEXT` | `NOT NULL` | Canonical institution name |
| `normalized_name` | `TEXT` | `NOT NULL` | Lowercase search-normalized string |
| `institution_type` | `TEXT` | `NULLABLE` | SUC, LUC, Private, or Autonomous |
| `region` | `TEXT` | `NULLABLE` | Philippine administrative region (e.g., `Region IV-A`) |
| `source_reference` | `TEXT` | `NOT NULL` | CHED directory reference URL / publication |
| `retrieved_at` | `TEXT` | `NOT NULL` | ISO 8601 data retrieval timestamp |

---

### 3.4 `campuses`
Campus branches attached to verified institutions.

| Column | Type | Constraints | Description |
|---|---|---|---|
| `id` | `TEXT` | `PRIMARY KEY` | Unique campus ID (e.g. `batstateu-alangilan`) |
| `school_id` | `TEXT` | `NOT NULL REFERENCES schools(id)` | Parent institution reference |
| `official_name` | `TEXT` | `NOT NULL` | Official campus designation |
| `province` | `TEXT` | `NULLABLE` | Philippine province |
| `city_or_municipality` | `TEXT` | `NULLABLE` | City or municipality |
| `source_reference` | `TEXT` | `NOT NULL` | Verification source URL / institutional directory |
| `retrieved_at` | `TEXT` | `NOT NULL` | ISO 8601 verification timestamp |

---

### 3.5 `school_aliases`
Alternate spellings, acronyms, and common abbreviations for school search autocomplete.

| Column | Type | Constraints | Description |
|---|---|---|---|
| `school_id` | `TEXT` | `REFERENCES schools(id)` | Matched school identifier |
| `alias` | `TEXT` | `NOT NULL` | Search alias (e.g. `"BatStateU"`, `"BSU"`) |

- **Composite Primary Key:** `PRIMARY KEY (school_id, alias)`

---

### 3.6 `uploads`
Tracks document extraction files, drafts, cryptographic fingerprints, and confirmation states.

| Column | Type | Constraints | Description |
|---|---|---|---|
| `id` | `TEXT` | `PRIMARY KEY` | UUID4 hex identifier |
| `uid` | `TEXT` | `NOT NULL REFERENCES users(uid)` | Uploading student |
| `filename` | `TEXT` | `NOT NULL` | Original uploaded document filename |
| `fingerprint` | `TEXT` | `NOT NULL` | SHA-256 hash of file content |
| `draft` | `TEXT` | `NOT NULL` | JSON draft of extracted rows & warnings |
| `confirmed` | `INTEGER` | `NOT NULL DEFAULT 0` | `1` when student confirmed, `0` if pending |

- **Constraint:** `UNIQUE (uid, fingerprint)` prevents duplicate simultaneous processing by the same user.

---

### 3.7 `directory_requests`
Audit log of student submissions when an institution or campus is unlisted.

| Column | Type | Constraints | Description |
|---|---|---|---|
| `id` | `INTEGER` | `PRIMARY KEY AUTOINCREMENT` | Auto-incrementing request ID |
| `uid` | `TEXT` | `NOT NULL REFERENCES users(uid)` | Submitting student |
| `details` | `TEXT` | `NOT NULL` | User-submitted institution name and verification link |
| `created_at` | `TEXT` | `DEFAULT CURRENT_TIMESTAMP` | Submission timestamp |

---

### 3.8 `auth_attempts`
Rate-limiting tracker for authentication endpoints.

| Column | Type | Constraints | Description |
|---|---|---|---|
| `key` | `TEXT` | `PRIMARY KEY` | SHA-256 hash of client IP address / route prefix |
| `started` | `REAL` | `NOT NULL` | Unix timestamp of the current rate-limit window |
| `count` | `INTEGER` | `NOT NULL` | Counter of failed login/auth attempts |
