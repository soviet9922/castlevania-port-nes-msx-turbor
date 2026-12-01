; ---------------------------------------------------------------------------
; The port's own title and ending screens (in Simon's bank: screen_call, src/
; screens_ram.asm, maps it). Text only: the game's name in big letters made
; from the MSX's own font, the conversion credit, a key prompt. No sprites
; while they are up; the game's set-up comes back with the next area load.
; ---------------------------------------------------------------------------

SCR_BIG         equ 0x80                ; tiles for the big letters (4 each)
SCR_MOON        equ 0xC0                ; band 0 tiles: the moon (36), a star
SCR_BLINK       equ 32                  ; frames the key prompt is shown / hidden

; Before a new game: the title, until a key
title_screen:
        IF DEBUG_MENU
        ld a,(dbg_go)                   ; (the tests start a game this way:
        or a                            ; no title, no walk-in)
        ret nz
        ENDIF
        call scr_open
        call scr_moon                   ; the moon, top right, and stars
        ld a,0x08                       ; the name, big, rows 9-10 (band 1)
        ld (scr_band),a
        ld hl,scr_name
        ld de,VRAM_PNT+9*32+5
        call scr_big
        ld hl,scr_msx
        ld de,VRAM_PNT+13*32+5
        call scr_print
        ld hl,scr_credit
        ld de,VRAM_PNT+21*32+6
        call scr_print
        ld de,VRAM_PNT+17*32+9
        ld bc,0                         ; (no wait before the key)
        call scr_key
        ld a,INTRO_WALK                 ; stage 1: Simon walks in
        ld (intro_t),a
        jp scr_close

; After stage 18: the ending (its music), until a key
ending_screen:
        call scr_open
        ld a,SND_ENDING
        call music_restart
        xor a                           ; (the name: band 0)
        ld (scr_band),a
        ld hl,scr_name
        ld de,VRAM_PNT+3*32+5
        call scr_big
        ld hl,scr_end1
        ld de,VRAM_PNT+8*32+7
        call scr_print
        ld hl,scr_end2
        ld de,VRAM_PNT+11*32+12
        call scr_print
        ld hl,scr_score
        ld de,VRAM_PNT+14*32+10
        call scr_print
        ld hl,score+2                   ; the score: 6 BCD digits
        ld b,3
.digits:
        ld a,(hl)
        rrca
        rrca
        rrca
        rrca
        call .digit
        ld a,(hl)
        call .digit
        dec hl
        djnz .digits
        ld hl,scr_credit
        ld de,VRAM_PNT+18*32+6
        call scr_print
        ld de,VRAM_PNT+21*32+9
        ld bc,180                       ; (3 s before a key counts)
        call scr_key
        call music_stop
        jp scr_close
.digit:
        and 15
        add a,'0'
        out (VDP_DATA),a
        jp vpace

; Stage 18's clear (game_ending, src/screens_ram.asm): the ending screen,
; then the second quest (the NES's: from stage 1 again with the score and
; lives kept). load_area maps another bank: it is the last thing done here
ending_quest:
        xor a
        ld (clear_phase),a
        call ending_screen
        ld a,1
        ld (quest),a
        ld a,BOSS_HP
        ld (boss_hp),a
        di
        call hud_draw
        ei
        call restart_section_vars
        ld hl,TIME_START
        ld (time_bcd),hl
        ld a,INTRO_WALK
        ld (intro_t),a
        xor a
        jp load_area

