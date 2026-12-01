"""Comprehensive regression tests for Smart Commute, Overview, 12h time format, and notifications."""
from datetime import datetime
from zoneinfo import ZoneInfo
import pytest
from app import create_app
from app.services.calendar_service import format_time_ampm
from app.services.commute_service import (
    build_smart_commute,
    confirm_campus_location,
    resolve_campus_location,
    save_commute_prefs,
    validate_coordinates,
)
from app.services.schema_service import normalize

MANILA = ZoneInfo('Asia/Manila')


def test_global_12h_ampm_time_formatting():
    assert format_time_ampm('07:00') == '7:00 AM'
    assert format_time_ampm('12:00') == '12:00 PM'
    assert format_time_ampm('14:00') == '2:00 PM'
    assert format_time_ampm('15:00') == '3:00 PM'
    assert format_time_ampm('17:00') == '5:00 PM'
    assert format_time_ampm('19:00') == '7:00 PM'
    assert format_time_ampm('00:00') == '12:00 AM'
    assert format_time_ampm('14:00', use_24h=True) == '14:00'


def test_campus_lookup_selection_and_invalid_coords():
    state = normalize({})
    prof_alangilan = {'school_id': 'ched-04071', 'campus_id': 'batstateu-alangilan', 'school': 'Batangas State University', 'campus': 'Alangilan Campus'}
    prof_borbon = {'school_id': 'ched-04071', 'campus_id': 'batstateu-pablo-borbon', 'school': 'Batangas State University', 'campus': 'Pablo Borbon Campus'}
    prof_unknown = {'school_id': 'other', 'campus_id': 'unknown-c', 'school': 'Other Univ', 'campus': 'Unknown Campus'}

    c_alang = resolve_campus_location(None, prof_alangilan, state)
    c_borb = resolve_campus_location(None, prof_borbon, state)
    c_unk = resolve_campus_location(None, prof_unknown, state)

    assert c_alang['verification_status'] == 'verified'
    assert c_borb['verification_status'] == 'verified'
    assert c_alang['latitude'] != c_borb['latitude']
    assert c_unk['verification_status'] == 'needs_confirmation' and c_unk['latitude'] is None

    with pytest.raises(ValueError):
        validate_coordinates(95.0, 121.0)
    with pytest.raises(ValueError):
        validate_coordinates(13.7, 121.0, accuracy=-5)

    # Confirming missing campus coordinates persists them
    confirm_campus_location(None, prof_unknown, state, {'latitude': 14.5, 'longitude': 121.0})
    c_unk_after = resolve_campus_location(None, prof_unknown, state)
    assert c_unk_after['verification_status'] == 'confirmed' and c_unk_after['latitude'] == 14.5


def test_next_class_online_cancelled_vicinity_and_departure(monkeypatch):
    state = normalize({})
    state['subjects']['s1'] = {'id': 's1', 'subjectCode': 'CPE 202', 'subjectName': 'Computer Org'}
    state['classSessions']['c1'] = {
        'id': 'c1', 'subjectId': 's1', 'dayOfWeek': 'Tuesday',
        'startTime': '14:00', 'endTime': '16:00', 'room': 'RM201', 'timezone': 'Asia/Manila',
    }
    state['classSessions']['c_online'] = {
        'id': 'c_online', 'subjectId': 's1', 'dayOfWeek': 'Tuesday',
        'startTime': '13:00', 'endTime': '14:00', 'room': 'ONLINE', 'timezone': 'Asia/Manila',
    }
    prof = {'school_id': 'ched-04071', 'campus_id': 'batstateu-alangilan', 'school': 'BatStateU', 'campus': 'Alangilan Campus'}
    now = datetime(2026, 12, 1, 12, 30, tzinfo=MANILA)  # Tuesday 12:30 PM

    # 1:00 PM online class comes first -> online_class status, no physical commute
    sc_online = build_smart_commute(state, prof, now=now)
    assert sc_online['isOnline'] is True and sc_online['status'] == 'online_class'

    # Cancel 1:00 PM online class -> 2:00 PM RM201 class becomes next
    state['classSessions']['c_online']['cancelledDates'] = ['2026-12-01']
    monkeypatch.setenv('GOOGLE_MAPS_API_KEY', 'test-key')
    monkeypatch.setattr('app.services.commute_service.fetch_google_route', lambda o, d, m: {
        'configured': True, 'ok': True, 'distanceMeters': 5400,
        'durationMinutes': 35, 'staticMinutes': 25, 'trafficDelayMinutes': 10,
        'updatedAt': now.isoformat(),
    })
    save_commute_prefs(state, {'locationEnabled': True, 'bufferMinutes': 15, 'travelMode': 'driving'})

    sc = build_smart_commute(state, prof, now=now, location={'latitude': 13.75, 'longitude': 121.05, 'accuracy': 20})
    assert sc['hasNextClass'] is True and sc['isOnline'] is False
    assert sc['recommendedDepartureLabel'] == '1:10 PM'  # 2:00 PM - 35m - 15m
    assert sc['etaAtRecommendedLabel'] == '1:45 PM'
    assert sc['etaIfLeavingNowLabel'] == '1:05 PM'
    assert sc['trafficDelayMinutes'] == 10

    # Notification deduplication: calling again does not duplicate alerts
    count_before = len(sc['notifications'])
    sc2 = build_smart_commute(state, prof, now=now, location={'latitude': 13.75, 'longitude': 121.05, 'accuracy': 20})
    assert len(sc2['notifications']) == count_before

    # Late arrival detection (at 1:35 PM, 35m travel -> 2:10 PM > 2:00 PM)
    now_late = datetime(2026, 12, 1, 13, 35, tzinfo=MANILA)
    sc_late = build_smart_commute(state, prof, now=now_late, location={'latitude': 13.75, 'longitude': 121.05, 'accuracy': 20})
    assert sc_late['status'] == 'at_risk_late' and sc_late['lateByMinutes'] == 10

    # Campus vicinity detection (near 13.7844, 121.0744)
    sc_at = build_smart_commute(state, prof, now=now, location={'latitude': 13.7844, 'longitude': 121.0744, 'accuracy': 15})
    assert sc_at['status'] == 'at_campus' and sc_at['atCampus'] is True

    # Routing failure fallback preserves cached duration
    monkeypatch.setattr('app.services.commute_service.fetch_google_route', lambda o, d, m: {'configured': True, 'error': 'Timeout'})
    sc_fail = build_smart_commute(state, prof, now=now, location={'latitude': 13.75, 'longitude': 121.05, 'accuracy': 20}, force_refresh=True)
    assert sc_fail['providerStatus'] == 'stale_fallback' and sc_fail['travelMinutes'] == 35


