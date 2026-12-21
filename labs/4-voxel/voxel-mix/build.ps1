$ErrorActionPreference='Stop'
Push-Location $PSScriptRoot
New-Item -ItemType Directory -Force build,bin | Out-Null
try {
    if(-not $env:THOME) { $env:THOME='C:\t900' }
    $pythonPath=if($env:PYTHON) { $env:PYTHON } else { (Get-Command python.exe).Source }
    & $pythonPath tools/make_data.py
    if($LASTEXITCODE -ne 0) { throw 'Font generation failed' }
    & $pythonPath mix.py
    if($LASTEXITCODE -ne 0) { throw 'Mix failed' }
    & $pythonPath son_chasse.py
    if($LASTEXITCODE -ne 0) { throw 'Sound failed' }
    & $pythonPath tools/gen_vox.py
    if($LASTEXITCODE -ne 0) { throw 'gen_m7 failed' }
    foreach($sourceFile in (Get-ChildItem src -File)) {
        $sourceText=[IO.File]::ReadAllText($sourceFile.FullName)
        [IO.File]::WriteAllText($sourceFile.FullName,($sourceText -replace "`r?`n","`r`n"),[Text.Encoding]::ASCII)
    }
    & "$env:THOME/BIN/make.exe" "PYTHON=$($pythonPath.Replace('\','/'))"
    if($LASTEXITCODE -ne 0) { throw 'Build failed' }
} finally { Pop-Location }
