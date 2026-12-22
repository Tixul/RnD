"""Top-down adventurer (RPG / action) - concept aventurier_g2, MODIFIED (night-blue hood, ochre tunic, red scarf: on
purpose far from the well-known green hero). A 16x24 character in a 24x32 frame (the sword sticks out during the
attack; empty cells cost nothing). 3 directions drawn (down, up, right); left = hardware H mirror.

Drawn by hand: each letter = (layer, colour). Layer A = outline/hood/leggings, B = tunic/skin/leather,
C = red scarf + steel of the sword. Light from the top left.
"""
import math
from pathlib import Path

import numpy as np

from sprite_ngpc import Perso

W, H = 24, 32
X0, Y0 = 4, 5                       # top-left corner of the 16x24 character in the frame
PAL_A = (0x112, 0x34A, 0x57C)       # outline, hood, lit hood
PAL_B = (0x742, 0xC93, 0xFDB)       # dark leather, ochre, skin
PAL_C = (0x822, 0xD33, 0xEEF)       # scarf shade, scarf, steel
LET = {"k": (0, 1), "h": (0, 2), "H": (0, 3), "b": (1, 1), "o": (1, 2), "s": (1, 3),
       "R": (2, 1), "r": (2, 2), "w": (2, 3)}


def piece(*rows):
    for r in rows:
        assert len(r) == 16, (len(r), r)
    return list(rows)


# ---------------------------------------------------------------------------------------------- front (down)
TETE_B = piece(
    "....." "kkkkkk" ".....",
    "...kk" "HHHhhh" "kk...",
    "..kH" "HHhhhhhh" "hk..",
    "..kH" "Hhhhhhhh" "hk..",
    "..kH" "hbbbbbbh" "hk..",
    "..kH" "bsssssob" "hk..",
    "..kH" "bskssksb" "hk..",
    "..kh" "bskssksb" "hk..",
    "..kh" "hosssooh" "hk..",
    "...k" "hhossohh" "k...",
)
CORPS_B = piece(
    "..kR" "rrrrrrrr" "Rk..",
    ".kok" "oorrrroo" "kbk.",
    ".kok" "ooorRoob" "kbk.",
    ".ksk" "bbbwwbbb" "ksk.",
    "..kk" "ooooooob" "kk..",
    "..ko" "ooooooob" "bk..",
    "..kb" "bbbbbbbb" "bk..",
)
JAMBES_B = piece(
    "...." "kHhkkHhk" "....",
    "...." "kHhkkhhk" "....",
    "...." "kobkkobk" "....",
    "...k" "obbkkobb" "k...",
    "...." "kkk..kkk" "....",
)
# ---------------------------------------------------------------------------------------------- back (up)
TETE_H = piece(
    "....." "kkkkkk" ".....",
    "...kk" "HHHhhh" "kk...",
    "..kH" "HHhhhhhh" "hk..",
    "..kH" "HHhhhhhh" "hk..",
    "..kH" "HhhHhhhh" "hk..",
    "..kH" "hhhHhhhh" "hk..",
    "..kh" "hhhHhhhh" "hk..",
    "..kh" "hhhhHhhh" "hk..",
    "..kh" "hhhhHhhh" "hk..",
    "...k" "hhhhhhhh" "k...",
)
CORPS_H = piece(
    "..kR" "rrkhhhkr" "Rk..",
    ".kok" "oRrkhkRo" "kbk.",
    ".kok" "ooRrrRob" "kbk.",
    ".ksk" "bbbRRbbb" "ksk.",
    "..kk" "ooooooob" "kk..",
    "..ko" "ooooooob" "bk..",
    "..kb" "bbbbbbbb" "bk..",
)
JAMBES_H = piece(
    "...." "kHhkkHhk" "....",
    "...." "kHhkkhhk" "....",
    "...." "kobkkobk" "....",
    "...." "kbbkkbbk" "....",
    "...." "kkkkkkkk" "....",
)
# ---------------------------------------------------------------------------------------------- profile (right)
TETE_D = piece(
    "...." "kkkkkk" "......",
    "...k" "HHHhhh" "kk....",
    "..kH" "Hhhhhhh" "k....",
    "..kH" "hhhhhhbb" "k...",
    "..kH" "hhhhhbbs" "k...",
    "..kh" "hhhhbssk" "sk..",
    "..kh" "hhhhbssk" "sk..",
    "..kh" "hhhhhsss" "ok..",
    "..kh" "hhhhhhos" "k...",
    "...k" "hhhhhhhk" "....",
)
CORPS_D = piece(
    "..kR" "rrrrrrrk" "....",
    ".kRr" "kooooook" "....",
    "..kk" "ooookbok" "....",
    "...k" "bbbbksbk" "....",
    "...k" "ooooooob" "k...",
    "...k" "ooooooob" "k...",
    "...k" "bbbbbbbb" "k...",
)


