from datetime import datetime, timezone
from flask import Blueprint, g, request, jsonify, send_file, current_app, render_template
from app.services.auth_service import login_required, store
from app.utils.validators import json_object
from app.services.v2_store import read_state, atomic, identifier, stamp, get_active, now
from app.services.subject_service import save_class, string, iso
from app.services.task_service import save_task, save_category, archive_category, recur_task
from app.services.finance_service import (
    save_account, post_transaction, save_budget, money,
    save_savings_goal, contribute_savings_goal, withdraw_savings_goal, receive_allowance,
)
from app.services.commute_service import save_route, estimate
from app.services.workspace_service import presentation
bp=Blueprint('v2',__name__,url_prefix='/api/v2')

@bp.get('/sync-context')
@login_required
def sync_context():
    from flask import session
    return {'uid':g.user['uid'],'csrf':session['csrf'],'state':read_state(store(),g.user['uid'])}

@bp.post('/sync')
@login_required
def sync_operation():
    from app.services.sync_service import apply_operation, SyncConflict
    data=json_object()
    if data.get('uid')!=g.user['uid']:
        return {'error':'Offline records belong to a different account. Sign in to the original account.'},403
    try:
        return atomic(store(),g.user['uid'],lambda state:apply_operation(state,data))
    except SyncConflict as exc:
        return {'error':str(exc),'conflict':True},409

@bp.errorhandler(ValueError)
@bp.errorhandler(TypeError)
def invalid(exc):
    code = getattr(exc, 'code', 'BAD_REQUEST')
    return {'error': str(exc), 'code': code}, 400

@bp.get('/state')
@login_required
def state():return jsonify(read_state(store(),g.user['uid']))

@bp.post('/<action>')
@login_required
def mutate(action):
    data=json_object();uid=g.user['uid']
    def change(state):
        if action=='personal-events':
            from app.services.event_service import save_event
            return save_event(state,data)
        if action=='grading-policy':
            from app.services.grading_service import save_policy
            return save_policy(state,data)
        if action=='grading-template':
            from app.services.grading_service import save_template
            return save_template(state,data)
        if action=='grading-template-duplicate':
            from app.services.grading_service import duplicate_template
            return duplicate_template(state,data.get('id'))
        if action=='grading-template-default':
            from app.services.grading_service import set_default_template
            return set_default_template(state,data.get('id'))
        if action=='classes':return save_class(state,data)
        if action=='tasks':return save_task(state,data)
        if action=='recur-task':return recur_task(state,data.get('id'))
        if action=='task-categories':return save_category(state,data)
        if action=='archive-category':return archive_category(state,data,data.get('kind','taskCategories')) if data.get('kind','taskCategories') in ['taskCategories','transactionCategories'] else (_ for _ in ()).throw(ValueError('Invalid category kind.'))
        if action=='transaction-categories':return save_category(state,data,'transactionCategories')
        if action=='accounts':return save_account(state,data)
        if action=='transactions':return post_transaction(state,data)
        if action=='transaction-revise':
            from app.services.finance_service import revise_transaction
            return revise_transaction(state,data)
        if action=='budgets':return save_budget(state,data)
        if action=='projects':
            key=identifier(data.get('id'));subject=data.get('subjectId','')
            if subject:get_active(state,'subjects',subject)
            status=data.get('status','active')
            if status not in ['active','done']:raise ValueError('Choose a project status.')
            state['projects'][key]=dict(stamp(dict(title=string(data,'title',True),description=string(data,'description',limit=4000),subjectId=subject,dueDate=iso(data.get('dueDate'),False),estimatedCostCents=money(data.get('estimatedCost',0)),status=status),state['projects'].get(key)),id=key)
            return {'id':key}
        if action=='locations':
            key=identifier(data.get('id'));state['savedLocations'][key]=dict(stamp(dict(name=string(data,'name',True),address=string(data,'address',limit=400)),state['savedLocations'].get(key)),id=key);return {'id':key}
        if action=='commute-routes':return save_route(state,data)
        if action=='commute-estimates':
            key=identifier(data.get('idempotencyKey'));item=estimate(state,data);state['commuteRecords'][key]=dict(stamp(item),id=key);return dict(item,id=key)
        if action=='savings-goals':return save_savings_goal(state,data)
        if action=='savings-contribute':return contribute_savings_goal(state,data)
        if action=='savings-withdraw':return withdraw_savings_goal(state,data)
        if action=='receive-allowance':return receive_allowance(state,data,g.profile)
        if action=='bills':
            key=identifier(data.get('id'));recurrence=data.get('recurrence','monthly')
            if recurrence not in ['once','weekly','monthly']:raise ValueError('Invalid bill recurrence.')
            state['bills'][key]=dict(stamp(dict(name=string(data,'name',True),amountCents=money(data.get('amount')),dueDate=iso(data.get('dueDate'),False),recurrence=recurrence,paid=False),state['bills'].get(key)),id=key);return {'id':key}
        if action=='pay-bill':
            from datetime import date,timedelta
            import calendar
            bill=get_active(state,'bills',data.get('billId'))
            if bill.get('paid'):raise ValueError('This one-time bill is already paid.')
            operation=dict(data,type='expense',amount=f"{bill['amountCents']//100}.{bill['amountCents']%100:02d}",categoryId='expense-bills',description=bill['name'])
            result=post_transaction(state,operation)
            if result['duplicate']:return result
            due=date.fromisoformat(bill['dueDate'])
            if bill['recurrence']=='once':bill['paid']=True
            elif bill['recurrence']=='weekly':bill['dueDate']=(due+timedelta(days=7)).isoformat()
            else:
                month=due.month%12+1;year=due.year+(due.month==12);bill['dueDate']=date(year,month,min(due.day,calendar.monthrange(year,month)[1])).isoformat()
            bill['updatedAt']=now();return result
        if action=='grades':
            from app.services.grading_service import save_assessment
            return save_assessment(state,data)
        if action=='grades-migrate-legacy':
            from app.services.grading_service import migrate_legacy_assessment
            return migrate_legacy_assessment(state,data)
        if action=='archive':
            from app.services.archive_service import archive_record
            return archive_record(state,data)
        if action=='schedule-confirm':
            from app.services.schedule_import_service import confirm
            return confirm(state,data)
        if action=='receipt-link':
            from app.services.receipt_service import link_existing
            return link_existing(state,data.get('receiptId'),data.get('transactionId'))
        if action=='plan-approve':
            if not g.profile.get('personalization'):raise ValueError('Enable personalization before computing a plan.')
            from app.services.v2_store import digest
            plan=presentation(state,g.profile)['study_plan']
            for old in state['studySessions'].values():old['archivedAt']=now()
            for item in plan:
                if 'date' in item:
                    key=digest(str(item));state['studySessions'][key]=dict(stamp(item),id=key)
            return {'ok':True}
        if action=='migrate':return {'ok':True,'schemaVersion':2}
        raise ValueError('Unknown operation.')
    return atomic(store(),uid,change)

