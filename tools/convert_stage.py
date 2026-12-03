#!/usr/bin/env python3
"""Convert Castlevania (NES) areas from YOUR ROM into the engine format.

  convert_stage.py ROM OUT_DIR [--nes-palette FILE.pal]

Writes the common data (Simon) to OUT_DIR, each area to OUT_DIR/area_<n>/,
and OUT_DIR/areas.asm with one ROM bank per area. OUT_DIR is normally
build/gen/converted, which is git-ignored: nothing converted is committed.
"""

import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from cv_rom import (BG_PATTERN_TABLE, CastlevaniaROM, load_nes_palette,  # noqa: E402
                    tile_pixels)
import areas_asm  # noqa: E402
import convert_objects  # noqa: E402
import convert_simon  # noqa: E402
import msx_area  # noqa: E402
import msx_sprites  # noqa: E402
from gen_placeholder_assets import PALETTE as PLACEHOLDER_PALETTE  # noqa: E402
from gen_placeholder_assets import write_png  # noqa: E402

# Palette slots that keep a fixed meaning in every area:
#   0 transparent/backdrop, 1 black, 2/4/6 player sprite (OR trick), 14 whip,
#   15 white
TILE_CANDLES = True     # wall candles drawn into the background (src/ctiles.asm)
FIXED_SLOTS = {0: None, 1: 0x0F, 2: None, 4: None, 6: None, 15: 0x30}
FREE_SLOTS = [3, 5, 7, 8, 9, 10, 11, 12, 13]     # 14 = whip (convert_simon.py)

# The NES decides collision per tile: tiles $60-$6B are solid ($F9DB).
SOLID_TILES = range(0x60, 0x6C)

# Stage maps in bank 4: world column 0 is the stage's header word + 24 bytes
# (6 bytes per 32-px column; the 4 columns before it are pre-drawn off-screen).
# Each block has its own 4x4 tile-block table (word per stage at $FA01) and
# graphics (cv_rom.BLOCK_CHR_SETS) and background palette.
MAP_BANK, BLOCKS = 4, 0x830A
BLOCK_TABLES = {1: 0x830A, 2: 0x8B25, 3: 0x9156, 4: 0x975B, 5: 0x9ED1, 6: 0xA537, 7: 0xA9F4}
BLOCK_PALETTES = {1: "1-courtyard", 2: "2-castle", 3: "3-castle", 4: "4-castle",
                  5: "5-castle", 6: "6-castle", 7: "7-dracula"}
# NES $2A, $2D, $30 (table at $FB56 by stage); stage 10 has its own ($39),
# 11-12 play block 2's ($2D): an area's "music" overrides
BLOCK_MUSIC = {1: "STAGE", 2: "STAGE2", 3: "STAGE3", 4: "STAGE2", 5: "STAGE5", 6: "STAGE6", 7: "STAGE7"}

# Block 2 runs right to left: its doors are at the left end of a section, and
# the 8 map columns before a section's world column 0 are the last 8 columns of
# the next stage's first section (the stage that the door leads to). Its areas
# include those columns, so every x in them is the NES x + BLOCK2_X_OFF.
BLOCK2_X_OFF = 256

