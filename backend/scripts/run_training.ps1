param(
    [ValidateSet('baseline', 'optimize')]
    [string]$Stage = 'baseline',
    [string[]]$Models = @('nano', 'small', 'medium'),
    [int]$Epochs = 0,
    [string]$Champion = 'small'
)
$ErrorActionPreference = 'Stop'
$Root = Split-Path -Parent $PSScriptRoot
Set-Location -LiteralPath $Root
$Python = Join-Path $Root '.venv2\Scripts\python.exe'
if (-not (Test-Path $Python)) { throw '.venv2 is missing; run scripts/setup_environment.ps1 first.' }
$env:PYTHONUNBUFFERED = '1'
$LogDir = Join-Path $Root 'results\training_logs'
New-Item -ItemType Directory -Force -Path $LogDir | Out-Null
$EpochArgs = @()
if ($Epochs -gt 0) { $EpochArgs = @('--epochs', $Epochs) }

if ($Stage -eq 'baseline') {
    foreach ($Model in $Models) {
        $Name = "yolov11$($Model.Substring(0,1))_baseline"
        Write-Host "Training $Model baseline as $Name ..."
        & $Python -m src.training.train --model $Model --name $Name @EpochArgs 2>&1 |
            Tee-Object -FilePath (Join-Path $LogDir "$Name.log")
        if ($LASTEXITCODE -ne 0) { throw "Training failed for $Name" }
    }
} else {
    $Baseline = "yolov11$($Champion.Substring(0,1))_baseline"
    foreach ($Profile in @('opt_320', 'opt_no_mosaic')) {
        Write-Host "Running $Profile on $Champion champion (validation-only comparison)..."
        & $Python -m src.training.hyperparameter_optimizer --model $Champion --profile $Profile --baseline $Baseline 2>&1 |
            Tee-Object -FilePath (Join-Path $LogDir "$Profile.log")
        if ($LASTEXITCODE -ne 0) { throw "Optimization failed for $Profile" }
    }
}
Write-Host 'Training stage complete.'
