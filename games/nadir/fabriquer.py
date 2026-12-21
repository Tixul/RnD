"""Fabrique NADIR.

    python fabriquer.py                       toute la cartouche -> NADIR.ngc
    python fabriquer.py verre heliostat       seulement ces programmes -> seq_*/build/*.bin
    python fabriquer.py --dessins             refait d'abord les donnees de l'atelier (images, musiques, bruitages) depuis leurs scripts

Il faut Python 3 avec numpy et Pillow, et la chaine C Toshiba du TLCS-900 (cc900, asm900, tulink, tuconv), non fournie :
la variable d'environnement THOME donne son dossier, celui qui contient BIN (par defaut C:\\t900)."""
import os, shutil, subprocess, sys
from pathlib import Path
R = Path(__file__).resolve().parent
SORTIE = 'NADIR.ngc'
PROGRAMMES = {                                  # nom : (dossier, scripts a lancer avant et apres la compilation)
    'station': ('seq_station', ['lum_station.py', 'gfx_station.py', 'z80_station.py', 'son_station.py'], []),
    'verre': ('seq_verre', ['gen_verre.py', 'tools/gen_m7.py'], ['controle.py']),
    'vol': ('seq_vol', ['outils/make_data.py', 'outils/gen_vox.py'], []),
    'heliostat': ('seq_heliostat', ['tools/z80_balles.py', 'gen_heliostat.py'], ['controle.py']),
    'socle': ('socle', [], []),                 # ses textes : outils/textes.py, lance par programme.py
}
ART = {                                         # dessins et sons de l'atelier copies avant la compilation
    'vol': {'bandeau.h': 'bandeau/bandeau.h', 'eclat.h': 'vol/eclat.h', 'lointain_avec.png': 'dents/lointain_avec.png', 'lointain_sans.png': 'dents/lointain_sans.png', 'martinet.h': 'vol/martinet.h',
            'nadir_musique.h': 'musique/sortie/nadir_musique.h', 'pcm_vol.bin': 'musique/sortie/pcm_vol.bin', 'pcm_vol.h': 'musique/sortie/pcm_vol.h', 'portique.h': 'vesper/portique.h', 'tableau.h': 'tableau/tableau.h',
            'veilleurs.h': 'vol/veilleurs.h', 'veilleurs2.h': 'vol/veilleurs2.h', 'vesper_avec.png': 'vesper/lointain_avec.png', 'vesper_sans.png': 'vesper/lointain_sans.png'},
    'socle': {'bandeau.h': 'bandeau/bandeau.h', 'ecrans.h': 'ecrans/ecrans.h', 'ecrans2.h': 'ecrans/ecrans2.h', 'ecrans3.h': 'ecrans/ecrans3.h', 'fins.h': 'fins/fins.h', 'nadir_musique.h': 'musique/sortie/nadir_musique.h',
              'portrait.h': 'nour/portrait.h', 'titre.h': 'titre/titre.h', 'titre_sprites.h': 'titre/titre_sprites.h'},
}
ATELIER = ['bandeau/bandeau', 'vol/martinet', 'vol/eclat', 'vol/veilleurs_vol', 'vol/veilleurs2', 'tableau/tableau', 'dents/dents_couleurs',
           'verre/sol', 'verre/objets', 'verre/miroir_sol', 'verre/horizon', 'verre/martinet_plie', 'heliostat/heliostat', 'heliostat/heliostat2',
           'vesper/vesper_couleurs', 'vesper/portique', 'titre/encoder', 'titre/titre_sprites', 'nour/encoder_portrait', 'nour/pied',
           'ecrans/ecrans', 'ecrans/ecrans2', 'ecrans/ecrans3', 'fins/fins', 'musique/morceaux', 'musique/bruitages', 'musique/bruitages2']


def lance(script, *args):
    r = subprocess.run([sys.executable, '-B', str(script), *map(str, args)], cwd=str(script.parent.parent if script.parent.name in ('tools', 'outils') else script.parent),
                       capture_output=True, text=True, encoding='utf-8', errors='replace', env=dict(os.environ, PYTHONIOENCODING='utf-8'))
    if r.returncode: print(r.stdout, r.stderr); sys.exit(f'ECHEC : {script.relative_to(R)}')
    return r.stdout.strip()


def programme(nom):
    d, avant, apres = PROGRAMMES[nom]; d = R / d
    for x in ('build', 'donnees', 'art'): (d / x).mkdir(exist_ok=True)
    for f, src in ART.get(nom, {}).items(): shutil.copyfile(R / 'atelier' / src, d / 'art' / f)
    for s in avant: lance(d / s)
    print(lance(R / 'socle/outils/bati.py', d).splitlines()[-1])
    for s in apres: lance(d / s)


if __name__ == '__main__':
    noms = [a for a in sys.argv[1:] if a[0] != '-']
    if '--dessins' in sys.argv:
        for s in ATELIER: print('atelier :', s); lance(R / 'atelier' / f'{s}.py')
    for n in noms or PROGRAMMES: programme(n)
    if not noms: print(lance(R / 'socle/outils/monter.py', '--rom', 'FINAL', R / SORTIE, *(R / PROGRAMMES[n][0] / f'build/{n}.bin' for n in ('station', 'verre', 'vol', 'heliostat'))).replace(str(R), '.'))
