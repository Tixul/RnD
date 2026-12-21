; dac1.asm - SPECTRE : son echantillonne stereo vers le DAC par micro-DMA, SANS travail CPU par
; echantillon. Repris du labo labs/6-audio/dac-stream (dac.asm), deplace sur le CANAL 1 (le canal 0
; sert a la priorite des plans ligne par ligne, prio.asm) ; demarrage sur INTT2 (Timer2, 8 kHz).
; Parametres en RAM fixe : 0x6020 (long) source en cartouche, 0x6024 (mot) nombre de mots.
; 0x6030 : cible des transferts factices. Mode 9 = mot, destination fixe, source ++ : un mot
; ecrit en 0xA2 alimente LES DEUX convertisseurs (octet bas 0xA2, octet haut 0xA3).
; 0x74 (niveaux INTT2/INTT3) ecrit en CONSTANTE 0x00 : niveau 0 (seule la DMA prend INTT2) et
; demandes en attente effacees (0x74 ne se relit pas de facon sure, comme 0x73).
        $MAXIMUM
        module dac1
        public _dac_arm, _dac_stop, _dac_left
f_code section code large align=1,1
_dac_stop:
        ldb (0x7d),0
        ret
_dac_arm:
        ldb (0x7d),0
        ldb (0x74),0x00
        ld xwa,0x6030
        ldcl dmas1,xwa
        ldcl dmad1,xwa
        ld wa,1
        ldcw dmac1,wa
        ld a,8
        ldcb dmam1,a
        ldb (0x7d),0x12
        ldb (0x7d),0
        ld xwa,(0x6020)
        ldcl dmas1,xwa
        ld xwa,0xa2
        ldcl dmad1,xwa
        ld wa,(0x6024)
        ldcw dmac1,wa
        ld a,9
        ldcb dmam1,a
        ldb (0x7d),0x12
        ret
_dac_left:
        ldcw hl,dmac1
        ret
        end
