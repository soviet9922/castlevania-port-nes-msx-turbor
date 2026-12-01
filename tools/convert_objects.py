"""Convert candles/braziers and item sprites from the user's ROM.

Candle placement (fixed bank, see docs/NES_NOTES.md):
  word at $D29B + 2*stage        -> per-stage table
  word at that table + 2*section -> per-section table, 2 bytes per 64-px chunk:
                                    (enemy group, candle group)
  candle group g: word at $D6D1 + 2*g ($D7D1 when bit 7 is set) -> record
  record: [$FF item] [$FE] x y    (0 = no candle; $FE = brazier, object $28)

Observed in the game: the object is centred at world x = (chunk-1)*64 + x;
y is the NES centre line of a wall candle / foot line of a brazier.
Drop codes seen: 0 (brazier: whip upgrade; wall candle: usually a small
heart - the NES has a drop rule not decoded yet), 4 big heart, 8 dagger.
Other codes ($0A, $0B, $11, $21) are not identified and drop a small heart.

Engine item ids: 0 whip upgrade, 1 big heart, 2 dagger, 3 small heart.
Engine object kinds: 0 brazier (16x32 box), 1 wall candle (16x16 box at y+8).

Sprites (8x16, tile bit 0 selects the pattern table, as on the NES):
  brazier  flame $97/$99 (palette 3) over bowl $9B (palette 2), mirrored pairs
  burst    $91+$70, $93+$70, $93, $95 (palette 3)
  items    big heart $BF pair (pal 3), whip upgrade $C1 $C3 (pal 3),
           dagger $BD $BB (pal 2, flipped), small heart $9F (pal 3)
  candle   $40 / $50 alternating every 9 frames (pal 3)
"""

from cv_rom import tile_pixels
from msx_sprites import SpriteBank

STAGE_TABLE = 0xD29B
CANDLE_GROUPS = (0xD6D1, 0xD7D1)
SPRITE_PALETTES = 0xCDEB         # 4 x 4 colours after the $3F $10 header

# engine object frame numbers (src/objects.asm)
OBJ_FRAMES = ["brazier1", "brazier2", "burst1", "burst2", "burst3", "burst4",
              "heart", "whipup", "dagger", "candle1", "candle2", "smallheart",
              "zombie_l1", "zombie_l2", "zombie_r1", "zombie_r2",
              "panther_sit_l", "panther_run1_l", "panther_run2_l", "panther_run3_l",
              "panther_sit_r", "panther_run1_r", "panther_run2_r", "panther_run3_r",
              "bat1_l", "bat2_l", "bat3_l", "bat1_r", "bat2_r", "bat3_r",
              "fish_walk1_l", "fish_walk2_l", "fish_shoot_l",
              "fish_walk1_r", "fish_walk2_r", "fish_shoot_r", "fireball",
              "boss_open", "boss_up", "orb", "dagger_fly_r", "dagger_fly_l",
              "axe1", "axe2", "axe3", "axe4", "bottle", "flame1", "flame2", "flame3",
              "holy_item", "watch_item", "flame4", "flame5", "axe_item", "boss_sleep",
              "mhead1_l", "mhead2_l", "mhead1_r", "mhead2_r",
              "hbat_hang", "hbat1_l", "hbat2_l", "hbat3_l", "hbat1_r", "hbat2_r", "hbat3_r",
              "medusa1", "medusa2", "snake_l", "snake_r",
              "flea_l", "flea_r", "ghost_l", "ghost_r", "bone", "pillar",
              "raven_perch", "raven1_l", "raven2_l", "raven3_l", "raven1_r", "raven2_r", "raven3_r",
              "mummy_l", "mummy_r", "bandage1", "bandage2",
              "knight1_l", "knight2_l", "knight3_l", "knight1_r", "knight2_r", "knight3_r",
              "skel1_l", "skel2_l", "skel1_r", "skel2_r",
              "mummy2_l", "mummy3_l", "mummy2_r", "mummy3_r",
              "pillar_r", "pillar_fl", "pillar_fr", "mummy_fl", "mummy_fr",
              "flea2_l", "flea2_r", "eagle1_l", "eagle2_l", "eagle1_r", "eagle2_r",
              "rskel1_l", "rskel2_l", "rskel1_r", "rskel2_r",
              "rpile_l", "rhalf_l", "rpile_r", "rhalf_r",
              "dhead", "dhead2", "vert",
              "frank1_l", "frank2_l", "frank3_l", "frank1_r", "frank2_r", "frank3_r",
              "aknight1_l", "aknight2_l", "aknight1_r", "aknight2_r", "gbat1", "gbat2",
              "death_l", "death_r", "sickle1_l", "sickle2_l", "sickle3_l", "sickle4_l",
              "sickle1_r", "sickle2_r", "sickle3_r", "sickle4_r",
              "drac_stand_l", "drac_cape_l", "drac_head_l", "drac_stand_r", "drac_cape_r", "drac_head_r",
              "mon_stand1_l", "mon_stand2_l", "mon_crouch_l", "mon_jump_l", "mon_high_l", "mon_land_l",
              "mon_fire_l", "mon_stand1_r", "mon_stand2_r", "mon_crouch_r", "mon_jump_r", "mon_high_r",
              "mon_land_r", "mon_fire_r", "debris",
              "bag100", "bag400", "bag700", "pork", "cross_item", "rosary", "potion",
              "shot2", "shot3", "pop100", "pop400", "pop700", "cross1", "cross2", "cross3"]
# hidden treasures (NES $FC3F): their pictures in the 4 sprite palettes (the
# NES cycles them every 2 frames), by type; and the 1000 / 2000 popups
TREASURE_TILES = [(0x60, 0x62), (0xB1, 0xB3), (0xA0, 0xA2), (0xA4, 0xA6)]   # bag, 1-up, $DF, $E0
OBJ_FRAMES += [f"tr{t}_{p}" for t in range(4) for p in range(4)] + ["pop1000", "pop2000"]
OBJ_FRAMES += ["plat"]              # a moving platform: a 32x8 bar

# Black panther: 32x16, palette 3, art faces left (recorded in the hall).
# Run cycle run1 -> run2 -> run3, 7 frames each; the leap shows run2.
PANTHER_LEFT = {
    "panther_sit_l": [(0xB0, 8, 0, 3, 0), (0xB2, 16, 0, 3, 0), (0xB4, 24, 0, 3, 0)],
    "panther_run1_l": [(0xC0, 0, 0, 3, 0), (0xC2, 8, 0, 3, 0), (0xC4, 16, 0, 3, 0), (0xC6, 24, 0, 3, 0)],
    "panther_run2_l": [(0xB8, 0, 0, 3, 0), (0xBA, 8, 0, 3, 0), (0xBC, 16, 0, 3, 0), (0xBE, 24, 0, 3, 0)],
    "panther_run3_l": [(0xC8, 0, 0, 3, 0), (0xCA, 8, 0, 3, 0), (0xCC, 16, 0, 3, 0), (0xCE, 24, 0, 3, 0)],
}

KIND_BRAZIER, KIND_CANDLE, KIND_PANTHER = 0, 1, 2
KIND_BOSS = 5
KIND_KNIGHT, KIND_HBAT = 6, 7   # block 2's placed enemies (16x32, 16x16)
KIND_MEDUSA = 8                 # the stage 6 boss (box as the stage 3 boss's)
# block 3's placed enemies (recorded in stages 7-9)
KIND_FLEA, KIND_SKEL, KIND_PILLAR, KIND_RAVEN, KIND_GHOST = 9, 10, 11, 12, 13
ENEMY_FLEA, ENEMY_SKEL, ENEMY_PILLAR, ENEMY_RAVEN = 0x4C, 0x50, 0x4E, 0x4F
ENEMY_GHOST = 0x0D              # (and $8D) outside stage 6, where they are crushers
KIND_MUMMY = 14                 # stage 9's boss: two mummies (record $5A, object $1A)
KIND_RSKEL = 15                 # block 4: the red skeleton (record $53, object $13)
KIND_DRAGON = 16                # block 4: the bone dragon (record $54, objects $14-$16)
KIND_FRANK = 18                 # stage 12's boss (record $5C: Frank $1C and Igor $1F)
ENEMY_FRANK = 0x5C
KIND_AKNIGHT, KIND_GBAT = 19, 20  # blocks 5-6: the axe knight ($4A, object $0A),
ENEMY_AKNIGHT, ENEMY_GBAT = 0x4A, 0x5E  # the giant bat ($5E, object $1E)
KIND_DEATH, ENEMY_DEATH = 21, 0x58  # stage 15's boss (record $58, object $18)
KIND_DRACULA, ENEMY_DRACULA = 22, 0x5D  # stage 18's boss (record $5D, object $1D)
ENEMY_RSKEL, ENEMY_DRAGON = 0x53, 0x54
ENEMY_MUMMY = 0x5A
ENEMY_MEDUSA_BOSS = 0x5B        # its enemy group record (object $1B)
ENEMY_BOSS = 0x59               # enemy group record type: the stage 3 boss
ENEMY_KNIGHT = 0x48             # block 2: a spear knight (object $08)
ENEMY_HBAT = 0x47               # block 2: a bat hanging until Simon comes (object $07)
ITEM_NONE = 0xFF
ENEMY_PANTHER = 0x51            # enemy group record type: a waiting black panther
# items: the NES's obj_item codes ($EC16; a candle record's code, resolved by
# the engine's candle_item when the item appears: code 0 becomes a small heart,
# a whip upgrade, a 100 money bag or the double/triple shot)
ITEM_SMALLHEART, ITEM_BAG, ITEM_WHIPUP, ITEM_HEART, ITEM_PORK = 0x00, 0x01, 0x03, 0x04, 0x05
ITEM_DAGGER, ITEM_CROSS, ITEM_ROSARY, ITEM_HOLYWATER = 0x08, 0x09, 0x0A, 0x0B
ITEM_SHOT, ITEM_AXE, ITEM_POTION, ITEM_STOPWATCH = 0x0C, 0x0D, 0x0E, 0x0F
# the random enemy drops by stage group (NES $E143: stages 1-3, 4-6, ... 16-18)
DROP_LISTS = [[0x0A, 0x0F, 0x0B, 0x00], [0x0B, 0x0A, 0x00, 0x09], [0x0A, 0x0A, 0x0E, 0x00],
              [0x0A, 0x0E, 0x0D, 0x00], [0x00, 0x0F, 0x0E, 0x08], [0x09, 0x0F, 0x0A, 0x00]]


def drop_group(stage):
    return 0 if stage <= 3 else (stage - 1) // 3

