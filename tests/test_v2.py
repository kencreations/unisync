from copy import deepcopy
from datetime import date
from io import BytesIO
import pytest
from app.services.schema_service import normalize
from app.services.subject_service import save_class
from app.services.task_service import save_task,save_category,archive_category,ranking
from app.services.finance_service import *
from app.services.commute_service import departure
from app.services.schedule_import_service import parse,confirm
from app.services.receipt_service import parse_receipt,link_existing
from app.services.document_extraction_service import extract

@pytest.fixture
def state():return normalize({})
def subject():return {'subjectName':'Programming','subjectCode':'CPE 2108','color':'#6654a4','sessions':[{'dayOfWeek':'Monday','startTime':'08:00','endTime':'09:00'},{'dayOfWeek':'Wednesday','startTime':'10:00','endTime':'12:00','sessionType':'Lab'}]}
def account(state,key='cash',amount='1000'):save_account(state,{'id':key,'name':key,'type':'cash','openingBalance':amount})
def tx(key,kind='expense',amount='100',**kwargs):return dict(idempotencyKey=key,type=kind,amount=amount,accountId='cash',categoryId='expense-food' if kind=='expense' else 'income-allowance',date='2026-11-15',**kwargs)

def test_subject_multi_session_and_rename(state):
    result=save_class(state,subject());sid=result['subjectId']
    assert len(state['classSessions'])==2
    task=save_task(state,{'title':'Assignment','categoryId':'academic','subjectId':sid,'dueDate':'2026-11-20'})
    save_class(state,dict(subject(),subjectId=sid,subjectName='Programming Logic',sessions=[]))
    from app.services.workspace_service import presentation
    view=presentation(state,{})
    assert view['data']['tasks'][0]['subjectName']=='Programming Logic'
    assert state['tasks'][task['id']]['subjectId']==sid

def test_conflicting_and_invalid_times(state):
    save_class(state,subject())
    with pytest.raises(ValueError):save_class(state,dict(subject(),subjectCode='OTHER'))
    data=subject();data['sessions'][0]['endTime']='07:00'
    with pytest.raises(ValueError):save_class(normalize({}),data)

def test_schedule_import_repeat_and_bad_ocr(state):
    result=parse('CPE 2108 Programming Logic MON 08:00 - 09:00 Room 302')
    assert result['rows'][0]['dayOfWeek']=='Monday'
    assert result['rows'][0]['room']=='302'
    confirm(state,result);confirm(state,result)
    assert len(state['subjects'])==1 and len(state['classSessions'])==1
    assert parse('unreadable marks 999')['rows']==[]
    with pytest.raises(ValueError):confirm(state,{'rows':[]})

def test_personal_task_categories_and_safe_reassignment(state):
    category=save_category(state,{'name':'Volunteering','color':'#123456'})['id']
    tid=save_task(state,{'title':'Meet team','dueDate':'2026-12-01','categoryId':category})['id']
    assert state['tasks'][tid]['subjectId']==''
    archive_category(state,{'id':category,'replacementId':'personal'})
    assert state['tasks'][tid]['categoryId']=='personal'
    assert state['taskCategories'][category]['archivedAt']

def test_dependencies_and_rank_explanation(state):
    first=save_task(state,{'title':'A','dueDate':'2026-11-20'})['id']
    second=save_task(state,{'title':'B','dueDate':'2026-11-20','dependencies':[first]})['id']
    with pytest.raises(ValueError):save_task(state,{'id':first,'title':'A','dueDate':'2026-11-20','dependencies':[second]})
    rank=ranking(state['tasks'][second],state,date(2026,11,15))
    assert rank['blocked'] and 'dependencies' in rank['explanation']

def test_transfer_preserves_balance_and_idempotency(state):
    account(state);account(state,'gcash','0')
    payload=tx('transfer','transfer','500',destinationAccountId='gcash')
    post_transaction(state,payload)
    assert balances(state)=={'cash':50000,'gcash':50000}
    assert sum(balances(state).values())==100000
    assert post_transaction(state,payload)['duplicate']
    with pytest.raises(ValueError):post_transaction(state,dict(payload,amount='499'))
    totals=overview(state,date(2026,11,15))
    assert totals['incomeCents']==totals['expenseCents']==0

