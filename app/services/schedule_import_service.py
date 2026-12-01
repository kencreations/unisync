"""Extensible conservative parsers; every result must pass editable review."""
import re
from app.services.subject_service import DAYS, save_class
from app.services.v2_store import digest, stamp
DAY_MAP={'M':'Monday','MON':'Monday','MONDAY':'Monday','T':'Tuesday','TUE':'Tuesday','TUES':'Tuesday','TUESDAY':'Tuesday','W':'Wednesday','WED':'Wednesday','WEDNESDAY':'Wednesday','TH':'Thursday','THU':'Thursday','THURSDAY':'Thursday','F':'Friday','FRI':'Friday','FRIDAY':'Friday','S':'Saturday','SAT':'Saturday','SATURDAY':'Saturday','SUN':'Sunday','SUNDAY':'Sunday'}
TIME=r'(\d{1,2}(?::\d{2})?\s*(?:AM|PM)?)'

DAY_NAMES = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday']
SINGLE_DAYS_MAP = {
    'M': 'Monday', 'MON': 'Monday', 'MONDAY': 'Monday',
    'T': 'Tuesday', 'TUE': 'Tuesday', 'TUES': 'Tuesday', 'TUESDAY': 'Tuesday',
    'W': 'Wednesday', 'WED': 'Wednesday', 'WEDNESDAY': 'Wednesday',
    'TH': 'Thursday', 'THU': 'Thursday', 'THUR': 'Thursday', 'THURS': 'Thursday', 'THURSDAY': 'Thursday',
    'F': 'Friday', 'FRI': 'Friday', 'FRIDAY': 'Friday',
    'S': 'Saturday', 'SAT': 'Saturday', 'SATURDAY': 'Saturday',
    'SUN': 'Sunday', 'SUNDAY': 'Sunday',
}

COMPOUND_DAYS = {
    'MWF': ['Monday', 'Wednesday', 'Friday'],
    'TTH': ['Tuesday', 'Thursday'],
    'MW': ['Monday', 'Wednesday'],
    'TF': ['Tuesday', 'Friday'],
    'FS': ['Friday', 'Saturday'],
    'MTWTHF': ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday'],
}

TIME_PATTERN = r'(\d{1,2}(?::\d{2})?\s*(?:AM|PM)?)'
TIME_RANGE_REGEX = re.compile(TIME_PATTERN + r'\s*(?:[-–—]|(?:\s+to\s+))\s*' + TIME_PATTERN, re.I)

def normalize_time(value: str) -> str:
    match = re.fullmatch(r'(\d{1,2})(?::(\d{2}))?\s*(AM|PM)?', value.strip(), re.I)
    if not match:
        raise ValueError('Unrecognized time.')
    hour = int(match[1])
    minute = int(match[2] or 0)
    period = (match[3] or '').upper()
    if minute > 59 or (period and not 1 <= hour <= 12) or (not period and hour > 23):
        raise ValueError('Invalid time.')
    if period:
        hour = (hour % 12) + (12 if period == 'PM' else 0)
    return f'{hour:02d}:{minute:02d}'