# Areas in ROM bank order. Map ranges are [start, end) addresses in bank 4.
AREAS = [
    {
        "name": "1-courtyard",
        "map": (0x800A, 0x809A),        # courtyard + castle gate (768 px)
        "palette": "1-courtyard",
        "stage": 0, "section": 0,       # candle placement ($28, $46)
        "start_x": 40,                  # NES: Simon at world x 48 (centre)
        "exit_x": 671,                  # walking into the gate (NES $CF9B: his
                                        # middle at x 696 +/- 17; px 671-705) ...
        "next_area": 1,                 # ... enters the hall
        "exit_kind": 1,                 # (Simon walks into the gate first,
        "door_col": 88,                 # and goes behind its right pillar here)
    },
    {
        "name": "1-hall",
        "map": (0x809A, 0x81EA),        # entrance hall (1536 px), plus 8 columns
        "play_px": 1536,                # of stage 2 seen through its door
        "palette": "1-courtyard",       # the hall uses the same palette
        "stage": 1, "section": 0,
        "start_x": 40,
        "exit_x": 1500,                 # NES: the door opens at world x 1516
        "exit_y": 40,                   # (centre), on the upper floor only
        "next_area": 2,
        "max_cam": 1280,                # (the extra columns only show in the
        "exit_kind": 2,                 # door sequence: camera to 1408)
        "door_col": 191, "door_cam": 1408,
    },
    {
        "name": "2-upper",
        "map": (0x81BA, 0x824A),        # stage 2, section 1 (512 px): behind
        "play_px": 512,                 # (+ 8 columns of stage 3 for its door)
        "palette": "1-courtyard",       # the hall's door; same palette
        "stage": 2, "section": 1,
        "start_x": 40,                  # NES: world x 48 (centre), upper floor
        "exit_x": 484,                  # NES: the door at the top right opens at
        "exit_y": 40,                   # world x 492 (centre), on the ledge
        "next_area": 4,
        "max_cam": 256, "exit_kind": 2,
        "door_col": 63, "door_cam": 384,
        "below": 3,                     # two staircases lead down to section 0
    },
    {
        "name": "2-lower",
        "map": (0x82AA, 0x830A),        # stage 2, section 0 (512 px): the
        "palette": "1-courtyard",       # waterway under section 1
        "stage": 2, "section": 0,
        "start_x": 40,                  # (not used: entered by the stairs)
        "exit_x": None,
        "above": 2,
        "respawn": 2,                   # the NES restarts in section 1
    },
    {
        "name": "3-gallery",
        "map": (0x821A, 0x82AA),        # stage 3, section 0 (768 px), behind
        "palette": "1-courtyard",       # stage 2's door
        "stage": 3, "section": 0,
        "start_x": 40,                  # NES: world x 48 (centre), upper floor
        "exit_x": None,
        "next_area": 5,                 # after the boss and the stage clear
    },
    # ---- block 2 (all x: NES x + BLOCK2_X_OFF) ----
    {
        "name": "4-lower",
        "block": 2,
        "map": (0x8825 - 48, 0x8885),   # stage 4, section 0 (512 px; the NES
        "stage": 4, "section": 0,       # camera stays at 256: one screen)
        "x_off": BLOCK2_X_OFF,
        "start_x": 312 + BLOCK2_X_OFF,  # NES $CA0C: world x 320 (centre),
        "start_y": 192 - 64,            # on the floor (y 192)
        "min_cam": 256 + BLOCK2_X_OFF,
        "exit_x": None,
        "above": 6,                     # a staircase leads up to section 1
    },
    {
        "name": "4-upper",
        "block": 2,
        "map": (0x8915 - 48, 0x8975),   # stage 4, section 1 (512 px) after the
        "stage": 4, "section": 1,       # last 8 columns of stage 5's section 0
        "x_off": BLOCK2_X_OFF,
        "start_x": 440 + BLOCK2_X_OFF,  # (not used: entered by the stairs)
        "below": 5,
        "respawn": 5,
        "exit_x": 284, "exit_y": 40,    # the door at the left end, upper floor
        "exit_left": True, "exit_kind": 2,
        "door_col": 33, "door_row": 2, "door_cam": 128,
        "next_area": 7,
    },
    {
        "name": "5-lower",
        "block": 2,
        "map": (0x8885 - 48, 0x8915),   # stage 5, section 0 (768 px)
        "stage": 5, "section": 0,
        "x_off": BLOCK2_X_OFF,
        "start_x": 712 + BLOCK2_X_OFF,  # NES $CA0C: world x 720 (centre), y 96,
        "start_y": 96 - 64,             # facing left
        "start_face": 1,
        "exit_x": None,
        "above": 8,
    },
    {
        "name": "5-upper",
        "block": 2,
        "map": (0x8A95 - 48, 0x8B25),   # stage 5, section 1 (768 px) after the
        "stage": 5, "section": 1,       # last 8 columns of stage 6's section 0
        "x_off": BLOCK2_X_OFF,
        "start_x": 300 + BLOCK2_X_OFF,  # (not used: entered by the stairs)
        "below": 7,
        "respawn": 7,
        "exit_x": 284, "exit_y": 72,    # the door at the left end
        "exit_left": True, "exit_kind": 2,
        "door_col": 33, "door_row": 6, "door_cam": 128,
        "next_area": 9,
    },
    {
        "name": "6-lower",
        "block": 2,
        "map": (0x8A05 - 48, 0x8A95),   # stage 6, section 0 (768 px)
        "stage": 6, "section": 0,
        # three ceiling crushers (recorded): NES x, the lowest row their spikes
        # reach (nametable row), frames into their cycle at the start
        "crushers": [(352, 18, 40), (416, 18, 0), (480, 21, 20)],
        "x_off": BLOCK2_X_OFF,
        "start_x": 712 + BLOCK2_X_OFF,  # NES $CA0C: world x 720 (centre), y 128,
        "start_y": 128 - 64,            # facing left
        "start_face": 1,
        "exit_x": None,
        "above": 10,
    },
    {
        "name": "6-upper",
        "block": 2,
        "map": (0x8975 - 48, 0x8A05),   # stage 6, section 1 (768 px): Medusa's
        "stage": 6, "section": 1,       # room at its left end
        "x_off": BLOCK2_X_OFF,
        "start_x": 600 + BLOCK2_X_OFF,  # (not used: entered by the stairs)
        "below": 9,
        "respawn": 9,
        "exit_x": None,
        "next_area": 11,                # after Medusa and the stage clear
    },
    # ---- block 3 (stages 7-9): NES x as they are ----
    {
        "name": "7-lower",
        "block": 3,
        "map": (0x8DC6, 0x8E56),        # stage 7, section 0 (768 px)
        "stage": 7, "section": 0,
        "start_x": 712,                 # NES $CA0C: x 720 (centre), y 176,
        "start_y": 176 - 64,            # facing left
        "start_face": 1,
        "exit_x": None,
        "above": 12,                    # its staircase at x 159 leads up
    },
    {
        "name": "7-upper",
        "block": 3,
        "map": (0x8E56, 0x8EE6 + 48),   # stage 7, section 1 (768 px), plus 8
        "play_px": 768,                 # columns of stage 8 seen through its door
        "stage": 7, "section": 1,
        "start_x": 80,                  # (not used: entered by the stairs)
        "below": 11,
        "respawn": 11,
        "exit_x": 724, "exit_y": 88,    # the door at the right end
        "exit_kind": 2, "door_col": 94, "door_row": 8,
        "max_cam": 512, "door_cam": 640,
        "next_area": 13,
    },
    {
        "name": "8-lower",
        "block": 3,
        "map": (0x8EE6, 0x8F46 + 48),   # stage 8, section 0: 512 px, then on
        "stage": 8, "section": 0,       # into the next map's first 256 px
        "start_x": 40,                  # NES $CA0C: x 48 (centre), y 144
        "start_y": 144 - 64,
        "exit_x": None,
        "above": 14,
    },
    {
        "name": "8-upper",
        "block": 3,
        "map": (0x8F46, 0x9036 + 48),   # stage 8, section 1 (1280 px; its first
        "play_px": 1280,                # 480 are section 0's), plus 8 columns
        "stage": 8, "section": 1,       # of stage 9 seen through its door
        "start_x": 600,                 # (not used: entered by the stairs)
        "min_cam": 480,
        "below": 13,
        "respawn": 13,
        "exit_x": 1236, "exit_y": 56,   # the door at the right end
        "exit_kind": 2, "door_col": 158, "door_row": 4,
        "max_cam": 1024, "door_cam": 1152,
        "next_area": 15,
    },
    {
        "name": "9-bridge",
        "block": 3,
        "map": (0x9036, 0x9156),        # stage 9 (1536 px): the bridge and the
        "stage": 9, "section": 0,       # tower room of the boss
        "tidy_rows": 0x01,              # its statues' sky (msx_area.KEEP, SOFT)
        "start_x": 40,                  # NES $CA0C: x 48 (centre), y 112
        "start_y": 112 - 64,
        "exit_x": None,
        "next_area": 16,                # after the mummies and the stage clear
    },
    # block 4 (stages 10-12; bank 4 maps, tile blocks $975B, palette $CE61,
    # graphics sets 3 and 6): left to right
    {
        "name": "10-cave",
        "block": 4,
        "map": (0x945B, 0x957B),        # stage 10 (1536 px): the cave and its
        "stage": 10, "section": 0,      # waterway
        "start_x": 80 - 8,              # NES $CA0C: x 80, y 144
        "start_y": 144 - 64,
        "music": "STAGE4",              # (NES $39)
        # the NES's exit point ($FC19): screen x $D0, y $40 at the end of the
        # camera, halfway up the last staircase: stage 11 starts
        "exit_x": 1280 + 0xD0 - 8, "exit_y": 0x40 - 64, "exit_kind": 3,
        "next_area": 17,
    },
    {
        "name": "11-ruins",
        "block": 4,
        "map": (0x957B, 0x969B + 48),   # stage 11 (1536 px): outside, plus 8
        "play_px": 1536,                # columns of stage 12 seen through its door
        "stage": 11, "section": 0,
        "start_x": 48 - 8,              # NES: x 48, y 176
        "start_y": 176 - 64,
        "exit_x": 1500, "exit_y": 0xB0 - 64,  # the door at the right end (NES
        "exit_kind": 2, "door_col": 191, "door_row": 12,  # $FC19: y $B0)
        "max_cam": 1280, "door_cam": 1408,
        "next_area": 18,
    },
    {
        "name": "12-corridor",
        "block": 4,
        "map": (0x969B, 0x975B),        # stage 12 (1024 px): the corridor, and
        "stage": 12, "section": 0,      # Frankenstein's room at its end
        "start_x": 48 - 8,              # NES: x 48, y 176
        "start_y": 176 - 64,
        "exit_x": None,
        "next_area": 19,                # after Frankenstein and the stage clear
    },
    # Blocks 5-7 (stages 13-18). A section's camera runs between the pages in
    # the NES tables $FBCA (least page - 1, $F: none) and $FBB7 (last page):
    # high nibble section 0, low nibble section 1.
    # ---- block 5 (stages 13-15; tile blocks $9ED1, palette $CE74, sets 3 and 7)
    {
        "name": "13-lower",
        "block": 5,
        "map": (0x9B41, 0x9BA1),        # stage 13, section 0 (512 px)
        "stage": 13, "section": 0,
        "music": "STAGE5",              # (NES $36)
        "start_x": 48 - 8,              # NES $CA0C: x 48, y 176
        "start_y": 176 - 64,
        "exit_x": None,
        "above": 20,
    },
    {
        "name": "13-upper",
        "block": 5,
        "map": (0x9BA1, 0x9C91),        # stage 13, section 1 (1280 px)
        "stage": 13, "section": 1,
        "music": "STAGE5",
        "start_x": 80,                  # (not used: entered by the stairs)
        "below": 19,
        "respawn": 19,
        "exit_x": 1024 + 0xE8 - 8,      # NES $FC19: section 1, x $E8, y $B0
        "exit_y": 0xB0 - 64,            # at the camera's end
        "next_area": 21,
    },
    {
        "name": "14-lower",
        "block": 5,
        "map": (0x9BD1, 0x9CC1),        # stage 14, section 0: one screen at
        "stage": 14, "section": 0,      # 1024 (the camera stays there)
        "music": "STAGE5",
        "min_cam": 1024,
        "start_x": 1024 + 48 - 8,       # NES: camera 1024, x 48, y 176
        "start_y": 176 - 64,
        "exit_x": None,
        "above": 22,
    },
    {
        "name": "14-upper",
        "block": 5,
        "map": (0x9D21, 0x9E11),        # stage 14, section 1 (1280 px): left
        "stage": 14, "section": 1,
        "music": "STAGE5",
        "start_x": 1100,                # (not used: entered by the stairs)
        "below": 21,
        "respawn": 21,
        "exit_x": 0x1C - 4,             # NES $FC19: section 1, x $1C, y $B0 (the
                                        # wall stops Simon at 21)
        "exit_y": 0xB0 - 64, "exit_left": True,
        "next_area": 23,
    },
    {
        "name": "15-lower",
        "block": 5,
        "map": (0x9C61, 0x9D21),        # stage 15, section 0 (camera 512-768)
        "stage": 15, "section": 0,
        "music": "STAGE5",
        "min_cam": 512,
        "start_x": 768 + 208 - 8,       # NES: camera 768, x 208, y 176, facing
        "start_y": 176 - 64,            # left
        "start_face": 1,
        "exit_x": None,
        "above": 24,
    },
    {
        "name": "15-upper",
        "block": 5,
        "map": (0x9E11, 0x9ED1),        # stage 15, section 1 (1024 px): Death's
        "stage": 15, "section": 1,      # room at its left end
        "music": "STAGE5",
        "start_x": 900,                 # (not used: entered by the stairs)
        "below": 23,
        "respawn": 23,
        "exit_x": None,
        "next_area": 25,                # after Death and the stage clear
    },
    # ---- block 6 (stages 16-17; tile blocks $A537, palette $CE87, sets 3 and 8)
    {
        "name": "16-bridge",
        "block": 6,
        "map": (0xA297 - 48, 0xA3B7),   # stage 16 (1536 px), after the last 8
        "stage": 16, "section": 0,      # columns of stage 17's section 0: runs
        "music": "STAGE6",              # left (NES $33) to a door
        "x_off": BLOCK2_X_OFF,
        "start_x": 1280 + 224 - 8 + BLOCK2_X_OFF,  # NES: camera 1280, x 224,
        "start_y": 176 - 64,            # y 176, facing left
        "start_face": 1,
        "min_cam": BLOCK2_X_OFF,
        "exit_x": 324, "exit_y": 48,    # the door at the left end, on the bridge
        "exit_left": True, "exit_kind": 2,  # (its frame at NES x 32-56: 40 px
        "door_col": 38, "door_row": 3, "door_cam": 168,     # right of block 2's)
        "next_area": 26,
    },
    {
        "name": "17-lower",
        "block": 6,
        "map": (0xA207, 0xA297),        # stage 17, section 0 (768 px)
        "stage": 17, "section": 0,
        "music": "STAGE6",
        "start_x": 512 + 208 - 8,       # NES: camera 512, x 208, y 112, facing
        "start_y": 112 - 64,            # left
        "start_face": 1,
        "exit_x": None,
        "above": 27,
    },
    {
        "name": "17-upper",
        "block": 6,
        "map": (0xA417, 0xA4A7),        # stage 17, section 1 (768 px)
        "stage": 17, "section": 1,
        "music": "STAGE6",
        "start_x": 600,                 # (not used: entered by the stairs)
        "below": 26,
        "respawn": 26,
        "exit_x": 0x10 - 8,             # NES $FC19: section 1, x $10, y $70
        "exit_y": 0x70 - 64, "exit_left": True,
        "next_area": 28,
    },
    # ---- stage 18 (tile blocks $A9F4, palette $CE9A, sets 3 and 9)
    {
        "name": "18-lower",
        "block": 7,
        "map": (0xA8D4, 0xA964),        # stage 18, section 0 (camera 256-512)
        "stage": 18, "section": 0,
        "music": "STAGE7",              # (NES $3C)
        "min_cam": 256,
        "start_x": 512 + 208 - 8,       # NES: camera 512, x 208, y 112, facing
        "start_y": 112 - 64,            # left
        "start_face": 1,
        "exit_x": None,
        "above": 29,
    },
    {
        "name": "18-upper",
        "block": 7,
        "map": (0xA964, 0xA9F4),        # stage 18, section 1 (768 px): Dracula's
        "stage": 18, "section": 1,      # room at its left end
        "music": "STAGE7",
        "start_x": 600,                 # (not used: entered by the stairs)
        "below": 28,
        "respawn": 28,
        "exit_x": None,
    },
]

