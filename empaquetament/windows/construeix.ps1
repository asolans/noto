# Construeix Noto per a Windows: executable amb PyInstaller i, si hi ha Inno
# Setup, l'instal·lador. S'executa des de l'arrel del projecte:
#
#   powershell -ExecutionPolicy Bypass -File empaquetament\windows\construeix.ps1
#
# Necessita Python 3.11 o posterior (python.org o el llançador `py`).
# Inno Setup 6 és opcional: https://jrsoftware.org/isinfo.php
# Hunspell (el corrector) es baixa de MSYS2 la primera vegada (hunspell.py).
# pandoc (per compilar a .docx, .odt, .epub…) es baixa de GitHub la primera
# vegada, es comprova i va dins del paquet, a dist\noto\pandoc\. Typst (el motor
# de PDF de pandoc) igual, a dist\noto\typst\.

$ErrorActionPreference = "Stop"
# La mateixa versió que el Flatpak (empaquetament/flatpak/io.github.asolans.Noto.yml). Per
# canviar-la cal canviar també el SHA-256, que GitHub publica a la pàgina de la versió.
$PandocVersio = "3.13"
$PandocSha256 = "23e1f2e978a3df80db8bf65c9c59534f41a23140480cfb4f783a882ab7dc6a4e"
$TypstVersio = "0.15.1"
$TypstSha256 = "19ce3551153c2fe7ee9fa2f95208310c8f4d3209fedb699e0333faf8913f6736"
Set-Location (Join-Path $PSScriptRoot "..\..")

Write-Host "== Entorn virtual"
if (-not (Test-Path .venv-windows)) { py -3 -m venv .venv-windows }
$py = ".venv-windows\Scripts\python.exe"
& $py -m pip install --upgrade pip
& $py -m pip install -e ".[gui]" "pyinstaller==6.22.3" zstandard

Write-Host "== Hunspell (corrector)"
# Les DLL de MSYS2 (empaquetament\windows\hunspell.py): a build\hunspell per a les
# proves i, més avall, dins del paquet.
& $py empaquetament\windows\hunspell.py build\hunspell
if ($LASTEXITCODE -ne 0) { throw "No s'ha pogut preparar Hunspell" }
$env:NOTO_HUNSPELL = (Resolve-Path build\hunspell\libhunspell-1.7-0.dll).Path

Write-Host "== Proves"
& $py -m unittest discover -s proves -t .
if ($LASTEXITCODE -ne 0) { throw "Les proves han fallat" }

Write-Host "== Icona i executable"
& $py empaquetament\pyinstaller\icona.py build\icona
& $py -m PyInstaller --noconfirm --distpath dist --workpath build\pyinstaller empaquetament\pyinstaller\noto.spec
if ($LASTEXITCODE -ne 0) { throw "PyInstaller ha fallat" }

# Hunspell va al costat de les biblioteques de Python (_internal), on el busca el corrector.
& $py empaquetament\windows\hunspell.py dist\noto\_internal
if ($LASTEXITCODE -ne 0) { throw "No s'ha pogut posar Hunspell al paquet" }

Write-Host "== pandoc $PandocVersio"
$zipPandoc = "build\pandoc-$PandocVersio-windows-x86_64.zip"
if (-not (Test-Path $zipPandoc)) {
    New-Item -ItemType Directory -Force build | Out-Null
    Invoke-WebRequest "https://github.com/jgm/pandoc/releases/download/$PandocVersio/pandoc-$PandocVersio-windows-x86_64.zip" -OutFile $zipPandoc -UseBasicParsing
}
if ((Get-FileHash $zipPandoc -Algorithm SHA256).Hash -ne $PandocSha256) {
    Remove-Item $zipPandoc
    throw "El zip de pandoc no és el que s'esperava (SHA-256)"
}
$tmpPandoc = "build\pandoc-zip"
if (Test-Path $tmpPandoc) { Remove-Item -Recurse -Force $tmpPandoc }
Expand-Archive $zipPandoc -DestinationPath $tmpPandoc -Force
$exe = Get-ChildItem $tmpPandoc -Recurse -Filter pandoc.exe | Select-Object -First 1
if (-not $exe) { throw "El zip de pandoc no porta pandoc.exe" }
New-Item -ItemType Directory -Force dist\noto\pandoc | Out-Null
# pandoc és GPL-2.0-or-later: el text de la llicència va amb el binari.
Copy-Item $exe.FullName dist\noto\pandoc\
Get-ChildItem $exe.DirectoryName -File | Where-Object { $_.Name -match "^(COPYING|COPYRIGHT)" } |
    Copy-Item -Destination dist\noto\pandoc\
# Tota la sortida, i després la primera línia: amb `| Select-Object -First 1` la canonada es
# tanca mentre pandoc encara escriu, i pandoc acaba amb error encara que funcioni.
$versioPandoc = & dist\noto\pandoc\pandoc.exe --version
if ($LASTEXITCODE -ne 0) { throw "pandoc no funciona" }
$versioPandoc | Select-Object -First 1

Write-Host "== Typst $TypstVersio"
$zipTypst = "build\typst-$TypstVersio-x86_64-pc-windows-msvc.zip"
if (-not (Test-Path $zipTypst)) {
    New-Item -ItemType Directory -Force build | Out-Null
    Invoke-WebRequest "https://github.com/typst/typst/releases/download/v$TypstVersio/typst-x86_64-pc-windows-msvc.zip" -OutFile $zipTypst -UseBasicParsing
}
if ((Get-FileHash $zipTypst -Algorithm SHA256).Hash -ne $TypstSha256) {
    Remove-Item $zipTypst
    throw "El zip de Typst no és el que s'esperava (SHA-256)"
}
$tmpTypst = "build\typst-zip"
if (Test-Path $tmpTypst) { Remove-Item -Recurse -Force $tmpTypst }
Expand-Archive $zipTypst -DestinationPath $tmpTypst -Force
$exe = Get-ChildItem $tmpTypst -Recurse -Filter typst.exe | Select-Object -First 1
if (-not $exe) { throw "El zip de Typst no porta typst.exe" }
New-Item -ItemType Directory -Force dist\noto\typst | Out-Null
# Typst és Apache-2.0: la llicència i l'avís van amb el binari.
Copy-Item $exe.FullName dist\noto\typst\
Get-ChildItem $exe.DirectoryName -File | Where-Object { $_.Name -match "^(LICENSE|NOTICE)" } |
    Copy-Item -Destination dist\noto\typst\
$versioTypst = & dist\noto\typst\typst.exe --version
if ($LASTEXITCODE -ne 0) { throw "Typst no funciona" }
$versioTypst | Select-Object -First 1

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
