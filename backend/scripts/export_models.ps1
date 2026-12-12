param(
    [string]$Model = 'small',
    [string]$Checkpoint = '',
    [string]$Name = '',
    [int]$Reps = 50
)
$ErrorActionPreference = 'Stop'
$Root = Split-Path -Parent $PSScriptRoot
Set-Location -LiteralPath $Root
$Python = Join-Path $Root '.venv2\Scripts\python.exe'
if (-not (Test-Path $Python)) { throw '.venv2 is missing.' }
if ([string]::IsNullOrWhiteSpace($Name)) {
    $Name = "yolov11$($Model.Substring(0,1))_baseline"
}
if ([string]::IsNullOrWhiteSpace($Checkpoint)) {
    $Checkpoint = Join-Path $Root ('artifacts\checkpoints\' + $Name + '_best.pt')
}
if (-not (Test-Path $Checkpoint)) { throw "Missing checkpoint: $Checkpoint" }
$env:PYTHONUNBUFFERED = '1'
$Onnx = Join-Path $Root ('artifacts\models\' + $Name + '.onnx')
& $Python -m src.optimization.export_onnx --model $Checkpoint --name $Name
if ($LASTEXITCODE -ne 0) { throw 'ONNX export/validation failed.' }
& $Python -m src.evaluation.latency_benchmark --name $Name --torch $Checkpoint --onnx $Onnx --reps $Reps
if ($LASTEXITCODE -ne 0) { throw 'Latency benchmark failed.' }
Write-Host "ONNX artifact: $Onnx"
