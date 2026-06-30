param(
    [int]$BackendPort = 8099,
    [int]$FrontendPort = 5175
)

$ErrorActionPreference = "Stop"
. "$PSScriptRoot\_common.ps1"

Write-Host "=== Stop dev servers ==="
Stop-PortListener -Port $BackendPort
Stop-PortListener -Port $FrontendPort
Write-Host "Done."
