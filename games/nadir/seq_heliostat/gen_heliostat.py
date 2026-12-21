"""L'HELIOSTAT : donnees -> donnees/coeur_tex.bin, src/assets.h, src/son.h. Dessins de l'artiste : atelier/heliostat, atelier/vol, atelier/bandeau."""
import math, re, shutil, sys, runpy
from pathlib import Path
sys.dont_write_bytecode = True
D = Path(__file__).resolve().parent; A = D.parent / 'atelier'
sys.path[:0] = [str(D / 'tools'), str(A / 'musique/sortie')]
import son, sfx_heliostat  # noqa: E402
nb_ = lambda t: [int(v, 0) for v in re.findall(r'0x[0-9A-Fa-f]+|\d+', t)]
arr = lambda n, v, t='u16': f'static const {t} __far {n}[{len(v)}] = {{\n' + ',\n'.join(','.join(map(str, v[i:i + 24])) for i in range(0, len(v), 24)) + '\n};'


def tuiles(img):
    """image en texte ou en liste de lignes (0..3) -> tuiles 8x8, rangee par rangee"""
    h, w = len(img), len(img[0]); assert h % 8 == 0 and w % 8 == 0, (w, h)
    return [sum(int(img[y + j][x + i]) << (14 - 2 * i) for i in range(8)) for y in range(0, h, 8) for x in range(0, w, 8) for j in range(8)]


HB = (A / 'heliostat/heliostat2.h').read_text(encoding='ascii')
hb = lambda n: nb_(re.search(rf'{n}\[\d+\] = \{{(.*?)\}};', HB, re.S)[1])
ETOILE = ['00000000', '00000000', '00000000', '00010000', '00000000', '00000000', '00000000', '00000000']
ETOILE2 = ['00000000', '00000000', '00000000', '00000000', '00000000', '00000020', '00000000', '00000000']
# tuiles : 1..84 couronne, puis planete, bandeau, faisceau, etoiles, lettres ; 248.. sprites ; 432..447 coeur
T_ASTRE, T_BD, T_FX, T_ET = 85, 101, 114, 117; T_LET = 119; T_SPR = 248
LET = 'PAUSEBQITR'; ns = {}
exec((D / 'tools/make_font.py').read_text(encoding='utf-8').split('pixels = []')[0], ns)
font = [sum((3 if b == '1' else 0) << (14 - 2 * x) for x, b in enumerate(r.ljust(8, '0'))) for ch in LET for r in ns['GLYPHS'][ch] + ['00000']]
MOT = lambda m: [T_LET + LET.index(c) if c != ' ' else 0 for c in m]
SPR = hb('HB_BALLE') + hb('HB_ECLAT') + hb('HB_DEBRIS0') + nb_(re.search(r'= \{(.*)\}', (A / 'vol/eclat.h').read_text())[1])      # +0 balle, +1 eclat, +2..7 debris ; +8 le tir ; +9.. Martinet ; apres : ricochet, debris 1, debris 2
MT = nb_(re.search(r'MARTINET_TUILES\[432\] = \{(.*?)\};', (A / 'vol/martinet.h').read_text(), re.S)[1]); assert len(MT) == 432
SPR += MT; T_RIC = T_SPR + len(SPR) // 8; SPR += hb('HB_RICOCHET') + hb('HB_DEBRIS1') + hb('HB_DEBRIS2'); assert T_SPR + len(SPR) // 8 <= 432
import random
R = random.Random(5); CIEL = [0] * (15 * 20)
for k in range(26): CIEL[R.randrange(20, 300)] = T_ET + (k & 1) | 0x8000 * R.randrange(2)
out = ['/* Genere par gen_heliostat.py - ne pas editer. */'] + [f'#define {k} {v}' for k, v in dict(T_ASTRE=T_ASTRE, T_BD=T_BD, T_FX=T_FX, T_ET=T_ET, T_LET=T_LET, T_SPR=T_SPR, T_RIC=T_RIC, NSPT=len(SPR) // 8, NFX=5).items()]
POS = runpy.run_path(str(A / 'heliostat/heliostat.py'), run_name='lu')['POS']; assert len(POS) == 12      # centres des miroirs depuis le centre du coeur
out += [arr('MIR_X', [x & 0xFFFF for x, _ in POS]), arr('MIR_Y', [y & 0xFFFF for _, y in POS])]
out += [arr('SPR_T', SPR), arr('FX_T', hb('HB_FAISCEAU') + tuiles(ETOILE) + tuiles(ETOILE2)), arr('FONT', font), arr('CIEL', CIEL), arr('M_PAUSE', MOT('PAUSE')), arr('M_QUIT', MOT('B QUITTER')),
        arr('SIN', [round(256 * math.sin(2 * math.pi * i / 256)) & 0xFFFF for i in range(256)]),
        arr('SPAL', hb('HB_PAL_BALLE') + hb('HB_PAL_FROID') + hb('HB_PAL_DEBRIS')), arr('FPAL', hb('HB_PAL_FAISCEAU'))]      # palettes 1 balles, 2 tirs et eclats froids, 3 debris argent
(D / 'src/assets.h').write_text('\n'.join(out) + '\n', encoding='ascii')
son.ecrit_h(D / 'src/son.h', {}, sfx_heliostat.SFX, z80=False)
t = (A / 'musique/sortie/nadir_musique.h').read_text(encoding='ascii'); i = t.index('static const u8 __far SONG_HELIOSTAT['); j = t.index('#define SONG_HELIOSTAT_LOOP'); j = t.index('\n', j) + 1
q = D / 'src/son.h'; q.write_text(q.read_text(encoding='ascii') + t[i:j], encoding='ascii')
for a in ('bandeau/bandeau.h', 'vol/martinet.h', 'heliostat/heliostat.h'): shutil.copyfile(A / a, D / 'src' / Path(a).name)
b = (A / 'heliostat/coeur_tex.bin').read_bytes(); assert len(b) == 65536 and max(b) <= 3; (D / 'donnees/coeur_tex.bin').write_bytes(b)
print('tuiles de sprites', T_SPR, '..', T_SPR + len(SPR) // 8 - 1, '; fond ..', T_LET + len(LET) - 1)
