param(
    [string[]]$Models = @('nano', 'small', 'medium'),
    [switch]$FinalTest,
    [string]$Champion = 'small'
)
$ErrorActionPreference = 'Stop'
$Root = Split-Path -Parent $PSScriptRoot
Set-Location -LiteralPath $Root
$Python = Join-Path $Root '.venv2\Scripts\python.exe'
if (-not (Test-Path $Python)) { throw '.venv2 is missing.' }
$env:PYTHONUNBUFFERED = '1'
$EvalRoot = Join-Path $Root 'results\evaluation'
New-Item -ItemType Directory -Force -Path $EvalRoot | Out-Null

if (-not $FinalTest) {
    foreach ($Model in $Models) {
        $Name = "yolov11$($Model.Substring(0,1))_baseline"
        $Checkpoint = Join-Path $Root ('artifacts\checkpoints\' + $Name + '_best.pt')
        if (-not (Test-Path $Checkpoint)) { throw "Missing checkpoint: $Checkpoint" }
        $Out = Join-Path $EvalRoot $Name
        Write-Host "Calibrating $Name on validation only ..."
        & $Python -m src.evaluation.evaluate --model $Checkpoint --name $Name --split val --imgsz 256 --calibrate --out $Out
        if ($LASTEXITCODE -ne 0) { throw "Calibration failed for $Name" }
        $Cal = Get-Content (Join-Path $Out ($Name + '_calibration.json')) | ConvertFrom-Json
        Write-Host "Evaluating $Name on validation at confidence $($Cal.threshold) ..."
        & $Python -m src.evaluation.evaluate --model $Checkpoint --name $Name --split val --imgsz 256 --conf $Cal.threshold --out $Out
        if ($LASTEXITCODE -ne 0) { throw "Validation evaluation failed for $Name" }
    }
} else {
    $Name = "yolov11$($Champion.Substring(0,1))_baseline"
    $Checkpoint = Join-Path $Root ('artifacts\checkpoints\' + $Name + '_best.pt')
    $Out = Join-Path $EvalRoot $Name
    $Cal = Get-Content (Join-Path $Out ($Name + '_calibration.json')) | ConvertFrom-Json
    Write-Host "FINAL untouched test evaluation for $Name at confidence $($Cal.threshold) ..."
    & $Python -m src.evaluation.evaluate --model $Checkpoint --name $Name --split test --imgsz 256 --conf $Cal.threshold --out $Out
    if ($LASTEXITCODE -ne 0) { throw "Test evaluation failed for $Name" }
    & $Python -m src.evaluation.error_analysis --metrics (Join-Path $Out ($Name + '_test_metrics.json'))
}
Write-Host 'Evaluation stage complete.'