def test_chronological_sorting_and_nav_removal(tmp_path):
    cfg = {'TESTING': True, 'SECRET_KEY': 'test', 'DATABASE': str(tmp_path / 'sc.sqlite'), 'PRODUCTION': False}
    app = create_app(cfg)
    store = app.extensions['store']
    store.save_profile('alice', {'onboarding_complete': True, 'email': 'alice@example.com', 'school_id': 'ched-04071', 'campus_id': 'batstateu-alangilan', 'campus': 'Alangilan Campus'})
    # Insert 5:00 PM before 3:00 PM on today's weekday
    today_day = datetime.now(MANILA).strftime('%A')
    store.add('alice', 'subjects', {'id': 's1', 'subjectCode': 'CPE 202', 'subjectName': 'Logic', 'schemaVersion': 2})
    store.add('alice', 'classSessions', {'subjectId': 's1', 'dayOfWeek': today_day, 'startTime': '17:00', 'endTime': '19:00', 'room': 'RM2', 'schemaVersion': 2})
    store.add('alice', 'classSessions', {'subjectId': 's1', 'dayOfWeek': today_day, 'startTime': '15:00', 'endTime': '17:00', 'room': 'RM1', 'schemaVersion': 2})

    client = app.test_client()
    with client.session_transaction() as sess:
        sess.update(uid='alice', csrf='csrf-a')

    html = client.get('/app').data.decode('utf-8')
    assert 'Commute Planner' not in html
    assert 'smart-commute' in html
    # 3:00 PM must appear before 5:00 PM in Schedule chronological listing
    sched_html = client.get('/app/schedule').data.decode('utf-8')
    assert sched_html.index('3:00 PM') < sched_html.index('5:00 PM')


def test_active_commute_session_lifecycle_persistence_and_guards(tmp_path):
    from app.services.commute_service import (
        cancel_commute_session,
        complete_commute_session,
        get_active_commute_session,
        start_commute_session,
        update_commute_session,
    )

    cfg = {'TESTING': True, 'SECRET_KEY': 'test', 'DATABASE': str(tmp_path / 'cs.sqlite'), 'PRODUCTION': False}
    app = create_app(cfg)
    store = app.extensions['store']
    store.save_profile('alice', {'onboarding_complete': True, 'email': 'alice@example.com', 'school_id': 'ched-04071', 'campus_id': 'batstateu-alangilan', 'campus': 'Alangilan Campus'})
    store.save_profile('bob', {'onboarding_complete': True, 'email': 'bob@example.com'})

    # Schedule a class tomorrow so next_classes always finds it
    from datetime import timedelta
    tomorrow_day = (datetime.now(MANILA) + timedelta(days=1)).strftime('%A')
    sub_id = store.add('alice', 'subjects', {'subjectCode': 'ENGG 104', 'subjectName': 'Econ', 'schemaVersion': 2})
    store.add('alice', 'classSessions', {'subjectId': sub_id, 'dayOfWeek': tomorrow_day, 'startTime': '15:00', 'endTime': '17:00', 'room': 'RM202', 'schemaVersion': 2})

    client = app.test_client()
    with client.session_transaction() as sess:
        sess.update(uid='alice', csrf='csrf-a')

    # Start commute session via API
    r_start = client.post('/api/v2/commute/start', json={'latitude': 13.75, 'longitude': 121.05, 'accuracy': 20}, headers={'X-CSRF-Token': 'csrf-a'})
    assert r_start.status_code == 200
    assert r_start.json['duplicate'] is False
    sess_id = r_start.json['session']['id']
    assert r_start.json['session']['status'] == 'in_progress'

    # Repeated click prevents duplicate session
    r_dup = client.post('/api/v2/commute/start', json={}, headers={'X-CSRF-Token': 'csrf-a'})
    assert r_dup.status_code == 200
    assert r_dup.json['duplicate'] is True
    assert r_dup.json['session']['id'] == sess_id

    # Invalid occurrence rejected
    r_bad_occ = client.post('/api/v2/commute/start', json={'occurrenceKey': 'wrong:2026-12-01'}, headers={'X-CSRF-Token': 'csrf-a'})
    assert r_bad_occ.status_code == 400

    # Active session persists across app restart & renders active UI on /app
    restarted = create_app(cfg).test_client()
    with restarted.session_transaction() as sess:
        sess.update(uid='alice', csrf='csrf-a2')
    ov_html = restarted.get('/app').data.decode('utf-8')
    assert 'Commute in progress' in ov_html
    assert "I've arrived" in ov_html
    assert 'End commute' in ov_html

    # Update session location & mode
    r_upd = restarted.post('/api/v2/commute/update', json={'travelMode': 'walking', 'latitude': 13.76, 'longitude': 121.06, 'accuracy': 15}, headers={'X-CSRF-Token': 'csrf-a2'})
    assert r_upd.status_code == 200
    assert r_upd.json['session']['travelMode'] == 'walking'

    # Account isolation: Bob cannot complete Alice's session
    with restarted.session_transaction() as sess:
        sess.update(uid='bob', csrf='csrf-b')
    assert restarted.post('/api/v2/commute/arrive', json={'sessionId': sess_id}, headers={'X-CSRF-Token': 'csrf-b'}).status_code == 400

    # Complete arrival & verify idempotent duplicate /arrive and invalid cancel rejected
    with restarted.session_transaction() as sess:
        sess.update(uid='alice', csrf='csrf-a2')
    r_arr = restarted.post('/api/v2/commute/arrive', json={'sessionId': sess_id}, headers={'X-CSRF-Token': 'csrf-a2'})
    assert r_arr.status_code == 200 and r_arr.json['session']['status'] == 'arrived'
    r_dup = restarted.post('/api/v2/commute/arrive', json={'sessionId': sess_id}, headers={'X-CSRF-Token': 'csrf-a2'})
    assert r_dup.status_code == 200 and r_dup.json.get('duplicate') is True
    assert restarted.post('/api/v2/commute/cancel', json={'sessionId': sess_id}, headers={'X-CSRF-Token': 'csrf-a2'}).status_code == 400


