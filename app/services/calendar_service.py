"""Weekly timetable calendar grid model and presentation utilities.
Prepares meetings and subjects for a visual weekly calendar grid matching modern pastel card design.
"""
from datetime import datetime
from zoneinfo import ZoneInfo

CALENDAR_PALETTE = [
    {
        'bg': '#e0fbf6',
        'border': '#b8f2e6',
        'title': '#0e5349',
        'sub': '#156d60',
        'time': '#0e5349',
        'dots': '#0e5349',
    },
    {
        'bg': '#f0eaf9',
        'border': '#e0d4f5',
        'title': '#491d80',
        'sub': '#652da8',
        'time': '#491d80',
        'dots': '#491d80',
    },
    {
        'bg': '#fdf1ee',
        'border': '#fadcd6',
        'title': '#8a2c1b',
        'sub': '#a83e2a',
        'time': '#8a2c1b',
        'dots': '#8a2c1b',
    },
    {
        'bg': '#e3f2fd',
        'border': '#c8e4fa',
        'title': '#0d4872',
        'sub': '#196399',
        'time': '#0d4872',
        'dots': '#0d4872',
    },
    {
        'bg': '#fef7e6',
        'border': '#fce8be',
        'title': '#744f05',
        'sub': '#93680e',
        'time': '#744f05',
        'dots': '#744f05',
    },
    {
        'bg': '#e9f6ed',
        'border': '#cfebd6',
        'title': '#195329',
        'sub': '#27773f',
        'time': '#195329',
        'dots': '#195329',
    },
]

WEEKDAYS = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday']


def format_time_12h(val: str) -> str:
    """Formats 24h 'HH:MM' string to compact 12h format: '9 am', '11 am', '1:30 pm'."""
    if not val or not isinstance(val, str) or ':' not in val:
        return val or ''
    parts = val.split(':')
    try:
        h = int(parts[0])
        m = int(parts[1]) if len(parts) > 1 else 0
        ampm = 'am' if h < 12 else 'pm'
        h12 = h % 12
        if h12 == 0:
            h12 = 12
        if m == 0:
            return f'{h12} {ampm}'
        return f'{h12}:{m:02d} {ampm}'
    except Exception:
        return val


def format_time_ampm(val: str, use_24h: bool = False) -> str:
    """Formats 24h 'HH:MM' or ISO datetime string to standard 12-hour '7:00 AM' / '12:00 PM' / '12:00 AM'."""
    if not val or not isinstance(val, str):
        return val or ''
    raw = val.strip()
    if 'T' in raw:
        raw = raw.split('T', 1)[1][:5]
    if ':' not in raw:
        return val
    parts = raw.split(':')
    try:
        h = int(parts[0])
        m = int(parts[1][:2]) if len(parts) > 1 else 0
        if use_24h:
            return f'{h:02d}:{m:02d}'
        ampm = 'AM' if h < 12 else 'PM'
        h12 = h % 12
        if h12 == 0:
            h12 = 12
        return f'{h12}:{m:02d} {ampm}'
    except Exception:
        return val


def format_time_range_ampm(start_val: str, end_val: str, use_24h: bool = False) -> str:
    """Formats start and end times into '7:00 AM – 10:00 AM'."""
    return f'{format_time_ampm(start_val, use_24h)} – {format_time_ampm(end_val, use_24h)}'


def format_time_range(start_val: str, end_val: str) -> str:
    """Formats start and end times into '9 am - 11 am' or '11 am - 2 pm'."""
    s = format_time_12h(start_val)
    e = format_time_12h(end_val)
    return f"{s} - {e}"


def parse_mins(val: str) -> int:
    """Converts 'HH:MM' to minutes past midnight."""
    if not val or ':' not in val:
        return 0
    try:
        parts = val.split(':')
        return int(parts[0]) * 60 + int(parts[1])
    except Exception:
        return 0


