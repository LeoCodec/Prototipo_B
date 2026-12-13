"""Desktop development server. Loopback only until LAN security is ready."""
import argparse
import getpass
import logging
from logging.handlers import RotatingFileHandler
import os
from pathlib import Path
import sys
import webbrowser

from desktop.storage import desktop_storage

HOST = "127.0.0.1"


def port_value(value):
    try:
        port = int(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("Puerto invalido") from exc
    if not 0 <= port <= 65535:
        raise argparse.ArgumentTypeError("Puerto fuera de rango (0-65535)")
    return port


def configure_environment(data_dir=None):
    if data_dir is None:
        base = os.environ.get("LOCALAPPDATA")
        if not base:
            raise ValueError("Indique --data-dir con una ruta absoluta")
        data_dir = Path(base) / "IPPLIAP-Desktop-Prueba"
    storage = desktop_storage(data_dir)
    if storage is None:
        raise ValueError("Se requiere almacenamiento Desktop independiente")
    os.environ.update(IPPLIAP_DATA_DIR=str(storage.root), PILOT_AUTH_ENABLED="1",
                      SESSION_COOKIE_SECURE="0", DEMO_MODE="true")
    return storage


def validate_app(app, storage):
    if app.config.get("IPPLIAP_DESKTOP_MODE") is not True:
        raise RuntimeError("Desktop mode not enabled")
    if Path(app.instance_path).resolve() != storage.instance.resolve():
        raise RuntimeError("Unexpected instance path")
    if app.config.get("SQLALCHEMY_DATABASE_URI") != storage.database_uri:
        raise RuntimeError("Unexpected database path")
    for key, path in (("UPLOAD_FOLDER", storage.uploads), ("EXPORT_FOLDER", storage.exports)):
        if Path(app.config[key]).resolve() != path.resolve():
            raise RuntimeError("Unexpected storage path: " + key)


def lifecycle_logger(storage):
    logger = logging.getLogger("ippliap.desktop.lifecycle")
    logger.setLevel(logging.INFO)
    logger.propagate = False
    for handler in list(logger.handlers):
        logger.removeHandler(handler)
        handler.close()
    handler = RotatingFileHandler(storage.logs / "server.log", maxBytes=256 * 1024,
                                  backupCount=3, encoding="utf-8")
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
    logger.addHandler(handler)
    return logger


def run_server(app, port, logger, open_browser=False):
    from waitress import create_server
    server = create_server(app, host=HOST, port=port, threads=4, max_request_body_size=16 * 1024 * 1024)
    url = f"http://{HOST}:{server.effective_port}/"
    try:
        logger.info("Server started on loopback port %s", server.effective_port)
        print("[ACTIVO] " + url, flush=True)
        if open_browser:
            webbrowser.open(url)
        server.run()
    finally:
        try:
            server.task_dispatcher.shutdown()
        finally:
            server.close()
            logger.info("Server stopped")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", help="Dedicated absolute test data path")
    parser.add_argument("--port", type=port_value, default=8080, help="0 selects a free port")
    parser.add_argument("--check", action="store_true", help="Check storage and app without listening")
    parser.add_argument("--open-browser", action="store_true")
    args = parser.parse_args(argv)
    logger = None
    try:
        storage = configure_environment(args.data_dir)
        logger = lifecycle_logger(storage)
        os.environ.setdefault("PILOT_USERNAME", "admin_prueba")
        if not os.environ.get("PILOT_PASSWORD"):
            if args.check:
                raise ValueError("Configure PILOT_PASSWORD before --check")
            if not sys.stdin.isatty():
                raise ValueError("Test password required")
            os.environ["PILOT_PASSWORD"] = getpass.getpass("Password temporal: ")
        if len(os.environ["PILOT_PASSWORD"]) < 12 or not os.environ["PILOT_USERNAME"].strip():
            raise ValueError("Usuario y password de prueba (minimo 12 caracteres) requeridos")
        from app import create_app
        app = create_app()
        validate_app(app, storage)
        if args.check:
            print("[OK] Almacenamiento:", storage.root)
            print("[OK] Base de datos:", storage.database)
            print("[OK] Flask inicializado; servidor no iniciado")
            return 0
        run_server(app, args.port, logger, args.open_browser)
        return 0
    except KeyboardInterrupt:
        return 0
    except Exception as exc:
        if logger:
            logger.error("Startup or runtime failure: %s", type(exc).__name__)
        print("[ERROR]", type(exc).__name__, "- revise configuracion, puerto y almacenamiento.", file=sys.stderr)
        return 1
    finally:
        if logger:
            for handler in list(logger.handlers):
                logger.removeHandler(handler)
                handler.close()


if __name__ == "__main__":
    raise SystemExit(main())
