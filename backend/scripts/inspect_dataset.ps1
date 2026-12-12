param(
    [switch]$BuildProcessed
)
$ErrorActionPreference = 'Stop'
$Root = Split-Path -Parent $PSScriptRoot
Set-Location -LiteralPath $Root
$Python = Join-Path $Root '.venv2\Scripts\python.exe'
if (-not (Test-Path $Python)) { throw '.venv2 is missing; run scripts/setup_environment.ps1 first.' }
Write-Host 'Auditing the read-only NEU dataset collection...'
& $Python -m src.data.dataset_inspector
if ($LASTEXITCODE -ne 0) { throw 'Dataset audit failed.' }
if ($BuildProcessed) {
    Write-Host 'Building the leakage-safe processed dataset...'
    & $Python -m src.data.dataset_converter
    if ($LASTEXITCODE -ne 0) { throw 'Processed dataset build failed.' }
}
Write-Host 'Audit artifacts: results/dataset_analysis and data/dataset_analysis'
