; ---------------------------------------------------------------------------
; A weapon's hit: the NES's spark (object $30, made by $DF84 for whatever the
; whip or a sub-weapon hits, Dracula and the bone pillar excepted) and the
; hit's sound ($14). The spark is a popup object (OBJ_POPUP: shown 16
; frames, then gone) where the weapon's box meets the object: across, the
; weapon's left edge or the object's, whichever is further right; up and
; down, the weapon box's middle.
;
; In the RAM code's bank, called by weapon_hits (src/objects.asm) with this
; bank at 0x8000 and interrupts off; page2_bank says this bank meanwhile, so
; the sound interrupt (sfx_play enables it) keeps it mapped.
; ---------------------------------------------------------------------------

SPARK_FRAMES    equ 16

; IX = the object hit (keeps every register but AF)
hit_spark:
        ld a,(ix+0)
        cp OBJ_DRAC
        ret z
        cp OBJ_PILLAR
        ret z
        push bc
        push de
        push hl
        push ix
        push iy
        ld a,(page2_bank)
        push af
        ld a,RAMCODE_BANK
        ld (page2_bank),a
        ld hl,(hit_x1)                  ; across: the further right of the
        ld e,(ix+1)                     ; weapon's left edge and the object's
        ld d,(ix+2)
        push hl
        or a
        sbc hl,de
        ld a,h                          ; (the sign of weapon - object)
        pop hl
        rlca
        jr nc,.x
        ex de,hl
.x:
        ld a,(hit_y1)                   ; up and down: the weapon box's middle
        ld b,a                          ; (the spark 16 px tall)
        ld a,(hit_y2)
        add a,b
        rra
        sub 8
        ld b,a
        call obj_free_slot              ; (keeps BC, DE, HL)
        jr c,.none
        ld (ix+0),OBJ_POPUP
        ld (ix+1),l
        ld (ix+2),h
        ld (ix+3),b
        ld (ix+4),SPARK_FRAMES
        ld (ix+6),OBJF_SPARK
        ld (ix+8),0xFF                  ; (no candle of its own)
.none:
        ld a,SND_HIT
        call sfx_play
        pop af
        di
        ld (page2_bank),a
        pop iy
        pop ix
        pop hl
        pop de
        pop bc
        ret
