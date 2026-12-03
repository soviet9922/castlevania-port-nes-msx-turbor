; Code that runs from RAM (see src/enemies2.asm), stored in Simon's bank and
; copied to RAMCODE by init (src/main.asm).
ramcode_src:
        DISP RAMCODE
ramcode_start:
        INCLUDE "enemies2.asm"
        INCLUDE "player2.asm"
        INCLUDE "platforms.asm"
        INCLUDE "ctiles2.asm"
        INCLUDE "sprites2.asm"
        INCLUDE "scroll2.asm"           ; (MSX2 scrolling)
        INCLUDE "scc2.asm"              ; (the SCC's writes)
        INCLUDE "screens_ram.asm"       ; (the title and ending screens)
        INCLUDE "area_tab.inc"          ; (generated: the areas' banks)
        IF DEBUG_MENU
        INCLUDE "debug2.asm"            ; (the menu itself: Simon's bank)
        ENDIF
ramcode_end:
        ENT
OVL_BASE        equ ramcode_end             ; the RAM overlays (src/overlays.asm)
RAMCODE_LEN     equ ramcode_end - ramcode_start

; start-up only: copied to the overlays' room and run once (src/main.asm)
scc_init_src:
        DISP OVL_BASE
scc_init_start:
        INCLUDE "scc_init.asm"
scc_init_end:
        ENT
SCC_INIT_LEN    equ scc_init_end - scc_init_start
        ASSERT OVL_BASE + SCC_INIT_LEN <= RAMCODE_TOP

; MSX-MUSIC: run from this bank at 0x8000 (src/sound.asm fm_frame maps it)
        INCLUDE "fm.asm"
        INCLUDE "sid.asm"               ; (a PlaySoniq's SID)
        INCLUDE "spark.asm"             ; (a weapon hit's spark)
        INCLUDE "chip_tables.inc"       ; (generated: scc_table, fm_table, sid_table)
        INCLUDE "pcm.asm"               ; (the turbo R PCM: Simon's hurt sample)
        ASSERT RAMCODE + RAMCODE_LEN <= RAMCODE_TOP
