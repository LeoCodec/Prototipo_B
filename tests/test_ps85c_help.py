from pathlib import Path

def test_ps85c_assets_local():
    js=Path('app/static/js/ps85_help.js').read_text(encoding='utf-8')
    assert all(key in js for key in ('solicitud_tipo','alcaldia_municipio','predial_anual','colegiatura_maxima','Impr Pant','showModal'))
    assert 'innerHTML' not in js and 'fetch(' not in js
    base=Path('app/templates/base.html').read_text(encoding='utf-8')
    assert 'js/ps85_help.js' in base and 'css/ps85_help.css' in base
