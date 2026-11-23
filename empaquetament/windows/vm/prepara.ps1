# Prepara la màquina virtual Windows per provar Noto: instal·la Python (i, si
# es demana, Inno Setup), es baixa el codi de l'amfitrió i el construeix amb
# empaquetament\windows\construeix.ps1 (amb -AmbInstallador, també l'instal·lador, que
# s'envia a l'amfitrió). A l'amfitrió ha d'estar en marxa
# empaquetament/windows/vm/serveix.py (vegeu 02 - Empaquetament.md).
#
#   powershell -ExecutionPolicy Bypass -File prepara.ps1 [-AmbInstallador] [-NomesCodi] [-Amfitrio http://...]

param(
    [switch]$AmbInstallador,
    [switch]$NomesCodi,
    [string]$Amfitrio = "http://192.168.122.1:8765"
)
$ErrorActionPreference = "Stop"
$desti = Join-Path $env:USERPROFILE "noto"

function Refresca-Path {
    $env:Path = [Environment]::GetEnvironmentVariable("Path", "Machine") + ";" +
                [Environment]::GetEnvironmentVariable("Path", "User")
}

Write-Host "== Python"
Refresca-Path
if (-not (Get-Command py -ErrorAction SilentlyContinue)) {
    winget install -e --id Python.Python.3.13 --scope user
    Refresca-Path
    if (-not (Get-Command py -ErrorAction SilentlyContinue)) {
        throw "No trobo el llançador py. Tanca i torna a obrir PowerShell i torna-ho a provar."
    }
}
py -3 --version

if ($AmbInstallador) {
    Write-Host "== Inno Setup"
    $iscc = @(
        "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe",
        "$env:ProgramFiles\Inno Setup 6\ISCC.exe",
        "$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe"
    ) | Where-Object { Test-Path $_ } | Select-Object -First 1
    if (-not $iscc) { winget install -e --id JRSoftware.InnoSetup --scope user }
}

Write-Host "== Codi de Noto"
$zip = Join-Path $env:TEMP "noto.zip"
Invoke-WebRequest "$Amfitrio/noto.zip" -OutFile $zip -UseBasicParsing
# Es conserven l'entorn virtual (.venv-windows) i build\ (pandoc baixat), perquè no
# calgui tornar a baixar PySide6 ni pandoc.
if (Test-Path $desti) {
    Get-ChildItem $desti -Force | Where-Object { $_.Name -notin ".venv-windows", "build" } |
        Remove-Item -Recurse -Force
}
Expand-Archive $zip -DestinationPath $env:USERPROFILE -Force
Write-Host "Codi a $desti"

if (-not $NomesCodi) {
    & powershell -ExecutionPolicy Bypass -File (Join-Path $desti "empaquetament\windows\construeix.ps1")
    if ($LASTEXITCODE -ne 0) { throw "construeix.ps1 ha fallat" }
    # L'instal·lador va a l'amfitrió (build/vm-windows/), per adjuntar-lo a la versió.
    $installador = Get-ChildItem (Join-Path $desti "dist\instal-lador") -Filter *.exe -ErrorAction SilentlyContinue |
        Sort-Object LastWriteTime | Select-Object -Last 1
    if ($AmbInstallador -and $installador) {
        Write-Host "== Envia $($installador.Name) a l'amfitrio"
        Invoke-WebRequest "$Amfitrio/$($installador.Name)" -Method Put -InFile $installador.FullName -UseBasicParsing | Out-Null
        Write-Host "Enviat."
    }
}
