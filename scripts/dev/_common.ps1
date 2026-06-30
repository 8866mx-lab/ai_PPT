# Shared helpers for dev restart scripts

function Get-ProjectRoot {
    $root = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
    if (-not (Test-Path (Join-Path $root "backend\src\main.py"))) {
        throw "Cannot find project root (expected backend\src\main.py under $root)"
    }
    return $root
}

function Stop-PortListener {
    param([int]$Port)

    $connections = Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue
    if (-not $connections) {
        Write-Host "Port $Port : no listener"
        return
    }

    $pids = $connections | Select-Object -ExpandProperty OwningProcess -Unique
    foreach ($procId in $pids) {
        try {
            $name = (Get-Process -Id $procId -ErrorAction SilentlyContinue).ProcessName
            Write-Host "Stopping PID $procId ($name) on port $Port"
            Stop-Process -Id $procId -Force -ErrorAction Stop
        } catch {
            Write-Warning "Failed to stop PID ${procId}: $_"
        }
    }
    Start-Sleep -Milliseconds 500
}

function Get-BackendPython {
    param([string]$ProjectRoot)

    $backendDir = Join-Path $ProjectRoot "backend"
    $python = Join-Path $backendDir ".venv\Scripts\python.exe"
    if (-not (Test-Path $python)) {
        $python = Join-Path $ProjectRoot ".venv\Scripts\python.exe"
    }
    if (-not (Test-Path $python)) {
        throw "Python venv not found. Run: cd backend; python -m venv .venv; pip install -r requirements.txt"
    }
    return @{
        Python     = $python
        BackendDir = $backendDir
    }
}

function Start-BackendProcess {
    param(
        [string]$ProjectRoot,
        [int]$Port = 8099,
        [switch]$Integrated
    )

    $info = Get-BackendPython -ProjectRoot $ProjectRoot
    $backendDir = $info.BackendDir
    $python = $info.Python

    Write-Host "Starting backend on http://127.0.0.1:$Port ..."

    if ($Integrated) {
        Set-Location $backendDir
        $env:PYTHONPATH = ".;.."
        $env:APP_PORT = "$Port"
        & $python -m uvicorn src.main:app --host 127.0.0.1 --port $Port
        return
    }

    $cmd = @"
Set-Location '$backendDir'
`$env:PYTHONPATH = '.;..'
`$env:APP_PORT = '$Port'
& '$python' -m uvicorn src.main:app --host 127.0.0.1 --port $Port
"@

    Start-Process powershell -ArgumentList @("-NoExit", "-Command", $cmd) | Out-Null
}

function Start-FrontendProcess {
    param(
        [string]$ProjectRoot,
        [int]$Port = 5175,
        [int]$BackendPort = 8099
    )

    $frontendDir = Join-Path $ProjectRoot "frontend"
    if (-not (Test-Path (Join-Path $frontendDir "package.json"))) {
        throw "frontend/package.json not found"
    }

    $cmd = @"
Set-Location '$frontendDir'
`$env:VITE_BACKEND_PROXY_TARGET = 'http://localhost:$BackendPort'
Write-Host 'Frontend proxy ->' `$env:VITE_BACKEND_PROXY_TARGET
npm run dev
"@

    Write-Host "Starting frontend on http://127.0.0.1:$Port ..."
    Start-Process powershell -ArgumentList @("-NoExit", "-Command", $cmd) | Out-Null
}
