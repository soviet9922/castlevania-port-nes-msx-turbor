; ---------------------------------------------------------------------------
; VDP helpers. All VRAM addresses used by the engine are < 0x4000, so R#14
; stays 0 and a 14-bit address is enough.
; Callers must have interrupts disabled while using these (the line
; interrupt writes VDP registers through the same port).
; ---------------------------------------------------------------------------

; Write register.  B = value, C = register number (interrupts on after)
vdp_wreg:
        di
        ld a,b
        out (VDP_CTRL),a
        ld a,c
        or 0x80
        out (VDP_CTRL),a
        ei
        ret

; (vram_set_write, vram_set_write_far, vram_out_vb and vpace are in RAM:
; src/sprites2.asm)

; Copy RAM/ROM -> VRAM.  HL = source, DE = VRAM address, BC = length (>0)
vram_copy:
        ex de,hl
        call vram_set_write
        ex de,hl
.lp:
        ld a,(hl)
        out (VDP_DATA),a
        call vpace
        inc hl
        dec bc
        ld a,b
        or c
        jr nz,.lp
        ret

; Fill VRAM.  HL = VRAM address, BC = length (>0), A = value
vram_fill:
        ld e,a
        call vram_set_write
.lp:
        ld a,e
        out (VDP_DATA),a
        call vpace
        dec bc
        ld a,b
        or c
        jr nz,.lp
        ret

; ---------------------------------------------------------------------------
; Initialise the VDP: Screen 4 (Graphic 3), 16x16 sprites, palette, clear VRAM.
; Display stays off; install_irq turns it on.
; (vdp_init, vdp_reg_table, load_graphics: start-up only, in Simon's bank:
; src/player_bank.asm)

; ---------------------------------------------------------------------------
; Player metasprites
;
; A frame (tools/msx_sprites.py) is: count, then count x (dy, dx, pattern,
; colour). The player owns hardware sprites 0..PLAYER_SPRITES-1; sprite i
; always uses pattern slot i (pattern number i*4). When the frame changes,
; its patterns and colour columns are copied into those slots, so only the
; current frame occupies VRAM.
; ---------------------------------------------------------------------------

; A = frame id -> IX = frame data
frame_address:
        ld l,a
        ld h,0
        add hl,hl
        ld de,player_frame_table
        add hl,de
        ld a,(hl)
        inc hl
        ld h,(hl)
        ld l,a
        push hl
        pop ix
        ret

; Back to R#14 = 0, which every other VRAM routine assumes.
vram_r14_zero:
        di
        xor a
        out (VDP_CTRL),a
        ld a,0x80|14
        out (VDP_CTRL),a
        ei
        ret


; ---------------------------------------------------------------------------
; Double-buffered sprites
;
; Two complete sprite pages exist in VRAM; page 1 is page 0 + 0x4000:
;   page 0: patterns 0x3800, attributes 0x1E00, colours 0x1C00
;   page 1: patterns 0x7800, attributes 0x5E00, colours 0x5C00
; At the end of each frame's logic the hidden page gets Simon's new pose (VDP
; commands); the next VBLANK writes the colour columns that changed and the
; sprite list (CPU writes, about 100 T-states apart: screen 4 drops faster
; ones) and switches to it. The VBLANK work runs with interrupts on, so the
; HUD's scroll split comes on time even when that work is slow.
; ---------------------------------------------------------------------------

; The current frame (cur_frame, sat_buf): note the hidden page's changes.
write_player_sprites:
        ld a,(msx2)                     ; an MSX2: the page shown last is
        or a                            ; shown from the next split; until
        call nz,split_wait              ; then it is not the one to write
        ld a,(spr_page)
        xor 1
        ld (spr_back),a
        ld e,a
        ld d,0
        ld hl,loaded_frames
        add hl,de
        ld a,(cur_frame)
        cp (hl)
        jr z,.cols
        ld (hl),a
        call stream_frame               ; his new pose, now (src/player_bank.asm)
        ld a,(spr_back)                 ; Simon's colours replace these entries
        ld hl,sct_cache
        or a
        jr z,.inval
        ld hl,sct_cache+MAX_SPRITES
.inval:
        ld b,PLAYER_SPRITES
.inv_lp:
        ld (hl),0xFF
        inc hl
        djnz .inv_lp
.cols:
        ; colour columns of the object sprites. Their sprite numbers change
        ; with Simon's sprite count, so each page remembers which column
        ; every hardware sprite has (sct_cache) and only changes are noted.
        ld a,(spr_back)
        ld hl,sct_cache
        or a
        jr z,.cache0
        ld hl,sct_cache+MAX_SPRITES
