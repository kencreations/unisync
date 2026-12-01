"""Identity verification and session setup. No dashboard work runs here."""
import json
import secrets
import sqlite3
import time
from flask import Blueprint, render_template, request, redirect, g, current_app, session
from werkzeug.security import check_password_hash
from app.services.auth_service import store, destination
from app.utils.validators import json_object
bp = Blueprint('auth', __name__)

def start_session(uid, profile):
    session.clear()
    session.update(uid=uid, csrf=secrets.token_urlsafe(32))
    from hashlib import sha256
    with store().connect() as db:
        row=db.execute('SELECT password_hash FROM users WHERE uid=?',(uid,)).fetchone()
    if row and row['password_hash']:
        session['credential_version']=sha256(row['password_hash'].encode()).hexdigest()
    session.permanent = True
    response = current_app.make_response({'redirect': '/migration' if profile.get('migration_pending') else '/app' if profile.get('onboarding_complete') else '/onboarding'})
    response.delete_cookie('unisync_session')
    return response

def rate_limit():
    from hashlib import sha256
    key = sha256((request.remote_addr or 'unknown').encode()).hexdigest()
    now = time.time()
    with store().connect() as db:
        db.execute('BEGIN IMMEDIATE')
        if hasattr(store(),'dsn'):db.execute('SELECT pg_advisory_xact_lock(hashtext(?))',(key,))
        row = db.execute('SELECT * FROM auth_attempts WHERE key=?', (key,)).fetchone()
        if row and now-row['started'] < 300 and row['count'] >= 20:
            return False
        if not row or now-row['started'] >= 300:
            db.execute('INSERT INTO auth_attempts VALUES(?,?,1) ON CONFLICT(key) DO UPDATE SET started=excluded.started,count=1', (key, now))
        else:
            db.execute('UPDATE auth_attempts SET count=count+1 WHERE key=?', (key,))
    return True

@bp.get('/<any(login,signup,"forgot-password"):mode>')
def page(mode):
    if g.user:
        return redirect(destination())
    return render_template('auth/index.html', mode=mode)

@bp.post('/auth/password')
def password_login():
    if not rate_limit():
        return {'error': 'Too many attempts. Try again in five minutes.'}, 429
    data = json_object()
    email = str(data.get('email', '')).strip().casefold()
    password = data.get('password', '')
    if not isinstance(password, str) or not 8 <= len(password) <= 256:
        return {'error': 'Use a password of 8-256 characters.'}, 400
    with store().connect() as db:
        row = db.execute('SELECT * FROM users WHERE email=?', (email,)).fetchone()
        if not row or not row['password_hash']:
            if not current_app.extensions['legacy_store'].ready:
                return {'error': 'Email or password is incorrect.'}, 401
            return {'firebaseRequired': True}
        if not check_password_hash(row['password_hash'], password):
            return {'error': 'Email or password is incorrect.'}, 401
        return start_session(row['uid'], json.loads(row['profile']))