def normalize_time_pair(t1: str, t2: str) -> tuple[str, str, list[str]]:
    """Normalizes start and end times, handling missing AM/PM context."""
    warnings = []
    m1 = re.fullmatch(r'(\d{1,2})(?::(\d{2}))?\s*(AM|PM)?', t1.strip(), re.I)
    m2 = re.fullmatch(r'(\d{1,2})(?::(\d{2}))?\s*(AM|PM)?', t2.strip(), re.I)
    if not m1 or not m2:
        raise ValueError('Unrecognized time format.')
    
    h1, min1, p1 = int(m1[1]), int(m1[2] or 0), (m1[3] or '').upper()
    h2, min2, p2 = int(m2[1]), int(m2[2] or 0), (m2[3] or '').upper()

    # If only one has AM/PM, infer the other or flag warning
    if p2 and not p1:
        if p2 == 'PM':
            if h1 < 12 and h1 <= h2:
                p1 = 'PM'
            elif 7 <= h1 <= 11:
                p1 = 'AM'
            elif h1 == 12:
                p1 = 'PM'
            else:
                p1 = 'PM'
        elif p2 == 'AM':
            p1 = 'AM'
    elif p1 and not p2:
        p2 = p1

    # Unsuffixed times are treated as explicit 24-hour values, never shifted to afternoon.
    if bool(m1[3]) != bool(m2[3]):
        warnings.append('AM/PM was omitted on one time; verify against the document.')

    # Convert to 24-hour integers
    if p1 == 'PM' and h1 != 12:
        h1 += 12
    elif p1 == 'AM' and h1 == 12:
        h1 = 0
    if p2 == 'PM' and h2 != 12:
        h2 += 12
    elif p2 == 'AM' and h2 == 12:
        h2 = 0

    if min1 > 59 or min2 > 59 or not (0 <= h1 <= 23) or not (0 <= h2 <= 23):
        raise ValueError('Invalid time range numbers.')

    start_str = f'{h1:02d}:{min1:02d}'
    end_str = f'{h2:02d}:{min2:02d}'

    if start_str >= end_str:
        warnings.append('End time must follow start time. Please correct.')
    
    return start_str, end_str, warnings

def extract_days_from_line(line: str) -> list[str]:
    """Identifies days or multi-day combinations from schedule text."""
    # 1. Day Range Check: e.g. "Monday-Wednesday" or "Mon to Fri"
    range_match = re.search(
        r'\b(MON|MONDAY|TUE|TUESDAY|WED|WEDNESDAY|THU|THURSDAY|FRI|FRIDAY|SAT|SATURDAY|SUN|SUNDAY)\s*(?:[-–—]|TO)\s*(MON|MONDAY|TUE|TUESDAY|WED|WEDNESDAY|THU|THURSDAY|FRI|FRIDAY|SAT|SATURDAY|SUN|SUNDAY)\b',
        line,
        re.I
    )
    if range_match:
        d1 = SINGLE_DAYS_MAP.get(range_match[1].upper())
        d2 = SINGLE_DAYS_MAP.get(range_match[2].upper())
        if d1 and d2:
            i1 = DAY_NAMES.index(d1)
            i2 = DAY_NAMES.index(d2)
            if i1 <= i2:
                return DAY_NAMES[i1:i2+1]

    # 2. Compound day codes (e.g. MWF, TTH, M-W, T/TH)
    for comp_key, days_list in COMPOUND_DAYS.items():
        pattern = r'\b' + re.escape(comp_key) + r'\b'
        if re.search(pattern, line, re.I):
            return list(days_list)
        # Also check with separators like T/TH or M-W
        separated = comp_key.replace('TH', '/TH').replace('W', '/W').replace('F', '/F').strip('/')
        if re.search(r'\b' + re.escape(separated) + r'\b', line, re.I):
            return list(days_list)

    # 3. Individual day tokens
    tokens = re.findall(
        r'\b(MONDAY|TUESDAY|WEDNESDAY|THURSDAY|FRIDAY|SATURDAY|SUNDAY|MON|TUES?|WED|THURS?|FRI|SAT|SUN|TH|M|T|W|F|S)\b',
        line,
        re.I
    )
    result = []
    for t in tokens:
        day_str = SINGLE_DAYS_MAP.get(t.upper())
        if day_str and day_str not in result:
            result.append(day_str)
    return result

