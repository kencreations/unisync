from io import BytesIO
import json
import pytest
import pymupdf
from app import create_app
from app.utils.validators import FieldErrors, financial_information

@pytest.fixture
def setup(tmp_path):
    app=create_app({'TESTING':True,'SECRET_KEY':'test','DATABASE':str(tmp_path/'test.sqlite'),'PRODUCTION':False})
    store=app.extensions['store']
    store.save_profile('alice',{'email':'alice@example.com','onboarding_complete':False})
    store.save_profile('bob',{'email':'bob@example.com','onboarding_complete':False})
    with store.connect() as db:
        for key,name in [('s1','Verified University'),('s2','Second University')]:
            db.execute('INSERT INTO schools VALUES(?,?,?,?,?,?,?)',(key,name,name.casefold(),'Public','Test','https://example.edu','test-fixture'))
            db.execute('INSERT INTO campuses VALUES(?,?,?,?,?,?,?)',(key+'c',key,name+' campus','','','https://example.edu','test-fixture'))
        db.execute('INSERT INTO school_aliases VALUES(?,?)',('s1','vu'))
    client=app.test_client()
    with client.session_transaction() as session:session.update(uid='alice',csrf='test-csrf')
    return app,store,client,{'X-CSRF-Token':'test-csrf'}

def post_step(client,step,**data):
    return client.post('/onboarding',data=dict(data,step=step,csrf='test-csrf'))

def academic(client):
    assert post_step(client,1,first_name='Alice',last_name='Student',email='alice@example.com').status_code==302
    assert post_step(client,2,school_id='s1',campus_id='s1c',degree_program='BS Computer Science',year_level='2').status_code==302

def upload(client,headers):
    doc=pymupdf.open();page=doc.new_page();page.insert_text((30,40),'CS 101 Programming MON 08:00 - 09:00 Room 101')
    response=client.post('/api/onboarding/extract',data={'file':(BytesIO(doc.tobytes()),'schedule.pdf')},headers=headers)
    assert response.status_code==200,response.json
    return response.json

def test_full_mandatory_flow_resume_and_idempotency(setup):
    app,store,client,headers=setup
    assert client.get('/app').location=='/onboarding'
    assert client.get('/api/v2/state').status_code==403
    academic(client)
    assert b"organize your classes" in client.get('/onboarding').data
    assert post_step(client,3).status_code==200
    extracted=upload(client,headers)
    assert not store.list('alice','subjects')
    payload=dict(upload_id=extracted['upload_id'],rows=extracted['rows'])
    assert client.post('/api/onboarding/confirm',json=payload,headers=headers).status_code==200
    assert client.post('/api/onboarding/confirm',json=payload,headers=headers).json['duplicate']
    assert len(store.list('alice','subjects'))==1
    assert len(store.list('alice','classSessions'))==1
    assert post_step(client,4,allowance_amount='0',allowance_frequency='No regular allowance').status_code==302
    assert post_step(client,5).location=='/app'
    assert client.get('/app').status_code==200
    assert not store.list('alice','transactions')
    assert store.profile('alice')['allowance_cents']==0
    assert client.get('/onboarding').location=='/app'

def test_validation_and_step_bypass(setup):
    _,store,client,headers=setup
    assert post_step(client,5).status_code==200
    assert not store.profile('alice').get('onboarding_complete')
    assert client.post('/api/onboarding/extract',data={},headers=headers).status_code==400
    assert post_step(client,1,first_name='Alice',last_name='',email='other@example.com').status_code==200
    assert not store.profile('alice').get('first_name')
    assert post_step(client,1,first_name='Alice',last_name='Student',email='alice@example.com').status_code==302
    for year in ('0','6','2.0','true'):
        assert post_step(client,2,school_id='s1',campus_id='s1c',degree_program='BSCS',year_level=year).status_code==200
    assert post_step(client,2,school_id='s1',campus_id='s2c',degree_program='BSCS',year_level='2').status_code==200
    assert not store.profile('alice').get('campus_id')
    assert client.post('/api/onboarding/confirm',json={'rows':[]},headers=headers).status_code==400

