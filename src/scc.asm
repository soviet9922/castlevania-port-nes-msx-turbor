; ---------------------------------------------------------------------------
; SCC (Konami's wave-table sound chip) in another slot: the music plays on it
; when one is found (tools/convert_sound.py makes the streams).
;
; Start-up looks through the slots (not this cartridge's) for one where
; writing 0x3F to 0x9000 makes 0x9800 writable but writing 0 does not (RAM
; is writable either way). The SCC is reached by switching page 2 to its
; slot for a moment in the sound interrupt (scc_select / scc_deselect), so
; the music stream is read first (from this ROM's banks at 0x8000) and its
; registers then written. Channels 1-2 play the NES pulses (their duty's
; waveform drawn in when it changes), 3 the triangle; the noise stays on
; the PSG (src/sound.asm: psg_write).
; ---------------------------------------------------------------------------

SCC_WAVE        equ 0x9800              ; 32 bytes a channel
SCC_FREQ        equ 0x9880              ; low, high (4 bits) a channel
SCC_VOL         equ 0x988A
SCC_ENABLE      equ 0x988F
SCC_LEVEL       equ 8                   ; scc_level at start-up: a pulse 14 x
                                        ; level high, the triangle 15 x level (the
                                        ; debug menu's SCC VOLUME changes it; 8:
                                        ; the full range, tried on a turbo R)
SCC_PSG_ATTEN   equ 4                   ; with the SCC playing: the PSG's volumes
                                        ; 4 steps lower (PSG VOLUME 11)
SCC_SCRATCH     equ ROM_BANKS-1         ; (an SCC in this cartridge's own slot:
                                        ; an unused bank at 0x8000 meanwhile)

; A = this cartridge's slot (ENASLT's form; no secondary bits if the
; primary slot is not expanded)
page1_slot:
        call RSLREG
        rrca
        rrca
        and 3                           ; primary slot of page 1
        ld c,a
        ld b,0
        ld hl,EXPTBL
        add hl,bc
        ld a,(hl)
        and 0x80                        ; expanded flag
        ld a,c
        ret z
        or 0x80
        ld c,a
        inc hl
        inc hl
        inc hl
        inc hl                          ; -> SLTTBL entry
        ld a,(hl)
        and 0x0C                        ; secondary slot of page 1
        or c
        ret

; Page 2 to the SCC's slot (and its SCC registers on), or back to this
; cartridge. Interrupts off: an expanded slot's secondary register is
; reached by putting page 3 (the RAM, the stack) in that slot for a moment.
scc_select:
        ld a,(rom_slot2)
        ld b,a
        ld a,(scc_slot)
        cp b
        jr nz,.other
        ld a,SCC_SCRATCH                ; this cartridge's own (a MegaRAM's
        ld (ASCII16_PAGE2),a            ; SCC: writes that miss it land there)
        jr .on
.other:
        call slot2_set
.on:
        ld a,0x3F
        ld (0x9000),a
        ret
scc_deselect:
        ld a,(rom_slot2)
        call slot2_set
        ld a,(page2_bank)
        ld (ASCII16_PAGE2),a
        ret
slot2_set:
        ld b,a
        and 3
        ld c,a                          ; C = primary slot
        in a,(0xA8)
        ld d,a
        bit 7,b
        jr z,.primary
        ld a,c                          ; page 3 in that primary slot
        rrca
        rrca
        ld e,a
        ld a,d
        and 0x3F
        or e
        out (0xA8),a
        ld a,(0xFFFF)                   ; its secondary register: page 2's
        cpl                             ; bits from B
        and 0xCF
        ld e,a
        ld a,b
        and 0x0C
        add a,a
        add a,a
        or e
        ld (0xFFFF),a
        ld a,d
        out (0xA8),a                    ; (page 3 back)
.primary:
        ld a,c
        rrca
        rrca
        rrca
        rrca
        ld e,a
        ld a,d
        and 0xCF
        or e
        out (0xA8),a
        ret

; (scc_detect: src/scc_init.asm, copied to RAM for start-up; scc_write:
; src/scc2.asm, in the RAM code)

; page 2 = the SCC: channel 3's waveform, the NES triangle's 32 steps
; (15 .. 0, 0 .. 15) at 2 x scc_level a step
scc_tri:
        ld a,(scc_level)
        ld c,a
        add a,a
        ld b,a                          ; B = a step
        ld a,c
        add a,a
        add a,a
        add a,a
        add a,a
        sub c                           ; 15 x level
        ld hl,SCC_WAVE+64
        ld e,16
.down:
        ld (hl),a
        inc hl
        sub b
        dec e
        jr nz,.down
        add a,b
        ld e,16
.up:
        ld (hl),a
        inc hl
        add a,b
        dec e
        jr nz,.up
        ret

; Debug menu (experimental, for a MegaRAM with an SCC that also holds the
; game, e.g. a WonderTANG with its SCC+ on): an SCC in this cartridge's own
; slot? 0x9800 must be writable with 0x3F at 0x9000 and its frequency
; register (0x9880, write-only on an SCC) must not read back. All of it
; with the unused bank at 0x8000. Found: the music's chip.
scc_own:
        IF ROM_BANKS < 64
        ret                             ; (no unused bank in a smaller ROM)
        ELSE
        di
        ld a,SCC_SCRATCH
        ld (ASCII16_PAGE2),a
        ld a,0x3F
        ld (0x9000),a
        ld hl,SCC_WAVE
        ld a,(hl)
        cpl
        ld (hl),a
        cp (hl)
        jr nz,.no
        ld hl,SCC_FREQ
        ld (hl),0x5A
        ld a,(hl)
        cp 0x5A
        jr z,.no                        ; (reads back: memory)
        ld a,(rom_slot2)
        ld (scc_slot),a
        ld a,1
        ld (scc_found),a
        ld (chip_sel),a
        ld a,SCC_PSG_ATTEN
        ld (psg_atten),a
        ld a,0xFF
        ld (scc_duty),a
        ld (scc_duty+1),a
        call scc_tri
        xor a
        ld (SCC_VOL),a
        ld (SCC_VOL+1),a
        ld (SCC_VOL+2),a
        ld a,7
        ld (SCC_ENABLE),a
.no:
        ld a,(page2_bank)
        ld (ASCII16_PAGE2),a
        ei
        ret
        ENDIF
