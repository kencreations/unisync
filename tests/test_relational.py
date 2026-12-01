import sqlite3
import pytest
from app.database import SQLiteStore
from app.relational import migrate
from app.services.task_service import save_task


def test_migration_retry_and_fk_rollback(tmp_path):
    store=SQLiteStore(tmp_path/'source.sqlite')
    store.save_profile('alice',{})
    def setup(state):
        save_task(state,{'id':'a','title':'A','dueDate':'2026-12-01'})
        save_task(state,{'id':'b','title':'B','dueDate':'2026-12-02','dependencies':['a']})
    store.atomic_v2('alice',setup)
    with sqlite3.connect(store.path) as source, sqlite3.connect(tmp_path/'copy.sqlite') as target:
        source.backup(target)
    copy=SQLiteStore(tmp_path/'copy.sqlite')
    report=migrate(copy)
    assert report==migrate(copy)
    assert report['recordsBefore']==report['recordsAfter'] and report['dependencies']==1
    with pytest.raises(sqlite3.IntegrityError):
        copy.atomic_v2('alice',lambda state:state['tasks'].pop('a'))
    assert len(copy.list('alice','tasks'))==2
    with store.connect() as db:
        assert db.execute('SELECT COUNT(*) FROM integrity_migrations').fetchone()[0]==0


def test_invalid_legacy_links_leave_migration_unapplied(tmp_path):
    store=SQLiteStore(tmp_path/'invalid.sqlite')
    store.save_profile('alice',{})
    store.add('alice','tasks',{'title':'Legacy','dependencies':['missing']})
    before=store.list('alice','tasks')
    with pytest.raises(ValueError,match='invalid relationships'):
        migrate(store)
    assert store.list('alice','tasks')==before
    with store.connect() as db:
        assert db.execute('SELECT COUNT(*) FROM integrity_migrations').fetchone()[0]==0


def test_cycle_rolls_back_all_users(tmp_path):
    import json
    store=SQLiteStore(tmp_path/'cycle.sqlite');store.save_profile('alice',{})
    with store.connect() as db:
        for key,dep in [('a','b'),('b','a')]:
            db.execute('INSERT INTO records VALUES(?,?,?,?)',('alice','tasks',key,json.dumps({'dependencies':[dep]})))
    with pytest.raises(ValueError,match='Circular'):
        migrate(store)
    with store.connect() as db:
        assert db.execute('SELECT COUNT(*) FROM records').fetchone()[0]==2
        assert db.execute('SELECT COUNT(*) FROM integrity_migrations').fetchone()[0]==0
