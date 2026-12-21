"""MODE7_FLUIDE - R&D 20/12/2026: render_fluide() = twin of the generated m7.asm (tools/gen_m7.py).

MODE7_LOD - R&D 20/12/2026. mode7_course + a LEVEL OF DETAIL per floor row: the far rows (hidden
in the fog) are drawn in 4x2-pixel blocks (40 samples per row instead of 80), from a second
texture copy at 0x250000 whose texels are stored c * 0x55 (one byte = 4 pixels); DU, DV doubled.
render_lod() is the Python twin of the new m7.asm. The rest is unchanged from MODE7_COURSE:

MODE7_COURSE - R&D 20/12/2026. A COMBINATION of three proven labs into a racing-game mock-up:
  - ../../3-rendering/mode7-floor      the rotating perspective floor (TLCS-900, asm in RAM, double buffer);
  - ../../1-per-line/two-dma-colours  two micro-DMA channels fed by the H-blank (Timer0 + Timer1 in cascade);
  - ../../5-z80/z80-music-player the music on the Z80 (ultralight player, ring fed in VBlank).
New: the two DMA channels give DEPTH for free:
  channel 0 (4 bytes/line) -> plane 1 palette 0 colours 1-2 (dark grass, road): fade to the fog
                              colour with the DISTANCE of each floor line;
  channel 1 (2 bytes/line) -> the BACKDROP colour 0x83E0: a sky gradient above the horizon,
                              the light grass (floor colour 0 = transparent) fading below.
The sky tiles are now transparent (colour 0), so the backdrop IS the sky.
A kart (16x16, 4 hardware sprites) sits on top, free of drawing cost.
The floor itself (texture, rows table, render) is imported unchanged from ../../3-rendering/mode7-floor.
Table entry e lands at the start of line e - 1 (entry 0 during line 198, before line 0): line y
shows entry min(151, y + 1) (see ../../1-per-line/two-dma-colours/measure.py).
Writes src/image.h, build/tex.bin, build/tex4.bin, build/rows.bin, build/generated.json.
"""
import json
import runpy
from pathlib import Path

HERE = Path(__file__).resolve().parent
M7 = runpy.run_path(str(HERE.parents[1] / '3-rendering/mode7-floor/generate.py'))
c_array = M7['c_array']
HORIZON_LINE = 88          # first floor line
FOG = (12, 13, 15)         # r, g, b of the fog / horizon sky
GRASS_DARK = (3, 6, 1)
ROAD = (7, 7, 7)
GRASS_LIGHT = (4, 10, 2)
SKY_TOP = (2, 4, 11)
FOG_MAX = 0.85


def rgb(c):
    r, g, b = c
    return (b << 8) | (g << 4) | r


def mix(a, b, f):
    return tuple(round(x + (y - x) * f) for x, y in zip(a, b))


def fog_of_line(y):
    """0 at the bottom of the screen, FOG_MAX at the first floor line (depth based)."""
    j = (y - HORIZON_LINE) // 2
    z = M7['HEIGHT'] * M7['FOCAL'] / (89 + 2 * j - M7['HORIZON'])
    z0 = M7['HEIGHT'] * M7['FOCAL'] / (89 + 2 * 31 - M7['HORIZON'])
    z1 = M7['HEIGHT'] * M7['FOCAL'] / (89 - M7['HORIZON'])
    return FOG_MAX * ((z - z0) / (z1 - z0)) ** 0.6


def line_colours(y, fog=True):
    """(colour 1, colour 2, backdrop) of plane 1 palette 0 for screen line y."""
    if y < HORIZON_LINE:
        f = min(1.0, y / 79)
        sky = mix(SKY_TOP, FOG, f) if fog else (4, 9, 13)
        return rgb(GRASS_DARK), rgb(ROAD), rgb(sky)
    f = fog_of_line(y) if fog else 0.0
    return rgb(mix(GRASS_DARK, FOG, f)), rgb(mix(ROAD, FOG, f)), rgb(mix(GRASS_LIGHT, FOG, f))


