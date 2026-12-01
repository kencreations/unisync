"""Smart commute engine: automatic campus resolution, next-class detection,
traffic-aware routing, departure calculation, and deduplicated notifications.
"""
from datetime import datetime, date, time, timedelta, timezone
from math import asin, cos, radians, sin, sqrt
import os
from zoneinfo import ZoneInfo
import requests

from app.algorithms.core import number
from app.services.calendar_service import format_time_ampm
from app.services.finance_service import money
from app.services.subject_service import string
from app.services.v2_store import get_active, identifier, now as iso_now, stamp

MODES = ['Walking', 'Bicycle', 'Jeepney', 'Tricycle', 'Bus', 'Train', 'Motorcycle taxi', 'Private vehicle', 'Combination']

SMART_MODES = {
    'walking': {'label': 'Walking', 'google': 'WALK'},
    'driving': {'label': 'Private car', 'google': 'DRIVE'},
    'motorcycle': {'label': 'Motorcycle', 'google': 'TWO_WHEELER'},
    'transit': {'label': 'Public transportation', 'google': 'TRANSIT'},
    'bicycle': {'label': 'Bicycle', 'google': 'BICYCLE'},
    'custom': {'label': 'Custom commute', 'google': None},
}

VERIFIED_CAMPUS_COORDS = {
    'batstateu-alangilan': {
        'latitude': 13.7844,
        'longitude': 121.0744,
        'formatted_address': 'Batangas State University - Alangilan Campus, Batangas City, Batangas',
        'geo_source': 'verified_campus_directory',
        'verification_status': 'verified',
    },
    'batstateu-pablo-borbon': {
        'latitude': 13.7547,
        'longitude': 121.0528,
        'formatted_address': 'Batangas State University - Pablo Borbon Campus, Rizal Ave, Batangas City',
        'geo_source': 'verified_campus_directory',
        'verification_status': 'verified',
    },
}


def departure(class_date, start_time, zone, minutes, buffer):
    local = datetime.combine(date.fromisoformat(class_date), time.fromisoformat(start_time), ZoneInfo(zone))
    # A nonexistent local wall time cannot be used; ambiguous times require explicit correction.
    utc = local.astimezone(timezone.utc)
    if utc.astimezone(ZoneInfo(zone)).replace(tzinfo=None) != local.replace(tzinfo=None):
        raise ValueError('Class time does not exist across this daylight-saving transition.')
    if local.replace(fold=1).utcoffset() != local.utcoffset():
        raise ValueError('Class time is ambiguous across this daylight-saving transition. Choose a non-ambiguous time.')
    depart = (utc - timedelta(minutes=number(minutes, 0, 600) + number(buffer, 0, 180))).astimezone(ZoneInfo(zone))
    return {'classStart': local.isoformat(), 'departure': depart.isoformat(), 'approximate': True}


def next_classes(state, now):
    result = []
    for item in state['classSessions'].values():
        if item.get('archivedAt') or item.get('status') == 'cancelled':
            continue
        zone = ZoneInfo(item.get('timezone', 'Asia/Manila'))
        local = now.astimezone(zone)
        cancelled_dates = set(item.get('cancelledDates') or [])
        for offset in range(15):
            day = local.date() + timedelta(days=offset)
            day_iso = day.isoformat()
            if day.strftime('%A') != item['dayOfWeek']:
                continue
            if day_iso in cancelled_dates:
                continue
            if item.get('effectiveStartDate') and day_iso < item['effectiveStartDate']:
                continue
            if item.get('effectiveEndDate') and day_iso > item['effectiveEndDate']:
                continue
            start = datetime.combine(day, time.fromisoformat(item['startTime']), zone)
            end = datetime.combine(day, time.fromisoformat(item['endTime']), zone)
            if start > now:
                subj = state['subjects'].get(item.get('subjectId', ''), {})
                result.append(dict(
                    item,
                    subjectName=subj.get('subjectName', item.get('subjectName', 'Class')),
                    subjectCode=subj.get('subjectCode', item.get('subjectCode', '')),
                    date=day_iso,
                    startsAt=start.isoformat(),
                    endsAt=end.isoformat(),
                ))
                break
    return sorted(result, key=lambda x: datetime.fromisoformat(x['startsAt']))


def save_route(state, data):
    key = identifier(data.get('id'))
    origin = data.get('originId')
    destination = data.get('destinationId')
    get_active(state, 'savedLocations', origin)
    get_active(state, 'savedLocations', destination)
    mode = data.get('mode')
    if mode not in MODES:
        raise ValueError('Choose a transport mode.')
    state['commuteRoutes'][key] = dict(stamp(dict(
        name=string(data, 'name', True),
        originId=origin,
        destinationId=destination,
        mode=mode,
        minutes=int(number(data.get('minutes'), 1, 600)),
        buffer=int(number(data.get('buffer', 15), 0, 180)),
        fareCents=money(data.get('fare', 0)),
        notes=string(data, 'notes', limit=1000),
    ), state['commuteRoutes'].get(key)), id=key)
    return {'id': key}


def estimate(state, data):
    route = get_active(state, 'commuteRoutes', data.get('routeId'))
    session = get_active(state, 'classSessions', data.get('sessionId'))
    day = date.fromisoformat(data.get('date', ''))
    if day.strftime('%A') != session['dayOfWeek']:
        raise ValueError('This class is not scheduled on that day.')
    if (session.get('effectiveStartDate') and day.isoformat() < session['effectiveStartDate']) or (
        session.get('effectiveEndDate') and day.isoformat() > session['effectiveEndDate']
    ):
        raise ValueError('Class is outside its effective date range.')
    result = departure(day.isoformat(), session['startTime'], session['timezone'], route['minutes'], route['buffer'])
    return dict(result, routeId=route['id'], sessionId=session['id'], date=day.isoformat(), fareCents=route['fareCents'], minutes=route['minutes'], mode=route['mode'])


