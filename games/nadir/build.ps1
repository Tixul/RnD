$ErrorActionPreference='Stop'
Push-Location $PSScriptRoot
try {
    if(-not $env:THOME) { $env:THOME='C:\t900' }
    $pythonPath=if($env:PYTHON) { $env:PYTHON } else { (Get-Command python.exe).Source }
    & $pythonPath fabriquer.py
    if($LASTEXITCODE -ne 0) { throw 'Build failed' }
    New-Item -ItemType Directory -Force bin | Out-Null
    Move-Item -Force NADIR.ngc bin/nadir.ngc
} finally { Pop-Location }