# ---------------------------------------------------------------------------------------------- tools
def toile():
    return [["."] * W for _ in range(H)]


def poser(g, rows, x, y, cols=None):
    for j, r in enumerate(rows):
        for i, c in enumerate(r):
            if c != "." and (cols is None or cols[0] <= i <= cols[1]):
                xx, yy = x + i, y + j
                if 0 <= xx < W and 0 <= yy < H:
                    g[yy][xx] = c


def contour(g, pts):
    """Outline k around the pixels pts, only on empty pixels."""
    s = set(pts)
    for (x, y) in pts:
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            xx, yy = x + dx, y + dy
            if (xx, yy) not in s and 0 <= xx < W and 0 <= yy < H and g[yy][xx] == ".":
                g[yy][xx] = "k"


def jambe(g, hx, hy, fx, fy, proche):
    """Leg in profile: 2 px wide from hip to foot, a 3 px boot turned to the right."""
    pts = []
    n = max(1, fy - 1 - hy)
    for k in range(n):
        y = hy + k
        x = round(hx + (fx - hx) * k / n)
        for i, c in enumerate(("H", "h") if proche else ("h", "h")):
            g[y][x + i] = c
            pts.append((x + i, y))
    for i, c in enumerate("ob"):
        g[fy - 1][fx + i] = c
        pts.append((fx + i, fy - 1))
    for i, c in enumerate("bbb"):
        g[fy][fx + i] = c
        pts.append((fx + i, fy))
    contour(g, pts)


def epee(g, hx, hy, ang, lon=7, traine=None, dessus=False, derriere=False):
    """Sword held at (hx, hy), blade towards ang (degrees, 0 = right, 90 = down). traine = start angle of the swing:
    smear arc between traine and ang, in steel + light blue."""
    pts = []
    if traine is not None:
        a0, a1 = traine, ang
        pas = 1 if a1 >= a0 else -1
        for a in range(int(a0), int(a1), pas * 6):
            for r in (lon - 2, lon - 1, lon):
                x = round(hx + r * math.cos(math.radians(a)))
                y = round(hy + r * math.sin(math.radians(a)))
                if 0 <= x < W and 0 <= y < H and (dessus or g[y][x] == "."):
                    g[y][x] = "w" if r == lon - 1 else "H"
    ca, sa = math.cos(math.radians(ang)), math.sin(math.radians(ang))
    # crossguard at a right angle
    for d in (-1, 1):
        x, y = round(hx + ca * 1 - sa * d), round(hy + sa * 1 + ca * d)
        if 0 <= x < W and 0 <= y < H and (not derriere or g[y][x] == "."):
            g[y][x] = "b"
            pts.append((x, y))
    for r in range(1, lon + 1):
        x, y = round(hx + ca * r), round(hy + sa * r)
        if 0 <= x < W and 0 <= y < H and (not derriere or g[y][x] == "."):
            g[y][x] = "w" if r > 1 else "o"
            pts.append((x, y))
    contour(g, pts)


def decaler_colonnes(rows, c0, c1, dy):
    out = [list(r) for r in rows]
    for i in range(c0, c1 + 1):
        col = [r[i] for r in rows]
        for j in range(len(rows)):
            src = j - dy
            out[j][i] = col[src] if 0 <= src < len(rows) else "."
    return ["".join(r) for r in out]


def calques(g):
    cs = [np.zeros((H, W), np.uint8) for _ in range(3)]
    for y in range(H):
        for x in range(W):
            c = g[y][x]
            if c != ".":
                k, i = LET[c]
                cs[k][y, x] = i
    return cs


def orphelins(g):
    """Lone pixels (no non-empty neighbour out of 8): the check from Pedro Medeiros' pixel art lessons."""
    n = 0
    for y in range(H):
        for x in range(W):
            if g[y][x] != "." and all(not (0 <= x + dx < W and 0 <= y + dy < H) or g[y + dy][x + dx] == "."
                                      for dx in (-1, 0, 1) for dy in (-1, 0, 1) if dx or dy):
                n += 1
    return n


