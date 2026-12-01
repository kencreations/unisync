from io import BytesIO
from pathlib import Path
import json
import pytest
from app import create_app
from app.school_directory import load_directory
from app.services.document_extraction_service import extract
from app.services.schedule_import_service import (
    parse,
    parse_timetable_matrix,
    is_timetable_matrix,
    is_continuation,
    parse_time_interval,
    clean_cell
)

FIXTURE_PATH = Path(__file__).resolve().parent / 'fixtures' / 'download.pdf'

@pytest.fixture
def test_setup(tmp_path):
    app = create_app({
        'TESTING': True,
        'SECRET_KEY': 'test-secret',
        'DATABASE': str(tmp_path / 'test_matrix.sqlite'),
        'PRODUCTION': False
    })
    store = app.extensions['store']
    store.save_profile('student1', {'email': 'student1@example.com', 'onboarding_complete': False})
    
    # Load directory and campus enrichment
    load_directory(store)
    
    client = app.test_client()
    with client.session_transaction() as session:
        session.update(uid='student1', csrf='test-csrf-token')
        
    return app, store, client, {'X-CSRF-Token': 'test-csrf-token'}

def test_cell_utilities():
    assert clean_cell('CpE\n201') == 'CpE 201'
    assert clean_cell('RM 201\n(CICS)') == 'RM201 (CICS)'
    assert clean_cell('  ENGG\n104  ') == 'ENGG 104'
    assert clean_cell(None) == ''
    
    assert is_continuation('-do-') is True
    assert is_continuation('- do -') is True
    assert is_continuation('do.') is True
    assert is_continuation('"') is True
    assert is_continuation('CpE 201') is False
    assert is_continuation('') is False

def test_time_interval_parsing():
    s, e = parse_time_interval('07:00 AM-07:30 AM')
    assert s == '07:00' and e == '07:30'

    s, e = parse_time_interval('11:30 AM-01:00 PM')
    assert s == '11:30' and e == '13:00'

    s, e = parse_time_interval('05:30 PM-07:00 PM')
    assert s == '17:30' and e == '19:00'

    s, e = parse_time_interval('invalid')
    assert s is None and e is None

@pytest.mark.skipif(not FIXTURE_PATH.exists(), reason="Private local PDF is intentionally not distributed")
def test_timetable_matrix_extraction_download_pdf():
    assert FIXTURE_PATH.exists(), f"Missing test fixture: {FIXTURE_PATH}"
    content = FIXTURE_PATH.read_bytes()
    
    extracted = extract(content, 'download.pdf')
    assert 'tables' in extracted
    assert len(extracted['tables']) > 0
    assert is_timetable_matrix(extracted['tables']) is True

    parsed = parse(extracted['text'], tables=extracted['tables'])
    assert parsed['status'] == 'partial'
    assert parsed['meeting_count'] == 18
    assert parsed['subject_count'] == 10
    assert parsed['unresolved_count'] == 1

    subject_codes = sorted([s['code'] for s in parsed['subjects']])
    expected_codes = sorted([
        'AI 101', 'CpE 201', 'CpE 202', 'CpE 203', 'ENGG 103',
        'ENGG 104', 'GEdE 101', 'MATH 103', 'PATHFit 3', 'PHYS 103'
    ])
    assert subject_codes == expected_codes

    # Verify Sunday meeting is unresolved
    unresolved = [m for m in parsed['meetings'] if m.get('unresolved')]
    assert len(unresolved) == 1
    sun_meeting = unresolved[0]
    assert sun_meeting['dayOfWeek'] == 'Sunday'
    assert sun_meeting['startTime'] == '07:00'
    assert sun_meeting['endTime'] == '10:00'
    assert sun_meeting['room'] == 'RM201 (CICS)'
    assert sun_meeting['subjectCode'] == 'Unresolved'

    # Verify multiline code and room extraction
    cpe_lab_meetings = [m for m in parsed['meetings'] if m['subjectCode'] == 'CpE 203']
    assert len(cpe_lab_meetings) >= 1
    assert any('LAB' in m['room'].upper() for m in cpe_lab_meetings)
    assert any(m['room'] == 'RM201 (CICS)' for m in parsed['meetings'])

