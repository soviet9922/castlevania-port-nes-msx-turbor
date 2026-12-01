; ---------------------------------------------------------------------------
; Horizontal scrolling on an MSX2 (V9938: no R#26/R#27).
;
; Fine scroll: R#18 (display adjust) moves the picture from 8 px right
; (low nibble 8) to 7 px left (7); the line interrupt at the HUD split sets
; it, the VBLANK interrupt puts it back for the HUD.
; Coarse scroll: the HUD keeps its name table (VRAM_PNT); the playfield is
; shown from one of two more name tables (NT_A, NT_B), chosen by R#2 at the
; same split. A table whose first world tile column is B shows camera x
; from 8B - 8 (8 px right) to 8B + 7 (7 px left): 16 px. While it is shown
; the other one is written, a few half rows a frame (one VRAM address a
; frame: the half rows follow each other in the VRAM), with the table two
; columns further the camera's way; when the camera gets past the shown
; table's 16 px both registers change at the same split, and the table
; left behind stays ready for a turn back until the camera is 2 px into the
; new one. The camera waits at the edge if the next table is not ready (it
; is, at 1 px a frame). The picture's edge shows up to 8 px of border.
;
; Sprites move with R#18 too: they are placed from 8 x the shown table's
; first column (spr_cam).
; ---------------------------------------------------------------------------

NT_A            equ 0x5400              ; (free in sprite page 1's 16 KB)
NT_B            equ 0x5800
NT_DONE         equ PF_ROWS*2           ; half rows (16 tiles) in a table: nt_prog when ready
NT_HALVES_MAX   equ 8                   ; half rows a frame at most (the camera waits)
        ASSERT PF_ROWS == 22

; (detect_vdp: in Simon's bank, src/player_bank.asm: start-up only)

; HL = camera x, DE = a table's first world column -> HL = x - 8 * column;
; carry if that table shows x (-8 .. 7)
nt_off:
        ex de,hl
        add hl,hl
        add hl,hl
        add hl,hl
        ex de,hl
        or a
        sbc hl,de
        push hl
        ld de,8
        add hl,de
        ld a,h
        or a
        jr nz,.out
        ld a,l
        cp 16
        pop hl
        ret
.out:
        pop hl
        or a
        ret

; VBLANK (calc_scroll on an MSX2): R#18 and R#2 for the playfield from cam_x;
; past the shown table, the hidden one (ready: scroll_fix sees to it) is
; shown, and the one left behind is the hidden one, ready
calc_scroll2:
        ld hl,(cam_x)
        ld de,(nt_base)
        call nt_off
        jr c,.shown
        ld a,(nt_prog)
        cp NT_DONE
        jr c,.shown
        ld hl,(nt_hbase)
        ld de,(nt_base)
        ld (nt_base),hl
        ld (nt_hbase),de
        ld a,(nt_cur)
        xor 1
        ld (nt_cur),a
        ld hl,(cam_x)
        ld de,(nt_base)
        call nt_off
.shown:
        ld a,(RG18SAV)
        and 0xF0
        ld c,a
        ld a,l
        and 15
        or c
        ld (st_r18),a
        ld a,(nt_cur)
        or a
        ld a,NT_A >> 10
        jr z,.r2
        ld a,NT_B >> 10
.r2:
        ld (st_r2),a
        ld hl,sp_new                    ; the next split applies both (and the
        ld a,(hl)                       ; sprite page flip_sprites noted), all
        ld (hl),0                       ; in the same frame: a late VBLANK
        add a,a                         ; must not show the new sprites with
        or 1                            ; the old table (16 px apart)
        ld hl,split_go
        di
        or (hl)
        ld (hl),a
        ld a,(split_done)               ; this frame's split is gone (a late
        or a                            ; VBLANK): now, all at once (the
        ld a,(hl)                       ; lines below get them together)
        call nz,split_apply
        ei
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
        ld hl,(cam_x)                   ; the table that way: two columns
        ld de,(nt_base)                 ; further, once the camera is 2 px
        call nt_off                     ; into the shown one (until then the
        ld a,(nt_dir)                   ; one it came from stays)
        dec a
        jr nz,.left
        ld de,6                         ; right: x - 8B >= -6
        add hl,de
        bit 7,h
        jr nz,.write
        ld de,2
        jr .want
.left:
        ld de,-6                        ; left: x - 8B <= 5
        add hl,de
        bit 7,h
        jr z,.write
        ld de,-2
.want:
        ld hl,(nt_base)
        add hl,de
        bit 7,h
        jr nz,.write                    ; (left of column 0: none)
        push hl
        ld de,32
        add hl,de
        ex de,hl
        ld hl,(area_hdr+AH_TCOLS)
        or a
        sbc hl,de
        pop de
        jr c,.write                     ; (past the area's end: none)
        ld hl,(nt_hbase)
        or a
        sbc hl,de
        jr z,.write
        ld (nt_hbase),de                ; another one: start it again
        xor a
        ld (nt_prog),a
.write:
        ld a,(nt_irq_r2)                ; (the table just switched to is not
        ld hl,st_r2                     ; on the screen yet: the old one is,
        cp (hl)                         ; and it is the hidden one now)
        jp nz,.clamp
        ld a,(nt_hbase+1)
        inc a
        jp z,.clamp                     ; (none)
        ld a,(nt_prog)                  ; C = half rows left
        sub NT_DONE
        jp nc,.clamp
        neg
        ld c,a
        ld hl,(cam_x)                   ; the camera waits already: as many
        ld de,(nt_base)                 ; as can be
        call nt_off
        ld a,1
        jr nc,.fl
        ld hl,(nt_prevx)                ; frames left at 1 px a frame before
        ld de,(nt_base)                 ; the camera leaves the shown table:
        call nt_off                     ; 8 - (x - 8B) going right,
        ld b,l                          ; x - 8B + 9 going left (1..16)
        ld hl,(nt_hbase)
        ld de,(nt_base)
        or a
        sbc hl,de
        ld a,b
        jr c,.fl_left
        neg
        add a,8
        jr .fl
.fl_left:
        add a,9
.fl:
        ld b,a                          ; B = frames left
        ld a,c
        ld e,0
.div:
        inc e                           ; E = ceil(C / B): the same work every
        sub b                           ; frame, done when it is needed
        jr z,.k
        jr nc,.div
.k:
        ld a,e
        cp NT_HALVES_MAX+1
        jr c,.kmax
        ld a,NT_HALVES_MAX
.kmax:
        cp c
        jr c,.kset
        ld a,c                          ; (no more than are left)
.kset:
        ld (nt_k),a
        call nt_rows
        ld a,(nt_prog)
        cp NT_DONE
        call nc,nt_patch                ; ready: what differs from the map
.clamp:
        xor a                           ; (prepare_column's column: not for
        ld (col_pending),a              ; the HUD's name table)
        ld hl,(nt_base)                 ; lo = 8B - 8, hi = 8B + 7
        add hl,hl
        add hl,hl
        add hl,hl
        ld d,h
        ld e,l
        ld bc,7
        add hl,bc
        ld b,h
        ld c,l                          ; BC = hi
        ld hl,-8
        add hl,de
        ex de,hl                        ; DE = lo
        ld a,(nt_prog)
        cp NT_DONE
        jr c,.limits
        ld hl,(nt_hbase)                ; ready: 16 px further its way
        push de
        ld de,(nt_base)
        or a
        sbc hl,de
        pop de
        jr c,.left_ready
        ld hl,16
        add hl,bc
        ld b,h
        ld c,l
        jr .limits
.left_ready:
        ld hl,-16
        add hl,de
        ex de,hl
.limits:
        bit 7,d
        jr z,.lo_ok
        ld de,0                         ; (left of x 0)
.lo_ok:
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
        ld de,(nt_base)                 ; sprites: from the table the next
        call nt_off                     ; VBLANK shows
        ld hl,(nt_base)
        jr c,.spr
        ld hl,(nt_hbase)
.spr:
        add hl,hl
        add hl,hl
        add hl,hl
        ld (spr_cam),hl
        ret

nt_pad          equ nt_rows.pad         ; (turbo_set patches it)

; nt_k half rows of the hidden table from nt_prog on, straight from the map
; (a half row: 16 tiles; they follow each other in the VRAM: one address)
nt_rows:
        ld a,(nt_cur)
        or a
        ld hl,NT_B + HUD_ROWS*32        ; (the hidden one: the other)
        jr z,.t
        ld hl,NT_A + HUD_ROWS*32
.t:
        ld a,(nt_prog)
        ld e,a
        ld d,0
        ex de,hl
        add hl,hl
        add hl,hl
        add hl,hl
        add hl,hl
        add hl,de
        ld a,1                          ; (both tables are in 0x4000-0x7FFF)
        call vram_set_write_far
        ld a,(nt_k)
        ld b,a
.half:
        push bc
        ld a,(nt_prog)
        ld c,a
        srl a
        ld e,a                          ; E = row
        ld d,0
        ld hl,(nt_hbase)
        bit 0,c
        jr z,.h0
        ld bc,16                        ; (the right half)
        add hl,bc
.h0:
        add hl,hl                       ; map: AH_TILES + column * 22 + row
        ld b,h
        ld c,l
        add hl,hl
        add hl,bc
        add hl,hl
        add hl,hl
        or a
        sbc hl,bc
        add hl,de
        ld de,(area_hdr+AH_TILES)
        add hl,de
        ld de,PF_ROWS
        ld b,16
.k:
        ld a,(hl)                       ; (about 100 T-states a byte, as
        out (VDP_DATA),a                ; vram_out_vb)
        add hl,de
        ex (sp),hl
        ex (sp),hl
.pad:
        nop                             ; (CPU TURBO: call vpace_more)
        nop
        nop
        djnz .k
        ld hl,nt_prog
        inc (hl)
        pop bc
        djnz .half
        jp vram_r14_zero

; The hidden table is ready: where the map's columns are not what is shown
; (broken walls, destroyed candles: prepare_column's patches) it gets
; those tiles, and crushers are drawn again
nt_patch:
        ld hl,(area_hdr+AH_CRUSHERS)
        ld a,(hl)
        or a
        call nz,crushers_redraw
        ld a,(walls_now)
        ld c,a
        ld hl,(area_hdr+AH_WALLS)
        inc hl
.wall:
        ld a,c
        or a
        jr z,.ctiles
        srl c
        jr nc,.wnext
        push bc
        push hl
        ld e,(hl)
        inc hl
        ld d,(hl)
        call nt_fix2
        pop hl
        pop bc
.wnext:
        ld de,WALL_SIZE
        add hl,de
        jr .wall
.ctiles:
        ld hl,(area_hdr+AH_CTILES)
        ld a,(hl)
        or a
        ret z
        ld b,a
        inc hl
.ct:
        push bc
        push hl
        inc hl
        ld a,(hl)
        dec hl
        inc a
        jr z,.cskip                     ; (a sprite candle)
        ld e,(hl)
        inc hl
        ld d,(hl)
        call nt_fix2
.cskip:
        pop hl
        ld de,15
        add hl,de
        pop bc
        djnz .ct
        ret

; tile columns DE and DE + 1, if in the hidden table: prepare_column's
; tiles where they differ from the map's
nt_fix2:
        call .one
        inc de
.one:
        push de
        ld hl,(nt_hbase)
        ex de,hl
        or a
        sbc hl,de
        ld a,h
        or a
        jr nz,.out
        ld a,l
        cp 32
        jr nc,.out
        pop de
        push de
        call prepare_column
        pop de
        push de
        ld h,d                          ; map column: AH_TILES + DE * 22
        ld l,e
        add hl,hl
        ld b,h
        ld c,l
        add hl,hl
        add hl,bc
        add hl,hl
        add hl,hl
        or a
        sbc hl,bc
        ld bc,(area_hdr+AH_TILES)
        add hl,bc
        ld ix,col_buf
        ld b,0
.row:
        ld a,(ix+0)
        cp (hl)
        jr z,.same
        ld c,a
        ld a,b
        call nt_put                     ; (keeps BC, DE, HL)
.same:
        inc hl
        inc ix
        inc b
        ld a,b
        cp PF_ROWS
        jr c,.row
.out:
        pop de
        ret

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
; if that tile is written there already. Keeps BC, DE, HL.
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
        sbc hl,de                       ; column - hidden table's first:
        ld a,l                          ; 0-31 (32 and up wrapped into the
        and 0xE0                        ; next row)
        or h
        jr nz,.done
        ld a,b                          ; its half row: row * 2 + (L >= 16)
        add a,a
        bit 4,l
        jr z,.half
        inc a
.half:
        ld e,a
        ld a,(nt_prog)
        cp e
        jr z,.done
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