@bp.post('/documents/extract')
@login_required
def extract_document():
    from app.services.document_extraction_service import extract
    from app.services.schedule_import_service import parse
    from app.services.receipt_service import parse_receipt
    from app.services import attachment_service
    upload=request.files.get('file');kind=request.form.get('kind')
    if not upload or kind not in ['schedule','receipt']:raise ValueError('Choose a schedule or receipt document.')
    content=upload.read(10*1024*1024+1);result=extract(content,upload.filename or '')
    parsed=parse(result['text'],tables=result.get('tables',[])) if kind=='schedule' else parse_receipt(result['text'])
    if kind=='receipt':
        key=result['fingerprint'];attachment_service.save(g.user['uid'],key,content)
        def save_receipt(state):
            duplicate=key in state['receipts']
            state['receipts'].setdefault(key,dict(stamp(dict(fingerprint=key,filename=(upload.filename or 'document')[:160],status='review',storage='private-local',extracted=parsed)),id=key))
            return {'receiptId':key,'duplicate':duplicate,'transactionId':state['receipts'][key].get('transactionId','')}
        result.update(atomic(store(),g.user['uid'],save_receipt))
    else:result['duplicate']=any(x.get('fingerprint')==result['fingerprint'] for x in read_state(store(),g.user['uid'])['imports'].values())
    return dict(result,parsed=parsed)

@bp.post('/documents/parse')
@login_required
def parse_manual():
    data=json_object();text=data.get('text','')
    if not isinstance(text,str) or len(text)>100000:raise ValueError('Invalid document text.')
    if data.get('kind')=='schedule':
        from app.services.schedule_import_service import parse
        return parse(text)
    from app.services.receipt_service import parse_receipt
    return parse_receipt(text)

@bp.get('/receipts/<key>/file')
@login_required
def attachment(key):
    from app.services.attachment_service import read
    record=get_active(read_state(store(),g.user['uid']),'receipts',key)
    return send_file(read(g.user['uid'],key),as_attachment=True,download_name=record['filename'],mimetype='application/octet-stream')

@bp.get('/export')
@login_required
def export():
    response=jsonify({'profile':g.profile,'records':{name:store().list(g.user['uid'],name) for name in __import__('app.services.schema_service',fromlist=['COLLECTIONS']).COLLECTIONS}})
    response.headers['Content-Disposition']='attachment; filename=unisync-export.json';return response

@bp.post('/privacy/delete-request')
@login_required
def request_deletion():
    data=json_object()
    if data.get('confirmation')!='DELETE MY DATA':raise ValueError('Type DELETE MY DATA to request deletion.')
    # Request is auditable. Actual destructive removal belongs to the documented operator workflow.
    store().save_profile(g.user['uid'],{'deletionRequested':True,'deletionRequestedAt':now()})
    return {'ok':True,'message':'Deletion requested. Contact your deployment operator to complete removal of Firebase records, account, and private attachments.'}


