; ---------------------------------------------------------------------------
; Simon's sprite frames, in his own ROM bank (run with it mapped at 0x8000).
;
; A Z80 MSX cannot write the VDP fast enough for a whole pose in the
; vertical blank: in screen 4 the V99x8 gives the CPU few access slots there
; and drops writes closer than about 90 T-states. So every frame of his is
; kept in the VRAM above 0x8000 (player_vram_fill, once at start-up: see
; tools/areas_asm.py, player_vram) and a pose change is 2 or 3 VDP commands
; (HMMM: the V9958 runs them in screen 4 with R#25 CMD set, on the screen 8
; layout of 256-byte lines) instead of up to 528 CPU writes.
; ---------------------------------------------------------------------------

; Start-up (interrupts off): an MSX2 (V9938, VDP ID 0 in S#1) or not
detect_vdp:
        ld a,1
        out (VDP_CTRL),a
        ld a,0x80|15
        out (VDP_CTRL),a
        in a,(VDP_CTRL)                 ; S#1: ID in bits 5-1
        ld b,a
        xor a
        out (VDP_CTRL),a
        ld a,0x80|15
        out (VDP_CTRL),a
        ld a,b
        and 0x3E
        ld a,1
        jr z,.v9938
        xor a
.v9938:
        ld (msx2),a
        ld (vdp38),a
        ret

; ---------------------------------------------------------------------------
vdp_init:
        ld hl,vdp_reg_table
.lp:
        ld a,(hl)
        cp 0xFF
        jr z,.regs_done
        ld c,a
        inc hl
        ld b,(hl)
        inc hl
        call vdp_wreg
        jr .lp
.regs_done:
        ; (the palette comes with each area, see load_area)
        ; clear both sprite pages (0x0000-0x7FFF): a real MSX's VRAM holds
        ; garbage at power-on (C-BIOS clears it), and a garbage sprite list
        ; keeps the VDP busy enough to drop writes
        ld hl,0
        ld bc,0x8000
        xor a
        call vram_fill
        ; the address counter carried past 0x3FFF into R#14: reset it,
        ; otherwise every later write would land at 0x4000+
        ld bc,0x000E
        jp vdp_wreg

vdp_reg_table:
        db 0,  0x04                     ; Graphic 3, line interrupt off (for now)
        db 1,  0x02                     ; display off, VBLANK int off, 16x16 sprites
        db 2,  VRAM_PNT >> 10
        db 3,  0xFF                     ; colour table at 0x2000 (3 bands)
        db 4,  0x03                     ; pattern table at 0x0000 (3 bands)
        db 5,  0x3F                     ; SAT at 0x1E00 (colour table at 0x1C00)
        db 6,  VRAM_SPT >> 11
        db 7,  0x00                     ; backdrop colour 0
        db 8,  0x08                     ; 64K VRAM, sprites on, colour 0 transparent
        db 9,  0x00                     ; 192 lines, NTSC timing as set by BIOS
        db 10, 0x00
        db 11, 0x00
        db 14, 0x00
        db 15, 0x00
        db 19, SPLIT_LINE               ; line interrupt position
        db 23, 0x00                     ; no vertical scroll
        db 25, 0x42                     ; V9958: CMD = VDP commands in screen 4
                                        ; (src/player_bank.asm), MSK = hide
                                        ; the leftmost 8 px
        db 26, 0x00
        db 27, 0x00
        db 0xFF

; ---------------------------------------------------------------------------
; Upload all static graphics.
; ---------------------------------------------------------------------------
load_graphics:
        ; BIOS font, characters 0x20-0x5F, into band 0 (HUD lives there)
        ld hl,(CGTABL)
        ld de,0x20*8
        add hl,de
        ld de,VRAM_PGT+0x20*8
        ld bc,64*8
        call vram_copy
        ld hl,VRAM_CT+0x20*8
        ld bc,64*8
        ld a,0xF1                       ; white on black
        call vram_fill

        ; HUD tiles
        ld hl,hud_pgt
        ld de,VRAM_PGT+HUDT_HEART*8
        ld bc,HUD_TILE_COUNT*8
        call vram_copy
        ld hl,hud_ct
        ld de,VRAM_CT+HUDT_HEART*8
        ld bc,HUD_TILE_COUNT*8
        call vram_copy

        ; empty sprite lists on both pages (a list of zeros is 32 sprites
        ; on the top lines: the VDP then has no time left for our writes)
        xor a
        call .end
        ld a,1
.end:
        di
        ld hl,VRAM_SAT
        call vram_set_write_far
        ld a,SAT_END_Y
        out (VDP_DATA),a
        jp vram_r14_zero


fv_f            equ sv_cols                     ; (start-up scratch)
fv_n            equ sv_cols+1
fv_spr          equ sv_cols+2

; Start-up (interrupts off): every frame into the VRAM, as player_vram_tab
; places it
player_vram_fill:
        di                              ; (fv_addr: address writes)
        xor a
.frame:
        ld (fv_f),a
        call frame_address              ; IX = count, then 4 bytes per sprite
        ld a,(ix+0)
        ld (fv_n),a
        inc ix
        ld (fv_spr),ix
        ld a,(fv_f)
        ld l,a
        ld h,0
        ld e,l
        ld d,h
        add hl,hl
        add hl,hl
        add hl,hl
        add hl,de                       ; * 9
        ld de,player_vram_tab
        add hl,de
        call fv_addr                    ; the first (up to) 8 patterns
        ld a,(fv_n)
        cp 9
        jr c,.p1
        ld a,8
.p1:
        ld b,a
        call fv_pats
        ld a,(fv_n)
        sub 9
        jr c,.no_p2
        inc a
        push af
        call fv_addr                    ; the others
        pop bc
        call fv_pats
        jr .colours
.no_p2:
        inc hl
        inc hl
        inc hl
.colours:
        call fv_addr
        ld ix,(fv_spr)
        ld a,(fv_n)
        ld b,a
.c:
        push bc
        push hl
        ld l,(ix+3)                     ; player_sct + n*16
        ld h,0
        add hl,hl
        add hl,hl
        add hl,hl
        add hl,hl
        ld de,player_sct
        add hl,de
        ld b,16
        call vram_out_vb
        ld de,4
        add ix,de
        pop hl
        pop bc
        djnz .c
        ld a,(fv_f)
        inc a
        cp PLAYER_FRAME_COUNT
        jr c,.frame
        jp vram_r14_zero

; B patterns of the sprites at IX (advanced) to the VDP; keeps HL
fv_pats:
        push bc
        push hl
        ld l,(ix+2)                     ; player_spt + n*32
        ld h,0
        add hl,hl
        add hl,hl
        add hl,hl
        add hl,hl
        add hl,hl
        ld de,player_spt
        add hl,de
        ld b,32
        call vram_out_vb
        ld de,4
        add ix,de
        pop hl
        pop bc
        djnz fv_pats
        ret

; HL = x, y, width of a player_vram_tab rectangle: write address there
; (line 128 + y: from 0x8000); HL += 3
fv_addr:
        ld d,(hl)
        inc hl
        ld a,(hl)
        inc hl
        inc hl
        add a,128
        ld e,a
        ld a,0
        adc a,a                         ; line bit 8
        add a,a
        add a,a
        ld c,a
        ld a,e
        rlca
        rlca
        and 3
        or c                            ; address bits 16-14
        out (VDP_CTRL),a
        ld a,0x80|14
        out (VDP_CTRL),a
        ld a,d
        out (VDP_CTRL),a
        ld a,e
        and 0x3F
        or 0x40
        out (VDP_CTRL),a
        ret

; The game logic, after write_player_sprites (interrupts on): cur_frame's
; patterns and colours into the hidden page (spr_back), which the next
; VBLANK shows. Done when this returns. (Not in the VBLANK: on a turbo R
; every VDP access of the R800 waits, and the wait for the commands made
; the VBLANK work run past the HUD's scroll split.) At the castle gate
; (seq_kind 1): the CPU copy.
player_pose:
        ld a,(seq_kind)
        cp 1
        jp z,stream_cpu
        ld a,(msx2)                     ; (an MSX2: no VDP commands in screen 4)
        or a
        jp nz,stream_cpu
        ld a,(cur_frame)
        ld l,a
        ld h,0
        ld e,l
        ld d,h
        add hl,hl
        add hl,hl
        add hl,hl
        add hl,de                       ; * 9
        ld de,player_vram_tab
        add hl,de
        ld b,0x38                       ; patterns: VRAM_SPT, line 0x38
        call .rect
        ld b,0x39                       ; (sprites 8-10: the next line)
        inc hl
        inc hl
        ld a,(hl)
        dec hl
        dec hl
        or a
        call nz,.rect                   ; (width 0: none)
        jr nz,.colours
        inc hl
        inc hl
        inc hl
.colours:
        ld b,0x1C                       ; colours: VRAM_SCT, line 0x1C
        call .rect
        jp ce_wait                      ; the last one finished
; HL = x, y, width (0: 256) of the source; B = destination line in page 0.
; One HMMM to x 0 of that line in the hidden page; HL += 3; NZ.
.rect:
        ld a,(spr_back)                 ; page 1: 0x4000 on = 64 lines on
        rrca
        rrca
        add a,b
        ld b,a
        call ce_wait                    ; the one before finished
        di                              ; (a register write: 2 bytes)
        ld a,32                         ; R#32 on, auto-increment
        out (VDP_CTRL),a
        ld a,0x80|17
        out (VDP_CTRL),a
        ei                              ; (the interrupts leave R#17 alone)
        ld c,VDP_IND
        ld d,(hl)
        inc hl
        ld e,(hl)
        inc hl
        out (c),d                       ; SX
        xor a
        out (c),a
        ld a,e                          ; SY = 128 + y
        add a,128
        out (c),a
        ld a,0
        adc a,a
        out (c),a
        xor a
        out (c),a                       ; DX = 0
        out (c),a
        out (c),b                       ; DY
        out (c),a
        ld a,(hl)                       ; NX
        inc hl
        out (c),a
        or a
        ld a,0
        jr nz,.nx
        inc a                           ; (0: 256)
.nx:
        out (c),a
        ld a,1                          ; NY = 1
        out (c),a
        xor a
        out (c),a
        out (c),a                       ; CLR
        out (c),a                       ; ARG: VRAM to VRAM, right, down
        ld a,0xD0                       ; HMMM
        out (c),a
        or a                            ; (NZ)
        ret

; Wait until the VDP's command is done (S#2 CE), interrupts allowed between
; reads (the line interrupt selects S#1 and then S#0 itself). Keeps B.
ce_wait:
        di
        ld a,2
        out (VDP_CTRL),a
        ld a,0x80|15
        out (VDP_CTRL),a
        in a,(VDP_CTRL)
        ld c,a
        xor a
        out (VDP_CTRL),a
        ld a,0x80|15
        out (VDP_CTRL),a
        ei
        rr c
        jr c,ce_wait
        ret

; The castle gate: the CPU writes the frame (clip_pattern cuts it), into
; the hidden page while the picture is drawn: interrupts stay on
stream_cpu:
        ld a,(cur_frame)
        call frame_address
        ld b,(ix+0)
        inc ix
        ld c,0                          ; sprite / pattern slot
.lp:
        push bc
        ld a,(spr_back)                 ; already in this page's slot (same
        ld l,a                          ; pattern and colours, not cut off at
        ld h,0                          ; the gate): nothing to write
        add hl,hl
        add hl,hl
        add hl,hl
        ld d,h
        ld e,l
        add hl,hl
        add hl,de                       ; page * 24
        ld e,c
        ld d,0
        add hl,de
        add hl,de                       ; + slot * 2
        ld de,pc_cache
        add hl,de
        ld (pc_ptr),hl
        ld a,(seq_kind)                 ; (a sprite number's colours are
        cp 1                            ; shared with the objects: when they
        jr z,.clipped                   ; write theirs, sprite_write forgets
        ld a,(ix+2)                     ; Simon's, src/vdp.asm)
        inc a
        cp (hl)
        jr z,.colours
        ld (hl),a
        jr .write
.clipped:
        ld (hl),0
        inc hl
        ld (hl),0
.write:
        ld l,(ix+2)                     ; pattern: player_spt + n*32
        ld h,0
        add hl,hl
        add hl,hl
        add hl,hl
        add hl,hl
        add hl,hl
        ld de,player_spt
        add hl,de
        ex de,hl
        ld l,c                          ; -> VRAM_SPT + slot*32
        ld h,0
        add hl,hl
        add hl,hl
        add hl,hl
        add hl,hl
        add hl,hl
        ld bc,VRAM_SPT
        add hl,bc
        ld a,(spr_back)
        di                              ; (the address: no interrupt between)
        call vram_set_write_far
        ei
        ex de,hl
        call clip_pattern               ; (entering the castle gate: cut off)
        ld b,32
        call vram_out_vb
.colours:
        pop bc
        push bc
        ld hl,(pc_ptr)                  ; the same colours there already?
        inc hl
        ld a,(seq_kind)
        cp 1
        jr z,.cwrite                    ; (cut off at the gate: unknown)
        ld a,(ix+3)
        inc a
        cp (hl)
        jr z,.skip
        ld (hl),a
.cwrite:
        ld l,(ix+3)                     ; colours: player_sct + n*16
        ld h,0
        add hl,hl
        add hl,hl
        add hl,hl
        add hl,hl
        ld de,player_sct
        add hl,de
        ex de,hl
        ld l,c                          ; -> VRAM_SCT + slot*16
        ld h,0
        add hl,hl
        add hl,hl
        add hl,hl
        add hl,hl
        ld bc,VRAM_SCT
        add hl,bc
        ld a,(spr_back)
        di                              ; (the address: no interrupt between)
        call vram_set_write_far
        ei
        ex de,hl
        ld b,16
        call vram_out_vb
.skip:
        ld de,4
        add ix,de
        pop bc
        inc c
        dec b
        jp nz,.lp
        jp vram_r14_zero

; HL = a 16x16 pattern (32 bytes: left 8 columns, then right 8). While Simon
; walks into the castle gate, the columns past the gate's pillar are cleared
; (the NES draws him behind it); returns HL = the pattern to copy.
clip_pattern:
        ld a,(seq_kind)
        cp 1
        ret nz
        push de
        push bc
        ld de,clip_buf
        push de
        ld b,16
        ld a,(clip_l)
        ld c,a
.left:
        ld a,(hl)
        and c
        ld (de),a
        inc hl
        inc de
        djnz .left
        ld b,16
        ld a,(clip_r)
        ld c,a
.right:
        ld a,(hl)
        and c
        ld (de),a
        inc hl
        inc de
        djnz .right
        pop hl
        pop bc
        pop de
        ret

; ---------------------------------------------------------------------------
; CPU TURBO (a Z80 faster than 3.58 MHz, e.g. a Goa'uld's 7 MHz): the waits
; between VDP writes (vpace, nt_rows) and after MSX-MUSIC writes are made
; longer, A = 1, or back, A = 0. On at start-up when turbo_detect (src/
; scc_init.asm) times a fast Z80; the debug menu's CPU TURBO changes it. (A
; turbo R's R800 has its own: the S1990 spaces its VDP writes, fm_detect
; its FM waits.) Run with this bank at 0x8000.
; ---------------------------------------------------------------------------
turbo_set:
        or a
        jr z,.off
        xor a                           ; vpace: on into vpace_more
        ld (vpace_t),a
        ld hl,nt_pad
        ld (hl),0xCD                    ; call vpace_more
        inc hl
        ld de,vpace_more
        ld (hl),e
        inc hl
        ld (hl),d
        ld a,(fm_dly_d)
        cp 10
        ret nc                          ; (the R800's: longer already)
        ld a,2
        ld (fm_dly_a),a
        ld a,10
        ld (fm_dly_d),a
        ret
.off:
        ld a,0xC9                       ; ret
        ld (vpace_t),a
        ld hl,nt_pad
        xor a
        ld (hl),a
        inc hl
        ld (hl),a
        inc hl
        ld (hl),a
        ld a,(fm_dly_d)
        cp 10
        ret nz
        ld a,1
        ld (fm_dly_a),a
        ld a,5
        ld (fm_dly_d),a
        ret
