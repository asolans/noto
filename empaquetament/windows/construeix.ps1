# Construeix Noto per a Windows: executable amb PyInstaller i, si hi ha Inno
# Setup, l'instal·lador. S'executa des de l'arrel del projecte:
#
#   powershell -ExecutionPolicy Bypass -File empaquetament\windows\construeix.ps1
#
# Necessita Python 3.11 o posterior (python.org o el llançador `py`).
# Inno Setup 6 és opcional: https://jrsoftware.org/isinfo.php

$ErrorActionPreference = "Stop"
Set-Location (Join-Path $PSScriptRoot "..\..")

Write-Host "== Entorn virtual"
if (-not (Test-Path .venv-windows)) { py -3 -m venv .venv-windows }
$py = ".venv-windows\Scripts\python.exe"
& $py -m pip install --upgrade pip
& $py -m pip install -e ".[gui]" "pyinstaller==6.22.3"

Write-Host "== Proves"
& $py -m unittest discover -s proves -t .
if ($LASTEXITCODE -ne 0) { throw "Les proves han fallat" }

Write-Host "== Icona i executable"
& $py empaquetament\pyinstaller\icona.py build\icona
& $py -m PyInstaller --noconfirm --distpath dist --workpath build\pyinstaller empaquetament\pyinstaller\noto.spec
if ($LASTEXITCODE -ne 0) { throw "PyInstaller ha fallat" }

Write-Host "== Prova d'arrencada"
$p = Start-Process -FilePath "dist\noto\noto.exe" -ArgumentList "--prova-arrencada" -Wait -PassThru
if ($p.ExitCode -ne 0) { throw "L'executable no arrenca (codi $($p.ExitCode))" }
Write-Host "Arrencada correcta"

$iscc = @(
    "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe",
    "$env:ProgramFiles\Inno Setup 6\ISCC.exe",
    "$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe"
) | Where-Object { Test-Path $_ } | Select-Object -First 1
if ($iscc) {
    Write-Host "== Instal·lador"
    & $iscc empaquetament\windows\noto.iss
    if ($LASTEXITCODE -ne 0) { throw "Inno Setup ha fallat" }
    Write-Host "Fet: dist\instal-lador\"
} else {
    Write-Host "No hi ha Inno Setup: només s'ha fet dist\noto\noto.exe"
}
