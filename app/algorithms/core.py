from datetime import date, datetime, timedelta
from math import isfinite

def number(value, minimum=0, maximum=100000000):
    value = float(value)
    if not isfinite(value) or not minimum <= value <= maximum: raise ValueError('Number is out of range.')
    return value

def weighted_grade(items):
    if not items: return None
    total = sum(number(i['weight'], 0, 100) for i in items)
    if abs(total - 100) > 0.001: raise ValueError('Grade weights must total 100%.')
    return round(sum(number(i['score'], 0, 100) * number(i['weight'], 0, 100) / 100 for i in items), 2)

def target_score(target, earned, remaining_weight):
    weight = number(remaining_weight, 0.01, 100)
    return round((number(target, 0, 100) - number(earned, 0, 100)) * 100 / weight, 2)

def budget(allowance, expenses, days):
    remaining = round(number(allowance) - sum(number(x) for x in expenses), 2)
    days = int(days)
    if days < 1: raise ValueError('Days must be positive.')
    return {'remaining': remaining, 'daily_limit': round(max(0, remaining) / days, 2), 'alert': remaining < 0}

def urgency(due, today=None):
    days = (date.fromisoformat(due) - (today or date.today())).days
    return 100 if days <= 0 else max(0, 100 - days * 10)

def priority(task, today=None):
    return round(urgency(task['due'], today) * .6 + number(task.get('importance', 3), 1, 5) * 8, 1)

def overlaps(a, b): return a['day'] == b['day'] and a['start'] < b['end'] and b['start'] < a['end']
def conflicts(items):
    return [(a, b) for i, a in enumerate(items) for b in items[i+1:] if overlaps(a,b)]

def allocate(tasks, schedules, start, daily_hours=2):
    sessions = []
    occupied = list(schedules)
    for task in sorted(tasks, key=lambda t: priority(t, start), reverse=True):
        remaining = number(task.get('hours', 1), .25, 1000)
        due = date.fromisoformat(task['due'])
        for offset in range(min(30, max(0, (due-start).days + 1))):
            day = start + timedelta(days=offset)
            used = sum(s['hours'] for s in sessions if s.get('date') == day.isoformat())
            for hour in range(8, 21):
                length = min(1, remaining, max(0, daily_hours-used))
                if length <= 0 or sum('date' in s for s in sessions) >= 200: break
                slot = {'day': day.strftime('%A'), 'start': f'{hour:02}:00', 'end': (datetime.combine(day, datetime.min.time()) + timedelta(hours=hour+length)).strftime('%H:%M')}
                if any(overlaps(slot, s) and (not s.get('date') or s['date']==day.isoformat()) and (not s.get('effectiveStartDate') or s['effectiveStartDate']<=day.isoformat()) and (not s.get('effectiveEndDate') or s['effectiveEndDate']>=day.isoformat()) for s in occupied): continue
                item = dict(slot, date=day.isoformat(), title=task['title'], hours=length)
                sessions.append(item); occupied.append(item)
                remaining -= length; used += length
        if remaining > 0: sessions.append({'title': task['title'], 'unallocated_hours': round(remaining,2)})
    return sessions
