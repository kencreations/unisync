import pytest
@pytest.mark.parametrize('path',['/','/login','/signup','/forgot-password','/privacy','/terms','/static/css/base.css','/static/js/ui.js','/static/manifest.json','/sw.js'])
def test_public_pages(client,path): assert client.get(path).status_code==200
@pytest.mark.parametrize('path',['/app','/app/tasks','/app/settings','/onboarding'])
def test_private_pages_reject_anonymous(client,path):
    response=client.get(path)
    assert response.status_code==302 and response.location=='/login'
def test_api_requires_auth_and_csrf(client,csrf):
    assert client.get('/api/records/tasks').status_code==401
    assert client.post('/api/records/tasks',json={}).status_code==400
    assert client.post('/api/records/tasks',headers=csrf,json={}).status_code==401
@pytest.mark.parametrize('path',['/','/login','/signup'])
def test_returning_redirect(signed,path): assert signed.get(path).location=='/app'
def test_onboarding_redirect(client):
    client.set_cookie('unisync_session','bob')
    assert client.get('/app').location=='/onboarding'
    assert client.get('/').location=='/onboarding'
def test_legacy_optional_onboarding_cannot_bypass(client,app):
    client.set_cookie('unisync_session','bob')
    client.get('/onboarding')
    with client.session_transaction() as session: csrf=session['csrf']
    response=client.post('/onboarding',data={'step':'5','csrf':csrf})
    assert response.status_code==200
    assert not app.extensions['store'].profile('bob').get('onboarding_complete')
@pytest.mark.parametrize('module',['','/schedule','/tasks','/finances','/grades','/planner','/ai','/analytics','/settings'])
def test_modules_render_empty(signed,module): assert signed.get('/app'+module).status_code==200

def test_commute_redirects_to_overview(signed):
    res=signed.get('/app/commute')
    assert res.status_code==302 and '/app#smart-commute' in res.location

def test_crud_is_scoped_to_verified_identity(signed,app,csrf):
    payload={'title':'Essay','due':'2026-12-01','hours':2,'uid':'bob'}
    assert signed.post('/api/records/tasks',json=payload,headers=csrf).status_code==201
    assert len(app.extensions['store'].list('alice','tasks'))==1
    assert not app.extensions['store'].list('bob','tasks')
    assert signed.get('/app/tasks').status_code==200
    assert signed.delete('/api/records/tasks/1',headers=csrf).status_code==200

def test_validation_and_conflicts(signed,csrf):
    item={'title':'Class','day':'Monday','start':'09:00','end':'10:00'}
    assert signed.post('/api/records/schedules',json=item,headers=csrf).status_code==201
    assert signed.post('/api/records/schedules',json=item,headers=csrf).status_code==409
    assert signed.post('/api/records/transactions',json={'title':'Bad','date':'2026-11-16','amount':'nan'},headers=csrf).status_code==400
    assert signed.post('/api/records/unknown',json={},headers=csrf).status_code==404

def test_logout_and_cache_policy(signed,csrf):
    response=signed.post('/auth/logout',headers=csrf)
    assert response.status_code==200
    assert signed.get('/app').location=='/login'
    assert signed.get('/login').headers['Cache-Control']=='no-store'
def test_invalid_cookie(client):
    client.set_cookie('unisync_session','invalid')
    assert client.get('/app').location=='/login'
def test_not_found(client): assert client.get('/not-a-page').status_code==404
