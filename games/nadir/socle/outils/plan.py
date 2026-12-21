"""plan.py - LE plan de la cartouche NADIR (2 Mio, 0x200000..0x3FFFFF).
Un programme a le droit d'ecrire de base a base + taille, par blocs de 64 Kio ; entree = base + 0x40."""
K = 1024
SOCLE = 0x200000
FINAL = {                     # nom : (rang dans la table du socle, base, taille)
    'station':   (0, 0x230000, 128 * K),
    'verre':     (1, 0x250000, 448 * K),
    'vol':       (2, 0x2F0000, 1024 * K),
    'heliostat': (3, 0x2C0000, 192 * K),
}
TAILLE_SOCLE = 192 * K
L0 = {}                       # autres plans de montage : aucun
SAUVEGARDE = (0x3F8000, 0x3FC000)      # blocs flash 32 et 33 (2 x 8 Kio) : journal a deux banques
BIOS_FLASH = (0x3FC000, 0x400000)      # bloc 34 : au BIOS
FIN_ROM = 0x3F0000                     # aucun programme au-dela (bloc 31, 32 Kio : reserve)


def verifier(plan, taille_socle):
    z = [('socle', SOCLE, taille_socle)] + [(n, b, t) for n, (_, b, t) in plan.items()]
    z.sort(key=lambda x: x[1])
    for (n, b, t), (n2, b2, _) in zip(z, z[1:] + [('fin', FIN_ROM, 0)]):
        assert b & 0xFFFF == 0, n
        assert b + t <= b2, f'{n} deborde sur {n2}'


verifier(FINAL, TAILLE_SOCLE)
