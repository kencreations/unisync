# UniSync AI — Centralized Field Validation Guide

## 1. Overview & Validation Philosophy

All validation logic in UniSync AI is centralized in **authoritative Python modules** (`app/utils/validators.py`, `app/algorithms/core.py`, and `app/services/finance_service.py`). 

### Core Design Rules:
1. **Authoritative Backend Validation:** Frontend JavaScript client validation improves user experience, but every constraint is strictly re-validated on the server.
2. **Centralized Error Reporting:** Multi-field errors raise structured `FieldErrors` with field-by-field messages, rendered as accessible error banners or returned as JSON HTTP 400.
3. **No Direct Float Financials:** All monetary amounts are checked for finiteness, decimal precision ($\le 2$ decimal places), non-negativity, and converted into exact integer centavos (`amountCents`).
4. **Step-Bypass Prevention:** Onboarding steps cannot be skipped out of order via direct URL navigation or forged POST requests.

---

## 2. Shared Validator Functions (`app/utils/validators.py`)

### 2.1 `text(data, key, required=True)`
- **File:** `app/utils/validators.py` (L4-L7)
- **Rules:**
  - Strips leading and trailing whitespace.
  - If `required=True`, rejects empty strings.
  - Enforces maximum character length of 160 characters.
  - Raises `ValueError` with clear, title-cased field name.

### 2.2 `json_object()`
- **File:** `app/utils/validators.py` (L28-L32)
- **Rules:**
  - Extracts and parses request JSON payload safely using `request.get_json(silent=True)`.
  - Aborts with HTTP 400 (`'Expected a JSON object.'`) if the body is null, malformed, or an array.

### 2.3 `record(kind, data)`
- **File:** `app/utils/validators.py` (L9-L25)
- **Rules:**
  - Validates and shapes payloads for standard collections (`subjects`, `schedules`, `tasks`, `transactions`, `grades`).
  - Dates must strictly follow ISO 8601 (`YYYY-MM-DD`).
  - Times must strictly follow 24h format (`HH:MM`) with start time strictly before end time.
  - Numeric ranges: importance (1–5), score (0–100), weight (0–100).

---

## 3. Onboarding Multi-Step Validators

```mermaid
flowchart TD
    StepReq([Incoming Onboarding Request]) --> StepCheck{Step Target}
    
    StepCheck -- Step 1: Personal --> ValidatePersonal[personal_information: Check first_name, last_name, email format]
    ValidatePersonal --> PersonalErrors{Any Errors?}
    PersonalErrors -- Yes --> RaiseFieldErrors[Raise FieldErrors dict]
    PersonalErrors -- No --> ReturnStep1[Return cleaned profile dict]
    
    StepCheck -- Step 2: Academic --> ValidateAcademic[academic_information: Query DB for school_id & campus_id]
    ValidateAcademic --> CheckCampusMatch{campus.school_id == school_id?}
    CheckCampusMatch -- No --> CampusError[Error: Select a campus belonging to this institution]
    CheckCampusMatch -- Yes --> CheckYear[Verify year_level in 1..5 & degree_program <= 160]
    CheckYear --> AcademicErrors{Any Errors?}
    AcademicErrors -- Yes --> RaiseFieldErrors
    AcademicErrors -- No --> ReturnStep2[Return academic profile dict]
    
    StepCheck -- Step 4: Financial --> ValidateFinancial[financial_information: Check frequency in allowed enum]
    ValidateFinancial --> CallMoney[Call money: Convert allowance_amount to Centavos]
    CallMoney --> CheckNoRegular{frequency == 'No regular allowance'?}
    CheckNoRegular -- Yes & amount != 0 --> FinError[Error: Use zero for no regular allowance]
    CheckNoRegular -- No & amount <= 0 --> FinError2[Error: Enter a positive amount]
    CheckNoRegular -- Valid --> ReturnStep4[Return allowance_cents & frequency]
    
    RaiseFieldErrors --> RenderNotice[Display accessible notice banner / HTTP 400]
```