# frame: list of (tile, dx, dy, palette, hflip) relative to the object's
# 16x32 box top-left (box = brazier: flame on top, bowl below)
FRAME_SPRITES = {
    "brazier1": [(0x97, 0, 0, 3, 0), (0x97, 8, 0, 3, 1), (0x9B, 0, 16, 2, 0), (0x9B, 8, 16, 2, 1)],
    "brazier2": [(0x99, 0, 0, 3, 0), (0x99, 8, 0, 3, 1), (0x9B, 0, 16, 2, 0), (0x9B, 8, 16, 2, 1)],
    "burst1": [(0x91, 4, 8, 3, 0), (0x70, 8, 8, 3, 0)],
    "burst2": [(0x93, 4, 8, 3, 0), (0x70, 8, 8, 3, 0)],
    "burst3": [(0x93, 4, 8, 3, 0)],
    "burst4": [(0x95, 4, 8, 3, 0)],
    "heart": [(0xBF, 0, 8, 3, 0), (0xBF, 8, 8, 3, 1)],
    "whipup": [(0xC1, 0, 8, 3, 0), (0xC3, 8, 8, 3, 0)],
    "dagger": [(0xBD, 0, 8, 2, 1), (0xBB, 8, 8, 2, 1)],
    "candle1": [(0x40, 4, 8, 3, 0)],
    "candle2": [(0x50, 4, 8, 3, 0)],
    "smallheart": [(0x9F, 4, 8, 3, 0)],
    # (NES frames $49 the money bag in palette 3/1/2 by its value, $4B, $28,
    # $72, $2C, $51, $52; the score popups $5F, $61, $62)
    "bag100": [(0x60, 0, 8, 3, 0), (0x62, 8, 8, 3, 0)],
    "bag400": [(0x60, 0, 8, 1, 0), (0x62, 8, 8, 1, 0)],
    "bag700": [(0x60, 0, 8, 2, 0), (0x62, 8, 8, 2, 0)],
    "pork": [(0x64, 0, 8, 3, 0), (0x66, 8, 8, 3, 0)],
    "cross_item": [(0x52, 0, 8, 2, 0), (0x54, 8, 8, 2, 0)],
    "rosary": [(0xAD, 0, 8, 2, 0), (0xAF, 8, 8, 2, 0)],
    "potion": [(0x42, 0, 8, 0, 0), (0x44, 8, 8, 0, 0)],
    "shot2": [(0xA5, 0, 8, 2, 0), (0xA7, 8, 8, 2, 0)],
    "shot3": [(0xA9, 0, 8, 3, 0), (0xAB, 8, 8, 3, 0)],
    "pop100": [(0xC9, 0, 8, 2, 0), (0xC5, 8, 8, 2, 0)],
    "pop1000": [(0xC9, 0, 8, 2, 0), (0xC7, 8, 8, 2, 0)],     # (NES frames $63, $AD)
    "pop2000": [(0xCB, 0, 8, 2, 0), (0xC7, 8, 8, 2, 0)],
    # (NES frame $C9: tile $72 four times, palette 0, 1 px below its y)
    "plat": [(0x72, 0, 1, 0, 0), (0x72, 8, 1, 0, 0), (0x72, 16, 1, 0, 0), (0x72, 24, 1, 0, 0)],
# the flying cross (NES frames $27, $28, $29: a 9-frame spin, 3 frames
    # each; facing left shows $28 and $29 the other way round)
    "cross1": [(0x4A, 0, 0, 2, 0), (0x4A, 8, 0, 2, 1)],
    "cross2": [(0x52, 0, 0, 2, 0), (0x54, 8, 0, 2, 0)],
    "cross3": [(0x54, 0, 0, 2, 1), (0x52, 8, 0, 2, 1)],
    "pop400": [(0xCD, 0, 8, 2, 0), (0xC5, 8, 8, 2, 0)],
    "pop700": [(0xCF, 0, 8, 2, 0), (0xC5, 8, 8, 2, 0)],
    # zombie: 16x32 like Simon, palette 1; art faces left, flipped for right
    "zombie_l1": [(0x80, 0, 0, 1, 0), (0x82, 8, 0, 1, 0), (0x88, 0, 16, 1, 0), (0x8A, 8, 16, 1, 0)],
    "zombie_l2": [(0x80, 0, 0, 1, 0), (0x82, 8, 0, 1, 0), (0x84, 0, 16, 1, 0), (0x86, 8, 16, 1, 0)],
    "zombie_r1": [(0x82, 0, 0, 1, 1), (0x80, 8, 0, 1, 1), (0x8A, 0, 16, 1, 1), (0x88, 8, 16, 1, 1)],
    "zombie_r2": [(0x82, 0, 0, 1, 1), (0x80, 8, 0, 1, 1), (0x86, 0, 16, 1, 1), (0x84, 8, 16, 1, 1)],
}

# bat: 16x16, palette 3, art faces left (recorded in stage 2); wings 1 2 3 2
for _n, _t in (("bat1", 0x90), ("bat2", 0x94), ("bat3", 0x98)):
    FRAME_SPRITES[_n + "_l"] = [(_t, 0, 0, 3, 0), (_t + 2, 8, 0, 3, 0)]
    FRAME_SPRITES[_n + "_r"] = [(_t + 2, 0, 0, 3, 1), (_t, 8, 0, 3, 1)]

# fishman: 16x32, palette 3, art faces left (recorded in the stage 2
# waterway); legs (bottom tiles) alternate; shooting pose; fireball 8x16
for _n, (_top, _bot) in (("fish_walk1", (0xA0, 0xA4)), ("fish_walk2", (0xA0, 0xA8)),
                         ("fish_shoot", (0xAC, 0x8C))):
    FRAME_SPRITES[_n + "_l"] = [(_top, 0, 0, 3, 0), (_top + 2, 8, 0, 3, 0),
                                (_bot, 0, 16, 3, 0), (_bot + 2, 8, 16, 3, 0)]
    FRAME_SPRITES[_n + "_r"] = [(_top + 2, 0, 0, 3, 1), (_top, 8, 0, 3, 1),
                                (_bot + 2, 0, 16, 3, 1), (_bot, 8, 16, 3, 1)]
FRAME_SPRITES["fireball"] = [(0x68, 4, 0, 3, 0)]

# stage 3 boss (giant bat): 48x32 box, symmetric, palette 3 (recorded in
# stage 3); wings open (48 px wide) and up (32 px); the orb it leaves
_BOSS_OPEN = [0xD0, 0xD2, 0xD4]
FRAME_SPRITES["boss_open"] = (
    [(t, 8 * i, 0, 3, 0) for i, t in enumerate(_BOSS_OPEN)]
    + [(t, 40 - 8 * i, 0, 3, 1) for i, t in enumerate(_BOSS_OPEN)]
    + [(0xD6, 16, 16, 3, 0), (0xD6, 24, 16, 3, 1)])
FRAME_SPRITES["boss_up"] = [(0xD8, 8, 0, 3, 0), (0xDA, 16, 0, 3, 0),
                            (0xDA, 24, 0, 3, 1), (0xD8, 32, 0, 3, 1),
                            (0xDC, 16, 16, 3, 0), (0xDC, 24, 16, 3, 1)]
# asleep, it is a small bat hanging under the ceiling (recorded: tile DE and its
# mirror, 16x16, at the top middle of the box)
FRAME_SPRITES["boss_sleep"] = [(0xDE, 16, 0, 3, 0), (0xDE, 24, 0, 3, 1)]
FRAME_SPRITES["orb"] = [(0x5C, 0, 0, 3, 0), (0x5C, 8, 0, 3, 1)]

# the thrown dagger (recorded): 16x16, palette 2, flipped both ways flying
# right (flip: 1 = horizontal, 2 = vertical); flying left, horizontal flip only
FRAME_SPRITES["dagger_fly_r"] = [(0xBD, 0, 0, 2, 3), (0xBB, 8, 0, 2, 3)]
FRAME_SPRITES["dagger_fly_l"] = [(0xBB, 0, 0, 2, 2), (0xBD, 8, 0, 2, 2)]

# the axe (recorded): 16x16, palette 1, turning: the same two tiles flipped
# four ways, 4 frames each; also its pickup
FRAME_SPRITES["axe1"] = [(0xB7, 0, 0, 1, 0), (0xB9, 8, 0, 1, 0)]
FRAME_SPRITES["axe2"] = [(0xB9, 0, 0, 1, 1), (0xB7, 8, 0, 1, 1)]
FRAME_SPRITES["axe3"] = [(0xB9, 0, 0, 1, 3), (0xB7, 8, 0, 1, 3)]
FRAME_SPRITES["axe4"] = [(0xB7, 0, 0, 1, 2), (0xB9, 8, 0, 1, 2)]
FRAME_SPRITES["axe_item"] = FRAME_SPRITES["axe1"]
# the hidden treasures, drawn from their object's y (TREASURE_TILES)
FRAME_SPRITES.update({f"tr{_t}_{_p}": [(_a, 0, 0, _p, 0), (_b, 8, 0, _p, 0)]
                      for _t, (_a, _b) in enumerate(TREASURE_TILES) for _p in range(4)})
# holy water (recorded): the bottle (palette 2, also its pickup) and the fire
# it leaves on the floor (palette 3)
FRAME_SPRITES["bottle"] = [(0x76, 4, 0, 2, 0)]
# the fire (recorded on the hall's floor): 91, 93, 95, then wide 97, 99 (both
# halves, mirrored), 8 frames each, round again, 77 frames in all. Drawn 8 px
# down like the bursts, so that flames 2 and 3 share the bursts' patterns
FRAME_SPRITES["flame1"] = [(0x91, 4, 8, 3, 0)]
FRAME_SPRITES["flame2"] = [(0x93, 4, 8, 3, 0)]
FRAME_SPRITES["flame3"] = [(0x95, 4, 8, 3, 0)]
FRAME_SPRITES["flame4"] = [(0x97, 0, 8, 3, 0), (0x97, 8, 8, 3, 1)]
FRAME_SPRITES["flame5"] = [(0x99, 0, 8, 3, 0), (0x99, 8, 8, 3, 1)]
# pickups shown like the HUD's icons (recorded): holy water, the stopwatch
FRAME_SPRITES["holy_item"] = [(0xA1, 0, 0, 2, 0), (0xA3, 8, 0, 2, 0)]
FRAME_SPRITES["watch_item"] = [(0x89, 0, 0, 2, 0), (0x8B, 8, 0, 2, 0)]

