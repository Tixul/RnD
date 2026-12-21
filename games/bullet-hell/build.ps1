$ErrorActionPreference='Stop'
Push-Location $PSScriptRoot
try {
    New-Item -ItemType Directory -Force bin,build | Out-Null
    if(-not $env:THOME) { $env:THOME='C:\t900' }
    $pythonPath=if($env:PYTHON) { $env:PYTHON } else { (Get-Command python.exe).Source }
    & $pythonPath tools/make_font.py
    if($LASTEXITCODE -ne 0) { throw 'Font generation failed' }
    & $pythonPath generate.py
    if($LASTEXITCODE -ne 0) { throw 'Generation failed' }
    foreach($sourceFile in (Get-ChildItem src -File)) {
        $sourceText=[IO.File]::ReadAllText($sourceFile.FullName)
        [IO.File]::WriteAllText($sourceFile.FullName,($sourceText -replace "`r?`n","`r`n"),[Text.Encoding]::ASCII)
    }
    & "$env:THOME/BIN/make.exe" "PYTHON=$($pythonPath.Replace('\','/'))"
    if($LASTEXITCODE -ne 0) { throw 'Build failed' }
    # Les fichiers intermediaires du compilateur Toshiba (objets .rel, main.abs)
    # contiennent les chemins complets de la machine : on les efface. La ROM,
    # main.map et main.ngp/main.s24 n'en contiennent pas.
    Remove-Item -Recurse -Force build/obj, main.abs -ErrorAction SilentlyContinue
} finally { Pop-Location }
