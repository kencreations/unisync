import secrets
from datetime import datetime
from zoneinfo import ZoneInfo
from flask import Flask, session, request, abort, g, render_template
from .config import Config

def create_app(test_config=None):
    from time import perf_counter
    started = perf_counter()
    app = Flask(__name__)
    from .telemetry import install
    install(app)
    app.config.from_object(Config)
    if test_config: app.config.update(test_config)
    if not app.config['SECRET_KEY']:
        if app.config['PRODUCTION']: raise RuntimeError('SECRET_KEY is required in production')
        from pathlib import Path
        secret_path = Path(app.instance_path) / 'session-secret'
        secret_path.parent.mkdir(parents=True, exist_ok=True)
        if not secret_path.exists(): secret_path.write_text(secrets.token_hex(32))
        app.config['SECRET_KEY'] = secret_path.read_text().strip()
    app.config['SESSION_COOKIE_SECURE'] = bool(app.config['PRODUCTION'])
    app.config['UPLOAD_MAX_MB'] = 4 if app.config['PRODUCTION'] else 10
    if app.config['PRODUCTION']:
        app.config['MAX_CONTENT_LENGTH'] = 4 * 1024 * 1024 + 128 * 1024
    from .services.firebase_service import FirebaseStore
    from .database import SQLiteStore, PostgresStore
    app.extensions['legacy_store'] = FirebaseStore(app.config)
    if app.config.get('STORE'):
        app.extensions['store'] = app.config['STORE']
    elif app.config.get('DATABASE'):
        app.extensions['store'] = SQLiteStore(app.config['DATABASE'])
    elif app.config.get('DATABASE_URL') and (app.config['PRODUCTION'] or app.config.get('DATABASE_BACKEND') == 'postgres'):
        app.extensions['store'] = PostgresStore(app.config['DATABASE_URL'], initialize=False)
    elif app.config.get('PRODUCTION'):
        raise RuntimeError('DATABASE_URL is required in production. Refusing to use ephemeral SQLite.')
    else:
        app.extensions['store'] = SQLiteStore(app.instance_path + '/unisync.sqlite3')
    app.extensions['directory'] = app.extensions['store'] if hasattr(app.extensions['store'], 'connect') else SQLiteStore(app.instance_path + '/directory-test.sqlite3')
    if not app.config.get('TESTING') and not isinstance(app.extensions['store'], PostgresStore):
        from .school_directory import load_directory
        with app.extensions['directory'].connect() as db:
            has_directory = db.execute('SELECT 1 FROM schools LIMIT 1').fetchone()
        if not has_directory: load_directory(app.extensions['directory'])
    from .routes.public import bp as public
    from .routes.auth import bp as auth
    from .routes.workspace import bp as workspace
    from .routes.api import bp as api
    from .routes.v2 import bp as v2
    from .routes.onboarding import bp as onboarding
    for bp in (public, auth, workspace, api, v2, onboarding): app.register_blueprint(bp)
    @app.before_request
    def security():
        g.user = None
        session.setdefault('csrf', secrets.token_urlsafe(32))
        if request.method in ('POST', 'PUT', 'PATCH', 'DELETE') and request.endpoint != 'auth.google_auth_helper':
            supplied = request.headers.get('X-CSRF-Token') or request.form.get('csrf', '')
            if not secrets.compare_digest(str(supplied), session['csrf']): abort(400, 'Invalid security token. Refresh and try again.')
        cookie = request.cookies.get('unisync_session')
        if session.get('uid'):
            g.user = {'uid': session['uid']}
            if hasattr(app.extensions['store'], 'connect'):
                from hashlib import sha256
                with app.extensions['store'].connect() as db:
                    row=db.execute('SELECT password_hash FROM users WHERE uid=?',(session['uid'],)).fetchone()
                if row is None or (row['password_hash'] and not secrets.compare_digest(session.get('credential_version',''),sha256(row['password_hash'].encode()).hexdigest())):
                    session.clear()
                    session['csrf']=secrets.token_urlsafe(32)
                    g.user=None
        elif cookie:
            from .services.auth_service import verify_session
            g.user = verify_session(cookie)
    from .services.calendar_service import format_time_12h, format_time_range, format_time_ampm, format_time_range_ampm
    def _duration_hm(minutes):
        m = max(0, int(round(float(minutes or 0))))
        if m >= 60:
            h, rem = divmod(m, 60)
            return f'{h}h {rem}m' if rem else f'{h}h'
        return f'{m}m'
    def _short_date(iso_str):
        if not iso_str:
            return 'No date'
        try:
            from datetime import date as _date, timedelta as _td
            d = _date.fromisoformat(str(iso_str)[:10])
            today_d = datetime.now(ZoneInfo('Asia/Manila')).date()
            if d == today_d:
                return 'Today'
            if d == today_d + _td(days=1):
                return 'Tomorrow'
            if d == today_d - _td(days=1):
                return 'Yesterday'
            return d.strftime('%b %d').replace(' 0', ' ')
        except ValueError:
            return str(iso_str)
    app.jinja_env.filters['peso'] = lambda value: f'₱{value / 100:,.2f}'
    app.jinja_env.filters['duration_hm'] = _duration_hm
    app.jinja_env.filters['short_date'] = _short_date
    app.jinja_env.filters['time12'] = format_time_12h
    app.jinja_env.filters['time_range'] = format_time_range
    app.jinja_env.filters['ampm'] = format_time_ampm
    app.jinja_env.filters['ampm_range'] = format_time_range_ampm
    @app.context_processor
    def context():
        firebase_web = app.config['FIREBASE_WEB']
        firebase_config = dict(firebase_web, authDomain=request.host if request.is_secure else firebase_web.get('authDomain', '')) if firebase_web else {}
        return dict(csrf_token=session.get('csrf'), firebase_config=firebase_config, configured=app.extensions['legacy_store'].ready, current_user=g.get('user'), today=datetime.now(ZoneInfo('Asia/Manila')), nav=[('overview','Overview'),('schedule','Academic Schedule'),('tasks','Tasks & Projects'),('grades','Grades'),('planner','Smart Study Planner'),('finances','Finances'),('ai','UniSync AI'),('analytics','Reports & Analytics'),('settings','Settings')])
    @app.after_request
    def headers(response):
        response.headers['X-Content-Type-Options'] = 'nosniff'
        response.headers['X-Frame-Options'] = 'SAMEORIGIN' if request.endpoint == 'auth.google_auth_helper' else 'DENY'
        response.headers['Referrer-Policy'] = 'strict-origin-when-cross-origin'
        if not request.path.startswith('/static/'): response.headers['Cache-Control'] = 'no-store'
        if app.config['PRODUCTION']: response.headers['Strict-Transport-Security'] = 'max-age=31536000'
        return response
    @app.errorhandler(413)
    @app.errorhandler(400)
    @app.errorhandler(404)
    @app.errorhandler(503)
    def error(exc):
        if request.path.startswith('/api/') or request.is_json: return {'error': exc.description}, exc.code
        return render_template('errors/error.html', error=exc), exc.code
    app.extensions['init_ms'] = (perf_counter() - started) * 1000
    return app
