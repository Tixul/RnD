; nadir_prog.asm - LIE EN PREMIER dans chaque programme : entree (base + 0x40, 11 octets, les memes que dans les
; essais des moteurs : le code qui suit garde la meme parite d'adresse, donc le meme temps d'execution) et sortie.
; A l'entree : interruptions coupees, XSP = 0x6B80, RAM 0x4000..0x6B7F et memoire video a 0.
	$MAXIMUM
	module nadir_prog
	extern large _main
f_code section code large align=1,1
_nadir_entree:
	db	0xf1, 0x6f, 0x00, 0x00, 0x4e	; ld (0x006F),0x4E  chien de garde
	db	0x06, 0x07	; di
	jp	_main
	end