def test_arrival_persistence_same_campus_reuse_undo_accuracy_and_rounding(tmp_path):
    from datetime import timedelta
    from app.routes.v2 import read_state
    from app.services import commute_service as cs

    cfg = {'TESTING': True, 'SECRET_KEY': 'test', 'DATABASE': str(tmp_path / 'cs_arr.sqlite'), 'PRODUCTION': False}
    app = create_app(cfg)
    store = app.extensions['store']
    directory = app.extensions.get('directory')
    profile = {
        'onboarding_complete': True,
        'email': 'alice@example.com',
        'school_id': 'ched-04071',
        'campus_id': 'batstateu-alangilan',
        'campus': 'Alangilan Campus',
    }
    store.save_profile('alice', profile)

    # Use today's weekday in Manila so Overview /app & build_smart_commute match
    now_real = datetime.now(MANILA)
    today_date = now_real.strftime('%Y-%m-%d')
    today_day = now_real.strftime('%A')
    tomorrow_dt = now_real + timedelta(days=1)
    tomorrow_day = tomorrow_dt.strftime('%A')

    # Pick fixed_now = today 09:15 Manila
    fixed_now = now_real.replace(hour=9, minute=15, second=0, microsecond=0)

    s1 = store.add('alice', 'subjects', {'subjectCode': 'CS101', 'subjectName': 'Intro to CS', 'schemaVersion': 2})
    s2 = store.add('alice', 'subjects', {'subjectCode': 'CS102', 'subjectName': 'Data Structures', 'schemaVersion': 2})
    s3 = store.add('alice', 'subjects', {'subjectCode': 'CS201', 'subjectName': 'Operating Systems', 'schemaVersion': 2})

    # CS101 in progress (08:30 - 10:00) today & tomorrow
    store.add('alice', 'classSessions', {'subjectId': s1, 'dayOfWeek': today_day, 'startTime': '08:30', 'endTime': '10:00', 'room': 'RM101', 'schemaVersion': 2})
    store.add('alice', 'classSessions', {'subjectId': s1, 'dayOfWeek': tomorrow_day, 'startTime': '08:30', 'endTime': '10:00', 'room': 'RM101', 'schemaVersion': 2})
    # CS102 upcoming today (10:30 - 12:00)
    store.add('alice', 'classSessions', {'subjectId': s2, 'dayOfWeek': today_day, 'startTime': '10:30', 'endTime': '12:00', 'room': 'RM102', 'schemaVersion': 2})

    # 1) Location accuracy > 150m (212m) at campus coords must NOT trigger auto-arrival
    state = read_state(store, 'alice')
    campus = cs.resolve_campus_location(directory, profile, state)
    sc_low_acc = cs.build_smart_commute(
        state, profile, directory,
        location={'latitude': campus['latitude'], 'longitude': campus['longitude'], 'accuracy': 212.0},
        now=fixed_now,
    )
    assert sc_low_acc['status'] != 'arrived'
    assert sc_low_acc['locationState'] == 'low_accuracy'

    # 2) Start commute via HTTP API for next upcoming class (tomorrow 08:30), arrive, verify /app HTML, and undo
    client = app.test_client()
    with client.session_transaction() as sess:
        sess.update(uid='alice', csrf='csrf-a')

    r_start = client.post('/api/v2/commute/start', json={
        'latitude': 13.75, 'longitude': 121.05, 'accuracy': 20,
    }, headers={'X-CSRF-Token': 'csrf-a'})
    assert r_start.status_code == 200
    sess_id = r_start.json['session']['id']

    r_arr = client.post('/api/v2/commute/arrive', json={'sessionId': sess_id}, headers={'X-CSRF-Token': 'csrf-a'})
    assert r_arr.status_code == 200
    assert r_arr.json['session']['status'] == 'arrived'

    restarted = app.test_client()
    with restarted.session_transaction() as sess:
        sess.update(uid='alice', csrf='csrf-a2')
    html = restarted.get('/app').data.decode('utf-8')
    assert 'Arrived at Campus' in html
    assert 'id="sc-start-trip"' not in html

    # Undo arrival via HTTP API reverts arrived session to cancelled
    r_undo = restarted.post('/api/v2/commute/undo-arrival', json={'sessionId': sess_id}, headers={'X-CSRF-Token': 'csrf-a2'})
    assert r_undo.status_code == 200
    assert r_undo.json['session']['status'] == 'cancelled'

    # 3) Deterministic state-machine checks at fixed_now (09:15 today)
    state_unit = read_state(store, 'alice')
    res_start = cs.start_commute_session(state_unit, profile, directory, {
        'latitude': 13.75, 'longitude': 121.05, 'accuracy': 20,
    }, now=fixed_now)
    unit_sess_id = res_start['session']['id']
    cs.complete_commute_session(state_unit, {'sessionId': unit_sess_id}, now=fixed_now, profile=profile)

    sc_arrived = cs.build_smart_commute(state_unit, profile, directory, now=fixed_now)
    assert sc_arrived['status'] == 'arrived'
    assert sc_arrived['currentClass']['subjectCode'] == 'CS101'
    assert sc_arrived['arrivedSession']['id'] == unit_sess_id

    # 4) Same-day later class at SAME campus (CS103 at 11:00) reuses today's arrival
    s2b = store.add('alice', 'subjects', {'subjectCode': 'CS103', 'subjectName': 'Algorithms', 'schemaVersion': 2})
    store.add('alice', 'classSessions', {'subjectId': s2b, 'dayOfWeek': today_day, 'startTime': '11:00', 'endTime': '12:30', 'room': 'RM103', 'schemaVersion': 2})
    state_same = read_state(store, 'alice')
    state_same['commuteSessions'] = state_unit['commuteSessions']
    sc_same_campus = cs.build_smart_commute(state_same, profile, directory, now=now_real.replace(hour=10, minute=35, second=0, microsecond=0))
    assert sc_same_campus['status'] == 'already_at_campus_same_day'

    # 5) Tomorrow's recurring class on Main Campus does NOT inherit today's arrival
    tomorrow_morning = tomorrow_dt.replace(hour=7, minute=30, second=0, microsecond=0)
    sc_tomorrow = cs.build_smart_commute(state_same, profile, directory, now=tomorrow_morning)
    assert sc_tomorrow['status'] not in ('arrived', 'already_at_campus_same_day')

    # 6) Different-campus class (CS201 at 14:00 on Nasugbu Campus) requires a commute
    store.add('alice', 'classSessions', {'subjectId': s3, 'dayOfWeek': today_day, 'startTime': '14:00', 'endTime': '15:30', 'room': 'Annex-201', 'campusId': 'batstateu-nasugbu', 'campusName': 'Nasugbu Campus', 'schemaVersion': 2})
    state_diff = read_state(store, 'alice')
    state_diff['commuteSessions'] = state_unit['commuteSessions']
    sc_diff_campus = cs.build_smart_commute(state_diff, profile, directory, now=now_real.replace(hour=12, minute=45, second=0, microsecond=0))
    assert sc_diff_campus['status'] not in ('arrived', 'already_at_campus_same_day')

    # 7) Consistent lateness rounding: lateByMinutes == abs(arrivalMarginMinutes)
    late_now = now_real.replace(hour=14, minute=10, second=29, microsecond=0)
    sc_late = cs.build_smart_commute(state_diff, profile, directory, now=late_now)
    if sc_late.get('lateByMinutes') is not None and sc_late.get('arrivalMarginMinutes') is not None and sc_late['arrivalMarginMinutes'] < 0:
        assert sc_late['lateByMinutes'] == abs(sc_late['arrivalMarginMinutes'])

    # Start a new commute and cancel it
    r_start2 = restarted.post('/api/v2/commute/start', json={}, headers={'X-CSRF-Token': 'csrf-a2'})
    assert r_start2.status_code == 200
    sess2_id = r_start2.json['session']['id']
    r_can = restarted.post('/api/v2/commute/cancel', json={'sessionId': sess2_id}, headers={'X-CSRF-Token': 'csrf-a2'})
    assert r_can.status_code == 200 and r_can.json['session']['status'] == 'cancelled'


