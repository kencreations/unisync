import pytest
from app.services.schema_service import normalize
from app.services.grading_service import save_policy, interpretation


def state():
    s=normalize({})
    s['subjects']['course']={'id':'course'}
    return s


def test_custom_policy_boundaries_zero_and_incomplete():
    s=state()
    save_policy(s,{'subjectId':'course','passingThreshold':'75','mode':'equivalents','bandsText':'90 = 1.0\n75 = 3.0\n0 = 5.0'})
    assert interpretation(s,'course',90)['gradeLabel']=='1.0'
    assert interpretation(s,'course',75)['passingStatus']=='Passing'
    assert interpretation(s,'course',0)['gradeLabel']=='5.0'
    assert interpretation(s,'course',None)['gradeLabel']=='Incomplete'
    assert interpretation(s,'other',80)['passingStatus']=='Passing threshold not configured'


@pytest.mark.parametrize('bands',['75 = 3','0 = 5\n0 = 4','0 =','101 = 1\n0 = 5'])
def test_invalid_scale_rejected(bands):
    with pytest.raises(ValueError):
        save_policy(state(),{'subjectId':'course','passingThreshold':'75','mode':'equivalents','bandsText':bands})


def test_policy_requires_owned_subject():
    with pytest.raises(ValueError):
        save_policy(state(),{'subjectId':'other','passingThreshold':'75'})