def test_revision_keeps_identity_despite_form_retry_token(state):
    account(state)
    post_transaction(state,tx('lunch',amount='125.50'))
    revise_transaction(state,{'id':'lunch','idempotencyKey':'new-form-token','amount':'100.25'})
    assert list(state['transactions'])==['lunch']
    assert balances(state)['cash']==89975
    assert state['transactions']['lunch']['history'][0]['amountCents']==12550
    revise_transaction(state,{'id':'lunch','delete':True})
    assert balances(state)['cash']==100000

def test_loan_revision_preserves_due_date(state):
    account(state)
    post_transaction(state,tx('loan','loan_given','300',merchant='Classmate',dueDate='2026-12-15'))
    revise_transaction(state,{'id':'loan','amount':'350'})
    assert state['obligations']['loan']['dueDate']=='2026-12-15'
    assert state['obligations']['loan']['principalCents']==35000

def test_loans_partial_repayment_not_income(state):
    account(state)
    post_transaction(state,tx('loan','loan_given','300',merchant='Classmate',dueDate='2026-11-16'))
    post_transaction(state,tx('partial','repayment_received','100',obligationId='loan'))
    totals=overview(state,date(2026,11,30))
    assert totals['receivableCents']==20000 and totals['expenseCents']==totals['incomeCents']==0
    assert totals['obligations'][0]['status']=='partial'
    with pytest.raises(ValueError):post_transaction(state,tx('too-much','repayment_received','201',obligationId='loan'))

def test_budget_period_category_and_exact_money(state):
    account(state);post_transaction(state,tx('one','expense','0.10'));post_transaction(state,tx('two','expense','0.20'))
    save_budget(state,{'name':'Food week','startDate':'2026-11-10','endDate':'2026-11-16','limit':'10','categoryId':'expense-food'})
    totals=overview(state,date(2026,11,15))
    assert totals['expenseCents']==30 and totals['budgets'][0]['remainingCents']==970
    assert balances(state)['cash']==99970
@pytest.mark.parametrize('bad',['nan','inf','1.001','-1','100000001'])
def test_money_validation(bad):
    with pytest.raises(ValueError):money(bad)

def test_receipt_final_total_and_uncertainty():
    parsed=parse_receipt('Campus Cafe\n2026-11-15\nSubtotal 100.00\nTax 12.00\nGrand Total PHP 112.00\nCash tendered 200.00\nChange 88.00')
    assert parsed['amount']=='112.00' and parsed['categoryId']=='expense-food'
    assert parse_receipt('Amount 10.00\nAmount 20.00')['amount']==''

def test_receipt_corrected_post_and_existing_link(state):
    account(state);state['receipts']['r']={'id':'r','status':'review'}
    post_transaction(state,tx('confirmed',amount='115',receiptId='r'))
    assert state['transactions']['confirmed']['amountCents']==11500
    assert state['receipts']['r']['status']=='confirmed'
    with pytest.raises(ValueError):post_transaction(state,tx('duplicate',amount='115',receiptId='r'))
    assert link_existing(state,'r','confirmed')['id']=='confirmed'

def test_departure_midnight_and_dst():
    assert departure('2026-11-16','08:00','Asia/Manila',35,15)['departure'].endswith('07:10:00+08:00')
    assert departure('2026-11-16','00:20','Asia/Manila',35,15)['departure'].startswith('2026-11-15T23:30')
    with pytest.raises(ValueError):departure('2026-03-08','02:30','America/New_York',30,15)
    with pytest.raises(ValueError):departure('2026-11-01','01:30','America/New_York',30,15)

def test_digital_pdf_and_file_limits():
    import pymupdf
    doc=pymupdf.open();page=doc.new_page();page.insert_text((30,40),'CPE 2108 Programming MON 08:00 - 09:00 Room 302')
    result=extract(doc.tobytes(),'schedule.pdf')
    assert 'CPE 2108' in result['text'] and not result['ocrUsed']
    with pytest.raises(ValueError):extract(b'not pdf','a.pdf')
    with pytest.raises(ValueError):extract(b'x'* (10*1024*1024+1),'a.pdf')
    for _ in range(5):doc.new_page()
    with pytest.raises(ValueError):extract(doc.tobytes(),'too-many.pdf')

