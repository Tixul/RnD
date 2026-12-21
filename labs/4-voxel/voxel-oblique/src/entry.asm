; entry.asm -- the cartridge entry point (0x200040). LINKED FIRST.
;
; Kick the watchdog, mask interrupts, jump to C. Same raw bytes as
; hw_boot_canary (official asm900 output, run on the console).
	$MAXIMUM
	module cout_entry
	extern large _main
f_code section code large align=1,1
_cout_entry:
	db	0xf1, 0x6f, 0x00, 0x00, 0x4e	; ld (0x006F),0x4E  watchdog
	db	0x06, 0x07	; di
	jp	_main
	end
