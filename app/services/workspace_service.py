from datetime import datetime, date
from zoneinfo import ZoneInfo
from app.services.finance_service import overview
from app.services.commute_service import next_classes, estimate
from app.services.calendar_service import format_time_ampm
from app.services.task_service import ranking
from app.algorithms.core import allocate, weighted_grade


def _format_activity_ts(iso_str, now, use_24h=False):
    if not iso_str:
        return ''
    try:
        dt = datetime.fromisoformat(iso_str).astimezone(ZoneInfo('Asia/Manila'))
        day = 'Today' if dt.date() == now.date() else dt.strftime('%b %d')
        return f"{day}, {format_time_ampm(dt.strftime('%H:%M'), use_24h)}"
    except ValueError:
        return iso_str[:10]


def _parse_sort_epoch(iso_str):
    if not iso_str:
        return 0.0
    try:
        dt = datetime.fromisoformat(iso_str)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=ZoneInfo('Asia/Manila'))
        return dt.timestamp()
    except ValueError:
        return 0.0


def _build_recent_activity(state, data, now, use_24h=False):
    items = []
    cats = state.get('transactionCategories', {})
    accts = state.get('accounts', {})
    for tx in data.get('transactions', []):
        if tx.get('voidedAt'):
            continue
        amt = f"₱{tx.get('amountCents', 0) / 100:,.2f}"
        kind = tx.get('type', 'expense')
        cat_name = cats.get(tx.get('categoryId', ''), {}).get('name', '')
        src_name = accts.get(tx.get('accountId', ''), {}).get('name', 'Wallet')
        dst_name = accts.get(tx.get('destinationAccountId', ''), {}).get('name', 'Wallet')
        if kind == 'expense':
            title = f"{cat_name or 'General'} expense — {amt}"
            icon = '💸'
        elif kind == 'income':
            title = f"{cat_name or 'Income'} received — {amt}"
            icon = '💰'
        elif kind == 'transfer':
            title = f"Transfer from {src_name} to {dst_name} — {amt}"
            icon = '⇄'
        elif kind == 'loan_given':
            title = f"Loan given ({tx.get('merchant') or 'Contact'}) — {amt}"
            icon = '🤝'
        elif kind == 'loan_received':
            title = f"Loan received ({tx.get('merchant') or 'Contact'}) — {amt}"
            icon = '💳'
        elif kind in ('repayment_received', 'repayment_made'):
            title = f"{'Repayment received' if kind == 'repayment_received' else 'Repayment made'} — {amt}"
            icon = '💳'
        elif kind == 'refund':
            title = f"Refund received — {amt}"
            icon = '↩'
        else:
            title = f"Balance adjustment — {amt}"
            icon = '⚖'
        ts = tx.get('occurredAt') or tx.get('createdAt') or tx.get('updatedAt') or ''
        items.append({
            'id': tx.get('id', ''),
            'icon': icon,
            'title': title,
            'subtitle': f"{src_name} · {_format_activity_ts(ts, now, use_24h)}",
            'sortEpoch': _parse_sort_epoch(ts),
            'sortKey': ts,
            'href': f"/app/finances#tx-{tx.get('id', '')}",
        })
    # Deduplicate arrived commute sessions by occurrenceKey (keep latest arrivedAt)
    arrived_by_occ = {}
    for cs in data.get('commuteSessions', []):
        if cs.get('status') not in ('arrived', 'completed'):
            continue
        occ_key = cs.get('occurrenceKey') or cs.get('id', '')
        ts = cs.get('arrivedAt') or cs.get('updatedAt') or cs.get('createdAt') or ''
        ep = _parse_sort_epoch(ts)
        prev = arrived_by_occ.get(occ_key)
        if not prev or ep > prev[0]:
            arrived_by_occ[occ_key] = (ep, cs, ts)
    for ep, cs, ts in arrived_by_occ.values():
        items.append({
            'id': cs.get('id', ''),
            'icon': '📍',
            'title': f"Arrived at {cs.get('campusName') or 'Campus'}",
            'subtitle': f"{cs.get('subjectCode', '')} · {_format_activity_ts(ts, now, use_24h)}".strip(' ·'),
            'sortEpoch': ep,
            'sortKey': ts,
            'href': '/app#smart-commute',
        })
    for t in data.get('tasks', []):
        ts = t.get('createdAt') or ''
        items.append({
            'id': t.get('id', ''),
            'icon': '✓' if t.get('status') == 'done' else '📋',
            'title': t.get('title') or 'Task',
            'subtitle': f"Task · {_format_activity_ts(ts, now, use_24h)}",
            'sortEpoch': _parse_sort_epoch(ts),
            'sortKey': ts,
            'href': '/app/tasks',
        })
    for cls in data.get('classSessions', []):
        ts = cls.get('createdAt') or ''
        lbl = cls.get('subjectCode') or cls.get('subjectName') or 'Class'
        items.append({
            'id': cls.get('id', ''),
            'icon': '🎓',
            'title': f"{lbl} ({cls.get('dayOfWeek', '')} {format_time_ampm(cls.get('startTime', ''), use_24h)})",
            'subtitle': f"Schedule · {_format_activity_ts(ts, now, use_24h)}",
            'sortEpoch': _parse_sort_epoch(ts),
            'sortKey': ts,
            'href': '/app/schedule',
        })
    items.sort(key=lambda x: (x['sortEpoch'], x['id']), reverse=True)
    return items

