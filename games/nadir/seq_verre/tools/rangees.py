"""Table des rangees du sol en perspective (« mode 7 ») : 256 caps x 32 rangees x (U0, V0, DU, DV), mots 8.8, soit 64 Kio.
Horizon a la ligne 80, camera a 24 texels, focale 80. Rangee j = lignes 88 + 2j et 89 + 2j, profondeur z = 24 * 80 / (89 + 2j - 80).
Les rangees j < 16 sont en unites de la carte LOINTAINE (1 texel = 2 x 2 du monde), donc divisees par 2.
Moteur issu des travaux R&D de Tixul."""
import math


def octets():
    rb = bytearray()
    for a in range(256):
        c, s = math.cos(2 * math.pi * a / 256), math.sin(2 * math.pi * a / 256)
        for j in range(32):
            z = 24 * 80 / (89 + 2 * j - 80); q = z / 80
            for v in (z * c - 79 * q * (-s), z * s - 79 * q * c, 2 * q * (-s), 2 * q * c):
                v = round(v * 256) & 0xFFFF
                if j < 16: v = round((v - 65536 if v >= 32768 else v) / 2) & 0xFFFF
                rb += v.to_bytes(2, 'little')
    return rb
