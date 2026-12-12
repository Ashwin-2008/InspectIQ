$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot
$env:YOLO_CONFIG_DIR = Join-Path $PSScriptRoot ".ultralytics_cfg"
if (-not (Test-Path $env:YOLO_CONFIG_DIR)) { New-Item -ItemType Directory -Path $env:YOLO_CONFIG_DIR | Out-Null }
$python = Join-Path $PSScriptRoot ".venv\Scripts\python.exe"
if (-not (Test-Path $python)) { $python = Join-Path (Split-Path $PSScriptRoot) ".venv2\Scripts\python.exe" }
& $python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
