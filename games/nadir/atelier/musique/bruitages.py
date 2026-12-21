"""NADIR - bruitages. VOL : echantillons 8 kHz stereo (mot = 2 octets non signes, centre 0x80). STATION : PSG, voix 2 + bruit, format son.inc.
    python -B bruitages.py -> sortie/pcm_vol.bin, pcm_vol.h, sfx_station.py (liste prete pour son.ecrit_h), WAV, bruitages.json. JAMAIS ecoutes a l'oreille."""
import json, math, random, wave
from pathlib import Path
import numpy as np
import son_labo as S
import nadir_son as N
I = Path(__file__).resolve().parent / 'sortie'; SR = 8000
R = np.random.RandomState(7)
t_ = lambda s: np.arange(int(s * SR)) / SR
def balaye(f0, f1, s, forme='sin', k=1.0):
    t = t_(s); f = f0 * (f1 / f0) ** ((t / s) ** k); p = np.cumsum(f) / SR
    return np.sin(2 * np.pi * p) if forme == 'sin' else np.where(p % 1 < .5, 1., -1.) if forme == 'carre' else 2 * (p % 1) - 1
def bruit(s, bas=None, haut=None):
    x = R.uniform(-1, 1, int(s * SR)); F = np.fft.rfft(x); f = np.fft.rfftfreq(len(x), 1 / SR)
    if bas: F[f < bas] = 0
    if haut: F[f > haut] = 0
    x = np.fft.irfft(F, len(x)); return x / abs(x).max()
dec = lambda s, k: np.exp(-k * t_(s))
def verre(s, parts, k):   # eclats : partiels aigus qui sonnent chacun a son moment
    t = t_(s); x = np.zeros(len(t))
    for f, a, g in parts: u = np.clip(t - a, 0, None); x += g * (t >= a) * np.sin(2 * np.pi * f * u) * np.exp(-k * u)
    return x


