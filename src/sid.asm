; ---------------------------------------------------------------------------
; The SID (MOS 6581 / 8580) of a PlaySoniq cartridge: I/O port 0x2A takes a
; register number (0-24), port 0x2B its value, no waits. The music plays on
; it when it is found and the debug menu or the start-up choice picks it
; (tools/convert_sound.py makes the streams). Voices 1-3 play the NES pulses
; (pulse waveform, the NES duty as the pulse width) and the triangle
; (triangle waveform); the noise stays on the PSG (src/sound.asm).
;
; Loudness: every voice has attack 0 and decay 0 (2 and 6 ms), release 0,
; and its sustain level is the NES's 4-bit volume. A new NES note, or a
; louder volume (the SID's envelope doesn't rise to a higher sustain level
; by itself), gates the voice off and on again: a new attack.
;
; This code is in the RAM code's bank, run from 0x8000: bank 0 is full.
; ---------------------------------------------------------------------------

SID_REG         equ 0x2A
SID_VAL         equ 0x2B

; Start-up, interrupts off: sid_found when port 0x2A reads back what was
; written to it (a PlaySoniq; elsewhere the port reads 0xFF), and the chip
; reset
sid_detect:
        xor a
        ld (sid_found),a
        ld a,0x0A
        out (SID_REG),a
        in a,(SID_REG)
        cp 0x0A
        ret nz
        ld a,0x05
        out (SID_REG),a
        in a,(SID_REG)
        cp 0x05
        ret nz
        ld a,1
        ld (sid_found),a
        ld a,15
        ld (sid_level),a
        ; fall through

; every register 0, then the shadow copies "unknown" (the next frame writes
; them all); master volume 0 until the music plays
sid_reset:
        ld b,0
.clr:
        xor a
        call sid_out
        inc b
        ld a,b
        cp 25
        jr c,.clr
        xor a
        ld (sid_on),a
        ld (sid_vol_sh),a
        ld hl,sid_shadow
        ld b,18
.sh:
        ld (hl),0xFF
        inc hl
        djnz .sh
        ret

; register B <- A (keeps BC, DE, HL, IX, IY)
sid_out:
        push af
        ld a,b
        out (SID_REG),a
        pop af
        out (SID_VAL),a
        ret

; Sound interrupt (interrupts off), with this bank at 0x8000: MSX-MUSIC's
; channels (src/fm.asm), then the SID's voices
chip_frame:
        ld a,(fm_found)
        or a
        call nz,fm_write
        ; fall through

; the SID music's voices 1-3, or gated off (once) when it isn't playing
sid_write:
        ld a,(sid_found)
        or a
        ret z
        ld a,(mus_chip)
        cp 3
        jr nz,.off
        ld a,(mus_state+SS_ON)
        or a
        jr nz,.on
.off:
        ld a,(sid_on)
        or a
        ret z
        xor a
        ld (sid_on),a
        ld (sid_vol_sh),a
        ld b,24                         ; master volume 0, voices gated off
        call sid_out
        ld b,4
        call sid_out
        ld b,11
        call sid_out
        ld b,18
        call sid_out
        ld hl,sid_shadow+3              ; (their control registers and the
        ld b,3                          ; stream's volume bytes "unknown")
.unk:
        ld (hl),0xFF
        inc hl
        inc hl
        ld (hl),0xFF
        inc hl
        inc hl
        inc hl
        inc hl
        djnz .unk
        ret
.on:
        ld a,1
        ld (sid_on),a
        ld a,(sid_level)                ; master volume (filters off)
        ld hl,sid_vol_sh
        cp (hl)
        jr z,.voices
        ld (hl),a
        ld b,24
        call sid_out
.voices:
        ld ix,mus_state+SS_REGS         ; IX: the voice's frequency in the stream
        ld iy,sid_shadow                ; IY: its shadow copies
        ld c,0                          ; C: its first register (0, 7, 14)
        ld e,0                          ; E: the voice (0-2)
.voice:
        ld a,(ix+0)                     ; frequency low, high
        cp (iy+0)
        jr z,.f_hi
        ld (iy+0),a
        ld b,0
        call sid_outc
.f_hi:
        ld a,(ix+1)
        cp (iy+1)
        jr z,.pw
        ld (iy+1),a
        ld b,1
        call sid_outc
.pw:
        ld a,e                          ; pulse width (voices 1, 2): the duty,
        cp 2                            ; stream register 7 bits 0-1 (pulse
        jr nc,.vol                      ; 1), 2-3 (pulse 2)
        ld a,(mus_state+SS_REGS+7)
        bit 0,e
        jr z,.d1
        rrca
        rrca
.d1:
        and 3
        ld hl,sid_widths
        add a,l
        ld l,a
        jr nc,.w
        inc h
.w:
        ld a,(hl)
        cp (iy+2)
        jr z,.vol
        ld (iy+2),a
        ld b,3                          ; (width bits 8-11; bits 0-7 stay 0)
        call sid_outc
.vol:
        push de
        ld hl,mus_state+SS_REGS+8       ; the stream's byte for this voice:
        ld d,0                          ; volume (bits 0-3), flip (bit 4)
        add hl,de
        ld d,(hl)
        ld l,0                          ; L: a new attack
        ld a,d
        xor (iy+5)
        and 0x10
        jr z,.same_note
        inc l                           ; the NES started the note again
.same_note:
        ld (iy+5),d
        ld a,d                          ; sustain level = volume, release 0
        and 15
        add a,a
        add a,a
        add a,a
        add a,a
        ld h,(iy+4)                     ; (H: the old one)
        cp h
        jr z,.ctl
        ld (iy+4),a
        jr c,.sr                        ; softer: the envelope follows
        inc h
        jr z,.sr                        ; (unknown before)
        ld l,1                          ; louder: it doesn't: a new attack
.sr:
        ld b,6
        call sid_outc
.ctl:
        ld a,e                          ; pulse (voices 1, 2) or triangle
        cp 2                            ; (voice 3), the gate on while the
        ld a,0x40                       ; volume isn't 0
        jr c,.wave
        ld a,0x10
.wave:
        ld h,a
        ld a,d
        and 15
        jr z,.gated
        inc h
.gated:
        ld a,l                          ; a new attack with the gate on: the
        or a                            ; gate off first
        jr z,.write
        bit 0,h
        jr z,.write
        ld a,h
        dec a
        ld b,4
        call sid_outc
        ld (iy+3),a
.write:
        ld a,h
        cp (iy+3)
        jr z,.next
        ld (iy+3),a
        ld b,4
        call sid_outc
.next:
        pop de
        inc ix
        inc ix
        ld a,c
        add a,7
        ld c,a
        ld a,iyl                        ; (IY += 6)
        add a,6
        ld iyl,a
        jr nc,.iy
        inc iyh
.iy:
        inc e
        ld a,e
        cp 3
        jp c,.voice
        ret

; register C + B <- A (keeps BC, DE, HL, IX, IY)
sid_outc:
        push af
        ld a,b
        add a,c
        out (SID_REG),a
        pop af
        out (SID_VAL),a
        ret

; pulse width bits 8-11 by NES duty: 12.5, 25, 50, 75 %
sid_widths:     db 0x02, 0x04, 0x08, 0x0C
