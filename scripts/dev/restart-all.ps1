param(
    [int]$BackendPort = 8099,
    [int]$FrontendPort = 5175
)

$ErrorActionPreference = "Stop"
. "$PSScriptRoot\_common.ps1"

$root = Get-ProjectRoot
Write-Host "=== Restart backend + frontend ==="
Stop-PortListener -Port $BackendPort
Stop-PortListener -Port $FrontendPort
Start-BackendProcess -ProjectRoot $root -Port $BackendPort
Start-Sleep -Seconds 2
Start-FrontendProcess -ProjectRoot $root -Port $FrontendPort -BackendPort $BackendPort
Write-Host "Done."
Write-Host "  Backend:  http://127.0.0.1:$BackendPort/api/health"
Write-Host "  Frontend: http://127.0.0.1:$FrontendPort"
