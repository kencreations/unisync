"""Dated personal events in Philippine local time, with explicit conflicts."""
from datetime import date, time
from app.services.subject_service import string, iso
from app.services.v2_store import identifier, stamp


def save_event(state, data):
    key = identifier(data.get('id'))
    old = state['personalEvents'].get(key, {})
    data = dict(old, **data)
    day = iso(data.get('date'), False)
    start, end = data.get('startTime', ''), data.get('endTime', '')
    try:
        if len(start) != 5 or len(end) != 5 or time.fromisoformat(start) >= time.fromisoformat(end):
            raise ValueError()
    except (ValueError, TypeError):
        raise ValueError('Enter valid start/end times; the event must end later the same day.')
    weekday = date.fromisoformat(day).strftime('%A')
    for session in state['classSessions'].values():
        if session.get('archivedAt') or session['dayOfWeek'] != weekday:
            continue
        if (session.get('effectiveStartDate') or '0001-01-01') <= day <= (session.get('effectiveEndDate') or '9999-12-31') and start < session['endTime'] and session['startTime'] < end:
            raise ValueError('This event overlaps a class meeting. Choose another time.')
    for event in state['personalEvents'].values():
        if event['id'] != key and not event.get('archivedAt') and event['date'] == day and start < event['endTime'] and event['startTime'] < end:
            raise ValueError('This event overlaps another personal event.')
    state['personalEvents'][key] = dict(stamp({'title': string(data, 'title', True), 'date': day,
        'startTime': start, 'endTime': end, 'description': string(data, 'description', limit=4000),
        'timezone': 'Asia/Manila'}, old), id=key)
    return {'id': key}
