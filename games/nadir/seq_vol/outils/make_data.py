"""Writes build/*.bin (maps, projection + rays) and src/data.h (gradients, glyphs, sprite, sines)."""
import math, re, runpy, sys
from pathlib import Path
HERE = Path(__file__).resolve().parents[1]
G = runpy.run_path(str(HERE / 'generate.py'), run_name='gen'); T = G['T']
F = runpy.run_path(str(HERE / 'outils/make_font.py'), run_name='gen')['GLYPHS']
F = dict(F, **{'%': ['11001', '11001', '00010', '00100', '01000', '10011', '10011']})
B = HERE / 'donnees'; ADR = G['ADR']; NW = G['NW']
sys.path.insert(0, str(HERE)); import soleil  # noqa: E402
(B / 'frames.bin').write_bytes(b''.join(G['pack16'](F_[k, z]) for F_ in G['ALLFRAMES'][:1] for k in range(len(G['KINDS'])) for z in range(13)))
(B / 'worlds.bin').write_bytes(b''.join(w[n].tobytes() for w in G['WORLDS'] for n in ('hm', 'near', 'far')))
(B / 'ramps.bin').write_bytes(G['WEDGE'])
for n in ('page', 'rows'):
    (B / f'{n}.bin').write_bytes(T[n].tobytes())
def tile(rows, bg=0):                     # rows of 8 digits
    out = []
    for r in rows:
        w = 0
        for ch in r: w = w << 2 | (int(ch) or bg)
        out += [w & 255, w >> 8]
    return out
F['!'] = ['00100', '00100', '00100', '00100', '00100', '00000', '00100']
CHARS = ' 0123456789'
LETTERS = ' 0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ!/-[]'
F['['] = ['00100', '01010', '10001', '10001', '10001', '10001', '10001', '01110']      # U accent circonflexe
F[']'] = ['00011', '00000', '11111', '10000', '11110', '10000', '10000', '11111']      # E accent aigu ; ces deux-la ont 8 lignes : une capitale de 5 lignes passait pour une minuscule
glyph = lambda c: tile([''.join(F[c][y]).ljust(8, '0') if c != ' ' and y < len(F[c]) else '0' * 8 for y in range(8)], 2)
bas = lambda c: glyph(c) if len(F.get(c, '')) == 8 else glyph(' ')[:2] + glyph(c)[:14]      # LETTRE : toutes posees sur la meme ligne que les deux accentuees
def art(f, n):
    """Tableau C d'un .h livre par l'artiste (copie dans art/)."""
    x = re.search(rf'{n}\[\d*\] = \{{(.*?)\}};', (HERE / 'art' / f).read_text(encoding='utf-8'), re.S)[1]
    return [int(v, 0) for v in re.sub(r'/\*.*?\*/', '', x, flags=re.S).split(',') if v.strip()]
reflecteur = art('veilleurs.h', 'REFLECTEUR_TUILES') + art('veilleurs.h', 'REFLECTEUR_OEIL') + art('veilleurs2.h', 'REFLECTEUR_CASSE') + art('veilleurs2.h', 'REFLECTEUR_MI'); assert len(reflecteur) == 1536
(B / 'boss.bin').write_bytes(b''.join(v.to_bytes(2, 'little') for v in reflecteur))      # [pose][grand, petit][3 cases], a 768 [pose][9 regards], a 1920 casse (range comme le premier), a 2688 mi-ouvert [grand, petit][3]
octets = lambda w: [b for v in w for b in (v & 255, v >> 8)]
retourne = lambda v: sum((v >> 2 * k & 3) << 14 - 2 * k for k in range(8))
MT = art('martinet.h', 'MARTINET_TUILES'); assert len(MT) == 9 * 48
def pose(k, miroir):                      # 6 tuiles de 8 mots, rangee du haut puis du bas ; miroir : l'aile droite en bas
    q = [MT[k * 48 + n * 8:k * 48 + n * 8 + 8] for n in range(6)]
    if miroir: q = [[retourne(v) for v in q[r * 3 + 2 - c]] for r in range(2) for c in range(3)]
    return octets(sum(q, []))
