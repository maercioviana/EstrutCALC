# Gera dist\EstrutCALC\EstrutCALC.exe (PyInstaller, modo pasta, sem console) e roda o autoteste do pacote
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot
& .\.venv\Scripts\python.exe -m PyInstaller --noconfirm --clean --windowed --name EstrutCALC `
    --collect-submodules estrutcalc --collect-all ifcopenshell --collect-all ezdxf --hidden-import matplotlib.backends.backend_pdf estrutcalc\ui\app.py
$saida = Join-Path $env:TEMP "estrutcalc-autoteste.txt"
if (Test-Path $saida) { Remove-Item $saida }
$p = Start-Process -FilePath .\dist\EstrutCALC\EstrutCALC.exe -ArgumentList "--autoteste", $saida -Wait -PassThru
Write-Host ("Autoteste do pacote (código {0}): {1}" -f $p.ExitCode, (Get-Content $saida -ErrorAction SilentlyContinue))
if ($p.ExitCode -ne 0) { exit 1 }