def vol():
    d = {}
    s = .13; d['TIR'] = (.6 * balaye(1500, 420, s) + .25 * balaye(3000, 840, s)) * dec(s, 16) + .18 * bruit(s, 1500) * dec(s, 60)     # froid, bref : revient 8 fois par seconde
    s = .62; t = t_(s); d['VISE'] = balaye(330, 1320, s, k=1.5) * (.35 + .65 * t / s) * (.72 + .28 * np.sign(np.sin(2 * np.pi * np.cumsum(9 + 22 * t / s) / SR)))   # la montee : pulsation qui s'accelere
    s = .34; d['RAYON'] = (.55 * balaye(1900, 1500, s, 'scie') + .45 * bruit(s, 1200)) * dec(s, 9)                                  # claque puis gresille
    s = .55; h = random.Random(3); d['BRISE'] = verre(s, [(h.uniform(1500, 3700), h.uniform(0, .22) ** 1.3, h.uniform(.3, .9)) for _ in range(16)], 26) + .9 * bruit(s, 1800) * dec(s, 38)
    s = .25; g = np.repeat(R.uniform(0, 1, 50) ** 3, SR // 200)[:int(s * SR)]; d['GRESILLE'] = bruit(s, 1400) * g + .12 * balaye(2600, 2600, s) * g          # se rejoue en boucle tant qu'on est au soleil
    s = .5; d['TOUCHE'] = balaye(760, 170, s, 'carre') * dec(s, 9) * .7 + 1.1 * bruit(s, 350, 2200) * dec(s, 14) + .6 * verre(s, [(431, 0, 1), (689, .01, .9), (1130, 0, .6)], 9)               # tole
    s = .9; d['RELAIS'] = verre(s, [(440, 0, .6), (880, 0, .2), (659.26, .13, .6), (1318.5, .13, .2), (523.25, .26, .6), (1046.5, .26, .25)], 6)                # A4 E5 C5 : tete du theme de Nour
    s = .26; d['BALISE'] = verre(s, [(880, 0, .7), (1318.5, .07, .8), (2637, .07, .2)], 13)                                                             # balise ordinaire : quinte breve
    s = 1.7; t = t_(s); d['PERDU'] = sum(g * (t >= a) * np.sin(2 * np.pi * f * (1 - .035 * np.clip(t - a, 0, 1)) * np.clip(t - a, 0, None)) * np.exp(-k * np.clip(t - a, 0, None)) for f, a, g, k in ((440, 0, .6, 6), (880, 0, .25, 6), (293.7, .3, .6, 6), (587.3, .3, .3, 6), (349.2, .6, .6, 5), (698.5, .6, .3, 5), (329.6, .85, .7, 2.6), (659.3, .85, .4, 2.6), (622.3, .85, .3, 2.6)))   # le theme retourne, qui s'enfonce
    s = .3; t = t_(s); d['PAROI'] = .8 * balaye(587, 587, s, 'carre') * ((t % .1) < .055)                                                         # trois coups secs, graves par rapport a VISE
    eff = dict(TIR=17, VISE=24, RAYON=33, BRISE=30, GRESILLE=15, TOUCHE=38, RELAIS=26, BALISE=22, PERDU=27, PAROI=30); o = {}
    for n in ('BALISE', 'PERDU'): d[n] = d.pop(n)          # a la fin : les numeros deja donnes ne bougent pas
    for n, x in d.items():
        x = x - x.mean(); m = min(16, len(x) // 8); x[-4 * m:] *= np.linspace(1, 0, 4 * m); x[:8] *= np.linspace(0, 1, 8)
        g = eff[n] / (x ** 2).mean() ** .5; y = x * g; y = 112 * np.tanh(y / 112); o[n] = np.rint(y).astype(int); o[n][-1] = 0
    return o


def station():
    d, P, V = S.diviseur, S.ton, S.vol; fin = [V(2, 15) + V(3, 15)]
    b = lambda m, vs: [([0xE0 | m] if i == 0 else []) + V(3, v) for i, v in enumerate(vs)]
    j = lambda a, c: [x + y for x, y in zip(a + [[]] * max(0, len(c) - len(a)), c + [[]] * max(0, len(a) - len(c)))]
    tn = lambda notes, vs: [(P(2, d(n)) if n else []) + V(2, v) for n, v in zip(notes, vs)]
    gr = []; h = random.Random(5)
    for i in range(96): v = round(3 + 6 * abs(math.sin(i * .21)) + h.uniform(0, 1.5)); gr.append(([0xE5] if i == 0 else []) + V(3, min(12, v)) + (P(2, d('E4') + h.randint(-30, 30)) if i % 3 == 0 else []) + (V(2, 9 + (i // 8) % 3) if i % 8 == 0 else []))
    return [('PAS', b(5, [5, 8, 11, 13]) + fin), ('LAMPE', j(tn(['B6'], [6]) + [V(2, 11)], b(4, [9, 13])) + fin),
        ('REVEIL', j(S.glisse(2, d('G3'), d('D5'), 34, 9, 3), b(6, [12] * 6 + [10] * 6)) + tn(['A5'] * 6, [2, 3, 5, 7, 10, 13]) + fin),
        ('TIC', tn(['E6'], [6]) + [V(2, 12)] + fin),
        ('FUSIBLE', j(tn(['A4', '', '', '', 'E5', '', '', '', 'A5'] + [''] * 11, [3, 4, 5, 7, 3, 4, 5, 7, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13]), b(4, [8, 12, 15])) + fin),
        ('SAS', j(S.glisse(2, d('E4'), d('A4'), 40, 7, 11), b(4, [3, 4, 5, 6, 7, 8, 8, 9, 9, 10, 10, 11, 11, 12, 12, 13] + [13] * 20 + [4, 7, 10, 13])) + b(6, [3, 6, 9, 12]) + fin),
        ('AUBE', gr + fin)]


def mesure(x, sr):
    F = abs(np.fft.rfft(x * np.hanning(len(x)))) ** 2; f = np.fft.rfftfreq(len(x), 1 / sr); c = np.cumsum(F) / F.sum(); q = lambda p: int(f[np.searchsorted(c, p)])
    return dict(duree_ms=round(1000 * len(x) / sr), crete=round(float(abs(x).max()), 3), efficace_dB=round(20 * math.log10((x ** 2).mean() ** .5 + 1e-9), 1), dominante_Hz=int(f[F.argmax()]), energie_10_90_Hz=[q(.1), q(.9)], hors_300_3500_pct=round(100 * float(F[(f < 300) | (f > 3500)].sum() / F.sum())))


def wav(nom, x, sr):
    with wave.open(str(I / nom), 'wb') as w: w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr); w.writeframes((np.clip(x, -1, 1) * 32000).astype('<i2').tobytes())


if __name__ == '__main__':
    v = vol(); m = {}; at, blob, h = 0, b'', ['/* Genere par nadir/atelier/musique/bruitages.py - ne pas editer. 8 kHz stereo, meme format que pcm.bin ; positions et longueurs en MOTS */']; pos, lg, suite = [], [], []
    for i, (n, x) in enumerate(v.items()):
        w = (x + 128).astype('<u2'); blob += (w | w << 8).astype('<u2').tobytes(); h.append(f'#define PCM_{n} {i}'); pos.append(at); lg.append(len(x)); at += len(x); m['VOL ' + n] = dict(mesure(x / 128, SR), octets=2 * len(x)); suite += [x / 128, np.zeros(2400)]
    assert at < 65536; h += [f'static const u16 __far PCM_AT[] = {{{",".join(map(str, pos))}}};', f'static const u16 __far PCM_LEN[] = {{{",".join(map(str, lg))}}};']
    (I / 'pcm_vol.bin').write_bytes(blob); (I / 'pcm_vol.h').write_text('\n'.join(h) + '\n', encoding='ascii'); wav('bruitages_vol.wav', np.concatenate(suite), SR)
    st = station(); suite = []; tot = 0
    for n, im in st:
        e = S.sfx(im); tot += len(e); et = N.decode(sum(([len(q)] + q for q in map(S.encode_image, im)), [])); x = N.rendu(et).mean(1); m['STATION ' + n] = dict(mesure(x, N.SR), octets=len(e), images=len(im), octets_par_image_max=max(len(S.encode_image(q)) for q in im)); suite += [x, np.zeros(N.SR // 3)]
        assert et[-1][1][2] == et[-1][1][3] == 15, n                       # tout est coupe a la fin
    wav('bruitages_station.wav', np.concatenate(suite), N.SR)
    (I / 'sfx_station.py').write_text('"""Genere par bruitages.py : bruitages PSG de la station, images d\'octets, a passer a son.ecrit_h(..., bruitages=SFX)."""\nSFX = [\n' + ''.join(f'    {q!r},\n' for q in st) + ']\n', encoding='ascii')
    (I / 'bruitages.json').write_text(json.dumps(m, indent=1)); print('vol', len(blob), 'octets ; station', tot, 'octets')
    for k, q in m.items(): print(f'{k:18}', q)
