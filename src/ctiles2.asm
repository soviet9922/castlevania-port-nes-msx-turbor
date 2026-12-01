; Wall candles in the background, the part run from RAM (see src/ctiles.asm)

; HL = a candle's record, A = 0 wall, 1 flame 1, 2 flame 2: its four tiles
; into the queue when both its columns are on the screen (the first one
; excepted: its ring slot can hold the column coming in at the right, and
; the candle then showed 256 px further on)
ctile_show:
        ld (ct_var),a
        ld e,(hl)
        inc hl
        ld d,(hl)
        inc hl
        ld a,(hl)
        ld (ct_row),a
        inc hl
        ld (ct_cells),hl
        push de
        ld hl,(cam_x)
        call hl_shr3                    ; the first column shown
        ex de,hl
        pop hl
        or a
        sbc hl,de
        ld a,h
        or a
        ret nz
        ld a,l                          ; columns 1-30 of the screen: when it
        dec a                           ; is scrolled part of a tile, 33 show
        cp 30                           ; (the first masked) and the ring has
        ret nc                          ; 32 slots
        add hl,de                       ; DE = the candle's left column again
        ex de,hl
        ld b,0
.cell:
        push de                         ; DE = its left column
        ld a,b                          ; the cell's column and row
        and 1
        add a,e
        ld e,a                          ; (areas are under 256 columns wide)
        ld a,b
        srl a
        ld hl,ct_row
        add a,(hl)
        ld d,a
        push de
        ld a,b                          ; its tile: cells + b * 3 + variant
        ld e,a
        add a,a
        add a,e
        ld e,a
        ld a,(ct_var)
        add a,e
        ld e,a
        ld d,0
        ld hl,(ct_cells)
        add hl,de
        ld a,(hl)
        pop de
        call cq_put
        pop de
        inc b
        ld a,b
        cp 4
        jr c,.cell
        ret

; E = world tile column, D = playfield row, A = tile: into the queue (keeps B)
cq_put:
        push bc
        ld c,a
        ld a,(cq_n)
        cp CQ_MAX
        jr nc,.full
        push de
        ld e,a
        inc a
        ld (cq_n),a
        ld a,e
        add a,a
        add a,e
        ld e,a
        ld d,0
        ld hl,cq_buf
        add hl,de
        pop de
        ld (hl),e
        inc hl
        ld (hl),d
        inc hl
        ld (hl),c
.full:
        pop bc
        ret


; vertical blank: the queued tiles
candle_vram:
        ld a,(cq_n)
        or a
        ret z
        ld b,a
        ld hl,cq_buf
.lp:
        ld e,(hl)                       ; column, row, tile (src/scroll2.asm:
        inc hl                          ; the ring's slot, or an MSX2's
        ld a,(hl)                       ; name tables)
        inc hl
        ld c,(hl)
        inc hl
        ld d,0
        call nt_put
        djnz .lp
        xor a
        ld (cq_n),a
        ret


; (src/walls.asm, run from RAM for room in bank 0)
; restart: every wall whole again
walls_reset:
        ld hl,wall_bits
        ld b,WALL_BYTES
        xor a
.lp:
        ld (hl),a
        inc hl
        djnz .lp
        ld (walls_now),a
        ret
