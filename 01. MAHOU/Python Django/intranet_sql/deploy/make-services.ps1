param([Parameter(Mandatory=$true)][string]$WinSW)
$ErrorActionPreference = 'Stop'
$ProjectRoot = Split-Path -Parent $PSScriptRoot
$Python = Join-Path $ProjectRoot '.venv/Scripts/python.exe'
if (!(Test-Path $Python)) { throw 'Ejecuta setup.ps1 primero.' }
$Wrapper = (Resolve-Path $WinSW).Path
$ServiceRoot = Join-Path $ProjectRoot 'services'
New-Item -ItemType Directory -Path $ServiceRoot -Force | Out-Null
$Definitions = @{
    'web' = '-u run_web.py'
    'scheduler' = '-u manage.py run_reports scheduler'
    'worker' = '-u manage.py run_reports worker'
    'mail' = '-u manage.py run_reports mail'
}
foreach ($Role in $Definitions.Keys) {
    $Base = Join-Path $ServiceRoot "intranet-$Role"
    Copy-Item $Wrapper "$Base.exe" -Force
    $PythonXml = [Security.SecurityElement]::Escape($Python)
    $RootXml = [Security.SecurityElement]::Escape($ProjectRoot)
    $LogDir = Join-Path $ServiceRoot 'logs'
    New-Item -ItemType Directory -Path $LogDir -Force | Out-Null
    $LogXml = [Security.SecurityElement]::Escape($LogDir)
    $Xml = @"
<service>
  <id>IntranetSQL-$Role</id>
  <name>Intranet SQL - $Role</name>
  <description>Intranet SQL: $Role</description>
  <executable>$PythonXml</executable>
  <arguments>$($Definitions[$Role])</arguments>
  <workingdirectory>$RootXml</workingdirectory>
  <startmode>Automatic</startmode>
  <onfailure action="restart" delay="15 sec" />
  <stoptimeout>30 sec</stoptimeout>
  <logpath>$LogXml</logpath>
  <log mode="roll-by-size"><sizeThreshold>10240</sizeThreshold><keepFiles>5</keepFiles></log>
</service>
"@
    [IO.File]::WriteAllText("$Base.xml", $Xml)
}
Write-Host 'Generadas cuatro definiciones. No se han instalado ni arrancado servicios.'
Write-Host 'Instala cada EXE con install desde consola elevada; configura su cuenta en services.msc ANTES de iniciarlo.'
