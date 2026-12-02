; ---------------------------------------------------------------------------
; Debug menu (built in with DEBUG=1, the default; make DEBUG=0 leaves it out).
; Shown at power-up and after a game over: the start stage, infinite health,
; infinite time, and a sound test (music and effects, from the sound set the
; ROM was built with). Cursor keys or joystick: up/down choose a line,
; left/right change it; SPACE or the whip (M, X, button B) plays the music or
; effect shown, or starts the game on START (or on any other line).
; ESC during the game comes back here (esc_check in src/debug2.asm).
; VIDEO MODE: AUTO (the machine's VDP) or MSX2 (an MSX2+ / turbo R scrolls
; as an MSX2 does, src/scroll2.asm: for testing; a real MSX2 is always MSX2).
; MUSIC CHIP: SCC (the music on an SCC found in a slot, src/scc.asm), FM
; (MSX-MUSIC, src/fm.asm) or PSG: only the chips found (the PSG always).
; SCC VOLUME 1-8 (the waveforms' height), PSG VOLUME and FM VOLUME 15-5 (all
; the PSG's / FM's volumes lowered): SPACE on them plays the music. The
; slots the SCC and MSX-MUSIC were found in are shown below.
; GAME SLOT SCC (experimental): ON looks for an SCC in the game's own slot
; (scc_own, src/scc.asm: a MegaRAM such as a WonderTANG with its SCC+ on).
; CPU TURBO: longer waits for a Z80 faster than 3.58 MHz (turbo_set, src/
; player_bank.asm); on at start-up when a fast Z80 is timed.
; Runs from Simon's bank (debug_entry in src/debug2.asm maps it, and starts
; the game when this returns).
; ---------------------------------------------------------------------------

DBG_LINES       equ 13                  ; stage, health, time, music, effect, video,
                                        ; music chip, SCC / PSG / FM volume, game
                                        ; slot SCC, CPU turbo, start
DBG_TOP         equ 4                   ; screen row of the first line
dbg_buf         equ col_buf             ; (dbg_slot: a slot as text; free in the menu)

debug_menu:
        di
        call music_stop
        xor a
        ld (dbg_go),a
        ld (scroll_r26),a               ; (the line interrupt sets these)
        ld (scroll_r27),a
        ld a,1
        ld (dbg_active),a
        ld a,(dbg_stage)                ; first time: stage 1, music 0, the
        or a                            ; first effect
        jr nz,.kept
        inc a
        ld (dbg_stage),a
        call dbg_first_sfx
        ld a,DBG_LINES-1
        ld (dbg_sel),a                  ; on START: SPACE starts at once
.kept:
        ld a,(RG8SAV)                   ; no sprites while the menu is up
        or 0x02
        ld (RG8SAV),a
        ld b,a
        ld c,8
        call vdp_wreg
        ld hl,VRAM_PNT                  ; a blank screen
        ld bc,32*24
        ld a,' '
        call vram_fill
        ld b,2                          ; the font in all three bands
.font:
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
        djnz .font
        ld hl,dbg_title
        ld de,VRAM_PNT+2*32+2
        call dbg_print
        ld hl,dbg_help1
        ld de,VRAM_PNT+20*32+1
        call dbg_print
        ld hl,dbg_help2
        ld de,VRAM_PNT+21*32+1
        call dbg_print
        ld hl,dbg_credit
        ld de,VRAM_PNT+23*32+3
        call dbg_print
        call dbg_slots
        ei
.loop:
        call wait_frame
        call read_input
        call dbg_draw
        ld a,(dbg_go)                   ; (tests)
        or a
        ret nz                          ; (debug_entry starts the game)
        ld a,(stick)                    ; one step per press
        ld hl,dbg_stick
        cp (hl)
        ld (hl),a
        jr z,.buttons
        cp 1
        jr z,.up
        cp 5
        jr z,.down
        cp 3
        jr z,.right
        cp 7
        jr z,.left
        jr .buttons
.up:
        ld a,(dbg_sel)
        or a
        jp z,.loop
        dec a
        ld (dbg_sel),a
        jp .loop
.down:
        ld a,(dbg_sel)
        cp DBG_LINES-1
        jp nc,.loop
        inc a
        ld (dbg_sel),a
        jp .loop
.right:
        ld c,1
        jr .change
