import pytest
from app.services.schema_service import normalize
from app.services.event_service import save_event
from app.services.archive_service import archive_record


def test_event_creation_edit_conflict_archive():
    state=normalize({})
    payload={'id':'event','title':'Appointment','date':'2026-12-01','startTime':'10:00','endTime':'11:00'}
    save_event(state,payload)
    save_event(state,{'id':'event','title':'Changed'})
    assert len(state['personalEvents'])==1
    assert state['personalEvents']['event']['title']=='Changed'
    with pytest.raises(ValueError,match='overlaps'):
        save_event(state,dict(payload,id='other'))
    archive_record(state,{'kind':'personalEvents','id':'event'})
    save_event(state,dict(payload,id='other'))


def test_event_class_conflict_and_invalid_times():
    state=normalize({})
    state['classSessions']['class']={'dayOfWeek':'Tuesday','startTime':'10:00','endTime':'12:00'}
    payload={'title':'Appointment','date':'2026-12-01','startTime':'10:30','endTime':'11:30'}
    with pytest.raises(ValueError,match='class'):
        save_event(state,payload)
    with pytest.raises(ValueError,match='times'):
        save_event(state,dict(payload,startTime='12:00',endTime='11:00'))
