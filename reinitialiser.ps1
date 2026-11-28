# Remet la démo à zéro (Windows PowerShell) :  .\reinitialiser.ps1
# Supprime la base et les fichiers importés (dossier var\). Au prochain lancement, le jeu de
# démonstration fictif (data\seed.json) est rechargé et la numérotation repart de zéro.
# Arrêter le serveur avant (Ctrl+C dans son terminal) : Windows verrouille la base ouverte.
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

$busy = Get-NetTCPConnection -LocalPort 8000 -State Listen -ErrorAction SilentlyContinue
if ($busy) {
    Write-Host "Le serveur tourne encore sur le port 8000 : arrêtez-le (Ctrl+C) puis relancez ce script."
    exit 1
}
if (Test-Path "var") {
    Remove-Item -Recurse -Force "var"
    Write-Host "Base de démonstration supprimée. Relancez .\lancer.ps1 : le jeu fictif sera rechargé."
} else {
    Write-Host "Rien à supprimer : la base est déjà neuve."
}
