; ---------------------------------------------------------------------------
; MSX-MUSIC (the YM2413 FM chip at I/O ports 0x7C / 0x7D: built into the
; turbo R and some MSX2+, or an FM-PAC): the music plays on it when it is
; found and the debug menu or the absence of an SCC picks it
; (tools/convert_sound.py makes the streams). Channels 1-3 play the NES
; pulses and triangle; the noise stays on the PSG (src/sound.asm).
;
; This code is in the RAM code's bank, run from 0x8000: bank 0 is full.
; ---------------------------------------------------------------------------

FM_ADDR         equ 0x7C
FM_DATA         equ 0x7D

; Start-up, interrupts off (after scc_detect: rom_slot2): fm_found, the
; custom instrument, chip_sel (SCC, else FM, else the PSG)
fm_detect:
        xor a
        ld (fm_found),a
        ld a,1                          ; wait loops: a Z80 (the call and
        ld (fm_dly_a),a                 ; return are most of it)
        ld a,5
        ld (fm_dly_d),a
        ld a,(MSXVER)                   ; an R800 is faster: 84 Z80 cycles
        cp 3                            ; after a data write are about 48
        jr c,.cpu                       ; loops
        call GETCPU
        or a
        jr z,.cpu
        ld a,12
        ld (fm_dly_a),a
        ld a,48
        ld (fm_dly_d),a
.cpu:
        ld c,0                          ; C = primary slot
.primary:
        ld hl,EXPTBL
        ld e,c
        ld d,0
        add hl,de
        ld a,(hl)
        and 0x80
        or c
        ld d,a                          ; D = slot id
        ld b,1
        jr z,.sub
        ld b,4
.sub:
        ld a,(rom_slot2)
        cp d
        jr z,.next
        push bc
        push de
        ld a,d
        call fm_probe
        pop de
        pop bc
        jr c,.found
.next:
        ld a,d
        add a,4
        ld d,a
        djnz .sub
        inc c
        ld a,c
        cp 4
        jr c,.primary
        jr .choose
.found:
        ld a,d
        ld (fm_slot),a
        ld a,1
        ld (fm_found),a
        ld hl,fm_patch                  ; the custom instrument (registers
        ld c,0                          ; 0-7): a thin square wave for the
.patch:                                 ; 12.5 / 25 / 75 % pulses
        ld a,(hl)
        ld b,0
        push hl
        call fm_out
        pop hl
        inc hl
        inc c
        ld a,c
        cp 8
        jr c,.patch
        xor a                           ; no rhythm mode; all 9 channels off
        ld bc,0x0E00
        call fm_out
        ld c,0
.off:
        xor a
        ld b,0x20
        call fm_out
        inc c
        ld a,c
        cp 9
        jr c,.off
        xor a
        ld (fm_on),a
        ld hl,fm_shadow
        ld b,9
.sh:
        ld (hl),0
        inc hl
        djnz .sh
