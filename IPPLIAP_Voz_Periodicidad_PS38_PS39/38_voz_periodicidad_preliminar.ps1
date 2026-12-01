param()
$ErrorActionPreference = "Stop"

Write-Host "========================================================" -ForegroundColor Green
Write-Host " IPPLIAP - PS38 VOZ + PERIODICIDAD PRELIMINAR" -ForegroundColor Green
Write-Host "========================================================" -ForegroundColor Green

$Project = "C:\Users\Leo\Documents\Prototipo_B"
$Package = Split-Path -Parent $MyInvocation.MyCommand.Path
$Payload = Join-Path $Package "payload"

Set-Location $Project

if ((git branch --show-current).Trim() -ne "main") {
    throw "Debe ejecutar PS38 desde la rama main."
}

$Required = @(
    "$Payload\voice_intake_service.py",
    "$Payload\institutional_voice.js",
    "$Payload\apply_patch.py"
)
foreach ($File in $Required) {
    if (-not (Test-Path $File)) {
        throw "Falta archivo del paquete: $File"
    }
}

$Backup = Join-Path $env:TEMP ("IPPLIAP_PS38_BACKUP_" + (Get-Date -Format "yyyyMMdd_HHmmss"))
New-Item -ItemType Directory -Path $Backup -Force | Out-Null

foreach ($File in @(
    ".\app\routes\institutional_forms.py",
    ".\app\services\institutional_form_service.py",
    ".\app\templates\institutional_form.html",
    ".\app\templates\institutional_cases.html"
)) {
    if (Test-Path $File) {
        Copy-Item $File $Backup -Force
    }
}

Write-Host "Backup temporal fuera del repo: $Backup" -ForegroundColor Yellow

Copy-Item "$Payload\voice_intake_service.py" ".\app\services\voice_intake_service.py" -Force
Copy-Item "$Payload\institutional_voice.js" ".\app\static\js\institutional_voice.js" -Force

$env:PYTHONPATH = $Project
python "$Payload\apply_patch.py"
if ($LASTEXITCODE -ne 0) {
    throw "PS38 no pudo aplicar el parche. NO HAGA COMMIT."
}

python -m py_compile `
    ".\app\routes\institutional_forms.py" `
    ".\app\services\institutional_form_service.py" `
    ".\app\services\voice_intake_service.py"

if ($LASTEXITCODE -ne 0) {
    throw "Error de compilacion. NO HAGA COMMIT."
}

python -c "from app import create_app; a=create_app(); print('APP_OK:',a.name); print([str(r) for r in a.url_map.iter_rules() if 'dictado' in str(r)])"
if ($LASTEXITCODE -ne 0) {
    throw "create_app fallo. NO HAGA COMMIT."
}

Remove-Item Env:PYTHONPATH -ErrorAction SilentlyContinue

Write-Host ""
Write-Host "PS38 COMPLETADO" -ForegroundColor Green
Write-Host "Ahora ejecute: .\39_validar_voz_periodicidad.ps1" -ForegroundColor Cyan
Write-Host ""
git status --short
