# UniSync AI — Philippine Higher Education Institution Directory

## 1. Directory Overview & Purpose

UniSync AI provides an authoritative, offline-capable directory of Philippine Higher Education Institutions (HEIs) integrated directly into **Step 2 (Academic Information)** of the student onboarding flow. 

Instead of manual text entry which leads to fragmented and inconsistent school names, students search and link their academic records against verified institutions listed by the **Commission on Higher Education (CHED)**.

---

## 2. Directory Statistics & Coverage

| Metric | Total Count | Verification Source |
|---|---|---|
| **Official Institutions (`schools`)** | **2,843** | CHED Official Directory of Higher Education Institutions |
| **Verified Campuses (`campuses`)** | **2,853** | CHED Directory + Official Institutional Registries |
| **Search Aliases (`school_aliases`)** | **2,867** | Acronyms, colloquial names, and common abbreviations |
| **Batangas State University Campuses** | **11** | BatStateU The National Engineering University Official Campus Directory |

---

## 3. Data Sources & Retrieval Details

1. **Primary CHED Dataset:**
   - **Source:** Commission on Higher Education (CHED) Public Records & SUC/HEI Masterlists.
   - **Source URL:** `https://ched.gov.ph/`
   - **Dataset Snapshot Timestamp:** `2026-11-24T05:48:52.199934+00:00`
   - **Coverage:** State Universities and Colleges (SUCs), Local Universities and Colleges (LUCs), Private Universities, and Autonomous / Deregulated Colleges across all 17 Philippine administrative regions.

2. **Campus-Enrichment Dataset (`data/campus-enrichment.json`):**
   - **Source:** Official institutional campus directories.
   - **BatStateU Reference URL:** `https://batstate-u.edu.ph/campuses/`
   - **Enriched Campuses for Batangas State University (`ched-04071`):**
     1. `batstateu-pablo-borbon`: Pablo Borbon (Main Campus I, Batangas City)
     2. `batstateu-alangilan`: Alangilan (Main Campus II, Batangas City)
     3. `batstateu-lipa`: Lipa Campus
     4. `batstateu-nasugbu`: ARASOF-Nasugbu Campus
     5. `batstateu-malvar`: JPLPC-Malvar Campus
     6. `batstateu-balayan`: Balayan Campus
     7. `batstateu-lemery`: Lemery Campus
     8. `batstateu-rosario`: Rosario Campus
     9. `batstateu-san-juan`: San Juan Campus
     10. `batstateu-lobo`: Lobo Campus
     11. `batstateu-mabini`: Mabini Campus
   - **Aliases Registered:** `"BatStateU"`, `"BSU"`, `"Batangas State U"`.

---

## 4. Entity Relationships & Schema

```mermaid
erDiagram
    schools ||--o{ campuses : "contains 1 or more"
    schools ||--o{ school_aliases : "indexed by"
    users ||--o{ directory_requests : "submits"
    
    schools {
        TEXT id PK "e.g. ched-04071"
        TEXT official_name "Canonical CHED name"
        TEXT normalized_name "Lowercase search target"
        TEXT institution_type "SUC / LUC / Private"
        TEXT region "e.g. Region IV-A"
        TEXT source_reference "Verification URL"
        TEXT retrieved_at "Timestamp"
    }
    
    campuses {
        TEXT id PK "e.g. batstateu-alangilan"
        TEXT school_id FK "References schools(id)"
        TEXT official_name "Campus branch title"
        TEXT province "e.g. Batangas"
        TEXT city_or_municipality "e.g. Batangas City"
        TEXT source_reference "Verification source"
        TEXT retrieved_at "Timestamp"
    }
    
    school_aliases {
        TEXT school_id FK "References schools(id)"
        TEXT alias PK "e.g. batstateu"
    }
```

---

## 5. Duplicate & Conflict Resolution Strategy

1. **Source Identifier Conflicts & Satellite Campus Pruning:**
   - In raw CHED reports, some satellite branches were occasionally issued distinct CHED IDs (e.g. `ched-04072` through `ched-04081`), while others were lumped together under the main campus.
   - UniSync resolves this by preserving the canonical primary institutional ID (`ched-04071` for **Batangas State University**) and mapping all 11 constituent campuses as relational child rows in `campuses` referencing `school_id = 'ched-04071'` with standardized titles (`Alangilan Campus`, `Pablo Borbon Campus`, etc.).
   - Satellite institution records (`institution_type LIKE '%Satellite%'`) are filtered out of the `/api/onboarding/schools` search query.
   - To preserve search accessibility, all satellite branch names (such as `"Batangas State University-Alangilan"`, `"Batangas State University-Lipa"`) are registered as indexed entries in `school_aliases` pointing to parent `ched-04071`. When a student searches for any satellite branch, the search resolves directly to the canonical parent institution.
   - Redundant campus placeholders (e.g., `ched-04071-location`) are automatically deleted during enrichment.
   - Developer-facing reconciliation notices have been eliminated from the student-facing onboarding interface.
2. **Case-Insensitive Searching:**
   - The `normalized_name` column in `schools` and the `alias` column in `school_aliases` are pre-normalized to lowercase.
   - Autocomplete search queries match across both official names and common abbreviations.
3. **Campus Relationship Enforcement:**
   - In `app/routes/onboarding.py`, when a student submits Step 2 (`school_id` and `campus_id`), the backend validates that `campus.school_id == submitted.school_id`. Submitting a mismatched school and campus is rejected with HTTP 400.

---

## 6. Directory Correction Mechanism

If a student attends a newly established college or an unlisted campus:
1. The student clicks **"School or campus not listed?"** on Step 2.
2. A lightweight modal prompts for the institution name, campus, and an official website verification URL.
3. Submitting triggers `POST /api/onboarding/directory-request`.
4. The request is persisted into the `directory_requests` table with foreign key `uid = current_user.uid`.
5. **Security & Data Integrity Rule:** Unverified student submissions never inject unverified entries directly into the production `schools` or `campuses` tables. They are logged for verification and batch promotion.

---

## 7. Import & Update Instructions

To reload or update the directory dataset from `data/schools.json`:

```python
from app.database import SQLiteStore
from app.school_directory import load_directory

store = SQLiteStore("instance/unisync.sqlite3")
load_directory(store, dataset_path="data/schools.json")
```

The `load_directory()` function runs inside an atomic transaction, using SQLite `ON CONFLICT(id) DO UPDATE` to update institutional metadata without damaging foreign key relationships.
