"""LA table de textes du socle (francais) -> src/textes.h. Les briefings viennent de doc/TEXTES_BRIEFING.md.
Chaque caractere est verifie dans la police de l'artiste. Une version anglaise = une deuxieme table ici."""
import math, re
from pathlib import Path
S = Path(__file__).resolve().parents[1]; N = S.parent
E = (S / 'art/ecrans.h').read_text(encoding='utf-8')
tab = lambda n, t: [int(v, 0) for v in re.search(n + r'\[\d*\] = \{(.*?)\};', t, re.S)[1].replace('\n', '').split(',') if v.strip()]
INDEX = tab('POLICE_INDEX', E)
FR = dict(CR='COMPTE RENDU', ACCOMPLIE='ACCOMPLIE', COQUE='COQUE', TEMPS='TEMPS', MEMOIRE='MÉMOIRE', CONTINUES='CONTINUES', EXPOSITION='EXPOSITION', PERDUES='COQUES PERDUES',
          LIEU_1A='  LES  ', LIEU_1B=' DENTS ', LIEU_2A='STATION', LIEU_2B=' VESTA ', CARTE_1='   LES DENTS  ', CARTE_2=' STATION VESTA', PARTIR='A : PARTIR', SANS='---',
          LIEU_3A=' LA MER  ', LIEU_3B='DE VERRE ', CARTE_3='LA MER DE VERRE',
          LIEU_4A='         ', LIEU_4B=' VESPER  ', CARTE_4='VESPER', LIEU_5A='         ', LIEU_5B='HÉLIOSTAT', CARTE_5='L\'HÉLIOSTAT', RANGS='MES RANGS', RETOUR='B : RETOUR')
MENU = dict(JOUER='JOUER', NIVEAU='NIVEAU', FACILE='FACILE', NORMAL='NORMAL', DIFFICILE='DIFFICILE', MISSION='MISSION', DENTS='DENTS', VESTA='VESTA', VERRE='VERRE', VESPER='VESPER', HELIO='HÉLIOSTAT', RANGS='RANGS', OPTIONS='OPTIONS', MUSIQUE='MUSIQUE', SONS='BRUITAGES', OUI='OUI', NON='NON')
def octets(t):
    b = t.encode('latin-1')
    for c in b: assert c == 32 or INDEX[c - 32], (t, chr(c))
    return list(b) + [0]
arr = lambda t, n, v: f'static const {t} __far {n}[{len(v)}] = {{' + '\n' + ',\n'.join(','.join(map(str, v[i:i + 24])) for i in range(0, len(v), 24)) + '};\n'
o = '/* GENERE par outils/textes.py */\n' + ''.join(arr('u8', 'T_' + k, octets(v)) for k, v in FR.items())
md = (N / 'doc/TEXTES_BRIEFING.md').read_text(encoding='utf-8')
MISSIONS = ('LES DENTS', 'STATION VESTA', 'LA MER DE VERRE', 'VESPER', "L'HÉLIOSTAT"); o += f'#define NMISSIONS {len(MISSIONS)}\n'
for k, titre in enumerate(MISSIONS, 1):
    P = re.findall(r'```\n(.*?)\n```', re.search(rf'## {titre}\n(.*?)(?=\n## |\Z)', md, re.S)[1], re.S); q = []
    for p in P:
        l = p.split('\n'); assert len(l) <= 4 and all(len(x) <= 16 for x in l), p
        for x in l + [''] * (4 - len(l)): q += octets(x.ljust(16))
    o += f'#define NPAGES_{k} {len(P)}\n' + arr('u8', f'T_PAGES_{k}', q); print(titre, len(P), 'pages')
for n, titre in (('FIN', 'FIN, page commune'), ('FINA', 'FIN A'), ('FINB', 'FIN B')):          # une page chacune
    l = re.search(rf'## {titre}[^\n]*\n```\n(.*?)\n```', md, re.S)[1].split('\n'); assert len(l) <= 4 and all(len(x) <= 16 for x in l), l
    o += arr('u8', 'T_' + n, sum((octets(x.ljust(16)) for x in l + [''] * (4 - len(l))), []))
