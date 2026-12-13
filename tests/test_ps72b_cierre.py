from io import BytesIO

import pytest
from flask import Flask
from PIL import Image
from app.extensions import db
from app.models.study import Study
from app.routes.institutional_forms import institutional_bp
from app.services.narrative_parser import interpret_dictation


@pytest.mark.parametrize("phrase", [
    "Solicita ingresar al taller PALA en el turno vespertino.",
    "Grado o taller que solicita: PALA.",
    "Solicita el taller de apoyo PALA.",
])
def test_pala_explicit(phrase):
    assert interpret_dictation(phrase)["data"]["grado"] == "PALA"


def test_pala_not_requested():
    data = interpret_dictation("Su hermano asiste al taller PALA.")["data"]
    assert data.get("grado") != "PALA"


@pytest.fixture
def case(tmp_path):
    app = Flask(__name__, instance_path=str(tmp_path))
    app.config.update(TESTING=True, SQLALCHEMY_DATABASE_URI="sqlite:///:memory:")
    db.init_app(app)
    app.register_blueprint(institutional_bp)
    with app.app_context():
        db.create_all()
        study = Study(folio="PS72B-TEST", student_name="Caso ficticio", status="FORMULARIO")
        db.session.add(study)
        db.session.commit()
        sid = study.id
    yield app, app.test_client(), f"/estudios/{sid}", sid
    with app.app_context():
        db.session.remove()
        db.drop_all()


HEADER = {"X-Requested-With": "XMLHttpRequest"}


def save(client, url):
    return client.post(url + "/guardar", json={"data": {"nombre_alumno": "Prueba", "colegiatura_maxima": 1600}})


def upload(client, url):
    image = BytesIO()
    Image.new("RGB", (30, 30), "white").save(image, "PNG")
    image.seek(0)
    return client.post(url + "/mapa-captura", data={"image": (image, "test.png")}, headers=HEADER)


def status(app, sid):
    with app.app_context():
        return db.session.get(Study, sid).status


def test_draft_allowed_close_requires_map(case):
    app, client, url, sid = case
    assert save(client, url).status_code == 200
    response = client.post(url + "/cerrar", headers=HEADER)
    assert response.status_code == 409
    assert status(app, sid) == "FORMULARIO"


def test_close_and_reopen_on_edit(case):
    app, client, url, sid = case
    assert save(client, url).status_code == 200
    assert upload(client, url).status_code == 200
    assert client.post(url + "/cerrar", headers=HEADER).status_code == 200
    assert status(app, sid) == "CERRADO"
    assert save(client, url).status_code == 200
    assert status(app, sid) == "FORMULARIO"


def test_close_and_reopen_on_map_delete(case):
    app, client, url, sid = case
    assert save(client, url).status_code == 200
    assert upload(client, url).status_code == 200
    assert client.post(url + "/cerrar", headers=HEADER).status_code == 200
    assert client.delete(url + "/mapa-captura", headers=HEADER).status_code == 200
    assert status(app, sid) == "FORMULARIO"
    assert client.post(url + "/cerrar", headers=HEADER).status_code == 409


def test_close_requires_saved_data_and_header(case):
    app, client, url, sid = case
    assert upload(client, url).status_code == 200
    assert client.post(url + "/cerrar").status_code == 403
    assert client.post(url + "/cerrar", headers=HEADER).status_code == 409
