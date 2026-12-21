"""monter.py - assemble une ROM.

    python monter.py --test <dossier du programme> <sortie.ngc> [--entree N] [--relais N]
        ROM de TEST d'une sequence seule : le socle de test la lance, affiche son resultat, et la relance.
        Le programme y est a SON adresse definitive : octet pour octet celui de la cartouche.
    python monter.py --rom FINAL <sortie.ngc> <image.bin>...
La sortie prend la plus petite taille de cartouche possible (512 Kio, 1 ou 2 Mio) ; refus d'ecraser dans livraison/."""
import argparse, hashlib, runpy, sys
from pathlib import Path
ICI = Path(__file__).resolve().parent
SOCLE = ICI.parent
sys.path.insert(0, str(ICI))
import plan  # noqa: E402


def monter(sortie, images, p, reglage, titre=b'NADIR', socle=None):
    sortie = Path(sortie).resolve()
    if 'livraison' in sortie.parts and sortie.exists():
        sys.exit(f'{sortie} existe deja : une ROM livree n\'est jamais reecrite')
    s = bytearray((socle or SOCLE / 'build/socle.bin').read_bytes())
    s[0x00:0x40] = (b' LICENSED BY SNK CORPORATION' + (0x200040).to_bytes(4, 'little') + b'\0\0\0\x10' + titre.ljust(12)).ljust(0x40, b'\0')
    assert s[0x40] == 0x1B and s[0x44] == 0x1B, 'table de sauts du socle'
    s[0x48:0x50] = bytes(reglage)
    pose = [(plan.SOCLE, bytes(s), 'socle')]
    for f in images:
        b = Path(f).read_bytes()
        assert b[:7] == b'NADIR1 ', f
        nom = b[7:24].decode().strip(); rang, base, taille = p[nom]
        assert int.from_bytes(b[24:28], 'little') == base + 0x40 and len(b) <= taille, f'{f} : pas bati pour ce plan'
        s[0x50 + rang * 4:0x54 + rang * 4] = (base + 0x40).to_bytes(4, 'little')
        pose.append((base, b, nom))
    pose[0] = (plan.SOCLE, bytes(s), 'socle'); pose.sort()
    for (a, b, n), (a2, _, n2) in zip(pose, pose[1:] + [(plan.FIN_ROM, b'', 'fin')]):
        assert a + len(b) <= a2, f'{n} recouvre {n2}'
    fin = pose[-1][0] + len(pose[-1][1]) - 0x200000
    T = next(t for t in (0x80000, 0x100000, 0x200000) if fin <= t - 0x10000)      # les 64 derniers Kio : sauvegarde et BIOS
    rom = bytearray(b'\xff' * T)
    for a, b, _ in pose:
        rom[a - 0x200000:a - 0x200000 + len(b)] = b
    sortie.parent.mkdir(parents=True, exist_ok=True)
    tmp = sortie.with_suffix('.tmp'); tmp.write_bytes(rom); tmp.replace(sortie)
    print(f'{sortie} : {T // 1024} Kio, SHA-1 {hashlib.sha1(rom).hexdigest()[:8]}')


if __name__ == '__main__':
    a = argparse.ArgumentParser()
    a.add_argument('--test'); a.add_argument('--rom'); a.add_argument('sortie'); a.add_argument('images', nargs='*')
    a.add_argument('--entree', type=int, default=0); a.add_argument('--relais', type=int, default=0)
    o = a.parse_args()
    if o.test:
        d = Path(o.test); nom = runpy.run_path(str(d / 'programme.py'))['PROGRAMME']
        p = plan.FINAL if nom in plan.FINAL else plan.L0
        monter(o.sortie, [d / 'build' / f'{nom}.bin'], p, [p[nom][0], o.entree, o.relais, 0, 0, 0, 0, 0], b'NADIR TEST')
    else:
        monter(o.sortie, o.images, getattr(plan, o.rom), [255, 0, 0, 0, 0, 0, 0, 0])
