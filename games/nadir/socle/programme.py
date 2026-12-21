import subprocess, sys
from pathlib import Path
D = Path(__file__).resolve().parent
subprocess.run([sys.executable, str(D / 'outils/textes.py')], check=True, stdout=subprocess.DEVNULL)        # src/textes.h
PROGRAMME = 'socle'
SOURCES = ['src/entree.asm', 'src/main.c', 'src/ecrans.c', 'src/sauve/sauve.c', 'src/sauve/ngpc_flash_asm.asm', 'src/intro/intro.c', 'src/intro/studio_gen.c', 'src/intro/fondu_tab.c']
LCF = 'socle.lcf'
OPTIONS = [f'-I{D / "art"}', f'-I{D / "src/sauve"}', '-DNGP_FAR=__far', '-DNGP_ENABLE_FLASH_SAVE=1', '-DSAVE_SIZE=512']