; the screen's set-up: one name table and scroll all screen long, no
; sprites, its palette, the font in all three bands, the screen cleared
scr_open:
        call music_stop
        di
        ld a,(msx2)                     ; (the MSX2's table switch: off)
        ld (scr_msx2),a
        xor a
        ld (msx2),a
        ld (scroll_r26),a
        ld (scroll_r27),a
        ld bc,(VRAM_PNT >> 10) * 256 + 2
        call vdp_wreg
        ld a,(RG18SAV)
        and 0xF0
        ld b,a
        ld c,18
        call vdp_wreg
        ld a,(RG8SAV)                   ; no sprites
        or 0x02
        ld (RG8SAV),a
        ld b,a
        ld c,8
        call vdp_wreg
        ld hl,scr_palette               ; the screens' colours
        ld c,0
.pal:
        di
        ld a,c
        out (VDP_CTRL),a
        ld a,0x80|16
        out (VDP_CTRL),a
        ld a,(hl)
        out (VDP_PAL),a
        inc hl
        ld a,(hl)
        out (VDP_PAL),a
        inc hl
        ei
        inc c
        ld a,c
        cp 16
        jr c,.pal
        call vram_r14_zero
        ld hl,VRAM_PNT                  ; blank
        ld bc,32*24
        ld a,' '
        call vram_fill
        ld b,2                          ; the font in all three bands, white
.font:                                  ; on black
        push bc
        ld a,b
        add a,a
        add a,a
        add a,a
        inc a
        ld d,a                          ; DE = band * 0x800 + 0x20 * 8
        ld e,0
        push de
        ld hl,(CGTABL)
        ld bc,0x20*8
        add hl,bc
        ex de,hl
        ld bc,VRAM_PGT
        add hl,bc
        ex de,hl
        ld bc,64*8
        call vram_copy
        pop hl
        ld bc,VRAM_CT
        add hl,bc
        ld bc,64*8
        ld a,0xF1
        call vram_fill
        pop bc
        dec b
        jp p,.font
        ld a,(RG1SAV)                   ; display on
        or 0x40
        ld b,a
        ld c,1
        call vdp_wreg
        ei
        ret

; back to the game's set-up (the next area load redraws the screen)
scr_close:
        di
        ld a,(RG8SAV)                   ; sprites again
        and 0xFD
        ld (RG8SAV),a
        ld b,a
        ld c,8
        call vdp_wreg
        ld hl,VRAM_PNT
        ld bc,32*24
        xor a
        call vram_fill
        ld a,(scr_msx2)
        ld (msx2),a
        ei
        ret

; HL = text (0 at the end), DE = name table address
scr_print:
        ex de,hl
        call vram_set_write
        ex de,hl
.lp:
        ld a,(hl)
        or a
        ret z
        out (VDP_DATA),a
        call vpace
        inc hl
        jr .lp

; HL = text (capitals and spaces, 0 at the end), DE = name table address of
; its top left: each letter twice the size, in 4 tiles from SCR_BIG on
; (made from the BIOS font: each pixel 2 x 2), red at the top to yellow
scr_big:
        ld a,SCR_BIG
        ld (scr_tile),a
.letter:
        ld a,(hl)
        or a
        ret z
        inc hl
        push hl
        push de
        cp ' '
        jr z,.next
        call .make                      ; its 4 tiles
        pop de
        push de
        ld a,(scr_tile)                 ; top row: tile, tile + 1
        call .two
        pop de
        push de
        ld hl,32
        add hl,de
        ex de,hl
        ld a,(scr_tile)                 ; bottom: tile + 2, tile + 3
        add a,2
        call .two
        ld a,(scr_tile)
        add a,4
        ld (scr_tile),a
.next:
        pop de
        inc de
        inc de
        pop hl
        jr .letter
.two:
        push af
        ex de,hl
        call vram_set_write
        pop af
        out (VDP_DATA),a
        call vpace
        inc a
        out (VDP_DATA),a
        jp vpace
; A = character: tiles scr_tile .. +3 (patterns and colours)
.make:
        sub 0x20                        ; its 8 font rows into scr_glyph
        ld l,a
        ld h,0
        add hl,hl
        add hl,hl
        add hl,hl
        ld de,0x20*8
        add hl,de
        ld de,(CGTABL)
        add hl,de
        ld de,scr_glyph
        ld bc,8
        ldir
        ld a,(scr_tile)                 ; patterns: VRAM_PGT + the band's
        ld l,a                          ; 2 KB + tile * 8
        ld h,0
        add hl,hl
        add hl,hl
        add hl,hl
        ld a,(scr_band)
        add a,h
        ld h,a
        push hl
        call vram_set_write
        ld c,0                          ; tile 0: rows 0-3, left nibbles
        call .quarter
        ld c,1                          ; tile 1: rows 0-3, right
        call .quarter
        ld c,4                          ; tile 2: rows 4-7, left
        call .quarter
        ld c,5                          ; tile 3: rows 4-7, right
        call .quarter
        pop hl
        ld de,VRAM_CT
        add hl,de
        call vram_set_write
        ld b,2                          ; colours: the top tiles' 8 rows, then
.ct:                                    ; the bottom's, twice (left, right)
        push bc
        ld hl,scr_grad
        ld a,2
        sub b
        add a,a
        add a,a
        add a,a                         ; (top: 0, bottom: 8)
        ld e,a
        ld d,0
        add hl,de
        ld b,2
.ct_lr:
        push bc
        push hl
        ld b,8
.ct_row:
        ld a,(hl)
        out (VDP_DATA),a
        call vpace
        inc hl
        djnz .ct_row
        pop hl
        pop bc
        djnz .ct_lr
        pop bc
        djnz .ct
        ret
; C = first glyph row (0 / 4) + 1 for the right half: 4 rows, each twice
.quarter:
        ld b,4
        ld a,c
        and 4
        ld e,a
        ld d,0
        ld hl,scr_glyph
        add hl,de
.q_row:
        ld a,(hl)
        bit 0,c
        jr nz,.right
        rrca
        rrca
        rrca
        rrca
.right:
        and 15
        push hl
        ld e,a
        ld d,0
        ld hl,scr_wide
        add hl,de
        ld a,(hl)                       ; the 4 pixels, each twice as wide
        pop hl
        out (VDP_DATA),a
        call vpace
        out (VDP_DATA),a                ; (and twice as high)
        call vpace
        inc hl
        djnz .q_row
        ret

; the title's crescent moon (src/moon.inc) at rows 1-6, columns 24-29, and
; stars
scr_moon:
        ld hl,moon_pgt
        ld de,VRAM_PGT+SCR_MOON*8
        ld bc,36*8
        call vram_copy
        ld hl,moon_ct
        ld de,VRAM_CT+SCR_MOON*8
        ld bc,36*8
        call vram_copy
        ld hl,scr_star_pgt              ; the star: the tile after them
        ld de,VRAM_PGT+(SCR_MOON+36)*8
        ld bc,8
        call vram_copy
        ld hl,scr_star_ct
        ld de,VRAM_CT+(SCR_MOON+36)*8
        ld bc,8
        call vram_copy
        ld hl,VRAM_PNT+1*32+24
        ld c,SCR_MOON
        ld b,6
.row:
        push bc
        push hl
        call vram_set_write
        ld b,6
.tile:
        ld a,c
        out (VDP_DATA),a
        call vpace
        inc c
        djnz .tile
        pop hl
        ld de,32
        add hl,de
        pop bc
        ld a,c
        add a,6
        ld c,a
        djnz .row
        ld hl,scr_stars                 ; the stars: name table offsets
.star:
        ld e,(hl)
        inc hl
        ld d,(hl)
        inc hl
        ld a,d
        or e
        ret z
        push hl
        ld hl,VRAM_PNT
        add hl,de
        call vram_set_write
        ld a,SCR_MOON+36
        out (VDP_DATA),a
        call vpace
        pop hl
        jr .star

; DE = the key prompt's name table address, BC = frames before a key
; counts: blink "PUSH SPACE KEY" until SPACE or the whip
scr_key:
        ld (scr_at),de
        ld (scr_wait),bc
        ld a,1
        ld (scr_blink),a
.frame:
        call wait_frame
        call read_input
        ld hl,scr_blink
        dec (hl)
        jr nz,.held
        ld (hl),SCR_BLINK*2
.held:
        ld a,(hl)
        cp SCR_BLINK+1
        ld hl,scr_push
        jr nc,.show
        ld hl,scr_blank
.show:
        ld de,(scr_at)
        di
        call scr_print
        ei
        ld hl,(scr_wait)
        ld a,h
        or l
        jr z,.keys
        dec hl
        ld (scr_wait),hl
        jr .frame
.keys:
        ld a,(jump_pressed)
        ld hl,whip_pressed
        or (hl)
        jr z,.frame
        ret

scr_stars:      dw 0*32+3, 2*32+12, 1*32+19, 4*32+7, 6*32+15, 3*32+31, 7*32+21, 5*32+2
                dw 0*32+28, 7*32+30, 0
        INCLUDE "moon.inc"              ; (moon_pgt, moon_ct: tools/gen_moon.py)
scr_star_pgt:   db 0x00, 0x00, 0x00, 0x10, 0x00, 0x00, 0x00, 0x00
scr_star_ct:    ds 8, 0xF1
scr_name:       db "CASTLEVANIA", 0
scr_msx:        db "MSX2 / MSX2+ / TURBO R", 0
scr_credit:     db "CONVERTED BY SOVIET", 0
scr_end1:       db "DRACULA IS DEFEATED", 0
scr_end2:       db "THE END", 0
scr_score:      db "SCORE ", 0
scr_push:       db "PUSH SPACE KEY", 0
scr_blank:      db "              ", 0
scr_wide:       db 0x00, 0x03, 0x0C, 0x0F, 0x30, 0x33, 0x3C, 0x3F   ; 4 bits -> 8
                db 0xC0, 0xC3, 0xCC, 0xCF, 0xF0, 0xF3, 0xFC, 0xFF
scr_grad:       db 0x81, 0x81, 0x81, 0x81, 0x91, 0x91, 0x91, 0x91   ; red ..
                db 0x91, 0x91, 0xA1, 0xA1, 0xA1, 0xA1, 0xB1, 0xB1   ; .. yellow
scr_palette:                            ; the MSX's own colours, 10 and 13 orange
                                        ; for the moon (V9938: R<<4|B, G)
                db 0x00, 0x00, 0x00, 0x00, 0x11, 0x06, 0x33, 0x07
                db 0x17, 0x01, 0x27, 0x03, 0x51, 0x01, 0x27, 0x06
                db 0x71, 0x01, 0x73, 0x03, 0x71, 0x04, 0x64, 0x06   ; (10: orange)
                db 0x11, 0x04, 0x50, 0x02, 0x55, 0x05, 0x77, 0x07   ; (13: dark orange)

; (scratch: these are in the RAM the area overlays use, free here)
scr_tile        equ OVL_BASE            ; 1  the next big letter's first tile
scr_glyph       equ scr_tile+1          ; 8  a font character's rows
scr_at          equ scr_glyph+8         ; 2  the key prompt's address
scr_wait        equ scr_at+2            ; 2  frames before a key counts
scr_blink       equ scr_wait+2          ; 1  the prompt's blink count
scr_msx2        equ scr_blink+1         ; 1  msx2 while a screen is up
scr_band        equ scr_msx2+1          ; 1  the big letters' band, x 0x800 (high byte)
