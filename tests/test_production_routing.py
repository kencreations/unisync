"""Exercise the deployed entrypoint with HTTPS security and isolated persistence."""
import importlib.util
import json
from pathlib import Path
import pytest
from app import create_app

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def production(monkeypatch, tmp_path):
    import app
    factory = lambda: create_app({'TESTING': True, 'PRODUCTION': True,
        'SECRET_KEY': 'routing-test-only', 'DATABASE': str(tmp_path / 'routing.sqlite'),
        'SERVER_NAME': 'routing.example.test', 'PREFERRED_URL_SCHEME': 'https'})
    monkeypatch.setattr(app, 'create_app', factory)
    spec = importlib.util.spec_from_file_location('production_server', ROOT / 'server.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.app


def test_native_flask_routing_configuration():
    config = json.loads((ROOT / 'vercel.json').read_text())
    assert config['framework'] == 'flask'
    assert 'server.py' in config['functions']
    assert not config.get('rewrites'), 'Native Flask routing must retain the original request path'
    assert not (ROOT / 'app.py').exists()


def test_public_static_auth_and_missing_routes(production):
    client = production.test_client()
    for path in ('/', '/login', '/signup', '/forgot-password', '/privacy', '/terms'):
        for _ in range(2):  # Direct navigation and refresh
            response = client.get(path)
            assert response.status_code == 200, path
            assert b'UniSync' in response.data
    for path in ('/static/css/base.css', '/static/js/ui.js', '/static/manifest.json', '/sw.js'):
        assert client.get(path).status_code == 200, path
    assert client.get('/static/manifest.json').json['start_url'] == '/app'
    assert client.get('/sw.js').headers['Service-Worker-Allowed'] == '/'
    for path in ('/app', '/app/tasks', '/app/finances', '/onboarding'):
        response = client.get(path)
        assert response.status_code == 302 and response.location == '/login'
    assert client.get('/api/v2/state').status_code == 401
    assert client.get('/api/v2/state').is_json
    assert client.get('/missing-routing-test').status_code == 404
    assert b'back on track' in client.get('/missing-routing-test').data
    assert client.get('/api/missing-routing-test').status_code == 404
    assert client.get('/api/missing-routing-test').is_json
    assert client.get('/server.py').status_code == 404


def test_register_login_dashboard_and_api_refresh(production):
    client = production.test_client()
    def token():
        client.get('/login')
        with client.session_transaction() as session:
            return {'X-CSRF-Token': session['csrf']}
    data = {'first_name': 'Routing', 'last_name': 'Tester', 'email': 'routing@example.test',
            'password': 'Synthetic-route-password-123', 'confirm_password': 'Synthetic-route-password-123'}
    assert client.post('/auth/register', json=data).status_code == 400
    result = client.post('/auth/register', json=data, headers=token())
    assert result.status_code == 200 and result.json['redirect'] == '/onboarding'
    assert any(cookie.startswith('session=') and 'Secure' in cookie for cookie in result.headers.getlist('Set-Cookie'))
    with client.session_transaction() as session:
        uid = session['uid']
    assert client.get('/app').location == '/onboarding'
    # Synthetic test fixture only; production onboarding is not bypassed.
    production.extensions['store'].save_profile(uid, {'onboarding_complete': True})
    assert client.post('/auth/logout', headers=token()).status_code == 200
    result = client.post('/auth/password', json=data, headers=token())
    assert result.status_code == 200 and result.json['redirect'] == '/app'
    for path in ('/app', '/app/schedule', '/app/tasks', '/app/finances', '/app/grades',
                 '/app/planner', '/app/ai', '/app/analytics', '/app/settings', '/api/v2/state'):
        for _ in range(2):
            assert client.get(path).status_code == 200, path


def test_dashboard_snapshot_uses_one_owner_scoped_connection(production, monkeypatch):
    from contextlib import contextmanager
    from app.services.v2_store import read_state
    store = production.extensions['store']
    store.save_profile('owner', {})
    store.save_profile('other', {})
    own = store.add('owner', 'tasks', {'title': 'Own synthetic task'})
    other = store.add('other', 'tasks', {'title': 'Other synthetic task'})
    calls = []
    connect = store.connect
    @contextmanager
    def counted():
        calls.append(True)
        with connect() as db:
            yield db
    monkeypatch.setattr(store, 'connect', counted)
    state = read_state(store, 'owner')
    assert own in state['tasks'] and other not in state['tasks']
    assert len(calls) == 1
