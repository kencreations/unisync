"""Private storage outside static/. Ownership is checked by authenticated routes."""
from pathlib import Path
import hashlib
import os
from flask import current_app

def folder(uid):
    if os.getenv('ATTACHMENT_ROOT'):
        base = Path(os.getenv('ATTACHMENT_ROOT'))
    elif current_app.config.get('PRODUCTION') or os.getenv('VERCEL'):
        base = Path('/tmp/unisync-private-documents')
    else:
        base = Path(current_app.instance_path) / 'private-documents'
    root = base / hashlib.sha256(uid.encode()).hexdigest()
    root.mkdir(parents=True, exist_ok=True)
    return root

def save(uid,identifier,content):
    path=folder(uid)/identifier
    # Opaque server-generated IDs; paths never use client filenames.
    path.write_bytes(content)
    return identifier

def read(uid,identifier):
    if len(identifier)!=64 or any(x not in '0123456789abcdef' for x in identifier):raise ValueError('Invalid attachment identifier.')
    path=folder(uid)/identifier
    if not path.is_file():raise ValueError('Attachment is unavailable on this server.')
    return path
