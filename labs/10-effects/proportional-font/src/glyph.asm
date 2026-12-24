; glyph.asm -- proportional-font: the two hot loops, called from the VBlank.
;
; _blit : OR one pre-shifted glyph (generate.py PS: 12 rows x 2 words, shadow included) into a canvas.
;   in RAM 0x6000 = source (u32), 0x6004 = VRAM address of the first row in the LEFT tile (u32),
;   0x6008 = row inside the cell (0..7), 0x6009 = rows to draw (the glyph's non-empty rows only). Right tile = +16 ; a new cell row = +(18 - 1) x 16 after row 7.
;   (At the right edge of the canvas the right word is always 0: the layout keeps ink and shadow in 0..143.)
; Both are position-independent (jr / djnz only): main.c copies them to internal RAM (0x5800, 0x5880) at boot,
; because code fetched from the cartridge pays its wait states on every byte.
; _clear : 108 tiles of the box canvas to 0 (0x6004 = first address).
	$MAXIMUM
	module glyph_asm
f_code section code large align=1,1
	public _blit
_blit:
	ld	xde,(0x6000)
	ld	xhl,(0x6004)
	ldb	c,(0x6008)
	ldb	b,(0x6009)
blit_row:
	ld	wa,(xde+)
	or	(xhl),wa
	ld	wa,(xde+)
	or	(xhl+16),wa
	inc	2,xhl
	inc	1,c
	cp	c,8
	jr	nz,blit_next
	ldb	c,0
	add	xhl,272
blit_next:
	djnz	b,blit_row
	ret
	public _blit_end
_blit_end:

	public _clear
_clear:
	ld	xhl,(0x6004)
	ld	xwa,0
	ld	bc,54
clear_loop:
	ld	(xhl+),xwa
	ld	(xhl+),xwa
	ld	(xhl+),xwa
	ld	(xhl+),xwa
	ld	(xhl+),xwa
	ld	(xhl+),xwa
	ld	(xhl+),xwa
	ld	(xhl+),xwa
	djnz	bc,clear_loop
	ret
	public _clear_end
_clear_end:
	end
