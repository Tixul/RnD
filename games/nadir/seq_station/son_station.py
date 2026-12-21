"""Musique et bandeau de l'artiste (atelier/) + bruitages PROVISOIRES -> src/son.h, src/bandeau.h."""
import sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / 'tools'))
import son  # noqa: E402
d = son.diviseur
P = son.ton
V = son.vol
fin = [V(2, 15)]
sfx = [
    ('CLIC', [P(2, d('A6')) + V(2, 5), V(2, 9), V(2, 15)]),
    ('REVEIL', son.glisse(2, d('C4'), d('G5'), 30, 8, 3) + [V(2, 8), V(2, 15)]),
    ('VU', [P(2, d(n)) + V(2, 2) for n in ('A5', 'A5', 'A5', 'D#6', 'D#6', 'D#6', 'A5', 'A5', 'D#6', 'D#6')] + fin),
    ('GRESILLE', [[0xE4] + V(3, 5), V(3, 9), V(3, 6), V(3, 12), V(3, 15)]),
    ('BRULE', [a + b for a, b in zip(son.glisse(2, d('G5'), d('C3'), 24, 0, 12), son.bruit(24, 5, 1, 14))]),
    ('PRISE', [P(2, d(n)) + V(2, 3) for n in ('D5', 'D5', 'D5', 'A5', 'A5', 'A5', 'D6', 'D6', 'D6')] + [V(2, v) for v in (5, 7, 9, 12, 15)]),
    ('PORTE', [a + b for a, b in zip(son.glisse(2, d('C3'), d('G3'), 36, 3, 9), son.bruit(36, 6, 4, 13))]),
    ('INTER', son.glisse(2, d('D3'), d('D5'), 12, 3, 5) + [P(2, d('A5')) + V(2, 4)] * 6 + [V(2, 9), V(2, 15)]),
    ('REFUS', [P(2, d('C3')) + V(2, 3)] * 5 + fin * 2 + [P(2, d('C3')) + V(2, 3)] * 5 + fin),
    ('TIC', [P(2, d('E6')) + V(2, 8), V(2, 12), V(2, 15)]),
    ('PERDU', son.glisse(2, d('E5'), d('A4'), 14, 6, 13) + fin),
]
# bruitages de l'artiste : memes noms de jeu, plus PAS et AUBE
sys.dont_write_bytecode = True
sys.path.insert(0, str(HERE.parent / 'atelier/musique/sortie'))
import sfx_station  # noqa: E402
_n = {'LAMPE': 'CLIC', 'FUSIBLE': 'PRISE', 'SAS': 'PORTE'}
_a = {_n.get(k, k): v for k, v in sfx_station.SFX}
sfx = [(k, _a.pop(k, v)) for k, v in sfx] + list(_a.items())
if __name__ == '__main__':
    import re, shutil
    A = HERE.parent / 'atelier'
    son.ecrit_h(HERE / 'src/son.h', {}, sfx, z80=False)
    t = (A / 'musique/sortie/nadir_musique.h').read_text(encoding='ascii')     # musique de l'artiste
    i = t.index('static const u8 __far SONG_STATION['); j = t.index('#define MUS_STATION')
    p = HERE / 'src/son.h'; q = p.with_suffix('.tmp')
    q.write_text(p.read_text(encoding='ascii') + t[i:j], encoding='ascii'); q.replace(p)
    shutil.copyfile(A / 'bandeau/bandeau.h', HERE / 'src/bandeau.h')
