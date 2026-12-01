from flask import abort
class FirebaseStore:
    def __init__(self, config):
        self.ready = bool(config['FIREBASE_PROJECT_ID'] and config['FIREBASE_WEB'].get('apiKey'))
        self.project = config['FIREBASE_PROJECT_ID']
    def db(self):
        if not self.ready: abort(503, 'Firebase is not configured yet. Follow docs/firebase.md to connect your project.')
        import json
        import os
        import firebase_admin
        from google.auth.exceptions import DefaultCredentialsError
        from firebase_admin import credentials, firestore
        try: firebase_admin.get_app()
        except ValueError:
            sa_json = os.getenv('FIREBASE_SERVICE_ACCOUNT_JSON', '').strip()
            if sa_json:
                firebase_admin.initialize_app(credentials.Certificate(json.loads(sa_json)), options={'projectId': self.project})
            else:
                firebase_admin.initialize_app(options={'projectId': self.project})
        try: return firestore.client()
        except DefaultCredentialsError: abort(503, 'Firebase server credentials are missing. Configure application-default credentials using docs/firebase.md.')
    def user(self, uid):
        return self.db().collection('users').document(uid)
    def profile(self, uid): return self.user(uid).get().to_dict() or {}
    def save_profile(self, uid, data): self.user(uid).set(data, merge=True)
    def list(self, uid, collection):
        return [dict(doc.to_dict(), id=doc.id) for doc in self.user(uid).collection(collection).stream()]
    def add(self, uid, collection, data):
        ref = self.user(uid).collection(collection).document()
        ref.set(data)
        return ref.id
    def delete(self, uid, collection, identifier): self.user(uid).collection(collection).document(identifier).delete()
