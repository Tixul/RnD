"""palette-lighting - build data (scene.py has the idea).

Out: src/assets.h and build/generated.npz (for the bench):
  tiles        2bpp patterns of the orientation classes, tile 0 empty; NO flipped duplicates
               (a mirrored slope would face the other way: the lighting would be wrong);
  BASE2[380]   plane 2 (SCR2 0x9800) word of each screen cell, palette bits 0;
  P1_LIST      plane 1 (SCR1 0x9000, the door) cells: (map address, word, ZLUT offset);
  ZLUT         160 x 152 bytes, zone * 2 (= palette bits in the high byte of a map word);
               cell (cx, cy), even light (lx, ly): ZLUT[((156 - ly) / 2) * 160 + (164 - lx) / 2
               + cy * 640 + cx * 4];
  PAL_BLOCKS   one block of 132 words per (mode, level): 64 words plane 1 (0x8280), 64 plane 2
               (0x8300), backdrop (0x83E0), 3 lantern colours (sprite palette 0);
  LEVELS       512 levels per mode (flicker, pulse, lightning, sun angle);
  PATH         512 even (x, y) positions of the lantern (automatic walk).
The Z80 only plays the music (ultralight player of z80_ultraleger).
"""
import colorsys
import json
import math
from pathlib import Path

import numpy as np
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[3] / 'common'))
from z80asm import assemble  # noqa: E402

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import scene as S  # noqa: E402

FONT_BASE = 448
LANTERN_BASE = 440
MODES = [  # name, frames, levels
    ('TORCHE', 720, 16), ('CRISTAL', 480, 16), ('ORAGE', 600, 16), ('SOLEIL', 512, 64), ('ZONES', 360, 1)]
STONE = np.array([0.62, 0.56, 0.50])
WOOD = np.array([0.66, 0.42, 0.22])

Z80_SRC = (HERE / 'z80_music.asm').read_text()


def c12(rgb):
    r, g, b = (int(min(15, max(0, round(v)))) for v in rgb)
    return (b << 8) | (g << 4) | r


# ------------------------------------------------------------------ tiles and maps
def cut(c2, c1):
    tiles = [bytes(64)]
    index = {tiles[0]: 0}

    def tid(px):
        k = bytes(px.astype(np.uint8).ravel())
        if k not in index:
            index[k] = len(tiles); tiles.append(k)
        return index[k]
    base2 = []
    p1 = []
    for cy in range(S.CH):
        for cx in range(S.CW):
            base2.append(tid(c2[cy * 8:cy * 8 + 8, cx * 8:cx * 8 + 8]))
    for cy in range(S.CH):
        for cx in range(S.CW):
            px = c1[cy * 8:cy * 8 + 8, cx * 8:cx * 8 + 8]
            if px.any():
                p1.append((cx, cy, tid(px)))
    return tiles, base2, p1


def tile_words(t):
    a = np.frombuffer(t, np.uint8).reshape(8, 8)
    return [sum(int(a[y, x]) << (14 - 2 * x) for x in range(8)) for y in range(8)]


# ------------------------------------------------------------------ palettes
def colour_blocks(cen):
    """-> list of blocks (132 words), MODE_BASE (first block of each mode)."""
    blocks, bases = [], []
    ld = np.array([-1.0, -1.0, 1.2]); ld /= np.linalg.norm(ld)
    flash_b = [max(0.0, float(n @ ld)) for n in S.NORMALS]
    for mi, (name, _frames, nlev) in enumerate(MODES):
        bases.append(len(blocks))
        for lev in range(nlev):
            pal = [[0] * 64, [0] * 64]            # plane 1 (wood), plane 2 (stone)
            back = (0, 0, 0)
            lan = [(11, 8, 4), (15, 10, 3), (15, 15, 12)]
            for z in range(S.NZ):
                for k in range(3):
                    b = cen[z][k]
                    for pi, alb in ((0, WOOD), (1, STONE)):
                        if name == 'TORCHE':
                            i = (0.72 + 0.022 * lev) * 1.5
                            amb, lc = np.array([0.05, 0.045, 0.06]), np.array([1.0, 0.72, 0.38]) * i
                            c = alb * (amb + lc * b) * 15
                        elif name == 'CRISTAL':
                            i = (0.5 + 0.045 * lev) * 1.5
                            amb, lc = np.array([0.03, 0.04, 0.07]), np.array([0.40, 0.78, 1.15]) * i
                            c = alb * (amb + lc * b) * 15
                        elif name == 'ORAGE':
                            f = lev / 15
                            amb, lc = np.array([0.03, 0.03, 0.06]), np.array([1.0, 0.70, 0.40]) * 1.0
                            c = alb * (amb + lc * b + np.array([0.75, 0.82, 1.05]) * 1.6 * f * flash_b[k]
                                       + np.array([0.1, 0.1, 0.16]) * f) * 15
                        elif name == 'SOLEIL':
                            th = math.pi * (0.06 + 0.88 * lev / 63)
                            sl = np.array([-math.cos(th) / math.sqrt(2), -math.cos(th) / math.sqrt(2), math.sin(th)])
                            e = math.sin(th)
                            sc = np.array([1.0, 0.55, 0.30]) * (1 - e) + np.array([1.0, 0.95, 0.85]) * e
                            amb = np.array([0.10, 0.09, 0.12]) * (0.5 + 0.5 * e)
                            c = alb * (amb + sc * 0.95 * max(0.0, float(S.NORMALS[k] @ sl))) * 15
                        else:                       # ZONES: one hue per zone, the 3 slopes shaded
                            h = colorsys.hsv_to_rgb(z / S.NZ, 0.75 if pi else 0.45, 1.0)
                            c = np.array(h) * (1.0, 0.7, 0.4)[k] * 15
                        if name in ('TORCHE', 'ORAGE'):   # warm light: no olive (1, 1, 0) in the dark
                            c = c - np.array([0.0, 0.35, 0.25]) * (c[0] < 4)
                        pal[pi][z * 4 + 1 + k] = c12(c)
            if name == 'ORAGE':
                f = lev / 15
                back = (2 * f, 2 * f, 4 * f)
            if name == 'CRISTAL':
                lan = [(6, 8, 11), (5, 11, 15), (13, 15, 15)]
            blocks.append(pal[0] + pal[1] + [c12(back)] + [c12(v) for v in lan])
    return blocks, bases


