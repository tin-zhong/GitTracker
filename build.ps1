$ErrorActionPreference = "Stop"
$env:PYTHONUTF8 = "1"

$root = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $root

if (-not (Test-Path ".venv")) {
    python -m venv .venv
}
& ".\.venv\Scripts\python.exe" -m pip install --quiet --upgrade pip
& ".\.venv\Scripts\pip.exe" install --quiet -r requirements.txt
& ".\.venv\Scripts\python.exe" make_icon.py
if ($LASTEXITCODE -ne 0) { Write-Host "ICON FAILED"; exit 1 }
& ".\.venv\Scripts\python.exe" -c "import main, graph, config, git_runner, dialogs, widgets; print('IMPORTS OK')"
& ".\.venv\Scripts\python.exe" -c "import graph; assert graph.selftest(); print('GRAPH SELFTEST OK')"
if (Test-Path "dist") { Remove-Item -Recurse -Force "dist" }
if (Test-Path "build") { Remove-Item -Recurse -Force "build" }
& ".\.venv\Scripts\pyinstaller.exe" --noconfirm --onefile --windowed --name GitTracker --icon assets\icon.ico main.py
if ($LASTEXITCODE -ne 0) { Write-Host "PYINSTALLER FAILED"; exit 1 }

if (Test-Path "dist\GitTracker.exe") {
    Write-Host "BUILD OK: $root\dist\GitTracker.exe"
} else {
    Write-Host "BUILD FAILED"
    exit 1
}
