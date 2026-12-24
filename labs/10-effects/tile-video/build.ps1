$ErrorActionPreference='Stop'
Push-Location $PSScriptRoot
New-Item -ItemType Directory -Force build,bin | Out-Null
try {
    if(-not $env:THOME) { $env:THOME='C:\t900' }
    $pythonPath=if($env:PYTHON) { $env:PYTHON } else { (Get-Command python.exe).Source }
    & $pythonPath tools/make_font.py
    if($LASTEXITCODE -ne 0) { throw 'Font generation failed' }
    if(-not (Test-Path build/stream_frames.json)) {   # the video: made by program, then encoded (about 4 minutes)
        & $pythonPath video_src.py
        if($LASTEXITCODE -ne 0) { throw 'Video source failed' }
        & $pythonPath encoder.py
        if($LASTEXITCODE -ne 0) { throw 'Encoding failed' }
    }
    & $pythonPath generate.py
    if($LASTEXITCODE -ne 0) { throw 'Generation failed' }
    foreach($sourceFile in (Get-ChildItem src -File)) {
        $sourceText=[IO.File]::ReadAllText($sourceFile.FullName)
        [IO.File]::WriteAllText($sourceFile.FullName,($sourceText -replace "`r?`n","`r`n"),[Text.Encoding]::ASCII)
    }
    & "$env:THOME/BIN/make.exe" "PYTHON=$($pythonPath.Replace('\','/'))"
    if($LASTEXITCODE -ne 0) { throw 'Build failed' }
} finally { Pop-Location }