def presentation(state,profile,today=None):
    now=today or datetime.now(ZoneInfo('Asia/Manila'))
    active=lambda kind:[x for x in state[kind].values() if not x.get('archivedAt')]
    data={kind:active(kind) for kind in state}
    subject_names={x['id']:x['subjectName'] for x in data['subjects']}
    finance=overview(state,now.date(),profile)
    day_order={'Monday':0,'Tuesday':1,'Wednesday':2,'Thursday':3,'Friday':4,'Saturday':5,'Sunday':6}
    data['classSessions'].sort(key=lambda x:(day_order.get(x.get('dayOfWeek',''),7),x.get('startTime',''),x.get('endTime','')))
    for item in data['classSessions']:
        subject=state['subjects'].get(item['subjectId'],{})
        item.update(subjectName=subject.get('subjectName','Archived subject'),subjectCode=subject.get('subjectCode',''),color=subject.get('color','#6654a4'),instructor=subject.get('instructor',''))
        start=int(item['startTime'][:2])*60+int(item['startTime'][3:]);end=int(item['endTime'][:2])*60+int(item['endTime'][3:])
        item.update(top=max(0,start-360),height=end-start)
    tasks=data['tasks']
    for item in tasks:
        item['subjectName']=subject_names.get(item.get('subjectId'),'No subject')
        item['categoryName']=state['taskCategories'].get(item.get('categoryId'),{}).get('name','Other')
        item['ranking']=ranking(item,state,now.date(),profile.get('study_hours',2))
    upcoming=next_classes(state,now)
    commute=[]
    for session in upcoming[:7]:
        for route in data['commuteRoutes']:
            if session.get('campusLocationId') and session['campusLocationId']!=route['destinationId']:continue
            try:commute.append(dict(estimate(state,dict(routeId=route['id'],sessionId=session['id'],date=session['date'])),subjectName=subject_names.get(session['subjectId'],''),routeName=route['name']))
            except ValueError:continue
    plan=[]
    active_tasks=[x for x in tasks if x['status']!='done']
    costs=sum(x.get('estimatedCostCents',0) for x in active_tasks)+sum(x.get('estimatedCostCents',0) for x in data['projects'] if x.get('status')!='done')
    if profile.get('personalization'):
        eligible=[x for x in active_tasks if not x['ranking']['blocked']]
        inputs=[dict(title=x['title'],due=x['dueDate'],hours=max(.25,x['estimatedHours']*(1-x['progress']/100)),importance=x['priority']) for x in eligible if x['progress']<100]
        schedule=[dict(day=x['dayOfWeek'],start=x['startTime'],end=x['endTime'],effectiveStartDate=x.get('effectiveStartDate',''),effectiveEndDate=x.get('effectiveEndDate','')) for x in data['classSessions']]
        schedule.extend(dict(day=date.fromisoformat(x['date']).strftime('%A'),start=x['startTime'],end=x['endTime'],effectiveStartDate=x['date'],effectiveEndDate=x['date']) for x in data['personalEvents'])
        plan=allocate(inputs,schedule,now.date(),profile.get('study_hours',2))
    from app.services.grading_service import build_gradebook_overview
    gradebook=build_gradebook_overview(state)
    grades=[]
    for item in gradebook['subjects']:
        score=item['finalGrade'] if item['isFinal'] else item['currentStanding']
        if item['assessmentCount'] > 0 or item['configured']:
            grades.append(dict(
                subjectId=item['subjectId'],
                subjectName=item['subjectName'],
                subjectCode=item['subjectCode'],
                score=score,
                records=item['records'],
                gradeLabel=item['gradeLabel'],
                passingStatus=item['passingStatus'],
                isProvisional=item['isProvisional'],
                coveragePct=item['coveragePct'],
                earnedPoints=item['earnedPoints'],
            ))
    use_24h=profile.get('time_format')=='24h' or state.get('userSettings',{}).get('commute-prefs',{}).get('timeFormat')=='24h'
    recent_activity=_build_recent_activity(state,data,now,use_24h)
    return dict(state=state,data=data,finance=finance,upcoming=upcoming,commutes=commute,study_plan=plan,project_costs=costs,grade_groups=grades,gradebook=gradebook,subject_names=subject_names,now=now,active_tasks=active_tasks,recent_activity=recent_activity)
