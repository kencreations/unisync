from flask import Blueprint, render_template, request, redirect, g, flash, current_app
from app.services.auth_service import login_required, store
from app.utils.validators import text, record
from app.algorithms.core import number, weighted_grade
from app.services.planning_engine import recommend
from app.services.ai_service import RuleBasedExplainer
bp = Blueprint('workspace', __name__)

@bp.get('/app/commute')
@login_required
def commute_redirect():
    return redirect('/app#smart-commute')

@bp.get('/app')
@bp.get('/app/<any(schedule,tasks,finances,grades,planner,ai,analytics,settings):module>')
@login_required
def index(module='overview'):
    uid = g.user['uid']
    from app.services.v2_store import read_state
    from app.services.workspace_service import presentation
    state = read_state(store(), uid)
    view = presentation(state, g.profile)
    data = view['data']
    # Ensure backward-compatible properties on items for V1 views and tests
    for t in data.get('tasks', []):
        t.setdefault('due', t.get('dueDate', ''))
        t.setdefault('hours', t.get('estimatedHours', 1))
        t.setdefault('completed', t.get('status') == 'done')
    for tx in data.get('transactions', []):
        tx.setdefault('amount', tx.get('amountCents', 0) / 100.0)
        tx.setdefault('title', tx.get('description') or tx.get('merchant') or 'Transaction')
    for cs in data.get('classSessions', []):
        cs.setdefault('day', cs.get('dayOfWeek', ''))
        cs.setdefault('start', cs.get('startTime', ''))
        cs.setdefault('end', cs.get('endTime', ''))
        cs.setdefault('title', cs.get('subjectName', ''))
    plan = recommend(g.profile, data.get('tasks', []), data.get('classSessions', []), [x for x in data.get('transactions', []) if not x.get('voidedAt')])
    gradebook = view.get('gradebook', {})
    grade = gradebook.get('averageStanding')
    from app.services.calendar_service import prepare_calendar_grid
    from app.services.commute_service import build_smart_commute
    calendar = prepare_calendar_grid(data.get('classSessions', []), data.get('subjects', []))
    smart_commute = build_smart_commute(state, g.profile, current_app.extensions.get('directory'))
    return render_template(
        'dashboard/index.html',
        module=module,
        profile=g.profile,
        data=data,
        calendar=calendar,
        smart_commute=smart_commute,
        plan=plan,
        grade=grade,
        view=view,
        finance=view.get('finance', {}),
        commutes=view.get('commutes', []),
        study_plan=view.get('study_plan', []),
        grade_groups=view.get('grade_groups', []),
        gradebook=gradebook,
        active_tasks=view.get('active_tasks', []),
        recent_activity=view.get('recent_activity', []),
        state=state,
        explanation=RuleBasedExplainer().explain(plan),
    )
