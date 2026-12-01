"""Five persisted steps. Validation determines progress; request step numbers never do."""
import json
from uuid import uuid4
from flask import Blueprint, current_app, g, request, render_template, redirect
from app.services.auth_service import login_required, store
from app.utils.validators import (FieldErrors, personal_information, academic_information,
                                  financial_information, json_object)

bp = Blueprint('onboarding', __name__)

def directory():
    return current_app.extensions['directory']

def schedule_valid(profile):
    if not profile.get('schedule_confirmed'):
        return False
    from app.services.subject_service import validate_session
    subjects = {row['id'] for row in store().list(g.user['uid'], 'subjects') if not row.get('archivedAt')}
    meetings = [row for row in store().list(g.user['uid'], 'classSessions') if not row.get('archivedAt')]
    if not meetings:
        return False
    try:
        for row in meetings:
            if row.get('subjectId') not in subjects:
                return False
            validate_session(row, row['subjectId'])
    except (ValueError, TypeError, KeyError):
        return False
    return True

def get_onboarding_step(profile):
    try:
        personal_information(profile, profile.get('email'))
    except FieldErrors:
        return 1
    try:
        academic_information(profile, directory())
    except FieldErrors:
        return 2
    if not schedule_valid(profile):
        return 3
    try:
        amount = profile.get('allowance_cents')
        financial_information({'allowance_amount': f'{amount//100}.{amount%100:02d}' if isinstance(amount,int) else '',
                               'allowance_frequency': profile.get('allowance_frequency')})
    except FieldErrors:
        return 4
    return 5

def require_step(step):
    if get_onboarding_step(store().profile(g.user['uid'])) < step:
        raise FieldErrors({'step': 'Complete the preceding required steps first.'})

@bp.errorhandler(FieldErrors)
def fields_error(exc):
    return {'error': str(exc), 'fields': exc.errors}, 400

@bp.errorhandler(ValueError)
def value_error(exc):
    return {'error': str(exc)}, 400

@bp.route('/onboarding', methods=['GET', 'POST'])
@login_required
def onboarding():
    profile = g.profile
    if profile.get('onboarding_complete'):
        return redirect('/app')
    first = get_onboarding_step(profile)
    try:
        step = int(request.values.get('step', first))
    except ValueError:
        step = first
    step = max(1, min(first, step, 5))
    errors = {}
    values = dict(profile)

    # Automatically normalize satellite institution records if stored in profile
    from app.school_directory import resolve_satellite_branch
    res = resolve_satellite_branch(profile.get('school_id'), profile.get('school'))
    if res:
        parent_id, mapped_campus_id = res
        with directory().connect() as db:
            p_school = db.execute('SELECT official_name FROM schools WHERE id=?', (parent_id,)).fetchone()
            c_row = db.execute('SELECT official_name FROM campuses WHERE id=?', (mapped_campus_id,)).fetchone()
            if p_school and c_row:
                normalized_school = p_school['official_name']
                normalized_campus = c_row['official_name']
                if profile.get('school_id') != parent_id or profile.get('campus_id') != mapped_campus_id or profile.get('school') != normalized_school:
                    update_data = {
                        'school_id': parent_id,
                        'school': normalized_school,
                        'campus_id': mapped_campus_id,
                        'campus': normalized_campus
                    }
                    store().save_profile(g.user['uid'], update_data)
                    profile.update(update_data)
                    values.update(update_data)

    if request.method == 'POST':
        values.update(request.form)
        try:
            requested = int(request.form.get('step', first))
            if requested != step:
                raise FieldErrors({'step': 'Complete the preceding required steps first.'})
            update = {}
            if step == 1:
                update = personal_information(request.form, profile.get('email'))
            elif step == 2:
                update = academic_information(request.form, directory())
            elif step == 3:
                if not schedule_valid(profile):
                    raise FieldErrors({'schedule': 'Upload, review and confirm at least one class meeting.'})
            elif step == 4:
                update = financial_information(request.form)
            elif get_onboarding_step(profile) != 5:
                raise FieldErrors({'step': 'Your required information is incomplete.'})
            else:
                update['onboarding_complete'] = True
            update.update(onboarding_step=min(step+1, 5), onboarding_version=2)
            store().save_profile(g.user['uid'], update)
            return redirect('/app' if step == 5 else '/onboarding?step='+str(step+1))
        except FieldErrors as exc:
            errors = exc.errors
    with directory().connect() as db:
        campuses = [dict(row) for row in db.execute('SELECT * FROM campuses WHERE school_id=? ORDER BY official_name',
                                                   (values.get('school_id') or profile.get('school_id',''),))]
    subjects = store().list(g.user['uid'], 'subjects')
    meetings = store().list(g.user['uid'], 'classSessions')
    from app.services.calendar_service import prepare_calendar_grid
    calendar = prepare_calendar_grid(meetings, subjects)
    return render_template('onboarding/index.html', profile=profile, values=values, errors=errors,
                           step=step, campuses=campuses,
                           subjects=subjects,
                           meetings=meetings,
                           calendar=calendar)

