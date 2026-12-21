; nadir_fin.asm - retour au socle : 0x200044 est une adresse fixe de la cartouche. A lier EN DERNIER.
	$MAXIMUM
	module nadir_fin
	public _nadir_fin
f_code section code large align=1,1
_nadir_fin:
	db	0x06, 0x07	; di
	jp	0x200044
	end
