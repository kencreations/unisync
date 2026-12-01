"""Versioned, per-user unit of work. Never accepts a client-provided UID."""
from copy import deepcopy
from datetime import datetime, timezone
from hashlib import sha256
from uuid import uuid4
from app.services.schema_service import COLLECTIONS, normalize

def now() -> str:
    return datetime.now(timezone.utc).isoformat()

def identifier(value=None) -> str:
    import re
    value = value or uuid4().hex
    if not isinstance(value,str) or not re.fullmatch(r'[A-Za-z0-9_-]{1,100}',value):
        raise ValueError('Invalid record identifier.')
    return value

def stamp(data: dict, old=None) -> dict:
    return dict(data, createdAt=(old or {}).get('createdAt',now()), updatedAt=now(), schemaVersion=2)

def read_state(store, uid: str) -> dict:
    if hasattr(store, 'connect'):
        # One owner-scoped snapshot, rather than a new Neon connection per collection.
        import json
        raw = {name: {} for name in COLLECTIONS}
        with store.connect() as db:
            for row in db.execute('SELECT kind,id,data FROM records WHERE uid=?', (uid,)):
                if row['kind'] in raw:
                    raw[row['kind']][row['id']] = dict(json.loads(row['data']), id=row['id'])
        return normalize(raw)
    raw = {name:{x['id']:x for x in store.list(uid,name)} for name in COLLECTIONS}
    return normalize(raw)

def atomic(store, uid: str, change):
    """Serialize against the root revision; query reads and changes share one transaction."""
    if hasattr(store,'atomic_v2'):
        return store.atomic_v2(uid,change)
    from firebase_admin import firestore
    db=store.db(); root=store.user(uid)
    @firestore.transactional
    def execute(tx):
        profile=root.get(transaction=tx).to_dict() or {}
        if profile.get('deletionRequested'): raise ValueError('Account deletion is in progress.')
        raw={name:{doc.id:dict(doc.to_dict(),id=doc.id) for doc in root.collection(name).stream(transaction=tx)} for name in COLLECTIONS}
        state=normalize(deepcopy(raw))
        result=change(state)
        writes=[]
        for name,records in state.items():
            for key,record in records.items():
                if record != raw[name].get(key): writes.append((root.collection(name).document(key),{k:v for k,v in record.items() if k!='id'}))
        if len(writes)>450: raise ValueError('This migration exceeds the safe atomic limit. Export data and use the documented administrator migration process.')
        for ref,record in writes: tx.set(ref,record)
        tx.set(root,{'schemaVersion':2,'revision':profile.get('revision',0)+1,'updatedAt':now()},merge=True)
        return result
    return execute(db.transaction())

def get_active(state: dict, kind: str, key: str) -> dict:
    record=state[kind].get(key)
    if not record or record.get('archivedAt'): raise ValueError(f'Choose an existing {kind} record from your account.')
    return record

def digest(data: str) -> str: return sha256(data.encode()).hexdigest()[:32]
