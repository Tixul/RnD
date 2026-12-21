        $MAXIMUM
        module sparse_raster
        public _raster_irq, _raster_irq_end, _copy_words, _copy_words_end
        public _init_channels, _init_channels_end
        public _group_irq, _group_irq_end
f_code section code large align=1,1
; BIOS user interrupt vector. Relocation-safe, only relative branches.
; One fixed-cost group of four u16 writes. No read/modify/write of VRAM.
_raster_irq:
        push xwa
        push xbc
        push xde
        ld xde,(0x5500)
        ld wa,(xde+)
        cp wa,0
        jr z,last_event
        ldb (0x22),a
        jr armed
last_event:
        ldb (0x20),0x80
armed:
        ld xbc,0
        ld bc,(xde+)
        ld wa,(xde+)
        ld (xbc),wa
        ld bc,(xde+)
        ld wa,(xde+)
        ld (xbc),wa
        ld bc,(xde+)
        ld wa,(xde+)
        ld (xbc),wa
        ld bc,(xde+)
        ld wa,(xde+)
        ld (xbc),wa
        ld (0x5500),xde
        ld wa,(0x5504)
        add wa,1
        ld (0x5504),wa
        pop xde
        pop xbc
        pop xwa
        reti
_raster_irq_end:
_copy_words:
        push xix
        push xiy
        ld xiy,(0x5520)
        ld xix,0x5000
        ld bc,(0x5524)
        ldirw (xix+),(xiy+)
        pop xiy
        pop xix
        ret
_copy_words_end:
_init_channels:
        push xix
        push xiy
        ld xiy,(0x5528)
        ld xix,0x8202
        ld xde,0x8802
        ld bc,8
channel_loop:
        ld wa,(xiy+)
        ld (xix+),wa
        ld wa,(xiy+)
        ld (xix+),wa
        ld wa,(xiy+)
        ld (xix+),wa
        inc 2,xix
        ld wa,(xiy+)
        ld (xde),wa
        inc 4,xde
        ld wa,(xiy+)
        ld (xde),wa
        inc 4,xde
        ld wa,(xiy+)
        ld (xde),wa
        inc 4,xde
        ld wa,(xiy+)
        ld (xde),wa
        inc 4,xde
        sub bc,1
        jr nz,channel_loop
        pop xiy
        pop xix
        ret
_init_channels_end:
; Structured job: all four metasprite coordinates derive from one packed XY.
; Seven writes, one interrupt, only seven source words instead of eighteen.
_group_irq:
        push xwa
        push xbc
        push xde
        push xhl
        ld xde,(0x5500)
        ld wa,(xde+)
        cp wa,0
        jr z,group_last
        ldb (0x22),a
        jr group_armed
group_last:
        ldb (0x20),0x80
group_armed:
        ld xbc,0
        ld xhl,0
        ld bc,(xde+)
        ld hl,(xde+)
        ld wa,(xde+)
        ld (xbc),wa
        inc 2,xbc
        ld wa,(xde+)
        ld (xbc),wa
        inc 2,xbc
        ld wa,(xde+)
        ld (xbc),wa
        ld wa,(xde+)
        ld (xhl),wa
        add wa,8
        ld (xhl+4),wa
        add wa,0x7F8
        ld (xhl+8),wa
        add wa,8
        ld (xhl+12),wa
        ld (0x5500),xde
        ld wa,(0x5504)
        add wa,1
        ld (0x5504),wa
        pop xhl
        pop xde
        pop xbc
        pop xwa
        reti
_group_irq_end:
        end