def test_legacy_records_preserved_and_no_invented_money():
    raw={'subjects':{'s':{'id':'s','title':'Programming'}},'schedules':{'a':{'id':'a','title':'Programming','day':'Monday','start':'08:00','end':'09:00'}},'transactions':{'t':{'id':'t','title':'Snack','amount':20,'date':'2026-11-15'}}}
    copy=deepcopy(raw);state=normalize(raw)
    assert raw==copy and state['subjects']['s']['title']=='Programming'
    assert state['classSessions']['legacy-a']['subjectId']=='s'
    assert balances(state)['legacy-unassigned']==-2000
    assert normalize(state)==state

def test_v2_api_authorization_and_atomic_failure(signed,client,app,csrf):
    assert signed.post('/api/v2/accounts',json={'id':'cash','name':'Cash','openingBalance':'1000','uid':'bob'},headers=csrf).status_code==200
    assert not app.extensions['store'].list('bob','accounts')
    assert signed.post('/api/v2/transactions',json=tx('bad','transfer','500',destinationAccountId='missing'),headers=csrf).status_code==400
    assert not app.extensions['store'].list('alice','transactions')
    assert signed.post('/api/v2/classes',json=subject()).status_code==400
    signed.delete_cookie('unisync_session')
    assert signed.get('/api/v2/state').status_code==401


def test_loan_closure_and_overpayment_rejected(state):
    account(state, 'cash', '1000')
    post_transaction(state, tx('loan-full', 'loan_given', '500', merchant='Bob', dueDate='2026-12-01'))
    post_transaction(state, tx('repay-part', 'repayment_received', '200', obligationId='loan-full'))
    assert overview(state, date(2026, 12, 1))['obligations'][0]['status'] == 'partial'
    post_transaction(state, tx('repay-full', 'repayment_received', '300', obligationId='loan-full'))
    totals = overview(state, date(2026, 12, 1))
    assert totals['obligations'][0]['status'] == 'paid'
    assert totals['obligations'][0]['remainingCents'] == 0
    with pytest.raises(ValueError):
        post_transaction(state, tx('repay-extra', 'repayment_received', '1', obligationId='loan-full'))

def test_recurring_task_cycle_and_subtasks(state):
    from app.services.task_service import recur_task
    task_payload = {
        'id': 'task-recur',
        'title': 'Weekly Quiz Review',
        'dueDate': '2026-11-20',
        'recurrence': 'weekly',
        'status': 'done',
        'subtasks': [{'title': 'Read Ch 1', 'done': True}, {'title': 'Practice Qs', 'done': False}]
    }
    save_task(state, task_payload)
    next_task = recur_task(state, 'task-recur')
    new_record = state['tasks'][next_task['id']]
    assert new_record['dueDate'] == '2026-11-27'
    assert new_record['status'] == 'todo'
    assert new_record['progress'] == 0
    assert len(new_record['subtasks']) == 2
    assert all(not s['done'] for s in new_record['subtasks'])

def test_commute_route_and_estimate_lifecycle(state):
    from app.services.commute_service import save_route, estimate
    from app.services.subject_service import string
    state['savedLocations']['dorm'] = {'id': 'dorm', 'name': 'Dorm'}
    state['savedLocations']['campus'] = {'id': 'campus', 'name': 'Main Campus'}
    save_route(state, {'id': 'route-1', 'name': 'LRT Route', 'originId': 'dorm', 'destinationId': 'campus', 'mode': 'Train', 'minutes': '25', 'buffer': '10', 'fare': '20'})
    
    sess = {'id': 'sess-1', 'subjectId': 'sub-1', 'dayOfWeek': 'Monday', 'startTime': '08:00', 'endTime': '10:00', 'timezone': 'Asia/Manila'}
    state['classSessions']['sess-1'] = sess
    
    res = estimate(state, {'routeId': 'route-1', 'sessionId': 'sess-1', 'date': '2026-11-16'})
    assert res['departure'] == '2026-11-16T07:25:00+08:00'
    assert res['fareCents'] == 2000
    assert res['mode'] == 'Train'
    
    with pytest.raises(ValueError):
        estimate(state, {'routeId': 'route-1', 'sessionId': 'sess-1', 'date': '2026-11-17'})

