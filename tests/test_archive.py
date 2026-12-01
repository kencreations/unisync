import pytest
from app.database import SQLiteStore
from app.services.archive_service import archive_record
from app.services.task_service import save_task
from app.services.finance_service import save_account
from app.services.v2_store import read_state


def test_dependency_archive_rollback_and_release(tmp_path):
    store=SQLiteStore(str(tmp_path/'archive.sqlite'))
    store.save_profile('alice',{})
    def setup(state):
        save_task(state,{'id':'first','title':'First','dueDate':'2026-12-10'})
        save_task(state,{'id':'second','title':'Second','dueDate':'2026-12-11','dependencies':['first']})
    store.atomic_v2('alice',setup)
    before=read_state(store,'alice')
    with pytest.raises(ValueError,match='dependency'):
        store.atomic_v2('alice',lambda state:archive_record(state,{'kind':'tasks','id':'first'}))
    assert read_state(store,'alice')==before
    store.atomic_v2('alice',lambda state:save_task(state,{'id':'second','dependencies':[]}))
    store.atomic_v2('alice',lambda state:archive_record(state,{'kind':'tasks','id':'first'}))
    assert read_state(store,'alice')['tasks']['first']['archivedAt']


def test_wallet_archive_requires_reconciled_balance(tmp_path):
    store=SQLiteStore(str(tmp_path/'wallet.sqlite'))
    store.save_profile('alice',{})
    store.atomic_v2('alice',lambda state:save_account(state,{'id':'wallet','name':'Cash','openingBalance':'10'}))
    with pytest.raises(ValueError,match='balance'):
        store.atomic_v2('alice',lambda state:archive_record(state,{'kind':'accounts','id':'wallet'}))
    assert not read_state(store,'alice')['accounts']['wallet'].get('archivedAt')


def test_legacy_delete_cannot_bypass_dependency_guard(tmp_path):
    from app import create_app
    app=create_app({'TESTING':True,'SECRET_KEY':'test','DATABASE':str(tmp_path/'api.sqlite'),'PRODUCTION':False})
    store=app.extensions['store'];store.save_profile('alice',{'onboarding_complete':True})
    def setup(s):
        save_task(s,{'id':'a','title':'A','dueDate':'2026-12-01'})
        save_task(s,{'id':'b','title':'B','dueDate':'2026-12-02','dependencies':['a']})
    store.atomic_v2('alice',setup)
    client=app.test_client()
    with client.session_transaction() as session:session.update(uid='alice',csrf='test')
    assert client.delete('/api/records/tasks/a',headers={'X-CSRF-Token':'test'}).status_code==400
    assert not read_state(store,'alice')['tasks']['a'].get('archivedAt')