def haversine_meters(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371000.0
    dlat = radians(lat2 - lat1)
    dlon = radians(lon2 - lon1)
    a = sin(dlat / 2) ** 2 + cos(radians(lat1)) * cos(radians(lat2)) * sin(dlon / 2) ** 2
    return 2 * r * asin(sqrt(a))


def validate_coordinates(lat, lng, accuracy=None) -> dict:
    try:
        lat_f = float(lat)
        lng_f = float(lng)
    except (TypeError, ValueError):
        raise ValueError('Invalid latitude or longitude.')
    if not (-90.0 <= lat_f <= 90.0 and -180.0 <= lng_f <= 180.0):
        raise ValueError('Coordinates are out of valid geographic range.')
    acc_f = None
    if accuracy is not None and accuracy != '':
        acc_f = float(accuracy)
        if acc_f < 0:
            raise ValueError('Location accuracy cannot be negative.')
    return {'latitude': round(lat_f, 6), 'longitude': round(lng_f, 6), 'accuracy': acc_f}


def get_commute_prefs(state: dict, profile: dict) -> dict:
    stored = state.get('userSettings', {}).get('commute-prefs', {})
    return {
        'enabled': stored.get('enabled', True),
        'locationEnabled': stored.get('locationEnabled', False),
        'travelMode': stored.get('travelMode', 'transit'),
        'bufferMinutes': int(stored.get('bufferMinutes', 15)),
        'prepReminderMinutes': int(stored.get('prepReminderMinutes', 15)),
        'classReminderMinutes': int(stored.get('classReminderMinutes', 120)),
        'manualMinutes': int(stored.get('manualMinutes', 30)),
        'estimatedFareCents': int(stored.get('estimatedFareCents', 0)),
        'liveTrafficEnabled': stored.get('liveTrafficEnabled', True),
        'notificationsEnabled': stored.get('notificationsEnabled', True),
        'homeLabel': stored.get('homeLabel', ''),
        'homeLat': stored.get('homeLat'),
        'homeLng': stored.get('homeLng'),
        'timeFormat': profile.get('time_format', '12h'),
        'confirmedCampus': stored.get('confirmedCampus'),
        'activeTripSessionId': stored.get('activeTripSessionId', ''),
    }


def save_commute_prefs(state: dict, data: dict) -> dict:
    old = state.get('userSettings', {}).get('commute-prefs', {})
    mode = data.get('travelMode', old.get('travelMode', 'transit'))
    if mode not in SMART_MODES:
        raise ValueError('Choose a supported travel mode.')
    buffer_m = int(number(data.get('bufferMinutes', old.get('bufferMinutes', 15)), 0, 180))
    prep_m = int(number(data.get('prepReminderMinutes', old.get('prepReminderMinutes', 15)), 5, 120))
    class_m = int(number(data.get('classReminderMinutes', old.get('classReminderMinutes', 120)), 15, 360))
    manual_m = int(number(data.get('manualMinutes', old.get('manualMinutes', 30)), 1, 600))
    fare_c = money(data.get('estimatedFare', old.get('estimatedFareCents', 0) / 100))

    home_lat = old.get('homeLat')
    home_lng = old.get('homeLng')
    if data.get('homeLat') not in (None, '') and data.get('homeLng') not in (None, ''):
        coords = validate_coordinates(data['homeLat'], data['homeLng'])
        home_lat, home_lng = coords['latitude'], coords['longitude']

    payload = {
        'enabled': bool(data.get('enabled', old.get('enabled', True))),
        'locationEnabled': bool(data.get('locationEnabled', old.get('locationEnabled', False))),
        'travelMode': mode,
        'bufferMinutes': buffer_m,
        'prepReminderMinutes': prep_m,
        'classReminderMinutes': class_m,
        'manualMinutes': manual_m,
        'estimatedFareCents': fare_c,
        'liveTrafficEnabled': bool(data.get('liveTrafficEnabled', old.get('liveTrafficEnabled', True))),
        'notificationsEnabled': bool(data.get('notificationsEnabled', old.get('notificationsEnabled', True))),
        'homeLabel': str(data.get('homeLabel', old.get('homeLabel', '')) or '').strip()[:160],
        'homeLat': home_lat,
        'homeLng': home_lng,
        'confirmedCampus': old.get('confirmedCampus'),
        'activeTripSessionId': str(data.get('activeTripSessionId', old.get('activeTripSessionId', '')) or ''),
    }
    state['userSettings']['commute-prefs'] = dict(stamp(payload, old), id='commute-prefs')
    return {'ok': True, 'prefs': payload}


def resolve_campus_location(directory_db, profile: dict, state: dict) -> dict:
    """Resolve the student's exact onboarding campus coordinates without fabricating unknown pins."""
    school_id = profile.get('school_id', '')
    campus_id = profile.get('campus_id', '')
    school_name = profile.get('school', '')
    campus_name = profile.get('campus', '')

    # 1. Check user-confirmed campus override in settings
    prefs = state.get('userSettings', {}).get('commute-prefs', {})
    confirmed = prefs.get('confirmedCampus')
    if confirmed and confirmed.get('campus_id') == campus_id and confirmed.get('latitude') is not None:
        return dict(confirmed, school_id=school_id, school_name=school_name, campus_name=campus_name)

    # 2. Check database campus_locations table
    if directory_db and campus_id:
        with directory_db.connect() as db:
            row = db.execute('SELECT * FROM campus_locations WHERE campus_id=?', (campus_id,)).fetchone()
            if row:
                return {
                    'campus_id': row['campus_id'],
                    'school_id': row['school_id'],
                    'school_name': school_name,
                    'campus_name': campus_name,
                    'latitude': row['latitude'],
                    'longitude': row['longitude'],
                    'formatted_address': row['formatted_address'],
                    'geo_source': row['geo_source'],
                    'verification_status': row['verification_status'],
                    'verified_at': row['verified_at'],
                }

    # 3. Check verified directory coordinates
    if campus_id in VERIFIED_CAMPUS_COORDS:
        v = VERIFIED_CAMPUS_COORDS[campus_id]
        return {
            'campus_id': campus_id,
            'school_id': school_id,
            'school_name': school_name,
            'campus_name': campus_name,
            'latitude': v['latitude'],
            'longitude': v['longitude'],
            'formatted_address': v['formatted_address'],
            'geo_source': v['geo_source'],
            'verification_status': v['verification_status'],
            'verified_at': '2026-12-01',
        }

    # 4. Unverified / missing coordinates — never fabricate!
    return {
        'campus_id': campus_id,
        'school_id': school_id,
        'school_name': school_name,
        'campus_name': campus_name,
        'latitude': None,
        'longitude': None,
        'formatted_address': f'{school_name} - {campus_name}'.strip(' -'),
        'geo_source': 'none',
        'verification_status': 'needs_confirmation',
        'verified_at': '',
    }


def confirm_campus_location(directory_db, profile: dict, state: dict, data: dict) -> dict:
    coords = validate_coordinates(data.get('latitude'), data.get('longitude'))
    campus_id = data.get('campus_id') or profile.get('campus_id', '')
    school_id = data.get('school_id') or profile.get('school_id', '')
    addr = str(data.get('formatted_address') or f"{profile.get('school','')} {profile.get('campus','')}".strip()).strip()[:300]
    ts = iso_now()

    if directory_db and campus_id:
        with directory_db.connect() as db:
            db.execute(
                'INSERT INTO campus_locations VALUES(?,?,?,?,?,?,?,?) ON CONFLICT(campus_id) DO UPDATE SET school_id=excluded.school_id,latitude=excluded.latitude,longitude=excluded.longitude,formatted_address=excluded.formatted_address,geo_source=excluded.geo_source,verification_status=excluded.verification_status,verified_at=excluded.verified_at',
                (campus_id, school_id, coords['latitude'], coords['longitude'], addr, 'user_confirmed', 'confirmed', ts),
            )

    old_prefs = state.get('userSettings', {}).get('commute-prefs', {})
    old_prefs['confirmedCampus'] = {
        'campus_id': campus_id,
        'school_id': school_id,
        'latitude': coords['latitude'],
        'longitude': coords['longitude'],
        'formatted_address': addr,
        'geo_source': 'user_confirmed',
        'verification_status': 'confirmed',
        'verified_at': ts,
    }
    state['userSettings']['commute-prefs'] = dict(stamp(old_prefs, old_prefs), id='commute-prefs')
    return {'ok': True, 'campus': old_prefs['confirmedCampus']}


def _parse_google_duration_secs(dur_str: str) -> int:
    if not dur_str or not isinstance(dur_str, str):
        return 0
    return int(float(dur_str.rstrip('s')))


def fetch_google_route(origin: dict, dest: dict, mode_key: str, departure_iso: str = None) -> dict:
    """Call Google Maps Routes API v2 server-side. Never fabricates traffic if key is missing."""
    api_key = os.getenv('GOOGLE_MAPS_API_KEY', '').strip()
    if not api_key:
        return {'configured': False, 'error': 'Google Maps Routes API key is not configured on the server.'}

    google_mode = SMART_MODES.get(mode_key, {}).get('google')
    if not google_mode:
        return {'configured': True, 'unsupportedMode': True, 'error': 'Custom commute uses manual duration.'}

    headers = {
        'Content-Type': 'application/json',
        'X-Goog-Api-Key': api_key,
        'X-Goog-FieldMask': 'routes.duration,routes.staticDuration,routes.distanceMeters,routes.polyline.encodedPolyline',
    }
    body = {
        'origin': {'location': {'latLng': {'latitude': origin['latitude'], 'longitude': origin['longitude']}}},
        'destination': {'location': {'latLng': {'latitude': dest['latitude'], 'longitude': dest['longitude']}}},
        'travelMode': google_mode,
    }
    if google_mode in ('DRIVE', 'TWO_WHEELER'):
        body['routingPreference'] = 'TRAFFIC_AWARE'
        if departure_iso:
            body['departureTime'] = departure_iso

    try:
        resp = requests.post('https://routes.googleapis.com/directions/v2:computeRoutes', json=body, headers=headers, timeout=8)
        if resp.status_code != 200:
            return {'configured': True, 'error': f'Routing provider returned HTTP {resp.status_code}.'}
        routes = resp.json().get('routes') or []
        if not routes:
            return {'configured': True, 'error': 'No route found between origin and campus.'}
        r0 = routes[0]
        dur_s = _parse_google_duration_secs(r0.get('duration', '0s'))
        static_s = _parse_google_duration_secs(r0.get('staticDuration', '0s')) or dur_s
        delay_m = max(0, round((dur_s - static_s) / 60)) if google_mode in ('DRIVE', 'TWO_WHEELER') else 0
        return {
            'configured': True,
            'ok': True,
            'distanceMeters': int(r0.get('distanceMeters', 0)),
            'durationMinutes': max(1, round(dur_s / 60)),
            'staticMinutes': max(1, round(static_s / 60)),
            'trafficDelayMinutes': delay_m,
            'polyline': (r0.get('polyline') or {}).get('encodedPolyline', ''),
            'updatedAt': iso_now(),
        }
    except requests.RequestException as exc:
        return {'configured': True, 'error': f'Routing request failed: {exc}'}


def _sync_notifications(state: dict, smart: dict, prefs: dict, now: datetime) -> list:
    """Create deduplicated occurrence-bound notifications and invalidate obsolete ones."""
    box = state.setdefault('userSettings', {}).get('commute-notifications', {})
    items = list(box.get('items', []))
    if not prefs.get('notificationsEnabled', True) or not smart.get('hasNextClass'):
        return [x for x in items if not x.get('invalidated')][-20:]

    occ_key = smart['occurrenceKey']
    # Invalidate obsolete reminders if class time shifted
    for it in items:
        if it.get('sessionId') == smart['sessionId'] and it.get('occurrenceKey') != occ_key:
            it['invalidated'] = True
        # Do not keep sending time_to_leave or prepare_to_leave once commute has started or arrived
        if smart.get('activeSession') and it.get('occurrenceKey') == occ_key and it.get('type') in ('time_to_leave', 'prepare_to_leave'):
            it['invalidated'] = True

    existing_keys = {it.get('dedupeKey') for it in items if not it.get('invalidated')}
    use_24h = prefs.get('timeFormat') == '24h'
    start_lbl = format_time_ampm(smart['startTime'], use_24h)

    candidates = []
    if smart.get('activeSession'):
        if smart.get('trafficDelayMinutes', 0) >= 10:
            candidates.append(('traffic_delay', 'Traffic delay detected', f"+{smart['trafficDelayMinutes']} min delay on route to {smart['campusName']}."))
        if smart.get('arrivalStatus') in ('at_risk_late', 'estimated_late'):
            candidates.append(('late_risk', 'Potential late arrival', f"Current ETA is {smart['etaIfLeavingNowLabel']} ({abs(smart['arrivalMarginMinutes'])} min after {start_lbl})."))
        if smart.get('atCampus'):
            candidates.append(('approaching_campus', 'Approaching campus', f"You are near {smart['campusName']}. Tap \"I've arrived\" when ready."))
    elif smart['status'] in ('upcoming', 'prepare_to_leave', 'time_to_leave', 'traffic_delay', 'at_risk_late'):
        mins_to_class = smart['minutesUntilClass']
        if 0 < mins_to_class <= prefs['classReminderMinutes']:
            candidates.append(('class_upcoming', f"{smart['subjectLabel']} at {start_lbl}", f"Class starts in {mins_to_class} min at {smart['campusName']}."))
        if smart['status'] == 'prepare_to_leave':
            candidates.append(('prepare_to_leave', 'Prepare to leave', f"Recommended departure for {smart['subjectLabel']} is {smart['recommendedDepartureLabel']}."))
        if smart['status'] == 'time_to_leave':
            candidates.append(('time_to_leave', 'Time to leave', f"Leave now for {smart['subjectLabel']}. Estimated arrival: {smart['etaIfLeavingNowLabel']}."))
        if smart.get('trafficDelayMinutes', 0) >= 10:
            candidates.append(('traffic_delay', 'Traffic delay detected', f"+{smart['trafficDelayMinutes']} min delay on route to {smart['campusName']}."))
        if smart['status'] == 'at_risk_late':
            candidates.append(('late_risk', 'At risk of being late', f"Leaving now arrives ~{smart['lateByMinutes']} min after {start_lbl}."))

    changed = False
    for ntype, title, body in candidates:
        dkey = f'{occ_key}:{ntype}'
        if dkey not in existing_keys:
            items.append({
                'id': identifier(),
                'dedupeKey': dkey,
                'occurrenceKey': occ_key,
                'sessionId': smart['sessionId'],
                'type': ntype,
                'title': title,
                'body': body,
                'createdAt': now.isoformat(),
                'read': False,
                'invalidated': False,
            })
            existing_keys.add(dkey)
            changed = True

    if changed:
        items = items[-40:]
        state['userSettings']['commute-notifications'] = dict(stamp({'items': items}, box), id='commute-notifications')
    return [x for x in items if not x.get('invalidated')]


def _arrival_margin_info(class_start: datetime, target_dt: datetime, buffer_m: int, is_actual: bool = False) -> tuple:
    """Single authoritative rounding policy for both ETA margin and actual arrival margin."""
    margin = round((class_start - target_dt).total_seconds() / 60)
    if margin < 0:
        late = abs(margin)
        lbl = f'Arrived {late} min after start' if is_actual else f'Estimated {late} min late'
        return margin, 'estimated_late', lbl
    if margin == 0:
        return 0, 'at_risk_late', 'Arrived right at class start' if is_actual else 'Arriving right at class start'
    if margin < buffer_m:
        lbl = f'Arrived {margin} min early' if is_actual else f'Arrival margin: {margin} min (buffer reduced)'
        return margin, 'buffer_reduced', lbl
    if margin >= buffer_m + 10:
        return margin, 'arriving_early', f'{"Arrived" if is_actual else "Arriving"} {margin} min early'
    return margin, 'on_time', f'{"Arrived" if is_actual else "On time"} ({margin} min margin)'


def current_in_progress_class(state: dict, now: datetime):
    """Return the currently running class occurrence if now falls between startTime and endTime."""
    for item in state['classSessions'].values():
        if item.get('archivedAt') or item.get('status') == 'cancelled':
            continue
        zone = ZoneInfo(item.get('timezone', 'Asia/Manila'))
        local = now.astimezone(zone)
        day_iso = local.date().isoformat()
        if local.strftime('%A') != item['dayOfWeek']:
            continue
        if day_iso in set(item.get('cancelledDates') or []):
            continue
        if item.get('effectiveStartDate') and day_iso < item['effectiveStartDate']:
            continue
        if item.get('effectiveEndDate') and day_iso > item['effectiveEndDate']:
            continue
        start = datetime.combine(local.date(), time.fromisoformat(item['startTime']), zone)
        end = datetime.combine(local.date(), time.fromisoformat(item['endTime']), zone)
        if start <= now < end:
            subj = state['subjects'].get(item.get('subjectId', ''), {})
            return dict(
                item,
                subjectName=subj.get('subjectName', item.get('subjectName', 'Class')),
                subjectCode=subj.get('subjectCode', item.get('subjectCode', '')),
                date=day_iso,
                startsAt=start.isoformat(),
                endsAt=end.isoformat(),
                minutesUntilEnd=max(1, round((end - now).total_seconds() / 60)),
            )
    return None


def find_arrived_session(state: dict, occ_key: str):
    """Return persisted arrived/completed commute session for the exact class occurrence."""
    matches = [
        s for s in state.get('commuteSessions', {}).values()
        if not s.get('archivedAt')
        and s.get('occurrenceKey') == occ_key
        and s.get('status') in ('arrived', 'completed')
    ]
    if not matches:
        return None
    matches.sort(key=lambda s: s.get('arrivedAt', ''), reverse=True)
    return matches[0]


def find_same_campus_arrival_today(state: dict, date_iso: str, campus_id: str):
    """Check if student already confirmed arrival at the same campus earlier on the same date."""
    if not campus_id or not date_iso:
        return None
    matches = [
        s for s in state.get('commuteSessions', {}).values()
        if not s.get('archivedAt')
        and s.get('status') in ('arrived', 'completed')
        and s.get('campusId') == campus_id
        and str(s.get('occurrenceKey', '')).endswith(':' + date_iso)
    ]
    if not matches:
        return None
    matches.sort(key=lambda s: s.get('arrivedAt', ''), reverse=True)
    return matches[0]


def _location_state_label(accuracy) -> str:
    if accuracy is None:
        return 'approximate'
    if accuracy <= 50:
        return 'precise'
    if accuracy <= 150:
        return 'approximate'
    return 'low_accuracy'


def get_active_commute_session(state: dict):
    for item in state.get('commuteSessions', {}).values():
        if not item.get('archivedAt') and item.get('status') == 'in_progress':
            return item
    return None


def _record_commute_notif(state: dict, occ_key: str, session_id: str, ntype: str, title: str, body: str, now: datetime):
    box = state.setdefault('userSettings', {}).get('commute-notifications', {})
    items = list(box.get('items', []))
    dkey = f'{occ_key}:{ntype}'
    if any(it.get('dedupeKey') == dkey and not it.get('invalidated') for it in items):
        return
    items.append({
        'id': identifier(),
        'dedupeKey': dkey,
        'occurrenceKey': occ_key,
        'sessionId': session_id,
        'type': ntype,
        'title': title,
        'body': body,
        'createdAt': now.isoformat(),
        'read': False,
        'invalidated': False,
    })
    state['userSettings']['commute-notifications'] = dict(stamp({'items': items[-40:]}, box), id='commute-notifications')


def start_commute_session(state: dict, profile: dict, directory_db=None, data: dict = None, now: datetime = None) -> dict:
    """Create a persistent active commute session in SQLite for the upcoming class."""
    data = data or {}
    now = now or datetime.now(ZoneInfo('Asia/Manila'))
    loc = None
    if data.get('latitude') is not None and data.get('longitude') is not None:
        loc = validate_coordinates(data['latitude'], data['longitude'], data.get('accuracy'))

    smart = build_smart_commute(state, profile, directory_db, now=now, location=loc, force_refresh=bool(data.get('forceRefresh')))
    if not smart.get('hasNextClass'):
        raise ValueError('No upcoming class found to start a commute for.')
    if smart.get('isOnline'):
        raise ValueError('Your next class is online; no physical commute session is needed.')

    occ_key = smart['occurrenceKey']
    if data.get('occurrenceKey') and data['occurrenceKey'] != occ_key:
        raise ValueError('The selected class occurrence is no longer the next upcoming class.')

    existing = get_active_commute_session(state)
    if existing:
        if existing.get('occurrenceKey') == occ_key:
            return {'session': existing, 'duplicate': True, 'smart': smart}
        raise ValueError('Another commute session is already in progress. End or complete it first.')
    already_arrived = find_arrived_session(state, occ_key)
    if already_arrived:
        return {'session': already_arrived, 'duplicate': True, 'smart': smart}

    key = identifier(data.get('id'))
    use_24h = smart['prefs'].get('timeFormat') == '24h'
    session_doc = dict(stamp({
        'occurrenceKey': occ_key,
        'sessionId': smart['sessionId'],
        'subjectId': smart.get('subjectId', ''),
        'subjectCode': smart['subjectCode'],
        'subjectName': smart['subjectName'],
        'subjectLabel': smart['subjectLabel'],
        'campusId': smart['campus']['campus_id'],
        'campusName': smart['campusName'],
        'travelMode': smart['travelMode'],
        'travelModeLabel': smart['travelModeLabel'],
        'departureAt': now.isoformat(),
        'departureLabel': format_time_ampm(now.strftime('%H:%M'), use_24h),
        'classStartAt': smart['classStartIso'],
        'classStartLabel': smart['startTimeLabel'],
        'estimatedDurationMinutes': smart['travelMinutes'],
        'estimatedArrivalAt': smart['etaIfLeavingNow'],
        'estimatedArrivalLabel': smart['etaIfLeavingNowLabel'],
        'distanceKm': smart.get('distanceKm'),
        'routeUpdatedAt': smart.get('routeUpdatedAt') or now.isoformat(),
        'estimateSource': smart['providerStatus'],
        'trafficDelayMinutes': smart.get('trafficDelayMinutes', 0),
        'arrivalMarginMinutes': smart['arrivalMarginMinutes'],
        'arrivalStatus': smart['arrivalStatus'],
        'arrivalStatusLabel': smart['arrivalStatusLabel'],
        'lastLocationState': smart['locationState'],
        'lastLocationAccuracy': (loc or {}).get('accuracy'),
        'lastLocationAt': now.isoformat() if loc else '',
        'status': 'in_progress',
        'arrivedAt': '',
        'cancelledAt': '',
        'actualDurationMinutes': None,
    }), id=key)
    state.setdefault('commuteSessions', {})[key] = session_doc

    # Suppress departure reminders and log commute_started
    box = state.setdefault('userSettings', {}).get('commute-notifications', {})
    for it in box.get('items', []):
        if it.get('occurrenceKey') == occ_key and it.get('type') in ('time_to_leave', 'prepare_to_leave'):
            it['invalidated'] = True
    _record_commute_notif(
        state, occ_key, smart['sessionId'], 'commute_started',
        f"Commute started for {smart['subjectLabel']}",
        f"Departed at {session_doc['departureLabel']} · ETA {smart['etaIfLeavingNowLabel']} to {smart['campusName']}.",
        now,
    )
    updated_smart = build_smart_commute(state, profile, directory_db, now=now, location=loc)
    return {'session': session_doc, 'duplicate': False, 'smart': updated_smart}


def update_commute_session(state: dict, profile: dict, directory_db=None, data: dict = None, now: datetime = None) -> dict:
    data = data or {}
    now = now or datetime.now(ZoneInfo('Asia/Manila'))
    active = get_active_commute_session(state)
    if not active:
        raise ValueError('No active commute session is in progress.')

    if data.get('travelMode'):
        save_commute_prefs(state, {'travelMode': data['travelMode']})

    loc = None
    if data.get('latitude') is not None and data.get('longitude') is not None:
        loc = validate_coordinates(data['latitude'], data['longitude'], data.get('accuracy'))
        if data.get('manualOffCampus'):
            loc['manualOffCampus'] = True

    smart = build_smart_commute(state, profile, directory_db, now=now, location=loc, force_refresh=bool(data.get('forceRefresh')))
    if smart.get('hasNextClass') and not smart.get('isOnline'):
        active['travelMode'] = smart['travelMode']
        active['travelModeLabel'] = smart['travelModeLabel']
        active['estimatedDurationMinutes'] = smart['travelMinutes']
        active['estimatedArrivalAt'] = smart['etaIfLeavingNow']
        active['estimatedArrivalLabel'] = smart['etaIfLeavingNowLabel']
        active['distanceKm'] = smart.get('distanceKm')
        active['estimateSource'] = smart['providerStatus']
        active['trafficDelayMinutes'] = smart.get('trafficDelayMinutes', 0)
        active['arrivalMarginMinutes'] = smart['arrivalMarginMinutes']
        active['arrivalStatus'] = smart['arrivalStatus']
        active['arrivalStatusLabel'] = smart['arrivalStatusLabel']
        if smart.get('routeUpdatedAt'):
            active['routeUpdatedAt'] = smart['routeUpdatedAt']
        if loc:
            active['lastLocationState'] = smart['locationState']
            active['lastLocationAccuracy'] = loc.get('accuracy')
            active['lastLocationAt'] = now.isoformat()
        elif data.get('locationState'):
            active['lastLocationState'] = str(data['locationState'])[:40]
        active['updatedAt'] = now.isoformat()
    return {'session': active, 'smart': smart}


def complete_commute_session(state: dict, data: dict = None, now: datetime = None, profile: dict = None) -> dict:
    data = data or {}
    now = now or datetime.now(ZoneInfo('Asia/Manila'))
    sid = data.get('sessionId') or data.get('id')
    if sid:
        session_doc = get_active(state, 'commuteSessions', sid)
    else:
        session_doc = get_active_commute_session(state)
    if not session_doc:
        raise ValueError('Commute session not found.')

    # Idempotent if already arrived
    if session_doc.get('status') in ('arrived', 'completed'):
        return {'session': session_doc, 'ok': True, 'duplicate': True}
    if session_doc.get('status') != 'in_progress':
        raise ValueError('Only an in-progress commute session can be marked as arrived.')

    dep_dt = datetime.fromisoformat(session_doc['departureAt'])
    actual_mins = max(1, round((now - dep_dt).total_seconds() / 60))
    use_24h = (profile or {}).get('time_format') == '24h'
    class_start = datetime.fromisoformat(session_doc['classStartAt'])
    buffer_m = int(state.get('userSettings', {}).get('commute-prefs', {}).get('bufferMinutes', 15))
    actual_margin, actual_arr_status, actual_arr_lbl = _arrival_margin_info(class_start, now, buffer_m, is_actual=True)

    session_doc['status'] = 'arrived'
    session_doc['arrivedAt'] = now.isoformat()
    session_doc['actualArrivalLabel'] = format_time_ampm(now.strftime('%H:%M'), use_24h)
    session_doc['actualDurationMinutes'] = actual_mins
    session_doc['actualMarginMinutes'] = actual_margin
    session_doc['actualArrivalStatus'] = actual_arr_status
    session_doc['actualArrivalStatusLabel'] = actual_arr_lbl
    session_doc['updatedAt'] = now.isoformat()

    occ_key = session_doc['occurrenceKey']
    box = state.setdefault('userSettings', {}).get('commute-notifications', {})
    for it in box.get('items', []):
        if it.get('occurrenceKey') == occ_key and it.get('type') in ('time_to_leave', 'prepare_to_leave', 'traffic_delay', 'late_risk'):
            it['invalidated'] = True
    _record_commute_notif(
        state, occ_key, session_doc['sessionId'], 'arrival_confirmed',
        f"Arrived at {session_doc['campusName']}",
        f"Arrived at {session_doc['actualArrivalLabel']} ({actual_mins} min trip).",
        now,
    )
    return {'session': session_doc, 'ok': True, 'duplicate': False}


def get_commute_expense(state: dict, session_id: str, now: datetime = None, use_24h: bool = False) -> dict | None:
    """Resolve the active non-voided financial transaction linked to a commute session."""
    if not session_id:
        return None
    now = now or datetime.now(ZoneInfo('Asia/Manila'))
    zone = ZoneInfo('Asia/Manila')
    session_doc = state.get('commuteSessions', {}).get(session_id) or {}
    tx = None
    for row in state.get('transactions', {}).values():
        if row.get('voidedAt'):
            continue
        if row.get('commuteSessionId') == session_id or (
            session_doc.get('expenseTransactionId') and row.get('id') == session_doc.get('expenseTransactionId')
        ):
            tx = row
            break
    if not tx:
        return None
    acct = state.get('accounts', {}).get(tx.get('accountId'), {})
    acct_name = acct.get('name', 'Wallet')
    ts_label = tx.get('date', '')
    created_raw = tx.get('createdAt')
    if created_raw:
        try:
            dt = datetime.fromisoformat(created_raw).astimezone(zone)
            day_prefix = 'Today' if dt.date() == now.date() else dt.strftime('%b %d')
            ts_label = f"{day_prefix}, {format_time_ampm(dt.strftime('%H:%M'), use_24h)}"
        except ValueError:
            pass
    return {
        'id': tx['id'],
        'amountCents': tx['amountCents'],
        'accountId': tx.get('accountId', ''),
        'accountName': acct_name,
        'date': tx.get('date', ''),
        'description': tx.get('description', ''),
        'timestampLabel': ts_label,
    }


def link_existing_commute_expense(state: dict, data: dict = None) -> dict:
    """Explicitly link an existing unlinked transportation expense to a commute session (never auto-links)."""
    data = data or {}
    sid = data.get('sessionId') or ''
    tx_id = data.get('transactionId') or ''
    session_doc = get_active(state, 'commuteSessions', sid)
    if session_doc.get('status') == 'cancelled':
        raise ValueError('Cannot link an expense to a cancelled commute session.')
    if get_commute_expense(state, sid):
        raise ValueError('This commute session already has a linked transportation expense.')
    tx = get_active(state, 'transactions', tx_id)
    if tx.get('voidedAt'):
        raise ValueError('Cannot link a voided transaction.')
    if tx.get('type') != 'expense' or tx.get('categoryId') != 'expense-transportation':
        raise ValueError('Only transportation expenses can be linked to a commute session.')
    if tx.get('commuteSessionId') and tx.get('commuteSessionId') != sid:
        raise ValueError('This transaction is already linked to another commute session.')
    ts = datetime.now(ZoneInfo('Asia/Manila')).isoformat()
    tx['commuteSessionId'] = sid
    tx['updatedAt'] = ts
    session_doc['expenseTransactionId'] = tx_id
    session_doc['expenseLoggedAt'] = ts
    session_doc['updatedAt'] = ts
    return {'ok': True, 'sessionId': sid, 'transactionId': tx_id}


def undo_arrival_session(state: dict, data: dict = None, now: datetime = None) -> dict:
    """Allow correcting an accidental arrival confirmation."""
    data = data or {}
    now = now or datetime.now(ZoneInfo('Asia/Manila'))
    sid = data.get('sessionId') or data.get('id')
    session_doc = get_active(state, 'commuteSessions', sid)
    if session_doc.get('status') not in ('arrived', 'completed'):
        raise ValueError('Only an arrived commute session can be corrected.')
    session_doc['status'] = 'cancelled'
    session_doc['cancelledAt'] = now.isoformat()
    session_doc['correctionReason'] = 'user_corrected_arrival'
    session_doc['updatedAt'] = now.isoformat()
    return {'session': session_doc, 'ok': True}


def cancel_commute_session(state: dict, data: dict = None, now: datetime = None) -> dict:
    data = data or {}
    now = now or datetime.now(ZoneInfo('Asia/Manila'))
    sid = data.get('sessionId') or data.get('id')
    if sid:
        session_doc = get_active(state, 'commuteSessions', sid)
    else:
        session_doc = get_active_commute_session(state)
    if not session_doc or session_doc.get('status') != 'in_progress':
        raise ValueError('Only an in-progress commute session can be cancelled.')

    session_doc['status'] = 'cancelled'
    session_doc['cancelledAt'] = now.isoformat()
    session_doc['updatedAt'] = now.isoformat()
    return {'session': session_doc, 'ok': True}


def build_smart_commute(state: dict, profile: dict, directory_db=None, now: datetime = None, location: dict = None, force_refresh: bool = False) -> dict:
    """Compute complete Smart Commute card state for Overview."""
    tz_name = 'Asia/Manila'
    now = now or datetime.now(ZoneInfo(tz_name))
    prefs = get_commute_prefs(state, profile)
    use_24h = prefs['timeFormat'] == '24h'
    campus = resolve_campus_location(directory_db, profile, state)
    upcoming = next_classes(state, now)
    current_class = current_in_progress_class(state, now)
    if current_class:
        c_code = current_class.get('subjectCode') or ''
        c_name = current_class.get('subjectName') or ''
        current_class['subjectLabel'] = f'{c_code} · {c_name}'.strip(' ·') if c_code and c_name and c_code != c_name else (c_code or c_name or 'Class')
        current_class['startTimeLabel'] = format_time_ampm(current_class['startTime'], use_24h)
        current_class['endTimeLabel'] = format_time_ampm(current_class['endTime'], use_24h)

    active_session = get_active_commute_session(state)
    completed_sessions = sorted(
        [s for s in state.get('commuteSessions', {}).values() if not s.get('archivedAt') and s.get('status') in ('arrived', 'completed')],
        key=lambda s: s.get('arrivedAt', ''), reverse=True
    )

    if not upcoming:
        return {
            'hasNextClass': False,
            'currentClass': current_class,
            'status': 'no_upcoming_classes',
            'statusLabel': 'No upcoming classes',
            'campus': campus,
            'prefs': prefs,
            'activeSession': active_session,
            'lastCompletedSession': completed_sessions[0] if completed_sessions else None,
            'notifications': [x for x in state.get('userSettings', {}).get('commute-notifications', {}).get('items', []) if not x.get('invalidated')],
        }

    nxt = upcoming[0]
    zone = ZoneInfo(nxt.get('timezone', tz_name))
    class_start = datetime.fromisoformat(nxt['startsAt']).astimezone(zone)
    mins_until = max(0, int((class_start - now).total_seconds() // 60))
    room = (nxt.get('room') or '').strip()
    is_online = room.upper() == 'ONLINE' or (nxt.get('sessionType') or '').lower() == 'online'
    subj_code = nxt.get('subjectCode') or ''
    subj_name = nxt.get('subjectName') or ''
    subj_label = f'{subj_code} · {subj_name}'.strip(' ·') if subj_code and subj_name and subj_code != subj_name else (subj_code or subj_name or 'Class')
    occ_key = f"{nxt['id']}:{nxt['date']}"

    if is_online:
        res = {
            'hasNextClass': True,
            'isOnline': True,
            'sessionId': nxt['id'],
            'subjectId': nxt.get('subjectId', ''),
            'occurrenceKey': occ_key,
            'subjectCode': subj_code,
            'subjectName': subj_name,
            'subjectLabel': subj_label,
            'room': room or 'ONLINE',
            'date': nxt['date'],
            'startTime': nxt['startTime'],
            'endTime': nxt['endTime'],
            'startTimeLabel': format_time_ampm(nxt['startTime'], use_24h),
            'endTimeLabel': format_time_ampm(nxt['endTime'], use_24h),
            'minutesUntilClass': mins_until,
            'campusName': campus['campus_name'] or 'Online',
            'campus': campus,
            'prefs': prefs,
            'activeSession': None,
            'lastCompletedSession': completed_sessions[0] if completed_sessions else None,
            'status': 'online_class',
            'statusLabel': 'Online class — no commute needed',
        }
        res['notifications'] = _sync_notifications(state, res, prefs, now)
        return res

    origin = None
    location_state = 'disabled' if not prefs['locationEnabled'] else 'permission_granted_awaiting_fix'
    if location and location.get('latitude') is not None and location.get('longitude') is not None:
        origin = validate_coordinates(location['latitude'], location['longitude'], location.get('accuracy'))
        origin['source'] = 'browser_live'
        location_state = _location_state_label(origin.get('accuracy'))
    elif prefs.get('homeLat') is not None and prefs.get('homeLng') is not None:
        origin = {'latitude': prefs['homeLat'], 'longitude': prefs['homeLng'], 'accuracy': None, 'source': 'saved_home'}
        location_state = 'saved_home'

    at_campus = False
    distance_to_campus_m = None
    if origin and campus.get('latitude') is not None and not (location or {}).get('manualOffCampus'):
        distance_to_campus_m = round(haversine_meters(origin['latitude'], origin['longitude'], campus['latitude'], campus['longitude']))
        # Automatic arrival detection requires <= 350m distance AND <= 150m accuracy (never 212m!)
        if distance_to_campus_m <= 350 and (origin.get('accuracy') is None or origin['accuracy'] <= 150):
            at_campus = True

    arrived_for_occ = find_arrived_session(state, occ_key)
    same_campus_arrived = None
    if not arrived_for_occ and not (location or {}).get('manualOffCampus'):
        target_campus_id = nxt.get('campusId') or campus.get('campus_id', '')
        same_campus_arrived = find_same_campus_arrival_today(state, nxt['date'], target_campus_id)
        if same_campus_arrived and origin and distance_to_campus_m is not None and distance_to_campus_m > 500:
            same_campus_arrived = None

    if arrived_for_occ or same_campus_arrived:
        arr_doc = arrived_for_occ or same_campus_arrived
        arr_dt = datetime.fromisoformat(arr_doc['arrivedAt']).astimezone(zone) if arr_doc.get('arrivedAt') else now
        actual_margin, actual_arr_status, actual_arr_lbl = _arrival_margin_info(class_start, arr_dt, prefs['bufferMinutes'], is_actual=True)
        res = {
            'hasNextClass': True,
            'isOnline': False,
            'currentClass': current_class,
            'sessionId': nxt['id'],
            'subjectId': nxt.get('subjectId', ''),
            'occurrenceKey': occ_key,
            'classStartIso': class_start.isoformat(),
            'subjectCode': subj_code,
            'subjectName': subj_name,
            'subjectLabel': subj_label,
            'room': room,
            'date': nxt['date'],
            'startTime': nxt['startTime'],
            'endTime': nxt['endTime'],
            'startTimeLabel': format_time_ampm(nxt['startTime'], use_24h),
            'endTimeLabel': format_time_ampm(nxt['endTime'], use_24h),
            'minutesUntilClass': mins_until,
            'campusName': campus['campus_name'] or campus['school_name'] or 'Campus',
            'campus': campus,
            'origin': origin,
            'locationState': location_state,
            'atCampus': True,
            'prefs': prefs,
            'travelMode': arr_doc.get('travelMode', prefs['travelMode']),
            'travelModeLabel': arr_doc.get('travelModeLabel', SMART_MODES[prefs['travelMode']]['label']),
            'travelMinutes': arr_doc.get('actualDurationMinutes') or arr_doc.get('estimatedDurationMinutes') or prefs['manualMinutes'],
            'bufferMinutes': prefs['bufferMinutes'],
            'distanceKm': None,
            'trafficDelayMinutes': 0,
            'providerStatus': 'arrived',
            'polyline': '',
            'routeUpdatedAt': arr_doc.get('arrivedAt', ''),
            'routeError': '',
            'recommendedDeparture': '',
            'recommendedDepartureLabel': '',
            'etaIfLeavingNow': '',
            'etaIfLeavingNowLabel': '',
            'etaAtRecommended': '',
            'etaAtRecommendedLabel': '',
            'lateByMinutes': max(0, -actual_margin),
            'arrivalMarginMinutes': actual_margin,
            'arrivalStatus': actual_arr_status,
            'arrivalStatusLabel': actual_arr_lbl,
            'estimatedFareCents': prefs['estimatedFareCents'],
            'activeSession': None,
            'arrivedSession': arr_doc,
            'sameCampusReuse': bool(same_campus_arrived and not arrived_for_occ),
            'lastCompletedSession': arr_doc,
            'loggedExpense': get_commute_expense(state, arr_doc.get('id', ''), now=now, use_24h=use_24h),
            'unlinkedTransitExpenses': [
                {
                    'id': t['id'],
                    'amountCents': t['amountCents'],
                    'date': t.get('date', ''),
                    'description': t.get('description') or 'Transportation expense',
                    'accountName': state.get('accounts', {}).get(t.get('accountId', ''), {}).get('name', 'Wallet'),
                }
                for t in state.get('transactions', {}).values()
                if not t.get('voidedAt') and t.get('type') == 'expense'
                and t.get('categoryId') == 'expense-transportation'
                and not t.get('commuteSessionId')
                and t.get('date') == now.date().isoformat()
            ],
            'status': 'arrived' if arrived_for_occ else 'already_at_campus_same_day',
            'statusLabel': 'Arrived at campus' if arrived_for_occ else 'Already at campus',
        }
        res['notifications'] = _sync_notifications(state, res, prefs, now)
        return res

    cache = state.get('userSettings', {}).get('commute-route-cache', {})
    mode = prefs['travelMode']
    travel_minutes = prefs['manualMinutes']
    distance_meters = distance_to_campus_m
    traffic_delay = 0
    provider_status = 'public_transport_manual' if mode == 'transit' else 'manual_fallback'
    route_updated_at = cache.get('updatedAt', '')
    route_error = ''
    polyline = ''

    if prefs['liveTrafficEnabled'] and mode != 'custom' and origin and campus.get('latitude') is not None and not at_campus:
        cache_key = f"{round(origin['latitude'],3)},{round(origin['longitude'],3)}->{campus['campus_id']}:{mode}"
        use_cache = False
        if not force_refresh and cache.get('cacheKey') == cache_key and cache.get('updatedAt'):
            try:
                age = (now - datetime.fromisoformat(cache['updatedAt'])).total_seconds()
                if age < 120:
                    use_cache = True
            except ValueError:
                pass
        if use_cache:
            travel_minutes = cache['durationMinutes']
            distance_meters = cache.get('distanceMeters', distance_meters)
            traffic_delay = cache.get('trafficDelayMinutes', 0)
            polyline = cache.get('polyline', '')
            provider_status = 'cached_route'
        else:
            api_res = fetch_google_route(origin, campus, mode)
            if api_res.get('ok'):
                travel_minutes = api_res['durationMinutes']
                distance_meters = api_res['distanceMeters']
                traffic_delay = api_res['trafficDelayMinutes']
                polyline = api_res.get('polyline', '')
                provider_status = 'live_traffic' if SMART_MODES[mode]['google'] in ('DRIVE', 'TWO_WHEELER') else 'live_route'
                route_updated_at = api_res['updatedAt']
                state.setdefault('userSettings', {})['commute-route-cache'] = {
                    'cacheKey': cache_key,
                    'durationMinutes': travel_minutes,
                    'distanceMeters': distance_meters,
                    'trafficDelayMinutes': traffic_delay,
                    'polyline': polyline,
                    'updatedAt': route_updated_at,
                }
            else:
                route_error = api_res.get('error', '')
                provider_status = 'not_configured' if not api_res.get('configured') else 'stale_fallback'
                if cache.get('durationMinutes'):
                    travel_minutes = cache['durationMinutes']

    buffer_m = prefs['bufferMinutes']
    rec_depart = class_start - timedelta(minutes=travel_minutes + buffer_m)
    eta_now = now + timedelta(minutes=travel_minutes)
    eta_rec = rec_depart + timedelta(minutes=travel_minutes)
    margin_m, arrival_status, arrival_status_lbl = _arrival_margin_info(class_start, eta_now, buffer_m)
    late_by = max(0, -margin_m)

    if active_session and active_session.get('occurrenceKey') == occ_key:
        status, status_lbl = 'in_progress', 'Commute in progress'
    elif at_campus:
        status, status_lbl = 'at_campus', 'Already at campus'
    elif late_by > 0:
        status, status_lbl = 'at_risk_late', f'At risk of being late ({late_by} min)'
    elif now >= rec_depart - timedelta(minutes=5):
        status, status_lbl = 'time_to_leave', 'Time to leave'
    elif now >= rec_depart - timedelta(minutes=prefs['prepReminderMinutes']):
        status, status_lbl = 'prepare_to_leave', 'Prepare to leave'
    elif traffic_delay >= 10:
        status, status_lbl = 'traffic_delay', f'Traffic delay (+{traffic_delay} min)'
    else:
        status, status_lbl = 'upcoming', 'Upcoming class'

    res = {
        'hasNextClass': True,
        'isOnline': False,
        'currentClass': current_class,
        'sessionId': nxt['id'],
        'subjectId': nxt.get('subjectId', ''),
        'occurrenceKey': occ_key,
        'classStartIso': class_start.isoformat(),
        'subjectCode': subj_code,
        'subjectName': subj_name,
        'subjectLabel': subj_label,
        'room': room,
        'date': nxt['date'],
        'startTime': nxt['startTime'],
        'endTime': nxt['endTime'],
        'startTimeLabel': format_time_ampm(nxt['startTime'], use_24h),
        'endTimeLabel': format_time_ampm(nxt['endTime'], use_24h),
        'minutesUntilClass': mins_until,
        'campusName': campus['campus_name'] or campus['school_name'] or 'Campus',
        'campus': campus,
        'origin': origin,
        'locationState': location_state,
        'atCampus': at_campus,
        'prefs': prefs,
        'travelMode': mode,
        'travelModeLabel': SMART_MODES[mode]['label'],
        'travelMinutes': travel_minutes,
        'bufferMinutes': buffer_m,
        'distanceKm': round(distance_meters / 1000, 1) if distance_meters is not None else None,
        'trafficDelayMinutes': traffic_delay,
        'providerStatus': provider_status,
        'polyline': polyline,
        'routeUpdatedAt': route_updated_at,
        'routeError': route_error,
        'recommendedDeparture': rec_depart.isoformat(),
        'recommendedDepartureLabel': format_time_ampm(rec_depart.strftime('%H:%M'), use_24h),
        'etaIfLeavingNow': eta_now.isoformat(),
        'etaIfLeavingNowLabel': format_time_ampm(eta_now.strftime('%H:%M'), use_24h),
        'etaAtRecommended': eta_rec.isoformat(),
        'etaAtRecommendedLabel': format_time_ampm(eta_rec.strftime('%H:%M'), use_24h),
        'lateByMinutes': late_by,
        'arrivalMarginMinutes': margin_m,
        'arrivalStatus': arrival_status,
        'arrivalStatusLabel': arrival_status_lbl,
        'estimatedFareCents': prefs['estimatedFareCents'],
        'activeSession': active_session if (active_session and active_session.get('occurrenceKey') == occ_key) else None,
        'lastCompletedSession': completed_sessions[0] if completed_sessions else None,
        'loggedExpense': get_commute_expense(state, completed_sessions[0]['id'], now=now, use_24h=use_24h) if completed_sessions else None,
        'status': status,
        'statusLabel': status_lbl,
    }
    res['notifications'] = _sync_notifications(state, res, prefs, now)
    return res