ship = sum((pose(d * 3 + a, m) for a in range(3) for d, m in ((2, 0), (1, 0), (0, 0), (1, 1), (2, 1))), [])      # [assiette : droit, pique, cabre][de gauche a droite]
PLANEUR = art('martinet.h', 'MARTINET_PAL')
TB = octets(art('tableau.h', 'TB_TUILES')); CHIFFRES = octets(art('tableau.h', 'TB_CHIFFRES')); assert len(TB) == 128 and len(CHIFFRES) == 160
BT = octets(art('bandeau.h', 'BANDEAU_TUILES')); bd = lambda k: BT[k * 16:k * 16 + 16]
# the panel: colour 1 = ink, 2 = panel, 3 = light edge
EDGE = tile(["33333333", "33333333", "11111111", "22222222", "22222222", "22222222", "22222222", "22222222"])
CELL = tile(["22222222", "21111122", "21333122", "21333122", "21131122", "22111222", "22212222", "22222222"])
FOE = tile(["22222222", "21222122", "21121122", "22131222", "21111122", "21212122", "22222222", "22222222"])
ALT = tile(["22222222", "22232222", "22333222", "23232322", "22232222", "22212222", "21111122", "11111112"])
IPS = tile(["22222222", "23333322", "23222322", "23212322", "23222322", "23333322", "22222222", "22222222"])
def radar():
    q = [[0] * 16 for _ in range(16)]
    for y in range(16):
        for x in range(16):
            r = math.hypot(15.5 - x, 15.5 - y); q[y][x] = 2 if r > 15.6 else 1 if r > 14.4 else 1 if 7 < r < 7.8 or ((x == 15 or y == 15) and (x + y) % 2) else 3
    return sum((tile([''.join(map(str, q[r + y][c:c + 8])) for y in range(8)]) for r in (0, 8) for c in (0, 8)), [])
CROSS = tile(["03330000", "30000000", "30000000", "30000000", "00000000", "00000000", "00000000", "00000001"])
DOT = tile(["33000000", "33000000"] + ["00000000"] * 6)
SHOT = octets(art('eclat.h', 'ECLAT_TUILE'))
fars = []                                                    # par monde : tuiles (symetries partagees), carte avec l'etoile, carte sans
for w in G['WORLDS']:
    tiles2 = []; maps = []
    for fp in (w['FP'], w['FP0']):
        m = []; maps.append(m)
        for r in range(8):
            for c in range(32):
                cell = fp[r * 8:r * 8 + 8, c * 8:c * 8 + 8]
                if not cell.any(): m.append(0); continue
                four = [tile([''.join(map(str, row)) for row in q]) for q in (cell, cell[:, ::-1], cell[::-1], cell[::-1, ::-1])]
                k = next((k for k in range(4) if four[k] in tiles2), None)          # +128 : miroir gauche-droite, +64 : haut-bas
                if k is None: tiles2.append(four[0]); k = 0
                m.append(1 + tiles2.index(four[k]) + (128 if k & 1 else 0) + (64 if k & 2 else 0))
    fars.append((tiles2, sum(maps, []))); print(w['name'], len(tiles2), 'tuiles de lointain')
NFAR = max(len(t) for t, _ in fars)
nxt = 1; base = {}
for name, n in (('FONT', len(CHARS)), ('MSG', 8), ('SHIP', 6), ('CROSS', 1), ('DOT', 1), ('SHOT', 1), ('TB', 8), ('VIDE', 1), ('PLEIN', 1), ('PART', 1), ('COQUE', 1), ('PERDUE', 1), ('SOLEIL', 1), ('FINB', 1), ('DYN', 16), ('FAR', NFAR)):
    base[name] = nxt; nxt += n