def line_parser(text: str) -> tuple[list[dict], list[str]]:
    rows = []
    unparsed = []

    for line in text.splitlines():
        line_clean = line.strip()
        if not line_clean:
            continue

        # Clean OCR concatenation artifacts (e.g. "MATH21TTH" -> "MATH 21 TTH")
        normalized_line = re.sub(r'([A-Za-z]{2,})(\d+)', r'\1 \2', line_clean)
        normalized_line = re.sub(r'(\d+)([A-Za-z]{2,})', r'\1 \2', normalized_line)
        normalized_line = re.sub(r'([A-Za-z])(\d{1,2}:\d{2})', r'\1 \2', normalized_line)
        normalized_line = re.sub(r'(\d{1,2}:\d{2})([A-Za-z])', r'\1 \2', normalized_line)

        match = TIME_RANGE_REGEX.search(normalized_line)
        days = extract_days_from_line(normalized_line)

        if not match or not days:
            unparsed.append(line_clean)
            continue

        try:
            start, end, time_warnings = normalize_time_pair(match[1], match[2])
            warnings = ['Verify subject, day, time, and room against the source.'] + time_warnings


            prefix = normalized_line[:match.start()].strip()
            suffix = normalized_line[match.end():].strip()
            # Subject Code Extraction
            code_match = re.search(r'\b([A-Z]{2,8}\s*[-]?\s*\d{2,5}[A-Z]?)\b', prefix, re.I)
            if not code_match:
                # Try finding code anywhere in the line
                code_match = re.search(r'\b([A-Z]{2,8}\s*[-]?\s*\d{2,5}[A-Z]?)\b', normalized_line, re.I)

            subject_code = code_match[1].upper().strip() if code_match else ''

            # Subject Name Extraction
            name = prefix
            if code_match and code_match[0] in name:
                name = name.replace(code_match[0], '', 1)
            # Remove any day tokens that appeared in the name
            name = re.sub(
                r'\b(MWF|TTH|T-TH|T/TH|MW|TF|FS|MONDAY|TUESDAY|WEDNESDAY|THURSDAY|FRIDAY|SATURDAY|SUNDAY|MON|TUES?|WED|THURS?|FRI|SAT|SUN|TH|M|T|W|F|S)\b',
                '',
                name,
                flags=re.I
            ).strip(' |,;-')

            if not name:
                name = subject_code or 'Verify subject name'

            # Lecture / Laboratory Distinction
            session_type = 'Lecture'
            if re.search(r'\b(LAB|LABORATORY)\b', line_clean, re.I):
                session_type = 'Laboratory'
            elif re.search(r'\b(TUT|TUTORIAL)\b', line_clean, re.I):
                session_type = 'Tutorial'
            elif re.search(r'\b(SEM|SEMINAR)\b', line_clean, re.I):
                session_type = 'Seminar'

            # Room Extraction
            room = ''
            room_match = re.search(r'(?:ROOM|RM|LAB|BUILDING|BLDG|CL|RM\.)[:. ]*([A-Za-z0-9_-]+)', suffix, re.I)
            if room_match:
                room = room_match[1].strip()
            else:
                # Clean prefix words from suffix
                cleaned_suffix = re.sub(r'^(ROOM|RM|RM\.)[:. ]*', '', suffix, flags=re.I).strip(' |,;-')
                room = cleaned_suffix[:160]

            # Instructor Extraction if present
            instructor = ''
            inst_match = re.search(r'\b(?:PROF\.|DR\.|ENGR\.|MR\.|MS\.|INSTRUCTOR:|TEACHER:)\s*([A-Za-z\s,.-]+)', suffix, re.I)
            if inst_match:
                instructor = inst_match[1].strip().split(';')[0].split('|')[0][:160]

            for day in days:
                rows.append({
                    'subjectCode': subject_code,
                    'subjectName': name,
                    'dayOfWeek': day,
                    'startTime': start,
                    'endTime': end,
                    'room': room,
                    'sessionType': session_type,
                    'instructor': instructor,
                    'warnings': warnings,
                    'confidence': 'review required'
                })

        except ValueError:
            unparsed.append(line_clean)

    return rows, unparsed

