"""Bruitages ECHANTILLONNES d'ECLAT (8 kHz, octets signes, |s| <= 25 : 5 voix ne debordent jamais),
mixes par le TLCS-900 sur le DAC (labo labs/6-audio/pcm-mixer, synthese reprise de son
generate.py) -> src/pcm.h + build/bruitages.wav (pour les ecouter)."""
import math
import random
import struct
import wave
from pathlib import Path

HERE = Path(__file__).resolve().parent
RATE, AMP = 8000, 25


def sons():
    rnd = random.Random(5)
    out = {}
    n = int(0.09 * RATE); ph = 0.0; v = []
    for i in range(n):                                   # TIR : carre 1800 -> 700 Hz, tres court
        f = 1800 * (700 / 1800) ** (i / n); ph += f / RATE
        v.append((1 if (ph % 1) < 0.5 else -1) * (1 - i / n) * 0.6)
    out['TIR'] = v
    n = int(0.45 * RATE); lp = 0.0; v = []
    for i in range(n):                                   # BOUM : bruit filtre, decroissance
        lp += 0.3 * (rnd.uniform(-1, 1) - lp)
        v.append(max(-1, min(1, 2.4 * lp)) * math.exp(-5 * i / n))
    out['BOUM'] = v
    n = int(0.07 * RATE); v = []
    for i in range(n):                                   # TOUCHE : clic metallique
        v.append(rnd.uniform(-1, 1) * (1 - i / n) * (1 if (i // 6) % 2 else -0.5))
    out['TOUCHE'] = v
    n = int(1.1 * RATE); lp = 0.0; ph = 0.0; v = []
    for i in range(n):                                   # MORT : grosse explosion + grondement
        lp += 0.12 * (rnd.uniform(-1, 1) - lp)
        ph += (70 * math.exp(-2 * i / n) + 30) / RATE
        v.append(max(-1, min(1, 2.8 * lp + 0.4 * math.sin(2 * math.pi * ph))) * math.exp(-3 * i / n))
    out['MORT'] = v
    n = int(0.35 * RATE); v = []
    for i in range(n):                                   # VAGUE : arpege montant (nouvelle vague)
        f = (659, 784, 988, 1319)[min(3, i * 4 // n)]
        v.append((1 if (i * f / RATE) % 1 < 0.5 else -1) * 0.5 * (1 - i / n) ** 0.3)
    out['VAGUE'] = v
    return {k: [max(-AMP, min(AMP, round(AMP * x))) for x in s] for k, s in out.items()}


def main():
    s = sons()
    data, ofs, lens, defs = [], [], [], []
    for i, (k, v) in enumerate(s.items()):
        ofs.append(len(data)); lens.append(len(v)); data += [x & 255 for x in v]
        defs.append(f'#define PCM_{k} {i}')
    body = ',\n'.join(','.join(str(x) for x in data[i:i + 32]) for i in range(0, len(data), 32))
    out = ['/* Genere par pcm.py - ne pas editer. */', '#define PCM_TREG 6', '#define BLOCK 160'] + defs + [
        f'static const u8 __far PCM_DATA[{len(data)}] = {{\n{body}\n}};',
        'static const u32 __far PCM_OFS[] = {' + ','.join(map(str, ofs)) + '};',
        'static const u16 __far PCM_LEN[] = {' + ','.join(map(str, lens)) + '};']
    p = HERE / 'src' / 'pcm.h'
    tmp = p.with_suffix('.tmp'); tmp.write_text('\n'.join(out) + '\n', encoding='ascii'); tmp.replace(p)
    with wave.open(str(HERE / 'build' / 'bruitages.wav'), 'wb') as w:
        w.setnchannels(1); w.setsampwidth(1); w.setframerate(RATE)
        for v in s.values():
            w.writeframes(bytes((128 + 4 * x) & 255 for x in v) + bytes([128]) * 2000)
    print(f'pcm.h : {len(data)} octets ({len(data) / RATE:.2f} s de son)')


if __name__ == '__main__':
    main()
