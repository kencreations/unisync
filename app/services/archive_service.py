"""Protect active references while retaining archived records and history."""
from app.services.v2_store import get_active, now
from app.services.finance_service import balances

KINDS = {'personalEvents', 'subjects', 'classSessions', 'tasks', 'projects', 'accounts', 'budgets',
         'savingsGoals', 'bills', 'savedLocations', 'commuteRoutes', 'grades', 'gradingTemplates'}


def archive_record(state, data):
    kind, key = data.get('kind'), data.get('id')
    if kind not in KINDS:
        raise ValueError('This record cannot be archived.')
    item = get_active(state, kind, key)
    active = lambda collection: (x for x in state[collection].values() if not x.get('archivedAt'))
    if kind == 'subjects' and any(x['subjectId'] == key for x in active('classSessions')):
        raise ValueError('Archive its class sessions first. Linked task and grade history will be retained.')
    if kind == 'tasks' and any(key in x.get('dependencies', []) and x.get('status') != 'done' for x in active('tasks')):
        raise ValueError('Remove this dependency from active tasks before archiving it.')
    if kind == 'projects' and any(x.get('projectId') == key and x.get('status') != 'done' for x in active('tasks')):
        raise ValueError('Complete or reassign active project tasks before archiving this project.')
    if kind == 'accounts':
        if balances(state).get(key, 0) != 0:
            raise ValueError('Reconcile or transfer the remaining wallet balance before archiving.')
        if any(x.get('accountId') == key for x in active('savingsGoals')):
            raise ValueError('Archive or reassign linked savings goals first.')
        for loan in active('obligations'):
            paid = sum(x['amountCents'] for x in state['repayments'].values() if x['obligationId'] == loan['id'])
            if loan.get('accountId') == key and paid < loan['principalCents']:
                raise ValueError('Settle linked loans before archiving this wallet.')
    if kind == 'savedLocations':
        if any(key in (x.get('originId'), x.get('destinationId')) for x in active('commuteRoutes')) or any(x.get('campusLocationId') == key for x in active('classSessions')):
            raise ValueError('Reassign linked routes and class locations first.')
    item['archivedAt'] = now()
    item['updatedAt'] = item['archivedAt']
    return {'ok': True}
