"""Build one lab or game, several, or all of them (default), a few at a time.

  python build_all.py [name ...]        e.g.  python build_all.py window-mask mode7-60fps

Needs Windows, the Toshiba tool chain (THOME, default C:\\t900) and Python 3.11+ with numpy, Pillow and SciPy (plus numba for voxel-diorama, voxel-seaplane, voxel-giant-diorama, voxel-turning-diorama and cloud-shadows).
Each one also builds alone: run its build.ps1, the ROM lands in its bin/ folder.
This script also copies the ROMs to roms/ and roms/games/.
"""
import os
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent


def build(script):
    # the Toshiba tools name their temporary files poorly: one TMP folder per build, or parallel builds collide
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        env = dict(os.environ, PYTHON=sys.executable, TMP=tmp, TEMP=tmp)
        r = subprocess.run(['powershell', '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', str(script)],
                           capture_output=True, text=True, errors='replace', env=env)
    if r.returncode == 0:
        roms = HERE / ('roms/games' if script.parent.parent.name == 'games' else 'roms')
        roms.mkdir(parents=True, exist_ok=True)
        shutil.copy(script.parent / f'bin/{script.parent.name}.ngc', roms)
    return script.parent.name, r.returncode, (r.stdout + r.stderr)[-1500:]


def main():
    scripts = sorted(HERE.glob('labs/*/*/build.ps1')) + sorted(HERE.glob('games/*/build.ps1'))
    if len(sys.argv) > 1:
        scripts = [s for s in scripts if s.parent.name in sys.argv[1:]]
    bad = 0
    with ThreadPoolExecutor(4) as pool:
        for name, code, log in pool.map(build, scripts):
            print(('ok    ' if code == 0 else 'FAIL  ') + name, flush=True)
            if code:
                bad += 1
                print(log)
    sys.exit(bad > 0)


if __name__ == '__main__':
    main()
