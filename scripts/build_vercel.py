"""Publish only application assets, then initialize the existing production schema."""
from pathlib import Path
import shutil
import subprocess
import sys
root=Path(__file__).resolve().parents[1]
shutil.copytree(root/'app/static',root/'public/static',dirs_exist_ok=True)
shutil.copy2(root/'app/static/sw.js',root/'public/sw.js')
subprocess.run([sys.executable,str(root/'scripts/migrate_postgres.py'),'--init-only'],check=True,cwd=root)
