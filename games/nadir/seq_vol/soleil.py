"""LA regle du soleil de NADIR, vol. UNE seule definition, lue par le generateur (qui PEINT l'ombre) et par le jeu (qui la CALCULE).
SOLEIL : direction vers le soleil sur la carte (u, v). PENTE : montee du rayon, en unites de hauteur par texel (4 unites = 1 texel).
Le rayon est une table d'ENTIERS : a partir du texel (u, v) et de la hauteur h, il regarde les texels (u + DU, v + DV) ;
plafond = max(hauteur - DH) ; a l'ombre si h < plafond."""
import numpy as np
SOLEIL = (-.8, -.6)
PENTE = 1.5
DIST = (2, 4, 6, 9, 12, 16, 20, 24, 29, 34, 40, 46, 53, 60)
assert len(DIST) == 14                      # compte ecrit dans ombre.asm
RAYON = [(round(SOLEIL[0] * d), round(SOLEIL[1] * d), round(PENTE * d)) for d in DIST]
SEUIL = 1                                   # un texel ne se fait pas d'ombre pour 1 unite d'ecart


def rayon(pente, dist):
    """La table d'un autre monde (VESPER : soleil plus haut, ombres courtes)."""
    assert len(dist) == 14 and max(round(pente * d) for d in dist) < 128
    return [(round(SOLEIL[0] * d), round(SOLEIL[1] * d), round(pente * d)) for d in dist]


def plafond(hm, table=None):
    """Hauteur sous laquelle on est a l'ombre, en chaque texel (jumeau exact de plafond() dans vol.c)."""
    h = hm.astype(int); out = np.zeros_like(h)
    for du, dv, dh in table or RAYON: out = np.maximum(out, np.roll(h, (-dv, -du), (0, 1)) - dh)
    return out


def ombre(hm): return hm.astype(int) + SEUIL < plafond(hm)


def en_c(tables=None):
    tables = tables or [RAYON]
    return ('/* soleil.py : rayon vers le soleil, {du, dv, dh} */\n#define NRAYON %d\n#define SEUIL_OMBRE %d\n#define CAP_SOLEIL %d\n' % (len(RAYON), SEUIL, round(np.arctan2(SOLEIL[0], -SOLEIL[1]) * 128 / np.pi) % 256)
            + 'const signed char __far RAYON[] = {' + ','.join('%d,%d,%d' % r for t in tables for r in t) + '};      /* une table par monde */\n')