@bp.post('/auth/session')
def session_login():
    from firebase_admin import auth
    from firebase_admin.exceptions import FirebaseError
    from google.auth.exceptions import DefaultCredentialsError
    if not rate_limit():
        return {'error': 'Too many attempts. Try again in five minutes.'}, 429
    started = time.perf_counter()
    timings = {}
    def mark(name):
        nonlocal started
        timings[name] = round((time.perf_counter()-started)*1000, 1)
        started = time.perf_counter()
    if not current_app.extensions['legacy_store'].ready:
        return {'error': 'Firebase setup is required for Google and legacy sign-in.'}, 503
    token = json_object().get('idToken')
    if not isinstance(token, str) or len(token) > 20000:
        return {'error': 'A valid sign-in token is required.'}, 400
    try:
        import firebase_admin
        try:
            firebase_admin.get_app()
        except ValueError:
            import os
            from firebase_admin import credentials
            credential_json=os.getenv('FIREBASE_SERVICE_ACCOUNT_JSON','').strip()
            credential=credentials.Certificate(json.loads(credential_json)) if credential_json else None
            firebase_admin.initialize_app(credential,options={'projectId': current_app.config['FIREBASE_PROJECT_ID']})
        mark('initialize')
        decoded = auth.verify_id_token(token, check_revoked=True, clock_skew_seconds=30)
        mark('verify_token')
        if not -30 <= time.time()-decoded.get('auth_time', 0) <= 300:
            return {'error': 'Please sign in again.'}, 401
        uid = decoded['uid']
        google_id = (decoded.get('firebase', {}).get('identities', {}).get('google.com') or [None])[0]
        if google_id and not decoded.get('email_verified'):
            return {'error': 'Google must provide a verified email address.'}, 401
        email = decoded.get('email') or None
        if email:
            with store().connect() as db:
                existing = db.execute('SELECT uid FROM users WHERE email=? AND uid!=?', (email, uid)).fetchone()
            if existing:
                return {'error': 'This email already belongs to another account. Use your original sign-in method (email and password); accounts were not merged.'}, 409
        profile = store().profile(uid)
        mark('lookup')
        if not profile and current_app.config.get('LEGACY_FIREBASE_IMPORT_ENABLED'):
            profile = current_app.extensions['legacy_store'].profile(uid)
            if profile:
                profile = dict(profile, migration_pending=True)
                store().save_profile(uid, profile)
        mark('legacy_import')
        if not profile:
            name = decoded.get('name', '').strip()
            parts = name.rsplit(' ', 1)
            profile = {'name': name, 'first_name': parts[0] if len(parts)==2 else '',
                       'last_name': parts[1] if len(parts)==2 else '',
                       'email': decoded.get('email', ''), 'email_verified': bool(decoded.get('email_verified')),
                       'onboarding_complete': False, 'onboarding_step': 1, 'onboarding_version': 2}
            store().save_profile(uid, profile)
        with store().connect() as db:
            db.execute('UPDATE users SET email=?,google_id=COALESCE(?,google_id) WHERE uid=?',
                       (decoded.get('email') or None, google_id, uid))
        mark('save_identity')
        response = start_session(uid, profile)
        mark('session')
        response.headers['Server-Timing'] = ', '.join(f'{key};dur={value}' for key,value in timings.items())
        if current_app.config.get('AUTH_TIMING_LOGS'):
            current_app.logger.info('auth timings_ms=%s', timings)
        return response
    except sqlite3.IntegrityError:
        return {'error': 'This identity belongs to another account. Use the original sign-in method; accounts were not merged.'}, 409
    except DefaultCredentialsError:
        return {'error': 'Google sign-in server credentials are not configured.'}, 503
    except (FirebaseError, ValueError) as exc:
        current_app.logger.warning('Google session verification failed: %s', type(exc).__name__)
        return {'error': 'Unable to verify sign-in. Please try again.'}, 401

@bp.post('/auth/logout')
def logout():
    session.clear()
    response = current_app.make_response({'redirect': '/login'})
    response.delete_cookie('unisync_session', secure=current_app.config['SESSION_COOKIE_SECURE'], httponly=True, samesite='Lax')
    return response

@bp.route('/__/auth/<path:helper_path>', methods=['GET', 'POST'])
def google_auth_helper(helper_path):
    """Same-origin Firebase auth helper proxy, as documented for redirect sign-in."""
    import requests
    from urllib.parse import quote
    from flask import Response
    if '..' in helper_path or len(helper_path)>200:
        return 'Invalid helper path', 400
    domain = current_app.config['FIREBASE_WEB'].get('authDomain', '')
    if not domain.endswith('.firebaseapp.com'):
        return 'Configure the Firebase project auth domain.', 503
    url = 'https://'+domain+'/__/auth/'+quote(helper_path,safe='/')
    try:
        upstream=requests.request(request.method,url,params=request.args, data=request.get_data(),
                                  headers={'Content-Type':request.content_type or 'application/octet-stream'},
                                  timeout=20,allow_redirects=False)
    except requests.RequestException:
        return 'Google authentication helper is unavailable. Please retry.', 503
    headers={key:value for key,value in upstream.headers.items() if key.lower() in ('content-type','location','cache-control')}
    return Response(upstream.content,status=upstream.status_code,headers=headers)

