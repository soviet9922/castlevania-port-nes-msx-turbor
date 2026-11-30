; ---------------------------------------------------------------------------
; Interrupts
;
;  VBLANK (H.TIMI): reset horizontal scroll to 0 so the HUD stays fixed,
;                   signal the main loop.
;  Line   (H.KEYI): at SPLIT_LINE, apply the camera scroll for the playfield,
;                   then step the music and effects: one step every frame
;                   however long the game's frame takes, out of the vertical
;                   blank the game's VRAM work needs (the BIOS has saved
;                   every register).
;
; The BIOS calls H.KEYI for every interrupt before it reads S#0, so the
; line interrupt flag (S#1 bit 0) must be cleared here and S#0 must be
; selected again before returning. A VBLANK is handled in H.KEYI too: it
; reads S#0 itself, so the BIOS then finds no VBLANK and skips its own
; VBLANK work (H.TIMI stays as the way in on a BIOS that reads S#0 first).
; ---------------------------------------------------------------------------

install_irq:
        di
        ld a,0xC3                       ; JP opcode
        ld (H_KEYI),a
        ld (H_TIMI),a
        ld hl,irq_line
        ld (H_KEYI+1),hl
        ld hl,irq_vblank
        ld (H_TIMI+1),hl

        ld bc,0x6201                    ; R#1: display on, VBLANK int, 16x16 sprites
        call vdp_wreg
        ld a,b
        ld (RG1SAV),a
        ld bc,0x1400                    ; R#0: Graphic 3 + line interrupt (IE1)
        call vdp_wreg
        ld a,b
        ld (RG0SAV),a
        ret

irq_vblank:
        xor a
        out (VDP_CTRL),a
        ld a,0x80|27
        out (VDP_CTRL),a
        xor a
        out (VDP_CTRL),a
        ld a,0x80|26
        out (VDP_CTRL),a
        ld a,(msx2)                     ; an MSX2: the HUD's R#18 and name table
        or a
        jr z,.v58
        ld a,(RG18SAV)
        and 0xF0
        out (VDP_CTRL),a
        ld a,0x80|18
        out (VDP_CTRL),a
        ld a,VRAM_PNT >> 10
        out (VDP_CTRL),a
        ld a,0x80|2
        out (VDP_CTRL),a
        xor a                           ; (the playfield's split: still to come)
        ld (split_done),a
.v58:

        ld a,1
        ld (frame_ready),a
        ld hl,(frame_count)
        inc hl
        ld (frame_count),hl
        ret

; MSX2, interrupts off: A = split_go (1: st_r18/st_r2 are the new scroll,
; 2: sp_r5/sp_r6 the new sprite page) applied, then R#2 and R#18 written
split_apply:
        or a
        jr z,.regs
        rrca
        jr nc,.no_scroll
        ld hl,(st_r18)                  ; (st_r18, st_r2 -> scroll_r18, _r2)
        ld (scroll_r18),hl
.no_scroll:
        rrca
        jr nc,.no_page
        ld a,(sp_r5)                    ; the sprite page, with them
        out (VDP_CTRL),a
        ld a,0x80|5
        out (VDP_CTRL),a
        ld a,(sp_r6)
        out (VDP_CTRL),a
        ld a,0x80|6
        out (VDP_CTRL),a
.no_page:
        xor a
        ld (split_go),a
.regs:
        ld a,(scroll_r2)
        ld (nt_irq_r2),a
        out (VDP_CTRL),a
        ld a,0x80|2
        out (VDP_CTRL),a
        ld a,(scroll_r18)
        out (VDP_CTRL),a
        ld a,0x80|18
        out (VDP_CTRL),a
        ret

irq_line:
        ld a,1                          ; select S#1
        out (VDP_CTRL),a
        ld a,0x80|15
        out (VDP_CTRL),a
        in a,(VDP_CTRL)                 ; read S#1 (clears FH)
        ld b,a
        xor a                           ; back to S#0 for the BIOS
        out (VDP_CTRL),a
        ld a,0x80|15
        out (VDP_CTRL),a
        rr b                            ; FH -> carry
        jr c,.line
        in a,(VDP_CTRL)                 ; not the line: S#0 (clears F), so the
        rlca                            ; BIOS, which reads it next, skips its
        ret nc                          ; VBLANK work (key scan: the game reads
        jp irq_vblank                   ; the keys itself); ours here instead
.line:

        ld a,(scroll_r27)
        out (VDP_CTRL),a
        ld a,0x80|27
        out (VDP_CTRL),a
        ld a,(scroll_r26)
        out (VDP_CTRL),a
        ld a,0x80|26
        out (VDP_CTRL),a
        ld a,(msx2)                     ; an MSX2: the playfield's name table
        or a                            ; and R#18 (src/scroll2.asm)
        jr z,.v58
        ld a,1
        ld (split_done),a
        ld a,(split_go)                 ; what the last VBLANK work set
        call split_apply
.v58:

        ld hl,(line_irq_count)
        inc hl
        ld (line_irq_count),hl
        jp sound_frame                  ; (puts page2_bank back at 0x8000)
