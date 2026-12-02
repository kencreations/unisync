from contextlib import contextmanager
import pytest
from app import create_app
from app.database import PostgresStore


def test_connections_are_request_scoped_with_separate_transactions(monkeypatch):
    connections = []
    class Connection:
        closed = False
        def __init__(self):
            self.events = []
        @contextmanager
        def transaction(self):
            self.events.append('begin')
            try:
                yield
            except Exception:
                self.events.append('rollback')
                raise
            else:
                self.events.append('commit')
        def execute(self, *args):
            return None
        def close(self):
            self.closed = True
    def connect(*args, **kwargs):
        assert kwargs['autocommit'] is True
        assert kwargs['prepare_threshold'] is None
        conn = Connection()
        connections.append(conn)
        return conn
    monkeypatch.setattr('psycopg.connect', connect)
    store = PostgresStore('postgresql://synthetic.invalid/test', initialize=False)
    app = create_app({'TESTING': True, 'PRODUCTION': True, 'SECRET_KEY': 'synthetic', 'STORE': store})
    @app.get('/database-scope-test')
    def scope():
        with store.connect() as outer:
            with store.connect() as inner:
                assert outer._conn is inner._conn
            with pytest.raises(ValueError):
                with store.connect():
                    raise ValueError('synthetic rollback')
        with store.connect() as next_work:
            assert next_work._conn is outer._conn
        assert not outer._conn.closed
        return {'ok': True}
    client = app.test_client()
    for _ in range(2):
        response = client.get('/database-scope-test')
        assert response.status_code == 200
        assert 'db_connections;desc="1"' in response.headers['Server-Timing']
        assert connections[-1].closed
        assert connections[-1].events.count('rollback') == 1
        assert connections[-1].events.count('commit') == 3
    assert len(connections) == 2
    with store.connect():
        pass
    assert len(connections) == 3 and connections[-1].closed


def test_performance_headers_contain_no_credentials(tmp_path):
    app = create_app({'TESTING': True, 'PRODUCTION': True, 'SECRET_KEY': 'must-not-appear',
                      'DATABASE': str(tmp_path / 'test.sqlite')})
    client = app.test_client()
    first = client.get('/login').headers['Server-Timing']
    second = client.get('/login').headers['Server-Timing']
    assert 'first_request;desc="true"' in first
    assert 'first_request;desc="false"' in second
    assert 'must-not-appear' not in first
    assert 'db_connections;desc="0"' in first


def test_atomic_updates_write_only_changed_records(tmp_path, monkeypatch):
    from app.database import SQLiteStore
    store = SQLiteStore(tmp_path / 'changes.sqlite')
    store.save_profile('synthetic', {})
    key = store.add('synthetic', 'tasks', {'title': 'Before'})
    store.atomic_v2('synthetic', lambda state: None)  # Persist normalized defaults once.
    statements = []
    connect = store.connect
    @contextmanager
    def traced():
        with connect() as db:
            db.set_trace_callback(statements.append)
            yield db
    monkeypatch.setattr(store, 'connect', traced)
    store.atomic_v2('synthetic', lambda state: state['tasks'][key].update(title='After'))
    writes = [sql for sql in statements if sql.startswith('INSERT INTO records')]
    assert len(writes) == 1
    assert store.list('synthetic', 'tasks')[0]['title'] == 'After'
    statements.clear()
    store.atomic_v2('synthetic', lambda state: None)
    assert not any(sql.startswith('INSERT INTO records') for sql in statements)