def test_header_offline_popover_and_no_permanent_footer(tmp_path):
    cfg = {'TESTING': True, 'SECRET_KEY': 'test', 'DATABASE': str(tmp_path / 'hdr.sqlite'), 'PRODUCTION': False}
    app = create_app(cfg)
    store = app.extensions['store']
    store.save_profile('alice', {'onboarding_complete': True, 'email': 'alice@example.com'})

    client = app.test_client()
    with client.session_transaction() as sess:
        sess.update(uid='alice', csrf='csrf-a')

    for route in ['/app', '/app/tasks', '/app/finances', '/app/grades', '/app/settings']:
        resp = client.get(route)
        assert resp.status_code == 200
        html = resp.data.decode('utf-8')
        assert 'id="sync-status"' in html
        assert 'id="sync-popover"' in html
        assert 'id="enable-offline"' in html
        # Permanent offline footer outside .app-layout must be gone
        assert '<div class="notice"><button type="button" id="enable-offline"' not in html


def test_commute_expense_linking_duplicate_guard_edit_void_and_rollback(tmp_path):
    from datetime import timedelta
    cfg = {'TESTING': True, 'SECRET_KEY': 'test', 'DATABASE': str(tmp_path / 'ce.sqlite'), 'PRODUCTION': False}
    app = create_app(cfg)
    store = app.extensions['store']
    store.save_profile('alice', {
        'onboarding_complete': True, 'email': 'alice@example.com',
        'school_id': 'ched-04071', 'campus_id': 'batstateu-alangilan', 'campus': 'Alangilan Campus',
    })
    store.save_profile('bob', {'onboarding_complete': True, 'email': 'bob@example.com'})

    now_real = datetime.now(MANILA)
    tomorrow_day = (now_real + timedelta(days=1)).strftime('%A')
    day2 = (now_real + timedelta(days=2)).strftime('%A')
    sub = store.add('alice', 'subjects', {'subjectCode': 'CPE 202', 'subjectName': 'Logic', 'schemaVersion': 2})
    store.add('alice', 'classSessions', {'subjectId': sub, 'dayOfWeek': tomorrow_day, 'startTime': '09:00', 'endTime': '11:00', 'room': 'RM1', 'schemaVersion': 2})
    store.add('alice', 'classSessions', {'subjectId': sub, 'dayOfWeek': day2, 'startTime': '09:00', 'endTime': '11:00', 'room': 'RM1', 'schemaVersion': 2})

    client = app.test_client()
    with client.session_transaction() as sess:
        sess.update(uid='alice', csrf='csrf-a')

    # Create GCash wallet with PHP 100.00 and a PHP 20.00 transportation budget
    r_acct = client.post('/api/v2/accounts', json={'name': 'GCash', 'type': 'ewallet', 'openingBalance': '100.00'}, headers={'X-CSRF-Token': 'csrf-a'})
    assert r_acct.status_code == 200
    acct_id = r_acct.json['id']
    today_str = now_real.strftime('%Y-%m-%d')
    end_str = (now_real + timedelta(days=30)).strftime('%Y-%m-%d')
    r_bud = client.post('/api/v2/budgets', json={
        'name': 'Transit Cap', 'limit': '20.00', 'startDate': today_str, 'endDate': end_str,
        'categoryIds': ['expense-transportation'], 'accountIds': [acct_id],
    }, headers={'X-CSRF-Token': 'csrf-a'})
    assert r_bud.status_code == 200

    # Start commute & arrive
    r_start = client.post('/api/v2/commute/start', json={'latitude': 13.75, 'longitude': 121.05, 'accuracy': 20}, headers={'X-CSRF-Token': 'csrf-a'})
    assert r_start.status_code == 200
    sess_id = r_start.json['session']['id']
    r_arr = client.post('/api/v2/commute/arrive', json={'sessionId': sess_id}, headers={'X-CSRF-Token': 'csrf-a'})
    assert r_arr.status_code == 200

    # 1) Insufficient balance -> 400 & commute NOT marked logged
    r_ins = client.post('/api/v2/transactions', json={
        'idempotencyKey': 'idem-ins-1', 'type': 'expense', 'categoryId': 'expense-transportation',
        'accountId': acct_id, 'amount': '200.00', 'date': today_str, 'commuteSessionId': sess_id,
    }, headers={'X-CSRF-Token': 'csrf-a'})
    assert r_ins.status_code == 400
    assert 'id="sc-open-expense-modal"' in client.get('/app').data.decode('utf-8')

    # 2) Budget warning guard -> 400 when enforceBudgetWarning=True without override
    r_bud_err = client.post('/api/v2/transactions', json={
        'idempotencyKey': 'idem-bud-1', 'type': 'expense', 'categoryId': 'expense-transportation',
        'accountId': acct_id, 'amount': '25.00', 'date': today_str, 'commuteSessionId': sess_id,
        'enforceBudgetWarning': True,
    }, headers={'X-CSRF-Token': 'csrf-a'})
    assert r_bud_err.status_code == 400

    # 3) Successful commute expense logging (PHP 25.00)
    r_ok = client.post('/api/v2/transactions', json={
        'idempotencyKey': 'idem-ok-1', 'type': 'expense', 'categoryId': 'expense-transportation',
        'accountId': acct_id, 'amount': '25.00', 'date': today_str, 'commuteSessionId': sess_id,
        'description': 'Jeepney to campus',
    }, headers={'X-CSRF-Token': 'csrf-a'})
    assert r_ok.status_code == 200
    tx_id = r_ok.json['id']

    # Verify Overview hides Log button and shows Transportation expense logged + Recent Activity
    restarted = app.test_client()
    with restarted.session_transaction() as sess:
        sess.update(uid='alice', csrf='csrf-a2')
    html = restarted.get('/app').data.decode('utf-8')
    assert 'Fare logged' in html
    assert '₱25.00' in html
    assert 'id="trip-details-modal"' in html
    assert f'/app/finances#tx-{tx_id}' in html
    assert 'id="sc-open-expense-modal"' not in html
    assert 'Transportation expense — ₱25.00' in html

    # 4) Idempotent retry succeeds without creating a second transaction; distinct key rejected as duplicate
    r_idem = restarted.post('/api/v2/transactions', json={
        'idempotencyKey': 'idem-ok-1', 'type': 'expense', 'categoryId': 'expense-transportation',
        'accountId': acct_id, 'amount': '25.00', 'date': today_str, 'commuteSessionId': sess_id,
        'description': 'Jeepney to campus',
    }, headers={'X-CSRF-Token': 'csrf-a2'})
    assert r_idem.status_code == 200 and r_idem.json['duplicate'] is True

    r_dup = restarted.post('/api/v2/transactions', json={
        'idempotencyKey': 'idem-dup-2', 'type': 'expense', 'categoryId': 'expense-transportation',
        'accountId': acct_id, 'amount': '25.00', 'date': today_str, 'commuteSessionId': sess_id,
    }, headers={'X-CSRF-Token': 'csrf-a2'})
    assert r_dup.status_code == 400

    # 5) Cross-user access prevention
    bob = app.test_client()
    with bob.session_transaction() as sess:
        sess.update(uid='bob', csrf='csrf-b')
    r_bob_acct = bob.post('/api/v2/accounts', json={'name': 'Cash', 'type': 'cash', 'openingBalance': '100.00'}, headers={'X-CSRF-Token': 'csrf-b'})
    bob_acct = r_bob_acct.json['id']
    r_cross = bob.post('/api/v2/transactions', json={
        'idempotencyKey': 'idem-bob-1', 'type': 'expense', 'categoryId': 'expense-transportation',
        'accountId': bob_acct, 'amount': '10.00', 'date': today_str, 'commuteSessionId': sess_id,
    }, headers={'X-CSRF-Token': 'csrf-b'})
    assert r_cross.status_code == 400

    # 6) Edit linked transaction -> Overview reflects updated amount (₱35.00)
    r_edit = restarted.post('/api/v2/transaction-revise', json={
        'id': tx_id, 'amount': '35.00',
    }, headers={'X-CSRF-Token': 'csrf-a2'})
    assert r_edit.status_code == 200
    assert '₱35.00' in restarted.get('/app').data.decode('utf-8')

    # 7) Void/delete linked transaction -> commute expense status resets & button reappears
    r_void = restarted.post('/api/v2/transaction-revise', json={
        'id': tx_id, 'delete': True,
    }, headers={'X-CSRF-Token': 'csrf-a2'})
    assert r_void.status_code == 200 and r_void.json['voided'] is True
    html_after_void = restarted.get('/app').data.decode('utf-8')
    assert 'id="sc-open-expense-modal"' in html_after_void
    assert 'Fare logged' not in html_after_void

    # 8) Re-log after voiding succeeds (PHP 30.00)
    r_relog = restarted.post('/api/v2/transactions', json={
        'idempotencyKey': 'idem-relog-1', 'type': 'expense', 'categoryId': 'expense-transportation',
        'accountId': acct_id, 'amount': '30.00', 'date': today_str, 'commuteSessionId': sess_id,
    }, headers={'X-CSRF-Token': 'csrf-a2'})
    assert r_relog.status_code == 200

    # 9) Different commute session can log its own separate transportation expense
    from app.services.commute_service import start_commute_session, complete_commute_session
    from app.routes.v2 import read_state
    with app.app_context():
        pass
    st_now = read_state(store, 'alice')
    day2_now = (now_real + timedelta(days=2)).replace(hour=7, minute=30, second=0, microsecond=0)
    # Create a separate arrived commute session for day2 via atomic()
    from app.services.v2_store import atomic
    alice_prof = store.profile('alice')
    def add_day2(s):
        res_s2 = start_commute_session(s, alice_prof, app.extensions.get('directory'), {'latitude': 13.75, 'longitude': 121.05, 'accuracy': 20}, now=day2_now)
        s2_id = res_s2['session']['id']
        complete_commute_session(s, {'sessionId': s2_id}, now=day2_now, profile=alice_prof)
        return s2_id
    sess2_id = atomic(store, 'alice', add_day2)

    r_s2_tx = restarted.post('/api/v2/transactions', json={
        'idempotencyKey': 'idem-s2-1', 'type': 'expense', 'categoryId': 'expense-transportation',
        'accountId': acct_id, 'amount': '25.00', 'date': today_str, 'commuteSessionId': sess2_id,
    }, headers={'X-CSRF-Token': 'csrf-a2'})
    assert r_s2_tx.status_code == 200