WEEKDAY_MAP = {
    'mon': 'Monday', 'tue': 'Tuesday', 'wed': 'Wednesday',
    'thu': 'Thursday', 'fri': 'Friday', 'sat': 'Saturday', 'sun': 'Sunday',
    'monday': 'Monday', 'tuesday': 'Tuesday', 'wednesday': 'Wednesday',
    'thursday': 'Thursday', 'friday': 'Friday', 'saturday': 'Saturday', 'sunday': 'Sunday'
}

def clean_cell(val):
    if not val:
        return ''
    lines = [l.strip() for l in str(val).splitlines() if l.strip()]
    text = ' '.join(lines).strip()
    text = re.sub(r'\bRM\s+(\d+)', r'RM\1', text, flags=re.I)
    text = re.sub(r'\s+', ' ', text)
    return text

def is_continuation(val):
    v = clean_cell(val).lower()
    return v in ['-do-', '- do -', 'do.', 'do', '"', "''", '〃', '”', '“', '-do', 'do-']

def parse_time_interval(val):
    clean = re.sub(r'\s+', ' ', str(val).strip())
    m = re.search(r'(\d{1,2}:\d{2}\s*(?:AM|PM)?)\s*[-–—]\s*(\d{1,2}:\d{2}\s*(?:AM|PM)?)', clean, re.I)
    if not m:
        return None, None
    t1, t2 = m.group(1).strip(), m.group(2).strip()

    m1 = re.search(r'(AM|PM)', t1, re.I)
    m2 = re.search(r'(AM|PM)', t2, re.I)
    if not m1 and m2:
        t1 += ' ' + m2.group(1)
    elif m1 and not m2:
        t2 += ' ' + m1.group(1)

    def to_24h(t):
        match = re.search(r'(\d{1,2}):(\d{2})\s*(AM|PM)?', t, re.I)
        if not match:
            return t
        h = int(match.group(1))
        mins = int(match.group(2))
        period = (match.group(3) or '').upper()
        if period == 'PM' and h < 12:
            h += 12
        elif period == 'AM' and h == 12:
            h = 0
        return f'{h:02d}:{mins:02d}'

    start_24 = to_24h(t1)
    end_24 = to_24h(t2)
    return start_24, end_24

