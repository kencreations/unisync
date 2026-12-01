# Firebase and Google authentication setup

1. Create a Firebase project and register a Web app. Copy `apiKey`, `authDomain`, `projectId`, and `appId` to `.env` using `.env.example`.
2. In Authentication → Sign-in method, enable Email/Password and Google. Choose a Google support email and configure the OAuth consent screen as appropriate for your project.
3. Add `localhost` and `127.0.0.1` to Authentication authorized domains for local testing; add your exact production hostname before deployment. Do not use production credentials in public source control.
4. Create Cloud Firestore in Native mode. Deploy `firebase/firestore.rules` and the indexes with Firebase CLI: `firebase deploy --only firestore --project YOUR_PROJECT_ID` after authenticating your CLI. This deployment is a manual operator step.
5. Set `GOOGLE_APPLICATION_CREDENTIALS` to an absolute service-account JSON path outside the repository. Prefer workload/application-default identity in production. The service identity needs appropriate Firebase Auth session management and Firestore access; follow least privilege. Never put the JSON in `static/` or commit it.
6. Generate a random SECRET_KEY with `python -c "import secrets; print(secrets.token_hex(32))"` and save it privately in `.env`.
7. Restart Flask. Register a test account, finish onboarding, and verify redirects, Google popup login, email reset delivery, and logout.

## Security design

Firebase browser authentication persists separately from the server cookie. `/auth/session` requires the same-origin session's CSRF token and a Firebase ID token authenticated within the last five minutes. Admin verifies the ID token with revocation checking, then creates a five-day Firebase session cookie. Every private page and API checks that cookie, including revocation. User identity never comes from request JSON. Logout clears the local server cookie and browser authentication; it does not revoke other devices' sessions. Token theft/global revocation requires an account-security workflow in a future iteration.

CSRF is stored in Flask's signed HTTP-only session, sent in hidden form fields or `X-CSRF-Token`, and validated for every mutation. Production sets Secure, HTTPOnly, SameSite=Lax, and HSTS. The server's own Firestore operations are scoped to the verified UID because Admin bypasses rules. Client writes are denied in Web V1. No custom sync queue circumvents those rules.

References: [Firebase session cookies](https://firebase.google.com/docs/auth/admin/manage-cookies), [Firestore offline persistence](https://firebase.google.com/docs/firestore/manage-data/enable-offline).
