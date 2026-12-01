from flask import Blueprint, render_template, g, redirect, send_from_directory, current_app
from app.services.auth_service import destination
bp = Blueprint('public', __name__)
@bp.get('/')
def landing():
    if g.user: return redirect(destination())
    return render_template('landing.html')
@bp.get('/<any(privacy,terms):page>')
def legal(page): return render_template('legal.html', page=page)
@bp.get('/sw.js')
def worker():
    response = send_from_directory(current_app.static_folder, 'sw.js')
    response.headers['Service-Worker-Allowed'] = '/'
    return response
