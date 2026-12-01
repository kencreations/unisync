# UniSync AI — Authentication & Security Setup Guide

## 1. Authentication Architecture

UniSync AI provides a dual-mode, highly resilient authentication subsystem designed for offline-friendly student productivity:
1. **Primary Local Authentication:** Standalone, zero-cloud username/email and password authentication powered by Werkzeug secure password hashing (`scrypt`/`pbkdf2`) and signed Flask session cookies (`unisync_session`).
2. **Federated Google Sign-In & Firebase Compatibility:** Seamless Google Sign-In with same-origin reverse proxying and backward compatibility for existing Firebase users.

```mermaid
flowchart TD
    User([Student]) --> Entry{Sign In Method}
    
    Entry -- Email / Password --> LocalAuth[POST /auth/password]
    LocalAuth --> CheckRateLimit{Rate Limit OK?<br/>Max 20 attempts/5m}
    CheckRateLimit -- Exceeded --> 429[HTTP 429 Too Many Requests]
    CheckRateLimit -- OK --> VerifyLocalUser{User Exists in SQLite?}
    VerifyLocalUser -- Local Found --> CheckHash{check_password_hash}
    CheckHash -- Valid --> SetSession[Set 'unisync_session' Cookie]
    CheckHash -- Invalid --> 401[HTTP 401 Invalid Credentials]
    VerifyLocalUser -- Not in SQLite --> FallbackFirebase{Check Firebase Auth}
    FallbackFirebase -- Firebase Account --> ImportUser[Call import_firebase_user] --> SetSession
    
    Entry -- Google Sign-In --> GoogleAuth[Client Google Redirect Flow]
    GoogleAuth --> HelperProxy[/__auth/ Redirect Helper Proxy]
    HelperProxy --> GetIDToken[Obtain Firebase ID Token]
    GetIDToken --> PostSession[POST /auth/session]
    PostSession --> VerifyToken[Firebase Admin verify_id_token]
    VerifyToken --> LinkGoogle[Link google_id & Ensure SQLite User]
    LinkGoogle --> SetSession
    
    SetSession --> CheckOnboarding{Onboarding Complete?}
    CheckOnboarding -- No --> RedirectOnboarding[Redirect /onboarding]
    CheckOnboarding -- Yes --> RedirectApp[Redirect /app]
```

---

## 2. Authentication Methods

### 2.1 Local Registration (`POST /auth/register`)
- **Route:** `app/routes/auth.py` (`register()`)
- **Payload:** JSON `{ "first_name": "...", "last_name": "...", "email": "...", "password": "...", "confirm_password": "..." }`
- **Validation Rules:**
  - Password and confirm password must match exactly.
  - Password length must be $\ge 8$ and $\le 256$ characters.
  - Email must be valid RFC 5322 format and checked case-insensitively against SQLite `users`.
  - First and last names must be non-empty strings ($\le 160$ chars).
- **Security:** Password is hashed via `werkzeug.security.generate_password_hash(password)`.
- **Response:** HTTP 200 `{ "redirect": "/onboarding?step=1" }` with active session.

### 2.2 Local Password Login (`POST /auth/password`)
- **Route:** `app/routes/auth.py` (`password_login()`)
- **Payload:** JSON `{ "email": "...", "password": "..." }`
- **Rate Limiting:** Enforced via `rate_limit()` in `app/routes/auth.py`. Client IP is hashed (SHA-256). Max 20 attempts per 5 minutes.
- **Verification:** Retrieves password hash from `users` table; executes `check_password_hash(hash, password)`.
- **Response:** HTTP 200 `{ "redirect": "/app" }` (or `/onboarding` if incomplete).

### 2.3 Google Sign-In & Same-Origin Redirect Helper
- **The Challenge:** Browsers increasingly block third-party cookies in iframes, causing Google OAuth popup flows on external domains (`*.firebaseapp.com`) to fail or hang indefinitely.
- **The Solution:** UniSync implements a same-origin proxy endpoint at `/__/auth/<path:helper_path>` in `app/routes/auth.py`. 
- **Operation:**
  1. The client triggers `signInWithRedirect` targeting the same-origin helper.
  2. The Google OAuth token is returned directly to the application's origin without third-party iframe restrictions.
  3. The resulting Google ID token is posted to `/auth/session`.
  4. The backend verifies the token with Firebase Admin SDK, creates/links the user in SQLite `users` with their `google_id`, and sets the signed session cookie.

---

## 3. Session Management & Onboarding Guard

### 3.1 Signed Session Cookie (`unisync_session`)
- Encrypted and signed using Flask's `SECRET_KEY` via `itsdangerous`.
- Flags: `HttpOnly = True`, `SameSite = 'Lax'`, `Secure = True` (in production).
- Session expiration: 30 days rolling lifetime.

### 3.2 Access Guard (`@login_required`)
Defined in `app/services/auth_service.py`:
```python
def login_required(func):
    @wraps(func)
    def wrapped(*args, **kwargs):
        identity = verify_session()
        if not identity:
            if request.path.startswith('/api/'):
                return jsonify({'error': 'Unauthorized'}), 401
            return redirect(f'/login?next={quote(request.full_path)}')
        return func(*args, user=identity, **kwargs)
    return wrapped
```

---

## 4. Environment Variables Configuration

Copy `.env.example` to `.env` in the project root:

```ini
# Flask Security
SECRET_KEY=generate-a-strong-random-hex-key-here-do-not-commit
FLASK_ENV=development
PORT=5000

# SQLite Database Location
SQLITE_DB_PATH=instance/unisync.sqlite3

# Document Storage & Limits
UPLOAD_FOLDER=instance/uploads
MAX_CONTENT_LENGTH=10485760

# Optional Firebase Integration (Leave blank to use pure local SQLite)
FIREBASE_PROJECT_ID=
FIREBASE_CLIENT_EMAIL=
FIREBASE_PRIVATE_KEY=
```

> [!NOTE]
> UniSync AI operates in 100% standalone local mode if Firebase variables are omitted. Firebase credentials are only required if connecting to legacy cloud accounts or Google OAuth.

---

## 5. Troubleshooting Common Authentication Issues

| Issue | Root Cause | Solution |
|---|---|---|
| **Google Sign-In Popup Hangs** | Third-party cookie blocking by browser privacy settings. | UniSync already uses `signInWithRedirect` through the same-origin `/__/auth/` helper. Avoid switching to popup mode. |
| **HTTP 429 Too Many Requests** | Exceeded 20 failed login attempts within 5 minutes. | Wait 5 minutes for the window to reset, or clear the `auth_attempts` table row in SQLite. |
| **HTTP 400 Bad Request on Form Submit** | Missing or expired CSRF token. | Ensure `<meta name="csrf-token" content="...">` is present and sent in the `X-CSRF-Token` request header. |
| **Immediate Redirect back to `/onboarding`** | Student has not completed all 5 onboarding steps. | Verify `profile.onboarding_complete` is set to `1` or `True` in SQLite `users`. |
