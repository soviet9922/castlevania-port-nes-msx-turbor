; ---------------------------------------------------------------------------
; The debug menu's part in RAM (the menu itself is in Simon's bank,
; src/debugmenu.asm): it maps that bank, runs the menu, then starts the game
; (loading an area maps the area's bank at 0x8000, so not from there).
; ---------------------------------------------------------------------------

debug_entry:
        ld a,PLAYER_BANK
        ld (page2_bank),a
        ld (ASCII16_PAGE2),a
        xor a                           ; the menu: one name table, no display
        ld (msx2),a                     ; adjust (the interrupts leave them)
        ld bc,(VRAM_PNT >> 10) * 256 + 2
        call vdp_wreg
        ld a,(RG18SAV)
        and 0xF0
        ld b,a
        ld c,18
        call vdp_wreg
        call debug_menu
dbg_start:
        xor a
        ld (dbg_active),a
        ld (dbg_go),a
        call music_stop
        di
        ld a,(RG8SAV)                   ; sprites back on
        and 0xFD
        ld (RG8SAV),a
        ld b,a
        ld c,8
        call vdp_wreg
        ei
        ld a,(vdp38)                    ; the video mode chosen (a real MSX2:
        ld hl,dbg_video                 ; always MSX2)
        or (hl)
        ld (msx2),a
        ld hl,pc_cache                  ; (Simon's slots: written either way
        ld b,48                         ; since, unknown)
.pc:
        ld (hl),0
        inc hl
        djnz .pc
        ld a,(vdp38)                    ; a V9958: MSK (the left 8 px) only as
        or a                            ; an MSX2+ (CMD on: Simon's poses)
        jr nz,.r25
        ld a,(msx2)
        or a
        ld b,0x42
        jr z,.mask
        ld b,0x40
.mask:
        ld c,25
        call vdp_wreg
.r25:
        call new_game                   ; (area 0)
        ld a,(dbg_stage)
        dec a
        ret z
        ld e,a                          ; another stage: its first area
        ld d,0
        ld hl,dbg_stage_area
        add hl,de
        ld a,(hl)
        call load_area
        call set_stage_time
        ld a,1
        ld (hud_dirty),a
        ret


; every frame of the game: infinite health and time
debug_tick:
        ld a,(dbg_hp)
        or a
        jr z,.time
        ld a,(hp)
        cp HP_MAX
        jr z,.time
        ld a,HP_MAX
        ld (hp),a
        ld a,1
        ld (hud_dirty),a
.time:
        ld a,(dbg_time)
        or a
        ret z
        xor a                           ; the timer never reaches a step
        ld (time_t),a
        ret

; the first area of stages 1-18 (255: not in the port yet)
dbg_stage_area:
        db 0, 2, 4, 5, 7, 9, 11, 13, 15, 16, 17, 18
        db 19, 21, 23, 25, 26, 28

