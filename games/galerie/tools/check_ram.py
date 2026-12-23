"""Verifie la carte RAM apres l'edition de liens (main.map) : tulink ne controle pas les adresses
d'execution des sections copiees en RAM (addr=...). Echec = code d'erreur 1.
  - far_data vide (far_ramc est loge juste apres far_area) ;
  - fin de far_ramB (C ET assembleur) <= 0x5FD0 (masques des acteurs ; v3 : la table SXT est dans
    la RAM du Z80, 0x5F00..0x5FCF libre) ;
  - noyau assembleur 0x6810 + (_poly_end - _poly_run) <= 0x6AA0 (pile ; v3 : V8T dans le Z80)."""
import re
import sys

text = open(sys.argv[1] if len(sys.argv) > 1 else 'main.map', encoding='latin-1').read()


def section(name):
    """(adresse, longueur TOTALE) : une section a une ligne par module (C + assembleur)"""
    rows = re.findall(r'\s%s\s+\w+\s+([0-9A-F]+)\s+([0-9A-F]+)\s' % name, text)
    if not rows:
        return (0, 0)
    return (int(rows[0][0], 16), sum(int(n, 16) for _, n in rows))


def symbol(name):
    m = re.search(r'%s\s+([0-9A-F]+)\s' % re.escape(name), text)
    return int(m.group(1), 16)


errors = []
if section('far_data')[1]:
    errors.append('far_data non vide : une variable initialisee ecrase le code en RAM')
area = section('far_area')
ramc, rama, ramb = section('far_ramc')[1], section('far_ramA')[1], section('far_ramB')[1]
end_b = area[0] + area[1] + ramc + rama + ramb
kern = 0x6810 + symbol('_poly_end') - symbol('_poly_run')
print('[check_ram] C chaud en RAM 0x%04X..0x%04X (limite 0x5FD0), noyau 0x6810..0x%04X (limite 0x6AA0)'
      % (area[0] + area[1], end_b, kern))
if end_b > 0x5FD0:
    errors.append('C chaud trop gros : deborde de %d octets sur les masques des acteurs' % (end_b - 0x5FD0))
if kern > 0x6AA0:
    errors.append('noyau trop gros : deborde de %d octets sur la pile' % (kern - 0x6AA0))
for e in errors:
    print('[check_ram] ERREUR :', e)
sys.exit(1 if errors else 0)