# block 2 (recorded in stages 4-5, sprite palette as block 1's)
# Medusa head: 16x16, palette 2, art faces left, two frames
FRAME_SPRITES["mhead1_l"] = [(0xE8, 0, 0, 2, 0), (0xEA, 8, 0, 2, 0)]
FRAME_SPRITES["mhead2_l"] = [(0xEC, 0, 0, 2, 0), (0xEE, 8, 0, 2, 0)]
FRAME_SPRITES["mhead1_r"] = [(0xEA, 0, 0, 2, 1), (0xE8, 8, 0, 2, 1)]
FRAME_SPRITES["mhead2_r"] = [(0xEE, 0, 0, 2, 1), (0xEC, 8, 0, 2, 1)]
# the hanging bat: tile 9C and its mirror while it hangs, then the bat's wings
# (as the stage 2 bat) in palette 1
FRAME_SPRITES["hbat_hang"] = [(0x9C, 0, 0, 1, 0), (0x9C, 8, 0, 1, 1)]
for _n, _t in (("hbat1", 0x90), ("hbat2", 0x94), ("hbat3", 0x98)):
    FRAME_SPRITES[_n + "_l"] = [(_t, 0, 0, 1, 0), (_t + 2, 8, 0, 1, 0)]
    FRAME_SPRITES[_n + "_r"] = [(_t + 2, 0, 0, 1, 1), (_t, 8, 0, 1, 1)]
# Medusa (recorded in stage 6): 32x32, symmetric, two pictures (palette 1 and
# palette 2), drawn 8 px into a 48-px box like the stage 3 boss's; her snakes
# 16x16, palette 2, art facing left
FRAME_SPRITES["medusa1"] = ([(t, 8 + 8 * i, dy, 1, 0) for dy, ts in ((0, (0xD0, 0xD2)), (16, (0xD4, 0xD6)))
                             for i, t in enumerate(ts)]
                            + [(t, 32 - 8 * i, dy, 1, 1) for dy, ts in ((0, (0xD0, 0xD2)), (16, (0xD4, 0xD6)))
                               for i, t in enumerate(ts)])
FRAME_SPRITES["medusa2"] = ([(t, 8 + 8 * i, dy, 2, 0) for dy, ts in ((0, (0xD8, 0xDA)), (16, (0xDC, 0xDE)))
                             for i, t in enumerate(ts)]
                            + [(t, 32 - 8 * i, dy, 2, 1) for dy, ts in ((0, (0xD8, 0xDA)), (16, (0xDC, 0xDE)))
                               for i, t in enumerate(ts)])
# (the NES's frame $75: tiles F2 F0, in that order; tools/nes_frames.py)
FRAME_SPRITES["snake_l"] = [(0xF2, 0, 0, 2, 0), (0xF0, 8, 0, 2, 0)]
FRAME_SPRITES["snake_r"] = [(0xF0, 0, 0, 2, 1), (0xF2, 8, 0, 2, 1)]
# block 3 (recorded in stages 7-9, CHR sets 3 and 5): fleaman 16x16 palette 3,
# ghost 16x16 palette 1, the skeleton's bone 8x16 palette 1, the bone pillar
# (two skulls, 16x32, palette 1), the raven 16x16 palette 3 (perched, then three
# wing pictures); art facing left. The skeleton uses the zombie's frames (block
# 3's graphics have it there), the pillar's fireball the fishman's.
FRAME_SPRITES["flea_l"] = [(0x7C, 0, 0, 3, 0), (0x7E, 8, 0, 3, 0)]
FRAME_SPRITES["flea_r"] = [(0x7E, 0, 0, 3, 1), (0x7C, 8, 0, 3, 1)]
FRAME_SPRITES["ghost_l"] = [(0xB0, 0, 0, 1, 0), (0xB2, 8, 0, 1, 0)]
FRAME_SPRITES["ghost_r"] = [(0xB2, 0, 0, 1, 1), (0xB0, 8, 0, 1, 1)]
FRAME_SPRITES["bone"] = [(0x92, 4, 0, 1, 0)]
FRAME_SPRITES["pillar"] = [(0xE0, 0, 0, 1, 0), (0xE2, 8, 0, 1, 0),
                           (0xE2, 0, 16, 1, 1), (0xE0, 8, 16, 1, 1)]
# (NES frame $9E: the skulls face Simon; flashing before it fires = palette 3)
FRAME_SPRITES["pillar_r"] = [(0xE2, 0, 0, 1, 1), (0xE0, 8, 0, 1, 1),
                             (0xE0, 0, 16, 1, 0), (0xE2, 8, 16, 1, 0)]
FRAME_SPRITES["pillar_fl"] = [(t, x, y, 3, f) for t, x, y, _, f in FRAME_SPRITES["pillar"]]
FRAME_SPRITES["pillar_fr"] = [(t, x, y, 3, f) for t, x, y, _, f in FRAME_SPRITES["pillar_r"]]
FRAME_SPRITES["raven_perch"] = [(0xAC, 0, 0, 3, 0), (0xAE, 8, 0, 3, 0)]
for _n, _t in (("raven1", 0xA0), ("raven2", 0xA4), ("raven3", 0xA8)):
    FRAME_SPRITES[_n + "_l"] = [(_t, 0, 0, 3, 0), (_t + 2, 8, 0, 3, 0)]
    FRAME_SPRITES[_n + "_r"] = [(_t + 2, 0, 0, 3, 1), (_t, 8, 0, 3, 1)]
# the mummies (stage 9 boss): 16x48, palette 1, art facing left (one walking
# picture: two would need 24 more sprite patterns); their bandages 16x16
_MUMMY = [(0xD0, 0xD2), (0xD4, 0xD6), (0xD8, 0xDA)]
FRAME_SPRITES["mummy_l"] = [(t, 8 * i, 16 * r, 1, 0) for r, ts in enumerate(_MUMMY) for i, t in enumerate(ts)]
FRAME_SPRITES["mummy_r"] = [(t, 8 - 8 * i, 16 * r, 1, 1) for r, ts in enumerate(_MUMMY) for i, t in enumerate(ts)]
# winding up a throw it flickers in palette 3 (NES obj_attr $43)
FRAME_SPRITES["mummy_fl"] = [(t, x, y, 3, f) for t, x, y, _, f in FRAME_SPRITES["mummy_l"]]
FRAME_SPRITES["mummy_fr"] = [(t, x, y, 3, f) for t, x, y, _, f in FRAME_SPRITES["mummy_r"]]
FRAME_SPRITES["bandage1"] = [(0xF4, 0, 0, 1, 0), (0xF6, 8, 0, 1, 0)]
FRAME_SPRITES["bandage2"] = [(0xF8, 0, 0, 1, 0), (0xFA, 8, 0, 1, 0)]

# From the NES's own frame table (tools/nes_frames.py runs its sprite builder):
# 16x32 frames of two 16x16 rows, art facing left (mirrored facing right).
def _tall(rows):
    """rows: (dy, left tile, right tile), palette 1 -> facing left, right"""
    left = [s for dy, a, b in rows for s in ((a, 0, dy, 1, 0), (b, 8, dy, 1, 0))]
    right = [s for dy, a, b in rows for s in ((b, 0, dy, 1, 1), (a, 8, dy, 1, 1))]
    return left, right
# spear knight: NES frames $9A-$9D (legs 84, 88, 8C, 88; the body 1 px lower
# with the first and third), 17 frames each
for _n, _rows in (("knight1", ((1, 0x80, 0x82), (16, 0x84, 0x86))),
                  ("knight2", ((0, 0x80, 0x82), (16, 0x88, 0x8A))),
                  ("knight3", ((1, 0x80, 0x82), (16, 0x8C, 0x8E)))):
    FRAME_SPRITES[_n + "_l"], FRAME_SPRITES[_n + "_r"] = _tall(_rows)
# skeleton: NES frames $B1, $B2, 17 frames each
for _n, _rows in (("skel1", ((0, 0x80, 0x82), (16, 0x84, 0x86))),
                  ("skel2", ((0, 0x88, 0x8A), (16, 0x8C, 0x8E)))):
    FRAME_SPRITES[_n + "_l"], FRAME_SPRITES[_n + "_r"] = _tall(_rows)
# the mummies' other two walking pictures: NES frames $68, $69 (the walk: $67,
# $68, $69, $68, 17 frames each)
for _n, _ts in (("mummy2", [(0xDC, 0xDE), (0xC0, 0xC2), (0xC4, 0xC6)]),
                ("mummy3", [(0xC8, 0xCA), (0xCC, 0xCE), (0xF0, 0xF2)])):
    FRAME_SPRITES[_n + "_l"] = [(t, 8 * i, 16 * r, 1, 0) for r, ts in enumerate(_ts) for i, t in enumerate(ts)]
    FRAME_SPRITES[_n + "_r"] = [(t, 8 - 8 * i, 16 * r, 1, 1) for r, ts in enumerate(_ts) for i, t in enumerate(ts)]

# block 4 (from the NES's frame table, tools/nes_frames.py: (tile, dx, dy,
# palette, flip) from the object's middle; _box() puts them in its box,
# _mirror() turns art facing left to the right)
def _box(sprites, ox, oy):
    return [(t, dx + ox, dy + oy, p, f) for t, dx, dy, p, f in sprites]
def _mirror(sprites, w):
    return [(t, w - 8 - dx, dy, p, f ^ 1) for t, dx, dy, p, f in sprites]
# the eagle ($3A, $3B: 32x32, palette 1); the fleaman's other picture ($82)
for _n, _ts in (("eagle1", 0xB0), ("eagle2", 0xC0)):
    _l = _box([(_ts + 2 * i, -16 + 8 * i, -15, 1, 0) for i in range(4)]
              + [(_ts + 8 + 2 * i, -16 + 8 * i, 1, 1, 0) for i in range(4)], 16, 15)
    FRAME_SPRITES[_n + "_l"], FRAME_SPRITES[_n + "_r"] = _l, _mirror(_l, 32)
FRAME_SPRITES["flea2_l"] = _box([(0x78, -8, -7, 3, 0), (0x7A, 0, -7, 3, 0)], 8, 7)
FRAME_SPRITES["flea2_r"] = _mirror(FRAME_SPRITES["flea2_l"], 16)
# the red skeleton ($22, $23: the skeleton's tiles in palette 3; the bone pile
# $BE / the half pile $BA, 16x16 at the bottom of its 16x32 box)
for _n, _ts in (("rskel1", (0x80, 0x82, 0x84, 0x86)), ("rskel2", (0x88, 0x8A, 0x8C, 0x8E))):
    _l = _box([(_ts[0], -8, -15, 3, 0), (_ts[1], 0, -15, 3, 0),
               (_ts[2], -8, 1, 3, 0), (_ts[3], 0, 1, 3, 0)], 8, 15)
    FRAME_SPRITES[_n + "_l"], FRAME_SPRITES[_n + "_r"] = _l, _mirror(_l, 16)
for _n, _a, _b in (("rpile", 0x9E, 0x9C), ("rhalf", 0x9A, 0x98)):
    _l = _box([(_a, -8, 1, 3, 1), (_b, 0, 1, 3, 1)], 8, 15)
    FRAME_SPRITES[_n + "_l"], FRAME_SPRITES[_n + "_r"] = _l, _mirror(_l, 16)
