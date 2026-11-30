$ErrorActionPreference = 'Stop'
$ProjectRoot = Split-Path -Parent $PSScriptRoot
Set-Location $ProjectRoot
if (!(Test-Path '.venv/Scripts/python.exe')) {
    py -3.12 -m venv .venv
    if ($LASTEXITCODE -ne 0) { throw 'Instala Python 3.12 x64 o crea el venv manualmente.' }
}
& ./.venv/Scripts/python.exe -m pip install -r requirements.txt
if ($LASTEXITCODE -ne 0) { throw 'Error instalando dependencias.' }
if (!(Test-Path '.env')) {
    $Key = & ./.venv/Scripts/python.exe -c "import secrets; print(secrets.token_urlsafe(64))"
    if ($LASTEXITCODE -ne 0) { throw 'No se pudo crear la clave.' }
    $Template = [IO.File]::ReadAllText((Join-Path $ProjectRoot '.env.example'))
    [IO.File]::WriteAllText((Join-Path $ProjectRoot '.env'), $Template.Replace('DJANGO_SECRET_KEY=', "DJANGO_SECRET_KEY=$Key"))
}
Write-Host 'Dependencias y .env preparados. Revisa .env; realiza copia de la base activa antes de migrate.'
Write-Host 'No se han iniciado servicios, enviado correos ni migrado la base de datos.'