def tables(fog):
    """152 entries: entry e is shown on line e - 1 (entry 0 = line 0's colours, lands in VBlank)."""
    t0, t1 = [], []
    for e in range(152):
        c1, c2, back = line_colours(max(0, e - 1), fog)
        t0 += [c1, c2]; t1.append(back)
    return t0, t1


def sky_tiles():
    """Tile 1 = mountain top (left), 2 = top (right), 3 = body; colour 0 = transparent sky."""
    def tile(rows_):
        out = []
        for r in rows_:
            v = 0
            for ch in r:
                v = (v << 2) | int(ch)
            out.append(v)
        return out
    left = tile(['00000002', '00000022', '00000222', '00002222', '00022222', '00222222', '02222222', '22222222'])
    right = tile(['20000000', '22000000', '22200000', '22220000', '22222000', '22222200', '22222220', '22222222'])
    body = tile(['22222222', '22232222', '22222222', '22222232', '22222222', '23222222', '22222222', '22222222'])
    return left + right + body


KART = ['0000003333000000',
        '0000033333300000',
        '0000033223300000',
        '0000003333000000',
        '0000011111100000',
        '0000111111110000',
        '2201111111111022',
        '2211111111111122',
        '2211111111111122',
        '2201112222111022',
        '0001111111111000',
        '0111111111111110',
        '2211113333111122',
        '2211111111111122',
        '2201111111111022',
        '0000000000000000']


def kart_tiles():
    """4 tiles in sprite order: top-left, top-right, bottom-left, bottom-right."""
    out = []
    for ty in (0, 8):
        for tx in (0, 8):
            for r in range(8):
                v = 0
                for ch in KART[ty + r][tx:tx + 8]:
                    v = (v << 2) | int(ch)
                out.append(v)
    return out


LOD_OFS = 0x50000


