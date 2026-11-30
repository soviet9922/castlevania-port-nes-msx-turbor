; The SCC's per-frame writes, run from RAM (src/ramcode.asm); see src/scc.asm

; Sound interrupt (interrupts off): the SCC music's registers to the SCC,
; or its channels silent
scc_write:
        ld a,(scc_found)
        or a
        ret z
        call scc_select
        ld hl,scc_redraw                ; the debug menu changed the height:
        ld a,(hl)                       ; the waveforms again
        or a
        jr z,.drawn
        ld (hl),0
        ld a,0xFF
        ld (scc_duty),a
        ld (scc_duty+1),a
        call scc_tri
.drawn:
        ld a,(mus_state+SS_ON)
        ld hl,mus_chip
        and (hl)
        jr z,.quiet
        ld a,(mus_state+SS_REGS+7)      ; the pulses' duties
        and 3
        ld c,0
        call scc_duty_set
        ld a,(mus_state+SS_REGS+7)
        rrca
        rrca
        and 3
        ld c,1
        call scc_duty_set
        ld hl,mus_state+SS_REGS         ; frequencies
        ld de,SCC_FREQ
        ld bc,6
        ldir
        ld hl,mus_state+SS_REGS+8       ; volumes
        ld de,SCC_VOL
        ld bc,3
        ldir
        jr .on
.quiet:
        ld hl,SCC_VOL
        ld (hl),a
        inc hl
        ld (hl),a
        inc hl
        ld (hl),a
.on:
        ld a,7
        ld (SCC_ENABLE),a
        jp scc_deselect

; C = channel (0, 1), A = duty (0-3: 12.5, 25, 50, 75 %): its waveform, if
; it is another
scc_duty_set:
        ld hl,scc_duty
        ld b,0
        add hl,bc
        cp (hl)
        ret z
        ld (hl),a
        ld hl,.high
        add a,l
        ld l,a
        jr nc,.h
        inc h
.h:
        ld b,(hl)                       ; B = high steps of the 32
        ld a,(scc_level)                ; D = the height: 14 x level
        ld d,a
        add a,a
        add a,a
        add a,a
        sub d
        add a,a
        ld d,a
        ld a,c
        rrca
        rrca
        rrca
        ld l,a
        ld h,SCC_WAVE >> 8              ; HL = SCC_WAVE + C * 32
        ld e,32
.lp:
        ld a,b
        or a
        jr z,.low
        dec b
        ld a,d
        jr .st
.low:
        ld a,d
        neg
.st:
        ld (hl),a
        inc hl
        dec e
        jr nz,.lp
        ret
.high:  db 4, 8, 16, 24