def levels():
    rng = np.random.default_rng(11)
    out = []
    # TORCHE: smooth random flicker
    g = rng.random(70)
    t = np.arange(512) / 8.0
    i0 = t.astype(int)
    fr = t - i0
    fl = g[i0] * (1 - fr) + g[i0 + 1] * fr
    fl = 0.6 * fl + 0.4 * rng.random(512) ** 2
    out.append([int(min(15, max(0, round(15 * v)))) for v in fl])
    out.append([int(round(7.5 + 7.5 * math.sin(2 * math.pi * k / 128))) for k in range(512)])
    st = [0] * 512
    for t0, a in ((50, 15), (56, 11), (190, 15), (330, 13), (338, 15), (450, 10)):
        for k in range(t0, min(512, t0 + 40)):
            st[k] = max(st[k], int(round(a * math.exp(-(k - t0) / 5.0))))
    out.append(st)
    out.append([(k * 63 // 255) if k < 256 else ((511 - k) * 63 // 255) for k in range(512)])
    out.append([0] * 512)
    return out


def path():
    pts = []
    for k in range(512):
        x = 80 + 62 * math.sin(2 * math.pi * 2 * k / 512)
        y = 70 + 58 * math.sin(2 * math.pi * 3 * k / 512 + 0.5)
        pts += [int(round(x / 2)) * 2, int(round(y / 2)) * 2]
    return pts


LANTERN = ['0000001111000000', '0000010000100000', '0000001111000000', '0001111111111000',
           '0001222222221000', '0001222332221000', '0001223333221000', '0001233333321000',
           '0001233333321000', '0001223333221000', '0001222332221000', '0001222222221000',
           '0001111111111000', '0000011111100000', '0000001111000000', '0000000000000000']


def lantern_tiles():
    def tile(rows):
        return [sum(int(ch) << (14 - 2 * i) for i, ch in enumerate(r)) for r in rows]
    out = []
    for ty in (0, 8):
        for tx in (0, 8):
            out += tile([r[tx:tx + 8] for r in LANTERN[ty:ty + 8]])
    return out


def zones_asm(base2, p1):
    """src/zones.asm: the lighting routine, FULLY UNROLLED (no tile is flipped, so a cell's map
    high byte is only tile bit 8 | palette bits: write ZLUT byte (| 1) to the high byte)."""
    L = []
    for cy in range(S.CH):
        for cx in range(S.CW):
            hi = base2[cy * S.CW + cx] >> 8
            L.append(f"        ld a,(xiy+{4 * cx})")
            if hi:
                L.append(f"        or a,{hi}")
            L.append(f"        ld (xhl+{2 * cx + 1}),a")
        if cy < S.CH - 1:
            L.append("        add xhl,64")
            L.append("        add xiy,640")
    for cx, cy, tl in p1:
        L.append(f"        ld a,(xiz+{cy * 640 + cx * 4})")
        if tl >> 8:
            L.append(f"        or a,{tl >> 8}")
        L.append(f"        ld (0x{0x9000 + (cy * 32 + cx) * 2 + 1:04x}),a")
    body = "\n".join(L)
    return f"""; zones.asm - palette-lighting (generated by generate.py): one VBlank of lighting.
; COPIED TO RAM and run there by main.c (no cartridge wait states on the code); position independent.
; In: _pal_src (long) = the 128 colours of the mode / level in ROM -> 0x8280 (plane 1 then 2);
;     _zl_ptr (long) = ZLUT + ((156 - ly) / 2) * 160 + (164 - lx) / 2 for the EVEN light (lx, ly),
;     0 = leave the map alone (the lantern did not move).
; ZLUT byte = zone * 2 = the palette bits of a map word's HIGH byte; no tile is flipped, so the high
; byte is ZLUT | tile bit 8 (known here per cell). Plane 2 (0x9800) cell by cell, then the door
; (plane 1, 0x9000). Displacements of (xiy+d) / (xhl+d) stay below 128 (signed index).
        $MAXIMUM
        module zones
        public _light_update, _light_update_end
        extern large _zl_ptr, _pal_src
f_code section code large align=1,1
_light_update:
        push xiy
        push xiz
        ld xhl,(_pal_src)
        ld xde,0x8280
        ld bc,128
        ldirw (xde+),(xhl+)
        ld xiy,(_zl_ptr)
        cp xiy,0
        jrl z,zend
        ld xiz,xiy
        ld xhl,0x9800
{body}
zend:
        pop xiz
        pop xiy
        ret
_light_update_end:
        end
"""


def c_array(name, typ, data, per=16):
    fmt = (lambda v: str(v)) if typ == 'u8' else (lambda v: f'0x{v:04X}')
    rows_ = [','.join(fmt(v) for v in data[i:i + per]) for i in range(0, len(data), per)]
    return f'const {typ} __far {name}[{len(data)}] = {{\n' + ',\n'.join(rows_) + '\n};'


def main():
    c2, c1 = S.planes()
    tiles, base2, p1 = cut(c2, c1)
    assert len(tiles) <= LANTERN_BASE, len(tiles)
    zl, cen = S.zone_table()
    blocks, bases = colour_blocks(cen)
    lev = levels()
    code, _sym = assemble(Z80_SRC)
    ul = json.loads((HERE.parents[2] / 'common/song_stream.json').read_text())
    intro, loop = bytes.fromhex(ul['intro']), bytes.fromhex(ul['loop'])
    song = intro + loop
    words = [w for t in tiles for w in tile_words(t)]
    tmp = HERE / 'src/zones.asm.tmp'
    tmp.write_text(zones_asm(base2, p1), encoding='ascii'); tmp.replace(HERE / 'src/zones.asm')
    p1_list = []
    for cx, cy, t in p1:
        p1_list += [0x9000 + (cy * 32 + cx) * 2, t, cy * 640 + cx * 4]
    out = ['/* Generated by generate.py - do not edit. */',
           f'#define FONT_BASE {FONT_BASE}', f'#define LANTERN_BASE {LANTERN_BASE}',
           f'#define NTILES {len(tiles)}', f'#define P1_N {len(p1)}', f'#define NMODE {len(MODES)}',
           f'#define Z80_IMAGE_LEN {len(code)}', f'#define SONG_LEN {len(song)}', f'#define SONG_LOOP {len(intro)}',
           'extern const u16 __far BASE2[];', 'extern const u16 __far P1_LIST[];', 'extern const u8 __far ZLUT[];',
           c_array('Z80_IMAGE', 'u8', list(code), 24), c_array('SONG', 'u8', list(song), 24),
           c_array('TILE_DATA', 'u16', words),
           c_array('BASE2', 'u16', base2, 20),
           c_array('P1_LIST', 'u16', p1_list, 12),
           c_array('ZLUT', 'u8', [int(v) * 2 for v in zl.ravel()], 32),
           c_array('PAL_BLOCKS', 'u16', [w for b in blocks for w in b], 12),
           c_array('MODE_BASE', 'u16', bases), c_array('MODE_LEN', 'u16', [m[1] for m in MODES]),
           c_array('LEVELS', 'u8', [v for l in lev for v in l], 32),
           c_array('PATH', 'u8', path(), 32),
           c_array('LANTERN', 'u16', lantern_tiles())]
    out.append('static const char __far *const NAMES[%d] = {%s};' % (len(MODES), ','.join(f'"{(m[0] + "        ")[:8]}"' for m in MODES)))
    tmp = HERE / 'src/assets.h.tmp'
    tmp.write_text('\n'.join(out) + '\n', encoding='ascii'); tmp.replace(HERE / 'src/assets.h')
    np.savez(HERE / 'build/generated.npz', c2=c2, c1=c1, zl=zl, cen=cen, blocks=np.array(blocks),
             bases=np.array(bases), levels=np.array(lev), path=np.array(path()))
    (HERE / 'build/generated.json').write_text(json.dumps(
        dict(tiles=len(tiles), p1_cells=len(p1), blocks=len(blocks), z80_bytes=len(code),
             intro_frames=ul['intro_frames'], loop_frames=ul['loop_frames'])), encoding='ascii')
    print(f'tiles {len(tiles)}  door cells {len(p1)}  blocks {len(blocks)}  Z80 {len(code)} bytes')


if __name__ == '__main__':
    main()
