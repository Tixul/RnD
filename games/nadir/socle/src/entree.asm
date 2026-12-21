; entree.asm - LIE EN PREMIER dans le socle (0x200040).
;   0x200040 jp demarrage   (en-tete de cartouche)
;   0x200044 jp retour      (nadir_fin : adresse FIXE du contrat)
;   0x200048 8 octets de reglage, 0x200050 table de 12 adresses d'entree : ecrits par outils/monter.py
; nettoyer : met la machine dans l'ETAT CANONIQUE du contrat. Sans pile (retour par XIZ) : il efface la RAM.
	$MAXIMUM
	module entree
	extern large _main
	public _reglage, _table, _lancer
f_code section code large align=1,1
	jp	demarrage
	jp	retour
_reglage:
	db	0xff,0,0,0,0,0,0,0
_table:
	db	0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0
	db	0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0
; ---- mise sous tension : bloc persistant a zero, puis comme un retour (NAD.socle[0] = 0 : demarrage)
demarrage:
	ldw	(0x83e0),0		; noir avant tout
	db	0xf1, 0x6f, 0x00, 0x00, 0x4e	; ld (0x006F),0x4E
	db	0x06, 0x07	; di
	ld	xsp,0x00006b80
	ld	xix,0x00006b80
	ld	bc,64
	ld	wa,0
d_1:	ld	(xix+),wa
	djnz	bc,d_1
	jr	r_1
; ---- retour d'un programme (NAD.socle[0] = 1)
retour:
	db	0x06, 0x07	; di
	ld	xsp,0x00006b80
	ld	a,1
	ld	(0x6bf0),a
r_1:	ld	xiz,r_2
	jp	nettoyer
r_2:	jp	_main
; ---- _lancer : entre dans le programme dont l'adresse est en NAD.socle[4..7] (0x6BF4)
_lancer:
	db	0x06, 0x07	; di
	ld	xsp,0x00006b80
	ld	xiz,l_2
	jp	nettoyer
l_2:	ld	xiz,(0x6bf4)
	ld	xwa,0
	ld	xbc,0
	ld	xde,0
	ld	xhl,0
	ld	xix,0
	ld	xiy,0
	jp	xiz
; ---- etat canonique
nettoyer:
	ldb	(0x6f),0x4e
	ldb	(0x7c),0		; micro-DMA : aucun declencheur
	ldb	(0x7d),0
	ldb	(0x7e),0
	ldb	(0x7f),0
	ldb	(0x20),0x80		; timers 0..3 arretes, predivision en marche
	ldb	(0x24),0
	ldb	(0x28),0
	ldb	(0x22),1
	ldb	(0x23),1
	ldb	(0x73),0		; niveaux des timers et des fins de DMA : 0, demandes oubliees
	ldb	(0x74),0
	ldb	(0x79),0
	ldb	(0x7a),0
	ldw	(0xb8),0xaaaa		; puce son muette, Z80 a l'arret
	ldw	(0xa2),0x8080		; les deux convertisseurs au repos
	ldw	(0x83e0),0		; fond noir d'abord
	ldb	(0x8118),0x80
	ldb	(0x8012),0
	ld	xix,0x00008200		; palettes et couleurs hors fenetre : noir
	ld	bc,256
	ld	wa,0
n_1:	ld	(xix+),wa
	djnz	bc,n_1
	ldb	(0x8002),0
	ldb	(0x8003),0
	ldb	(0x8004),160
	ldb	(0x8005),152
	ldb	(0x8020),0
	ldb	(0x8021),0
	ldb	(0x8030),0
	ldb	(0x8032),0
	ldb	(0x8033),0
	ldb	(0x8034),0
	ldb	(0x8035),0
	ld	xix,0x00008800		; sprites
	ld	bc,128
n_2:	ld	(xix+),wa
	djnz	bc,n_2
	ld	xix,0x00008c00
	ld	bc,32
n_3:	ld	(xix+),wa
	djnz	bc,n_3
	ldb	(0x6f),0x4e
	ld	xix,0x00009000		; plans et tuiles : 12 Kio
	ld	bc,6144
n_4:	ld	(xix+),wa
	djnz	bc,n_4
	ldb	(0x6f),0x4e
	ld	xix,0x00004000		; RAM de travail, pile comprise
	ld	bc,5568
n_5:	ld	(xix+),wa
	djnz	bc,n_5
	ld	xix,0x00006fb8		; les 18 vecteurs du jeu : un simple reti
	ld	bc,18
	ld	xwa,rien
n_6:	ld	(xix+),xwa
	djnz	bc,n_6
	ldb	(0x8000),0xc0		; VBlank autorisee (coupee cote processeur par di)
	ldb	(0x6f),0x4e
	jp	xiz
rien:	reti
	end
