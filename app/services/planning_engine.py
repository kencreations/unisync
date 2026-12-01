from datetime import date, datetime
from zoneinfo import ZoneInfo
from app.algorithms.core import budget, allocate, conflicts

def recommend(profile, tasks, schedules, transactions, today=None):
    today = today or datetime.now(ZoneInfo('Asia/Manila')).date()
    money = budget(profile.get('allowance', 0), [t['amount'] for t in transactions], 7)
    active = [t for t in tasks if not t.get('completed')]
    costs = sum(t.get('cost',0) for t in active)
    return {'budget': money, 'project_costs': costs, 'cost_alert': costs > money['remaining'], 'conflicts': len(conflicts(schedules)), 'sessions': allocate(active, schedules, today, profile.get('study_hours',2)) if profile.get('personalization') else [], 'mode':'Rule-based Python planning; suggestions require your approval.'}
