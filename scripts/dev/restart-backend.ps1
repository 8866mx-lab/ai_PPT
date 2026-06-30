param(
    [int]$Port = 8099,
    [switch]$Integrated
)

$ErrorActionPreference = "Stop"
. "$PSScriptRoot\_common.ps1"

$root = Get-ProjectRoot
Write-Host "=== Restart backend (port $Port) ==="
Stop-PortListener -Port $Port
Start-BackendProcess -ProjectRoot $root -Port $Port -Integrated:$Integrated
if (-not $Integrated) {
    Write-Host "Done. Health: curl http://127.0.0.1:$Port/api/health"
}
