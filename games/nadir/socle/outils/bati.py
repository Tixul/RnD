"""bati.py - construit UN programme NADIR (ou le socle) avec la chaine Toshiba.

    python socle/outils/bati.py <dossier du programme>

Le dossier contient programme.py :
    PROGRAMME = 'station'                       # nom dans plan.py
    SOURCES   = ['src/main.c', 'src/win.asm']   # C et assembleur ; entree et sortie sont ajoutees d'office
    DONNEES   = [('build/tex.bin', 0x10000)]    # fichiers poses a base + decalage (multiples de 64 Kio : texture alignee)
    LCF       = 'ngpc.lcf'                      # facultatif : modele propre (code chaud en RAM) ; @BASE@ @ENTREE@ @LONGUEUR@
    OPTIONS   = ['-DXXX']                       # facultatif, pour cc900
Le C recoit -DNADIR_BASE=0x......UL. Sorties : build/<nom>.bin (image a poser a la base), build/<nom>.map, build/lien/.
La bibliotheque libre lib/ngpcraft.lib (division longue...) est liee en dernier : elle ne fournit que ce qui est appele.
Tout objet est recompile a chaque fois (cc900 ne donne pas de dependances) : quelques secondes."""
import hashlib, os, re, runpy, shutil, subprocess, sys
from pathlib import Path
ICI = Path(__file__).resolve().parent
SOCLE = ICI.parent
sys.path.insert(0, str(ICI))
import plan  # noqa: E402
THOME = os.environ.setdefault('THOME', 'C:\\t900')              # dossier de la chaine Toshiba
BIN = Path(THOME) / 'BIN'


def outil(nom, args, cwd):
    r = subprocess.run([str(BIN / f'{nom}.exe'), *map(str, args)], cwd=str(cwd), capture_output=True, text=True, errors='replace')
    sortie = (r.stdout + r.stderr).strip()
    if r.returncode or re.search(r'\b(error|fatal)\b', sortie, re.I):
        print(sortie); sys.exit(f'ECHEC {nom} {args[-1]}')
    if re.search('warning', sortie, re.I):
        print(sortie)


def lire_s24(p):
    m = {}
    for l in p.read_text().split():
        if l[:2] == 'S2':
            n = int(l[2:4], 16); a = int(l[4:10], 16); d = bytes.fromhex(l[10:10 + (n - 4) * 2])
            assert (sum(bytes.fromhex(l[2:])) & 255) == 255, 'somme S24'
            m[a] = d
    return m


def objet(src, dst, options):
    dst.parent.mkdir(parents=True, exist_ok=True)
    t = re.sub(rb'\r?\n', b'\r\n', src.read_bytes())        # asm900 et cc900 veulent du CRLF : copie de travail
    if src.suffix == '.asm':
        w = dst.with_suffix('.asm'); w.write_bytes(t)
        dst.unlink(missing_ok=True)
        outil('asm900', ['-g', w.name], w.parent)
    else:
        dst.unlink(missing_ok=True)
        outil('cc900', ['-c', '-O3', f'-I{src.parent}', f'-I{SOCLE / "commun"}', '-Nb2', *options, src, '-o', dst], BIN)
    assert dst.exists(), dst


def bati(dossier):
    d = Path(dossier).resolve()
    c = runpy.run_path(str(d / 'programme.py'))
    nom = c['PROGRAMME']
    if nom == 'socle':
        base, taille = plan.SOCLE, c.get('TAILLE', plan.TAILLE_SOCLE); srcs = []
    else:
        _, base, taille = plan.FINAL.get(nom) or plan.L0[nom]
        srcs = [SOCLE / 'commun/nadir_prog.asm']
    srcs += [d / s for s in c['SOURCES']]
    if nom != 'socle':
        srcs.append(SOCLE / 'commun/nadir_fin.asm')
    donnees = sorted(((d / f, o) for f, o in c.get('DONNEES', [])), key=lambda x: x[1])
    lib = donnees[0][1] if donnees else taille
    lien = d / 'build/lien'; lien.mkdir(parents=True, exist_ok=True)
    opts = [f'-DNADIR_BASE=0x{base:06X}UL', *c.get('OPTIONS', [])]
    objs = []
    for s in srcs:
        o = lien / (s.stem + '.rel'); assert o not in objs, f'deux sources du meme nom : {s.stem}'
        objet(s, o, opts); objs.append(o)
    lcf = (d / c['LCF'] if 'LCF' in c else SOCLE / 'commun/programme.lcf').read_text()
    for k, v in (('@BASE@', base), ('@ENTREE@', base + 0x40), ('@LONGUEUR@', lib - 0x40)):
        lcf = lcf.replace(k, f'0x{v:06X}')
    (lien / 'programme.lcf').write_text(lcf)
    for e in ('abs', 's24', 'map'):
        (lien / f'{nom}.{e}').unlink(missing_ok=True)
    outil('tulink', ['-la', '-o', f'{nom}.abs', 'programme.lcf', *[o.name for o in objs], SOCLE / 'lib/ngpcraft.lib'], lien)
    outil('tuconv', ['-Fs24', f'{nom}.abs'], lien)
    img = bytearray(b'\xff' * taille); fin = 0
    for a, b in lire_s24(lien / f'{nom}.s24').items():
        o = a - base
        assert 0x40 <= o and o + len(b) <= lib, f'code hors de sa place : {a:#x}'
        img[o:o + len(b)] = b; fin = max(fin, o + len(b))
    code = fin
    for f, o in donnees:
        b = f.read_bytes()
        assert o >= fin and o + len(b) <= taille, f'{f.name} chevauche ou deborde'
        img[o:o + len(b)] = b; fin = o + len(b)
    if nom != 'socle':                                       # etiquette du programme (0x00..0x3F)
        img[0:0x40] = (b'NADIR1 ' + nom.encode().ljust(17) + (base + 0x40).to_bytes(4, 'little') + fin.to_bytes(4, 'little')).ljust(0x40, b'\0')
    out = d / 'build' / f'{nom}.bin'
    tmp = out.with_suffix('.tmp'); tmp.write_bytes(img[:fin]); tmp.replace(out)
    shutil.copyfile(lien / f'{nom}.map', d / 'build' / f'{nom}.map')
    print(f'{nom} : base {base:#x}, code + constantes {code} o, image {fin} / {taille} o, SHA-1 {hashlib.sha1(img[:fin]).hexdigest()[:8]}')
    return out


if __name__ == '__main__':
    for a in sys.argv[1:]:
        bati(a)
