# Lance NOVA FACTURE en une commande (Windows PowerShell) :  .\lancer.ps1
# - compile l'interface si nécessaire (Interface/dist)
# - démarre le serveur FastAPI qui sert l'API ET l'interface sur http://127.0.0.1:8000
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

if (-not (Test-Path "Interface\dist\index.html")) {
    Write-Host "Compilation de l'interface (première fois)..."
    Push-Location Interface
    if (-not (Test-Path "node_modules")) { npm install --no-audit --no-fund }
    npm run build
    Pop-Location
}

Write-Host "NOVA FACTURE : ouvrez http://127.0.0.1:8000  (Ctrl+C pour arrêter)"
python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
