"""NADIR - outil de composition. Sortie au format EXACT de son.inc (lecteur Z80 ultraleger) :
chaque image = [longueur][0x40|n, n octets -> 0x4000 (droite)][0x01|n, n octets -> 0x4001 (gauche)].
son_labo.py et son.inc : issu des travaux R&D de Tixul.

Partition : 'A4:3 E5:3 -:2' (note:duree en pas) ; '=' tient ; suffixe '!' = timbre PING ; batterie 'K S H -'.
Le WAV est rendu en RELISANT les octets encodes (pas la partition) : ce qu'on entend est ce que la puce recevra.
"""
import wave
from pathlib import Path

import numpy as np
import son_labo as L

FPS, SR, SUR = 60, 48000, 4
MIN_HZ = L.PSG_CLK / (32 * 1023)


class Timbre:
    def __init__(self, env, vib=0, vib_t=18, coupe=2, pan=(0, 0)):
        self.env, self.vib, self.vib_t, self.coupe, self.pan = env, vib, vib_t, coupe, pan


PING = Timbre([5, 6, 7, 8, 8, 9, 9, 10, 10, 11, 11, 12, 12, 13, 14, 15], coupe=0)
BATT = {'K': (6, [2, 5, 9, 13, 15]), 'S': (4, [4, 5, 7, 9, 11, 13, 14, 15]), 'H': (4, [9, 13, 15]),
        'k': (6, [7, 10, 13, 15])}


def hz(note):
    return L.PSG_CLK / (32 * L.diviseur(note))


def jetons(seq):
    return [(t.split(':')[0], int(t.split(':')[1])) for t in seq.split()]


def pas(seq):
    return sum(d for _, d in jetons(seq))


def voix(seq, ch, timbre, T):
    """-> liste d'images ; une image = [(droite, gauche)] : octets de ton communs, volumes par cote."""
    out, etat = [], None
    for n, d in jetons(seq):
        d *= T
        tb = PING if n.endswith('!') else timbre
        n = n.rstrip('!')
        if n != '-':
            f = 440 * 2 ** ((12 * (int(n[-1]) + 1) + L.NOTES[n[:-1]] - 69) / 12)
            assert f >= MIN_HZ, f'{n} trop grave pour le PSG ({f:.1f} Hz < {MIN_HZ:.1f})'
            base = L.diviseur(n)
        dernier = None
        for i in range(d):
            dr, ga = [], []
            if n == '-':
                v = (15, 15)
            else:
                dv = base
                if tb.vib and i >= tb.vib_t:
                    dv += [0, 1, 1, 0, -1, -1][(i // 2) % 6] * max(1, round(base * tb.vib / 1000))
                if dv != dernier:
                    dr += L.ton(ch, dv); ga += L.ton(ch, dv); dernier = dv
                a = tb.env[min(i, len(tb.env) - 1)]
                v = tuple(min(15, a + p) for p in tb.pan)
                if tb.coupe and i >= d - tb.coupe and d > 6:
                    v = (15, 15)
            if v != etat:
                dr += L.vol(ch, v[0]); ga += L.vol(ch, v[1]); etat = v
            out.append((dr, ga))
    return out


def batterie(seq, T):
    out, etat = [], 15
    for n, d in jetons(seq):
        mode, env = BATT.get(n, (None, [15]))
        for i in range(d * T):
            b, v = [], env[min(i, len(env) - 1)]
            if i == 0 and mode is not None:
                b.append(0xE0 | mode)
            if v != etat:
                b += L.vol(3, v); etat = v
            out.append((b, b))
    return out


def mixe(*pistes):
    assert len({len(p) for p in pistes}) == 1, [len(p) for p in pistes]
    return [(sum((p[i][0] for p in pistes), []), sum((p[i][1] for p in pistes), [])) for i in range(len(pistes[0]))]


def encode(images, boucle=0):
    """-> (octets, octet de boucle, debut de chaque image). La reprise de boucle est verifiee par controle.py."""
    data, debuts = [], []
    for dr, ga in images:
        e = []
        if dr:
            e += [0x40 | len(dr)] + dr
        if ga:
            e += [len(ga)] + ga
        assert len(dr) < 64 and len(ga) < 64
        debuts.append(len(data))
        data += [len(e)] + e
    assert len(data) < 65536
    return data, debuts[boucle], debuts


def decode(data):
    """Relit les octets encodes, comme le Z80 -> par image (periodes, attenuations droite/gauche, mode bruit)."""
    p, per, vol, mode, lat = 0, [1, 1, 1], [[15] * 4, [15] * 4], 4, [0, 0]
    etats = []
    while p < len(data):
        n = data[p]; q = p + 1; fin = q + n; neuf = False
        while q < fin:
            k = data[q] & 63; cote = 0 if data[q] & 64 else 1; q += 1
            for b in data[q:q + k]:
                if b & 128:
                    lat[cote] = (b >> 4) & 7
                    r = lat[cote]
                    if r & 1:
                        vol[cote][r >> 1] = b & 15
                    elif r == 6:
                        mode = b & 7; neuf = True
                    else:
                        per[r >> 1] = (per[r >> 1] & 0x3F0) | (b & 15)
                else:
                    per[lat[cote] >> 1] = (per[lat[cote] >> 1] & 15) | ((b & 63) << 4)
            q += k
        etats.append((tuple(per), tuple(vol[0]), tuple(vol[1]), mode, neuf))
        p = fin
    return etats


def rendu(etats, voies=(0, 1, 2, 3)):
    sr = SR * SUR; n = sr // FPS
    out = np.zeros((len(etats) * n, 2), np.float32)
    ph = [0.0] * 3; reg = 0x4000; reste = 0.0
    for i, (per, vd, vg, mode, neuf) in enumerate(etats):
        s = np.zeros((n, 2), np.float32)
        for c in range(3):
            f = L.PSG_CLK / (32 * max(1, per[c])) / sr
            t = ph[c] + f * np.arange(n)
            ph[c] = (ph[c] + f * n) % 1.0
            if c in voies and min(vd[c], vg[c]) < 15:
                w = np.where((t % 1.0) < .5, 1.0, -1.0)
                for k, v in enumerate((vg[c], vd[c])):
                    s[:, k] += w * (0 if v == 15 else 10 ** (-v / 10))
        if 3 in voies and min(vd[3], vg[3]) < 15:
            if neuf:
                reg = 0x4000
            pas_ = L.PSG_CLK / (512 << (mode & 3)) / sr
            idx = (reste + pas_ * np.arange(n)).astype(int); reste = (reste + pas_ * n) % 1.0
            bits = []
            for _ in range(idx[-1] + 1):
                bits.append(1.0 if reg & 1 else -1.0)
                reg = (reg >> 1) | (((reg ^ (reg >> 1)) & 1) << 14)
            w = np.array(bits)[idx]
            for k, v in enumerate((vg[3], vd[3])):
                s[:, k] += w * (0 if v == 15 else 10 ** (-v / 10))
        out[i * n:(i + 1) * n] = s
    return out.reshape(-1, SUR, 2).mean(1) / 4


def ecrit_wav(path, x):
    tmp = Path(str(path) + '.tmp')
    with wave.open(str(tmp), 'wb') as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((np.clip(x, -1, 1) * 32000).astype('<i2').tobytes())
    tmp.replace(path)