def texture4():
    return bytes(b // 5 * 0x55 for b in M7['texture']())


def render_lod(tex, a, cu, cv, jl):
    """The 2560 bytes of the floor tiles as the LOD m7.asm writes them: rows j < jl in 4x2
    blocks (2 samples per tile row, step 2 DU / 2 DV, 16-bit wrap), the others as render()."""
    out = bytearray(M7['render'](tex, a, cu, cv))
    rows_ = M7['ROWS']
    for j in range(jl):
        u0, v0, du, dv = rows_[a * 32 + j]
        u, v = (cu + u0) & 0xFFFF, (cv + v0) & 0xFFFF
        du2, dv2 = (2 * du) & 0xFFFF, (2 * dv) & 0xFFFF
        line = (j & 3) * 4
        for g in range(20):
            s1 = tex[(v >> 8) * 256 + (u >> 8)] // 5 * 0x55
            u = (u + du2) & 0xFFFF; v = (v + dv2) & 0xFFFF
            s2 = tex[(v >> 8) * 256 + (u >> 8)] // 5 * 0x55
            u = (u + du2) & 0xFFFF; v = (v + dv2) & 0xFFFF
            base = ((j >> 2) * 20 + g) * 16 + line
            out[base + 1] = s1; out[base + 3] = s1
            out[base] = s2; out[base + 2] = s2
    return bytes(out)


def render_fluide(tex, a, cu, cv, jl, jl2, j0=0, j1=32, out=None):
    """Python twin of the generated m7.asm (MODE7_FLUIDE): rows j0..j1-1 of the 2560 floor bytes;
    rows j < jl2 in 8x2 blocks (1 sample per tile row, step 4 DU / 4 DV), j < jl in 4x2, else 2x2.
    Position P = (v << 16) | u and step D = (DV << 16) | DU added as ONE 32-bit number (as the asm)."""
    out = bytearray(2560) if out is None else out
    rows_ = M7['ROWS']
    M = 0xFFFFFFFF
    for j in range(j0, j1):
        u0, v0, du, dv = rows_[a * 32 + j]
        P = (((v0 << 16) | u0) + ((cv << 16) | cu)) & M
        D = (dv << 16) | du
        line = (j & 3) * 4
        if j < jl2:
            D = (4 * D) & M
        elif j < jl:
            D = (2 * D) & M

        def s():
            nonlocal P
            x = tex[(P >> 24) * 256 + ((P >> 8) & 255)]
            P = (P + D) & M
            return x
        for g in range(20):
            base = ((j >> 2) * 20 + g) * 16 + line
            if j < jl2:
                hi = lo = s() // 5 * 0x55
            elif j < jl:
                hi = s() // 5 * 0x55
                lo = s() // 5 * 0x55
            else:
                hi = ((s() << 4) | s()) & 0xFF
                lo = ((s() << 4) | s()) & 0xFF
            out[base] = lo; out[base + 1] = hi; out[base + 2] = lo; out[base + 3] = hi
    return out

def main():
    tex = M7['texture']()
    (HERE / 'build/tex4.bin').write_bytes(texture4())
    rb = bytearray()
    for r in M7['ROWS']:
        for v in r:
            rb += v.to_bytes(2, 'little')
    (HERE / 'build/tex.bin').write_bytes(tex)
    (HERE / 'build/rows.bin').write_bytes(bytes(rb))
    ul = json.loads((HERE.parents[2] / 'common/z80_player.json').read_text())
    z80 = bytes.fromhex(ul['z80_hex'])
    stream = json.loads((HERE.parents[2] / 'common/song_stream.json').read_text())
    intro, loop = bytes.fromhex(stream['intro']), bytes.fromhex(stream['loop'])
    song = intro + loop
    fog0, fog1 = tables(True)
    flat0, flat1 = tables(False)
    path = M7['PATH']
    out = ['/* Generated by generate.py - do not edit. */',
           f"#define FLOOR_BASE {M7['FLOOR_BASE']}", f"#define NTILES {M7['NTILES']}", '#define FONT_BASE 128',
           '#define KART_BASE 8',
           f"#define TEX_ADDR 0x{0x200000 + M7['TEX_OFS']:06X}UL", f"#define ROWS_ADDR 0x{0x200000 + M7['ROWS_OFS']:06X}UL",
           f"#define TEX4_ADDR 0x{0x200000 + LOD_OFS:06X}UL",
           f'#define NPATH {len(path)}',
           f'#define Z80_LEN {len(z80)}', f'#define SONG_LEN {len(song)}', f'#define SONG_LOOP {len(intro)}',
           c_array('PATH_A', 'u8', [p[0] for p in path]),
           c_array('PATH_U', 'u16', [p[1] for p in path]),
           c_array('PATH_V', 'u16', [p[2] for p in path]),
           c_array('SKY', 'u16', sky_tiles()),
           c_array('KART', 'u16', kart_tiles()),
           c_array('FOG0', 'u16', fog0), c_array('FOG1', 'u16', fog1),
           c_array('FLAT0', 'u16', flat0), c_array('FLAT1', 'u16', flat1),
           c_array('Z80_PROG', 'u8', list(z80), 24), c_array('SONG', 'u8', list(song), 24)]
    tmp = HERE / 'src/image.h.tmp'
    tmp.write_text('\n'.join(out) + '\n', encoding='ascii'); tmp.replace(HERE / 'src/image.h')
    (HERE / 'build/generated.json').write_text(json.dumps(
        {'fog0': fog0, 'fog1': fog1, 'flat0': flat0, 'flat1': flat1,
         'intro_frames': stream['intro_frames'], 'loop_frames': stream['loop_frames']}), encoding='ascii')
    print('floor colours with fog:', len(set(fog0) | set(fog1)), 'distinct')


if __name__ == '__main__':
    main()
