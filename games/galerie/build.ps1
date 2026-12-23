$ErrorActionPreference='Stop'
Push-Location $PSScriptRoot
try {
    New-Item -ItemType Directory -Force bin,build | Out-Null
    if(-not $env:THOME) { $env:THOME='C:\t900' }
    $pythonPath=if($env:PYTHON) { $env:PYTHON } else { (Get-Command python.exe).Source }
    foreach($s in 'convert.py','son_galerie.py','z80_galerie.py') {
        & $pythonPath -B $s
        if($LASTEXITCODE -ne 0) { throw "$s failed" }
    }
    Copy-Item ..\..\common\son.inc src\son.inc -Force
    foreach($sourceFile in (Get-ChildItem src -File)) {
        $sourceText=[IO.File]::ReadAllText($sourceFile.FullName)
        [IO.File]::WriteAllText($sourceFile.FullName,($sourceText -replace "`r?`n","`r`n"),[Text.Encoding]::ASCII)
    }
    & "$env:THOME/BIN/make.exe" "PYTHON=$($pythonPath.Replace('\','/'))"
    if($LASTEXITCODE -ne 0) { throw 'Build failed' }
    & $pythonPath -B tools\check_ram.py main.map
    if($LASTEXITCODE -ne 0) { throw 'Invalid RAM map' }
} finally { Pop-Location }
