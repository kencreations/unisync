"""Run before switching a deployment to SQLite to avoid first-login imports."""
import argparse
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app import create_app
parser=argparse.ArgumentParser()
parser.add_argument('--uid',action='append',help='Firebase UID to migrate; repeat as needed')
parser.add_argument('--all',action='store_true',help='Read and migrate all existing Firestore users')
args=parser.parse_args()
if not args.uid and not args.all:parser.error('Choose --uid or --all')
app=create_app()
with app.app_context():
    source=app.extensions['legacy_store'];target=app.extensions['store']
    users=args.uid or [doc.id for doc in source.db().collection('users').stream()]
    count=0
    for uid in users:
        target.import_firebase_user(source,uid)
        count+=1
    print('Migration completed for',count,'accounts. Source records were not changed.')
