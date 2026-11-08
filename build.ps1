# Gera dist\EstrutCALC\EstrutCALC.exe (PyInstaller, modo pasta, sem console)
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot
& .\.venv\Scripts\python.exe -m PyInstaller --noconfirm --clean --windowed --name EstrutCALC `
    --collect-submodules estrutcalc estrutcalc\ui\app.py
