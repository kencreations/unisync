"""SQLite authentication regression tests; Google verification is mocked, not claimed live."""
import time
from firebase_admin import auth
from app import create_app
from conftest import MemoryStore

def exchange_app(monkeypatch,tmp_path):
    app=create_app({'TESTING':True,'SECRET_KEY':'test','DATABASE':str(tmp_path/'auth.sqlite'),'PRODUCTION':False,'SESSION_COOKIE_SECURE':False})
    store=app.extensions['store']
    store.save_profile('alice',{'onboarding_complete':True,'email':'alice@example.com'})
    app.extensions['legacy_store']=MemoryStore()
    monkeypatch.setattr(auth,'verify_id_token',lambda *a,**kw: {'uid':'alice','auth_time':time.time(),'email':'alice@example.com'})
    return app,store

def token(client):
    client.get('/login')
    with client.session_transaction() as session:return session['csrf']

def test_session_cookie_exchange(monkeypatch,tmp_path):
    app,store=exchange_app(monkeypatch,tmp_path);client=app.test_client();csrf=token(client)
    response=client.post('/auth/session',json={'idToken':'verified-token','uid':'bob'},headers={'X-CSRF-Token':csrf})
    assert response.status_code==200 and response.json['redirect']=='/app'
    cookies=' '.join(response.headers.getlist('Set-Cookie'))
    assert 'HttpOnly' in cookies and 'SameSite=Lax' in cookies
    with client.session_transaction() as session:
        assert session['uid']=='alice' and session['csrf']!=csrf
    assert 'verify_token;dur=' in response.headers['Server-Timing']
    assert not store.profile('bob')

def test_old_authentication_rejected(monkeypatch,tmp_path):
    app,_=exchange_app(monkeypatch,tmp_path)
    monkeypatch.setattr(auth,'verify_id_token',lambda *a,**kw: {'uid':'alice','auth_time':time.time()-600})
    client=app.test_client()
    assert client.post('/auth/session',json={'idToken':'old'},headers={'X-CSRF-Token':token(client)}).status_code==401

def test_missing_config_returns_service_unavailable(tmp_path):
    app=create_app({'TESTING':True,'SECRET_KEY':'test','DATABASE':str(tmp_path/'a.sqlite'),'FIREBASE_PROJECT_ID':'','FIREBASE_WEB':{'apiKey':''}})
    client=app.test_client()
    assert b'Google sign-in is unavailable' in client.get('/login').data
    assert client.post('/auth/session',json={'idToken':'anything'},headers={'X-CSRF-Token':token(client)}).status_code==503

def test_json_array_rejected(signed,csrf):
    assert signed.post('/api/records/tasks',json=[],headers=csrf).status_code==400

def test_personalization_required_for_approval(signed,app,csrf):
    app.extensions['store'].save_profile('alice',{'personalization':False})
    assert signed.post('/api/plan/approve',json={},headers=csrf).status_code==403

def test_production_requires_secret():
    import pytest
    with pytest.raises(RuntimeError):create_app({'PRODUCTION':True,'SECRET_KEY':None})

def test_completion_uses_owner_and_boolean(signed,app,csrf):
    store=app.extensions['store']
    key=store.add('alice','tasks',{'title':'Read','due':'2026-12-01'})
    response=signed.patch('/api/records/tasks/'+key,json={'completed':True,'uid':'bob'},headers=csrf)
    assert response.status_code==200
    assert store.list('alice','tasks')[0]['completed'] is True
    assert not store.list('bob','tasks')
    assert signed.patch('/api/records/tasks/'+key,json={'completed':'true'},headers=csrf).status_code==400