# the bone dragon: the skull ($CD, mouth open $CE) and a vertebra ($CF, 8x16)
FRAME_SPRITES["dhead"] = _box([(0xD0, -8, -7, 1, 0), (0xD2, 0, -7, 1, 0)], 8, 7)
FRAME_SPRITES["dhead2"] = _box([(0xD4, -8, -7, 1, 0), (0xD6, 0, -7, 1, 0)], 8, 7)
FRAME_SPRITES["vert"] = _box([(0xD8, -4, -7, 1, 0)], 8, 7)
# Frankenstein's monster ($8F, $90, $91: 16x48, palette 1; the mummy's shape)
for _n, _ts in (("frank1", ((0xF2, 0xF4), (0xF6, 0xF8), (0xFA, 0xE4))),
                ("frank2", ((0xE6, 0xE8), (0xEA, 0xEC), (0xEE, 0xF0))),
                ("frank3", ((0xDA, 0xDC), (0xDE, 0xE0), (0xE2, 0xE4)))):
    _l = [(t, 8 * i, 16 * r, 1, 0) for r, ts in enumerate(_ts) for i, t in enumerate(ts)]
    FRAME_SPRITES[_n + "_l"], FRAME_SPRITES[_n + "_r"] = _l, _mirror(_l, 16)

# the axe knight ($85, $86: 24x32, palette 1, art facing left; 4 px outside
# its 16-wide box each side) and the giant bat ($A0, $A1: 48x32, palette 3,
# symmetrical: one set for both facings; its 16x16 box's top = NES y - 57)
for _n, _legs in (("aknight1", (0xA6, 0xA8, 0xAA)), ("aknight2", (0xAC, 0xAE, 0x90))):
    _l = _box([(t, -12 + 8 * i, -15, 1, 0) for i, t in enumerate((0xA0, 0xA2, 0xA4))]
              + [(t, -12 + 8 * i, 1, 1, 0) for i, t in enumerate(_legs)], 8, 15)
    FRAME_SPRITES[_n + "_l"], FRAME_SPRITES[_n + "_r"] = _l, _mirror(_l, 16)
FRAME_SPRITES["gbat1"] = _box([(0xD0, -24, -7, 3, 0), (0xD2, -16, -7, 3, 0), (0xD4, -8, -7, 3, 0),
                               (0xD4, 0, -7, 3, 1), (0xD2, 8, -7, 3, 1), (0xD0, 16, -7, 3, 1),
                               (0xD6, -8, 9, 3, 0), (0xD6, 0, 9, 3, 1)], 8, 7)
FRAME_SPRITES["gbat2"] = _box([(0xD8, -16, -7, 3, 0), (0xDA, -8, -7, 3, 0), (0xDA, 0, -7, 3, 1),
                               (0xD8, 8, -7, 3, 1), (0xDC, -8, 9, 3, 0), (0xDC, 0, 9, 3, 1)], 8, 7)

# Death ($C2: 40x48, palette 1, art facing left; from (middle - 8, middle - 24))
# and his sickles ($C5-$C8: 16x16, palette 3; flips 1 = h, 2 = v, 3 = both)
FRAME_SPRITES["death_l"] = [(0xD0, -4, 0, 1, 0), (0xD2, 4, 0, 1, 0), (0xD4, 12, 0, 1, 0),
                            (0xD6, 20, 0, 1, 0), (0xD8, -4, 16, 1, 0), (0xDA, 4, 16, 1, 0),
                            (0xDC, 12, 16, 1, 0), (0xDE, -12, 32, 1, 0), (0xF0, -4, 32, 1, 0),
                            (0xF2, 4, 32, 1, 0), (0xF4, 12, 32, 1, 0)]
FRAME_SPRITES["death_r"] = _mirror(FRAME_SPRITES["death_l"], 16)
for _i, (_a, _b, _fl, _fr) in enumerate(((0xF8, 0xF6, 1, 0), (0xFC, 0xFA, 1, 0),
                                         (0xF6, 0xF8, 2, 3), (0xFA, 0xFC, 2, 3))):
    FRAME_SPRITES[f"sickle{_i + 1}_l"] = [(_a, 0, 0, 3, _fl), (_b, 8, 0, 3, _fl)]
    FRAME_SPRITES[f"sickle{_i + 1}_r"] = [(_b, 0, 0, 3, _fr), (_a, 8, 0, 3, _fr)]

# Dracula (stage 18; NES frames by tools/nes_frames.py, facing left, from
# (middle - 8, middle - 23): the first form $D0, $D1, the monster $D3, $D4,
# $24, $D5, $6D, $7A, $7B (CHR sets 3 and 9)
DRACULA_FRAMES = {
    "drac_stand": [(224, -8, 0, 3, 0), (226, 0, 0, 3, 0), (228, 8, 0, 3, 0), (230, -8, 16, 3, 0), (230, 0, 16, 3, 0), (228, 8, 16, 3, 0), (232, -8, 32, 3, 0), (232, 0, 32, 3, 0), (234, 8, 32, 3, 0)],
    "drac_cape": [(224, -8, 0, 3, 0), (236, 0, 0, 3, 0), (238, 8, 0, 3, 0), (240, 16, 0, 3, 0), (230, -8, 16, 3, 0), (242, 0, 16, 3, 0), (244, 8, 16, 3, 0), (246, 16, 16, 3, 0), (230, -8, 32, 3, 0), (248, 0, 32, 3, 0), (244, 8, 32, 3, 0), (250, 16, 32, 3, 0)],
    "mon_stand1": [(128, -16, -16, 2, 0), (130, -8, -16, 2, 0), (132, 0, -16, 2, 0), (134, 8, -16, 2, 0), (136, 16, -16, 2, 0), (138, 24, -16, 2, 0), (140, -16, 0, 2, 0), (142, -8, 0, 2, 0), (144, 0, 0, 2, 0), (146, 8, 0, 2, 0), (148, 16, 0, 2, 0), (150, 24, 0, 2, 0), (180, -16, 16, 2, 0), (182, -8, 16, 2, 0), (188, 8, 16, 2, 0), (190, 16, 16, 2, 0), (184, -16, 32, 2, 0), (186, -8, 32, 2, 0), (192, 16, 32, 2, 0), (194, 24, 32, 2, 0)],
    "mon_stand2": [(128, -16, -16, 2, 0), (164, -8, -16, 2, 0), (166, 0, -16, 2, 0), (134, 8, -16, 2, 0), (136, 16, -16, 2, 0), (138, 24, -16, 2, 0), (140, -16, 0, 2, 0), (142, -8, 0, 2, 0), (144, 0, 0, 2, 0), (146, 8, 0, 2, 0), (148, 16, 0, 2, 0), (150, 24, 0, 2, 0), (180, -16, 16, 2, 0), (182, -8, 16, 2, 0), (188, 8, 16, 2, 0), (190, 16, 16, 2, 0), (184, -16, 32, 2, 0), (186, -8, 32, 2, 0), (192, 16, 32, 2, 0), (194, 24, 32, 2, 0)],
    "mon_crouch": [(128, -16, -16, 2, 0), (130, -8, -16, 2, 0), (132, 0, -16, 2, 0), (134, 8, -16, 2, 0), (136, 16, -16, 2, 0), (138, 24, -16, 2, 0), (140, -16, 0, 2, 0), (142, -8, 0, 2, 0), (144, 0, 0, 2, 0), (146, 8, 0, 2, 0), (148, 16, 0, 2, 0), (150, 24, 0, 2, 0), (176, -16, 16, 2, 0), (178, -8, 16, 2, 0), (180, 0, 16, 2, 0), (182, 8, 16, 2, 0), (184, 0, 32, 2, 0), (186, 8, 32, 2, 0)],
    "mon_jump": [(152, -16, -32, 2, 0), (154, -8, -32, 2, 0), (156, 8, -32, 2, 0), (158, 16, -32, 2, 0), (160, 24, -32, 2, 0), (162, -16, -16, 2, 0), (164, -8, -16, 2, 0), (166, 0, -16, 2, 0), (168, 8, -16, 2, 0), (172, 16, -16, 2, 0), (150, 24, -16, 2, 0), (142, -8, 0, 2, 0), (144, 0, 0, 2, 0), (170, 8, 0, 2, 0), (172, 16, 0, 2, 0), (174, 24, 0, 2, 0), (176, -16, 16, 2, 0), (178, -8, 16, 2, 0), (180, 0, 16, 2, 0), (182, 8, 16, 2, 0), (184, 0, 32, 2, 0), (186, 8, 32, 2, 0)],
    "mon_high": [(152, -16, -32, 2, 0), (154, -8, -32, 2, 0), (156, 8, -32, 2, 0), (158, 16, -32, 2, 0), (160, 24, -32, 2, 0), (162, -16, -16, 2, 0), (164, -8, -16, 2, 0), (166, 0, -16, 2, 0), (168, 8, -16, 2, 0), (172, 16, -16, 2, 0), (150, 24, -16, 2, 0), (142, -8, 0, 2, 0), (144, 0, 0, 2, 0), (170, 8, 0, 2, 0), (172, 16, 0, 2, 0), (174, 24, 0, 2, 0), (176, -16, 16, 2, 0), (178, -8, 16, 2, 0), (178, 8, 16, 2, 1), (176, 16, 16, 2, 1)],
    "mon_land": [(128, -16, -16, 2, 0), (130, -8, -16, 2, 0), (132, 0, -16, 2, 0), (134, 8, -16, 2, 0), (136, 16, -16, 2, 0), (138, 24, -16, 2, 0), (140, -16, 0, 2, 0), (142, -8, 0, 2, 0), (144, 0, 0, 2, 0), (146, 8, 0, 2, 0), (148, 16, 0, 2, 0), (150, 24, 0, 2, 0), (176, -16, 16, 2, 0), (178, -8, 16, 2, 0), (178, 8, 16, 2, 1), (176, 16, 16, 2, 1)],
    "mon_fire": [(152, -16, -32, 2, 0), (154, -8, -32, 2, 0), (156, 8, -32, 2, 0), (158, 16, -32, 2, 0), (160, 24, -32, 2, 0), (162, -16, -16, 2, 0), (130, -8, -16, 2, 0), (132, 0, -16, 2, 0), (168, 8, -16, 2, 0), (172, 16, -16, 2, 0), (150, 24, -16, 2, 0), (142, -8, 0, 2, 0), (144, 0, 0, 2, 0), (170, 8, 0, 2, 0), (172, 16, 0, 2, 0), (174, 24, 0, 2, 0), (180, -16, 16, 2, 0), (182, -8, 16, 2, 0), (188, 8, 16, 2, 0), (190, 16, 16, 2, 0), (184, -16, 32, 2, 0), (186, -8, 32, 2, 0), (192, 16, 32, 2, 0), (194, 24, 32, 2, 0)],
}
for _n, _sp in DRACULA_FRAMES.items():
    FRAME_SPRITES[_n + "_l"], FRAME_SPRITES[_n + "_r"] = _sp, _mirror(_sp, 16)
