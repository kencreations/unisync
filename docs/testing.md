# Verification

Run `python -m pytest -q` inside the virtual environment. Tests cover algorithms, invalid inputs, conflict boundaries, capacity/deadline allocation, public assets, anonymous access, CSRF, identity scoping, redirect rules, onboarding, all empty dashboard pages, and logout. In-memory storage and mocked verification are test-only fixtures; there is no demo-auth bypass in the app.

Run Firestore rules tests using the README emulator command. Tests seed data through a rules-disabled test context then verify owner reads, cross-user denial, anonymous denial, client-write denial, and unknown-collection denial. Emulator test success does not verify cloud credentials or deployed rules.

## Live project checklist (not completed without credentials)

- Register with email/password; verify account and root profile, six-step resume, and `/app` entry.
- Sign in with email/password and Google; cancel a popup and test wrong credentials.
- Request password reset and confirm delivered link works.
- Refresh/close/reopen browser; confirm Firebase session cookie protects pages independently of browser Auth.
- Visit `/`, `/login`, `/signup` as a new and returning user; verify correct redirects.
- Attempt missing/forged CSRF and expired/revoked tokens; expect failure.
- Add two users; verify API/browser Firestore access never crosses UIDs. Deploy rules first.
- Save records, check conflict message, fractional hours, grade weight total, budget overspend, and plan approval.
- Exercise cache opt-in, reconnect metadata, logout cache cleanup and other-tab failure messaging.
- Check mobile menu, keyboard focus, 390px/768px/1440px layouts, all form labels, and no horizontal overflow.
- Verify offline fallback and Cache Storage contains no private HTML or API data.

See `verification.md` for results from this build.
