; The title and ending screens (src/screens.asm, in Simon's bank)

; HL = title_screen or ending_screen: with Simon's bank at 0x8000
screen_call:
        ld a,PLAYER_BANK
        ld (page2_bank),a
        ld (ASCII16_PAGE2),a
        jp (hl)

; Stage 18's clear: the ending, then the second quest (src/screens.asm)
game_ending:
        ld hl,ending_quest
        jp screen_call

; Simon is hit: on a turbo R his NES sample on the PCM (src/pcm.asm, in
; the RAM code's bank; the stage's bank comes back), else the PSG's effect.
; Keeps BC.
hurt_sound:
        IF PCM_HURT_LEN
        ld a,(MSXVER)
        cp 3
        jr c,.psg
        push bc
        ld a,(page2_bank)
        push af
        ld a,RAMCODE_BANK
        ld (page2_bank),a
        ld (ASCII16_PAGE2),a
        call pcm_play
        pop af
        ld (page2_bank),a
        ld (ASCII16_PAGE2),a
        pop bc
        ret
.psg:
        ENDIF
        ld a,SND_HURT
        jp sfx_play
