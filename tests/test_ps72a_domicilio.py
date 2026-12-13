from app.services.institutional_form_service import full_address, save_form, load_form
from app.services.narrative_parser import interpret_dictation


def test_domicilio_estructurado():
    data = {"calle": "Ejemplo", "numero": "25", "colonia": "Prueba", "alcaldia_municipio": "Iztapalapa", "codigo_postal": "00000", "estado": "CDMX"}
    assert "Iztapalapa" in full_address(data)
    assert full_address({"domicilio": "Dirección anterior"}) == "Dirección anterior"


def test_dictado_cdmx():
    r = interpret_dictation("El alumno vive en la calle Ejemplo, número 25, colonia Prueba, alcaldía Iztapalapa, Ciudad de México.")
    assert r["data"].get("alcaldia_municipio") == "Iztapalapa"


def test_dictado_edomex():
    r = interpret_dictation("La alumna vive en la calle Ejemplo, número 125, colonia Prueba, municipio de Nezahualcóyotl, Estado de México.")
    assert r["data"].get("alcaldia_municipio") == "Nezahualcóyotl"


def test_guardado_aislado(tmp_path):
    data = {"calle": "Ejemplo", "numero": "25", "alcaldia_municipio": "Iztapalapa", "estado": "CDMX", "grado": "Taller de apoyo PALA"}
    saved = save_form(tmp_path, 1, {"data": data})
    assert "Iztapalapa" in saved["data"]["domicilio"]
    assert "Iztapalapa" in saved["maps_url"]
    assert load_form(tmp_path, 1)["data"]["grado"] == "Taller de apoyo PALA"
