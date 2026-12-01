import os
import pytest
from app import create_app
from app.database import _translate_sql, POSTGRES_SCHEMA, PostgresStore


def test_production_requires_database_url():
    with pytest.raises(RuntimeError, match='DATABASE_URL is required in production'):
        create_app({'PRODUCTION': True, 'SECRET_KEY': 'prod-secret-test', 'DATABASE_URL': ''})


def test_sql_translation_handles_placeholders_email_and_pragmas():
    assert _translate_sql('BEGIN IMMEDIATE') == 'BEGIN'
    assert _translate_sql('PRAGMA foreign_keys=ON') is None
    assert _translate_sql("SELECT * FROM users WHERE email=?") == 'SELECT * FROM users WHERE LOWER(email)=LOWER(%s)'
    assert _translate_sql("SELECT '?' AS q, id FROM records WHERE uid=? AND kind=?") == "SELECT '?' AS q, id FROM records WHERE uid=%s AND kind=%s"


def test_postgres_schema_contains_required_tables_and_indexes():
    for required in [
        'CREATE TABLE IF NOT EXISTS schema_migrations',
        'CREATE UNIQUE INDEX IF NOT EXISTS users_email_lower_idx',
        'CREATE TABLE IF NOT EXISTS records',
        'CREATE TABLE IF NOT EXISTS campus_locations',
        'CREATE TABLE IF NOT EXISTS tasks_v2',
    ]:
        assert required in POSTGRES_SCHEMA


def test_vercel_wsgi_entrypoint_imports_without_starting_server():
    import importlib.util
    from pathlib import Path
    spec = importlib.util.spec_from_file_location('unisync_wsgi', str(Path(__file__).resolve().parent.parent / 'app.py'))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    assert hasattr(mod, 'app')
    res = mod.app.test_client().get('/login')
    assert res.status_code == 200


@pytest.mark.skipif(not os.getenv('TEST_DATABASE_URL'), reason='Set TEST_DATABASE_URL to test against a live PostgreSQL instance')
def test_live_postgres_store_roundtrip():
    pg = PostgresStore(os.environ['TEST_DATABASE_URL'])
    uid = 'pg-smoke-test-user'
    pg.save_profile(uid, {'email': 'pgtest@example.com', 'onboarding_complete': True})
    assert pg.profile(uid)['email'] == 'pgtest@example.com'