def test_bill_payment_lifecycle(signed, app, csrf):
    account_payload = {'id': 'wallet', 'name': 'My Wallet', 'type': 'cash', 'openingBalance': '2000'}
    assert signed.post('/api/v2/accounts', json=account_payload, headers=csrf).status_code == 200
    
    bill_payload = {'id': 'bill-net', 'name': 'Internet Bill', 'amount': '1500', 'dueDate': '2026-11-20', 'recurrence': 'monthly'}
    assert signed.post('/api/v2/bills', json=bill_payload, headers=csrf).status_code == 200
    
    pay_payload = {'idempotencyKey': 'pay-net-1', 'billId': 'bill-net', 'accountId': 'wallet', 'date': '2026-11-18'}
    res = signed.post('/api/v2/pay-bill', json=pay_payload, headers=csrf)
    assert res.status_code == 200
    
    state_res = signed.get('/api/v2/state').get_json()
    assert state_res['bills']['bill-net']['dueDate'] == '2026-12-20'
    assert state_res['transactions']['pay-net-1']['amountCents'] == 150000

def test_v2_export_and_privacy_deletion(signed, app, csrf):
    export_res = signed.get('/api/v2/export')
    assert export_res.status_code == 200
    assert 'attachment; filename=unisync-export.json' in export_res.headers.get('Content-Disposition', '')
    data = export_res.get_json()
    assert 'profile' in data and 'records' in data
    
    bad_req = signed.post('/api/v2/privacy/delete-request', json={'confirmation': 'NO'}, headers=csrf)
    assert bad_req.status_code == 400
    
    good_req = signed.post('/api/v2/privacy/delete-request', json={'confirmation': 'DELETE MY DATA'}, headers=csrf)
    assert good_req.status_code == 200
    profile = app.extensions['store'].profile('alice')
    assert profile.get('deletionRequested') is True

def test_extraction_error_codes():
    from app.services.document_extraction_service import extract, ExtractionError
    with pytest.raises(ExtractionError) as exc_empty:
        extract(b'', 'schedule.pdf')
    assert exc_empty.value.code == 'EMPTY_FILE'

    with pytest.raises(ExtractionError) as exc_large:
        extract(b'x' * (10 * 1024 * 1024 + 1), 'schedule.pdf')
    assert exc_large.value.code == 'FILE_TOO_LARGE'

    with pytest.raises(ExtractionError) as exc_fmt:
        extract(b'Word document content', 'schedule.docx')
    assert exc_fmt.value.code == 'UNSUPPORTED_FORMAT'

    with pytest.raises(ExtractionError) as exc_corrupt:
        extract(b'%PDF-1.4\nNot a real pdf stream at all', 'broken.pdf')
    assert exc_corrupt.value.code in ['CORRUPTED_PDF', 'INVALID_PDF']

    import pymupdf
    doc = pymupdf.open()
    for _ in range(6):
        doc.new_page()
    with pytest.raises(ExtractionError) as exc_pages:
        extract(doc.tobytes(), 'toolong.pdf')
    assert exc_pages.value.code == 'TOO_MANY_PAGES'

def test_ocr_scanned_pdf_and_image():
    from PIL import Image, ImageDraw
    from app.services.document_extraction_service import extract
    import pymupdf

    img = Image.new('RGB', (450, 80), color=(255, 255, 255))
    draw = ImageDraw.Draw(img)
    draw.text((10, 25), 'CS 101 Mon 08:00 - 10:00 Room 401', fill=(0, 0, 0))
    buf = BytesIO()
    img.save(buf, format='PNG')
    img_bytes = buf.getvalue()

    img_res = extract(img_bytes, 'screenshot.png')
    assert img_res['ocrUsed'] is True
    assert 'CS 101' in img_res['text'] or '101' in img_res['text']

    doc = pymupdf.open()
    page = doc.new_page(width=450, height=80)
    page.insert_image(pymupdf.Rect(0, 0, 450, 80), stream=img_bytes)
    pdf_bytes = doc.tobytes()

    pdf_res = extract(pdf_bytes, 'scanned_schedule.pdf')
    assert pdf_res['ocrUsed'] is True
    assert '08:00' in pdf_res['text']

