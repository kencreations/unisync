"""Stage-one relational integrity for existing task relationships.

JSON payloads remain authoritative during this compatibility stage. These tables
enforce same-owner references on every atomic write after explicit migration.
"""
import json

SCHEMA = """
CREATE TABLE IF NOT EXISTS integrity_migrations (
 uid TEXT PRIMARY KEY REFERENCES users(uid), version INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS task_project_links (
 uid TEXT NOT NULL, task_kind TEXT NOT NULL DEFAULT 'tasks' CHECK(task_kind='tasks'),
 task_id TEXT NOT NULL, project_kind TEXT NOT NULL DEFAULT 'projects' CHECK(project_kind='projects'),
 project_id TEXT NOT NULL, PRIMARY KEY(uid,task_id),
 FOREIGN KEY(uid,task_kind,task_id) REFERENCES records(uid,kind,id) DEFERRABLE INITIALLY DEFERRED,
 FOREIGN KEY(uid,project_kind,project_id) REFERENCES records(uid,kind,id) DEFERRABLE INITIALLY DEFERRED);
CREATE TABLE IF NOT EXISTS task_dependency_links (
 uid TEXT NOT NULL, kind TEXT NOT NULL DEFAULT 'tasks' CHECK(kind='tasks'),
 task_id TEXT NOT NULL, dependency_id TEXT NOT NULL,
 PRIMARY KEY(uid,task_id,dependency_id), CHECK(task_id<>dependency_id),
 FOREIGN KEY(uid,kind,task_id) REFERENCES records(uid,kind,id) DEFERRABLE INITIALLY DEFERRED,
 FOREIGN KEY(uid,kind,dependency_id) REFERENCES records(uid,kind,id) DEFERRABLE INITIALLY DEFERRED);
"""


def sync_links(db, uid, tasks):
    # Kahn's algorithm detects cycles without recursion limits on large imports.
    incoming={key:0 for key in tasks}
    children={key:[] for key in tasks}
    for key,task in tasks.items():
        dependencies=task.get('dependencies',[])
        if not isinstance(dependencies,list) or any(not isinstance(x,str) for x in dependencies):
            raise ValueError('Invalid legacy dependency list; migration was not applied.')
        for dependency in dependencies:
            if dependency in tasks:
                incoming[key]+=1
                children[dependency].append(key)
    ready=[key for key,count in incoming.items() if count==0]
    visited=0
    while ready:
        key=ready.pop();visited+=1
        for child in children[key]:
            incoming[child]-=1
            if incoming[child]==0:ready.append(child)
    if visited!=len(tasks):
        raise ValueError('Circular task dependencies found; migration was not applied.')
    db.execute('DELETE FROM task_dependency_links WHERE uid=?', (uid,))
    db.execute('DELETE FROM task_project_links WHERE uid=?', (uid,))
    for key, task in tasks.items():
        if task.get('projectId'):
            db.execute('INSERT INTO task_project_links(uid,task_id,project_id) VALUES(?,?,?)',
                       (uid, key, task['projectId']))
        for dependency in task.get('dependencies', []):
            db.execute('INSERT INTO task_dependency_links(uid,task_id,dependency_id) VALUES(?,?,?)',
                       (uid, key, dependency))


def migrate(store):
    """All users in one transaction. Retry rebuilds links without modifying records."""
    with store.connect() as db:
        db.execute('BEGIN IMMEDIATE')
        before = db.execute('SELECT COUNT(*) AS total FROM records').fetchone()['total']
        users = list(db.execute('SELECT uid FROM users'))
        for user in users:
            uid = user['uid']
            tasks = {r['id']: json.loads(r['data']) for r in db.execute(
                "SELECT id,data FROM records WHERE uid=? AND kind='tasks'", (uid,))}
            sync_links(db, uid, tasks)
            db.execute('INSERT INTO integrity_migrations(uid,version) VALUES(?,1) ON CONFLICT(uid) DO UPDATE SET version=1', (uid,))
        if db.execute('PRAGMA foreign_key_check').fetchone():
            raise ValueError('Migration found invalid relationships; original records are unchanged.')
        after = db.execute('SELECT COUNT(*) AS total FROM records').fetchone()['total']
        if before != after:
            raise ValueError('Record counts changed unexpectedly.')
        return {'users': len(users), 'recordsBefore': before, 'recordsAfter': after,
                'dependencies': db.execute('SELECT COUNT(*) AS total FROM task_dependency_links').fetchone()['total']}