### 3.1 Step 1: `personal_information(data, account_email)`
- **File:** `app/utils/validators.py` (L39-L57)
- **Validated Fields:** `first_name`, `last_name`, `email`.
- **Email Rule:** Verified using RFC 5322 regex pattern `^[^\s@]+@[^\s@]+\.[^\s@]+$`. If student is authenticated, email must match signed-in session email.

### 3.2 Step 2: `academic_information(data, directory)`
- **File:** `app/utils/validators.py` (L59-L79)
- **Validated Fields:** `school_id`, `campus_id`, `degree_program`, `year_level`.
- **Database Cross-Validation:** Queries SQLite `schools` and `campuses` tables. Verifies:
  1. `school_id` exists in `schools`.
  2. `campus_id` exists in `campuses` AND matches `campuses.school_id == school_id`.
  3. `degree_program` is non-empty string $\le 160$ chars.
  4. `year_level` is within `('1', '2', '3', '4', '5')`.

### 3.3 Step 4: `financial_information(data)`
- **File:** `app/utils/validators.py` (L81-L96)
- **Validated Fields:** `allowance_frequency`, `allowance_amount`.
- **Validation Rules:**
  - `allowance_frequency` must be one of: `'Daily'`, `'Weekly'`, `'Monthly'`, `'No regular allowance'`.
  - Amount delegates to `money(allowance_amount)`.
  - If `'No regular allowance'` is selected, amount must equal exactly `0`.
  - If any other frequency is selected, amount must be strictly $> 0$.
  - Output is formatted as `allowance_cents` integer centavos.

---

## 4. Number & Monetary Range Validation

### 4.1 Number Sanitizer: `number(value, minimum, maximum)`
- **File:** `app/algorithms/core.py` (L4-L7)
- Enforces:
  - Finiteness check via `math.isfinite(value)` — strictly rejects `NaN`, `+Inf`, and `-Inf`.
  - Range boundaries: `minimum <= value <= maximum`.
  - Converts safely to float.

### 4.2 Exact Centavos Converter: `money(value, signed=False)`
- **File:** `app/services/finance_service.py` (L9-L13)
- Implemented using Python's authoritative `decimal.Decimal`:
  ```python
  def money(value, signed=False) -> int:
      try:
          amount = Decimal(str(value))
      except InvalidOperation:
          raise ValueError('Enter a valid amount.')
      if not amount.is_finite() or abs(amount) > Decimal('100000000') or (not signed and amount < 0) or amount * 100 != (amount * 100).to_integral_value():
          raise ValueError('Amounts must have at most two decimals and be within range.')
      return int(amount * 100)
  ```
- **Guarantees:**
  - Rejects inputs with more than two decimal places (e.g. `10.001` throws `ValueError`).
  - Rejects negative values when `signed=False`.
  - Rejects amounts exceeding PHP 100,000,000.
  - Eliminates binary floating-point rounding errors entirely.

---

## 5. Step Progression & Bypass Prevention

Implemented in `app/routes/onboarding.py` (`get_onboarding_step` and `require_step`):

```python
def get_onboarding_step(profile, subjects=(), meetings=()):
    if not (profile.get('first_name') and profile.get('last_name') and profile.get('email')):
        return 1
    if not (profile.get('school_id') and profile.get('campus_id') and profile.get('degree_program') and profile.get('year_level')):
        return 2
    if not (profile.get('schedule_confirmed') and schedule_valid(subjects, meetings)):
        return 3
    if not (profile.get('allowance_frequency') and profile.get('allowance_cents') is not None):
        return 4
    return 5
```

- If a student on Step 2 manually edits the browser URL to `/onboarding?step=5`, the `require_step(target_step)` helper detects missing prerequisite fields and forces a redirect to their actual active step (`/onboarding?step=2`).
- Onboarding state is saved incrementally after each successful step submission, allowing students to log out and resume without data loss.