def test_mobile_ui_v2_shell_schedule_overview_and_tx_timestamps(tmp_path):
    from app.services.finance_service import overview as fin_overview
    from app.routes.v2 import read_state

    cfg = {'TESTING': True, 'SECRET_KEY': 'test', 'DATABASE': str(tmp_path / 'mv2.sqlite'), 'PRODUCTION': False}
    app = create_app(cfg)
    store = app.extensions['store']
    store.save_profile('alice', {'onboarding_complete': True, 'email': 'alice@example.com'})

    client = app.test_client()
    with client.session_transaction() as sess:
        sess.update(uid='alice', csrf='csrf-a')

    # 1) Mobile shell: More bottom sheet present, redundant Overview/Finances heading buttons removed, no CLASS IN PROGRESS card
    app_html = client.get('/app').data.decode('utf-8')
    assert 'id="mobile-more-sheet"' in app_html
    assert 'Tasks &amp; Deadlines' not in app_html
    assert 'CLASS IN PROGRESS' not in app_html

    fin_html = client.get('/app/finances').data.decode('utf-8')
    assert 'id="btn-add-transaction"' not in fin_html

    sched_html = client.get('/app/schedule').data.decode('utf-8')
    assert 'id="sched-agenda-panel"' in sched_html
    assert 'class="day-strip"' in sched_html
    assert 'id="class-detail-modal"' in sched_html

    # 2) Transaction effective timestamps, newest-first ordering, legacy missing time, and edit preservation
    r_acct = client.post('/api/v2/accounts', json={'name': 'Cash', 'type': 'cash', 'openingBalance': '500.00'}, headers={'X-CSRF-Token': 'csrf-a'})
    acct_id = r_acct.json['id']
    today_str = datetime.now(MANILA).strftime('%Y-%m-%d')

    # Same-day earlier transaction (9:00 AM) and later transaction (2:30 PM), plus backdated legacy (no time)
    r_t1 = client.post('/api/v2/transactions', json={
        'idempotencyKey': 'tx-m-1', 'type': 'expense', 'categoryId': 'expense-food',
        'accountId': acct_id, 'amount': '50.00', 'date': today_str,
        'occurredAt': f'{today_str}T09:00:00+08:00', 'description': 'Morning coffee',
    }, headers={'X-CSRF-Token': 'csrf-a'})
    assert r_t1.status_code == 200
    t1_id = r_t1.json['id']

    r_t2 = client.post('/api/v2/transactions', json={
        'idempotencyKey': 'tx-m-2', 'type': 'expense', 'categoryId': 'expense-transportation',
        'accountId': acct_id, 'amount': '24.00', 'date': today_str,
        'occurredAt': f'{today_str}T14:30:00+08:00', 'description': 'Afternoon jeepney',
    }, headers={'X-CSRF-Token': 'csrf-a'})
    assert r_t2.status_code == 200
    t2_id = r_t2.json['id']

    r_leg = client.post('/api/v2/transactions', json={
        'idempotencyKey': 'tx-m-leg', 'type': 'expense', 'categoryId': 'expense-food',
        'accountId': acct_id, 'amount': '80.00', 'date': '2025-10-01', 'description': 'Legacy lunch',
    }, headers={'X-CSRF-Token': 'csrf-a'})
    assert r_leg.status_code == 200
    leg_id = r_leg.json['id']

    st = read_state(store, 'alice')
    ov = fin_overview(st, datetime.now(MANILA).date(), store.profile('alice'))
    ids_in_order = [x['id'] for x in ov['recentTransactions']]
    assert ids_in_order == [t2_id, t1_id, leg_id]
    assert ov['recentTransactions'][0]['timeLabel'] == '2:30 PM'
    assert ov['recentTransactions'][1]['timeLabel'] == '9:00 AM'
    assert ov['recentTransactions'][2]['timeLabel'] == ''  # legacy backdated has no fabricated time

    # Edit T1 amount without changing date -> preserves original 9:00 AM occurredAt & ordering
    r_edit = client.post('/api/v2/transaction-revise', json={'id': t1_id, 'amount': '55.00'}, headers={'X-CSRF-Token': 'csrf-a'})
    assert r_edit.status_code == 200

    restarted = app.test_client()
    with restarted.session_transaction() as sess:
        sess.update(uid='alice', csrf='csrf-a2')
    st2 = read_state(store, 'alice')
    ov2 = fin_overview(st2, datetime.now(MANILA).date(), store.profile('alice'))
    assert [x['id'] for x in ov2['recentTransactions']] == [t2_id, t1_id, leg_id]
    assert ov2['recentTransactions'][1]['timeLabel'] == '9:00 AM'
    assert ov2['recentTransactions'][1]['amountCents'] == 5500


