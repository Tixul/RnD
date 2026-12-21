$ErrorActionPreference='Stop'
Push-Location $PSScriptRoot
try {
    if(-not $env:THOME) { $env:THOME='C:\t900' }
    $pythonPath=if($env:PYTHON) { $env:PYTHON } else { (Get-Command python.exe).Source }
    $py=if($env:PYTHON) { $env:PYTHON } else { (Get-Command python.exe).Source }
    & $py -B convert.py
    if($LASTEXITCODE -ne 0) { throw 'convert failed' }
    & $py -B pcm_spectre.py
    if($LASTEXITCODE -ne 0) { throw 'pcm failed' }
    & $py -B son_spectre.py
    if($LASTEXITCODE -ne 0) { throw 'son failed' }
    Copy-Item ..\..\common\son.inc src\son.inc -Force
    foreach($sourceFile in (Get-ChildItem src -File)) {
        $sourceText=[IO.File]::ReadAllText($sourceFile.FullName)
        [IO.File]::WriteAllText($sourceFile.FullName,($sourceText -replace "`r?`n","`r`n"),[Text.Encoding]::ASCII)
    }
    New-Item -ItemType Directory -Force bin | Out-Null
    & "$env:THOME/BIN/make.exe" "PYTHON=$($pythonPath.Replace('\','/'))"
    if($LASTEXITCODE -ne 0) { throw 'Build failed' }
} finally { Pop-Location }