.left:
        ld c,-1
.change:
        call dbg_change
        jp .loop
.buttons:
        ld a,(jump_pressed)
        ld hl,whip_pressed
        or (hl)
        jp z,.loop
        ld a,(dbg_sel)
        cp 3
        jr z,.play_music
        cp 4
        jr z,.play_sfx
        cp 1
        jr z,.toggle
        cp 5
        jr z,.toggle
        cp 6
        jr z,.toggle
        cp 10
        jr z,.toggle
        cp 11
        jr z,.toggle
        cp 7
        jr c,.not_vol
        cp 10
        jr c,.play_music                ; (the volumes: hear them)
.not_vol:
        cp 2
        jr nz,.start
.toggle:
        ld c,1
        call dbg_change
        jp .loop
.play_music:
        ld a,(dbg_music)
        call music_restart
        jp .loop
.play_sfx:
        ld a,(dbg_sfx)
        call sfx_play
        jp .loop

.start:
        ret                             ; (debug_entry starts the game)

; C = +1 / -1: change the chosen line
dbg_change:
        ld a,(dbg_sel)
        or a
        jp z,.stage
        cp 1
        jp z,.hp
        cp 2
        jp z,.time
        cp 3
        jp z,.music
        cp 4
        jp z,.sfx
        cp 6
        jr z,.chip
        cp 7
        jr z,.scc_vol
        cp 8
        jr z,.psg_vol
        cp 9
        jr z,.fm_vol
        cp 10
        jr z,.own
        cp 11
        jr z,.turbo
        cp 5
        ret nz
        ld a,(vdp38)                    ; video: a real MSX2 stays MSX2
        or a
        ret nz
        ld a,(dbg_video)
        xor 1
        ld (dbg_video),a
        ret
.turbo:
        ld a,(vpace_t)                  ; CPU TURBO: on (vpace_t a nop) / off
        or a
        ld a,1
        jr nz,.t_set
        xor a
.t_set:
        jp turbo_set
.own:
        call dbg_own                    ; game slot SCC: on (look for it) / off
        jr z,.own_on
        xor a
        ld (scc_found),a
        ld (psg_atten),a
        ld a,(fm_found)
        add a,a
        ld (chip_sel),a
        jp dbg_slots
.own_on:
        call scc_own                    ; (src/scc.asm)
        jp dbg_slots
.scc_vol:
        ld a,(scc_level)                ; 1-8
        add a,c
        ret z
        cp 9
        ret nc
        ld (scc_level),a
        ld a,1
        ld (scc_redraw),a
        ret
.psg_vol:
        ld hl,psg_atten
        jr .vol
.fm_vol:
        ld hl,fm_atten
.vol:
        ld a,c                          ; volume 15-5: attenuation 0-10
        neg                             ; (right: louder)
        add a,(hl)
        cp 11
        ret nc                          ; (also below 0)
        ld (hl),a
        ret
.chip:
        ld a,(chip_sel)                 ; music chip: the next one found
.next_chip:                             ; (PSG, SCC, FM, SID; the PSG always)
        inc a
        cp 4
        jr c,.chip_ok
        xor a
.chip_ok:
        ld (chip_sel),a
        dec a
        ret m                           ; PSG
        ld hl,scc_found
        jr z,.have
        ld hl,fm_found
        dec a
        jr z,.have
        ld hl,sid_found
.have:
        ld a,(chip_sel)                 ; (this chip: if not found, the next)
        bit 0,(hl)
        ret nz
        jr .next_chip
.stage:
        ld a,(dbg_stage)
        add a,c
        ret z                           ; below 1
        cp 19
        ret nc
        ld e,a                          ; only stages this ROM has
        dec e
        ld d,0
        ld hl,dbg_stage_area
        add hl,de
        ld b,a
        ld a,(hl)
        cp AREA_COUNT
        ret nc
        ld a,b
        ld (dbg_stage),a
        ret
.hp:
        ld a,(dbg_hp)
        xor 1
        ld (dbg_hp),a
        ret
.time:
        ld a,(dbg_time)
        xor 1
        ld (dbg_time),a
        ret
.music:
        ld hl,dbg_music
        ld b,1
        jr dbg_next_sound
.sfx:
        ld hl,dbg_sfx
        ld b,0
        ; (fall through)

