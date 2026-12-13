from pathlib import Path

import pytest
from desktop.storage import desktop_storage
from app.services.narrative_parser import interpret_dictation


def test_desktop_layout(tmp_path):
    root = tmp_path / "data"
    layout = desktop_storage(root, code_root=tmp_path / "source")
    assert layout.root == root.resolve()
    assert layout.database == layout.instance / "prototipado_b.db"
    assert layout.database_uri.startswith("sqlite:///")
    assert all(p.is_dir() for p in (layout.instance, layout.uploads, layout.exports,
                                     layout.backups, layout.config, layout.logs))
    assert not layout.database.exists()


def test_desktop_requires_separate_absolute_root(tmp_path):
    with pytest.raises(ValueError):
        desktop_storage("relative")
    with pytest.raises(ValueError):
        desktop_storage(tmp_path / "source" / "data", code_root=tmp_path / "source")


def test_desktop_opt_in(monkeypatch):
    monkeypatch.delenv("IPPLIAP_DATA_DIR", raising=False)
    assert desktop_storage() is None


def test_desktop_flask_persistence(tmp_path, monkeypatch):
    from app import create_app
    from app.extensions import db
    from app.models.study import Study
    from app.services.institutional_form_service import save_form, load_form
    from app.services.map_attachment_service import attachment_path
    root = tmp_path / "desktop-data"
    monkeypatch.setenv("IPPLIAP_DATA_DIR", str(root))
    monkeypatch.setenv("PILOT_AUTH_ENABLED", "1")
    monkeypatch.setenv("DATABASE_URL", "sqlite:///should_not_be_used.db")
    app = create_app()
    assert Path(app.instance_path) == root / "instance"
    assert Path(app.config["UPLOAD_FOLDER"]) == root / "uploads"
    assert Path(app.config["EXPORT_FOLDER"]) == root / "exports"
    assert app.config["IPPLIAP_DESKTOP_MODE"] is True
    with app.app_context():
        study = Study(folio="PS73-TEST", student_name="Ficticio", status="FORMULARIO")
        db.session.add(study)
        db.session.commit()
        sid = study.id
        save_form(app.instance_path, sid, {"data": {"nombre_alumno": "Ficticio"}})
        assert attachment_path(app.instance_path, sid).parent == root / "instance" / "map_attachments"
        db.session.remove()
        db.engine.dispose()
    assert (root / "instance" / "prototipado_b.db").is_file()
    second = create_app()
    with second.app_context():
        assert db.session.get(Study, sid).student_name == "Ficticio"
        assert load_form(second.instance_path, sid)["data"]["nombre_alumno"] == "Ficticio"
        db.session.remove()
        db.engine.dispose()


@pytest.mark.parametrize("phrase, expected", [
    ("Solicita ingresar al taller PALA Matemáticas en el turno vespertino.", "PALA — Matemáticas"),
    ("Grado o taller que solicita: PALA de Lectura y escritura.", "PALA — Lectura y escritura"),
    ("Solicita ingresar al taller PALA en el turno vespertino.", "PALA"),
])
def test_pala_named(phrase, expected):
    assert interpret_dictation(phrase)["data"]["grado"] == expected