# his head (a sprite of its own on the NES: tile $FC at (x - 10, y - 34)
# facing left, (x + 2, y - 34) flipped) and the first form's debris ($57)
FRAME_SPRITES["drac_head_l"] = [(0xFC, -2, -11, 1, 0)]
FRAME_SPRITES["drac_head_r"] = [(0xFC, 10, -11, 1, 1)]
FRAME_SPRITES["debris"] = [(0x78, 0, 0, 2, 0), (0x7A, 8, 0, 2, 0)]

ENEMY_ZOMBIE = 0x01             # spawner types in the enemy group records
ENEMY_BAT = 0x02
ENEMY_FISH = 0x03
ENEMY_MEDUSA = 0x06             # Medusa heads (type $05 spawns them only in the
                                # second quest: $2B, bank 6 $8431)
ENEMY_EAGLE = 0x12              # block 4: an eagle carrying a fleaman (object $12)
SPAWNER_TYPES = (ENEMY_ZOMBIE, ENEMY_BAT, ENEMY_FISH, ENEMY_MEDUSA, ENEMY_EAGLE)


# Breakable walls (NES 6:$A825): a pointer per stage at $FC78 to 2-byte
# records in bank 6, 0 = end. b0: y = (b0 & $F0) + 8, section = bit 3, item =
# bits 0-2; b1: x = (b1 & 7) * 256 + (b1 & $F0) + 8, bit 3 = second quest only
# (on the first quest such a record ends the list). The wall is the 16x16
# block around (x, y). Its item ($AA4F), the first time it breaks:
WALL_TABLE = 0xFC78
WALL_ITEMS = {1: ITEM_HEART, 2: ITEM_PORK, 3: ITEM_BAG | 0x10, 4: ITEM_SHOT,
              6: ITEM_POTION, 7: ITEM_POTION}          # (5: an unused code; 0: none)


def walls(rom, stage, section):
    """-> list of (NES x, NES y of the block's top left, item code) of the
    first quest's breakable walls in a stage section"""
    p = rom.rd16(7, WALL_TABLE + 2 * stage)
    out = []
    while True:
        b0 = rom.rd(6, p)
        if b0 == 0:
            break
        b1 = rom.rd(6, p + 1)
        p += 2
        if b1 & 8:
            break
        if (b0 >> 3) & 1 != section:
            continue
        out.append(((b1 & 7) * 256 + (b1 & 0xF0), b0 & 0xF0, WALL_ITEMS.get(b0 & 7, ITEM_NONE)))
    return out


# Hidden treasures (NES 6:$A63A): a pointer per stage at $FC3F to 4-byte
# records in bank 6, $FF = end. b0: y = b0 & $F0, section = bit 0, trigger =
# bits 1-2 (0 stand still 128 frames, 1 hold DOWN, 2 push against a wall 128
# frames, 3 just be there), bit 3 = second quest only; b1: x = (b1 & 7) * 256
# + (b1 & $F8); b2: the treasure's offset, dy = signed((b2 & $F0) + 8), dx =
# signed(low nibble * 16); b3: type (0 bag 1000, 1 1-up, 2 / 3 2000, 4 4000).
# The spot: Simon's feet line within 22 px of y, his middle within 14 of x.
TREASURE_TABLE = 0xFC3F


def treasures(rom, stage, section):
    """-> list of (spot x, spot y, trigger, treasure x, treasure y, type), NES
    coordinates (the treasure's: its middle), first quest"""
    def signed(v):
        return v - 256 if v & 0x80 else v
    p = rom.rd16(7, TREASURE_TABLE + 2 * stage)
    out = []
    while rom.rd(6, p) != 0xFF:
        b0, b1, b2, b3 = (rom.rd(6, p + k) for k in range(4))
        p += 4
        if b0 & 8 or b0 & 1 != section:
            continue
        x, y = (b1 & 7) * 256 + (b1 & 0xF8), b0 & 0xF0
        dy, dx = signed(((b2 & 0xF0) + 8) & 0xFF), signed((b2 & 0x0F) * 16)
        out.append((x, y, (b0 >> 1) & 3, x + dx, y + dy, b3))
    return out


def write_treasures(path, records):
    """count, then per spot: x (2), y, trigger, treasure x (2), y, type"""
    data = bytearray([len(records)])
    for sx, sy, trig, tx, ty, kind in records:
        data += bytes([sx & 0xFF, sx >> 8, sy, trig, tx & 0xFF, tx >> 8, ty & 0xFF, kind])
    with open(path, "wb") as f:
        f.write(data)


# Moving platforms (NES $D052, bank 7): 8-byte records by stage: velocity
# V (8.8), offset P from the centre (8.8), centre world x C, y | section bit,
# shift k. Stage 5's pair is loaded by the NES only on a restart in section 1,
# which never happens (its restarts are in section 0); the port creates it
# when the area loads, so its gaps can be crossed.
PLATFORM_RECORDS = {4: (0xD0D6, 1), 5: (0xD0DE, 2), 10: (0xD0EE, 4)}


def platforms(rom, stage, section):
    """-> list of (V, P, C, y, n): the stage section's platforms (V, P as
    16-bit 8.8 values; y: the feet line of one standing on it, NES screen
    y; n = k + 1)"""
    addr, count = PLATFORM_RECORDS.get(stage, (0, 0))
    out = []
    for i in range(count):
        b = [rom.fixed(addr + 8 * i + k) for k in range(8)]
        if b[6] & 1 != section:
            continue
        out.append((b[0] | b[1] << 8, b[2] | b[3] << 8, b[4] | b[5] << 8, b[6] & 0xF8, b[7] + 1))
    return out


def write_platforms(path, plats, x_off):
    """count, then per platform: P (2), V (2), C (2: the port's x of its
    middle), n, y (the playfield y of its top: NES y - 48)"""
    data = bytearray([len(plats)])
    for v, p, c, y, n in plats:
        c += x_off
        data += bytes([p & 0xFF, p >> 8, v & 0xFF, v >> 8, c & 0xFF, c >> 8, n, y - 48])
    with open(path, "wb") as f:
        f.write(data)


def write_walls(path, wall_list):
    """count, then per wall: tile column (2 bytes), tile row, item code, and
    the tiles it shows broken in its top and its bottom row"""
    data = bytearray([len(wall_list)])
    for col, row, item, top, bottom in wall_list:
        data += bytes([col & 0xFF, col >> 8, row, item, top, bottom])
    with open(path, "wb") as f:
        f.write(data)


