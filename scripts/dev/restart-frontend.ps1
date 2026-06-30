param(
    [int]$Port = 5175,
    [int]$BackendPort = 8099
)

$ErrorActionPreference = "Stop"
. "$PSScriptRoot\_common.ps1"

$root = Get-ProjectRoot
Write-Host "=== Restart frontend (port $Port, proxy -> $BackendPort) ==="
Stop-PortListener -Port $Port
Start-FrontendProcess -ProjectRoot $root -Port $Port -BackendPort $BackendPort
Write-Host "Done. Open http://127.0.0.1:$Port"
