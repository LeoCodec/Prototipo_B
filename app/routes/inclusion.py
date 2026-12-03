from flask import Blueprint, render_template

inclusion_bp = Blueprint('inclusion', __name__, url_prefix='/inclusion')

@inclusion_bp.get('/lsm')
def lsm():
    return render_template('inclusion_lsm.html')

@inclusion_bp.get('/accesibilidad')
def accessibility():
    return render_template('inclusion_accessibility.html')