# Sections of a stage are joined by staircases: an end without a partner in
# its own section continues in the next one. On the NES, Simon keeps his x
# and his y moves by SECTION_DY (measured: y 207 in section 1 = y 49 in
# section 0). Must match SECTION_DY in src/config.inc.
SECTION_DY = 158
LINK_LEN = 64                   # least length of the off-screen part of such a staircase
SECTION_DOWN_Y, SECTION_UP_Y = 144, -17     # must match src/config.inc


# Stairs (bank 6, $9CBD): word at $FBF3 + 2*stage -> list of 2-byte endpoints,
# 0-terminated. Byte 0: y (high nibble), section (bit 2), type (bits 0-1:
# bit 1 = top end, bit 0 = staircase rises to the left). Byte 1: x / 8 in
# bits 7-3, screen page in bits 0-2. The pointers point into bank 6.
STAIR_TABLE = 0xFBF3
STAIR_X_ADJUST = 0x9D47         # bank 6: per-type x adjustment (signed)


def stairs(rom, stage, section):
    """-> list of (foot x, foot y, top x, top y, dir) in engine coordinates
    (Simon's box left/top); dir +1 = rises to the right, -1 = to the left."""
    p = rom.fixed(STAIR_TABLE + 2 * stage) | rom.fixed(STAIR_TABLE + 2 * stage + 1) << 8
    adj = [rom.rd(6, STAIR_X_ADJUST + i) for i in range(4)]
    ends = []
    while rom.rd(6, p) != 0:
        b0, b1 = rom.rd(6, p), rom.rd(6, p + 1)
        p += 2
        if (b0 >> 2) & 1 != section:
            continue
        t = b0 & 3
        a = adj[t] - 256 if adj[t] >= 128 else adj[t]
        ends.append((t, (b1 & 0xF8) + ((b1 & 7) << 8) + a, b0 & 0xF0))
    # Ends come in (foot, top) pairs, next to each other in the list, but not
    # always (stage 13 lists a foot after another staircase's ends): ends left
    # over are then matched with the nearest left-over end they make a
    # staircase with. An end still without a partner leads to another section
    # (a staircase down to the section below, say).
    out = []
    left = []
    i = 0
    while i < len(ends):
        pair = _staircase(ends[i], ends[i + 1]) if i + 1 < len(ends) else None
        if pair is None:
            left.append(ends[i])
            i += 1
            continue
        out.append(pair)
        i += 2
    # An end on a staircase's line between its ends is a landing (stage 17:
    # a staircase's top at a platform, a short flight going on above it):
    # two staircases, meeting there (else it became a staircase to another
    # section, running on into the floor).
    for end in list(left):
        t, x, y = end
        ex, ey = x + 2 - 8, y - 64
        for k, (fx, fy, tx, ty, d) in enumerate(out):
            if ty < ey < fy and abs(fx + d * (fy - ey) - ex) <= 6:
                mx = fx + d * (fy - ey)
                out[k:k + 1] = [(fx, fy, mx, ey, d), (mx, ey, tx, ty, d)]
                left.remove(end)
                break
    while left:
        a = left.pop(0)
        best = None
        for j, b in enumerate(left):
            pair = _staircase(a, b)
            if pair and (best is None or pair[1] - pair[3] < best[1][1] - best[1][3]):
                best = (j, pair)
        if best is None:
            out.append(_link_staircase(a))
        else:
            del left[best[0]]
            out.append(best[1])
    return out


