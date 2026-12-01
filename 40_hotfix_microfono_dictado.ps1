param()
$ErrorActionPreference = "Stop"

Write-Host "========================================================" -ForegroundColor Green
Write-Host " IPPLIAP - PS40 HOTFIX MICROFONO / DICTADO" -ForegroundColor Green
Write-Host "========================================================" -ForegroundColor Green

$Project = "C:\Users\Leo\Documents\Prototipo_B"
Set-Location $Project

$Target = ".\app\static\js\institutional_voice.js"

if (-not (Test-Path $Target)) {
    throw "No existe $Target. Primero debe estar aplicado PS38."
}

$Backup = Join-Path $env:TEMP ("institutional_voice_pre_ps40_" + (Get-Date -Format "yyyyMMdd_HHmmss") + ".js")
Copy-Item $Target $Backup -Force

Write-Host "Backup temporal:" $Backup -ForegroundColor Yellow

$Source = Join-Path $PSScriptRoot "payload\institutional_voice.js"

if (-not (Test-Path $Source)) {
    throw "No existe payload\institutional_voice.js. Mantenga la carpeta payload junto al PS40."
}

Copy-Item $Source $Target -Force

Write-Host "JS_REEMPLAZADO=OK" -ForegroundColor Green

python -c "from app import create_app; a=create_app(); print('APP_OK:',a.name)"
if ($LASTEXITCODE -ne 0) {
    throw "create_app fallo. NO HAGA COMMIT."
}

Write-Host ""
Write-Host "PS40 COMPLETADO" -ForegroundColor Green
Write-Host "Ahora ejecute: .\41_validar_hotfix_microfono.ps1" -ForegroundColor Cyan
