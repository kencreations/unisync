import pytest
from app import create_app
class MemoryStore:
    ready=True
    def __init__(self): self.profiles={}; self.records={}
    def atomic_v2(self,uid,change):
        from copy import deepcopy
        from app.services.schema_service import COLLECTIONS, normalize
        raw={name:{x['id']:x for x in self.list(uid,name)} for name in COLLECTIONS}
        state=normalize(deepcopy(raw));result=change(state)
        for name,records in state.items():self.records[(uid,name)]=list(records.values())
        self.save_profile(uid,{'schemaVersion':2})
        return result
    def profile(self,uid): return self.profiles.get(uid,{})
    def save_profile(self,uid,data): self.profiles.setdefault(uid,{}).update(data)
    def list(self,uid,kind): return list(self.records.get((uid,kind),[]))
    def add(self,uid,kind,data):
        items=self.records.setdefault((uid,kind),[])
        identifier=str(len(items)+1)
        items.append(dict(data,id=identifier)); return identifier
    def delete(self,uid,kind,identifier): self.records[(uid,kind)]=[r for r in self.list(uid,kind) if r['id']!=identifier]
@pytest.fixture
def app(monkeypatch):
    store=MemoryStore()
    app=create_app({'TESTING':True,'SECRET_KEY':'test-secret','STORE':store,'FIREBASE_WEB':{},'PRODUCTION':False})
    monkeypatch.setattr('app.services.auth_service.verify_session',lambda c: {'uid':c} if c in ['alice','bob'] else None)
    return app
@pytest.fixture
def client(app): return app.test_client()
@pytest.fixture
def signed(app,client):
    app.extensions['store'].save_profile('alice',{'name':'Alice','onboarding_complete':True,'allowance':1000,'study_hours':2,'personalization':True})
    client.set_cookie('unisync_session','alice')
    client.get('/app')
    return client
@pytest.fixture
def csrf(client):
    client.get('/')
    with client.session_transaction() as s: return {'X-CSRF-Token':s['csrf']}
