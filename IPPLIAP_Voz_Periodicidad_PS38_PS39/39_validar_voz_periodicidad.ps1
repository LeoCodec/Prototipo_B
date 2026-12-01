param()
$ErrorActionPreference = "Stop"
$Failures = 0

function OK($Text) { Write-Host "OK - $Text" -ForegroundColor Green }
function FAIL($Text) {
    Write-Host "FALLO - $Text" -ForegroundColor Red
    $script:Failures++
}

Write-Host "========================================================" -ForegroundColor Green
Write-Host " IPPLIAP - PS39 VALIDAR VOZ + PERIODICIDAD" -ForegroundColor Green
Write-Host "========================================================" -ForegroundColor Green

$Project = "C:\Users\Leo\Documents\Prototipo_B"
$Package = Split-Path -Parent $MyInvocation.MyCommand.Path
$Payload = Join-Path $Package "payload"

Set-Location $Project
$env:PYTHONPATH = $Project

if ((git branch --show-current).Trim() -eq "main") { OK "Rama main" } else { FAIL "Rama main" }

foreach ($File in @(
    ".\app\services\voice_intake_service.py",
    ".\app\static\js\institutional_voice.js",
    ".\app\routes\institutional_forms.py",
    ".\app\services\institutional_form_service.py",
    ".\app\templates\institutional_form.html",
    ".\app\templates\institutional_cases.html"
)) {
    if (Test-Path $File) { OK $File } else { FAIL "Falta $File" }
}

python -m py_compile `
    ".\app\routes\institutional_forms.py" `
    ".\app\services\institutional_form_service.py" `
    ".\app\services\voice_intake_service.py"

if ($LASTEXITCODE -eq 0) { OK "Compilacion Python" } else { FAIL "Compilacion Python" }

if (Test-Path "$Payload\validate_voice.py") {
    python "$Payload\validate_voice.py"
    if ($LASTEXITCODE -eq 0) { OK "Periodicidad, dictado y Flask" } else { FAIL "Validacion funcional" }
} else {
    FAIL "Falta validate_voice.py en payload"
}

$Html = Get-Content ".\app\templates\institutional_form.html" -Raw -Encoding UTF8
foreach ($Needle in @(
    "Dictar el caso",
    "voiceTranscript",
    "voiceInterpret",
    "Monto capturado",
    "Periodicidad"
)) {
    if ($Html -match [Regex]::Escape($Needle)) { OK $Needle } else { FAIL "No aparece: $Needle" }
}

$Cases = Get-Content ".\app\templates\institutional_cases.html" -Raw -Encoding UTF8
if ($Cases.Contains("caseVoiceStart")) { OK "Microfono en Crear expediente" } else { FAIL "Microfono Crear expediente" }

Remove-Item Env:PYTHONPATH -ErrorAction SilentlyContinue

Write-Host ""
git status --short
Write-Host ""

if ($Failures -eq 0) {
    Write-Host "VALIDACION PS39: 0 FALLOS" -ForegroundColor Green
    Write-Host "Abra /estudios/ y pruebe el microfono. NO HAGA COMMIT hasta revisar visualmente." -ForegroundColor Cyan
} else {
    Write-Host "VALIDACION PS39: $Failures FALLO(S)" -ForegroundColor Red
    Write-Host "NO HAGA COMMIT." -ForegroundColor Red
    exit 1
}