P = re.findall(r'```\n(.*?)\n```', re.search(r'## CRÉDITS[^\n]*\n(.*?)(?=\n## |\Z)', md, re.S)[1], re.S); pages = [('CRÉDITS', ['UN JEU DE', 'TIXUL', '', 'MOTEUR', 'NGPCRAFT'])] + [('INSPIRATIONS', p.split('\n')) for p in P]; q = []
for t, l in pages:
    assert len(l) <= 5 and all(len(x) <= 16 for x in l), l
    q += octets(t.ljust(16)) + sum((octets(x.ljust(16)) for x in l + [''] * (5 - len(l))), [])
o += f'#define NCREDITS {len(pages)}\n' + arr('u8', 'T_CREDITS', q); print('credits', len(pages), 'pages')
ACC, BAS = tab('POLICE_ACCENT', E), tab('POLICE_BASE', E); nu = lambda c: 'E' if c == 'É' else c      # menu : la lettre nue, l'accent dans un sprite au-dessus
car = sorted({nu(c) for v in MENU.values() for c in v if c != ' '}) + ['É', '>']; assert BAS[ord('É') - 32] == INDEX[ord('E') - 32]
o += f'#define MENU_NT {len(car)}\n' + arr('u8', 'MENU_CAR', [ACC[ord(c) - 32] if c == 'É' else INDEX[ord(c) - 32] for c in car]) + ''.join(arr('u8', 'M_' + k, sum(([0] if c == ' ' else ([128 + car.index(c) + 1] if nu(c) != c else []) + [car.index(nu(c)) + 1] for c in v), []) + [255]) for k, v in MENU.items())
o += arr('signed char', 'SINUS', [round(127 * math.sin(i * math.pi / 128)) for i in range(256)])
z = tab('Z80_LECTEUR', (S / 'src/intro/enclume.inc').read_text()); o += arr('u8', 'Z80_LECTEUR', z)
b = (S / 'art/bandeau.h').read_text(encoding='utf-8'); BT = tab('BANDEAU_TUILES', b); d = lambda n: int(re.search(rf'#define {n} (\d+)', b)[1])
o += arr('u16', 'COQUE_TUILES', sum((BT[d(n) * 8:d(n) * 8 + 8] for n in ('BD_COQUE_PLEINE', 'BD_COQUE_VIDE')), []))
m = (S / 'art/nadir_musique.h').read_text(encoding='utf-8')
for n in ('TITRE', 'BRIEFING', 'J_ACCOMPLIE', 'FIN'): o += arr('u8', 'SONG_' + n, tab('SONG_' + n, m)) + '#define SONG_%s_LOOP %s\n' % (n, re.search(rf'SONG_{n}_LOOP (\d+)', m)[1])
# bruitages de menu : voix 2, une ligne par image : longueur puis octets (0x4n = n octets port gauche, 0x0n port droit), 255 = fin
def note(hz, vol): p = round(96000 / hz); q = [0xC0 | p & 15, p >> 4, 0xD0 | vol]; return [8, 0x43, *q, 3, *q]
def vol(v): return [4, 0x41, 0xD0 | v, 1, 0xD0 | v]
sfx = [note(1050, 6) + vol(9) + vol(12) + [255], note(700, 5) + vol(6) + vol(8) + note(1050, 5) + vol(6) + vol(8) + vol(10) + vol(12) + [255]]
o += arr('u8', 'SFX_DATA', sum(sfx, [])) + arr('u16', 'SFX_ST', [0, len(sfx[0])])
(S / 'src/textes.h').write_text(o, encoding='ascii', newline='\n'); print('menu', len(car), 'lettres ;', len(o), 'caracteres')