# ---------------------------------------------------------------------------------------------- poses
def face(direction, jambes_dy=(0, 0), bras_dy=(0, 0), buste=0, tete=0, epee_ang=None, traine=None, epee_dos=False,
         lon=7):
    g = toile()
    tete_p, corps_p, jambes_p = {"bas": (TETE_B, CORPS_B, JAMBES_B), "haut": (TETE_H, CORPS_H, JAMBES_H)}[direction]
    # legs: left block (columns 0-7) and right block (8-15) shifted independently
    poser(g, jambes_p, X0, Y0 + 17 + jambes_dy[0], cols=(0, 7))
    poser(g, jambes_p, X0, Y0 + 17 + jambes_dy[1], cols=(8, 15))
    corps = decaler_colonnes(corps_p, 0, 2, bras_dy[0])
    corps = decaler_colonnes(corps, 13, 15, bras_dy[1])
    if direction == "haut" and epee_ang is not None:      # from behind: the sword goes in front of the character (away from us)
        poser(g, tete_p, X0, Y0 + buste + tete)
        poser(g, corps, X0, Y0 + 10 + buste)
        epee(g, X0 + 13, Y0 + 12 + buste, epee_ang, lon=lon, traine=traine, dessus=True)
        return g
    if direction == "bas" and epee_ang is not None and epee_dos:
        epee(g, X0 + 13, Y0 + 13 + buste, epee_ang, traine=traine)
    poser(g, tete_p, X0, Y0 + buste + tete)
    poser(g, corps, X0, Y0 + 10 + buste)
    if direction == "bas" and epee_ang is not None and not epee_dos:
        epee(g, X0 + 13, Y0 + 13 + buste, epee_ang, traine=traine)
    if direction == "haut" and epee_ang is None:
        pass
    return g


def profil(pieds, buste=0, tete=0, epee_ang=None, traine=None, main=(9, 13), derriere=False):
    """pieds = ((far x, far y), (near x, near y)) relative to the character."""
    g = toile()
    (fx0, fy0), (fx1, fy1) = pieds
    jambe(g, X0 + 6, Y0 + 17, X0 + fx0, Y0 + fy0, False)
    poser(g, TETE_D, X0, Y0 + buste + tete)
    poser(g, CORPS_D, X0, Y0 + 10 + buste)
    jambe(g, X0 + 7, Y0 + 17, X0 + fx1, Y0 + fy1, True)
    if epee_ang is not None:
        epee(g, X0 + main[0], Y0 + main[1] + buste, epee_ang, traine=traine, derriere=derriere)
    return g


POSES = {}
# idle: breathing (the hood goes down 1 px)
POSES["attente_bas"] = [(face("bas", epee_ang=95), 400), (face("bas", tete=1, epee_ang=95), 400)]
POSES["attente_haut"] = [(face("haut"), 400), (face("haut", tete=1), 400)]
POSES["attente_droite"] = [(profil(((5, 21), (7, 21)), epee_ang=100), 400),
                           (profil(((5, 21), (7, 21)), tete=1, epee_ang=100), 400)]
# walk: 4 frames, contact (body down) / passing (body up), arms opposite to the legs
for d in ("bas", "haut"):
    POSES["marche_" + d] = [
        (face(d, jambes_dy=(1, -1), bras_dy=(-1, 1), buste=0, epee_ang=95 if d == "bas" else None), 130),
        (face(d, jambes_dy=(0, 0), buste=-1, epee_ang=95 if d == "bas" else None), 130),
        (face(d, jambes_dy=(-1, 1), bras_dy=(1, -1), buste=0, epee_ang=95 if d == "bas" else None), 130),
        (face(d, jambes_dy=(0, 0), buste=-1, epee_ang=95 if d == "bas" else None), 130)]
POSES["marche_droite"] = [
    (profil(((2, 21), (10, 21)), epee_ang=110), 130),
    (profil(((5, 20), (7, 21)), buste=-1, epee_ang=100), 130),
    (profil(((10, 21), (2, 21)), epee_ang=90), 130),
    (profil(((7, 21), (5, 20)), buste=-1, epee_ang=100), 130)]
# attack: wind-up / strike (smear) / recovery
POSES["attaque_bas"] = [
    (face("bas", epee_ang=-50, epee_dos=True, bras_dy=(0, -1)), 80),
    (face("bas", epee_ang=150, traine=-40, bras_dy=(0, 1)), 60),
    (face("bas", epee_ang=125, bras_dy=(0, 1)), 140)]
POSES["attaque_haut"] = [
    (face("haut", epee_ang=-15, bras_dy=(0, 1)), 80),
    (face("haut", epee_ang=-165, traine=-15, bras_dy=(0, -1), lon=9), 60),
    (face("haut", epee_ang=-150, lon=8), 140)]
POSES["attaque_droite"] = [
    (profil(((4, 21), (8, 21)), epee_ang=-150, main=(4, 14), derriere=True), 80),
    (profil(((3, 21), (10, 21)), epee_ang=40, traine=-100, main=(11, 13)), 60),
    (profil(((3, 21), (10, 21)), epee_ang=65, main=(11, 14)), 140)]

def main():
    p = Perso("aventurier", W, H, [("contour_capuche", PAL_A), ("tunique_peau", PAL_B), ("echarpe_acier", PAL_C)],
              cadre_max=(24, 32))
    orph = 0
    for nom, ims in POSES.items():
        for g, du in ims:
            orph += orphelins(g)
            p.image(nom, calques(g), du)
    p.notes = ["3 layers", "left = H mirror of right", f"lone pixels: {orph}"]
    dossier = Path(__file__).resolve().parent / "build" / "aventurier"
    p.livrer(dossier)
    print("lone pixels", orph)


if __name__ == "__main__":
    main()
