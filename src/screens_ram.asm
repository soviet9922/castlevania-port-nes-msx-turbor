; The title and ending screens (src/screens.asm, in Simon's bank)

; HL = title_screen or ending_screen: with Simon's bank at 0x8000
screen_call:
        ld a,PLAYER_BANK
        ld (page2_bank),a
        ld (ASCII16_PAGE2),a
        jp (hl)

; Stage 18's clear: the ending, then the second quest (the NES's: from stage
; 1 again with the score and lives kept)
game_ending:
        xor a
        ld (clear_phase),a
        ld hl,ending_screen
        call screen_call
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
