; SCC detection: run once at start-up from RAM (the overlays' room, before
; any area is loaded; see src/ramcode.asm), as bank 0 is full and page 2
; is switched to the slots it tries. Uses scc_select / scc_deselect (src/scc.asm).

; Start-up, interrupts off: scc_found, scc_slot; the SCC's waveforms
scc_detect:
        di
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
        ld hl,SCC_WAVE+64               ; channel 3: the NES triangle's 32
        ld a,60                         ; steps (15 .. 0, 0 .. 15)
        ld b,16
.down:
        ld (hl),a
        inc hl
        sub 8
        djnz .down
        ld a,-60
        ld b,16
.up:
        ld (hl),a
        inc hl
        add a,8
        djnz .up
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