; HL = dbg_music / dbg_sfx, B = 1 music / 0 effects, C = +1 / -1: the next
; sound of that kind (round the list)
dbg_next_sound:
        ld e,SOUND_COUNT
.lp:
        ld a,(hl)
        add a,c
        cp 0xFF
        jr nz,.not_under
        ld a,SOUND_COUNT-1
.not_under:
        cp SOUND_COUNT
        jr c,.in
        xor a
.in:
        ld (hl),a
        push hl
        push de
        ld e,a
        ld d,0
        ld hl,snd_is_music
        add hl,de
        ld a,(hl)
        pop de
        pop hl
        cp b
        ret z
        dec e
        jr nz,.lp
        ret

dbg_first_sfx:
        ld a,0xFF
        ld (dbg_sfx),a
        ld hl,dbg_sfx
        ld bc,0*256 + 1
        call dbg_next_sound
        ld a,0xFF
        ld (dbg_music),a
        ld hl,dbg_music
        ld bc,1*256 + 1
        jp dbg_next_sound

; the menu's lines with their values, and the cursor
dbg_draw:
        di
        ld b,0
.line:
        push bc
        ld a,b                          ; DE = VRAM_PNT + (DBG_TOP + line)*32 + 1
        add a,DBG_TOP
        ld l,a
        ld h,0
        add hl,hl
        add hl,hl
        add hl,hl
        add hl,hl
        add hl,hl
        ld de,VRAM_PNT+1
        add hl,de
        call vram_set_write
        ld a,(dbg_sel)                  ; cursor
        cp b
        ld a,'>'
        jr z,.cur
        ld a,' '
.cur:
        out (VDP_DATA),a
        call vpace
        ld a,' '
        out (VDP_DATA),a
        call vpace
        ld a,b                          ; label: 16 characters
        add a,a
        add a,a
        add a,a
        add a,a
        ld e,a
        ld d,0
        ld hl,dbg_labels
        add hl,de
        ld b,16
.lab:
        ld a,(hl)
        out (VDP_DATA),a
        call vpace
        inc hl
        djnz .lab
        pop bc
        push bc
        ld a,b                          ; value
        or a
        jp z,.v_stage
        cp 1
        jp z,.v_hp
        cp 2
        jp z,.v_time
        cp 3
        jp z,.v_music
        cp 4
        jp z,.v_sfx
        cp 6
        jr z,.v_chip
        cp 7
        jr z,.v_scc
        cp 8
        jr z,.v_psg
        cp 9
        jr z,.v_fm
        cp 10
        jr z,.v_own
        cp 11
        jr z,.v_turbo
        cp 5
        jp nz,.next
        ld a,(vdp38)                    ; video mode
        ld hl,dbg_video
        or (hl)
        ld hl,dbg_auto
        jr z,.vstr
        ld hl,dbg_msx2
.vstr:
        ld b,4
        jr .s
.v_chip:
        ld a,(chip_sel)
        ld hl,dbg_psg
        or a
        jr z,.vstr
        ld hl,dbg_scc
        dec a
        jr z,.vstr
        ld hl,dbg_fm
        dec a
        jr z,.vstr
        ld hl,dbg_sid
        jr .vstr
.v_turbo:
        ld a,(vpace_t)
        or a
        ld hl,dbg_on
        jp z,.str
        ld hl,dbg_off
        jp .str
.v_own:
        call dbg_own
        ld hl,dbg_off
        jp z,.str
        ld hl,dbg_on
        jp .str
.v_scc:
        ld a,(scc_level)
        jr .num
.v_psg:
        ld a,(psg_atten)
        jr .v_15
.v_fm:
        ld a,(fm_atten)
.v_15:
        cpl                             ; 15 - attenuation
        add a,16
        jr .num
.v_stage:
        ld a,(dbg_stage)
.num:
        ld b,'0'-1
.tens:
        inc b
        sub 10
        jr nc,.tens
        add a,10+'0'
        ld c,a
        ld a,b
        cp '0'
        jr nz,.two
        ld a,' '
.two:
        out (VDP_DATA),a
        call vpace
        ld a,c
        out (VDP_DATA),a
        call vpace
        jr .next
.v_hp:
        ld a,(dbg_hp)
        jr .onoff
.v_time:
        ld a,(dbg_time)
