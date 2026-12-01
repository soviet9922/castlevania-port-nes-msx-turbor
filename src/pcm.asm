; ---------------------------------------------------------------------------
; The turbo R's PCM: Simon's hurt sound, the NES game's only sample (made
; from your ROM by tools/convert_sound.py: 8 bits, 15734 Hz). In the RAM
; code's bank, run from 0x8000 (hurt_sound, src/screens_ram.asm, maps it).
;
; Each byte goes to the D/A converter (port 0xA4) when the PCM's own 15.7
; kHz counter (port 0xA4 read, bits 0-1) moves on, so it plays at that rate
; on the R800 and the Z80 alike. About 43 ms; interrupts stay on (the
; scroll split and the music go on, a few samples late around them).
; ---------------------------------------------------------------------------

PCM_DATA        equ 0xA4                ; write: D/A; read: bits 0-1 the counter
PCM_CTRL        equ 0xA5

pcm_play:
        IF PCM_HURT_LEN
        ld a,3                          ; D/A on, sound on
        out (PCM_CTRL),a
        ld hl,pcm_hurt
        ld bc,PCM_HURT_LEN
.next:
        in a,(PCM_DATA)
        and 3
        ld e,a
.tick:
        in a,(PCM_DATA)
        and 3
        cp e
        jr z,.tick
        ld a,(hl)
        out (PCM_DATA),a
        inc hl
        dec bc
        ld a,b
        or c
        jr nz,.next
        ld a,0x80                       ; (back to the middle: silence)
        out (PCM_DATA),a
        ENDIF
        ret

        IF PCM_HURT_LEN
pcm_hurt:       INCBIN "pcm_hurt.bin"
        ENDIF
