"""ecrit lum.asm : noyaux de lumiere, lies en RAM (section f_ramc, voir ngpc.lcf)."""
from pathlib import Path
SAVE = "        push xbc\n        push xde\n        push xhl\n        push xix\n        push xiy\n"
REST = "        pop xiy\n        pop xix\n        pop xhl\n        pop xde\n        pop xbc\n        ret\n"
LOAD = "        ld xix,(0x6020)\n        ld xiy,(0x6024)\n        ld de,(0x6028)\n        ld bc,(0x602a)\n"
o = ["""; lum.asm - GENERE par gen_lum.py. Noyaux de lumiere de la STATION (section f_ramc : execute en RAM).
; RAM fixe : 0x6020 source (long), 0x6024 1re entree de la table de fenetre (long), 0x6028 cx (mot),
;            0x602A nombre de lignes (mot), 0x602C x 16.16 (long), 0x6030 pente 16.16 (long).
; Une entree = 4 octets : x0, 0, largeur, 152.
        $MAXIMUM
        module lum
        public _lt_rows, _lt_rowsm, _lt_arcl, _lt_arcr, _lt_linel, _lt_liner, _lt_fill, _lt_vitel, _lt_viter
f_ramc section code large align=1,1
"""]
# (gauche, droite) signes -> entree ; cx dans 0..159
bornes = """        ld a,(xix+)
        exts wa
        add wa,de
        jr pl,{p}1
        ld a,0
{p}1:
        ld l,a
        ld a,(xix+)
        exts wa
        add wa,de
        jr pl,{p}2
        ld a,0
{p}2:
        cp a,160
        jr ule,{p}3
        ld a,160
{p}3:
"""
o.append("_lt_rows:\n" + SAVE + LOAD + "tb0:\n" + bornes.format(p='tb') + """        sub a,l
        jr nc,tb4
        ld a,0
tb4:
        ld (xiy),l
        ld (xiy+2),a
        inc 4,xiy
        djnz bc,tb0
""" + REST)
for cote in 'lr':
    met = "        ld (xiy+:4),a\n" if cote == 'l' else """        sub a,(xiy)
        jr c,{p}4
{p}5:
        ld (xiy+2),a
        inc 4,xiy
"""
    # un seul test sans signe pour 0..160 ; les cas hors ecran sont traites a part, apres la boucle
    clip = "        cp wa,160\n        jr ugt,{p}1\n{p}2:\n"
    hors = """{p}1:
        cp wa,0
        ld a,0
        jr lt,{p}2
        ld a,160
        jr {p}2
""" + ("" if cote == 'l' else "{p}4:\n        ld a,0\n        jr {p}5\n")
    p = 'a' + cote
    o.append(f"_lt_arc{cote}:\n" + SAVE + LOAD + f"{p}0:\n        ld a,(xix)\n        inc 2,xix\n        exts wa\n        add wa,de\n"
             + (clip + met).format(p=p) + f"        djnz bc,{p}0\n" + REST + hors.format(p=p))
    p = 'n' + cote
    o.append(f"_lt_line{cote}:\n" + SAVE + "        ld xiy,(0x6024)\n        ld bc,(0x602a)\n        ld xde,(0x602c)\n        ld xhl,(0x6030)\n"
             + f"{p}0:\n        ld wa,qde\n        add xde,xhl\n" + (clip + met).format(p=p) + f"        djnz bc,{p}0\n" + REST + hors.format(p=p))
# miroir gauche/droite : les octets sont (lo, hi) ; x0 = cx - hi + 1, x1 = cx - lo + 1 (0x6028 contient cx + 1)
o.append("_lt_rowsm:\n" + SAVE + LOAD + """tm0:
        ld a,(xix+1)
        exts wa
        neg wa
        add wa,de
        jr pl,tm1
        ld a,0
tm1:
        ld l,a
        ld a,(xix)
        inc 2,xix
        exts wa
        neg wa
        add wa,de
        jr pl,tm2
        ld a,0
tm2:
        cp a,160
        jr ule,tm3
        ld a,160
tm3:
        sub a,l
        jr nc,tm4
        ld a,0
tm4:
        ld (xiy),l
        ld (xiy+2),a
        inc 4,xiy
        djnz bc,tm0
""" + REST)
# tangentes entierement a l'ecran : aucun bornage, 4 lignes par tour (0x602A = lignes / 4)
for cote in 'lr':
    met = "        ld (xiy+:4),a\n" if cote == 'l' else "        sub a,(xiy)\n        ld (xiy+2),a\n        inc 4,xiy\n"
    o.append(f"_lt_vite{cote}:\n" + SAVE + "        ld xiy,(0x6024)\n        ld bc,(0x602a)\n        ld xde,(0x602c)\n        ld xhl,(0x6030)\n"
             + f"v{cote}0:\n" + ("        ld wa,qde\n        add xde,xhl\n" + met) * 4 + f"        djnz bc,v{cote}0\n        ld (0x6024),xiy\n        ld (0x602c),xde\n" + REST)
# remplissage : cx = x0 | largeur << 8
o.append("_lt_fill:\n" + SAVE + LOAD + "fl0:\n        ld (xiy),e\n        ld (xiy+2),d\n        add xiy,4\n        djnz bc,fl0\n" + REST)
o.append("        end\n")
p = Path(__file__).resolve().parent / 'src/lum.asm'; t = p.with_suffix('.tmp'); t.write_text(''.join(o), encoding='ascii', newline='\n'); t.replace(p)