@bp.post('/grade-target')
@login_required
def grade_target():
    from app.services.grading_service import calculate_subject_target
    data=json_object()
    state=read_state(store(),g.user['uid'])
    return calculate_subject_target(state,data)

@bp.get('/grades/overview')
@login_required
def grades_overview():
    from app.services.grading_service import build_gradebook_overview
    state=read_state(store(),g.user['uid'])
    return build_gradebook_overview(state)

@bp.post('/commute/estimate')
@login_required
def commute_estimate():
    from app.services.commute_service import build_smart_commute, save_commute_prefs
    data=json_object()
    def change(state):
        if data.get('travelMode'):
            save_commute_prefs(state,{'travelMode':data['travelMode']})
        if 'activeTripSessionId' in data:
            save_commute_prefs(state,{'activeTripSessionId':data['activeTripSessionId']})
        loc=None
        if data.get('latitude') is not None and data.get('longitude') is not None:
            loc={'latitude':data['latitude'],'longitude':data['longitude'],'accuracy':data.get('accuracy'),'manualOffCampus':bool(data.get('manualOffCampus'))}
        return build_smart_commute(state,g.profile,current_app.extensions.get('directory'),location=loc,force_refresh=bool(data.get('forceRefresh')))
    return atomic(store(),g.user['uid'],change)

@bp.post('/commute/prefs')
@login_required
def commute_prefs():
    from app.services.commute_service import save_commute_prefs
    data=json_object()
    return atomic(store(),g.user['uid'],lambda state:save_commute_prefs(state,data))

@bp.post('/commute/confirm-campus')
@login_required
def commute_confirm_campus():
    from app.services.commute_service import confirm_campus_location
    data=json_object()
    return atomic(store(),g.user['uid'],lambda state:confirm_campus_location(current_app.extensions.get('directory'),g.profile,state,data))

@bp.post('/commute/start')
@login_required
def commute_start():
    from app.services.commute_service import start_commute_session
    data=json_object()
    return atomic(store(),g.user['uid'],lambda state:start_commute_session(state,g.profile,current_app.extensions.get('directory'),data))

@bp.get('/commute/active')
@login_required
def commute_active():
    from app.services.commute_service import build_smart_commute, get_active_commute_session
    state=read_state(store(),g.user['uid'])
    return {'session':get_active_commute_session(state),'smart':build_smart_commute(state,g.profile,current_app.extensions.get('directory'))}

@bp.post('/commute/update')
@login_required
def commute_update():
    from app.services.commute_service import update_commute_session
    data=json_object()
    return atomic(store(),g.user['uid'],lambda state:update_commute_session(state,g.profile,current_app.extensions.get('directory'),data))

@bp.post('/commute/arrive')
@login_required
def commute_arrive():
    from app.services.commute_service import complete_commute_session
    data=json_object()
    return atomic(store(),g.user['uid'],lambda state:complete_commute_session(state,data,profile=g.profile))

@bp.post('/commute/undo-arrival')
@login_required
def commute_undo_arrival():
    from app.services.commute_service import undo_arrival_session
    data=json_object()
    return atomic(store(),g.user['uid'],lambda state:undo_arrival_session(state,data))

@bp.post('/commute/link-expense')
@login_required
def commute_link_expense():
    from app.services.commute_service import link_existing_commute_expense
    data=json_object()
    return atomic(store(),g.user['uid'],lambda state:link_existing_commute_expense(state,data))

@bp.post('/commute/cancel')
@login_required
def commute_cancel():
    from app.services.commute_service import cancel_commute_session
    data=json_object()
    return atomic(store(),g.user['uid'],lambda state:cancel_commute_session(state,data))

@bp.post('/commute/notifications/read')
@login_required
def commute_notifications_read():
    data=json_object()
    notif_id=data.get('id')
    def change(state):
        box=state.get('userSettings',{}).get('commute-notifications')
        if not box:return {'ok':True}
        for item in box.get('items',[]):
            if not notif_id or item.get('id')==notif_id:
                item['read']=True
        box['updatedAt']=now()
        return {'ok':True}
    return atomic(store(),g.user['uid'],change)

@bp.post('/push/subscribe')
@login_required
def push_subscribe():
    data=json_object()
    sub=data.get('subscription')
    if not isinstance(sub,dict) or not sub.get('endpoint'):
        raise ValueError('Valid push subscription is required.')
    def change(state):
        old=state.get('userSettings',{}).get('push-subscription')
        state['userSettings']['push-subscription']=dict(stamp({'subscription':sub},old),id='push-subscription')
        return {'ok':True}
    return atomic(store(),g.user['uid'],change)