def parse_timetable_matrix(raw_rows: list) -> dict | None:
    if not raw_rows or len(raw_rows) < 3:
        return None

    weekday_row_idx = None
    subcol_row_idx = None

    for idx, r in enumerate(raw_rows[:4]):
        tokens = [clean_cell(c).lower() for c in r if c]
        if any(tok in WEEKDAY_MAP or any(d in tok for d in ['mon','tue','wed','thu','fri','sat','sun']) for tok in tokens):
            weekday_row_idx = idx
            break

    if weekday_row_idx is None:
        return None

    header_weekdays = raw_rows[weekday_row_idx]
    if weekday_row_idx + 1 < len(raw_rows):
        subcol_row_idx = weekday_row_idx + 1
        header_subcols = raw_rows[subcol_row_idx]
    else:
        header_subcols = []

    day_columns = {}
    current_day = None

    for c_idx in range(1, len(header_weekdays)):
        cell_val = clean_cell(header_weekdays[c_idx]).lower()
        matched_day = None
        for k, v in WEEKDAY_MAP.items():
            if k == cell_val or cell_val.startswith(k):
                matched_day = v
                break
        if matched_day:
            current_day = matched_day

        if current_day:
            if current_day not in day_columns:
                day_columns[current_day] = {}
            sub_val = clean_cell(header_subcols[c_idx]).lower() if c_idx < len(header_subcols) else ''
            if 'room' in sub_val:
                day_columns[current_day]['room_col'] = c_idx
            elif 'subj' in sub_val or 'course' in sub_val:
                day_columns[current_day]['subj_col'] = c_idx
            else:
                if 'subj_col' not in day_columns[current_day]:
                    day_columns[current_day]['subj_col'] = c_idx
                else:
                    day_columns[current_day]['room_col'] = c_idx

    if not day_columns:
        return None

    data_start_idx = (subcol_row_idx + 1) if subcol_row_idx is not None else (weekday_row_idx + 1)

    all_meetings = []
    warnings = []

    for day_name in ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday']:
        if day_name not in day_columns:
            continue
        cols = day_columns[day_name]
        s_col = cols.get('subj_col')
        r_col = cols.get('room_col')
        if s_col is None or r_col is None:
            continue

        current_meeting = None

        for r_idx in range(data_start_idx, len(raw_rows)):
            row = raw_rows[r_idx]
            time_raw = row[0] if len(row) > 0 else ''
            start_t, end_t = parse_time_interval(time_raw)
            if not start_t or not end_t:
                continue

            raw_subj = clean_cell(row[s_col] if s_col < len(row) else '')
            raw_room = clean_cell(row[r_col] if r_col < len(row) else '')

            is_blank = not raw_subj and not raw_room

            if is_blank:
                if current_meeting:
                    all_meetings.append(current_meeting)
                    current_meeting = None
                continue

            is_subj_cont = is_continuation(raw_subj)
            is_room_cont = is_continuation(raw_room)

            if current_meeting and current_meeting['endTime'] == start_t:
                can_continue = True

                if is_subj_cont:
                    eff_subj = current_meeting['subjectCode']
                elif raw_subj == current_meeting['subjectCode']:
                    eff_subj = current_meeting['subjectCode']
                else:
                    can_continue = False

                if is_room_cont:
                    eff_room = current_meeting['room']
                elif raw_room == current_meeting['room']:
                    eff_room = current_meeting['room']
                elif not raw_room and current_meeting['room']:
                    eff_room = current_meeting['room']
                else:
                    can_continue = False

                if can_continue:
                    current_meeting['endTime'] = end_t
                    continue
                else:
                    all_meetings.append(current_meeting)
                    current_meeting = None
            elif current_meeting:
                all_meetings.append(current_meeting)
                current_meeting = None

            is_unresolved = False
            if is_subj_cont:
                eff_subj = 'Unresolved'
                is_unresolved = True
                warnings.append(f'One {day_name} meeting has an unresolved subject code.')
            else:
                eff_subj = raw_subj or 'Unresolved'
                if not raw_subj:
                    is_unresolved = True
                    warnings.append(f'One {day_name} meeting has an empty subject code.')

            if is_room_cont:
                eff_room = 'TBA'
            else:
                eff_room = raw_room or 'TBA'

            session_type = 'Lecture'
            if 'lab' in eff_room.lower() or 'lab' in eff_subj.lower():
                session_type = 'Laboratory'

            current_meeting = {
                'subjectCode': eff_subj,
                'subjectName': '' if is_unresolved else eff_subj,
                'dayOfWeek': day_name,
                'startTime': start_t,
                'endTime': end_t,
                'room': eff_room,
                'sessionType': session_type,
                'unresolved': is_unresolved,
                'confidence': 'matrix extraction'
            }

        if current_meeting:
            all_meetings.append(current_meeting)

    unique_codes = sorted(list(set(m['subjectCode'] for m in all_meetings if not m['unresolved'])))
    unresolved_count = sum(1 for m in all_meetings if m['unresolved'])

    status = 'partial' if unresolved_count > 0 else ('success' if all_meetings else 'no_matches')

    return {
        'status': status,
        'subject_count': len(unique_codes),
        'meeting_count': len(all_meetings),
        'unresolved_count': unresolved_count,
        'subjects': [{'code': c, 'name': ''} for c in unique_codes],
        'meetings': all_meetings,
        'rows': all_meetings,
        'unparsed': [],
        'warnings': list(dict.fromkeys(warnings))
    }

