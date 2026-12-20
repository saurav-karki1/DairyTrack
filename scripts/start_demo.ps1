<#
.SYNOPSIS
    Starts DairyTrack in public demonstration mode behind a Cloudflare Quick Tunnel.
.DESCRIPTION
    1. Checks the project virtual environment.
    2. Checks cloudflared availability.
    3. Verifies Django configuration and local MySQL connectivity.
    4. Collects static files for WhiteNoise.
    5. Starts cloudflared Quick Tunnel and captures the generated HTTPS URL.
    6. Starts Django on 127.0.0.1:8000 with DEBUG=False and CSRF_TRUSTED_ORIGINS set
       to the actual generated tunnel hostname.
    7. Cleans up both processes on Ctrl+C or exit.
#>

$ErrorActionPreference = "Stop"
$ProjectRoot = Split-Path -Parent $PSScriptRoot
$PythonExe = Join-Path $ProjectRoot "venv\Scripts\python.exe"
$ManagePy = Join-Path $ProjectRoot "manage.py"
$LocalCloudflared = Join-Path $ProjectRoot "cloudflared.exe"

Write-Host "=== DairyTrack Public Demo Startup ===" -ForegroundColor Cyan

# 1. Check virtual environment
if (-not (Test-Path $PythonExe)) {
    Write-Error "Virtual environment not found at '$PythonExe'. Create it and install requirements.txt first."
    exit 1
}
Write-Host "[1/6] Virtual environment OK: $PythonExe" -ForegroundColor Green

# 2. Check cloudflared
$CloudflaredExe = $null
if (Test-Path $LocalCloudflared) {
    $CloudflaredExe = $LocalCloudflared
} else {
    $cmd = Get-Command cloudflared -ErrorAction SilentlyContinue
    if ($cmd) {
        $CloudflaredExe = $cmd.Source
    }
}
if (-not $CloudflaredExe) {
    Write-Error "cloudflared not found. Run '.\scripts\check_cloudflared.ps1 -Install' first."
    exit 1
}
Write-Host "[2/6] cloudflared OK: $CloudflaredExe" -ForegroundColor Green

# 3. Check Django and local MySQL availability
Push-Location $ProjectRoot
try {
    Write-Host "[3/6] Checking Django configuration and local MySQL..." -ForegroundColor Cyan
    & $PythonExe $ManagePy check
    if ($LASTEXITCODE -ne 0) {
        throw "Django system check failed."
    }

    & $PythonExe -c "import os, django; os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings'); django.setup(); from django.db import connection; cur = connection.cursor(); cur.execute('SELECT 1, DATABASE()'); print('MySQL OK:', cur.fetchone())"
    if ($LASTEXITCODE -ne 0) {
        throw "Local MySQL connection check failed. Ensure MySQL Server is running and .env is configured."
    }

    # 4. Collect static files for WhiteNoise
    Write-Host "[4/6] Collecting static files for WhiteNoise..." -ForegroundColor Cyan
    $env:DEBUG = "False"
    & $PythonExe $ManagePy collectstatic --noinput
    if ($LASTEXITCODE -ne 0) {
        throw "collectstatic failed."
    }
}
finally {
    Pop-Location
}

$TunnelProc = $null
$DjangoProc = $null
$TunnelOutLog = [System.IO.Path]::GetTempFileName()
$TunnelErrLog = [System.IO.Path]::GetTempFileName()

