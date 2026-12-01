# UniSync AI — Cross-Platform Android Architecture & API Contracts

**Document Version:** 2.0  
**Target Platform:** Web (Flask/Jinja) + Future Android Application (Kotlin/Jetpack Compose or Capacitor)  
**Backend:** Python 3 + Flask + Firebase Admin SDK  
**Database:** Cloud Firestore with Offline Persistence  

---

## 1. Architectural Boundary Principles

1. **Flask Server Does Not Run On Mobile:**  
   The Flask server and Jinja templating engine run in server environments. The future Android client must never assume a local Flask server exists on the phone.
2. **Authoritative Cloud Synchronization:**  
   Both the Web client and the Android client interface with the same Cloud Firestore database and Firebase Authentication system under the identical per-user root:  
   `users/{uid}/{collection}/{id}`.
3. **Pure Logic Portability:**  
   Algorithms for integer-centavo monetary balance calculations, commute departure calculations, task priority scoring, and weighted grade analysis are authored in Python on the backend. For offline Android use, these deterministic algorithms will be mirrored in Kotlin or executed via local on-device runtimes.
4. **Local AI Inference Boundary:**  
   Generative or explanatory AI on Android must run via on-device runtimes (such as Gemini Nano or LiteRT) without requiring a remote Python server. Numerical calculations (grades, centavos, arrival time math) remain deterministic and authoritative.

---

## 2. Shared Data Models & Schemas

All entities utilize stable, immutable string IDs (UUIDv4 or alphanumeric keys). Foreign key references strictly use entity IDs (e.g., `subjectId`, `accountId`), never volatile free-text display names.

### A. Academic Module
```typescript
interface Subject {
  id: string;               // Stable identifier
  subjectCode: string;     // e.g. "CPE 2108"
  subjectName: string;     // e.g. "Programming Logic and Design"
  shortName: string;       // e.g. "Prog Logic"
  color: string;           // Hex color (e.g. "#6654a4")
  instructor: string;      // e.g. "Dr. Santos"
  semester: string;        // e.g. "1st Semester"
  academicYear: string;    // e.g. "2026-2027"
  status: "active" | "archived";
  schemaVersion: 2;
}

interface ClassSession {
  id: string;
  subjectId: string;       // References Subject.id
  dayOfWeek: "Monday" | "Tuesday" | "Wednesday" | "Thursday" | "Friday" | "Saturday" | "Sunday";
  startTime: string;       // "HH:MM" (24-hour, e.g. "08:00")
  endTime: string;         // "HH:MM" (24-hour, e.g. "10:00")
  room: string;            // e.g. "Rm 302"
  campusLocationId: string;// References SavedLocation.id
  sessionType: "Lecture" | "Laboratory" | "Seminar" | "Tutorial";
  timezone: string;        // e.g. "Asia/Manila"
  effectiveStartDate: string; // ISO date "YYYY-MM-DD"
  effectiveEndDate: string;   // ISO date "YYYY-MM-DD"
  schemaVersion: 2;
}
```

### B. Tasks & Projects Module
```typescript
interface Task {
  id: string;
  title: string;
  description: string;
  categoryId: string;      // References TaskCategory.id
  subjectId: string;       // Optional: References Subject.id
  projectId: string;       // Optional: References Project.id
  priority: 1 | 2 | 3 | 4 | 5;
  status: "todo" | "doing" | "blocked" | "done";
  startDate: string;       // ISO date "YYYY-MM-DD"
  dueDate: string;         // ISO date "YYYY-MM-DD"
  estimatedHours: number;  // min 0.25
  actualHours: number;
  estimatedCostCents: number; // Integer centavos
  progress: number;        // 0 to 100
  subtasks: Array<{ title: string; done: boolean }>;
  dependencies: string[];  // Array of prerequisite Task.ids (DAG verified, no cycles)
  recurrence: "" | "weekly" | "monthly";
  completed: boolean;
  schemaVersion: 2;
}
```

### C. Financial Ledger Module
```typescript
interface Account {
  id: string;
  name: string;            // e.g. "GCash Main", "BDO Savings"
  type: "cash" | "bank" | "ewallet" | "savings" | "other";
  openingBalanceCents: number; // Signed integer centavos (₱1,000.00 = 100000)
  currency: "PHP";
  schemaVersion: 2;
}

interface Transaction {
  id: string;              // Operation / Idempotency Key
  type: "income" | "expense" | "transfer" | "loan_given" | "loan_received" | 
        "repayment_received" | "repayment_made" | "refund" | "adjustment";
  amountCents: number;     // Integer centavos (always positive except signed adjustment)
  date: string;            // ISO date "YYYY-MM-DD"
  accountId: string;       // Source Account.id
  destinationAccountId: string; // Destination Account.id (for transfers)
  categoryId: string;      // References TransactionCategory.id
  merchant: string;
  description: string;
  receiptId?: string;      // References Receipt.id
  obligationId?: string;   // References Obligation.id (for loans & repayments)
  requestFingerprint: string; // SHA-256 for replay protection
  schemaVersion: 2;
}
```

### D. Commute & Transit Module
```typescript
interface CommuteRoute {
  id: string;
  name: string;
  originId: string;        // References SavedLocation.id (e.g. Dorm)
  destinationId: string;   // References SavedLocation.id (e.g. Campus)
  mode: "Walking" | "Bicycle" | "Jeepney" | "Tricycle" | "Bus" | "Train" | 
        "Motorcycle taxi" | "Private vehicle" | "Combination";
  minutes: number;         // Travel duration
  buffer: number;          // Arrival buffer minutes
  fareCents: number;       // Estimated fare in integer centavos
  notes: string;
  schemaVersion: 2;
}
```

---

## 3. Server REST API Specifications

The Android application can interact with the server API using Firebase ID Tokens in the `Authorization` header (`Bearer <firebase_token>`):

### State Synchronization
- **Endpoint:** `GET /api/v2/state`
- **Response:** Complete JSON object containing all normalized user collections (`subjects`, `classSessions`, `tasks`, `accounts`, `transactions`, `budgets`, `obligations`, `commuteRoutes`, etc.).

### Atomic Record Mutation
- **Endpoint:** `POST /api/v2/<action>`
- **Actions:**
  - `classes`: Create or edit subject and session timetable.
  - `tasks`: Create or update task, subtasks, and dependencies.
  - `recur-task`: Advance completed recurring task to next cycle.
  - `accounts`: Open financial account with integer centavos.
  - `transactions`: Post idempotent transaction or transfer.
  - `budgets`: Set period or category budget limit.
  - `commute-routes`: Define commute paths and buffers.
  - `commute-estimates`: Compute departure schedule.
  - `grades`: Record weighted grade component.
  - `archive`: Soft-archive record (`kind`, `id`).

---

## 4. Offline Synchronization & Conflict Rules

1. **Monetary Conservation Rule:**  
   Account balances are projections derived from initial balances and ledger entries. Transfers require both source and destination accounts to exist and balance must be conserved (`ΔSource + ΔDest = 0`).
2. **Idempotency & Replay Protection:**  
   Every financial write carries a client-generated UUID `idempotencyKey`. If a client retries due to intermittent connectivity, identical payloads return `duplicate: true` without re-executing balance deductions.
3. **Cyclic Dependency Guards:**  
   Task dependency chains are validated as Directed Acyclic Graphs (DAG). Any edge that forms a cycle is rejected with HTTP 400.
4. **DST & Ambiguous Time Guards:**  
   Departure time calculations strictly reject non-existent or ambiguous local wall clock times across Daylight Saving Time boundaries using IANA timezone definitions.