.cache0:
        ld (tmp_w),hl                   ; this page's cache
        xor a
        ld (sv_ncol),a
        ld a,(spr_player_n)
        ld c,a
        ld a,(spr_total)
        sub c
        jr z,.done
        ld b,a
.obj_lp:
        ld e,c
        ld d,0
        ld hl,obj_sct_list
        add hl,de
        ld a,(hl)                       ; wanted column
        ld hl,(tmp_w)
        add hl,de
        cp (hl)
        jr z,.obj_same
        ld (hl),a
        push bc
        ld e,a
        ld a,(sv_ncol)                  ; note (sprite, column)
        ld l,a
        inc a
        ld (sv_ncol),a
        ld h,0
        add hl,hl
        ld a,e
        ld de,sv_cols
        add hl,de
        ld (hl),c
        inc hl
        ld (hl),a
        pop bc
.obj_same:
        inc c
        djnz .obj_lp
.done:
        ld a,1                          ; the VBLANK writes and shows it
        ld (flip_pending),a
        ret

; VBLANK (interrupts on): the hidden page's colour columns and sprite list,
; then show it
sprite_vram:
        ld a,(flip_pending)
        or a
        ret z
        call sprite_write
        jp flip_sprites

; The hidden page gets the changed colour columns and the sprite list
sprite_write:
        ld a,(sv_ncol)
        or a
        jr z,.sat
        ld b,a
        ld hl,sv_cols
.col:
        push bc
        ld a,(hl)                       ; sprite: VRAM_SCT + sprite * 16
        cp PLAYER_SPRITES               ; (one of Simon's: the CPU pose copy
        call c,pc_forget                ; writes his colours there again)
        inc hl
        ld c,(hl)                       ; its column
        inc hl
        push hl
        ld l,a
        ld h,0
        add hl,hl
        add hl,hl
        add hl,hl
        add hl,hl
        ld de,VRAM_SCT
        add hl,de
        ld a,(spr_back)
        call vram_set_write_far
        ld l,c
        ld h,0
        add hl,hl
        add hl,hl
        add hl,hl
        add hl,hl
        ld de,(area_hdr+AH_OBJSCT)
        add hl,de
        ld b,16
        call vram_out_vb
        pop hl
        pop bc
        djnz .col
.sat:
        ld a,(spr_back)
        ld hl,VRAM_SAT
        call vram_set_write_far
        ld hl,sat_buf
        ld a,(spr_total)                ; (sprites + end marker) * 4 bytes
        inc a
        add a,a
        add a,a
        ld b,a
        call vram_out_vb
        xor a
        ld (sv_ncol),a
        jp vram_r14_zero

; A = a sprite number of Simon's whose colours an object gets: stream_cpu's
; cache of the hidden page forgets them (keeps A, HL; src/player_bank.asm)
pc_forget:
        push hl
        push af
        add a,a
        ld l,a
        ld a,(spr_back)
        or a
        ld a,l
        jr z,.p0
        add a,PLAYER_SPRITES*2
.p0:
        ld l,a
        ld h,0
        ld de,pc_cache+1
        add hl,de
        ld (hl),0
        pop af
        pop hl
        ret

; MSX2: wait for the split to apply the last VBLANK's page (at most two
; VBLANKs: a frame always has its split)
split_wait:
        ld a,(frame_count)
        ld c,a
.lp:
        ld a,(split_go)
        and 2
        ret z
        ld a,(frame_count)
        sub c
        cp 2
        jr c,.lp
        ret

; VBLANK: show the page written last frame.
flip_sprites:
        ld a,(flip_pending)
        or a
        ret z
        xor a
        ld (flip_pending),a
        ld a,(spr_page)
        xor 1
        ld (spr_page),a
        ld b,VRAM_SAT >> 7 | 7          ; page 0: R#5, R#6
        ld c,VRAM_SPT >> 11
        jr z,.set
        ld b,(VRAM_SAT + 0x4000) >> 7 | 7
        ld c,(VRAM_SPT + 0x4000) >> 11
.set:
        ld a,(msx2)                     ; an MSX2: at the split, with the
        or a                            ; scroll (src/scroll2.asm, irq.asm)
        jr z,.now
        ld a,b
        ld (sp_r5),a
        ld a,c
        ld (sp_r6),a
        ld a,1
        ld (sp_new),a
        ret
.now:
        di
        ld a,b
        out (VDP_CTRL),a
        ld a,0x80|5
        out (VDP_CTRL),a
        ld a,c
        out (VDP_CTRL),a
        ld a,0x80|6
        out (VDP_CTRL),a
        ei
        ret