def _link_staircase(end):
    """An end whose partner is in another section: a staircase that runs
    LINK_LEN px past the playfield edge (the engine switches sections when
    Simon gets there, before the made-up end)."""
    t, x, y = end
    d = -1 if t & 1 else 1
    ex, ey = x + 2 - 8, y - 64
    if t & 2:                                   # a top: continues down past the
        n = max(LINK_LEN, SECTION_DOWN_Y + 16 - ey)     # section switch line
        return (ex - d * n, ey + n, ex, ey, d)
    n = max(LINK_LEN, ey - SECTION_UP_Y + 16)   # a foot: continues up past it
    return (ex, ey, ex + d * n, ey - n, d)


def _staircase(a, b):
    """Two stair ends -> (foot x, foot y, top x, top y, dir), or None if they
    aren't the foot and top of one 45 degree staircase."""
    (ta, xa, ya), (tb, xb, yb) = a, b
    if (ta & 2) == (tb & 2) or (ta & 1) != (tb & 1):
        return None
    foot, top = ((xa, ya, ta), (xb, yb, tb)) if not ta & 2 else ((xb, yb, tb), (xa, ya, ta))
    d = -1 if foot[2] & 1 else 1
    # Simon lines up 2 px right of the endpoint (measured); exact 45 degrees
    fx, fy, ty = foot[0] + 2 - 8, foot[1] - 64, top[1] - 64
    tx = fx + d * (fy - ty)
    if fy <= ty or abs(tx - (top[0] + 2 - 8)) > 6:
        return None
    return (fx, fy, tx, ty, d)