def test_v3_redesign_delete_terminology_and_module_views(tmp_path):
    cfg = {'TESTING': True, 'SECRET_KEY': 'test', 'DATABASE': str(tmp_path / 'v3.sqlite'), 'PRODUCTION': False}
    app = create_app(cfg)
    store = app.extensions['store']
    store.save_profile('alice', {'onboarding_complete': True, 'email': 'alice@example.com'})

    client = app.test_client()
    with client.session_transaction() as sess:
        sess.update(uid='alice', csrf='csrf-a')

    # Schedule: no duplicate #btn-add-class, has Manage Subjects modal & FAB sheet
    sched = client.get('/app/schedule').data.decode('utf-8')
    assert 'id="btn-add-class"' not in sched
    assert 'id="manage-subjects-modal"' in sched
    assert 'id="sched-add-sheet"' in sched

    # Tasks: Delete terminology, filter modal, trash modal, no Archived primary tab
    tasks = client.get('/app/tasks').data.decode('utf-8')
    assert 'id="task-filter-modal"' in tasks
    assert 'id="trash-modal"' in tasks
    assert 'data-tp-tab="completed"' in tasks
    assert 'data-tp-tab="archived"' not in tasks

    # Planner, AI, Analytics, Settings V3 views
    assert 'v3-progress-strip' in client.get('/app/planner').data.decode('utf-8')
    assert 'id="ai-chat-feed"' in client.get('/app/ai').data.decode('utf-8')
    assert 'id="an-panel-academics"' in client.get('/app/analytics').data.decode('utf-8')
    assert 'id="settings-commute-modal"' in client.get('/app/settings').data.decode('utf-8')

    # duration_hm filter formatting
    dur = app.jinja_env.filters['duration_hm']
    assert dur(81) == '1h 21m'
    assert dur(45) == '45m'
    assert dur(120) == '2h'

    # Explicit legacy transportation expense reconciliation (/api/v2/commute/link-expense)
    from datetime import timedelta
    tomorrow_day = (datetime.now(MANILA) + timedelta(days=1)).strftime('%A')
    sub = store.add('alice', 'subjects', {'subjectCode': 'CPE 202', 'subjectName': 'Logic', 'schemaVersion': 2})
    store.add('alice', 'classSessions', {'subjectId': sub, 'dayOfWeek': tomorrow_day, 'startTime': '09:00', 'endTime': '11:00', 'room': 'RM1', 'schemaVersion': 2})
    r_acct = client.post('/api/v2/accounts', json={'name': 'GCash', 'type': 'ewallet', 'openingBalance': '500.00'}, headers={'X-CSRF-Token': 'csrf-a'})
    acct_id = r_acct.json['id']
    today_str = datetime.now(MANILA).strftime('%Y-%m-%d')
    # Unlinked transportation expense + unlinked food expense
    r_tx_tr = client.post('/api/v2/transactions', json={
        'idempotencyKey': 'leg-tr-1', 'type': 'expense', 'categoryId': 'expense-transportation',
        'accountId': acct_id, 'amount': '24.00', 'date': today_str, 'description': 'Legacy fare',
    }, headers={'X-CSRF-Token': 'csrf-a'})
    r_tx_fd = client.post('/api/v2/transactions', json={
        'idempotencyKey': 'leg-fd-1', 'type': 'expense', 'categoryId': 'expense-food',
        'accountId': acct_id, 'amount': '50.00', 'date': today_str, 'description': 'Lunch',
    }, headers={'X-CSRF-Token': 'csrf-a'})
    sess_id = client.post('/api/v2/commute/start', json={'latitude': 13.75, 'longitude': 121.05, 'accuracy': 20}, headers={'X-CSRF-Token': 'csrf-a'}).json['session']['id']
    client.post('/api/v2/commute/arrive', json={'sessionId': sess_id}, headers={'X-CSRF-Token': 'csrf-a'})

    # Non-transportation expense rejected
    assert client.post('/api/v2/commute/link-expense', json={'sessionId': sess_id, 'transactionId': r_tx_fd.json['id']}, headers={'X-CSRF-Token': 'csrf-a'}).status_code == 400
    # Valid explicit link succeeds & Overview shows Fare logged · ₱24.00
    r_link = client.post('/api/v2/commute/link-expense', json={'sessionId': sess_id, 'transactionId': r_tx_tr.json['id']}, headers={'X-CSRF-Token': 'csrf-a'})
    assert r_link.status_code == 200
    ov_html = client.get('/app').data.decode('utf-8')
    assert 'Fare logged · ₱24.00' in ov_html
    assert 'id="sc-open-expense-modal"' not in ov_html

    # P4 & P5: Duplicate arrival deduplication + UTC vs +08:00 Recent Activity ordering
    from app.services.workspace_service import _build_recent_activity
    from app.routes.v2 import read_state
    st = read_state(store, 'alice')
    st['commuteSessions']['dup-1'] = {
        'id': 'dup-1', 'occurrenceKey': 'occ-dup', 'status': 'completed',
        'campusName': 'Alangilan Dup', 'subjectCode': 'CPE 202',
        'arrivedAt': '2026-12-01T14:50:14+08:00',
    }
    st['commuteSessions']['dup-2'] = {
        'id': 'dup-2', 'occurrenceKey': 'occ-dup', 'status': 'completed',
        'campusName': 'Alangilan Dup', 'subjectCode': 'CPE 202',
        'arrivedAt': '2026-12-01T14:50:20+08:00',
    }
    st['transactions'][r_tx_tr.json['id']]['occurredAt'] = ''
    st['transactions'][r_tx_tr.json['id']]['createdAt'] = '2026-12-01T06:52:36+00:00'  # 14:52:36+08:00
    data_list = {k: list(v.values()) for k, v in st.items()}
    act = _build_recent_activity(st, data_list, datetime(2026, 12, 1, 15, 0, tzinfo=MANILA), False)
    arr_items = [x for x in act if x['title'] == 'Arrived at Alangilan Dup']
    assert len(arr_items) == 1
    tx_idx = next(i for i, x in enumerate(act) if 'Transportation expense — ₱24.00' in x['title'])
    arr_idx = next(i for i, x in enumerate(act) if x['title'] == 'Arrived at Alangilan Dup')
    assert tx_idx < arr_idx  # 2:52 PM UTC (+00:00) sorts ABOVE 2:50 PM (+08:00)

    # short_date filter
    sd = app.jinja_env.filters['short_date']
    assert sd(today_str) == 'Today'
    assert sd((datetime.now(MANILA) + timedelta(days=1)).strftime('%Y-%m-%d')) == 'Tomorrow'

