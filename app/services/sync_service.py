"""Idempotent, version-checked offline task/event operations."""
import json
from app.services.v2_store import identifier, digest, now
from app.services.task_service import save_task
from app.services.event_service import save_event


class SyncConflict(ValueError):
    pass


def apply_operation(state, operation):
    if not isinstance(operation,dict) or not operation.get('operationId'):
        raise ValueError('A stable operation ID is required.')
    operation_id = identifier(operation.get('operationId'))
    kind = operation.get('kind')
    if kind not in ('tasks', 'personalEvents'):
        raise ValueError('Only tasks and personal events support offline editing.')
    data = operation.get('data')
    if not isinstance(data, dict) or not data.get('id'):
        raise ValueError('A stable record ID is required.')
    key = identifier(data['id'])
    fingerprint = digest(json.dumps(operation, sort_keys=True))
    previous = state['syncOperations'].get(operation_id)
    if previous:
        if previous['fingerprint'] != fingerprint:
            raise SyncConflict('This operation ID was already used with different changes.')
        return dict(previous['result'], duplicate=True)
    current = state[kind].get(key)
    expected = operation.get('expectedVersion')
    if current and (current.get('archivedAt') or not expected or expected != current.get('updatedAt')):
        raise SyncConflict('This record changed on the server. Review both versions before resubmitting.')
    if not current and expected:
        raise SyncConflict('The original record no longer exists.')
    result = (save_task if kind == 'tasks' else save_event)(state, data)
    result.update(version=state[kind][key]['updatedAt'])
    state['syncOperations'][operation_id] = {'id': operation_id, 'fingerprint': fingerprint,
        'result': result, 'createdAt': now()}
    return result
