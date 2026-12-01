"""Unit and integration tests for weekly calendar timetable view."""
from io import BytesIO
import pymupdf
import pytest
from app import create_app
from app.services.calendar_service import (
    format_time_12h,
    format_time_range,
    prepare_calendar_grid,
    CALENDAR_PALETTE,
)


def test_format_time_12h():
    assert format_time_12h('07:00') == '7 am'
    assert format_time_12h('08:30') == '8:30 am'
    assert format_time_12h('11:00') == '11 am'
    assert format_time_12h('12:00') == '12 pm'
    assert format_time_12h('13:00') == '1 pm'
    assert format_time_12h('14:15') == '2:15 pm'
    assert format_time_12h('00:00') == '12 am'


def test_format_time_range():
    assert format_time_range('09:00', '11:00') == '9 am - 11 am'
    assert format_time_range('11:00', '14:00') == '11 am - 2 pm'
    assert format_time_range('12:00', '13:30') == '12 pm - 1:30 pm'


def test_prepare_calendar_grid_empty():
    cal = prepare_calendar_grid([], [])
    assert len(cal['days']) == 7
    assert cal['total_sessions'] == 0
    assert cal['active_days_count'] == 0
    assert len(cal['hours']) == (20 - 7 + 1)
    assert cal['hours'][0]['label'] == '7 am'
    assert cal['hours'][-1]['label'] == '8 pm'


def test_prepare_calendar_grid_with_sessions_and_overlaps():
    subjects = [
        {'id': 'sub-1', 'subjectCode': 'CpE 201', 'subjectName': 'Computer Architecture'},
        {'id': 'sub-2', 'subjectCode': 'ENGG 103', 'subjectName': 'Object-Oriented Programming'},
    ]
    meetings = [
        # Non-overlapping
        {
            'id': 'm1',
            'subjectId': 'sub-1',
            'dayOfWeek': 'Tuesday',
            'startTime': '09:00',
            'endTime': '11:00',
            'room': 'RM201',
            'sessionType': 'Lecture',
        },
        # Two overlapping on Wednesday
        {
            'id': 'm2',
            'subjectId': 'sub-1',
            'dayOfWeek': 'Wednesday',
            'startTime': '13:00',
            'endTime': '15:00',
            'room': 'CPE LAB',
            'sessionType': 'Laboratory',
        },
        {
            'id': 'm3',
            'subjectId': 'sub-2',
            'dayOfWeek': 'Wednesday',
            'startTime': '14:00',
            'endTime': '16:00',
            'room': 'RM202',
            'sessionType': 'Lecture',
        },
    ]

    cal = prepare_calendar_grid(meetings, subjects, start_hour=7, hour_height=60)
    assert cal['total_sessions'] == 3
    assert cal['active_days_count'] == 2

    tuesday_cards = cal['grid_by_day']['Tuesday']
    assert len(tuesday_cards) == 1
    assert tuesday_cards[0]['subjectCode'] == 'CpE 201'
    assert tuesday_cards[0]['timeRange'] == '9 am - 11 am'
    assert tuesday_cards[0]['top_px'] == (9 - 7) * 60  # 120px
    assert tuesday_cards[0]['height_px'] == 2 * 60  # 120px
    assert tuesday_cards[0]['total_cols'] == 1
    assert tuesday_cards[0]['col_index'] == 0

    wednesday_cards = cal['grid_by_day']['Wednesday']
    assert len(wednesday_cards) == 2
    # Overlapping cards should be split into 2 columns
    assert wednesday_cards[0]['total_cols'] == 2
    assert wednesday_cards[1]['total_cols'] == 2
    assert wednesday_cards[0]['col_index'] == 0
    assert wednesday_cards[1]['col_index'] == 1


@pytest.fixture
def onboarding_app(tmp_path):
    app = create_app({'TESTING': True, 'SECRET_KEY': 'test', 'DATABASE': str(tmp_path / 'test.sqlite'), 'PRODUCTION': False})
    store = app.extensions['store']
    store.save_profile('alice', {'email': 'alice@example.com', 'onboarding_complete': False})
    with store.connect() as db:
        db.execute('INSERT INTO schools VALUES(?,?,?,?,?,?,?)', ('s1', 'Verified University', 'verified university', 'Public', 'Test', 'https://example.edu', 'test'))
        db.execute('INSERT INTO campuses VALUES(?,?,?,?,?,?,?)', ('s1c', 's1', 'Main Campus', '', '', 'https://example.edu', 'test'))
    client = app.test_client()
    with client.session_transaction() as session:
        session.update(uid='alice', csrf='test-csrf')
    return app, store, client, {'X-CSRF-Token': 'test-csrf'}


def test_onboarding_step5_renders_calendar_component(onboarding_app):
    app, store, client, headers = onboarding_app
    # Step 1
    client.post('/onboarding', data={'step': 1, 'csrf': 'test-csrf', 'first_name': 'Ken', 'last_name': 'Samonte', 'email': 'alice@example.com'})
    # Step 2
    client.post('/onboarding', data={'step': 2, 'csrf': 'test-csrf', 'school_id': 's1', 'campus_id': 's1c', 'degree_program': 'BS CpE', 'year_level': '1'})
    # Step 3: upload and confirm
    doc = pymupdf.open()
    page = doc.new_page()
    page.insert_text((30, 40), 'CpE 201 Computer Architecture MON 08:00 - 10:00 Room 101')
    extracted = client.post('/api/onboarding/extract', data={'file': (BytesIO(doc.tobytes()), 'sched.pdf')}, headers=headers).json
    print("EXTRACTED ROWS:", extracted['rows'])
    client.post('/api/onboarding/confirm', json={'upload_id': extracted['upload_id'], 'rows': extracted['rows']}, headers=headers)
    # Step 4: finance
    client.post('/onboarding', data={'step': 4, 'csrf': 'test-csrf', 'allowance_amount': '1000', 'allowance_frequency': 'Weekly'})

    # Step 5: review
    res = client.get('/onboarding?step=5')
    assert res.status_code == 200
    html = res.data.decode('utf-8')
    assert 'calendar-viewport' in html
    assert 'Your confirmed weekly schedule' in html
    assert 'CPE 201' in html
    assert '8 am - 10 am' in html
    assert 'Calendar view' in html
    assert 'List view' in html


def test_dashboard_schedule_renders_calendar_component(signed):
    from app.services.v2_store import read_state
    # Add a class session with schemaVersion=2 so schedule view is not empty
    store = signed.application.extensions['store']
    store.add('alice', 'subjects', {'id': 'sub-intro', 'subjectCode': 'CS 101', 'subjectName': 'Intro to CS', 'schemaVersion': 2})
    store.add('alice', 'classSessions', {'id': 'cs-1', 'subjectId': 'sub-intro', 'dayOfWeek': 'Monday', 'startTime': '09:00', 'endTime': '11:00', 'room': 'RM 101', 'schemaVersion': 2})

    res = signed.get('/app/schedule')
    assert res.status_code == 200
    html = res.data.decode('utf-8')
    assert 'calendar-viewport' in html
    assert 'CS 101' in html
    assert '9 am - 11 am' in html