@bp.post('/auth/register')
def register():
    from werkzeug.security import generate_password_hash
    from uuid import uuid4
    from app.utils.validators import personal_information, FieldErrors
    if not rate_limit():
        return {'error':'Too many attempts. Try again in five minutes.'},429
    data=json_object()
    try:
        profile=personal_information(data,None)
    except FieldErrors as exc:
        return {'error':str(exc),'fields':exc.errors},400
    password=data.get('password','')
    if not isinstance(password,str) or not 8<=len(password)<=256 or password!=data.get('confirm_password'):
        return {'error':'Use matching passwords of 8-256 characters.'},400
    email=profile['email'].casefold()
    with store().connect() as db:
        if db.execute('SELECT 1 FROM users WHERE email=?',(email,)).fetchone():
            return {'error':'An account already exists. Sign in or reset your password.'},409
    # Local registration must work without external credentials. Provider accounts
    # are never automatically merged by email; unique identity checks run on OAuth.
    uid='local_'+uuid4().hex
    profile.update(email=email,onboarding_complete=False,onboarding_step=2,onboarding_version=2)
    try:
        with store().connect() as db:
            db.execute('INSERT INTO users(uid,email,password_hash,profile) VALUES(?,?,?,?)',
                       (uid,email,generate_password_hash(password),json.dumps(profile)))
    except sqlite3.IntegrityError:
        return {'error':'An account already exists. Sign in instead.'},409
    return start_session(uid,profile)

@bp.post('/auth/reset-request')
def reset_request():
    import os
    import smtplib
    from email.message import EmailMessage
    from hashlib import sha256
    from itsdangerous import URLSafeTimedSerializer
    if not rate_limit():
        return {'error':'Too many attempts. Try again in five minutes.'},429
    email=str(json_object().get('email','')).strip().casefold()
    with store().connect() as db:
        row=db.execute('SELECT uid,password_hash FROM users WHERE email=?',(email,)).fetchone()
    if not row or not row['password_hash']:
        return {'firebaseRequired':True}
    base_url=current_app.config.get('APP_BASE_URL') or os.getenv('PUBLIC_BASE_URL','')
    if not os.getenv('SMTP_HOST') or not base_url:
        return {'error':'Password recovery email is not configured. Contact the deployment operator.'},503
    token=URLSafeTimedSerializer(current_app.secret_key,salt='password-reset').dumps({'uid':row['uid'],'version':sha256(row['password_hash'].encode()).hexdigest()})
    link=base_url.rstrip('/')+'/reset-password?token='+token
    message=EmailMessage();message['Subject']='Reset your UniSync password';message['From']=os.getenv('SMTP_FROM',os.getenv('SMTP_USER',''));message['To']=email
    message.set_content('Use this link within 30 minutes to reset your password:\n'+link+'\nIgnore this message if you did not request it.')
    try:
        with smtplib.SMTP(os.environ['SMTP_HOST'],int(os.getenv('SMTP_PORT','587')),timeout=20) as smtp:
            smtp.starttls()
            if os.getenv('SMTP_USER'):smtp.login(os.environ['SMTP_USER'],os.getenv('SMTP_PASSWORD',''))
            smtp.send_message(message)
    except (OSError,smtplib.SMTPException):
        return {'error':'Recovery email could not be sent. Please retry later.'},503
    return {'ok':True}

@bp.route('/reset-password',methods=['GET','POST'])
def reset_password():
    from itsdangerous import URLSafeTimedSerializer, BadSignature, SignatureExpired
    from hashlib import sha256
    from werkzeug.security import generate_password_hash
    token=request.values.get('token','')
    error=''
    if request.method=='POST':
        if not rate_limit():return 'Too many attempts. Try again later.',429
        try:
            decoded=URLSafeTimedSerializer(current_app.secret_key,salt='password-reset').loads(token,max_age=1800)
            password=request.form.get('password','')
            if not 8<=len(password)<=256 or password!=request.form.get('confirm_password'):
                raise ValueError('Use matching passwords of 8-256 characters.')
            with store().connect() as db:
                db.execute('BEGIN IMMEDIATE')
                row=db.execute('SELECT password_hash FROM users WHERE uid=?',(decoded['uid'],)).fetchone()
                if not row or not row['password_hash'] or sha256(row['password_hash'].encode()).hexdigest()!=decoded['version']:
                    raise ValueError('This reset link was already used or is invalid.')
                db.execute('UPDATE users SET password_hash=? WHERE uid=?',(generate_password_hash(password),decoded['uid']))
            session.clear()
            return redirect('/login')
        except (BadSignature,SignatureExpired,KeyError):error='This reset link is invalid or expired.'
        except ValueError as exc:error=str(exc)
    return render_template('auth/reset.html',token=token,error=error)

@bp.get('/migration')
def migration_page():
    if not g.user:return redirect('/login')
    if not store().profile(g.user['uid']).get('migration_pending'):return redirect(destination())
    return render_template('auth/migration.html')

@bp.post('/auth/migrate')
def migrate_account():
    if not g.user:return {'error':'Sign in first.'},401
    store().import_firebase_user(current_app.extensions['legacy_store'],g.user['uid'])
    return {'redirect':destination()}
