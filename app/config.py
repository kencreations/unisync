import os
from dotenv import load_dotenv
load_dotenv()
class Config:
    SECRET_KEY = os.getenv('SECRET_KEY')
    PRODUCTION = os.getenv('APP_ENV') == 'production' or bool(os.getenv('VERCEL'))
    DATABASE_URL = os.getenv('DATABASE_URL', '').strip()
    DATABASE_URL_UNPOOLED = os.getenv('DATABASE_URL_UNPOOLED', '').strip()
    DATABASE_BACKEND = os.getenv('DATABASE_BACKEND', 'sqlite')
    APP_BASE_URL = os.getenv('APP_BASE_URL', '').strip()
    LEGACY_FIREBASE_IMPORT_ENABLED = os.getenv('LEGACY_FIREBASE_IMPORT_ENABLED','0')=='1'
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = 'Lax'
    SESSION_COOKIE_SECURE = PRODUCTION
    MAX_CONTENT_LENGTH = 11 * 1024 * 1024
    FIREBASE_PROJECT_ID = os.getenv('FIREBASE_PROJECT_ID', 'unisync-977a4')
    FIREBASE_WEB = {'apiKey': os.getenv('FIREBASE_API_KEY', 'AIzaSyDeI_atp4HY_3UG1t8pw57aUyxhcb2phmk'), 'authDomain': os.getenv('FIREBASE_AUTH_DOMAIN', 'unisync-977a4.firebaseapp.com'), 'projectId': FIREBASE_PROJECT_ID, 'appId': os.getenv('FIREBASE_APP_ID', '1:61129809626:web:c23c4a6351f30d399d0fe3')}

    AUTH_TIMING_LOGS = os.getenv('AUTH_TIMING_LOGS', '0') == '1'
    PERMANENT_SESSION_LIFETIME = 432000
