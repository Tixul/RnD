; ombre.asm -- cast-shadows: the hot loops. All position-independent (jr / djnz only): main.c copies them to
; internal RAM at boot (0x5800 fov, 0x5880 cpy, 0x5900 mapw).
	$MAXIMUM
	module ombre_asm
f_code section code large align=1,1

; _fov : ONE pass over the RAY TREE (generate.py ENT: p1, p2, d = signed offsets in the padded buffers) that also
;   writes the light. COMB: bit 0 = light goes through (static), bit 1 = lit this frame (a cell is a parent only
;   if both). BASE = braziers / fog of war (0, 1 = remembered, 2..8 = brazier). OUT = the levels shown.
;   0x6000 entries, 0x6004 levels (1 byte an entry), 0x6008 COMB + b, 0x600C BASE + b, 0x6010 OUT + b,
;   0x6014 end of the entries. For each entry: seen = bit 1 of COMB[p1] | COMB[p2];
;     seen  : COMB[d] bit 1 = its bit 0 (an opaque cell never gets bit 1) ; if level: BASE 0 -> 1 (explored),
;             OUT[d] = max(level, BASE[d]) ;   not seen : COMB[d] bit 1 = 0 (OUT[d] keeps BASE, copied before).
;   (xix + wa) is a SIGNED 16-bit index: exactly what the offsets need.
	public _fov
_fov:
	ld	xde,(0x6000)
	ld	xhl,(0x6004)
	ld	xix,(0x6008)
	ld	xiy,(0x600c)
	ld	xiz,(0x6010)
fov_loop:
	ld	wa,(xde+)
	ld	b,(xix+wa)
	ld	wa,(xde+)
	or	b,(xix+wa)
	ld	wa,(xde+)
	ld	c,(xhl+)
	bit	1,b
	jr	z,fov_dark
	bit	0,(xix+wa)
	jr	z,fov_wall
	set	1,(xix+wa)
fov_wall:
	cp	c,0
	jr	z,fov_next
	ld	b,(xiy+wa)
	cp	b,1
	jr	nc,fov_has
	ld	b,1
	ld	(xiy+wa),b
	ld	(xiz+wa),c
	jr	fov_next
fov_has:
	cp	c,b
	jr	nc,fov_put
	ld	c,b
fov_put:
	ld	(xiz+wa),c
	jr	fov_next
fov_dark:
	res	1,(xix+wa)
fov_next:
	cp	xde,(0x6014)
	jr	nz,fov_loop
	ret
	public _fov_end
_fov_end:

; _cpy : 19 screen rows (20 bytes, stride 38) from 0x6018 to 0x601C: BASE into OUT every frame, and the braziers
;   into BASE when the walk starts again (fog reset). Short ldirw (10 words a row): never one long block, which
;   held the VBlank interrupt back on the bench.
	public _cpy
_cpy:
	ld	xiy,(0x6018)
	ld	xix,(0x601c)
	ld	d,19
cpy_row:
	ld	bc,10
	ldirw	(xix+),(xiy+)
	add	xix,18
	add	xiy,18
	djnz	d,cpy_row
	ret
	public _cpy_end
_cpy_end:

; _mapw (VBlank) : 380 high bytes of the plane-2 map = level x 2 (palette = bits 1-4 of the high byte), from
;   0x6028 (OUT at the first screen cell, rows of 38).
	public _mapw
_mapw:
	ld	xde,(0x6028)
	ld	xhl,0x9801
	ld	b,19
mw_row:
	ld	c,20
mw_col:
	ld	a,(xde+)
	add	a,a
	ld	(xhl),a
	inc	2,xhl
	djnz	c,mw_col
	add	xhl,24
	add	xde,18
	djnz	b,mw_row
	ret
	public _mapw_end
_mapw_end:

	end
