from functools import wraps
from flask import current_app, g, redirect, url_for, request

def store(): return current_app.extensions['store']
def verify_session(cookie):
    if not store().ready: return None
    from firebase_admin import auth
    from firebase_admin.exceptions import FirebaseError
    try:
        current_app.extensions['legacy_store'].db()
        return auth.verify_session_cookie(cookie, check_revoked=True)
    except (FirebaseError, ValueError): return None

def login_required(fn):
    @wraps(fn)
    def wrapped(*args, **kwargs):
        if not g.user:
            if request.path.startswith('/api/'): return {'error': 'Sign in to continue.'}, 401
            return redirect(url_for('auth.page', mode='login'))
        g.profile = store().profile(g.user['uid'])
        if g.profile.get('migration_pending'):
            if request.path.startswith('/api/'): return {'error': 'Finish importing your existing account first.'}, 409
            return redirect('/migration')
        if not g.profile.get('onboarding_complete') and request.blueprint != 'onboarding':
            if request.path.startswith('/api/'): return {'error': 'Complete onboarding first.'}, 403
            return redirect('/onboarding')
        return fn(*args, **kwargs)
    return wrapped

def destination():
    profile = store().profile(g.user['uid'])
    return '/migration' if profile.get('migration_pending') else '/app' if profile.get('onboarding_complete') else '/onboarding'
