from app import create_app
from app.services.institutional_form_service import calculate_reference
from app.services.voice_intake_service import interpret_dictation

# Periodicidad
sample = {
    "agua": 450,
    "agua_periodo": "bimestral",
    "luz": 900,
    "luz_periodo": "trimestral",
    "gas": 800,
    "gas_periodo": "cuatrimestral",
    "renta": 12000,
    "renta_periodo": "anual",
    "alimentos": 3000,
    "alimentos_periodo": "mensual",
}
extras = [{
    "concepto": "Implante",
    "monto_mensual": 6000,
    "periodicidad": "semestral",
    "detalle": "Pago temporal",
}]

calc = calculate_reference(
    sample,
    family_members=[{"nombre": "Ana", "parentesco": "Madre", "responsable": True}],
    income_rows=[{"integrante": "Ana", "aportacion_mensual": 10000}],
    extra_expenses=extras,
)

print("AGUA_MENSUAL:", calc["expense_detail"]["agua"])
print("LUZ_MENSUAL:", calc["expense_detail"]["luz"])
print("GAS_MENSUAL:", calc["expense_detail"]["gas"])
print("RENTA_MENSUAL:", calc["expense_detail"]["renta"])
print("EXTRA:", calc["extra_expenses"])

assert round(calc["expense_detail"]["agua"], 2) == 225.00
assert round(calc["expense_detail"]["luz"], 2) == 300.00
assert round(calc["expense_detail"]["gas"], 2) == 200.00
assert round(calc["expense_detail"]["renta"], 2) == 1000.00
assert round(calc["extra_expenses"][0]["monto_mensual"], 2) == 1000.00

speech = """
Solicitud nueva. El alumno José López Martínez tiene 7 años y solicita grado 2, turno matutino.
Fecha de entrevista 29 de octubre de 2026.
La madre se llama Ana López, tiene 33 años, trabaja como comerciante, es responsable, gana 8000 pesos y aporta 6500.
El abuelo se llama Pedro López, tiene 56 años, aporta 1500.
Renta 3000 mensual. Agua 450 bimestral. Luz 900 trimestral. Gas 800 cuatrimestral.
Beca actual 25 por ciento. Implante 6000 semestral.
"""

parsed = interpret_dictation(speech)
print("DICTADO_DATA:", parsed["data"])
print("DICTADO_FAMILIA:", parsed["family_members"])
print("DICTADO_INGRESOS:", parsed["income_rows"])
print("DICTADO_EXTRAS:", parsed["extra_expenses"])

assert parsed["data"]["solicitud_tipo"] == "Nueva"
assert parsed["data"]["turno"] == "Matutino"
assert parsed["data"]["fecha"] == "2026-10-29"
assert parsed["data"]["agua"] == 450.0
assert parsed["data"]["agua_periodo"] == "bimestral"
assert parsed["data"]["luz_periodo"] == "trimestral"
assert parsed["data"]["gas_periodo"] == "cuatrimestral"
assert parsed["data"]["beca_actual_pct"] == "25"
assert any(x["responsable"] for x in parsed["family_members"])
assert any(x["concepto"] == "Implante" for x in parsed["extra_expenses"])

app = create_app()
routes = sorted(str(r) for r in app.url_map.iter_rules() if "/estudios" in str(r))
print("RUTAS:", routes)
assert "/estudios/<int:study_id>/dictado" in routes

health = app.test_client().get("/diagnostics/health")
print("HEALTH:", health.status_code, health.get_json())
assert health.status_code == 200

print("VALIDACION_FUNCIONAL_VOZ_OK")
