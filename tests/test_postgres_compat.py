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


def test_vercel_wsgi_entrypoint_imports_without_starting_server(monkeypatch, tmp_path):
    import app
    real_factory = app.create_app
    monkeypatch.setattr(app, "create_app", lambda: real_factory({"TESTING": True, "SECRET_KEY": "test", "PRODUCTION": False, "DATABASE": str(tmp_path / "wsgi.sqlite")}))
    import importlib.util
    from pathlib import Path
    root = Path(__file__).resolve().parent.parent
    assert not (root / 'app.py').exists(), 'Root app.py collides with app/ package on Vercel'
    spec = importlib.util.spec_from_file_location('unisync_wsgi', str(root / 'server.py'))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    assert hasattr(mod, 'app')
    res = mod.app.test_client().get('/login')
    assert res.status_code == 200


def test_production_runtime_uses_pooled_url_without_schema_changes(monkeypatch):
    calls = []
    monkeypatch.setattr(PostgresStore, '__init__', lambda self, dsn, initialize=True: calls.append((dsn, initialize)))
    app = create_app({'TESTING': True, 'PRODUCTION': True, 'SECRET_KEY': 'synthetic-secret',
                      'DATABASE_URL': 'postgresql://runtime.example/test',
                      'DATABASE_URL_UNPOOLED': 'postgresql://migration.example/test'})
    assert calls == [('postgresql://runtime.example/test', False)]
    assert app.config['SESSION_COOKIE_SECURE'] is True
    assert app.config['UPLOAD_MAX_MB'] == 4


def test_local_database_config_takes_precedence_over_neon(tmp_path):
    from app.database import SQLiteStore
    app = create_app({'TESTING': True, 'PRODUCTION': False, 'SECRET_KEY': 'test',
                      'DATABASE': str(tmp_path / 'local.sqlite'),
                      'DATABASE_URL': 'postgresql://unused.example/test'})
    assert isinstance(app.extensions['store'], SQLiteStore)


def test_postgres_translates_directory_search_literals():
    assert _translate_sql("SELECT instr(name, ?) WHERE name NOT LIKE '%Satellite%'") == "SELECT strpos(name, %s) WHERE name NOT LIKE '%%Satellite%%'"
