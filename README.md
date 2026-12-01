# UniSync AI — V2

**Plan offline. Think smarter. Sync anywhere.**

**Formal Title:**  
*UniSync AI: An Offline-First Cross-Platform Student Management and Intelligent Planning System with Local AI Assistance and Automatic Data Synchronization*

One unified Python Flask application with responsive Jinja templates, modular Python algorithms, vanilla JavaScript, SQLite (local) / Neon PostgreSQL (production), and optional Firebase Authentication. Designed for students, working scholars, and freelancers.

---

## 🚀 Quickstart (Windows PowerShell)

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements-local.txt
Copy-Item .env.example .env
# Optional: configure .env values (leave DATABASE_URL blank for local SQLite)
.\.venv\Scripts\python run.py
```

Open [http://127.0.0.1:5000](http://127.0.0.1:5000).

For production deployment to GitHub + Neon PostgreSQL + Vercel, see [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md) and [docs/DATABASE_ARCHITECTURE.md](docs/DATABASE_ARCHITECTURE.md).

---

## 🧪 Automated Testing

Run the full pytest suite (all 78 tests passing):

```powershell
.\.venv\Scripts\python -m pytest -v
```

Test coverage includes:
- **Algorithms:** Weighted grades, grade projections, number sanitization, budget division, urgency scoring, priority ranking, conflict detection, study allocation heuristic.
- **Authentication & Security:** Firebase session cookie verification, CSRF token validation, role isolation, personalization approval requirements, production security headers.
- **Routes & Workspace:** Public marketing and auth pages, multi-step onboarding lifecycle, all 10 private dashboard modules rendering HTTP 200, CRUD identity scoping.
- **V2 Features:** Multi-session subjects, timetable conflict checks, document OCR extraction & schedule confirmation, custom task categories & safe reassignment, DAG dependency validation, multi-account integer-centavo financial ledger, total balance conservation on transfers, idempotency protection, loan issuance & partial repayments, bill payment lifecycle, receipt parsing & attachment, commute departure calculations with DST guards, data export JSON, and privacy deletion requests.

---

## ✨ Features Implemented in UniSync AI V2

### 1. 📅 Academic Schedule Redesign
- Weekly timetable grid (Monday–Sunday, 07:00–21:00) with subject color accents, lecture vs. laboratory badges, and room assignments.
- Day View, Week View, and List View toggles.
- Subject/Session architectural separation: subjects have stable IDs and one-to-many weekly sessions.
- Manage Subjects dialog: rename, re-color, and archive without breaking linked tasks or grades.

### 2. 📄 Smart Schedule Importer (PDF & Image OCR)
- Upload student portal schedules in PDF, PNG, JPG, or WEBP format.
- Bounded local extraction using PyMuPDF and Tesseract OCR—zero document leakage to third-party AI APIs.
- Interactive review table: students verify and correct recognized subject codes, days, times, and rooms before saving to Firestore.

### 3. ☑ Task & Project Management
- List, Kanban Board (To Do, In Progress, Blocked, Done), and Calendar agenda views.
- Categories (Academic, Personal, Work, Freelance, Financial, Errands, Health & Wellness, Custom).
- Academic tasks link directly to subjects via stable `subjectId`.
- Subtasks checklist builder, progress tracking, recurring tasks, and cyclic dependency guards.
- Python priority scoring based on deadline urgency, workload, importance, and available study hours with explainable rationales.

### 4. 💰 Complete Multi-Account Financial System
- Manual ledger tracking Cash, Bank, GCash, Maya, Savings, and Other e-wallets.
- Integer-centavo monetary math (`money()` function) avoiding floating-point currency errors.
- Internal transfers conserve total balance (`ΔSource + ΔDest = 0`).
- Period budgets with spending progress and overspending alerts.
- Savings goals with monthly contribution calculators and runway projections.
- Loans & Obligations tracker: Money owed to me vs. Money I owe with partial repayment tracking.
- Safe legacy expense compatibility labeled as unreconciled without inventing false account balances.

### 5. 🧾 Smart Receipt & Payment Proof Recognition
- Upload store/restaurant receipts or e-wallet transfer screenshots.
- Local text extraction identifies merchant, date, candidate totals, and suggested categories.
- User confirmation links receipts to transactions with private on-server document storage.

### 6. ⇢ Smart Commute & Arrival Planner
- Saved dorm/home locations, campus destinations, and transport modes (Walking, Jeepney, Bus, Train, Tricycle, Motorcycle taxi, Private vehicle, Combination).
- Departure time calculator: `Class Time - Commute Duration - Arrival Buffer = Departure Recommendation`.
- Timezone-aware datetime math with strict DST ambiguity guards.
- One-click button to record commute transit fares as transportation expenses.

### 7. 🎯 Grade Management & Intelligent Study Planner
- Per-subject gradebooks with custom grading component percentages/weights.
- Target Grade Calculator: calculates exact required score on remaining weight to achieve a desired final grade.
- Smart Study Planner: allocates non-overlapping study blocks around fixed class sessions using Python scheduling heuristics.
- Plan approval workflow atomically persists study sessions to the calendar.

### 8. ✧ UniSync AI Local Intelligence
- Deterministic lifestyle and academic synthesis without fake generative AI.
- Analyzes timetable status, commute departures, financial runway, and priority action items.

### 9. 📱 Cross-Platform Android Architecture
- Shared data contracts, Firestore schema, and REST API conventions documented in [`docs/android-api-contracts.md`](docs/android-api-contracts.md).
- Ready for future native Android or hybrid client integration.

---

## 📁 Repository Map

- `app/routes/`: Flask Blueprints (`public`, `auth`, `workspace`, `api`, `v2`)
- `app/services/`: Modular Python services for subjects, tasks, finance, commute, documents, receipts, planning, and store transactions
- `app/algorithms/`: Independent Python algorithms (`core.py`)
- `app/templates/`: Jinja2 templates (`dashboard/`, `auth/`, `onboarding/`, `components/`)
- `app/static/`: CSS styling (`base.css`), vanilla JavaScript (`dashboard.js`, `modals.js`, `ui.js`, `firebase.js`)
- `tests/`: Pytest suite (`test_algorithms.py`, `test_auth.py`, `test_routes.py`, `test_v2.py`)
- `docs/`: System documentation (`architecture.md`, `v2-audit-report.md`, `android-api-contracts.md`, `firebase.md`, `offline.md`, `verification.md`)