@bp.get('/api/onboarding/schools')
@login_required
def search_schools():
    query = request.args.get('q', '').strip().casefold()[:100]
    if len(query) < 2:
        return {'items': []}
    from app.school_directory import resolve_satellite_branch
    matched_branch = resolve_satellite_branch(school_name=query)

    with directory().connect() as db:
        rows = db.execute(
            '''SELECT DISTINCT s.id, s.official_name, s.region
               FROM schools s
               LEFT JOIN school_aliases a ON a.school_id = s.id
               WHERE (s.institution_type NOT LIKE '%Satellite%' OR s.institution_type IS NULL)
                 AND (instr(s.normalized_name, ?) > 0 OR instr(a.alias, ?) > 0)
               ORDER BY s.official_name LIMIT 40''',
            (query, query)
        ).fetchall()

        items = []
        for row in rows:
            item = dict(row)
            if matched_branch and row['id'] == matched_branch[0]:
                campus_id = matched_branch[1]
                campus_row = db.execute('SELECT official_name FROM campuses WHERE id=?', (campus_id,)).fetchone()
                if campus_row:
                    item['campus_id'] = campus_id
                    item['campus_name'] = campus_row['official_name']
                    item['display_name'] = f"{row['official_name']} — {campus_row['official_name']}"
            if 'display_name' not in item:
                item['display_name'] = row['official_name']
            items.append(item)

        return {'items': items}

@bp.get('/api/onboarding/campuses')
@login_required
def get_campuses():
    with directory().connect() as db:
        return {'items': [dict(row) for row in db.execute('SELECT id,official_name FROM campuses WHERE school_id=? ORDER BY official_name', (request.args.get('school_id',''),))]}

@bp.post('/api/onboarding/directory-request')
@login_required
def correction_request():
    details = json_object().get('details', '')
    if not isinstance(details, str) or not 5 <= len(details.strip()) <= 1000:
        raise FieldErrors({'details': 'Describe the missing institution/campus in 5–1000 characters.'})
    with directory().connect() as db:
        db.execute('INSERT INTO directory_requests(uid,details) VALUES(?,?)', (g.user['uid'], details.strip()))
    return {'ok': True}

@bp.post('/api/onboarding/extract')
@login_required
def extract_schedule():
    require_step(3)
    from app.services.document_extraction_service import extract
    from app.services.schedule_import_service import parse
    upload = request.files.get('file')
    if not upload:
        raise FieldErrors({'file': 'Choose a schedule document.'})
    result = extract(upload.read(10*1024*1024+1), upload.filename or '')
    parsed = parse(result['text'], tables=result.get('tables', []))
    draft = dict(
        status=parsed.get('status', 'success' if parsed['rows'] else 'no_matches'),
        subject_count=parsed.get('subject_count', len(set(r.get('subjectCode') for r in parsed['rows'] if r.get('subjectCode')))),
        meeting_count=parsed.get('meeting_count', len(parsed['rows'])),
        unresolved_count=parsed.get('unresolved_count', sum(1 for r in parsed['rows'] if r.get('unresolved'))),
        subjects=parsed.get('subjects', []),
        meetings=parsed.get('meetings', parsed['rows']),
        rows=parsed['rows'],
        warnings=list(dict.fromkeys(result['warnings'] + parsed['warnings'])),
        unparsed=parsed['unparsed']
    )
    uid = g.user['uid']
    with store().connect() as db:
        key = uuid4().hex
        from datetime import datetime, timezone
        created_at = datetime.now(timezone.utc).isoformat()
        db.execute('INSERT INTO uploads(id,uid,filename,fingerprint,draft,created_at) VALUES(?,?,?,?,?,?) ON CONFLICT(uid,fingerprint) DO UPDATE SET draft=excluded.draft',
                   (key, uid, (upload.filename or 'Schedule')[:160], result['fingerprint'], json.dumps(draft), created_at))
        row = db.execute('SELECT id,filename FROM uploads WHERE uid=? AND fingerprint=?', (uid,result['fingerprint'])).fetchone()
    return dict(draft, upload_id=row['id'], filename=row['filename'])

