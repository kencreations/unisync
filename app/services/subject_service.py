from datetime import date, time
import re
from zoneinfo import ZoneInfo
from app.services.v2_store import identifier, stamp, get_active
DAYS=['Monday','Tuesday','Wednesday','Thursday','Friday','Saturday','Sunday']

def string(data, key, required=False, limit=160):
    value=data.get(key,'')
    if not isinstance(value,str) or len(value)>limit or (required and not value.strip()): raise ValueError(f'Invalid {key}.')
    return value.strip()

def iso(value, optional=True):
    if not value and optional:return ''
    if not isinstance(value,str) or not re.fullmatch(r'\d{4}-\d{2}-\d{2}',value):raise ValueError('Use an ISO calendar date.')
    date.fromisoformat(value);return value

def color(value):
    if not isinstance(value,str) or not re.fullmatch(r'#[0-9a-fA-F]{6}',value):raise ValueError('Choose a valid color.')
    return value

def validate_subject(data):
    return dict(subjectCode=string(data,'subjectCode'),subjectName=string(data,'subjectName',True),shortName=string(data,'shortName'),color=color(data.get('color','#6654a4')),instructor=string(data,'instructor'),semester=string(data,'semester'),academicYear=string(data,'academicYear'),status='active')

def validate_session(data, subject_id):
    day=string(data,'dayOfWeek',True);start=string(data,'startTime',True);end=string(data,'endTime',True)
    if day not in DAYS or not re.fullmatch(r'\d{2}:\d{2}',start) or not re.fullmatch(r'\d{2}:\d{2}',end):raise ValueError('Choose a valid day and time.')
    time.fromisoformat(start);time.fromisoformat(end)
    if start>=end:raise ValueError('End time must be after start time.')
    first=iso(data.get('effectiveStartDate',''));last=iso(data.get('effectiveEndDate',''))
    if first and last and first>last:raise ValueError('Effective end date must follow start date.')
    timezone=string(data,'timezone') or 'Asia/Manila';ZoneInfo(timezone)
    return dict(subjectId=subject_id,dayOfWeek=day,startTime=start,endTime=end,room=string(data,'room'),section=string(data,'section'),instructor=string(data,'instructor'),campusLocationId=string(data,'campusLocationId'),sessionType=string(data,'sessionType'),timezone=timezone,effectiveStartDate=first,effectiveEndDate=last)

def conflict(a,b):
    return (not a.get('archivedAt') and not b.get('archivedAt') and a['dayOfWeek']==b['dayOfWeek'] and a['startTime']<b['endTime'] and b['startTime']<a['endTime'] and max(a.get('effectiveStartDate') or '0001-01-01',b.get('effectiveStartDate') or '0001-01-01')<=min(a.get('effectiveEndDate') or '9999-12-31',b.get('effectiveEndDate') or '9999-12-31'))

def save_class(state,data):
    subject_id=identifier(data.get('subjectId') or data.get('newSubjectId'))
    if data.get('subjectId'):get_active(state,'subjects',subject_id)
    subject=validate_subject(dict(state['subjects'].get(subject_id,{}),**data))
    sessions=data.get('sessions',[])
    if not isinstance(sessions,list) or len(sessions)>14:raise ValueError('Use at most 14 sessions per save.')
    result=[]
    for values in sessions:
        key=identifier(values.get('id'));existing=state['classSessions'].get(key,{})
        if existing and get_active(state,'classSessions',key)['subjectId']!=subject_id:raise ValueError('Session belongs to another subject.')
        session=validate_session(dict(existing,**values),subject_id)
        if session['campusLocationId']:get_active(state,'savedLocations',session['campusLocationId'])
        peers=[v for k,v in state['classSessions'].items() if k!=key and not v.get('archivedAt')]
        duplicate=next((x for x in peers if all(x.get(k,'')==session.get(k,'') for k in ['subjectId','dayOfWeek','startTime','endTime','room','effectiveStartDate','effectiveEndDate'])),None)
        if duplicate:result.append(duplicate['id']);continue
        if any(conflict(session,x) for x in peers):raise ValueError('Class overlaps an existing session. Resolve the conflict before saving.')
        for event in state.get('personalEvents',{}).values():
            if not event.get('archivedAt') and date.fromisoformat(event['date']).strftime('%A')==session['dayOfWeek'] and (session.get('effectiveStartDate') or '0001-01-01')<=event['date']<=(session.get('effectiveEndDate') or '9999-12-31') and session['startTime']<event['endTime'] and event['startTime']<session['endTime']:
                raise ValueError('Class overlaps a personal event. Resolve the conflict before saving.')
        state['classSessions'][key]=dict(stamp(session,state['classSessions'].get(key)),id=key);result.append(key)
    state['subjects'][subject_id]=dict(stamp(subject,state['subjects'].get(subject_id)),id=subject_id)
    return {'subjectId':subject_id,'sessionIds':result}
