param(
    [string]$PythonVersion = '3.11'
)
$ErrorActionPreference = 'Stop'
$Root = Split-Path -Parent $PSScriptRoot
Set-Location -LiteralPath $Root
$VenvPython = Join-Path $Root '.venv2\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $VenvPython)) {
    Write-Host 'Creating .venv2 with Python' $PythonVersion
    & py -$PythonVersion -m venv .venv2
    if ($LASTEXITCODE -ne 0) { throw 'Failed to create virtual environment.' }
}
& $VenvPython -m pip install --upgrade 'pip==24.3.1' 'setuptools==75.6.0' 'wheel==0.45.1'
if ($LASTEXITCODE -ne 0) { throw 'pip bootstrap failed.' }

$WheelDir = Join-Path $Root 'wheels'
New-Item -ItemType Directory -Force -Path $WheelDir | Out-Null
$TorchWheel = Join-Path $WheelDir 'torch-2.5.1+cpu-cp311-cp311-win_amd64.whl'
$VisionWheel = Join-Path $WheelDir 'torchvision-0.20.1+cpu-cp311-cp311-win_amd64.whl'
if (-not (Test-Path -LiteralPath $TorchWheel)) {
    Write-Host 'Downloading CPU PyTorch 2.5.1 wheel...'
    & $VenvPython -m pip download 'https://download.pytorch.org/whl/cpu/torch-2.5.1%2Bcpu-cp311-cp311-win_amd64.whl' --no-deps -d $WheelDir --timeout 120
    if ($LASTEXITCODE -ne 0) { throw 'PyTorch wheel download failed.' }
}
if (-not (Test-Path -LiteralPath $VisionWheel)) {
    Write-Host 'Downloading torchvision 0.20.1 CPU wheel...'
    & $VenvPython -m pip download 'https://download.pytorch.org/whl/cpu/torchvision-0.20.1%2Bcpu-cp311-cp311-win_amd64.whl' --no-deps -d $WheelDir --timeout 120
    if ($LASTEXITCODE -ne 0) { throw 'torchvision wheel download failed.' }
}
& $VenvPython -m pip install $TorchWheel $VisionWheel
if ($LASTEXITCODE -ne 0) { throw 'PyTorch installation failed.' }
Write-Host 'Installing InspectIQ dependencies...'
& $VenvPython -m pip install -r requirements.txt
if ($LASTEXITCODE -ne 0) { throw 'Dependency installation failed.' }
& $VenvPython -c "import torch, ultralytics, onnxruntime; print('torch', torch.__version__); print('ultralytics', ultralytics.__version__); print('onnxruntime', onnxruntime.__version__); print('cuda', torch.cuda.is_available())"
Write-Host 'Environment ready:' $VenvPython