def test_google_identity_and_unverified_email(monkeypatch,tmp_path):
    app,store=exchange_app(monkeypatch,tmp_path);client=app.test_client()
    decoded={'uid':'alice','auth_time':time.time(),'email':'alice@example.com','email_verified':False,'firebase':{'identities':{'google.com':['google-stable-id']}}}
    monkeypatch.setattr(auth,'verify_id_token',lambda *args,**kw:decoded)
    csrf=token(client)
    assert client.post('/auth/session',json={'idToken':'test'},headers={'X-CSRF-Token':csrf}).status_code==401
    decoded['email_verified']=True
    assert client.post('/auth/session',json={'idToken':'test'},headers={'X-CSRF-Token':csrf}).status_code==200
    with store.connect() as db:
        assert db.execute('SELECT google_id FROM users WHERE uid=?',('alice',)).fetchone()[0]=='google-stable-id'

def test_google_failure_and_rate_limit(monkeypatch,tmp_path):
    app,_=exchange_app(monkeypatch,tmp_path);client=app.test_client();csrf=token(client)
    def fail(*a,**kw):raise ValueError('private internals')
    monkeypatch.setattr(auth,'verify_id_token',fail)
    for _ in range(20):
        response=client.post('/auth/session',json={'idToken':'bad'},headers={'X-CSRF-Token':csrf})
        assert response.status_code==401 and 'private internals' not in response.text
    assert client.post('/auth/session',json={'idToken':'bad'},headers={'X-CSRF-Token':csrf}).status_code==429


def test_local_registration_and_sessions_survive_restart_but_not_password_change(tmp_path, monkeypatch):
    from werkzeug.security import generate_password_hash
    def forbidden(*args, **kwargs):
        raise AssertionError('Local auth must not contact Firebase')
    monkeypatch.setattr(auth,'get_user_by_email',forbidden)
    config={'TESTING':True,'SECRET_KEY':'persistent-test','DATABASE':str(tmp_path/'local.sqlite'),'FIREBASE_PROJECT_ID':'','FIREBASE_WEB':{},'PRODUCTION':False}
    app=create_app(config)
    client=app.test_client()
    response=client.post('/auth/register',json={'first_name':'Local','last_name':'Student','email':'local@example.test','password':'Test-password-123','confirm_password':'Test-password-123'},headers={'X-CSRF-Token':token(client)})
    assert response.status_code==200
    with client.session_transaction() as saved:
        uid=saved['uid']
        assert saved['credential_version']
    cookie=client.get_cookie('session').value
    restarted=create_app(config).test_client()
    restarted.set_cookie('session',cookie)
    assert restarted.get('/app').location=='/onboarding'
    with app.extensions['store'].connect() as db:
        db.execute('UPDATE users SET password_hash=? WHERE uid=?',(generate_password_hash('Changed-password-123'),uid))
    assert restarted.get('/app').location=='/login'
    assert client.get('/app').location=='/login'


def test_google_clock_skew_and_email_conflict(monkeypatch, tmp_path):
    app, store = exchange_app(monkeypatch, tmp_path)
    client = app.test_client()
    csrf = token(client)
    # 1. Small positive clock skew (token auth_time 2s ahead of local clock) should succeed
    monkeypatch.setattr(auth, 'verify_id_token', lambda *a, **kw: {'uid': 'alice', 'auth_time': time.time() + 2, 'email': 'alice@example.com'})
    assert client.post('/auth/session', json={'idToken': 'skew'}, headers={'X-CSRF-Token': csrf}).status_code == 200
    # 2. Different UID claiming an existing email returns 409 without creating an orphaned user row
    with store.connect() as db:
        db.execute('UPDATE users SET email=? WHERE uid=?', ('alice@example.com', 'alice'))
    with client.session_transaction() as s:
        csrf = s['csrf']
    monkeypatch.setattr(auth, 'verify_id_token', lambda *a, **kw: {'uid': 'google_dup', 'auth_time': time.time(), 'email': 'alice@example.com', 'email_verified': True})
    res = client.post('/auth/session', json={'idToken': 'dup'}, headers={'X-CSRF-Token': csrf})
    assert res.status_code == 409
    with store.connect() as db:
        assert db.execute('SELECT 1 FROM users WHERE uid=?', ('google_dup',)).fetchone() is None
