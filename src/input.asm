; ---------------------------------------------------------------------------
; Input: cursor keys or joystick 1; SPACE or joystick button A = jump;
;        M, X or joystick button B = whip.
; ---------------------------------------------------------------------------

read_input:
        di                              ; (the VBLANK interrupt writes the PSG,
        call .read                      ; whose register select the joystick
        ei                              ; reads share)
        ld a,(intro_t)                  ; a quest's start: Simon walks in by
        or a                            ; himself (right, nothing pressed)
        ret z
        dec a
        ld (intro_t),a
        ld a,3
        ld (stick),a
        xor a
        ld (jump_pressed),a
        ld (whip_pressed),a
        ret
.read:
        in a,(0xAA)                     ; keyboard matrix rows (PPI port C:
        and 0xF0                        ; keeps the LED and click bits)
        ld c,a
        or 8
        out (0xAA),a
        in a,(0xA9)                     ; row 8: R D U L . . . SPACE (0: down)
        cpl
        ld d,a
        ld a,c
        or 4
        out (0xAA),a
        in a,(0xA9)                     ; row 4: bit 2 = M
        cpl
        and 0x04
        ld e,a
        ld a,c
        or 5
        out (0xAA),a
        in a,(0xA9)                     ; row 5: bit 5 = X
        cpl
        and 0x20
        or e
        ld e,a                          ; E: whip keys
        ld a,15                         ; PSG R#15: joystick port 1 (its
        out (0xA0),a                    ; trigger pins as inputs)
        in a,(0xA2)
        and 0xBF
        or 0x03
        out (0xA1),a
        ld a,14
        out (0xA0),a
        in a,(0xA2)                     ; R#14: . . B A R L D U (0: down)
        cpl
        ld b,a
        and 15                          ; the joystick's direction, else the
        ld hl,joy_dirs                  ; cursor keys' (as GTSTCK)
        jr nz,.dir
        ld a,d
        rrca
        rrca
        rrca
        rrca
        and 15
        ld hl,key_dirs
.dir:
        add a,l
        ld l,a
        jr nc,.dir_hl
        inc h
.dir_hl:
        ld a,(hl)
        ld (stick),a

        ld a,b                          ; jump: SPACE or button A
        and 0x10
        ld c,a
        ld a,d
        and 0x01
        or c
        jr z,.jump_up
        ld a,0xFF
.jump_up:
        ld b,a
        ld a,(trig_prev)
        cpl
        and b                           ; pressed this frame only
        ld (jump_pressed),a
        ld a,b
        ld (trig_prev),a

        ; whip: joystick 1 button B, or the M / X keys
        in a,(0xA2)                     ; (R#14 still selected: interrupts off)
        cpl
        and 0x20
        or e
        jr z,.whip_up
        ld a,1
.whip_up:
        ld b,a                          ; B = 1 while held
        ld a,(whip_prev)
        xor 1
        and b
        ld (whip_pressed),a             ; 1 on the frame it is pressed
        ld a,b
        ld (whip_prev),a
        ret

; direction (0 none, 1 up, 2 up-right .. 8 up-left) from the bits held:
; joystick U D L R (bits 0-3), cursor keys L U D R (bits 0-3)
joy_dirs:       db 0,1,5,0,7,8,6,7,3,2,4,3,0,1,5,0
key_dirs:       db 0,7,1,8,5,6,0,7,3,0,2,1,4,5,3,0

; A = stick direction -> A = -1 / 0 / +1 horizontal
stick_to_dx:
        or a
        ret z
        cp 2
        jr c,.none                      ; 1 = up
        cp 5
        jr c,.right                     ; 2,3,4
        cp 6
        jr c,.none                      ; 5 = down
        ld a,-1                         ; 6,7,8
        ret
.right:
        ld a,1
        ret
.none:
        xor a
        ret
