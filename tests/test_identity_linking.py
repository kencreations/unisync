import time
import pytest
from firebase_admin import auth
from werkzeug.security import generate_password_hash
from app import create_app


@pytest.fixture
def identity(tmp_path, monkeypatch):
    app = create_app({'TESTING': True, 'PRODUCTION': False, 'SECRET_KEY': 'test',
                      'DATABASE': str(tmp_path / 'identity.sqlite')})
    decoded = {'uid': 'firebase-new', 'email': 'owner@example.test', 'email_verified': True,
               'auth_time': time.time(), 'name': 'Synthetic Owner',
               'firebase': {'sign_in_provider': 'google.com', 'identities': {'google.com': ['stable-google-subject']}}}
    monkeypatch.setattr(auth, 'verify_id_token', lambda *a, **kw: dict(decoded))
    client = app.test_client()
    def exchange(**data):
        client.get('/login')
        with client.session_transaction() as session:
            csrf = session['csrf']
        return client.post('/auth/session', json={'idToken': 'verified-test-token', **data}, headers={'X-CSRF-Token': csrf})
    return app, client, decoded, exchange


def seed(app, *, google=None, password=True):
    store = app.extensions['store']
    store.save_profile('original-owner', {'email': 'owner@example.test', 'onboarding_complete': True})
    with store.connect() as db:
        db.execute('UPDATE users SET email=?,password_hash=?,google_id=? WHERE uid=?',
                   ('owner@example.test', generate_password_hash('Original-pass-123') if password else None, google, 'original-owner'))
    key = store.add('original-owner', 'tasks', {'title': 'Preserve this original record'})
    return store, key


def test_new_google_and_repeat_login_keep_one_account(identity):
    app, client, decoded, exchange = identity
    assert exchange().json['redirect'] == '/onboarding'
    assert exchange().status_code == 200
    with app.extensions['store'].connect() as db:
        assert db.execute('SELECT COUNT(*) FROM users').fetchone()[0] == 1


def test_link_requires_password_and_preserves_original_records(identity):
    app, client, decoded, exchange = identity
    store, key = seed(app)
    assert exchange().json['code'] == 'LINK_REQUIRED'
    assert exchange(linkPassword='wrong-password').status_code == 401
    with store.connect() as db:
        assert db.execute('SELECT COUNT(*) FROM users').fetchone()[0] == 1
        assert db.execute('SELECT google_id FROM users').fetchone()[0] is None
    assert exchange(linkPassword='Original-pass-123').status_code == 200
    with client.session_transaction() as session:
        assert session['uid'] == 'original-owner'
    assert store.list('original-owner', 'tasks')[0]['id'] == key
    assert exchange().status_code == 200  # Already linked: no password needed.


def test_recreated_firebase_uid_uses_stable_google_identity(identity):
    app, client, decoded, exchange = identity
    store, key = seed(app, google='stable-google-subject', password=False)
    decoded['uid'] = 'recreated-firebase-uid'
    assert exchange().status_code == 200
    with client.session_transaction() as session:
        assert session['uid'] == 'original-owner'
    with store.connect() as db:
        assert db.execute('SELECT COUNT(*) FROM users').fetchone()[0] == 1
    assert store.list('original-owner', 'tasks')[0]['id'] == key


def test_same_email_different_google_identity_cannot_claim_records(identity):
    app, client, decoded, exchange = identity
    store, key = seed(app, google='different-original-google', password=False)
    result = exchange()
    assert result.status_code == 409 and result.json['code'] == 'RECOVERY_REQUIRED'
    assert store.list('original-owner', 'tasks')[0]['id'] == key


@pytest.mark.parametrize('invalid', ['unverified', 'stale', 'non_google'])
def test_invalid_proofs_cannot_link(identity, invalid):
    app, client, decoded, exchange = identity
    store, key = seed(app)
    if invalid == 'unverified': decoded['email_verified'] = False
    if invalid == 'stale': decoded['auth_time'] = time.time() - 900
    if invalid == 'non_google': decoded['firebase']['sign_in_provider'] = 'password'
    assert exchange(linkPassword='Original-pass-123').status_code == 401
    with store.connect() as db:
        assert db.execute('SELECT google_id FROM users').fetchone()[0] is None


def test_password_login_does_not_fallback_to_firebase(identity, monkeypatch):
    app, client, decoded, exchange = identity
    seed(app, google='stable-google-subject')
    def forbidden(*args, **kwargs): raise AssertionError('Password login contacted Firebase')
    monkeypatch.setattr(auth, 'verify_id_token', forbidden)
    client.get('/login')
    with client.session_transaction() as session: headers = {'X-CSRF-Token': session['csrf']}
    assert client.post('/auth/password', json={'email': ' OWNER@EXAMPLE.TEST ', 'password': 'Original-pass-123'}, headers=headers).status_code == 200
    with client.session_transaction() as session: headers = {'X-CSRF-Token': session['csrf']}
    result = client.post('/auth/password', json={'email': 'missing@example.test', 'password': 'Wrong-pass-123'}, headers=headers)
    assert result.status_code == 401 and 'firebaseRequired' not in result.json
