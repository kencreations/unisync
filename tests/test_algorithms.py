from datetime import date
import pytest
from app.algorithms.core import *
def test_weighted_grade():
    assert weighted_grade([{'score':80,'weight':40},{'score':90,'weight':60}])==86
    assert weighted_grade([]) is None
    with pytest.raises(ValueError): weighted_grade([{'score':90,'weight':60}])
def test_grade_projection(): assert target_score(85,45,50)==80
@pytest.mark.parametrize('bad',['nan','inf',-1,100000001])
def test_finite_nonnegative_numbers(bad):
    with pytest.raises(ValueError): number(bad)
def test_budget():
    assert budget(1000,[200,100],7)=={'remaining':700,'daily_limit':100,'alert':False}
    assert budget(100,[120],2)['alert']
    assert budget(100,[120],2)['daily_limit']==0
    with pytest.raises(ValueError): budget(10,[],0)
def test_urgency_and_priority():
    today=date(2026,11,16)
    assert urgency('2026-11-15',today)==100
    assert priority({'due':'2026-11-16','importance':5},today)>priority({'due':'2026-11-20','importance':1},today)
def test_conflict_boundaries():
    a={'day':'Monday','start':'09:00','end':'10:00'}
    assert not overlaps(a,dict(a,start='10:00',end='11:00'))
    assert overlaps(a,dict(a,start='09:30',end='11:00'))
    assert not overlaps(a,dict(a,day='Tuesday'))
def test_scheduler_respects_classes_capacity_deadline():
    tasks=[{'title':'Project','due':'2026-11-16','hours':3,'importance':5}]
    classes=[{'day':'Monday','start':'08:00','end':'10:00'}]
    slots=allocate(tasks,classes,date(2026,11,16),2)
    assert sum(s.get('hours',0) for s in slots)==2
    assert slots[-1]['unallocated_hours']==1
    assert all(not overlaps(s,classes[0]) for s in slots if 'date' in s)
    assert slots[0]['start']=='10:00'
def test_multiple_tasks_no_overlap_and_fractional_hours():
    tasks=[{'title':'A','due':'2026-11-16','hours':.5},{'title':'B','due':'2026-11-16','hours':3}]
    slots=allocate(tasks,[],date(2026,11,16),1.5)
    actual=[s for s in slots if 'date' in s]
    assert sum(s['hours'] for s in actual)==1.5
    assert not conflicts(actual)
def test_overdue_unallocated(): assert allocate([{'title':'A','due':'2026-11-15','hours':2}],[],date(2026,11,16))[0]['unallocated_hours']==2
