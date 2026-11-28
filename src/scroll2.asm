; ---------------------------------------------------------------------------
; Horizontal scrolling on an MSX2 (V9938: no R#26/R#27).
;
; Fine scroll: R#18 (display adjust), whose low nibble 0..7 moves the picture
; 0..7 px left; the line interrupt at the HUD split sets it, the VBLANK
; interrupt puts it back for the HUD.
; Coarse scroll: the HUD keeps its name table (VRAM_PNT); the playfield is
; shown from one of two more name tables (NT_A, NT_B), chosen by R#2 at the
; same split. With camera x X the shown table has world tile columns
; X/8 .. X/8 + 31 in its columns 0..31. While it is shown the other one is
; written, a few columns a frame, for the next 8 px step in the camera's
; way; the camera waits at the step until it is ready, then both registers
; change at the same split. The picture's right edge shows up to 7 px of
; border (as the MSX2+ hides 8 px on the left).
;
; Sprites move with R#18 too: they are placed from the camera x rounded
; down to 8 (spr_cam).
; ---------------------------------------------------------------------------

NT_A            equ 0x5400              ; (free in sprite page 1's 16 KB)
NT_B            equ 0x5800
NT_COLS_MIN     equ 3                   ; hidden table columns written a frame (at least)

; (detect_vdp: in Simon's bank, src/player_bank.asm: start-up only)

; VBLANK (calc_scroll on an MSX2): R#18 and R#2 for the playfield from cam_x;
; at a step to the ready hidden table, it becomes the shown one
calc_scroll2:
        ld hl,(cam_x)
        ld a,(RG18SAV)
        and 0xF0
        ld c,a
        ld a,l
        and 7
        or c
        ld (scroll_r18),a
        call hl_shr3
        ld de,(nt_base)
        or a
        sbc hl,de
        jr z,.shown
        ld a,(nt_prog)
        cp 32
        jr c,.shown                     ; (not ready: the camera waits for it)
        ld hl,(nt_hbase)
        ld (nt_base),hl
        ld hl,0xFFFF
        ld (nt_hbase),hl
        xor a
        ld (nt_prog),a
        ld a,(nt_cur)
        xor 1
        ld (nt_cur),a
.shown:
        ld a,(nt_cur)
        or a
        ld a,NT_A >> 10
        jr z,.r2
        ld a,NT_B >> 10
.r2:
        ld (scroll_r2),a
        ret

; Each frame after camera_update: on an MSX2 write some of the hidden table
; and keep the camera within what can be shown; spr_cam for the sprites
scroll_fix:
        ld hl,(cam_x)
        ld a,(msx2)
        or a
        jr nz,.msx2
        ld (spr_cam),hl
        ret
.msx2:
        ld de,(nt_prevx)                ; the camera's way
        or a
        sbc hl,de
        jr z,.way
        ld a,1
        jr nc,.right
        ld a,0xFF
.right:
        ld (nt_dir),a
.way:
        ld hl,(nt_base)                 ; the table that step needs
        ld a,(nt_dir)
        ld e,a
        rla
        sbc a,a
        ld d,a
        add hl,de
        bit 7,h
        jr nz,.write                    ; (left of column 0: none)
        ex de,hl
        ld hl,(nt_hbase)
        or a
        sbc hl,de
        jr z,.write
        ld (nt_hbase),de                ; another one: start it again
        xor a
        ld (nt_prog),a
.write:
        ld a,(nt_irq_r2)                ; (the table just switched to is not
        ld hl,scroll_r2                 ; on the screen yet: the old one is,
        cp (hl)                         ; and it is the one written next)
        jp nz,.clamp
        ld a,(nt_prog)                  ; K = columns this frame: enough to be
        sub 32                          ; ready when the camera reaches the
        neg                             ; step (1 px a frame: 8 - fine frames
        jp z,.clamp                     ; on the way right, fine + 1 left), at
        ld c,a                          ; least NT_COLS_MIN, at most 8, so the
        ld hl,(cam_x)                   ; camera never waits at a step
        call hl_shr3
        ld de,(nt_base)
        or a
        sbc hl,de
        ld a,1                          ; (it waits already: as fast as can be)
        jr nz,.fl
        ld a,(nt_prevx)                 ; the camera shown: its fine scroll
        and 7
        ld b,a
        ld a,(nt_dir)
        dec a
        ld a,b
        jr nz,.fl_left
        neg
        add a,8
        jr .fl
.fl_left:
        inc a
.fl:
        ld b,a                          ; B = frames left (1..8)
        ld a,c
        ld e,0
.div:
        inc e                           ; E = ceil(C / B)
        sub b
        jr z,.k
        jr nc,.div
.k:
        ld a,e
        cp NT_COLS_MIN
        jr nc,.kmin
        ld a,NT_COLS_MIN
.kmin:
        cp 8+1
        jr c,.kmax
        ld a,8
.kmax:
        cp c
        jr c,.kset
        ld a,c                          ; (no more than are left)
.kset:
        ld (nt_k),a
        ld hl,walls_now                 ; nothing to patch in the map's
        ld a,(hl)                       ; columns (broken walls, tile candles,
        ld hl,(area_hdr+AH_CTILES)      ; crushers): row by row from the map
        or (hl)
        ld hl,(area_hdr+AH_CRUSHERS)
        or (hl)
        jr nz,.slow
        call nt_chunk
        jr .clamp
.slow:
        ld a,(nt_k)
        ld b,a
.col:
        ld a,(nt_prog)
        cp 32
        jr nc,.clamp
        push bc
        ld e,a
        ld d,0
        ld hl,(nt_hbase)
        add hl,de
        ex de,hl
        call prepare_column
        ld a,(nt_cur)                   ; into the hidden table
        xor 1
        call nt_column
        ld hl,nt_prog
        inc (hl)
        pop bc
        djnz .col
.clamp:
        xor a                           ; (prepare_column's column: not for
        ld (col_pending),a              ; the HUD's name table)
        ld hl,(nt_base)                 ; lo = base * 8, hi = lo + 7
        add hl,hl
        add hl,hl
        add hl,hl
        ld d,h
        ld e,l
        ld bc,7
        add hl,bc
        ld b,h
        ld c,l                          ; BC = hi, DE = lo
        ld a,(nt_prog)
        cp 32
        jr c,.limits
        push hl
        ld hl,(nt_hbase)                ; ready: one step further its way
        push de
        ld de,(nt_base)
        or a
        sbc hl,de
        pop de
        ld a,l
        pop hl
        dec a
        jr nz,.left_ready
        ld hl,8
        add hl,bc
        ld b,h
        ld c,l
        jr .limits
.left_ready:
        ld hl,-8
        add hl,de
        ex de,hl
.limits:
        ld hl,(cam_x)
        push hl
        or a
        sbc hl,de
        pop hl
        jr nc,.not_lo
        ex de,hl                        ; below lo: lo
.not_lo:
        push hl
        or a
        sbc hl,bc
        pop hl
        jr c,.not_hi
        jr z,.not_hi
        ld h,b                          ; above hi: hi
        ld l,c
.not_hi:
        ld (cam_x),hl
        ld (nt_prevx),hl
        ld a,l
        and 0xF8
        ld l,a
        ld (spr_cam),hl
        ret

; nt_k columns of the hidden table from nt_prog on, row by row straight from
; the map (4 tiles a row, auto-increment: about half the time of nt_column)
nt_chunk:
        ld a,(nt_cur)
        or a
        ld hl,NT_B + HUD_ROWS*32        ; (the hidden one: the other)
        jr z,.t
        ld hl,NT_A + HUD_ROWS*32
.t:
        ld a,(nt_prog)
        ld e,a
        ld d,0
        add hl,de
        ld (nt_t),hl
        ld hl,(nt_hbase)
        add hl,de                       ; its world column * PF_ROWS
        add hl,hl
        ld b,h
        ld c,l
        add hl,hl
        add hl,bc
        add hl,hl
        add hl,hl
        or a
        sbc hl,bc
        ld de,(area_hdr+AH_TILES)
        add hl,de
        ld (nt_p),hl
        ld b,PF_ROWS
.row:
        push bc
        ld hl,(nt_t)
        ld a,1                          ; (both tables are in 0x4000-0x7FFF)
        call vram_set_write_far
        ld de,32
        add hl,de
        ld (nt_t),hl
        ld hl,(nt_p)
        push hl
        ld a,(nt_k)
        ld b,a
        ld de,PF_ROWS
.k:
        ld a,(hl)
        out (VDP_DATA),a
        call vpace
        add hl,de
        djnz .k
        pop hl
        inc hl
        ld (nt_p),hl
        pop bc
        djnz .row
        ld a,(nt_k)
        ld hl,nt_prog
        add a,(hl)
        ld (hl),a
        jp vram_r14_zero

; col_buf -> column nt_prog of playfield table A (A = 0) or B (A = 1)
nt_column:
        or a
        ld hl,NT_A + HUD_ROWS*32
        jr z,.t
        ld hl,NT_B + HUD_ROWS*32
.t:
        ld a,(nt_prog)
        ld e,a
        ld d,0
        add hl,de
        ld de,32
        ld ix,col_buf
        ld b,PF_ROWS
.lp:
        push hl
        ld a,1                          ; (both tables are in 0x4000-0x7FFF)
        call vram_set_write_far
        pop hl
        ld a,(ix+0)
        out (VDP_DATA),a
        inc ix
        add hl,de
        djnz .lp
        jp vram_r14_zero

; full_redraw on an MSX2 (area load): table A shows the camera's columns
nt_full:
        xor a
        ld (nt_cur),a
        ld (nt_prog),a
        ld hl,0xFFFF
        ld (nt_hbase),hl
        ld hl,(cam_x)
        ld (nt_prevx),hl
        call hl_shr3
        ld (nt_base),hl
.lp:
        ld a,(nt_prog)
        ld e,a
        ld d,0
        ld hl,(nt_base)
        add hl,de
        ex de,hl
        call prepare_column
        xor a
        call nt_column
        ld hl,nt_prog
        inc (hl)
        ld a,(hl)
        cp 32
        jr c,.lp
        xor a
        ld (nt_prog),a
        ld (col_pending),a
        ld hl,(cam_x)
        ld a,l
        and 0xF8
        ld l,a
        ld (spr_cam),hl
        jp calc_scroll

; One playfield tile: DE = world tile column, A = playfield row, C = tile.
; MSX2+: the ring's slot (column & 31; the caller knows it is on the
; screen). MSX2: the shown table, if the column is in it, and the hidden one
; if the column is written there already. Keeps BC, DE, HL.
nt_put:
        push hl
        push de
        push bc
        ld b,a
        ld a,(msx2)
        or a
        jr nz,.msx2
        ld a,e
        and 31
        ld e,a
        ld d,0
        call .row                       ; HL = (row + HUD_ROWS) * 32
        add hl,de
        ld de,VRAM_PNT
        add hl,de
        call vram_set_write
        ld a,c
        out (VDP_DATA),a
        jr .done
.msx2:
        push de
        ld hl,(nt_base)
        ex de,hl
        or a
        sbc hl,de                       ; column - shown table's first
        ld a,h
        or a
        jr nz,.hidden
        ld a,l
        cp 32
        jr nc,.hidden
        ld a,(nt_cur)
        call .table
.hidden:
        pop de
        ld hl,(nt_hbase)
        ex de,hl
        or a
        sbc hl,de                       ; column - hidden table's first
        ld a,h
        or a
        jr nz,.done
        ld a,(nt_prog)
        or a
        jr z,.done
        dec a
        cp l
        jr c,.done                      ; (not written there yet)
        ld a,(nt_cur)
        xor 1
        call .table
.done:
        pop bc
        pop de
        pop hl
        ret
; A = table (0 A, 1 B), L = its column, B = row, C = tile
.table:
        ld e,l
        ld d,0
        or a
        ld hl,NT_A
        jr z,.t
        ld hl,NT_B
.t:
        add hl,de
        push hl
        call .row
        pop de
        add hl,de
        ld a,1                          ; (both tables are in 0x4000-0x7FFF)
        call vram_set_write_far
        ld a,c
        out (VDP_DATA),a
        jp vram_r14_zero
; HL = (B + HUD_ROWS) * 32
.row:
        ld a,b
        add a,HUD_ROWS
        ld l,a
        ld h,0
        add hl,hl
        add hl,hl
        add hl,hl
        add hl,hl
        add hl,hl
        ret
