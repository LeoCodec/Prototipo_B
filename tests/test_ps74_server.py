import argparse
from types import SimpleNamespace
import pytest
from desktop import server
from desktop.storage import desktop_storage


def test_ps74_port():
    assert server.port_value('0') == 0
    assert server.port_value('8080') == 8080
    for value in ('-1', '65536', 'abc'):
        with pytest.raises(argparse.ArgumentTypeError):
            server.port_value(value)


def test_ps74_environment(tmp_path, monkeypatch):
    for key in ('IPPLIAP_DATA_DIR', 'PILOT_AUTH_ENABLED', 'SESSION_COOKIE_SECURE', 'DEMO_MODE'):
        monkeypatch.setenv(key, 'old')
    storage = server.configure_environment(tmp_path / 'data')
    import os
    assert os.environ['IPPLIAP_DATA_DIR'] == str(storage.root)
    assert os.environ['PILOT_AUTH_ENABLED'] == '1'
    assert os.environ['SESSION_COOKIE_SECURE'] == '0'
    assert os.environ['DEMO_MODE'] == 'true'
    assert server.HOST == '127.0.0.1'


def test_ps74_validate_storage(tmp_path):
    storage = desktop_storage(tmp_path / 'data')
    app = SimpleNamespace(instance_path=str(storage.instance), config={
        'IPPLIAP_DESKTOP_MODE': True, 'SQLALCHEMY_DATABASE_URI': storage.database_uri,
        'UPLOAD_FOLDER': storage.uploads, 'EXPORT_FOLDER': storage.exports})
    server.validate_app(app, storage)
    app.config['EXPORT_FOLDER'] = tmp_path / 'wrong'
    with pytest.raises(RuntimeError):
        server.validate_app(app, storage)


def test_ps74_log(tmp_path):
    storage = desktop_storage(tmp_path / 'data')
    logger = server.lifecycle_logger(storage)
    try:
        logger.info('test lifecycle')
        assert 'test lifecycle' in (storage.logs / 'server.log').read_text(encoding='utf-8')
    finally:
        for handler in list(logger.handlers):
            logger.removeHandler(handler)
            handler.close()
