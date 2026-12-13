from pathlib import Path
from flask import Flask
from config import Config
from .extensions import db
from desktop.storage import desktop_storage
import secrets


def create_app():
    storage = desktop_storage()
    app = Flask(__name__, instance_path=str(storage.instance)) if storage else Flask(__name__)
    app.config.from_object(Config)
    app.config["IPPLIAP_DESKTOP_MODE"] = storage is not None
    if storage:
        # Desktop storage is deliberately independent of DATABASE_URL/.env.
        # Ephemeral session key for this development phase. Persistent keys and
        # individual authentication are handled in the following security step.
        app.config.update(
            SQLALCHEMY_DATABASE_URI=storage.database_uri,
            UPLOAD_FOLDER=storage.uploads,
            EXPORT_FOLDER=storage.exports,
            IPPLIAP_DATA_ROOT=str(storage.root),
            SECRET_KEY=secrets.token_hex(32),
        )

    Path(app.config["UPLOAD_FOLDER"]).mkdir(parents=True, exist_ok=True)
    Path(app.config["EXPORT_FOLDER"]).mkdir(parents=True, exist_ok=True)
    Path(app.instance_path).mkdir(parents=True, exist_ok=True)

    db.init_app(app)

    from .routes.main import main_bp
    from .routes.capture import capture_bp
    from .routes.review import review_bp
    from .routes.export import export_bp

    app.register_blueprint(main_bp)
    app.register_blueprint(capture_bp)
    app.register_blueprint(review_bp)
    app.register_blueprint(export_bp)

    with app.app_context():
        db.create_all()

    from app.routes.fields import fields_bp
    app.register_blueprint(fields_bp)

    from app.routes.analysis import analysis_bp
    app.register_blueprint(analysis_bp)

    from app.routes.export_v2 import export_v2_bp
    app.register_blueprint(export_v2_bp)

    from app.routes.review_fields import review_fields_bp, diagnostics_bp
    app.register_blueprint(review_fields_bp)
    app.register_blueprint(diagnostics_bp)

    from app.services.error_service import install_error_handler
    install_error_handler(app)

    from app.routes.reports import reports_bp
    app.register_blueprint(reports_bp)

    from app.routes.case_management import case_management_bp
    app.register_blueprint(case_management_bp)

    from app.services.security_service import auth_bp, install_security
    app.register_blueprint(auth_bp)
    if storage:
        from app.services.authentication_service import install_authentication
        install_authentication(app)
    if storage:
        from app.routes.administration import bp as desktop_admin_bp
        app.register_blueprint(desktop_admin_bp)
    if storage:
        from app.services.permission_service import install_permissions
        install_permissions(app)
    if storage:
        from app.routes.desktop_invitations import install_invitations
        install_invitations(app)
    if storage:
        from app.services.audit_service import install_audit
        from app.services.desktop_hardening import install_hardening
        install_audit(app)
        install_hardening(app)
    install_security(app)

    from app.routes.institutional_forms import institutional_bp
    app.register_blueprint(institutional_bp)

    from app.routes.inclusion import inclusion_bp
    app.register_blueprint(inclusion_bp)

    return app
