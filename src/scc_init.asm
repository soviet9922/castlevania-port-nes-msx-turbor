; SCC detection: run once at start-up from RAM (the overlays' room, before
; any area is loaded; see src/ramcode.asm), as bank 0 is full and page 2
; is switched to the slots it tries. Uses scc_select / scc_deselect (src/scc.asm).

; Start-up, interrupts off: scc_found, scc_slot; the SCC's waveforms
scc_detect:
        di
        ld a,SCC_LEVEL
        ld (scc_level),a
        call page1_slot
        ld (rom_slot2),a
        xor a
        ld (scc_found),a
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
        ld b,4                          ; (expanded: 4 secondary slots)
.sub:
        ld a,(rom_slot2)
        cp d
        jr z,.next                      ; (this cartridge)
        ld a,d
        ld (scc_slot),a
        push bc
        push de
        call scc_select
        call scc_probe
        push af
        call scc_deselect
        pop af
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
        ret
.found:
        ld a,1
        ld (scc_found),a
        ld a,0xFF                       ; no pulse waveform drawn yet
        ld (scc_duty),a
        ld (scc_duty+1),a
        call scc_select
        call scc_tri                    ; channel 3: the NES triangle
        xor a
        ld (SCC_VOL),a
        ld (SCC_VOL+1),a
        ld (SCC_VOL+2),a
        ld a,7
        ld (SCC_ENABLE),a
        jp scc_deselect

; page 2 = a slot to try -> carry: an SCC there (its registers left on)
scc_probe:
        ld hl,0x9000
        ld e,(hl)                       ; (put back if it is not one)
        ld (hl),0x3F
        ld hl,SCC_WAVE
        ld d,(hl)
        ld a,d
        cpl
        ld (hl),a
        cp (hl)
        ld (hl),d
        jr nz,.no                       ; 0x9800 not writable
        xor a                           ; and with its bank 0 there?
        ld (0x9000),a
        ld a,d
        cpl
        ld (hl),a
        cp (hl)
        ld (hl),d
        jr z,.no                        ; still: RAM
        ld a,0x3F
        ld (0x9000),a
        scf
        ret
.no:
        ld a,e
        ld (0x9000),a
        or a
        ret

; Start-up, interrupts off, after fm_detect: a Z80 well above 3.58 MHz (a
; frame counted in loops of 38 T-states: about 1570 at 60 Hz, 1880 at 50 Hz
; on 3.58 MHz)? CPU TURBO on (turbo_set, in Simon's bank). Not on a turbo R
; (the R800 has its own waits).
turbo_detect:
        ld a,(MSXVER)
        cp 3
        ret nc
        in a,(0x99)                     ; (S#0: its VBLANK flag cleared)
.sync:
        in a,(0x99)
        rlca
        jr nc,.sync
        ld hl,0
.count:
        inc hl
        in a,(0x99)
        rlca
        jr nc,.count
        ld de,-2200                     ; (5.37 MHz and up)
        add hl,de
        ret nc
        ld a,PLAYER_BANK
        ld (ASCII16_PAGE2),a
        ld a,1
        call turbo_set
        ld a,1
        ld (ASCII16_PAGE2),a
        ret
