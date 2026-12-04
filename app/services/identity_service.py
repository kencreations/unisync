"""Bind verified provider identities to stable UniSync owners; never merge by email."""
import json
from werkzeug.security import check_password_hash


class IdentityConflict(ValueError):
    def __init__(self, message, code='IDENTITY_CONFLICT', status=409):
        super().__init__(message)
        self.code, self.status = code, status


def resolve_identity(store, decoded, password=None):
    firebase_uid = decoded['uid']
    firebase = decoded.get('firebase', {})
    google_id = (firebase.get('identities', {}).get('google.com') or [None])[0]
    email = str(decoded.get('email') or '').strip().casefold() or None
    if google_id and (not decoded.get('email_verified') or firebase.get('sign_in_provider', 'google.com') != 'google.com'):
        raise IdentityConflict('Sign in directly with your verified Google account.', 'UNVERIFIED_GOOGLE', 401)
    with store.connect() as db:
        db.execute('BEGIN IMMEDIATE')
        if hasattr(store, 'dsn'):
            db.execute('SELECT pg_advisory_xact_lock(hashtext(?))', (email or firebase_uid,))
        by_uid = db.execute('SELECT * FROM users WHERE uid=?', (firebase_uid,)).fetchone()
        by_google = db.execute('SELECT * FROM users WHERE google_id=?', (google_id,)).fetchone() if google_id else None
        by_email = db.execute('SELECT * FROM users WHERE email=?', (email,)).fetchone() if email else None
        owner = by_google or by_uid
        password_verified = False
        if by_google and by_uid and by_google['uid'] != by_uid['uid']:
            raise IdentityConflict('These identities belong to separate accounts. Contact support; records were not merged.')
        if owner and by_email and owner['uid'] != by_email['uid']:
            raise IdentityConflict('This email belongs to another account. Recover the original account; records were not merged.')
        if owner and google_id and owner['google_id'] not in (None, '', google_id):
            raise IdentityConflict('A different Google identity is already connected. Use the original Google account.')
        if owner is None and by_email:
            if not google_id or not by_email['password_hash']:
                raise IdentityConflict('Use the original Google account to recover your records. If unavailable, contact support for verified recovery.', 'RECOVERY_REQUIRED')
            if not isinstance(password, str) or not password:
                raise IdentityConflict('You already have a UniSync account using this email. Enter your existing password to securely connect Google.', 'LINK_REQUIRED')
            if len(password) > 256 or not check_password_hash(by_email['password_hash'], password):
                raise IdentityConflict('The original account password is incorrect. Try again or recover your account.', 'LINK_REQUIRED', 401)
            if by_email['google_id'] not in (None, '', google_id):
                raise IdentityConflict('A different Google account is already connected. Use that account or contact support.')
            owner = by_email
            password_verified = True
        if owner:
            uid = owner['uid']
            profile = json.loads(owner['profile'])
            # A local password owner also needs password proof when a matching UID
            # has no existing Google link (UID strings alone are not a link).
            if google_id and owner['password_hash'] and not owner['google_id'] and not password_verified:
                if not isinstance(password, str) or len(password) > 256 or not check_password_hash(owner['password_hash'], password):
                    raise IdentityConflict('Enter your existing password to securely connect Google.', 'LINK_REQUIRED')
            db.execute('UPDATE users SET email=?,google_id=COALESCE(?,google_id) WHERE uid=?',
                       (email or owner['email'], google_id, uid))
        else:
            uid = firebase_uid
            name = str(decoded.get('name') or '').strip()
            parts = name.rsplit(' ', 1)
            profile = {'name': name, 'first_name': parts[0] if len(parts) == 2 else '',
                       'last_name': parts[1] if len(parts) == 2 else '', 'email': email or '',
                       'email_verified': bool(decoded.get('email_verified')), 'onboarding_complete': False,
                       'onboarding_step': 1, 'onboarding_version': 2}
            db.execute('INSERT INTO users(uid,email,google_id,profile) VALUES(?,?,?,?)',
                       (uid, email, google_id, json.dumps(profile)))
    return uid, profile
