"""Browser safeguards for the audited desktop routes."""
import os
from flask import request, current_app
from app.services.authentication_service import require_csrf

def neutralize_workbook_formulas(workbook):
    # Current institutional exports use numeric values, not authored Excel formulas.
    # Store any formula-looking user text as a literal string (including leading '=').
    for sheet in workbook.worksheets:
        for row in sheet.iter_rows():
            for cell in row:
                if cell.data_type=='f': cell.data_type='s'

def install_hardening(app):
    app.config['IPPLIAP_ALLOW_BROWSER_VOICE']=os.environ.get('IPPLIAP_ALLOW_BROWSER_VOICE')=='1'
    app.config['MAX_CONTENT_LENGTH']=12*1024*1024
    app.config['MAX_FORM_MEMORY_SIZE']=256*1024
    app.config['MAX_FORM_PARTS']=1000
    @app.before_request
    def csrf_for_existing_routes():
        if (request.endpoint or '').startswith('institutional.') and request.method not in {'GET','HEAD','OPTIONS'}:
            require_csrf()
    @app.after_request
    def hardening(response):
        # Existing institutional templates have inline scripts/styles; nonces are a future refactor.
        response.headers['Content-Security-Policy']="default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; font-src 'self' data:; connect-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'"
        response.headers['Permissions-Policy']='camera=(), geolocation=(), microphone='+('(self)' if current_app.config['IPPLIAP_ALLOW_BROWSER_VOICE'] else '()')
        response.headers['Cross-Origin-Resource-Policy']='same-origin'
        return response
