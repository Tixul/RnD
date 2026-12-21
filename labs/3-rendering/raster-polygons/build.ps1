$ErrorActionPreference='Stop'
Push-Location $PSScriptRoot
New-Item -ItemType Directory -Force build,bin | Out-Null
try {
    if(-not $env:THOME) { $env:THOME='C:\t900' }
    $py=if($env:PYTHON) { $env:PYTHON } else { (Get-Command python.exe).Source }
    & $py convert.py
    if($LASTEXITCODE -ne 0) { throw 'Generation failed' }
    foreach($sourceFile in (Get-ChildItem src -File)) {
        $sourceText=[IO.File]::ReadAllText($sourceFile.FullName)
        [IO.File]::WriteAllText($sourceFile.FullName,($sourceText -replace "`r?`n","`r`n"),[Text.Encoding]::ASCII)
    }
    & "$env:THOME/BIN/make.exe" "PYTHON=$($py.Replace('\','/'))"
    if($LASTEXITCODE -ne 0) { throw 'Build failed' }
} finally { Pop-Location }