try {
    # 5. Start cloudflared Quick Tunnel first so we can capture the actual generated URL
    Write-Host "[5/6] Starting Cloudflare Quick Tunnel (http://127.0.0.1:8000)..." -ForegroundColor Cyan
    $TunnelProc = Start-Process `
        -FilePath $CloudflaredExe `
        -ArgumentList @("tunnel", "--url", "http://127.0.0.1:8000", "--no-autoupdate") `
        -WorkingDirectory $ProjectRoot `
        -RedirectStandardOutput $TunnelOutLog `
        -RedirectStandardError $TunnelErrLog `
        -NoNewWindow `
        -PassThru

    $TunnelUrl = $null
    $Deadline = (Get-Date).AddSeconds(30)
    while ((Get-Date) -lt $Deadline) {
        if ($TunnelProc.HasExited) {
            $errText = Get-Content $TunnelErrLog -Raw -ErrorAction SilentlyContinue
            throw "cloudflared exited unexpectedly.`n$errText"
        }
        $combined = ""
        if (Test-Path $TunnelOutLog) { $combined += (Get-Content $TunnelOutLog -Raw -ErrorAction SilentlyContinue) }
        if (Test-Path $TunnelErrLog) { $combined += "`n" + (Get-Content $TunnelErrLog -Raw -ErrorAction SilentlyContinue) }
        if ($combined -match "https://([a-zA-Z0-9-]+\.trycloudflare\.com)") {
            $TunnelUrl = "https://$($Matches[1])"
            $TunnelHost = $Matches[1]
            break
        }
        Start-Sleep -Milliseconds 400
    }

    if (-not $TunnelUrl) {
        $errText = Get-Content $TunnelErrLog -Raw -ErrorAction SilentlyContinue
        throw "Timed out waiting for Cloudflare Quick Tunnel URL.`n$errText"
    }

    # 6. Start Django with DEBUG=False and exact tunnel hostname in ALLOWED_HOSTS & CSRF_TRUSTED_ORIGINS
    Write-Host "[6/6] Starting Django on 127.0.0.1:8000 (DEBUG=False, WhiteNoise enabled)..." -ForegroundColor Cyan
    $env:DEBUG = "False"
    $env:ALLOWED_HOSTS = "$TunnelHost,127.0.0.1,localhost"
    $env:CSRF_TRUSTED_ORIGINS = $TunnelUrl

    $DjangoProc = Start-Process `
        -FilePath $PythonExe `
        -ArgumentList @("manage.py", "runserver", "127.0.0.1:8000", "--noreload") `
        -WorkingDirectory $ProjectRoot `
        -NoNewWindow `
        -PassThru

    # Wait briefly for Django to bind port 8000
    $DjangoReady = $false
    for ($i = 0; $i -lt 20; $i++) {
        if ($DjangoProc.HasExited) {
            throw "Django server exited unexpectedly with code $($DjangoProc.ExitCode)."
        }
        try {
            $tcp = New-Object System.Net.Sockets.TcpClient
            $tcp.Connect("127.0.0.1", 8000)
            $tcp.Close()
            $DjangoReady = $true
            break
        } catch {
            Start-Sleep -Milliseconds 300
        }
    }

    if (-not $DjangoReady) {
        throw "Django did not start listening on 127.0.0.1:8000 in time."
    }

    Write-Host ""
    Write-Host "============================================================" -ForegroundColor Green
    Write-Host " DairyTrack Public Demo is LIVE" -ForegroundColor Green
    Write-Host " Public HTTPS URL : $TunnelUrl" -ForegroundColor Yellow
    Write-Host " Local URL        : http://127.0.0.1:8000"
    Write-Host " Security         : DEBUG=False | WhiteNoise | MySQL private"
    Write-Host " CSRF Origin      : $TunnelUrl"
    Write-Host " Press Ctrl+C to stop both Django and Cloudflare Tunnel." -ForegroundColor Cyan
    Write-Host "============================================================" -ForegroundColor Green
    Write-Host ""

    while (-not $TunnelProc.HasExited -and -not $DjangoProc.HasExited) {
        Start-Sleep -Seconds 1
    }
}
finally {
    Write-Host ""
    Write-Host "Shutting down demo processes..." -ForegroundColor Yellow
    if ($DjangoProc -and -not $DjangoProc.HasExited) {
        Stop-Process -Id $DjangoProc.Id -Force -ErrorAction SilentlyContinue
        Write-Host "[OK] Stopped Django server (PID $($DjangoProc.Id))."
    }
    if ($TunnelProc -and -not $TunnelProc.HasExited) {
        Stop-Process -Id $TunnelProc.Id -Force -ErrorAction SilentlyContinue
        Write-Host "[OK] Stopped cloudflared tunnel (PID $($TunnelProc.Id))."
    }
    Remove-Item $TunnelOutLog, $TunnelErrLog -Force -ErrorAction SilentlyContinue
}