def candles(rom, stage, section, level_px):
    """-> list of (box x, box y, item id, kind) for the area's candles.
    Box: x = centre - 8; y = NES y - 64 (brazier box top / candle box top - 8)."""
    def w7(a):
        return rom.fixed(a) | rom.fixed(a + 1) << 8
    table = w7(w7(STAGE_TABLE + 2 * stage) + 2 * section)
    out = []
    for chunk in range(level_px // 64 + 2):
        group = rom.fixed(table + 2 * chunk + 1)
        p = w7(CANDLE_GROUPS[group >> 7] + ((group << 1) & 0xFF))
        b = rom.fixed(p)
        if b == 0:
            continue
        code, k = 0, 0
        if b == 0xFF:
            code, k = rom.fixed(p + 1), 2
        kind = KIND_CANDLE
        if rom.fixed(p + k) == 0xFE:
            kind, k = KIND_BRAZIER, k + 1
        x, y = rom.fixed(p + k), rom.fixed(p + k + 1)
        wx = (chunk - 1) * 64 + x
        if not 8 <= wx < level_px - 8:
            continue
        out.append((wx - 8, y - 64, code, kind))     # (the NES's code as it is)

    # black panthers are single placed enemies: spawned like candles
    for chunk in range(level_px // 64 + 2):
        group = rom.fixed(table + 2 * chunk)
        if group == 0:
            continue
        p = w7(CANDLE_GROUPS[group >> 7] + ((group << 1) & 0xFF))
        kind = rom.fixed(p)
        if kind == ENEMY_BOSS:
            # 48x32 box: left = centre - 24, top = NES centre - 8 - 48
            cx, cy = (chunk - 1) * 64 + rom.fixed(p + 1) - 1, rom.fixed(p + 2)
            out.append((cx - 24, cy - 56, ITEM_NONE, KIND_BOSS))
            continue
        block3 = {ENEMY_FLEA: KIND_FLEA, ENEMY_SKEL: KIND_SKEL, ENEMY_PILLAR: KIND_PILLAR,
                  ENEMY_RAVEN: KIND_RAVEN}
        if stage != 6 and kind & 0x7F == ENEMY_GHOST:
            block3[kind] = KIND_GHOST
        if kind in block3:
            # 16x32 (skeleton, pillar): box top = NES y - 64, as the knight;
            # 16x16 (fleaman, raven, ghost): its sprite top = NES y - 7: - 57
            k = block3[kind]
            cx, cy = (chunk - 1) * 64 + rom.fixed(p + 1), rom.fixed(p + 2)
            if 8 <= cx < level_px - 8:
                tall = k in (KIND_SKEL, KIND_PILLAR)
                # (a ghost: "item" 1 = record $8D, out at the right edge)
                item = (1 if kind & 0x80 else 0) if k == KIND_GHOST else ITEM_NONE
                out.append((cx - 8, cy - (64 if tall else 57), item, k))
            continue
        if kind in (ENEMY_RSKEL, ENEMY_DRAGON):
            # red skeleton: 16x32 box (top = NES y - 64); the dragon: its root
            # vertebra's 16x16 box (middle = the record)
            cx, cy = (chunk - 1) * 64 + rom.fixed(p + 1), rom.fixed(p + 2)
            if 8 <= cx < level_px - 8:
                if kind == ENEMY_RSKEL:
                    out.append((cx - 8, cy - 64, ITEM_NONE, KIND_RSKEL))
                else:
                    out.append((cx - 8, cy - 56, ITEM_NONE, KIND_DRAGON))
            continue
        if kind == ENEMY_DRACULA:
            # (his y is set by the engine)
            cx = (chunk - 1) * 64 + rom.fixed(p + 1)
            out.append((cx - 8, 0, ITEM_NONE, KIND_DRACULA))
            continue
        if kind == ENEMY_DEATH:
            # (his y is set by the engine: he appears at NES y 48)
            cx = (chunk - 1) * 64 + rom.fixed(p + 1)
            out.append((cx - 8, 0, ITEM_NONE, KIND_DEATH))
            continue
        if kind in (ENEMY_AKNIGHT, ENEMY_GBAT):
            # the knight: 16x32 box (top = NES y - 64); the bat: 16x16 (- 57)
            cx, cy = (chunk - 1) * 64 + rom.fixed(p + 1), rom.fixed(p + 2)
            if 8 <= cx < level_px - 8:
                if kind == ENEMY_AKNIGHT:
                    out.append((cx - 8, cy - 64, ITEM_NONE, KIND_AKNIGHT))
                else:
                    out.append((cx - 8, cy - 57, ITEM_NONE, KIND_GBAT))
            continue
        if kind == ENEMY_FRANK:
            # 16x48 as the mummy: sprite top = NES y - 23 (the engine's: - 73)
            cx, cy = (chunk - 1) * 64 + rom.fixed(p + 1), rom.fixed(p + 2)
            out.append((cx - 8, cy - 73, ITEM_NONE, KIND_FRANK))
            continue
        if kind == ENEMY_MUMMY:
            # 16x48: sprite top = NES y - 23 (as the engine's y: - 73)
            cx, cy = (chunk - 1) * 64 + rom.fixed(p + 1), rom.fixed(p + 2)
            out.append((cx - 8, cy - 73, ITEM_NONE, KIND_MUMMY))
            continue
        if kind == ENEMY_MEDUSA_BOSS:
            # asleep she is the statue in the map; her 48x32 box: sprite top
            # = NES y - 15 (as the engine's y: - 65), centred on the record x
            cx, cy = (chunk - 1) * 64 + rom.fixed(p + 1), rom.fixed(p + 2)
            out.append((cx - 24, cy - 65, ITEM_NONE, KIND_MEDUSA))
            continue
        if kind in (ENEMY_KNIGHT, ENEMY_HBAT):
            # knight: 16x32 box on the floor at record y (feet, as Simon's y);
            # bat: 16x16 box, its centre line at record y
            cx, cy = (chunk - 1) * 64 + rom.fixed(p + 1), rom.fixed(p + 2)
            if 8 <= cx < level_px - 8:
                if kind == ENEMY_KNIGHT:
                    out.append((cx - 8, cy - 64, ITEM_NONE, KIND_KNIGHT))
                else:
                    out.append((cx - 8, cy - 56, ITEM_NONE, KIND_HBAT))
            continue
        if kind != ENEMY_PANTHER:
            continue
        cx, cy = (chunk - 1) * 64 + rom.fixed(p + 1) - 1, rom.fixed(p + 2)
        if 16 <= cx < level_px - 16:
            # 32x16 box: left = centre - 16, top = NES centre - 8 - 48
            out.append((cx - 16, cy - 56, ITEM_NONE, KIND_PANTHER))
    return out


# Hardware limit: 64 sprite patterns, the first 12 streamed for Simon.
MAX_OBJ_PATTERNS = 64 - 12

def item_frames(code, thrown=False):
    """the pictures an item code can end up as (the engine's candle_item: any
    item may become a small heart or the 100 bag; code 0 a whip upgrade or,
    with a thrown sub-weapon held, the double/triple shot)"""
    need = {"smallheart", "bag100", "pop100"}
    kind = code & 15
    if code == ITEM_SHOT:               # (the double / triple shot, else as code 0)
        return need | {"shot2", "shot3"} | item_frames(0, thrown)
    if kind == 0:
        need |= {"whipup"} | ({"shot2", "shot3", "bag700", "pop700"} if thrown else set())
    elif kind == ITEM_BAG:
        need |= {("bag100", "bag400", "bag700")[code >> 4 & 3], ("pop100", "pop400", "pop700")[code >> 4 & 3]}
    else:
        need |= {ITEM_WHIPUP: {"whipup"}, ITEM_HEART: {"heart"}, ITEM_PORK: {"pork"},
                 ITEM_DAGGER: {"dagger"}, ITEM_CROSS: {"cross_item"}, ITEM_ROSARY: {"rosary"},
                 ITEM_HOLYWATER: {"holy_item"}, ITEM_AXE: {"axe_item"}, ITEM_POTION: {"potion"},
                 ITEM_STOPWATCH: {"watch_item"}}.get(kind, set())
    return need

# Frames to fold into another one when an area is over the pattern budget,
# least visible loss first.
FOLDS = [  # (least visible first: flickers and extra spin steps; the
           # enemies' own poses last, the ones that show most at the end)
         ("candle2", "candle1"), ("burst4", "burst3"), ("burst2", "burst1"),
         ("flame5", "flame4"),          # (the fire's two wide flames look alike)
         ("axe3", "axe1"), ("axe4", "axe2"),
         ("flame3", "flame1"), ("flame2", "flame1"), ("flame4", "flame1"), ("axe2", "axe1"),
         ("panther_sit_r", "panther_sit_l"),
         ("bag400", "bag100"), ("bag700", "bag100"), ("shot3", "shot2"),   # (colours)
         ("sickle1_r", "sickle1_l"), ("sickle2_r", "sickle2_l"),    # (one spin way)
         ("sickle3_r", "sickle3_l"), ("sickle4_r", "sickle4_l"),
         ("sickle3_l", "sickle1_l"), ("sickle4_l", "sickle2_l"),
         ("sickle3_r", "sickle1_l"), ("sickle4_r", "sickle2_l"),
         ("gbat2", "gbat1"), ("bandage2", "bandage1"),
         ("mhead2_l", "mhead1_l"), ("mhead2_r", "mhead1_r"),
         # (the ravens in one colour, nearly all black anyway, before any of
         # their wing pictures goes: with one they glide, which looked broken)
         ("raven1_l", "mono"), ("raven2_l", "mono"), ("raven3_l", "mono"),
         ("raven1_r", "mono"), ("raven2_r", "mono"), ("raven3_r", "mono"),
         ("rhalf_l", "rpile_l"), ("rhalf_r", "rpile_r"),
         ("flea2_l", "flea_l"), ("flea2_r", "flea_r"),
         ("eagle2_l", "eagle1_l"), ("eagle2_r", "eagle1_r"),
         ("fish_walk2_l", "fish_walk1_l"), ("fish_walk2_r", "fish_walk1_r"),
         ("panther_run3_l", "panther_run1_l"), ("panther_run3_r", "panther_run1_r"),
         ("pop700", "pop400"), ("pop400", "pop100"), ("pop700", "pop100"),
         # (pickups drawn in one colour, one pattern instead of two: only
         # after the enemies' extra animation frames, as they show it most)
         ("watch_item", "mono"), ("rosary", "mono"), ("potion", "mono"), ("shot2", "mono"),
         ("holy_item", "mono"), ("axe_item", "mono"), ("cross_item", "mono"), ("pork", "mono"),
         ("dagger", "mono"), ("bag100", "mono"), ("whipup", "mono"), ("heart", "mono"),
         # (stage 3's zombies share their patterns with the bat boss: they
         # keep both walking frames as long as anything else can give way)
         ("panther_run2_l", "panther_run1_l"), ("panther_run2_r", "panther_run1_r"),
         ("zombie_l2", "zombie_l1"), ("zombie_r2", "zombie_r1"),
         ("aknight2_l", "aknight1_l"), ("aknight2_r", "aknight1_r"),
         ("frank3_l", "frank1_l"), ("frank3_r", "frank1_r"),
         ("rskel2_l", "rskel1_l"), ("rskel2_r", "rskel1_r"),
         ("skel2_l", "skel1_l"), ("skel2_r", "skel1_r"),
         ("pillar_fl", "pillar"), ("pillar_fr", "pillar_r"),
         ("knight3_l", "knight1_l"), ("knight3_r", "knight1_r"),
         ("mummy_fl", "mummy_l"), ("mummy_fr", "mummy_r"),
         ("mummy3_l", "mummy_l"), ("mummy3_r", "mummy_r"),
         ("mummy2_l", "mummy_l"), ("mummy2_r", "mummy_r"),
         ("mummy_r", "mummy_l"),
         ("panther_run2_l", "panther_run1_l"), ("panther_run2_r", "panther_run1_r"),
         ("bat3_l", "bat1_l"), ("bat3_r", "bat1_r"),
         ("fish_shoot_l", "fish_walk1_l"), ("fish_shoot_r", "fish_walk1_r"),
         ("dhead2", "dhead"), ("frank2_l", "frank1_l"), ("frank2_r", "frank1_r"),
         ("aknight1_l", "mono"), ("aknight1_r", "mono"),
         # (last: the score popups aren't drawn; the score is still added)
         ("pop100", None), ("pop400", None), ("pop700", None),
         # (and only then do the ravens lose wing pictures: first the bone
         # pillar faces one way, skeletons and Medusa heads in one colour;
         # stage 9's bridge, where they all share the swap window)
         ("pillar_r", "pillar"),
         ("skel1_l", "mono"), ("skel1_r", "mono"), ("mhead1_l", "mono"), ("mhead1_r", "mono"),
         ("raven3_l", "raven1_l"), ("raven3_r", "raven1_r"),
         ("raven2_l", "raven1_l"), ("raven2_r", "raven1_r")]


SUB_FRAMES = {ITEM_DAGGER: {"dagger_fly_r", "dagger_fly_l"},
              ITEM_AXE: {"axe1", "axe2", "axe3", "axe4"},
              ITEM_HOLYWATER: {"bottle", "flame1", "flame2", "flame3", "flame4", "flame5"},
              ITEM_CROSS: {"cross1", "cross2", "cross3"}}


def needed_frames(candle_list, spawners, carried=(), drops=(), treasure_types=(), platforms=False,
                  wall_items=()):
    """-> set of frame names an area can show (others are left empty).
    carried: the sub-weapon items Simon can have picked up by now; drops: the
    stage group's random enemy drops; wall_items: its breakable walls' items."""
    need = {"burst1", "burst2", "burst3", "burst4"}
    thrown = any(c in carried for c in (ITEM_DAGGER, ITEM_CROSS, ITEM_HOLYWATER, ITEM_AXE))
    for item in wall_items:
        if item != ITEM_NONE:
            need |= item_frames(item, thrown)
    if any(k > 1 for *_, k in candle_list) or spawners:     # (enemies: their drops)
        need |= item_frames(0, thrown) | item_frames(ITEM_HEART)
        for code in drops:
            need |= item_frames(code, thrown)
    for _, _, item, kind in candle_list:
        if kind == KIND_BRAZIER:
            need |= {"brazier1", "brazier2"}
        elif kind == KIND_CANDLE:
            need |= {"candle1", "candle2"}
        elif kind == KIND_BOSS:
            need |= {"boss_sleep", "boss_open", "boss_up", "orb", "fireball"}
        elif kind == KIND_MEDUSA:
            need |= {"medusa1", "medusa2", "snake_l", "snake_r", "orb"}
        elif kind == KIND_MUMMY:
            need |= {n for n in OBJ_FRAMES if n.startswith("mummy")} | {"bandage1", "bandage2", "orb"}
        elif kind == KIND_FLEA:
            need |= {"flea_l", "flea_r", "flea2_l", "flea2_r"}
        elif kind == KIND_RSKEL:
            need |= {n for n in OBJ_FRAMES if n[:5] in ("rskel", "rpile", "rhalf")}
        elif kind == KIND_FRANK:
            need |= {n for n in OBJ_FRAMES if n.startswith("frank")}
            need |= {"flea_l", "flea_r", "flea2_l", "flea2_r", "fireball", "orb"}
        elif kind == KIND_AKNIGHT:     # (its axe: Simon's axe pictures)
            need |= {n for n in OBJ_FRAMES if n.startswith("aknight")}
            need |= {"axe1", "axe2", "axe3", "axe4"}
        elif kind == KIND_DRACULA:
            need |= {n for n in OBJ_FRAMES if n.startswith(("drac", "mon_"))}
            need |= {"debris", "fireball", "orb"}
        elif kind == KIND_DEATH:
            need |= {n for n in OBJ_FRAMES if n.startswith(("death", "sickle"))} | {"orb"}
        elif kind == KIND_GBAT:
            need |= {"gbat1", "gbat2", "fireball"}
        elif kind == KIND_DRAGON:
            need |= {"dhead", "dhead2", "vert", "fireball"}
        elif kind == KIND_GHOST:
            need |= {"ghost_l", "ghost_r"}
        elif kind == KIND_SKEL:
            need |= {n for n in OBJ_FRAMES if n.startswith("skel")} | {"bone"}
        elif kind == KIND_PILLAR:
            need |= {n for n in OBJ_FRAMES if n.startswith("pillar")} | {"fireball"}
        elif kind == KIND_RAVEN:
            need |= {n for n in OBJ_FRAMES if n.startswith("raven")}
        elif kind == KIND_KNIGHT:
            need |= {n for n in OBJ_FRAMES if n.startswith("knight")}
        elif kind == KIND_HBAT:
            need |= {n for n in OBJ_FRAMES if n.startswith("hbat")}
        else:
            need |= {n for n in OBJ_FRAMES if n.startswith("panther")}
        if kind in (KIND_BRAZIER, KIND_CANDLE) and item != ITEM_NONE:
            need |= item_frames(item, thrown)
    # (the flying sub-weapons' frames are not here: only the one Simon holds
    # needs patterns, and it gets a window of its own, see object_sprites)
    if platforms:
        need.add("plat")
    for t in treasure_types:
        if t < 4:
            need |= {f"tr{t}_{p}" for p in range(4)}
            need.add("pop2000" if t >= 2 else "pop1000")
    kinds = {k for _, _, k in spawners}
    if ENEMY_ZOMBIE in kinds:
        need |= {n for n in OBJ_FRAMES if n.startswith("zombie")}
    if ENEMY_BAT in kinds:
        need |= {n for n in OBJ_FRAMES if n.startswith("bat")}
    if ENEMY_FISH in kinds:
        need |= {n for n in OBJ_FRAMES if n.startswith("fish")} | {"fireball"}
    if ENEMY_MEDUSA in kinds:
        need |= {n for n in OBJ_FRAMES if n.startswith("mhead")}
    if ENEMY_EAGLE in kinds:
        need |= {n for n in OBJ_FRAMES if n.startswith("eagle")}
        need |= {"flea_l", "flea_r", "flea2_l", "flea2_r"}
    return need


# the engine's sub-weapon numbers (src/ram.inc: subweapon) for the items
SUB_OF_ITEM = {ITEM_DAGGER: 1, ITEM_AXE: 2, ITEM_HOLYWATER: 3, ITEM_CROSS: 5}   # (stopwatch 4)
SUB_SETS = {1: ["dagger_fly_r", "dagger_fly_l"],
            2: ["axe1", "axe2", "axe3", "axe4"],
            3: ["bottle", "flame1", "flame2", "flame3", "flame4", "flame5"],
            5: ["cross1", "cross2", "cross3"]}


# frames that are never on screen together share one window of patterns: an
# area with both zombies and the boss keeps the zombies' patterns there until
# the boss wakes (the screen locks, the zombies go), then the boss's
SWAP_PAIRS = [
    # stage 3: the zombies until the bat boss wakes
    [["zombie_l1", "zombie_l2", "zombie_r1", "zombie_r2"],
     ["boss_open", "boss_up", "orb"]],
    # stage 9: the bridge's enemies until the mummies wake
    [["raven_perch", "raven1_l", "raven2_l", "raven3_l", "raven1_r", "raven2_r", "raven3_r",
      "pillar", "pillar_r", "pillar_fl", "pillar_fr", "fireball", "mhead1_l", "mhead2_l", "mhead1_r", "mhead2_r",
      "zombie_l1", "zombie_l2", "zombie_r1", "zombie_r2", "bone",
      "skel1_l", "skel2_l", "skel1_r", "skel2_r",
      "flea_l", "flea_r", "ghost_l", "ghost_r"],
     ["mummy_l", "mummy_r", "mummy_fl", "mummy_fr", "mummy2_l", "mummy3_l", "mummy2_r", "mummy3_r",
      "bandage1", "bandage2", "orb"]],
]
# stage 12: the corridor's enemies until Frankenstein (every other enemy goes
# when he appears)
SWAP_PAIRS.append(
    [["rskel1_l", "rskel2_l", "rskel1_r", "rskel2_r", "rpile_l", "rhalf_l", "rpile_r",
      "rhalf_r", "dhead", "dhead2", "vert", "skel1_l", "skel2_l", "skel1_r", "skel2_r", "bone"],
     ["frank1_l", "frank2_l", "frank3_l", "frank1_r", "frank2_r", "frank3_r", "orb"]])
# stage 15: the corridor's enemies until Death (every other enemy goes when he
# is made)
SWAP_PAIRS.append(
    [["rskel1_l", "rskel2_l", "rskel1_r", "rskel2_r", "rpile_l", "rhalf_l", "rpile_r",
      "rhalf_r", "aknight1_l", "aknight2_l", "aknight1_r", "aknight2_r",
      "axe1", "axe2", "axe3", "axe4", "pillar", "pillar_r", "pillar_fl", "pillar_fr", "fireball",
      "mhead1_l", "mhead2_l", "mhead1_r", "mhead2_r"],
     ["death_l", "death_r", "sickle1_l", "sickle2_l", "sickle3_l", "sickle4_l",
      "sickle1_r", "sickle2_r", "sickle3_r", "sickle4_r", "orb"]])
# stage 18: Dracula has one set per picture (his monster is 48 px wide, up
# to 80 tall: far more patterns than fit at once); the engine loads the set
# of the picture it shows (drac_show). Order: DRAC_SETS in src/ovl_b.asm.
DRAC_SETS = ["drac_stand_l", "drac_cape_l", "drac_stand_r", "drac_cape_r",
             "mon_stand1_l", "mon_stand2_l", "mon_crouch_l", "mon_jump_l", "mon_high_l",
             "mon_land_l", "mon_fire_l", "mon_stand1_r", "mon_stand2_r", "mon_crouch_r",
             "mon_jump_r", "mon_high_r", "mon_land_r", "mon_fire_r"]
SWAP_PAIRS.append([[n] for n in DRAC_SETS])
SWAP_SETS = SWAP_PAIRS[0]           # (the pair an area uses: swap_sets(need))


def swap_sets(need):
    """the swap pair whose two sets an area both needs, or None"""
    for pair in SWAP_PAIRS:            # (the orb is in every boss's set: it decides nothing)
        if all(need & (set(group) - {"orb"}) for group in pair):
            return pair
    return None


class ObjectSprites:
    """An area's object sprites. The main patterns are always in video memory;
    a window after them holds the patterns of the sub-weapon Simon holds (only
    one can be in the air), loaded when the area starts or the sub-weapon
    changes: subs[n] = that sub-weapon's patterns (numbered from n_main)."""
    def __init__(self, main_spt, sct, frames, offsets, subs, n_main, window,
                 swaps=None, swap_window=0, items=None, item_window=0):
        self.main_spt, self.sct, self.frames, self.offsets = main_spt, sct, frames, offsets
        self.subs, self.n_main, self.window = subs, n_main, window
        self.swaps, self.swap_window = swaps or [], swap_window   # SWAP_SETS' patterns
        self.items, self.item_window = items or {}, item_window   # power-up pictures

    @property
    def item_slot(self):
        return self.n_main + self.swap_window + self.window

    @property
    def sub_slot(self):
        return self.n_main + self.swap_window


ALWAYS_MONO = ("candle1", "candle2")


def object_sprites(rom, slot_for_nes, need, carried_items):
    """-> ObjectSprites: frames in `need` in the main patterns, the carried
    sub-weapons' frames in the window; FOLDS applied until it all fits."""
    subs = sorted({SUB_OF_ITEM[i] for i in carried_items if i in SUB_OF_ITEM})
    alias = {}
    need = set(need)
    # pictures drawn in one colour; the wall candles always (their black
    # backing left out): one sprite instead of two at Simon's height, where
    # the MSX's 8 sprites a line run out first (ghouls lost their heads)
    mono = {n for n in ALWAYS_MONO if n in need}
    # (after the folds: whatever is left in one colour, one frame at a time)
    for drop, keep in [(None, None)] + FOLDS + [(n, "mono") for n in reversed(OBJ_FRAMES)]:
        if keep == "mono" and drop not in need:
            continue
        if keep is None and drop in need:
            need.discard(drop)          # (not drawn at all)
        elif keep == "mono":
            mono.add(drop)
        elif drop is not None and (drop in need or any(drop in SUB_SETS[n] for n in subs)):
            alias[drop] = keep
        alias["__mono__"] = mono
        result = _object_sprites(rom, slot_for_nes, need, subs, alias)
        if result.item_slot + result.item_window <= MAX_OBJ_PATTERNS:
            if alias:
                print("  object frames folded to fit:", ", ".join(f"{a}->{b}" for a, b in alias.items()
                                                                  if a != "__mono__"),
                      "; in one colour:", ", ".join(sorted(alias.get("__mono__", ()))))
            return result
    raise SystemExit(f"object sprites need {result.item_slot} + {result.item_window} patterns, "
                     f"only {MAX_OBJ_PATTERNS} available")


def _object_sprites(rom, slot_for_nes, need, subs, alias):
    chr_ram = rom.chr_ram()
    pals = [[rom.fixed(SPRITE_PALETTES + p * 4 + v) for v in range(4)] for p in range(4)]
    main = SpriteBank()
    per_frame = {}                          # name -> (bank, frame index, pattern offset)
    pair = swap_sets(need)
    swapping = pair is not None
    swapped = {n for group in pair for n in group} if swapping else set()
    for name in OBJ_FRAMES:
        if name in need and name not in swapped and name not in POWER_ITEM_FRAMES:
            per_frame[name] = (main, main.add_frame(_pixels(chr_ram, pals, _src(alias, name),
                                                            slot_for_nes), name, _mono(alias, name)))
    n_main = len(main.patterns)
    swap_banks = []
    if swapping:
        for group in pair:
            b = _WindowBank(main, n_main)
            b.colors, b.col_index = main.colors, main.col_index
            for name in group:
                if name in need:
                    per_frame[name] = (b, b.add_frame(_pixels(chr_ram, pals, _src(alias, name),
                                                              slot_for_nes), name, _mono(alias, name)))
            swap_banks.append(b)
    swap_window = max([len(b.patterns) for b in swap_banks] + [0])
    sub_banks = {}
    for n in subs:
        b = _WindowBank(main, n_main + swap_window)
        b.colors, b.col_index = main.colors, main.col_index      # one colour table
        for name in SUB_SETS[n]:
            per_frame[name] = (b, b.add_frame(_pixels(chr_ram, pals, _src(alias, name),
                                                      slot_for_nes), name, _mono(alias, name)))
        sub_banks[n] = b
    window = max([len(b.patterns) for b in sub_banks.values()] + [0])
    item_banks = {}                     # one power-up item at a time (NES $72):
    for code, name in POWER_ITEM_FRAMES.items():    # its picture is loaded when
        if name in need:                            # it appears
            b = _WindowBank(main, n_main + swap_window + window)
            b.colors, b.col_index = main.colors, main.col_index
            per_frame[name] = (b, b.add_frame(_pixels(chr_ram, pals, _src(alias, name), slot_for_nes),
                                              name, _mono(alias, name)))
            item_banks[code] = b
    item_window = max([len(b.patterns) for b in item_banks.values()] + [0])
    frames, offsets = bytearray([0]), []   # (frames an area can't show: offset 0, no sprites)
    for name in OBJ_FRAMES:
        if name not in per_frame:
            offsets.append(0)
            continue
        offsets.append(len(frames))
        bank, idx = per_frame[name]
        spr = bank.frames[idx]
        frames.append(len(spr))
        for dy, dx, pat, col in spr:
            frames += bytes([dy & 0xFF, dx & 0xFF, pat, col])
    if len(main.colors) > 255:
        raise SystemExit("too many sprite colour columns")
    return ObjectSprites(b"".join(main.patterns), b"".join(main.colors), bytes(frames), offsets,
                         {n: b"".join(b.patterns) for n, b in sub_banks.items()}, n_main, window,
                         [b"".join(b.patterns) for b in swap_banks], swap_window,
                         {c: b"".join(b.patterns) for c, b in item_banks.items()}, item_window)


def _src(alias, name):
    """the frame drawn for name (a fold's target)"""
    return alias.get(name, name)


def _mono(alias, name):
    """1 (one sprite a cell) if the picture drawn for name is a mono one"""
    return 1 if _src(alias, name) in alias.get("__mono__", ()) else None


# the power-up items (NES $72: one out at a time) by code: their pictures
# share a window, loaded when one appears (src/objects.asm, item_window_load)
POWER_ITEM_FRAMES = {ITEM_WHIPUP: "whipup", ITEM_HEART: "heart", ITEM_DAGGER: "dagger",
                     ITEM_CROSS: "cross_item", ITEM_ROSARY: "rosary", ITEM_HOLYWATER: "holy_item",
                     ITEM_AXE: "axe_item", ITEM_POTION: "potion", ITEM_STOPWATCH: "watch_item"}


class _WindowBank(SpriteBank):
    """A sub-weapon's frames: patterns the main set already has are used from
    there; the others go into the window after the main patterns."""
    def __init__(self, main, base):
        super().__init__()
        self.main, self.n_main = main, base      # base: the window's first pattern

    def _pat(self, cell):
        from msx_sprites import _pattern
        p = _pattern(cell)
        if p in self.main.pat_index:
            return self.main.pat_index[p]
        return self.n_main + super()._pat(cell)


# pickups: their colours come first when the palette's free slots are shared
PICKUP_FRAMES = {"heart", "smallheart", "whipup", "dagger", "holy_item", "watch_item", "axe_item",
                 "bag100", "bag400", "bag700", "pork", "cross_item", "rosary", "potion", "shot2",
                 "shot3"}


def frame_pixels(rom, name, slot_for_nes):
    """{(x, y): slot} of an object frame, from its box's top left"""
    chr_ram = rom.chr_ram()
    pals = [[rom.fixed(SPRITE_PALETTES + p * 4 + v) for v in range(4)] for p in range(4)]
    return _pixels(chr_ram, pals, name, slot_for_nes)


def frame_colour_counts(rom, names):
    """-> {NES colour: weighted pixel count} over the object frames `names`
    (a pickup's pixels count 8 times)"""
    chr_ram = rom.chr_ram()
    pals = [[rom.fixed(SPRITE_PALETTES + p * 4 + v) for v in range(4)] for p in range(4)]
    counts = {}
    for name in names:
        if name not in FRAME_SPRITES and not name.startswith("panther"):
            continue
        w = 8 if name in PICKUP_FRAMES else 1
        for nes in _pixels(chr_ram, pals, name, lambda c: c, use_overrides=False).values():
            counts[nes] = counts.get(nes, 0) + w
    return counts


def _pixels(chr_ram, pals, name, slot_for_nes, use_overrides=True):
    from msx_sprites import mirror
    if use_overrides:                   # an edited frame (tools/sprite_edit.py)
        import sprite_edit
        edited = sprite_edit.load_override(name, slot_for_nes)
        if edited is not None:
            return edited
    frames = dict(FRAME_SPRITES)
    frames.update(PANTHER_LEFT)
    if name.startswith("panther") and name.endswith("_r"):
        return mirror(_frame_pixels(chr_ram, pals, frames[name[:-2] + "_l"], slot_for_nes), width=32)
    px = _frame_pixels(chr_ram, pals, frames[name], slot_for_nes)
    if name.startswith(WHITE_FRAMES):   # in white, its black see-through
        black, white = slot_for_nes(0x0F), slot_for_nes(0x30)
        px = {k: white for k, v in px.items() if v != black}
    return px


# Frames drawn in white only, their black see-through: Dracula's second form
# (three colours there want 18-28 sprites a frame, 16 there; in one colour
# each 16x16 cell is one sprite: 9-14, every cell whole)
WHITE_FRAMES = ("mon_",)


def sprite_frames(rom, slot_for_nes, need=None):
    """-> (SpriteBank, names) for the object frames, colours mapped to MSX slots.
    Frames not in `need` are empty. If the patterns don't fit in the hardware's
    free pattern slots, frames from FOLDS reuse another frame's sprites."""
    need = set(OBJ_FRAMES) if need is None else set(need)
    alias = {}
    for drop, keep in [(None, None)] + FOLDS:
        if drop is not None and drop in need:
            alias[drop] = keep
        bank = _build_bank(rom, slot_for_nes, need, alias)
        if len(bank.patterns) <= MAX_OBJ_PATTERNS:
            if alias:
                print("  object frames folded to fit:", ", ".join(f"{a}->{b}" for a, b in alias.items()
                                                                  if a != "__mono__"),
                      "; in one colour:", ", ".join(sorted(alias.get("__mono__", ()))))
            return bank, list(OBJ_FRAMES)
    raise SystemExit(f"object sprites need {len(bank.patterns)} patterns, "
                     f"only {MAX_OBJ_PATTERNS} available")


def _build_bank(rom, slot_for_nes, need, alias):
    chr_ram = rom.chr_ram()
    pals = [[rom.fixed(SPRITE_PALETTES + p * 4 + v) for v in range(4)] for p in range(4)]
    from msx_sprites import mirror
    frames = dict(FRAME_SPRITES)
    frames.update(PANTHER_LEFT)
    bank = SpriteBank()
    for name in OBJ_FRAMES:
        if name not in need:
            bank.add_frame({}, name)
            continue
        name = alias.get(name, name)
        if name.startswith("panther") and name.endswith("_r"):
            src = name[:-2] + "_l"
            pixels = mirror(_frame_pixels(chr_ram, pals, frames[src], slot_for_nes), width=32)
            bank.add_frame(pixels, name)
            continue
        pixels = {}
        for tile, dx, dy, pal, flip in frames[name]:
            table, top = (tile & 1) * 0x1000, tile & 0xFE
            for half in (0, 1):
                px = tile_pixels(chr_ram, table, top + half)
                for y in range(8):
                    for x in range(8):
                        v = px[y][7 - x if flip & 1 else x]
                        if v:
                            yy = 15 - (half * 8 + y) if flip & 2 else half * 8 + y
                            pixels[(dx + x, dy + yy)] = slot_for_nes(pals[pal][v])
        bank.add_frame(pixels, name)
    return bank


def _frame_pixels(chr_ram, pals, sprites, slot_for_nes):
    pixels = {}
    for tile, dx, dy, pal, flip in sprites:
        table, top = (tile & 1) * 0x1000, tile & 0xFE
        for half in (0, 1):
            px = tile_pixels(chr_ram, table, top + half)
            for y in range(8):
                for x in range(8):
                    v = px[y][7 - x if flip & 1 else x]
                    if v:
                        yy = 15 - (half * 8 + y) if flip & 2 else half * 8 + y
                        pixels[(dx + x, dy + yy)] = slot_for_nes(pals[pal][v])
    return pixels


def enemy_spawners(rom, stage, section, level_px):
    """Zombie and bat spawners of the area -> list of (world x, box y, type). The enemy
    group (first byte of each chunk) indexes the same pointer tables as the
    candle groups; record: type, x, y."""
    def w7(a):
        return rom.fixed(a) | rom.fixed(a + 1) << 8
    table = w7(w7(STAGE_TABLE + 2 * stage) + 2 * section)
    out = []
    for chunk in range(level_px // 64 + 2):
        group = rom.fixed(table + 2 * chunk)
        if group == 0:
            continue
        p = w7(CANDLE_GROUPS[group >> 7] + ((group << 1) & 0xFF))
        kind = rom.fixed(p)
        if kind not in SPAWNER_TYPES:
            continue
        x = (chunk - 1) * 64 + rom.fixed(p + 1)
        if 0 <= x < level_px:
            out.append((x, rom.fixed(p + 2) - 64, kind))
    return out


def write_enemies(path, spawners):
    data = bytearray([len(spawners)])
    for x, y, kind in spawners:
        data += bytes([x & 0xFF, x >> 8, y & 0xFF, kind])
    with open(path, "wb") as f:
        f.write(data)


def write_candles(path, items):
    if len(items) > 64:
        raise SystemExit(f"{len(items)} candles in one area (engine keeps flags for 64)")
    data = bytearray([len(items)])
    for x, y, item, kind in items:
        data += bytes([x & 0xFF, x >> 8, y & 0xFF, item, kind])
    with open(path, "wb") as f:
        f.write(data)