def test_directory_search_and_campuses(setup):
    _,_,client,_=setup
    assert client.get('/api/onboarding/schools?q=VERIFIED').json['items'][0]['id']=='s1'
    assert client.get('/api/onboarding/schools?q=vu').json['items'][0]['id']=='s1'
    assert client.get('/api/onboarding/schools?q=nothing').json['items']==[]
    assert len(client.get('/api/onboarding/campuses?school_id=s1').json['items'])==1
    assert client.get('/api/onboarding/campuses?school_id=bogus').json['items']==[]

def test_upload_ownership_csrf_rollback_and_edit(setup):
    app,store,client,headers=setup;academic(client);draft=upload(client,headers)
    rows=draft['rows'];payload=dict(upload_id=draft['upload_id'],rows=rows)
    assert client.post('/api/onboarding/confirm',json=payload).status_code==400
    with client.session_transaction() as session:session['uid']='bob'
    store.save_profile('bob',dict(store.profile('alice'),email='bob@example.com'))
    assert client.post('/api/onboarding/confirm',json=payload,headers=headers).status_code==400
    with client.session_transaction() as session:session['uid']='alice'
    bad=rows+[dict(rows[0],startTime='08:30',endTime='09:30')]
    assert client.post('/api/onboarding/confirm',json=dict(payload,rows=bad),headers=headers).status_code==400
    assert not store.list('alice','subjects')
    assert client.post('/api/onboarding/confirm',json=payload,headers=headers).status_code==200
    changed=[dict(rows[0],startTime='10:00',endTime='11:00')]
    assert client.post('/api/onboarding/confirm',json=dict(payload,rows=changed),headers=headers).status_code==200
    meetings=store.list('alice','classSessions')
    assert len(meetings)==1 and meetings[0]['startTime']=='10:00'
    assert len(store.list('alice','subjects'))==1

def test_atomic_database_failure_rolls_back(setup):
    _,store,_,_=setup
    def fail(state):
        state['subjects']['one']={'id':'one','subjectName':'Must not persist'}
        raise ValueError('write failed')
    with pytest.raises(ValueError):store.atomic_v2('alice',fail,profile_update={'schedule_confirmed':True})
    assert not store.list('alice','subjects') and not store.profile('alice').get('schedule_confirmed')
    def change(state):
        state['subjects']['one']={'id':'one','subjectName':'Must roll back on SQL failure'}
    with pytest.raises(ValueError):store.atomic_v2('alice',change,profile_update={'schedule_confirmed':True},upload_id='missing')
    assert not store.list('alice','subjects') and not store.profile('alice').get('schedule_confirmed')

@pytest.mark.parametrize('amount,frequency',[('-1','Daily'),('1.001','Weekly'),('NaN','Monthly'),('0','Daily'),('10','No regular allowance'),('','Monthly'),('2','Yearly')])
def test_invalid_finances(amount,frequency):
    with pytest.raises(FieldErrors):financial_information(dict(allowance_amount=amount,allowance_frequency=frequency))

def test_financial_cents():
    assert financial_information(dict(allowance_amount='123.45',allowance_frequency='Weekly'))['allowance_cents']==12345
    assert financial_information(dict(allowance_amount='0',allowance_frequency='No regular allowance'))['allowance_cents']==0

def test_invalid_file_and_manual_recovery(setup,monkeypatch):
    _,store,client,headers=setup;academic(client)
    assert client.post('/api/onboarding/extract',data={'file':(BytesIO(b'not pdf'),'bad.pdf')},headers=headers).status_code==400
    from PIL import Image
    image=Image.new('RGB',(20,20),'white');buf=BytesIO();image.save(buf,format='PNG')
    monkeypatch.setattr('app.services.document_extraction_service.run_local_ocr',lambda image:('', ['OCR could not read text.']))
    draft=client.post('/api/onboarding/extract',data={'file':(BytesIO(buf.getvalue()),'scan.png')},headers=headers).json
    assert draft['upload_id'] and draft['rows']==[]
    row=dict(subjectName='Programming',dayOfWeek='Monday',startTime='09:00',endTime='10:00')
    assert client.post('/api/onboarding/confirm',json={'upload_id':draft['upload_id'],'rows':[row]},headers=headers).status_code==200
    assert len(store.list('alice','subjects'))==1