def nes_to_msx_rgb(c):
    return tuple(min(7, (v * 7 + 127) // 255) for v in c)


def nes_width(area):
    """The area's own width in px on the NES (without columns added for doors)."""
    return area.get("play_px", (area["map"][1] - area["map"][0]) // 6 * 32 - area.get("x_off", 0))


def convert_area(rom, area, index, out_root, nes_rgb, simon_slots, carried=(), preview=True):
    import cv_rom
    out_dir = os.path.join(out_root, f"area_{index}")
    os.makedirs(out_dir, exist_ok=True)
    block = area.get("block", 1)
    rom.chr_sets = cv_rom.BLOCK_CHR_SETS[block]
    chr_ram = rom.chr_ram()
    pal = rom.palette(area.get("palette", BLOCK_PALETTES[block]))
    x_off = area.get("x_off", 0)

    key = f"area{index}"
    cv_rom.STAGE_LAYOUTS[key] = (MAP_BANK, area["map"][0], area["map"][1], BLOCK_TABLES[block])
    tiles, pals = rom.stage_nametable(key)
    width = len(tiles[0]) * 8

    # --- NES colours -> MSX palette slots ---
    used = set()
    for r in range(2, 24):
        for c in range(len(tiles[r])):
            used.update(pal[pals[r][c] * 4 + i] for i in range(1, 4))
    used.add(pal[0])
    msx_pal = list(PLACEHOLDER_PALETTE)
    nes_to_slot = {}
    for slot, nes in FIXED_SLOTS.items():
        if nes is not None:
            nes_to_slot[nes] = slot
            msx_pal[slot] = nes_to_msx_rgb(nes_rgb[nes])
    for slot, rgb in simon_slots.items():
        msx_pal[slot] = rgb
    free = list(FREE_SLOTS)
    for nes in sorted(used):
        if nes in nes_to_slot:
            continue
        rgb = nes_to_msx_rgb(nes_rgb[nes])
        same = [s for s, v in enumerate(msx_pal) if v == rgb and s not in (0, 2, 4, 6, 14)]
        if same:
            nes_to_slot[nes] = same[0]
            continue
        if not free:
            raise SystemExit(f"{area['name']}: more than 9 background colours")
        s = free.pop(0)
        msx_pal[s] = rgb
        nes_to_slot[nes] = s
    msx_pal[0] = msx_pal[1]

    # --- indexed image of the playfield (NES nametable rows 6..27) ---
    pixels = []
    for r in range(2, 24):
        rows = [[] for _ in range(8)]
        for c in range(len(tiles[r])):
            px = tile_pixels(chr_ram, BG_PATTERN_TABLE, tiles[r][c])
            p = pals[r][c]
            for y in range(8):
                rows[y] += [nes_to_slot[pal[0] if v == 0 else pal[p * 4 + v]] for v in px[y]]
        pixels += rows

    # --- collision per tile, as on the NES ---
    solid = [[1 if tiles[r][c] in SOLID_TILES else 0 for c in range(len(tiles[r]))]
             for r in range(2, 24)]

    # start: standing on the first solid tile below the top, at start_x
    sx = area["start_x"]
    col = (sx + 8) // 8
    if "start_y" in area:
        sy = area["start_y"]
    else:
        row = next((r for r in range(4, msx_area.PF_ROWS) if solid[r][col]), 4)
        sy = row * 8 - 32

    # --- candles and object sprites (colours: exact slot, else nearest) ---
    def slot_for_nes(nes):
        if nes == 0x0F:
            return 1
        rgb = nes_to_msx_rgb(nes_rgb[nes])
        return min(range(1, 16), key=lambda s: (sum((a - b) ** 2 for a, b in
                                                    zip(msx_pal[s], rgb)), s))
    door_vcol = 0
    exit_left = area.get("exit_left", False)
    if area.get("exit_kind") == 2:
        door_vcol = len(pixels[0]) // 8
        add_door_columns(rom, pixels, solid, area["door_col"], slot_for_nes, nes_to_slot[pal[0]],
                         left=exit_left, door_row=area.get("door_row", DOOR_ROW))
    crush_vcol, crushers = 0, []
    if area.get("crushers"):
        crush_vcol = len(pixels[0]) // 8
        crushers = add_crusher_columns(pixels, solid, area["crushers"][0][0] + x_off)
        crushers = [(nx + x_off, bottom, phase) for nx, bottom, phase in area["crushers"]]
    play_px = nes_width(area)               # objects only from the area itself
    cl = [(x + x_off, y, it, k) for x, y, it, k in
          convert_objects.candles(rom, area["stage"], area["section"], play_px)]
    # (a record left of the least camera x never comes on the screen: stage
    # 18 section 0 has the section above's Dracula in its list)
    cl = [c for c in cl if c[0] + 16 > area.get("min_cam", x_off)]
    en = [(x + x_off, y, t) for x, y, t in
          convert_objects.enemy_spawners(rom, area["stage"], area["section"], play_px)]
    # hidden treasures: port coordinates (x + x_off; y: the playfield is
    # the NES screen's y - 48); the spot by Simon's middle and feet, the
    # treasure by its sprite's left and top when it starts to rise
    tr = [(sx + x_off, sy - 48, trig, tx + x_off - 8, ty - 7 - 48, kind)
          for sx, sy, trig, tx, ty, kind in convert_objects.treasures(rom, area["stage"],
                                                                      area["section"])
          if kind < 4]
    tr = [t for t in tr if 0 <= t[0] < play_px + x_off]
    assert len(tr) <= 8, "the engine keeps 8 treasure bits per area"
    if tr:
        print("  treasures:", ", ".join(f"spot {sx},{sy} trigger {g} -> {tx},{ty} type {k}"
                                        for sx, sy, g, tx, ty, k in tr))
    convert_objects.write_treasures(os.path.join(out_dir, "treasures.bin"), tr)
    pl = convert_objects.platforms(rom, area["stage"], area["section"])
    if pl:
        print("  platforms:", ", ".join(f"x {c + x_off} y {y - 48}" for _, _, c, y, _ in pl))
    convert_objects.write_platforms(os.path.join(out_dir, "platforms.bin"), pl, x_off)
    # the wall candles are drawn into the background (8 sprites a line run
    # out at Simon's height): the map has each one's first flame frame; its
    # second frame and the plain wall (once whipped) are extra tiles; the
    # engine swaps them in (src/ctiles.asm). Each covers 2x2 tiles.
    ctiles = []                          # per candle: None, or (col, row, cells)
    extra = []
    if TILE_CANDLES:
        flames = [convert_objects.frame_pixels(rom, n, slot_for_nes) for n in ("candle1", "candle2")]
        for x, y, _it, k in cl:
            if k != convert_objects.KIND_CANDLE:
                ctiles.append(None)
                continue
            c0 = (x + min(px for px, _ in flames[0])) // 8
            r0 = (y + min(py for _, py in flames[0])) // 8
            if not (0 <= r0 and r0 + 1 < msx_area.PF_ROWS and 0 <= c0 and (c0 + 2) * 8 <= width):
                ctiles.append(None)
                continue
            base = [row[c0 * 8:c0 * 8 + 16] for row in pixels[r0 * 8:r0 * 8 + 16]]
            variants = []
            for f in (None,) + tuple(flames):
                img = [list(r) for r in base]
                for (px, py), v in (f or {}).items():
                    X, Y = x + px - c0 * 8, y + py - r0 * 8
                    if 0 <= X < 16 and 0 <= Y < 16 and v:
                        img[Y][X] = v
                variants.append(img)
            for Y in range(16):                       # the map: the first frame
                pixels[r0 * 8 + Y][c0 * 8:c0 * 8 + 16] = variants[1][Y]
            cells = []
            for dr in (0, 1):
                for dc in (0, 1):
                    for v in (0, 2):
                        extra.append((r0 + dr, [variants[v][dr * 8 + Y][dc * 8:dc * 8 + 8]
                                                for Y in range(8)]))
                    cells.append((c0 + dc, r0 + dr))
            ctiles.append((c0, r0, cells))
    # breakable walls: the 16x16 block's tile column and row (the records'
    # y counts from the top of the screen, the HUD's 48 lines included).
    # Broken, a block shows the backdrop: two extra tiles of it, one in the
    # band of each of its rows (the same tile number would be another
    # picture in another band)
    wl = [((x + x_off) // 8, (y - 48) // 8, it)
          for x, y, it in convert_objects.walls(rom, area["stage"], area["section"])]
    wl = [w for w in wl if 0 <= w[0] * 8 < play_px + x_off and 0 <= w[1] < 21]
    assert len(wl) <= 2, "the engine keeps 2 wall bits per area"
    if wl:
        print("  breakable walls:", ", ".join(f"col {c} row {r} item {i:#x}" for c, r, i in wl))
    wall_extra = len(extra)
    backdrop = nes_to_slot[pal[0]]
    for _c, r, _it in wl:
        for rr in (r, r + 1):
            extra.append((rr, [[backdrop] * 8 for _ in range(8)]))
    # and a backdrop tile in each band (playfield rows 0, 6, 14: screen bands
    # 0, 1, 2), for whatever the engine erases (Medusa's statue)
    bd_extra = len(extra)
    for rr in (0, 6, 14):
        extra.append((rr, [[backdrop] * 8 for _ in range(8)]))
    need = convert_objects.needed_frames(
        cl, en, carried, convert_objects.DROP_LISTS[convert_objects.drop_group(area["stage"])],
        {t[5] for t in tr}, bool(pl), [it for _, _, it in wl])
    if any(ctiles):                      # (no candle sprites then)
        need -= {"candle1", "candle2"}
    # sprite colours the background lacks go into the palette's free slots,
    # the most used first (pickups weigh most): else they take the nearest
    # colour, e.g. red hearts turn brown where the background has no red
    subs = {n for i in carried if i in convert_objects.SUB_OF_ITEM
            for n in convert_objects.SUB_SETS[convert_objects.SUB_OF_ITEM[i]]}
    added = []
    for nes, _n in sorted(convert_objects.frame_colour_counts(rom, need | subs).items(),
                          key=lambda kv: (-kv[1], kv[0])):
        rgb = nes_to_msx_rgb(nes_rgb[nes])
        if nes == 0x0F or rgb in msx_pal[1:]:
            continue
        if not free:
            break
        s = free.pop(0)
        msx_pal[s] = rgb
        added.append(f"${nes:02X}")
    if added:
        print("  sprite colours added to the palette:", ", ".join(added))
    msx_sprites.PALETTE = msx_pal       # (closest shades for 3-colour lines)
    objs = convert_objects.object_sprites(rom, slot_for_nes, need, carried)
    msx_sprites.PALETTE = None
    write_object_sprites(out_dir, index, objs)
    n_obj_patterns = objs.n_main
    convert_objects.write_candles(os.path.join(out_dir, "candles.bin"), cl)
    convert_objects.write_enemies(os.path.join(out_dir, "enemies.bin"), en)

    st = [(fx + x_off, fy, tx + x_off, ty, d)
          for fx, fy, tx, ty, d in stairs(rom, area["stage"], area["section"])]
    data = bytearray([len(st)])
    for fx, fy, tx, ty, d in st:
        data += bytes([fx & 0xFF, fx >> 8, fy & 0xFF, tx & 0xFF, tx >> 8, ty & 0xFF, d & 0xFF])
    with open(os.path.join(out_dir, "stairs.bin"), "wb") as f:
        f.write(data)

    write_crushers(out_dir, crushers)
    if "tidy_rows" in area:             # NES colour to keep (msx_area.KEEP)
        msx_area.KEEP, msx_area.SOFT = nes_to_slot[area["tidy_rows"]], {1}
    params = msx_area.write_area(out_dir, pixels, msx_pal, solid, sx, sy, area["name"], extra)
    msx_area.KEEP, msx_area.SOFT = None, ()
    params["backdrop"] = params["extra_tiles"][bd_extra:bd_extra + 3]
    # count, then per candle (candles.bin's order): its left tile column (2;
    # 0xFFFF: a sprite candle), top tile row, and per cell (top left, top
    # right, bottom left, bottom right) the tiles: wall, flame 1, flame 2
    data = bytearray([len(ctiles) if any(ctiles) else 0])
    k = 0
    for ct in ctiles if any(ctiles) else ():
        if ct is None:
            data += b"\xff" * 15
            continue
        c0, r0, cells = ct
        data += bytes([c0 & 0xFF, c0 >> 8, r0])
        for c, r in cells:
            data += bytes([params["extra_tiles"][k], params["tile_map"][c][r],
                           params["extra_tiles"][k + 1]])
            k += 2
    with open(os.path.join(out_dir, "ctiles.bin"), "wb") as f:
        f.write(data)
    convert_objects.write_walls(os.path.join(out_dir, "walls.bin"),
                                [(c, r, it, params["extra_tiles"][wall_extra + 2 * i],
                                  params["extra_tiles"][wall_extra + 2 * i + 1])
                                 for i, (c, r, it) in enumerate(wl)])
    nxt = AREAS[area.get("next_area", 0)]
    if area.get("exit_kind") == 2 and exit_left:
        # the next stage's last 8 columns are this area's first 8: its x is
        # this area's x + (its width - 256); it starts at its camera maximum
        nxt_w = (nxt["map"][1] - nxt["map"][0]) // 6 * 32
        walk_end, cam_end = nxt["start_x"] - (nxt_w - 256), 0
    elif area.get("exit_kind") == 2:
        walk_end, cam_end = area.get("play_px", width) + nxt["start_x"], area.get("play_px", width)
    else:
        walk_end, cam_end = 0, area.get("play_px", width)
    params.update(dir=f"area_{index}", obj_patterns=n_obj_patterns, subs=sorted(objs.subs),
                  sub_slot=objs.sub_slot, swaps=len(objs.swaps), swap_slot=objs.n_main,
                  items=sorted(c for c, d in objs.items.items() if d), item_slot=objs.item_slot,
                  exit_x=area.get("exit_x"), exit_y=area.get("exit_y", 0xFF),
                  below=area.get("below", 0xFF), above=area.get("above", 0xFF),
                  respawn=area.get("respawn", index),
                  stage_no=area["stage"] if area["stage"] >= 1 else 1,
                  exit_kind=area.get("exit_kind", 0), door_col=area.get("door_col", 0),
                  door_cam=area.get("door_cam", 0), door_vcol=door_vcol,
                  walk_end=walk_end, cam_end=cam_end,
                  min_cam=area.get("min_cam", x_off), music=area.get("music", BLOCK_MUSIC[block]),
                  start_face=area.get("start_face", 0), exit_left=int(exit_left),
                  door_row=area.get("door_row", DOOR_ROW), crush_vcol=crush_vcol,
                  max_cam=area.get("max_cam", width - 256),     # (not the door's columns)
                  next_area=area.get("next_area", 0))

    if preview:
        pgt = [open(os.path.join(out_dir, f"bg_pgt_b{b}.bin"), "rb").read() for b in range(3)]
        ct = [open(os.path.join(out_dir, f"bg_ct_b{b}.bin"), "rb").read() for b in range(3)]
        tmap = open(os.path.join(out_dir, "level_tiles.bin"), "rb").read()
        rgb8 = [tuple(v * 255 // 7 for v in c) for c in msx_pal]
        img = [[(0, 0, 0)] * width for _ in range(len(pixels))]
        for tc in range(width // 8):
            for tr in range(msx_area.PF_ROWS):
                b = msx_area.band_of(tr)
                t = tmap[tc * msx_area.PF_ROWS + tr] - msx_area.BG_TILE_BASE
                for y in range(8):
                    bits, colr = pgt[b][t * 8 + y], ct[b][t * 8 + y]
                    for x in range(8):
                        c = colr >> 4 if bits & (0x80 >> x) else colr & 15
                        img[tr * 8 + y][tc * 8 + x] = rgb8[c]
                    if solid[tr][tc]:
                        img[tr * 8][tc * 8] = (255, 255, 0)
        write_png(os.path.join(out_dir, "level_msx_preview.png"), width, len(img), img)

    kinds = ["brazier", "candle", "panther", "?", "?", "boss", "knight", "hbat", "medusa",
             "flea", "skeleton", "pillar", "raven", "ghost", "mummy", "rskel", "dragon", "?", "frank",
             "aknight", "gbat", "death", "dracula"]
    print(f"area {index} {area['name']}: {width} px, tiles per band {params['tiles']}, "
          f"{params['lossy_rows']}/{params['total_rows']} tile rows reduced, "
          f"start ({sx},{sy}), {len(st)} stairs, {len(en)} enemy spawners {en}, {len(cl)} candles "
          f"({', '.join(f'{kinds[k]}@{x + 8}' for x, _, _, k in cl[:6])}{', ...' if len(cl) > 6 else ''})"
          + (f", enemies: {', '.join(f'{kinds[k]}@{x + 8}' for x, _, _, k in cl if k > 1)}"
             if any(k > 1 for *_, k in cl) else ""))
    return params


# HUD sub-weapon icons (recorded: the NES HUD's sub-weapon box), in the order of
# HUD_ICON_NAMES in gen_placeholder_assets.py: (tile, dx, palette, flip)
HUD_ICONS = [
    [(0xBD, 0, 2, 3), (0xBB, 8, 2, 3)],         # dagger
    [(0xB7, 0, 1, 0), (0xB9, 8, 1, 0)],         # axe
    [(0xA1, 0, 2, 0), (0xA3, 8, 2, 0)],         # holy water
    [(0x89, 0, 2, 0), (0x8B, 8, 2, 0)],         # stopwatch
    [(0x52, 0, 2, 0), (0x54, 8, 2, 0)],         # cross (its item's picture)
]
HUD_ICON_FIRST = 4                  # HUD tile index of the first icon tile


# The opened door (recorded: sprites over the door's wall on the NES), relative
# to the door's tile column and DOOR_ROW: (tile, dx, dy), palette 3, mirrored.
# Half open: the door column goes dark and the door shows on the 2 columns to its
# right; open: 3 columns wide over the doorway.
DOOR_HALF = [(0x77, 8, 0), (0x7B, 8, 16), (0x7B, 8, 32),
             (0x75, 16, 0), (0x79, 16, 16), (0x79, 16, 32)]
DOOR_OPEN = [(0x87, 0, 0), (0x7B, 0, 16), (0x7B, 0, 32),
             (0x87, 8, 0), (0x7B, 8, 16), (0x7B, 8, 32),
             (0x85, 16, 0), (0x7B, 16, 16), (0x7B, 16, 32)]
DOOR_ROW = 2                        # playfield row (NES nametable row 8); must match src/config.inc
# After the door shuts Simon walks on into the next stage's first columns (shown
# at the end of the area's map) to the next stage's start x, and the screen
# scrolls on to where the next stage's map begins: then the next stage loads
# with no jump (and Simon is still on its ledge)
DOOR_ROWS = 6


def add_door_columns(rom, pixels, solid, door_col, slot_for_nes, backdrop, left=False,
                     door_row=None):
    """Append 6 tile columns to the level image (never on screen): the door's 3
    columns half open, then open, drawn over the wall. The door sequence copies
    them into the name table (src/area.asm, door_vram). A door at the left end
    of an area opens to the left: the picture is mirrored, and its 3 columns are
    the door's column and the 2 to its left."""
    from cv_rom import tile_pixels
    DOOR_ROW = door_row if door_row is not None else globals()["DOOR_ROW"]
    chr_ram = rom.chr_ram()
    pal = [rom.fixed(convert_objects.SPRITE_PALETTES + 3 * 4 + v) for v in range(4)]
    x0 = (door_col - 2) * 8 if left else door_col * 8
    for sprites, dark_first in ((DOOR_HALF, True), (DOOR_OPEN, True)):
        block = [row[x0:x0 + 24] for row in pixels]
        if left:
            sprites = [(tile, 16 - dx, dy, True) for tile, dx, dy in sprites]
        else:
            sprites = [(tile, dx, dy, False) for tile, dx, dy in sprites]
        if dark_first:
            dark = slice(16, 24) if left else slice(0, 8)
            for y in range(DOOR_ROW * 8, (DOOR_ROW + DOOR_ROWS) * 8):
                block[y][dark] = [backdrop] * 8
        for tile, dx, dy, unmirror in sprites:
            table, top = (tile & 1) * 0x1000, tile & 0xFE
            for half in (0, 1):
                px = tile_pixels(chr_ram, table, top + half)
                for y in range(8):
                    for x in range(8):
                        v = px[y][x if unmirror else 7 - x]     # mirrored (NES attribute $43)
                        if v:
                            block[DOOR_ROW * 8 + dy + half * 8 + y][dx + x] = slot_for_nes(pal[v])
        for y, row in enumerate(pixels):
            row += block[y]
    for row in solid:
        row += [0] * 6


# Stage 6's ceiling crushers (recorded: background tiles the NES rewrites). In
# the map one rests with its chain at nametable row 14 and its spikes at row 15.
# Each cycle: the spikes drop a row every 4 frames to their lowest row, stay 4
# frames, and go back up a row every 16 frames to row 14.
CRUSH_TOP = 14                      # highest row of the spikes (nametable row)
CRUSH_LOW = 21                      # lowest row any of them reaches
CRUSH_FIRST_ROW = CRUSH_TOP - 6     # first playfield row the engine rewrites
CRUSH_ROWS = CRUSH_LOW - CRUSH_TOP + 1


def add_crusher_columns(pixels, solid, x):
    """Append 4 tile columns for each height of the spikes (rows CRUSH_TOP to
    CRUSH_LOW): chain above the spikes, nothing below, cut from the crusher at
    world x as the map draws it. The engine copies them into the name table."""
    def row(nt_row, dx):
        y0 = (nt_row - 6) * 8
        return [r[x + dx:x + dx + 8] for r in pixels[y0:y0 + 8]]
    for spikes in range(CRUSH_TOP, CRUSH_LOW + 1):
        for dx in range(0, 32, 8):
            col = [r[x + dx:x + dx + 8] for r in pixels]        # the map's own column
            for nt_row in range(CRUSH_TOP, CRUSH_LOW + 1):
                src = 14 if nt_row < spikes else 15 if nt_row == spikes else 16
                y0 = (nt_row - 6) * 8
                col[y0:y0 + 8] = row(src, dx)
            for y, r in enumerate(pixels):
                r += col[y]
            for r in solid:
                r.append(0)


def crusher_segments(bottom):
    """(row, frames) steps of one cycle, starting at the top"""
    segs = [(r, 4) for r in range(CRUSH_TOP + 1, bottom + 1)]
    segs[-1] = (bottom, 8)              # (reached, then 4 frames still)
    segs += [(r, 16) for r in range(bottom - 1, CRUSH_TOP - 1, -1)]
    return segs


def write_crushers(out_dir, crushers):
    """crushers.bin: count, then per crusher x (2 bytes), a phase (frames) and its
    cycle: steps, then (spike row - CRUSH_TOP, frames) per step"""
    data = bytearray([len(crushers)])
    for x, bottom, phase in crushers:
        segs = crusher_segments(bottom)
        data += bytes([x & 0xFF, x >> 8, phase, len(segs)])
        for r, n in segs:
            data += bytes([r - CRUSH_TOP, n])
    with open(os.path.join(out_dir, "crushers.bin"), "wb") as f:
        f.write(data)


def write_object_sprites(out_dir, index, objs):
    """a<n>_obj_spt/sct/frames.bin, the frame table include, and a<n>_sub<k>_spt.bin
    for each sub-weapon's window patterns (see convert_objects.ObjectSprites)"""
    p = f"a{index}_obj"
    for suffix, data in (("spt", objs.main_spt), ("sct", objs.sct), ("frames", objs.frames)):
        with open(os.path.join(out_dir, f"{p}_{suffix}.bin"), "wb") as f:
            f.write(data)
    for n, data in objs.subs.items():
        with open(os.path.join(out_dir, f"a{index}_sub{n}_spt.bin"), "wb") as f:
            f.write(data)
    for n, data in objs.items.items():
        with open(os.path.join(out_dir, f"a{index}_item{n}_spt.bin"), "wb") as f:
            f.write(data)
    for n, data in enumerate(objs.swaps):
        with open(os.path.join(out_dir, f"a{index}_swap{n}_spt.bin"), "wb") as f:
            f.write(data)
    lines = ["; generated sprite frames - do not edit",
             f"{p.upper()}_FRAME_COUNT equ {len(objs.offsets)}",
             f"{p.upper()}_PATTERNS    equ {objs.n_main}",
             f"{p}_frame_table:"]
    for name, off in zip(convert_objects.OBJ_FRAMES, objs.offsets):
        lines.append(f"        dw {p}_frames+{off:<5}  ; {name}")
    with open(os.path.join(out_dir, f"{p}_frames.inc"), "w") as f:
        f.write("\n".join(lines) + "\n")


def write_hud_icons(rom, out_dir):
    """Replace the placeholder icon tiles in hud_pgt.bin / hud_ct.bin with the
    ROM's sub-weapon icons, white on black (the HUD has 2 colours per row)."""
    chr_ram = rom.chr_ram()
    pgt = bytearray(open(os.path.join(out_dir, "hud_pgt.bin"), "rb").read())
    ct = bytearray(open(os.path.join(out_dir, "hud_ct.bin"), "rb").read())
    for i, sprites in enumerate(HUD_ICONS):
        lit = set()
        for tile, dx, _pal, flip in sprites:
            table, top = (tile & 1) * 0x1000, tile & 0xFE
            for half in (0, 1):
                px = cv_rom_tile_pixels(chr_ram, table, top + half)
                for y in range(8):
                    for x in range(8):
                        if px[y][7 - x if flip & 1 else x]:
                            yy = 15 - (half * 8 + y) if flip & 2 else half * 8 + y
                            lit.add((dx + x, yy))
        for q, (tx, ty) in enumerate(((0, 0), (8, 0), (0, 8), (8, 8))):
            t = HUD_ICON_FIRST + i * 4 + q
            for y in range(8):
                pgt[t * 8 + y] = sum(0x80 >> x for x in range(8) if (tx + x, ty + y) in lit)
                ct[t * 8 + y] = 0xF1
    with open(os.path.join(out_dir, "hud_pgt.bin"), "wb") as f:
        f.write(pgt)
    with open(os.path.join(out_dir, "hud_ct.bin"), "wb") as f:
        f.write(ct)


def cv_rom_tile_pixels(chr_ram, table, n):
    from cv_rom import tile_pixels
    return tile_pixels(chr_ram, table, n)


def convert(rom_path, out_dir, nes_pal_path=None):
    import cv_rom
    rom = CastlevaniaROM(rom_path)
    nes_rgb = load_nes_palette(nes_pal_path)
    os.makedirs(out_dir, exist_ok=True)

    # Simon (common to all areas): sprites, colours for slots 2/4/6/14, jump arc
    bank, frame_names, simon_slots, jump, kb = convert_simon.convert(rom, nes_rgb, nes_to_msx_rgb)
    msx_sprites.write_bank(out_dir, bank, frame_names, extra_dy=1)   # NES: 1 line lower
    with open(os.path.join(out_dir, "player_jump.bin"), "wb") as f:
        f.write(jump)
    with open(os.path.join(out_dir, "player_kb.bin"), "wb") as f:
        f.write(kb)

    # sub-weapons Simon can carry into each area: those found in it or before
    # it (areas are in play order)
    areas, carried = [], set()
    for i, a in enumerate(AREAS):
        width = nes_width(a)
        rom.chr_sets = cv_rom.BLOCK_CHR_SETS[a.get("block", 1)]
        items = {it for _, _, it, _ in convert_objects.candles(rom, a["stage"], a["section"], width)}
        items |= set(convert_objects.DROP_LISTS[convert_objects.drop_group(a["stage"])])
        carried |= items & set(convert_objects.SUB_FRAMES)
        areas.append(convert_area(rom, a, i, out_dir, nes_rgb, simon_slots, carried))
    rom.chr_sets = cv_rom.BLOCK_CHR_SETS[1]
    write_hud_icons(rom, out_dir)
    areas_asm.write(out_dir, areas)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("rom")
    ap.add_argument("out_dir")
    ap.add_argument("--nes-palette")
    args = ap.parse_args()
    convert(args.rom, args.out_dir, args.nes_palette)


if __name__ == "__main__":
    main()
