"""Son commun des petits jeux : pilote Z80 ultraleger (issu des travaux R&D de Tixul) + musique composee ici + bruitages.

Repartition des voix du PSG (T6W28) :
  voix 0 et 1 : MUSIQUE (flux cuit, rejoue par le Z80) ;
  voix 2 et bruit : BRUITAGES, ajoutes par le TLCS-900 dans le meme anneau, a la suite de
                    l'image de musique (le flux de musique n'ecrit jamais ces voix).
Le TLCS-900 ecrit UNE image de flux par VBlank (+ 2 d'avance au demarrage) : la musique reste
sur le Z80 (regle du projet), le 900 ne fait que copier quelques octets.

Format d'une image dans l'anneau : 0x41|n puis n octets pour 0x4000 (droite),
0x01|n puis n octets pour 0x4001 (gauche), 0x00 = fin d'image.

Sorties : son_<jeu>.h (Z80_PROG, SONG_*, SFX_*) a inclure, + son.inc (code C commun).
Notes : 'C4', 'D#4', '-' (silence), '=' (tenue). Duree en images (60 i/s).
"""
from pathlib import Path

Z80_PROG = [
    243, 49, 0, 14, 58, 2, 15, 95, 38, 14, 58, 1, 15, 111, 22, 0, 221, 33, 0, 0, 221, 35, 58, 2,
    15, 187, 40, 248, 95, 221, 34, 4, 15, 221, 33, 0, 0, 122, 183, 40, 3, 21, 24, 232, 205, 93, 0, 183,
    40, 37, 203, 127, 32, 30, 71, 230, 63, 79, 203, 112, 32, 11, 205, 93, 0, 50, 1, 64, 13, 32, 247, 24,
    227, 205, 93, 0, 50, 0, 64, 13, 32, 247, 24, 216, 230, 127, 87, 125, 50, 1, 15, 24, 183, 58, 0, 15,
    189, 40, 3, 126, 44, 201, 62, 1, 50, 3, 15, 24, 240]   # z80_ultraleger/src/z80prog.h, 109 octets

NOTES = {'C': 0, 'C#': 1, 'D': 2, 'D#': 3, 'E': 4, 'F': 5, 'F#': 6, 'G': 7, 'G#': 8, 'A': 9, 'A#': 10, 'B': 11}
PSG_CLK = 3072000


def diviseur(note):
    name, octave = note[:-1], int(note[-1])
    midi = 12 * (octave + 1) + NOTES[name]
    f = 440.0 * 2 ** ((midi - 69) / 12)
    return max(1, min(1023, round(PSG_CLK / (32 * f))))


def ton(ch, div):
    return [0x80 | (ch << 5) | (div & 15), (div >> 4) & 63]


def vol(ch, v):
    return [0x80 | (ch << 5) | 0x10 | (v & 15)]


def voix(seq, ch, env, tempo=1):
    """seq = 'C4:8 E4:8 -:8 ...' (note:duree). env = liste de volumes (0 fort .. 15 muet) par
    image depuis l'attaque ; la derniere valeur est tenue. Renvoie une liste d'images (octets)."""
    out = []
    for tok in seq.split():
        n, d = tok.split(':')
        d = int(d) * tempo
        for i in range(d):
            b = []
            if n == '-':
                if i == 0:
                    b += vol(ch, 15)
            elif n == '=':
                pass
            else:
                if i == 0:
                    b += ton(ch, diviseur(n))
                v = env[min(i, len(env) - 1)]
                prev = env[min(i - 1, len(env) - 1)] if i else None
                if i == 0 or v != prev:
                    b += vol(ch, v)
                if i == d - 1 and d > 3:
                    b += vol(ch, 15)            # petite coupure avant la note suivante
            out.append(b)
    return out


def mixe(*pistes):
    n = max(len(p) for p in pistes)
    for p in pistes:
        assert len(p) == n, [len(q) for q in pistes]
    return [sum((p[i] for p in pistes), []) for i in range(n)]


def encode_image(b):
    out = []
    for i in range(0, len(b), 63):
        part = b[i:i + 63]
        out += [0x40 | len(part)] + part + [len(part)] + part
    return out


def chanson(images, boucle=0):
    """Liste d'images -> (octets SANS les 0x00 de fin d'image mais avec un octet de longueur
    devant chaque image, index de boucle). Le C copie une image par VBlank."""
    data, starts = [], []
    for b in images:
        e = encode_image(b)
        starts.append(len(data))
        data += [len(e)] + e
    return data, starts[boucle]


def sfx(images):
    """Bruitage = liste d'images d'octets (voix 2 / bruit). Encode avec longueur par image,
    255 = fin (le C coupe alors voix 2 et bruit)."""
    data = []
    for b in images:
        e = encode_image(b)
        data += [len(e)] + e
    return data + [255]


def glisse(ch, n0, n1, frames, v0=2, v1=10):
    """Ton qui glisse du diviseur n0 a n1 en `frames` images, volume v0 -> v1."""
    out = []
    for i in range(frames):
        d = round(n0 + (n1 - n0) * i / max(1, frames - 1))
        v = round(v0 + (v1 - v0) * i / max(1, frames - 1))
        out.append(ton(ch, d) + vol(ch, v))
    return out


def bruit(frames, mode=4, v0=1, v1=12):
    """Bruit blanc (mode 4..7 = blanc, 7 = suit la voix 2)."""
    out = []
    for i in range(frames):
        v = round(v0 + (v1 - v0) * i / max(1, frames - 1))
        b = vol(3, v)
        if i == 0:
            b = [0xE0 | mode] + b
        out.append(b)
    return out


def c_arr(name, vals, typ='u8'):
    body = ',\n'.join(','.join(str(v) for v in vals[i:i + 24]) for i in range(0, len(vals), 24))
    return f'static const {typ} __far {name}[{len(vals)}] = {{\n{body}\n}};'


def ecrit_h(path, chansons, bruitages, z80=True):
    """chansons = {nom: (images, boucle)} ; bruitages = [(nom, images)]."""
    out = ['/* Genere par son.py - ne pas editer. */']
    if z80:
        out += [c_arr('Z80_PROG', Z80_PROG), f'#define Z80_LEN {len(Z80_PROG)}']
    for i, (nom, (imgs, boucle)) in enumerate(chansons.items()):
        data, lp = chanson(imgs, boucle)
        out += [c_arr(f'SONG_{nom}', data), f'#define SONG_{nom}_LEN {len(data)}', f'#define SONG_{nom}_LOOP {lp}',
                f'#define MUS_{nom} {i}']
    allb, st = [], []
    for i, (nom, imgs) in enumerate(bruitages):
        st.append(len(allb)); allb += sfx(imgs)
        out.append(f'#define SFX_{nom} {i}')
    out += [c_arr('SFX_DATA', allb), c_arr('SFX_ST', st, 'u16')]
    p = Path(path)
    tmp = p.with_suffix('.tmp')
    tmp.write_text('\n'.join(out) + '\n', encoding='ascii')
    tmp.replace(p)
    print(f'{p.name} : {sum(len(chanson(*c)[0]) for c in chansons.values())} octets de musique, '
          f'{len(allb)} de bruitages')