@pytest.mark.skipif(not FIXTURE_PATH.exists(), reason="Private local PDF is intentionally not distributed")
def test_onboarding_extract_and_confirm_lifecycle(test_setup):
    app, store, client, headers = test_setup
    
    # Complete Step 1 & 2
    res1 = client.post('/onboarding', data={'step': 1, 'first_name': 'Ken', 'last_name': 'Tester', 'email': 'student1@example.com', 'csrf': 'test-csrf-token'})
    assert res1.status_code == 302
    
    res2 = client.post('/onboarding', data={'step': 2, 'school_id': 'ched-04071', 'campus_id': 'batstateu-alangilan', 'degree_program': 'BS CpE', 'year_level': '2', 'csrf': 'test-csrf-token'})
    assert res2.status_code == 302

    # Step 3: Extract download.pdf
    pdf_bytes = FIXTURE_PATH.read_bytes()
    extract_res = client.post(
        '/api/onboarding/extract',
        data={'file': (BytesIO(pdf_bytes), 'download.pdf')},
        headers=headers
    )
    assert extract_res.status_code == 200
    data = extract_res.json
    assert data['status'] == 'partial'
    assert data['meeting_count'] == 18
    assert data['subject_count'] == 10
    assert data['unresolved_count'] == 1
    upload_id = data['upload_id']

    # Attempt to confirm with uncorrected unresolved meeting -> Must fail with 400
    bad_confirm = client.post(
        '/api/onboarding/confirm',
        json={'upload_id': upload_id, 'rows': data['rows']},
        headers=headers
    )
    assert bad_confirm.status_code == 400
    fields_errors = bad_confirm.json.get('fields', {})
    assert any('Resolve the subject code before confirming.' in msg for msg in fields_errors.values())

    # Correct the unresolved Sunday meeting
    corrected_rows = []
    for r in data['rows']:
        row_copy = dict(r)
        if row_copy.get('unresolved') or row_copy.get('subjectCode') == 'Unresolved':
            row_copy['subjectCode'] = 'CpE 204'
            row_copy['subjectName'] = 'Computer Architecture'
            row_copy['unresolved'] = False
        corrected_rows.append(row_copy)

    subjects_map = {
        'AI 101': 'Artificial Intelligence 1',
        'CpE 201': 'Computer Engineering Drafting',
        'CpE 202': 'Object-Oriented Programming',
        'CpE 203': 'Data Structures and Algorithms',
        'ENGG 103': 'Engineering Economics',
        'ENGG 104': 'Differential Equations',
        'GEdE 101': 'Understanding the Self',
        'MATH 103': 'Calculus 2',
        'PATHFit 3': 'Physical Activities 3',
        'PHYS 103': 'Physics for Engineers',
        'CpE 204': 'Computer Architecture'
    }

    # Confirm schedule with corrected rows and subjects map
    good_confirm = client.post(
        '/api/onboarding/confirm',
        json={
            'upload_id': upload_id,
            'rows': corrected_rows,
            'subjects': subjects_map
        },
        headers=headers
    )
    assert good_confirm.status_code == 200

    # Verify database state
    saved_subjects = store.list('student1', 'subjects')
    saved_meetings = store.list('student1', 'classSessions')
    assert len(saved_subjects) == 11
    assert len(saved_meetings) == 18

    # Profile schedule_confirmed must be True
    profile = store.profile('student1')
    assert profile.get('schedule_confirmed') is True
    assert profile.get('onboarding_step') == 4

def test_school_directory_parent_satellite_standardization(test_setup):
    app, store, client, headers = test_setup

    # Searching by satellite branch alias "Batangas State University-Alangilan"
    res = client.get('/api/onboarding/schools?q=Batangas+State+University-Alangilan')
    assert res.status_code == 200
    items = res.json['items']
    assert len(items) > 0

    # Must return canonical parent "Batangas State University" (ched-04071)
    school_ids = [item['id'] for item in items]
    assert 'ched-04071' in school_ids

    # Satellite institutions must not be returned in the school search
    assert all('Satellite' not in item.get('institution_type', '') for item in items)

    # Campuses for ched-04071 must return standardized "Alangilan Campus"
    campuses_res = client.get('/api/onboarding/campuses?school_id=ched-04071')
    assert campuses_res.status_code == 200
    campuses = campuses_res.json['items']
    campus_names = [c['official_name'] for c in campuses]
    assert 'Alangilan Campus' in campus_names
    assert 'Pablo Borbon Campus' in campus_names
    # Redundant full school name must NOT be duplicated as campus name
    assert 'Batangas State University-Alangilan' not in campus_names
