"""Destructive checks run only in a temporary schema on a separate test endpoint."""
import os
import sqlite3
from urllib.parse import urlsplit, parse_qsl, urlencode, urlunsplit
from uuid import uuid4

import pytest
from app import create_app
from app.database import PostgresStore


@pytest.fixture
def pg():
    import psycopg
    from psycopg import sql
    dsn = os.getenv('TEST_DATABASE_URL', '').strip()
    if not dsn:
        pytest.skip('TEST_DATABASE_URL must point to a disposable Neon branch')
    endpoint = lambda value: (urlsplit(value).hostname or '').replace('-pooler', '')
    if any(endpoint(dsn) == endpoint(os.getenv(key, '')) for key in ('DATABASE_URL', 'DATABASE_URL_UNPOOLED')):
        pytest.fail('TEST_DATABASE_URL must use a separate endpoint, never the production branch')
    schema = 'unisync_test_' + uuid4().hex
    with psycopg.connect(dsn, connect_timeout=10) as conn:
        conn.execute(sql.SQL('CREATE SCHEMA {}').format(sql.Identifier(schema)))
    parts = urlsplit(dsn)
    query = dict(parse_qsl(parts.query))
    query['options'] = '-csearch_path=' + schema
    scoped = urlunsplit(parts._replace(query=urlencode(query)))
    try:
        yield PostgresStore(scoped)
    finally:
        with psycopg.connect(dsn, connect_timeout=10) as conn:
            conn.execute(sql.SQL('DROP SCHEMA {} CASCADE').format(sql.Identifier(schema)))


def test_postgres_migration_retry_and_atomic_rollback(pg):
    pg.save_profile('test-owner', {'onboarding_complete': True})
    pg.add('test-owner', 'tasks', {'title': 'Synthetic task'})
    before = pg.list('test-owner', 'tasks')
    pg._ensure_schema()
    pg._ensure_schema()
    assert pg.list('test-owner', 'tasks') == before
    with pytest.raises(RuntimeError):
        with pg.connect() as db:
            db.execute('UPDATE users SET profile=? WHERE uid=?', ('{}', 'test-owner'))
            raise RuntimeError('Rollback check')
    assert pg.profile('test-owner')['onboarding_complete']
    with pytest.raises(sqlite3.IntegrityError):
        pg.add('missing-owner', 'tasks', {'title': 'Rejected'})


def test_postgres_auth_onboarding_and_private_attachments(pg):
    from app.services import attachment_service
    app = create_app({'TESTING': True, 'PRODUCTION': True, 'SECRET_KEY': 'synthetic-test-secret', 'STORE': pg,
                      'SERVER_NAME': 'unisync.example.test', 'PREFERRED_URL_SCHEME': 'https'})
    client = app.test_client()
    base = {'base_url': 'https://unisync.example.test'}
    client.get('/login', **base)
    with client.session_transaction() as session:
        csrf = session['csrf']
    payload = {'first_name': 'Synthetic', 'last_name': 'Tester', 'email': 'synthetic@example.test',
               'password': 'Synthetic-password-123', 'confirm_password': 'Synthetic-password-123'}
    assert client.post('/auth/register', json=payload, **base).status_code == 400
    result = client.post('/auth/register', json=payload, headers={'X-CSRF-Token': csrf}, **base)
    assert result.status_code == 200 and result.json['redirect'] == '/onboarding'
    assert any(cookie.startswith('session=') and 'Secure' in cookie for cookie in result.headers.getlist('Set-Cookie'))
    with client.session_transaction() as session:
        uid = session['uid']
    assert client.get('/app', **base).location == '/onboarding'
    with app.app_context():
        key = 'a' * 64
        attachment_service.save(uid, key, b'synthetic receipt')
        assert attachment_service.read(uid, key).read() == b'synthetic receipt'
        with pytest.raises(ValueError):
            attachment_service.read('other-owner', key)
    with pytest.raises(sqlite3.IntegrityError):
        with pg.connect() as db:
            db.execute('INSERT INTO users(uid,email) VALUES(?,?)', ('duplicate', 'SYNTHETIC@example.test'))
