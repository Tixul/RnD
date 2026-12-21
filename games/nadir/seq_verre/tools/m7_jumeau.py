"""m7_jumeau.py - jumeau Python EXACT du m7.asm genere (texture choisie par distance).
Chaque bande a SA texture (prefiltree) :
  j <  jl2            8x2, texture t8   (octets c * 0x55)
  jl2 <= j < mj, jl   4x2, texture t4f  (lointain du milieu)
  mj  <= j < jl       4x2, texture t4n  (proche du milieu)
  j >= jl             2x2, texture tex  (octets c * 5)
rows = liste (u0, v0, du, dv) par cap * 32 + j (mode7_sol)."""


def rendu(rows, texs, a, cu, cv, jl, jl2, mj, cuf=None, cvf=None, j0=0, j1=32, out=None):
    """v3 : les rangees j < mj (8x2 et 4x2 lointain) lisent la CARTE LOINTAINE avec la camera
    (cuf, cvf) ; rows = table du JEU (build/rows.bin : ces rangees y sont deja a l'echelle 1/2)."""
    if cuf is None:
        cuf, cvf = cu, cv
    tex, t4n, t4f, t8 = texs
    out = bytearray(2560) if out is None else out
    M = 0xFFFFFFFF
    for j in range(j0, j1):
        u0, v0, du, dv = rows[a * 32 + j]
        P = (((v0 << 16) | u0) + (((cvf << 16) | cuf) if j < mj else ((cv << 16) | cu))) & M
        D = (dv << 16) | du
        line = (j & 3) * 4
        if j < jl2:
            D = (4 * D) & M; t = t8
        elif j < jl:
            D = (2 * D) & M; t = t4f if j < mj else t4n
        else:
            t = tex
        for g in range(20):
            base = ((j >> 2) * 20 + g) * 16 + line
            k = []
            for _ in range(1 if j < jl2 else 2 if j < jl else 4):
                k.append(t[(P >> 24) * 256 + ((P >> 8) & 255)])
                P = (P + D) & M
            if j < jl2:
                hi = lo = k[0]
            elif j < jl:
                hi, lo = k
            else:
                hi = ((k[0] << 4) | k[1]) & 0xFF
                lo = ((k[2] << 4) | k[3]) & 0xFF
            out[base] = lo; out[base + 1] = hi; out[base + 2] = lo; out[base + 3] = hi
    return out


def pixels(buf):
    """2560 octets du sol -> 64 lignes x 160 indices de couleur (0..3)."""
    img = [[0] * 160 for _ in range(64)]
    for tr in range(8):
        for tc in range(20):
            for ln in range(8):
                o = (tr * 20 + tc) * 16 + ln * 2
                w = buf[o] | (buf[o + 1] << 8)
                for p in range(8):
                    img[tr * 8 + ln][tc * 8 + p] = (w >> (14 - 2 * p)) & 3
    return img
