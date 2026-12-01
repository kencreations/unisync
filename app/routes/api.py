from datetime import datetime, timezone
from flask import Blueprint, request, g
from app.services.auth_service import login_required, store
from app.utils.validators import record, text, json_object
from app.algorithms.core import number, conflicts
from app.services.planning_engine import recommend
bp = Blueprint('api', __name__, url_prefix='/api')
KINDS = {'subjects','schedules','tasks','transactions','grades'}
@bp.route('/records/<kind>', methods=['GET','POST'])
@login_required
def records(kind):
    if kind not in KINDS: return {'error':'Unknown collection'},404
    if request.method=='GET': return {'items':[x for x in store().list(g.user['uid'],kind) if not x.get('archivedAt') and not x.get('voidedAt')]}
    try:
        data = record(kind,json_object())
        if kind=='schedules' and conflicts(store().list(g.user['uid'],kind)+[data]): return {'error':'This time overlaps an existing class.'},409
        data['created_at'] = datetime.now(timezone.utc).isoformat()
        identifier = store().add(g.user['uid'],kind,data)
        return {'id':identifier},201
    except (ValueError,TypeError) as exc: return {'error':str(exc)},400
@bp.delete('/records/<kind>/<identifier>')
@login_required
def delete(kind,identifier):
    if kind not in KINDS or '/' in identifier: return {'error':'Unknown record'},404
    from app.services.v2_store import atomic,now
    from app.services.archive_service import archive_record
    from app.services.finance_service import revise_transaction
    def change(state):
        if kind=='transactions':return revise_transaction(state,{'id':identifier,'delete':True})
        if kind=='schedules':
            if identifier not in state['schedules']:raise ValueError('Schedule not found.')
            state['schedules'][identifier]['archivedAt']=now()
            if 'legacy-'+identifier in state['classSessions']:
                return archive_record(state,{'kind':'classSessions','id':'legacy-'+identifier})
            return {'ok':True}
        return archive_record(state,{'kind':kind,'id':identifier})
    try:return atomic(store(),g.user['uid'],change)
    except ValueError as exc:return {'error':str(exc)},400
@bp.post('/settings')
@login_required
def settings():
    try:
        data=json_object()
        from app.utils.validators import financial_information
        update={'name':text(data,'name'),'study_hours':number(data.get('study_hours',2),.25,8),'personalization':data.get('personalization')=='on'}
        if data.get('time_format') in ('12h', '24h'): update['time_format'] = data['time_format']
        if 'allowance_frequency' in data: update.update(financial_information(data))
        store().save_profile(g.user['uid'],update)
        return {'ok':True}
    except (ValueError,TypeError) as exc: return {'error':str(exc)},400
@bp.post('/plan/approve')
@login_required
def approve():
    uid=g.user['uid']
    if not g.profile.get('personalization'): return {'error':'Enable personalization first.'},403
    plan=recommend(g.profile,store().list(uid,'tasks'),store().list(uid,'schedules'),store().list(uid,'transactions'))
    from app.services.v2_store import atomic, digest
    def save(state):
        for row in state['studySessions'].values():
            row['archivedAt'] = datetime.now(timezone.utc).isoformat()
        for item in plan['sessions']:
            if 'date' in item:
                key = digest(str(item))
                state['studySessions'][key] = dict(item, id=key)
        return {'ok': True}
    return atomic(store(), uid, save)

@bp.patch('/records/tasks/<identifier>')
@login_required
def complete_task(identifier):
    data = json_object()
    if not isinstance(data.get('completed'), bool): return {'error':'completed must be a boolean.'},400
    from app.services.v2_store import atomic
    def change(state):
        item = state['tasks'].get(identifier)
        if not item:
            return {'error': 'Task not found.'}, 404
        from app.services.task_service import save_task
        save_task(state,{'id':identifier,'status':'done' if data['completed'] else 'todo'})
        return {'ok': True}
    return atomic(store(), g.user['uid'], change)