.onoff:
        ld hl,dbg_off
        or a
        jr z,.str
        ld hl,dbg_on
.str:
        ld b,3
.s:
        ld a,(hl)
        out (VDP_DATA),a
        call vpace
        inc hl
        djnz .s
        jr .next
.v_music:
        ld a,(dbg_music)
        jr .name
.v_sfx:
        ld a,(dbg_sfx)
.name:
        ld l,a                          ; snd_names + 10 * number
        ld h,0
        add hl,hl
        ld e,l
        ld d,h
        add hl,hl
        add hl,hl
        add hl,de
        ld de,snd_names
        add hl,de
        ld b,10
.n:
        ld a,(hl)
        out (VDP_DATA),a
        call vpace
        inc hl
        djnz .n
.next:
        pop bc
        inc b
        ld a,b
        cp DBG_LINES
        jp c,.line
        ei
        ret

; NZ: the SCC found is in the game's own slot (GAME SLOT SCC on)
dbg_own:
        ld a,(scc_found)
        or a
        ret z
        ld a,(rom_slot2)
        ld b,a
        ld a,(scc_slot)
        cp b
        jr z,.yes
        xor a
        ret
.yes:
        or 1
        ret

; under the lines: where the SCC and MSX-MUSIC were found
dbg_slots:
        di
        ld hl,dbg_scc_at
        ld de,VRAM_PNT+(DBG_TOP+DBG_LINES+1)*32+3
        call dbg_print
        ld a,(scc_found)
        ld hl,scc_slot
        call dbg_slot
        ld hl,dbg_fm_at
        ld de,VRAM_PNT+(DBG_TOP+DBG_LINES+1)*32+17
        call dbg_print
        ld a,(fm_found)
        ld hl,fm_slot
        call dbg_slot
        ld a,(sid_found)                ; and a PlaySoniq's SID (I/O ports:
        or a                            ; no slot to show)
        jr z,.no_sid
        ld hl,dbg_sid_at
        ld de,VRAM_PNT+(DBG_TOP+DBG_LINES+1)*32+29
        call dbg_print
.no_sid:
        ei
        ret

; A = found, (HL) = slot id: "P-S", "P" or "NONE" at the VRAM address
; dbg_print left
dbg_slot:
        or a
        ld b,a
        ld a,(hl)
        ld hl,dbg_none
        jr z,.text
        ld hl,dbg_buf
        ld c,a
        and 3
        add a,'0'
        ld (hl),a
        inc hl
        bit 7,c
        jr z,.end
        ld (hl),'-'
        inc hl
        ld a,c
        rrca
        rrca
        and 3
        add a,'0'
        ld (hl),a
        inc hl
.end:
        ld (hl),0
        ld hl,dbg_buf
.text:
        ld a,(hl)
        or a
        ret z
        out (VDP_DATA),a
        call vpace
        inc hl
        jr .text

; HL = text (0 at the end), DE = name table address
dbg_print:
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

dbg_title:      db "CASTLEVANIA MSX  DEBUG MENU", 0
dbg_help1:      db "UP DOWN CHOOSE, LEFT RIGHT SET", 0
dbg_help2:      db "SPACE OR WHIP: PLAY OR START", 0
dbg_credit:                             ; (the release: src/release.inc)
        INCLUDE "release.inc"
        db "  CONVERTED BY SOVIET", 0
dbg_scc_at:     db "SCC SLOT ", 0
dbg_fm_at:      db "FM SLOT ", 0
dbg_sid_at:     db "SID", 0
dbg_none:       db "NONE", 0
dbg_labels:
        db "START STAGE     "
        db "INFINITE HEALTH "
        db "INFINITE TIME   "
        db "MUSIC           "
        db "SOUND EFFECT    "
        db "VIDEO MODE      "
        db "MUSIC CHIP      "
        db "SCC VOLUME      "
        db "PSG VOLUME      "
        db "FM VOLUME       "
        db "GAME SLOT SCC   "
        db "CPU TURBO       "
        db "START GAME      "
dbg_on:         db "ON "
dbg_off:        db "OFF"
dbg_auto:       db "AUTO"
dbg_msx2:       db "MSX2"
dbg_scc:        db "SCC "
dbg_psg:        db "PSG "
dbg_fm:         db "FM  "
dbg_sid:        db "SID "

        INCLUDE "sound_names.inc"
