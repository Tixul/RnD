$ErrorActionPreference = 'Stop'
Push-Location $PSScriptRoot
New-Item -ItemType Directory -Force build,bin | Out-Null
try {
    $env:THOME = 'C:\t900'
    $pythonPath = (Get-Command python.exe).Source
    & $pythonPath tools/make_font.py
    if ($LASTEXITCODE -ne 0) { throw 'Font generation failed' }
    foreach ($sourceFile in (Get-ChildItem src -File)) {
        $sourceText = [IO.File]::ReadAllText($sourceFile.FullName)
        [IO.File]::WriteAllText($sourceFile.FullName, ($sourceText -replace "`r?`n", "`r`n"), [Text.Encoding]::ASCII)
    }
    & "$env:THOME/BIN/make.exe" "PYTHON=$($pythonPath.Replace('\','/'))"
    if ($LASTEXITCODE -ne 0) { throw 'Build failed' }
} finally { Pop-Location }