.choose:
        call sid_detect                 ; (src/sid.asm)
        ld a,(sid_found)                ; the music's chip: a PlaySoniq's SID
        or a                            ; (an add-on put in for it), else the
        ld a,3                          ; SCC (closest to the NES), else FM,
        jr nz,.sel                      ; else the PSG
        ld a,(scc_found)
        or a
        jr z,.no_scc
        ld a,SCC_PSG_ATTEN              ; (the PSG's balance with the SCC)
        ld (psg_atten),a
        ld a,1
        jr .sel
.no_scc:
        ld a,(fm_found)
        add a,a
.sel:
        ld (chip_sel),a
        ret

; A = slot id -> carry: MSX-MUSIC there ("OPLL" at 0x401C); an FM-PAC
; ("PAC2OPLL") gets its I/O ports on (0x7FF6 bit 0)
fm_probe:
        ld e,a
        ld hl,0x401C
        ld bc,fm_sig
.cmp:
        push bc
        push de
        push hl
        ld a,e
        call RDSLT
        pop hl
        pop de
        pop bc
        push hl
        ld h,b
        ld l,c
        cp (hl)
        pop hl
        jr nz,.no
        inc hl
        inc bc
        ld a,l
        cp 0x20
        jr c,.cmp
        push de
        ld a,e
        ld hl,0x4018
        call RDSLT
        pop de
        cp 'P'                          ; ("PAC2": an FM-PAC)
        jr nz,.yes
        push de
        ld a,e
        ld hl,0x7FF6
        call RDSLT
        pop de
        or 1
        ld b,e
        ld e,a
        ld a,b
        ld hl,0x7FF6
        call WRSLT
.yes:
        scf
        ret
.no:
        or a
        ret

fm_sig:         db "OPLL"
fm_patch:       db 0x22, 0x21, 0x14, 0x00, 0xF0, 0xF0, 0x0F, 0x0F
                                        ; modulator x2, carrier x1 (odd
                                        ; harmonics), sustained, fast release

; Sound interrupt (interrupts off): the FM music's channels 1-3, or keyed off
fm_write:
        ld a,(mus_chip)
        cp 2
        jr nz,.off
        ld a,(mus_state+SS_ON)
        or a
        jr nz,.on
.off:
        ld a,(fm_on)                    ; (once)
        or a
        ret z
        xor a
        ld (fm_on),a
        ld c,0
.koff:
        xor a
        ld b,0x20
        call fm_out
        inc c
        ld a,c
        cp 3
        jr c,.koff
        ld hl,fm_shadow+3
        ld (hl),a                       ; (A = 3: a control value never
        inc hl                          ; written: the next note writes it)
        ld (hl),a
        inc hl
        ld (hl),a
        ret
.on:
        ld a,1
        ld (fm_on),a
        ld ix,mus_state+SS_REGS
        ld iy,fm_shadow
        ld c,0
.ch:
        ld a,(iy+6)                     ; instrument and volume (0x30)
        ld hl,mus_state+SS_REGS+8
        ld b,0
        add hl,bc
        ld a,(hl)                       ; (+ the debug menu's FM VOLUME)
        and 15
        ld d,a
        ld a,(fm_atten)
        add a,d
        cp 16
        jr c,.att
        ld a,15
.att:
        ld d,a
        ld a,(hl)
        and 0xF0
        or d
        cp (iy+6)
        jr z,.fnum
        ld (iy+6),a
        ld b,0x30
        call fm_out
.fnum:
        ld a,(ix+0)                     ; F-number (0x10)
        cp (iy+0)
        jr z,.ctl
        ld (iy+0),a
        ld b,0x10
        call fm_out
.ctl:
        ld a,(ix+1)                     ; key, block, F-number bit 8 (0x20)
        ld e,a
        xor (iy+3)
        jr z,.done
        ld (iy+3),e
        and 0x40
        jr z,.key
        ld a,e                          ; the note again: key off first
        and 0x2F
        ld b,0x20
        call fm_out
.key:
        ld a,e
        and 0x3F
        ld b,0x20
        call fm_out
.done:
        inc ix
        inc ix
        inc iy
        inc c
        ld a,c
        cp 3
        jr c,.ch
        ret

; register B + C <- A, with the chip's waits (keeps BC, DE, HL, IX, IY)
fm_out:
        push af
        ld a,b
        add a,c
        out (FM_ADDR),a
        ld a,(fm_dly_a)
.wa:
        dec a
        jr nz,.wa
        pop af
        out (FM_DATA),a
        ld a,(fm_dly_d)
.wd:
        dec a
        jr nz,.wd
        ret

; (called by music_play, src/sound.asm, with this bank at 0x8000)
; A = sound, B = chip (1 SCC, 2 FM, 3 SID) -> HL = its entry in scc_table,
; fm_table or sid_table; Z: none (keeps B, C)
chip_entry:
        cp SOUND_COUNT
        jr nc,.none
        ld l,a
        ld h,0
        add hl,hl
        add hl,hl
        add hl,hl
        ld de,scc_table
        ld a,b
        cp 2
        jr c,.add
        ld de,fm_table
        jr z,.add
        ld de,sid_table
.add:
        add hl,de
        ld a,(hl)
        or a
        ret
.none:
        xor a
        ret

