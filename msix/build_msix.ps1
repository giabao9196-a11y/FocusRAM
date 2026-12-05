<#
.SYNOPSIS
    Build FocusRAM standalone binary and package it as an MSIX for Microsoft Store.
.DESCRIPTION
    Prerequisites:
      1. Python venv with requirements.txt installed (including pyinstaller & Pillow)
      2. Windows 10/11 SDK (provides MakeAppx.exe and SignTool.exe)
#>

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
$VenvPython = Join-Path $Root ".venv\Scripts\python.exe"
$PyInstaller = Join-Path $Root ".venv\Scripts\pyinstaller.exe"
$StageDir = Join-Path $Root "build\msix_stage"
$OutputMsix = Join-Path $Root "dist\FocusRAM_1.0.0.0_x64.msix"

Write-Host "[1/4] Generating Microsoft Store PNG & ICO assets..." -ForegroundColor Cyan
& $VenvPython (Join-Path $Root "msix\generate_assets.py")

Write-Host "[2/4] Building FocusRAM.exe with PyInstaller..." -ForegroundColor Cyan
Push-Location $Root
try {
    & $PyInstaller --clean --noconfirm FocusRAM.spec
} finally {
    Pop-Location
}

Write-Host "[3/4] Staging MSIX package layout..." -ForegroundColor Cyan
if (Test-Path $StageDir) { Remove-Item -Recurse -Force $StageDir }
New-Item -ItemType Directory -Force -Path $StageDir | Out-Null
Copy-Item -Path (Join-Path $Root "msix\AppxManifest.xml") -Destination $StageDir
Copy-Item -Recurse -Path (Join-Path $Root "msix\Assets") -Destination (Join-Path $StageDir "Assets")
Copy-Item -Recurse -Path (Join-Path $Root "dist\FocusRAM") -Destination (Join-Path $StageDir "FocusRAM")

Write-Host "[4/4] Packing MSIX with MakeAppx.exe..." -ForegroundColor Cyan
$MakeAppx = Get-ChildItem "C:\Program Files (x86)\Windows Kits\10\bin\*\x64\makeappx.exe" -ErrorAction SilentlyContinue |
    Sort-Object FullName -Descending | Select-Object -First 1

if (-not $MakeAppx) {
    $MakeAppx = Get-ChildItem "$env:LOCALAPPDATA\electron-builder\Cache\winCodeSign*\*\windows-10\x64\makeappx.exe" -ErrorAction SilentlyContinue |
        Sort-Object FullName -Descending | Select-Object -First 1
}

if (-not $MakeAppx) {
    Write-Warning "MakeAppx.exe not found! Install Windows 10/11 SDK to build the final .msix file."
    Write-Host "Staged folder is ready at: $StageDir" -ForegroundColor Yellow
    exit 0
}

& $MakeAppx.FullName pack /d $StageDir /p $OutputMsix /o
Write-Host "SUCCESS! MSIX package created at: $OutputMsix" -ForegroundColor Green
Write-Host "Note: For Microsoft Store upload, Microsoft signs the package automatically. For local sideloading, sign with a self-signed cert using SignTool.exe." -ForegroundColor Gray
