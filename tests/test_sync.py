import pytest
from app.database import SQLiteStore
from app.services.sync_service import apply_operation, SyncConflict
from app.services.task_service import save_task
from app.services.v2_store import read_state


def test_offline_idempotency_and_conflict_rollback(tmp_path):
    store=SQLiteStore(tmp_path/'sync.sqlite');store.save_profile('alice',{})
    op={'operationId':'operation','kind':'tasks','data':{'id':'offline-task','title':'Draft','dueDate':'2026-12-10'},'expectedVersion':None}
    result=store.atomic_v2('alice',lambda s:apply_operation(s,op))
    assert store.atomic_v2('alice',lambda s:apply_operation(s,op))['duplicate']
    assert len(store.list('alice','tasks'))==1
    store.atomic_v2('alice',lambda s:save_task(s,{'id':'offline-task','title':'Online change'}))
    stale=dict(op,operationId='next',expectedVersion=result['version'],data=dict(op['data'],title='Offline change'))
    before=read_state(store,'alice')
    with pytest.raises(SyncConflict):store.atomic_v2('alice',lambda s:apply_operation(s,stale))
    assert read_state(store,'alice')==before
    with pytest.raises(SyncConflict):store.atomic_v2('alice',lambda s:apply_operation(s,dict(op,data=dict(op['data'],title='Reused key'))))


def test_offline_financial_changes_disabled():
    from app.services.schema_service import normalize
    with pytest.raises(ValueError,match='Only tasks'):
        apply_operation(normalize({}),{'operationId':'op','kind':'transactions','data':{'id':'x'}})


def test_sync_api_ownership_csrf_and_expired_session(tmp_path):
    from app import create_app
    app=create_app({'TESTING':True,'SECRET_KEY':'test','DATABASE':str(tmp_path/'api.sqlite'),'PRODUCTION':False})
    store=app.extensions['store']
    store.save_profile('alice',{'onboarding_complete':True})
    store.save_profile('bob',{'onboarding_complete':True})
    client=app.test_client()
    op={'uid':'alice','operationId':'op','kind':'tasks','data':{'id':'task','title':'Offline','dueDate':'2026-12-12'},'expectedVersion':None}
    with client.session_transaction() as session:session.update(uid='alice',csrf='token')
    assert client.post('/api/v2/sync',json=op).status_code==400
    assert client.post('/api/v2/sync',json=dict(op,uid='bob'),headers={'X-CSRF-Token':'token'}).status_code==403
    assert client.post('/api/v2/sync',json=op,headers={'X-CSRF-Token':'token'}).status_code==200
    assert client.post('/api/v2/sync',json=op,headers={'X-CSRF-Token':'token'}).json['duplicate']
    assert len(store.list('alice','tasks'))==1 and not store.list('bob','tasks')
    with client.session_transaction() as session:session.pop('uid')
    assert client.post('/api/v2/sync',json=op,headers={'X-CSRF-Token':'token'}).status_code==401


def test_archived_deleted_and_missing_operation_id(tmp_path):
    store=SQLiteStore(tmp_path/'archived.sqlite');store.save_profile('alice',{})
    op={'operationId':'create','kind':'tasks','data':{'id':'task','title':'Original','dueDate':'2026-12-12'},'expectedVersion':None}
    version=store.atomic_v2('alice',lambda s:apply_operation(s,op))['version']
    from app.services.archive_service import archive_record
    store.atomic_v2('alice',lambda s:archive_record(s,{'kind':'tasks','id':'task'}))
    edit=dict(op,operationId='edit',expectedVersion=version)
    with pytest.raises(SyncConflict):store.atomic_v2('alice',lambda s:apply_operation(s,edit))
    store.delete('alice','tasks','task')
    with pytest.raises(SyncConflict):store.atomic_v2('alice',lambda s:apply_operation(s,edit))
    with pytest.raises(ValueError,match='operation ID'):store.atomic_v2('alice',lambda s:apply_operation(s,dict(op,operationId='')))
