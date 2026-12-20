<#
.SYNOPSIS
    Checks for cloudflared on Windows and optionally downloads it into the project root.
.EXAMPLE
    .\scripts\check_cloudflared.ps1
    .\scripts\check_cloudflared.ps1 -Install
#>
param(
    [switch]$Install
)

$ErrorActionPreference = "Stop"
$ProjectRoot = Split-Path -Parent $PSScriptRoot
$LocalBinary = Join-Path $ProjectRoot "cloudflared.exe"

function Resolve-Cloudflared {
    if (Test-Path $LocalBinary) {
        return $LocalBinary
    }
    $cmd = Get-Command cloudflared -ErrorAction SilentlyContinue
    if ($cmd) {
        return $cmd.Source
    }
    return $null
}

$existing = Resolve-Cloudflared
if ($existing) {
    Write-Host "[OK] cloudflared found: $existing" -ForegroundColor Green
    & $existing --version
    exit 0
}

Write-Host "[!] cloudflared is not installed in '$ProjectRoot' or on PATH." -ForegroundColor Yellow

if (-not $Install) {
    Write-Host ""
    Write-Host "To install cloudflared automatically into the project root, run:" -ForegroundColor Cyan
    Write-Host "  .\scripts\check_cloudflared.ps1 -Install"
    Write-Host ""
    Write-Host "Or download manually from:"
    Write-Host "  https://developers.cloudflare.com/cloudflare-one/connections/connect-networks/downloads/"
    exit 1
}

$DownloadUrl = "https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-windows-amd64.exe"
Write-Host "Downloading cloudflared from Cloudflare official GitHub releases..." -ForegroundColor Cyan
Invoke-WebRequest -Uri $DownloadUrl -OutFile $LocalBinary -UseBasicParsing

if (-not (Test-Path $LocalBinary)) {
    Write-Error "Download failed: $LocalBinary was not created."
    exit 1
}

Write-Host "[OK] Installed cloudflared to: $LocalBinary" -ForegroundColor Green
& $LocalBinary --version

