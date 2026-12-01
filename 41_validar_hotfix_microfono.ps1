param()
$ErrorActionPreference = "Stop"
$Failures = 0

function OK($Text) {
    Write-Host "OK - $Text" -ForegroundColor Green
}

function FAIL($Text) {
    Write-Host "FALLO - $Text" -ForegroundColor Red
    $script:Failures++
}

Write-Host "========================================================" -ForegroundColor Green
Write-Host " IPPLIAP - PS41 VALIDAR HOTFIX MICROFONO" -ForegroundColor Green
Write-Host "========================================================" -ForegroundColor Green

$Project = "C:\Users\Leo\Documents\Prototipo_B"
Set-Location $Project

$File = ".\app\static\js\institutional_voice.js"

if (Test-Path $File) {
    OK "institutional_voice.js"
}
else {
    FAIL "Falta institutional_voice.js"
}

if (Test-Path $File) {
    $Text = Get-Content $File -Raw -Encoding UTF8

    foreach ($Needle in @(
        "ensureMicrophonePermission",
        "getUserMedia",
        "keepListening",
        "restartRecognition",
        "not-allowed",
        "audio-capture",
        "network",
        "no-speech"
    )) {
        if ($Text.Contains($Needle)) {
            OK $Needle
        }
        else {
            FAIL "No aparece $Needle"
        }
    }
}

python -c "from app import create_app; a=create_app(); c=a.test_client(); r=c.get('/diagnostics/health'); print(r.status_code,r.get_json()); assert r.status_code==200"
if ($LASTEXITCODE -eq 0) {
    OK "Flask health"
}
else {
    FAIL "Flask health"
}

Write-Host ""

if ($Failures -eq 0) {
    Write-Host "VALIDACION PS41: 0 FALLOS" -ForegroundColor Green
    Write-Host "Pruebe primero en Chrome o Edge normal, NO dentro del navegador integrado de VS Code." -ForegroundColor Cyan
}
else {
    Write-Host "VALIDACION PS41: $Failures FALLO(S)" -ForegroundColor Red
    Write-Host "NO HAGA COMMIT." -ForegroundColor Red
    exit 1
}
