"""SPECTRE - sons ECHANTILLONNES joues par le DAC (labo labs/6-audio/dac-stream) -> src/pcm.h
(+ build/*.wav pour ecouter sur PC). Tout est SYNTHETISE ici (aucun enregistrement) :
  - GEMISSEMENT du fantome « ouuuh » (1,6 s), en 3 versions stereo : GAUCHE, CENTRE, DROITE ;
    le jeu choisit selon la position du fantome a l'ecran ;
  - RIRE « ha ha ha ha » (vous etes touche), au centre ;
  - BANNI : carillon + souffle qui monte (fantome chasse).
Format du labo : 8 kHz, 8 bits non signes (0x80 = silence), un MOT par echantillon : octet haut =
0xA3 (GAUCHE selon la doc officielle), octet bas = 0xA2 (droite). Se termine sur 64 silences."""
import math
import random
import wave
from pathlib import Path

HERE = Path(__file__).resolve().parent
RATE = 8000
TREG = 6                                   # Timer2 : phiT1 48 kHz / 6 = 8 kHz (mesure console)


def formant(f, F, bw):
    return 1.0 / (1.0 + ((f - F) / bw) ** 2)


def voyelle(f0s, formants, souffle, rnd):
    """f0s = frequence par echantillon -> signal (harmoniques ponderees par les formants)."""
    out, ph = [], 0.0
    lp = 0.0
    for f0 in f0s:
        ph += 2 * math.pi * f0 / RATE
        v = 0.0
        for k in range(1, 12):
            fk = k * f0
            if fk > RATE / 2 - 200:
                break
            a = sum(formant(fk, F, bw) * g for F, bw, g in formants) / k ** 0.6
            v += a * math.sin(k * ph)
        lp += 0.15 * (rnd.uniform(-1, 1) - lp)
        out.append(v + souffle * lp)
    return out


def enveloppe(sig, att, rel):
    n = len(sig)
    a, r = int(att * RATE), int(rel * RATE)
    return [s * min(1.0, i / a if a else 1.0, (n - i) / r if r else 1.0) for i, s in enumerate(sig)]


def echo(sig, d, g):
    out = list(sig) + [0.0] * d
    for i in range(len(sig)):
        out[i + d] += g * sig[i]
    return out


def normalise(sig, amp=100):
    m = max(abs(s) for s in sig) or 1.0
    return [max(0, min(255, round(128 + amp * s / m))) for s in sig]


def gemissement(rnd):
    n = int(1.6 * RATE)
    f0s = []
    for i in range(n):
        t = i / RATE
        base = 330 * (190 / 330) ** (t / 1.6)
        f0s.append(base * (1 + 0.04 * math.sin(2 * math.pi * 5.5 * t)))
    ou = [(320, 90, 1.0), (800, 120, 0.35)]
    a = voyelle(f0s, ou, 0.25, rnd)
    b = voyelle([f * 1.007 for f in f0s], ou, 0.0, rnd)
    sig = enveloppe([x + 0.7 * y for x, y in zip(a, b)], 0.3, 0.6)
    return echo(sig, 1200, 0.35)


def rire(rnd):
    sig = []
    for k in range(4):
        n = int(0.16 * RATE)
        f0 = 420 - 35 * k
        f0s = [f0 * (1 - 0.15 * i / n) for i in range(n)]
        v = voyelle(f0s, [(750, 120, 1.0), (1200, 150, 0.5)], 0.2, rnd)
        h = int(0.03 * RATE)
        for i in range(h):
            v[i] = v[i] * i / h + rnd.uniform(-0.6, 0.6) * (1 - i / h)
        sig += enveloppe(v, 0.01, 0.06) + [0.0] * int(0.06 * RATE)
    return echo(sig, 900, 0.3)


def banni(rnd):
    n = int(0.7 * RATE)
    sig, lp, bp = [], 0.0, 0.0
    for i in range(n):
        t = i / RATE
        v = sum(math.sin(2 * math.pi * f * t) * math.exp(-t * d) for f, d in ((1046, 4), (1318, 5), (1568, 6)))
        c = 0.05 + 0.5 * t / 0.7
        lp += c * (rnd.uniform(-1, 1) - lp)
        bp = lp - bp * 0.5
        sig.append(0.6 * v + 0.8 * bp * (1 - t / 0.7))
    return enveloppe(sig, 0.005, 0.15)


def stereo(s8, gl, gr):
    out = []
    for s in s8 + [128] * 64:
        l = round(128 + gl * (s - 128))
        r = round(128 + gr * (s - 128))
        out.append((l << 8) | r)
    return out


def ecrit_wav(path, words):
    with wave.open(str(path), 'wb') as w:
        w.setnchannels(2); w.setsampwidth(1); w.setframerate(RATE)
        w.writeframes(bytes(b for x in words for b in (x >> 8, x & 255)))


def main():
    rnd = random.Random(8)
    g = normalise(gemissement(rnd), 100)
    r = normalise(rire(rnd), 105)
    b = normalise(banni(rnd), 95)
    sons = {'WAIL_L': stereo(g, 1.0, 0.3), 'WAIL_C': stereo(g, 1.0, 1.0), 'WAIL_R': stereo(g, 0.3, 1.0),
            'RIRE': stereo(r, 1.0, 1.0), 'BANNI': stereo(b, 1.0, 1.0)}
    out = ['/* Genere par pcm_spectre.py - ne pas editer. */', f'#define PCM_TREG {TREG}']
    (HERE / 'build').mkdir(exist_ok=True)
    for nom, w in sons.items():
        out.append(f'#define PCM_{nom}_N {len(w)}')
        body = ',\n'.join(','.join(str(v) for v in w[i:i + 24]) for i in range(0, len(w), 24))
        out.append(f'static const u16 __far PCM_{nom}[{len(w)}] = {{\n{body}\n}};')
        ecrit_wav(HERE / 'build' / f'{nom.lower()}.wav', w)
        print(nom, len(w), 'mots', f'{len(w) / RATE:.2f} s')
    tmp = HERE / 'src' / 'pcm.h.tmp'
    tmp.write_text('\n'.join(out) + '\n', encoding='ascii')
    tmp.replace(HERE / 'src' / 'pcm.h')


if __name__ == '__main__':
    main()