print('tiles used', nxt, 'of 72')
assert nxt <= 72, nxt
ent = lambda t: [t[0]] + t[:151]                              # entry k -> line k - 1
def arr(t, n, v): return f'static const {t} __far {n}[] = {{\n' + ',\n'.join(','.join(str(x) for x in v[i:i + 24]) for i in range(0, len(v), 24)) + '\n};\n'
idx = [LETTERS.index(chr(c)) if chr(c) in LETTERS else 0 for c in range(32, 96)]
segk = [0]; segz = [G['Z0']]
for n_, _ in G['SEGS']: segk.append(segk[-1] + n_); segz.append(segz[-1] + n_ * _)
s = '/* GENERATED by tools/make_data.py */\n'
D = dict(NWORLD=len(G['WORLDS']), **{k: f'0x{ADR[k]:X}UL' for k in ('WORLD0', 'PROJ', 'ROWS_ROM', 'FRAMES', 'BOSSF')}, FRAME_LEN=len(G['KINDS']) * 13 * 64, CLOCK0=(152 - G['POST'] - 11 * G['PAIR']) & 255, FAR_LEN=NFAR * 16, ROWS=f"{G['ROWS']}u", KER=f"{G['KER']}UL",
         REC=f"{G['REC']}u", LINE=G['LINE'], STR=G['STR'], NSEG=len(G['SEGS']), VIEW_H=G['H'], TOPL=G['TOPL'], HOR=G['HOR'], HZ=G['HZ'],
         Z8MIN=G['Z8MIN'], Z8MAX=G['Z8MAX'], SETA=72, SETB=72 + 20 * (G['H'] // 8))
for k, v in base.items(): D[k + '_BASE'] = v
s += ''.join(f'#define {k} {v}\n' for k, v in D.items())
s += arr('u8', 'GLYPH', glyph(' ') + CHIFFRES) + arr('u8', 'LETTRE', sum((bas(c) for c in LETTERS), [])) + arr('u8', 'CIDX', idx) + arr('u8', 'SHIP', ship)
s += arr('u8', 'MISC', CROSS + DOT + SHOT + TB + bd(4) + bd(12) + bd(4) + bd(0) + bd(1) + bd(2) + bd(3)) + arr('u8', 'FARTILES', sum(((sum(t, []) + [0] * 999)[:NFAR * 16] for t, _ in fars), [])) + arr('u8', 'FARMAP', sum((m for _, m in fars), []))
sky, ter = [], []
for k in range(len(G['LIGHTS'])):
    G['use'](k); sky += sum((ent(G['backdrop'](p)) for p in range(8)), []); ter += [x for e in ent(G['pal_lines']()) for x in e]
s += arr('u16', 'NOIR', [0] * 304)
dim = lambda c, f: sum(min(15, int((c >> s & 15) * f + .5)) << s for s in (0, 4, 8))
def froid(c, k):                              # la sortie : la lumiere s'eteint par le bleu
    n = ((7, 6, 9), (3, 4, 9), (1, 2, 6))[k]; q = (.45, .8, 1)[k]
    return sum(min(15, int((c >> 4 * i & 15) * (1 - q) + n[i] * q * (.35 + .65 * min(1, sum(c >> s & 15 for s in (0, 4, 8)) / 26)) + .5)) << 4 * i for i in range(3))
fsky, fter, fpal = [], [], []                 # the fade: 3 darker levels (0.72, 0.45, 0.2) then black
for k, w in enumerate(G['LIGHTS']):
    G['use'](k); a, b = ent(G['backdrop'](0)), [x for e in ent(G['pal_lines']()) for x in e]
    for f in (.72, .45, .2): fsky += [dim(c, f) for c in a]; fter += [dim(c, f) for c in b]
    for q in range(3): fsky += [froid(c, q) for c in a]; fter += [froid(c, q) for c in b]
    P4 = (w['LIT'], *w['HAZY'])
    for f in (1, .72, .45, .2, 0): fpal += [dim(c, f) for c in P4]
    fpal += list(P4) + [froid(c, q) for q in range(3) for c in P4] + [0] * 4
blob, at = b'', ADR['LIGHT']                      # the tables of the 8 lights, outside the 64 KiB of the code
for n, t in (('SKYDMA', sky), ('TERDMA', ter), ('FSKY', fsky), ('FTER', fter)):
    s += f'#define {n} ((const u16 __far *)0x{at + len(blob):X}UL)\n'; blob += b''.join(int(x).to_bytes(2, 'little') for x in t)
assert at + len(blob) <= ADR['FRAMES']; (B / 'light.bin').write_bytes(blob); print('lights', len(blob), 'bytes')
s += arr('u16', 'FPAL', fpal)
refl, wet = [], []                            # the reflection: 3 colours x 5 fades per light ; which lights have water
for k, w in enumerate(G['LIGHTS']):
    G['use'](k); wet.append(int(w['WATERY'])); refl += [dim(c, f) for f in (1, .72, .45, .2, 0) for c in G['mirror_colours']()]
s += arr('u16', 'REFL', refl) + arr('u8', 'WET', wet)
s += arr('u16', 'WHUD', sum(([*w['HUD'], w['DUST']] for w in G['LIGHTS']), []))
W = G['LIGHTS']                               # 12 words: dark, 3 of plane 2, 3 of the enemies, summit, start u, v, angle, 0
s += arr('u16', 'WPAR', sum(([w['LIT'], *w['HAZY'], *w['FOE'], int(w['hm'].max()), *w['START'], G['BIND'][w['TOWN']]] for w in W), []))
s += arr('short', 'SIN', G['SINT']) + arr('u16', 'INV', G['INV']) + arr('u8', 'SIZE_OF', G['SIZE_OF']) + arr('u8', 'KOF', G['KOF']) + arr('u8', 'SEGK', segk) + arr('u16', 'SEGZ', segz) + arr('u16', 'SEGS_', [st for _, st in G['SEGS']])
full = lambda o: sum(3 << (30 - 2 * p) for p in range(max(0, o), min(16, o + 4)))      # 4 pixels from o, 16 px = 32 bits
s += arr('u16', 'KEEPL', [~(full(o) >> 16) & 0xFFFF for o in range(-3, 16)]) + arr('u16', 'KEEPR', [~full(o) & 0xFFFF for o in range(-3, 16)])
s += arr('u8', 'CASES', sum((bd(4 + k) for k in range(9)), [])) + arr('u16', 'PAL_FROIDE', art('bandeau.h', 'BANDEAU_PAL_FROIDE')) + arr('u16', 'PAL_CHAUDE', art('bandeau.h', 'BANDEAU_PAL_CHAUDE')) + arr('u16', 'PLANEUR', PLANEUR)
PALN = {0: 0, 1: 1, 2: 3, 3: 4}               # palettes du tableau -> palettes du plan 2 (la 2 est au lointain, la 5 au message, la 6 a l'etoile)
s += arr('u16', 'TABLEAU', [(v & 0xC0FF) | PALN[v >> 9 & 15] << 9 for v in art('tableau.h', 'TB_CARTE')]) + arr('u16', 'TABLEAU_PAL', art('tableau.h', 'TB_PALETTES'))
for n in ('TB_TOLE', 'TB_TOLE_ALERTE'): s += re.search(rf'#define {n} \S+\n', (HERE / 'art/tableau.h').read_text(encoding='utf-8'))[0]
for w in W: assert (w['FP0'][:, :104] == w['FP'][:, :104]).all() and (w['FP0'][:, 152:] == w['FP'][:, 152:]).all() and (w['FP0'][48:] == w['FP'][48:]).all()      # l'etoile seule change : rangees 0 a 5, colonnes 13 a 18
s += arr('u16', 'ETOILE_PAL', [dim(c, f) for q in ((0x46F, 0x3BF, 0xDFF, 0x43D), (0x58F, 0x6DF, 0xFFF, 0x55D)) for f in (1, .72, .45, .2, 0) for c in q])       # couronne, or, coeur, couronne sombre
VEIL = lambda n: art('veilleurs.h', n)
s += arr('u16', 'PAL_VEILLE', VEIL('PAL_VEILLE')) + arr('u16', 'PAL_ACTIF', VEIL('PAL_ACTIF')) + arr('u16', 'PAL_BALISE', VEIL('PAL_FROIDE')) 
M = G['MONDES']; assert M[0].RELAIS == M[1].RELAIS and M[0].BOSS == M[1].BOSS
s += soleil.en_c([soleil.RAYON, M[1].RAYON]) + '#define OCTET_OMBRE 0x%X\n#define RELAIS %d\n#define BOSS %d\n' % (M[0].OCTET_OMBRE, M[0].RELAIS, M[0].BOSS)
# PAR MONDE : 32 balises (u, v), 32 caps, 32 vagues, puis PM[monde * 12] : nombre de balises, tour, lettre u, v, 1re et derniere balise, bit, vie du Reflecteur (3 niveaux)
rempli = lambda l, v: (list(l) + [v] * 32)[:32]
for m, w in zip(M, W): assert len(m.VAGUE) == len(w['ROUTE']) == len(w['CAPS']) <= 32
s += arr('u8', 'ROUTE', sum((list(q) for w in W for q in rempli(w['ROUTE'], (0, 0))), [])) + arr('u8', 'CAPS', sum((rempli(w['CAPS'], 0) for w in W), [])) + arr('u8', 'VAGUE', sum((rempli(m.VAGUE, 0) for m in M), []))
s += arr('u8', 'PM', sum(([len(w['ROUTE']), m.TOUR, *m.MEMOIRE, *m.MEM_ETAPES, b, *m.BOSS_PV, 0, 0] for m, w, b in zip(M, W, (1, 4))), []))
P_ = {t: (art('portique.h', f'PORTIQUE{t}_TUILES'), art('portique.h', f'PORTIQUE{t}_LISTE')) for t in (8, 16, 24, 32, 48)}      # le portique : 5 tailles ; PORT[taille] = 1er mot des tuiles, tuiles, sprites, 1er octet de liste
at_, ot_, tab = 0, 0, []
for t, (a, b) in P_.items(): tab += [at_, len(a) // 8, len(b) // 4, ot_]; at_ += len(a); ot_ += len(b)
s += arr('u16', 'PORT', tab) + arr('u16', 'PORT_TUILES', sum((a for a, _ in P_.values()), [])) + arr('u8', 'PORT_LISTE', sum((b for _, b in P_.values()), [])) + arr('u16', 'PAL_PORTIQUE', art('portique.h', 'PAL_PORTIQUE'))
(HERE / 'src/data.h').write_text(s)

m = (HERE / 'art/nadir_musique.h').read_text(encoding='utf-8'); air, tab = b'', []      # les deux musiques, hors des 64 Kio du code
for n in ('SONG_DENTS', 'SONG_VESPER'):
    son = art('nadir_musique.h', n); assert len(son) == int(re.search(rf'{n}_LEN (\d+)', m)[1]); tab += [len(air), len(son), int(re.search(rf'{n}_LOOP (\d+)', m)[1])]; air += bytes(son)
assert len(air) < 65536; (B / 'musique.bin').write_bytes(air)
(HERE / 'src/musique.h').write_text('/* extrait de art/nadir_musique.h : par monde, place dans musique.bin, longueur, reprise */\n#define MUSIQUE (NADIR_BASE + 0xB0000UL)\n' + arr('u16', 'AIRS', tab)
    + 'static const u8 __far SFX_DATA[1] = {255};\nstatic const u16 __far SFX_ST[1] = {0};     /* bruitages PSG de son.inc : non utilises */\n')

# les bruitages de l'artiste
h = lambda f, n: [int(v) for v in re.search(rf'{n}\[\] = \{{(.*?)\}};', (HERE / f).read_text(encoding='latin1'), re.S)[1].replace('\n', '').split(',') if v.strip()]
q = (HERE / 'art/pcm_vol.bin').read_bytes(); at, ln = h('art/pcm_vol.h', 'PCM_AT'), h('art/pcm_vol.h', 'PCM_LEN')
noms = re.findall(r'#define (PCM_\w+) \d+', (HERE / 'art/pcm_vol.h').read_text(encoding='latin1'))
assert len(noms) == len(at) == len(ln) and len(q) <= 0x20000 and all((a + l) * 2 <= len(q) for a, l in zip(at, ln)) and at[-1] < 65536
(B / 'pcm.bin').write_bytes(q)
(HERE / 'src/pcm.h').write_text('/* GENERE */\n#define PCM (NADIR_BASE + 0x90000UL)\n' + ''.join(f'#define {n} {k}\n' for k, n in enumerate(noms)) + arr('u16', 'PCM_AT', at) + arr('u16', 'PCM_LEN', ln))
print('bruitages', len(noms), 'sons,', len(q), 'octets')