def test_schedule_day_and_time_formats():
    from app.services.schedule_import_service import parse

    # MWF compound code
    res_mwf = parse('ENG 201 MWF 09:00 - 10:00 Room 205')
    assert len(res_mwf['rows']) == 3
    assert [r['dayOfWeek'] for r in res_mwf['rows']] == ['Monday', 'Wednesday', 'Friday']
    assert all(r['startTime'] == '09:00' and r['endTime'] == '10:00' for r in res_mwf['rows'])

    # TTH compound code
    res_tth = parse('MATH 101 TTH 01:00 PM - 02:30 PM Rm 101')
    assert len(res_tth['rows']) == 2
    assert [r['dayOfWeek'] for r in res_tth['rows']] == ['Tuesday', 'Thursday']
    assert all(r['startTime'] == '13:00' and r['endTime'] == '14:30' for r in res_tth['rows'])

    # Day range: Monday-Wednesday
    res_range = parse('PHYS 101 Monday-Wednesday 7:00 AM - 8:30 AM Lab 3')
    assert len(res_range['rows']) == 3
    assert [r['dayOfWeek'] for r in res_range['rows']] == ['Monday', 'Tuesday', 'Wednesday']
    assert all(r['startTime'] == '07:00' and r['endTime'] == '08:30' for r in res_range['rows'])
    assert all(r['sessionType'] == 'Laboratory' for r in res_range['rows'])

    # Single day abbreviation: Th
    res_th = parse('CHEM 101 Th 10:00 - 1:00 PM Rm 302')
    assert len(res_th['rows']) == 1
    assert res_th['rows'][0]['dayOfWeek'] == 'Thursday'
    assert res_th['rows'][0]['startTime'] == '10:00'
    assert res_th['rows'][0]['endTime'] == '13:00'

def test_extract_api_error_code_response(signed, csrf):
    data = {
        'file': (BytesIO(b'some arbitrary text'), 'schedule.exe'),
        'kind': 'schedule'
    }
    resp = signed.post('/api/v2/documents/extract', data=data, content_type='multipart/form-data', headers=csrf)
    assert resp.status_code == 400
    json_data = resp.get_json()
    assert json_data['code'] == 'UNSUPPORTED_FORMAT'
    assert 'Unsupported file format' in json_data['error']



def test_manual_class_retry_and_partial_edit_preserve_metadata(state):
    payload=dict(subject(),newSubjectId='manual-subject',instructor='Professor Test')
    payload['sessions']=[dict(payload['sessions'][0],id='manual-session',instructor='Instructor Test')]
    first=save_class(state,payload)
    assert save_class(state,payload)==first
    assert len(state['subjects'])==len(state['classSessions'])==1
    save_class(state,{'subjectId':first['subjectId'],'subjectName':'Renamed','sessions':[{'id':'manual-session','startTime':'08:15'}]})
    assert state['subjects']['manual-subject']['instructor']=='Professor Test'
    assert state['classSessions']['manual-session']['instructor']=='Instructor Test'


def test_loan_revision_failures_roll_back_sqlite(tmp_path):
    from app.database import SQLiteStore
    from app.services.v2_store import read_state
    store=SQLiteStore(str(tmp_path/'ledger.sqlite'))
    store.save_profile('alice',{'email':'alice@example.test'})
    store.save_profile('bob',{'email':'bob@example.test'})
    def setup(s):
        account(s)
        post_transaction(s,tx('loan','loan_given','300',merchant='Test'))
        post_transaction(s,tx('repayment','repayment_received','100',obligationId='loan'))
    store.atomic_v2('alice',setup)
    before=read_state(store,'alice')
    for payload in ({'id':'loan','delete':True},{'id':'loan','amount':'99'},{'id':'repayment','amount':'301'}):
        with pytest.raises(ValueError):
            store.atomic_v2('alice',lambda s:revise_transaction(s,payload))
        assert read_state(store,'alice')==before
    with pytest.raises(ValueError):
        store.atomic_v2('bob',lambda s:revise_transaction(s,{'id':'loan','amount':'200'}))
    assert read_state(store,'alice')==before
