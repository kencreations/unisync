"""Vercel / WSGI production entry point for UniSync AI."""
from app import create_app

app = create_app()