def prepare_calendar_grid(
    meetings: list,
    subjects_list: list,
    start_hour: int = 7,
    end_hour: int = 20,
    hour_height: int = 64,
    today_day: str = None
) -> dict:
    """
    Transforms raw class meetings and subjects into a visual weekly timetable grid.
    Computes top offset, card height, 12h time ranges, pastel color schemes,
    and side-by-side overlap positioning for concurrent meetings.
    """
    if today_day is None:
        today_day = datetime.now(ZoneInfo('Asia/Manila')).strftime('%A')

    subjects_map = {
        s.get('id'): s for s in subjects_list if isinstance(s, dict) and s.get('id')
    }

    # Deterministic palette assignment for consistent subject coloring
    subject_keys = sorted(list({
        s.get('subjectCode') or s.get('id')
        for s in subjects_list if isinstance(s, dict) and (s.get('subjectCode') or s.get('id'))
    }))
    color_map = {}
    for idx, key in enumerate(subject_keys):
        color_map[key] = CALENDAR_PALETTE[idx % len(CALENDAR_PALETTE)]

    grid_by_day = {d: [] for d in WEEKDAYS}
    min_calendar_mins = start_hour * 60
    scale = hour_height / 60.0

    valid_meetings = [m for m in meetings if not m.get('archivedAt')]

    for m in valid_meetings:
        day = m.get('dayOfWeek')
        if day not in grid_by_day:
            continue

        subj = subjects_map.get(m.get('subjectId'), {})
        code = m.get('subjectCode') or subj.get('subjectCode') or subj.get('subjectName') or 'Class'
        name = subj.get('subjectName') or m.get('subjectName') or ''
        theme = color_map.get(code, color_map.get(subj.get('id'), CALENDAR_PALETTE[0]))

        start_mins = parse_mins(m.get('startTime'))
        end_mins = parse_mins(m.get('endTime'))
        if end_mins <= start_mins:
            end_mins = start_mins + 60

        top_px = max(0, (start_mins - min_calendar_mins) * scale)
        height_px = max(44, (end_mins - start_mins) * scale)

        grid_by_day[day].append({
            'raw': m,
            'id': m.get('id', ''),
            'subjectId': m.get('subjectId', ''),
            'subjectCode': code,
            'subjectName': name,
            'sessionType': m.get('sessionType') or 'Lecture',
            'room': m.get('room') or '',
            'instructor': m.get('instructor') or subj.get('instructor') or '',
            'startTime': m.get('startTime'),
            'endTime': m.get('endTime'),
            'timeRange': format_time_range(m.get('startTime'), m.get('endTime')),
            'start_mins': start_mins,
            'end_mins': end_mins,
            'top_px': round(top_px, 1),
            'height_px': round(height_px, 1),
            'theme': theme,
            'col_index': 0,
            'total_cols': 1,
        })

    # Side-by-side overlap resolution for concurrent sessions
    for day, items in grid_by_day.items():
        items.sort(key=lambda x: (x['start_mins'], -x['end_mins']))
        for i, it1 in enumerate(items):
            overlaps = [it1]
            for j, it2 in enumerate(items):
                if i != j:
                    if max(it1['start_mins'], it2['start_mins']) < min(it1['end_mins'], it2['end_mins']):
                        overlaps.append(it2)
            if len(overlaps) > 1:
                overlaps.sort(key=lambda x: x['start_mins'])
                for col_idx, item in enumerate(overlaps):
                    item['col_index'] = col_idx
                    item['total_cols'] = max(item['total_cols'], len(overlaps))

    # Generate hour markers for the time gutter
    hours = []
    for h in range(start_hour, end_hour + 1):
        ampm = 'am' if h < 12 else 'pm'
        h12 = h % 12
        if h12 == 0:
            h12 = 12
        hours.append({
            'hour24': h,
            'label': f"{h12} {ampm}",
            'top_px': (h - start_hour) * hour_height,
        })

    active_days = [d for d in WEEKDAYS if len(grid_by_day[d]) > 0]
    total_height = (end_hour - start_hour) * hour_height

    return {
        'days': WEEKDAYS,
        'today_day': today_day,
        'hours': hours,
        'grid_by_day': grid_by_day,
        'total_height': total_height,
        'hour_height': hour_height,
        'total_sessions': len(valid_meetings),
        'active_days_count': len(active_days),
        'start_hour': start_hour,
        'end_hour': end_hour,
    }

