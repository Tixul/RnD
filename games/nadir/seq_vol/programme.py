import runpy
from pathlib import Path
A = {'worlds.bin': 0x20000, 'page.bin': 0x10000, 'ramps.bin': 0x80000, 'rows.bin': 0x80800, 'light.bin': 0x81000, 'frames.bin': 0x88000, 'boss.bin': 0x8C000, 'pcm.bin': 0x90000, 'musique.bin': 0xB0000}
PROGRAMME = 'vol'
SOURCES = ['src/vol.c', 'src/ombre.asm', 'src/rogne.asm', 'src/vox.asm', 'src/dma2.asm']
DONNEES = [('donnees/' + f, o) for f, o in A.items()]
LCF = 'ngpc.lcf'
import os
OPTIONS = os.environ.get('VOL_OPTIONS', '').split()
