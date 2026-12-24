$ErrorActionPreference='Stop'
Push-Location $PSScriptRoot
New-Item -ItemType Directory -Force build,bin | Out-Null
try {
    if(-not $env:THOME) { $env:THOME='C:\t900' }
    $py=if($env:PYTHON) { $env:PYTHON } else { (Get-Command python.exe).Source }
    $list=@()
    if($args[0] -eq 'gen' -or -not (Test-Path src/gen.h)) { $list=@('gen.py','hud_gen.py') }   # hud_gen.py lit build/gen.npz (GRAD, PAL)
    foreach($s in $list) { & $py $s; if($LASTEXITCODE -ne 0) { throw "$s failed" } }
    foreach($f in (Get-ChildItem src -File)) {
        $t=[IO.File]::ReadAllText($f.FullName)
        [IO.File]::WriteAllText($f.FullName,($t -replace "`r?`n","`r`n"),[Text.Encoding]::ASCII)
    }
    & "$env:THOME/BIN/make.exe" "PYTHON=$($py.Replace('\','/'))"
    if($LASTEXITCODE -ne 0) { throw 'Build failed' }
} finally { Pop-Location }