@bp.get('/api/onboarding/draft')
@login_required
def draft():
    with store().connect() as db:
        row = db.execute('SELECT id,filename,draft FROM uploads WHERE uid=? ORDER BY created_at DESC,id DESC LIMIT 1', (g.user['uid'],)).fetchone()
    return dict(json.loads(row['draft']),upload_id=row['id'],filename=row['filename']) if row else {'rows': []}

@bp.post('/api/onboarding/confirm')
@login_required
def save_schedule():
    require_step(3)
    data = json_object()
    with store().connect() as db:
        upload = db.execute('SELECT * FROM uploads WHERE id=? AND uid=?', (data.get('upload_id'),g.user['uid'])).fetchone()
    if not upload:
        raise FieldErrors({'file': 'Upload a valid document before confirming classes.'})
    from app.services.schedule_import_service import confirm
    from app.services.subject_service import validate_session, conflict
    rows = data.get('rows')
    if not isinstance(rows, list) or not 1 <= len(rows) <= 100:
        raise FieldErrors({'schedule': 'Confirm 1–100 class meetings.'})

    subjects_map = data.get('subjects', {})
    if isinstance(subjects_map, list):
        subjects_map = {s.get('code', ''): s.get('name', '') for s in subjects_map if isinstance(s, dict)}

    # Apply subjects_map if row doesn't have subjectName
    if isinstance(subjects_map, dict):
        for r in rows:
            code = str(r.get('subjectCode', '')).strip()
            name = str(r.get('subjectName', '')).strip()
            if not name and code in subjects_map and subjects_map[code].strip():
                r['subjectName'] = subjects_map[code].strip()
            elif not name and code and code != 'Unresolved':
                r['subjectName'] = code

    errors = {}
    checked = []
    for index, row in enumerate(rows):
        try:
            if not isinstance(row, dict):
                raise ValueError('Invalid meeting row.')
            if str(row.get('subjectCode', '')).strip() == 'Unresolved' or row.get('unresolved'):
                raise ValueError('Resolve the subject code before confirming.')
            if not str(row.get('subjectName', '')).strip():
                raise ValueError('Subject name is required.')
            item = validate_session(row, 'review')
            if any(conflict(item, other) for other in checked):
                raise ValueError('Duplicate or overlapping meeting. Review both times.')
            checked.append(item)
        except (ValueError, TypeError) as exc:
            errors[str(index)] = str(exc)
    if errors:
        raise FieldErrors(errors)
    # Retry of an already committed upload is a no-op, even after a lost response.
    def save(state):
        from app.services.v2_store import digest
        key = digest(upload['fingerprint'])
        content_key = digest(json.dumps(rows, sort_keys=True))
        previous = state['imports'].get(key, {})
        if previous.get('contentKey') == content_key:
            return {'ok': True, 'duplicate': True}
        for session_id in previous.get('sessionIds', []):
            state['classSessions'].pop(session_id, None)
        result = confirm(state, dict(rows=rows, subjects=subjects_map, fingerprint=upload['fingerprint']))
        state['imports'][key]['contentKey'] = content_key
        state['imports'][key]['sessionIds'] = [key for result in result['results'] for key in result['sessionIds']]
        return result
    return store().atomic_v2(g.user['uid'], save,
                            profile_update={'schedule_confirmed': True,'onboarding_step':4}, upload_id=upload['id'])
