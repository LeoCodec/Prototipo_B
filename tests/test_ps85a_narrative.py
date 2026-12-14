from pathlib import Path
from app.services.narrative_parser import interpret_dictation

CASE=Path(__file__).with_name('fixtures').joinpath('ps85a_jose.txt').read_text(encoding='utf-8')

def check_case(parse):
    r=parse(CASE); d=r['data']
    expected={'nombre_alumno':'José Emiliano','apellido_paterno_alumno':'López','apellido_materno_alumno':'Martínez','edad':'7','celular':'0001234568','solicitante_nombre':'Laura Martínez Hernández','solicitante_parentesco':'Madre','solicitante_edad':'36','solicitante_telefono':'0001234567','solicitante_celular':'0001234568','solicitante_escolaridad':'preparatoria terminada','solicitante_ocupacion':'auxiliar administrativa','solicitante_trabajo_telefono':'0001234569','solicitante_correo':'laura@example.invalid','alcaldia_municipio':'Nezahualcóyotl','grado':'2° de primaria','telefono_gasto':400,'telefono_gasto_periodo':'mensual'}
    for k,v in expected.items():
        assert (float(d[k])==v if isinstance(v,(int,float)) and k in d else str(d.get(k))==str(v)), (k,d.get(k),v)
    assert 'Servicios Administrativos de Prueba' in d['solicitante_trabajo']
    assert 'Nezahualcóyotl' in d['solicitante_domicilio']
    assert d['dictado_original']==CASE.strip()
    assert {x['nombre'] for x in r['family_members']}=={'José Emiliano López Martínez','Laura Martínez Hernández','Carmen Hernández García'},r['family_members']
    assert len(r['family_members'])==3
    assert next(x for x in r['family_members'] if x['parentesco']=='Madre')['responsable']
    assert len(r['income_rows'])==2,r['income_rows']
    incomes={x['integrante']:(x['ingreso_mensual'],x['aportacion_mensual']) for x in r['income_rows']}
    assert incomes=={'Laura Martínez Hernández':(14000,12000),'Carmen Hernández García':(2500,2000)},incomes
    assert {(x['concepto'],x['monto_mensual'],x['periodicidad']) for x in r['extra_expenses']}=={('Terapia',600,'mensual'),('Aparato auditivo',1800,'anual')},r['extra_expenses']
    assert not any('varios alumnos' in x for x in r['warnings']),r['warnings']
    assert 'final_fee' not in d
    periods={'mensual':1,'bimestral':2,'trimestral':3,'cuatrimestral':4,'semestral':6,'anual':12}
    fields=('predial_anual','gastos_anuales','vacaciones_anual','renta','luz','agua','telefono_gasto','gas','alimentos','automovil','pasajes','colegiaturas','vestido','medico_medicinas','muebles_hogar','creditos_personales','otros_gastos')
    expense=sum(d[k]/periods[d[k+'_periodo']] for k in fields)+sum(x['monto_mensual']/periods[x['periodicidad']] for x in r['extra_expenses'])
    assert expense==13600,expense

def test_ps85a_jose_completo():
    check_case(interpret_dictation)

def test_ps85a_dos_alumnos_reales():
    r=interpret_dictation('El alumno se llama Luis Pérez y tiene 8 años. El alumno se llama Daniel Pérez y tiene 9 años.')
    assert 'nombre_alumno' not in r['data']
    assert any('varios alumnos' in x for x in r['warnings'])

def test_ps85a_no_inventar_ingreso():
    r=interpret_dictation('La madre Ana Pérez tiene 35 años. El padre Luis Pérez tiene 40 años. La renta es de 5000 pesos mensuales.')
    assert not r['income_rows']

def test_ps85a_pala():
    r=interpret_dictation('Solicita ingresar al taller PALA de Lectura en el turno vespertino.')
    assert r['data']['grado']=='PALA — Lectura'