def is_timetable_matrix(tables: list = None, text: str = '') -> bool:
    if tables and isinstance(tables, list):
        for tab in tables:
            if isinstance(tab, list) and len(tab) >= 3 and len(tab[0]) >= 3:
                for r in tab[:3]:
                    row_str = ' '.join(str(c or '').lower() for c in r)
                    if sum(1 for d in ['mon', 'tue', 'wed', 'thu', 'fri', 'sat', 'sun'] if d in row_str) >= 2:
                        return True
    return False

PARSERS = {'generic-lines': line_parser}

def parse(text: str, parser: str = 'generic-lines', tables: list = None) -> dict:
    if not isinstance(text, str) or len(text) > 100000:
        raise ValueError('Text is too long.')

    # Check for timetable matrix tables first
    if tables and isinstance(tables, list):
        for tab in tables:
            matrix_result = parse_timetable_matrix(tab)
            if matrix_result and matrix_result['meeting_count'] > 0:
                return matrix_result

    if parser not in PARSERS:
        raise ValueError('Unknown portal parser.')

    rows, unparsed = PARSERS[parser](text)
    warnings = ['Layout is not assumed. Please review and correct each row before confirming.']
    if not rows and text.strip():
        warnings = ['Your document was uploaded, but its schedule layout could not be recognized. Correct or add classes manually.']
    elif unparsed:
        warnings.append('Some lines could not be fully parsed. Please check if any classes are missing.')

    unique_codes = sorted(list(set(r.get('subjectCode') for r in rows if r.get('subjectCode') and r.get('subjectCode') != 'Unresolved')))
    unresolved_count = sum(1 for r in rows if r.get('unresolved'))
    status = 'no_matches' if not rows else ('partial' if unresolved_count > 0 else 'success')

    return {
        'status': status,
        'subject_count': len(unique_codes),
        'meeting_count': len(rows),
        'unresolved_count': unresolved_count,
        'subjects': [{'code': c, 'name': ''} for c in unique_codes],
        'meetings': rows,
        'rows': rows[:100],
        'unparsed': unparsed[:100],
        'warnings': list(dict.fromkeys(warnings))
    }

def confirm(state: dict, data: dict) -> dict:
    rows = data.get('rows')
    if not isinstance(rows, list) or not 1 <= len(rows) <= 100:
        raise ValueError('Review 1–100 schedule rows before importing.')

    subjects_map = data.get('subjects', {})
    if isinstance(subjects_map, list):
        subjects_map = {s.get('code', ''): s.get('name', '') for s in subjects_map if isinstance(s, dict)}

    results = []
    for row in rows:
        code = str(row.get('subjectCode', '')).strip()
        name = str(row.get('subjectName', '')).strip()
        if not name and code in subjects_map and subjects_map[code].strip():
            name = subjects_map[code].strip()
        if not name:
            name = code or 'Untitled subject'
        explicit = row.get('subjectId')
        matches = [x for x in state['subjects'].values() if not x.get('archivedAt') and ((code and x['subjectCode'].casefold() == code.casefold()) or (not code and x['subjectName'].casefold() == name.casefold()))]
        if len(matches) > 1 and not explicit:
            raise ValueError('Multiple subjects match this code. Choose an existing subject explicitly.')
        sid = explicit or (matches[0]['id'] if matches else None)
        payload = dict(
            subjectId=sid,
            subjectCode=code,
            subjectName=name,
            color=row.get('color', '#6654a4'),
            instructor=row.get('instructor', ''),
            sessions=[dict(row, subjectCode=code, subjectName=name, timezone=row.get('timezone', 'Asia/Manila'))]
        )
        results.append(save_class(state, payload))
    fingerprint = data.get('fingerprint', '')
    if fingerprint:
        state['imports'][digest(fingerprint)] = dict(stamp({'fingerprint': fingerprint, 'kind': 'schedule', 'count': len(rows)}), id=digest(fingerprint))
    return {'imported': len(rows), 'results': results}
