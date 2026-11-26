# Baixa el codi nou de l'amfitrió, passa les proves i n'envia la sortida a
# l'amfitrió (build/vm-windows/proves.txt). No construeix l'executable.
#
#   powershell -ExecutionPolicy Bypass -File proves.ps1 [-NoBaixis] [-Amfitrio http://...] [proves.test_ui ...]

# Sense PositionalBinding, el primer nom de prova aniria a -Amfitrio.
[CmdletBinding(PositionalBinding = $false)]
param(
    [switch]$NoBaixis,
    [string]$Amfitrio = "http://192.168.122.1:8765",
    [Parameter(ValueFromRemainingArguments)][string[]]$Quines
)
$ErrorActionPreference = "Stop"
$desti = Join-Path $env:USERPROFILE "noto"

if (-not $NoBaixis) {
    $prepara = Join-Path $PSScriptRoot "prepara.ps1"
    Invoke-WebRequest "$Amfitrio/prepara.ps1" -OutFile $prepara -UseBasicParsing
    & powershell -ExecutionPolicy Bypass -File $prepara -NomesCodi -Amfitrio $Amfitrio
    if ($LASTEXITCODE -ne 0) { throw "prepara.ps1 ha fallat" }
}
Set-Location $desti
$py = ".venv-windows\Scripts\python.exe"
if (-not (Test-Path $py)) { py -3 -m venv .venv-windows }
& $py -m pip install -q -e ".[gui]"

Write-Host "== Proves (la sortida va a un fitxer: tarden un parell de minuts)"
$sortida = Join-Path $env:TEMP "proves-noto.txt"
$env:PYTHONIOENCODING = "utf-8"
# cmd desa els bytes tal com surten (UTF-8); la redirecció de PowerShell 5.1 els espatlla.
if ($Quines) { $ordre = "-m unittest -v " + ($Quines -join " ") }
else { $ordre = "-m unittest discover -v -s proves -t ." }
cmd /c "$py $ordre > `"$sortida`" 2>&1"
Get-Content $sortida -Tail 3 -Encoding UTF8
Invoke-WebRequest "$Amfitrio/proves.txt" -Method Put -InFile $sortida -UseBasicParsing | Out-Null
Write-Host "Sortida enviada a l'amfitrio."
