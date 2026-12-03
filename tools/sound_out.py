"""Write a set of PSG sound streams for the engine (src/sound.asm):

    sound.inc         SOUND_COUNT, SND_<NAME> numbers and snd_table (8 bytes
                      a sound: bank, pointer, loop bank, loop pointer,
                      channel mask, unused); included in the code bank
    sound_banks.asm   the streams, packed into the ROM banks after Simon's
                      sprite bank (a stream may run on into the next bank)
    snd_bank<n>.bin   one file per sound bank

Used by tools/gen_sound.py (the original placeholder sounds) and
tools/convert_sound.py (sounds converted from your own ROM).
"""

import os


def encode(regs_frames, loop):
    """PSG frames -> bytes. A frame that changes registers: a mask byte
    (0x01-0x7F: bits 0-5 = registers 0-5 follow, bit 6 = a second mask byte
    follows with bits 0-4 = registers 6-10), then the new values in register
    order. Control bytes: 0x80-0xFC = wait 1-125 frames (no change);
    0xFD = loop (to the sound's loop point); 0xFE = end. The first frame, and
    the loop's first frame, write every register."""
    out = bytearray()
    loop_off = None
    prev = None
    wait = 0

    def flush():
        nonlocal wait
        while wait:
            n = min(wait, 125)
            out.append(0x7F + n)
            wait -= n

    for i, regs in enumerate(regs_frames):
        if i == loop:
            flush()
            loop_off = len(out)
            prev = None
        changed = [r for r in range(11) if prev is None or regs[r] != prev[r]]
        prev = regs
        if not changed:
            wait += 1
            continue
        flush()
        m1 = sum(1 << r for r in changed if r < 6)
        m2 = sum(1 << (r - 6) for r in changed if r >= 6)
        if m2:
            out += bytes([m1 | 0x40, m2])
        else:
            out.append(m1)
        out += bytes(regs[r] for r in changed)
    flush()
    out.append(0xFD if loop is not None else 0xFE)
    return bytes(out), (loop_off if loop_off is not None else 0)

FIRST_BANK = 8                  # after the code, area and sprite banks
BANK_SIZE = 0x4000
MAX_BANKS = 8                   # ROM: 16 banks in all (256 KB)
SCC_FIRST_BANK = 32             # the SCC music: after the 512 KB of the rest
SCC_MAX_BANKS = 8               # (the ROM grows to 1 MB)
FM_FIRST_BANK = 40              # the FM (MSX-MUSIC) music
FM_MAX_BANKS = 16
SID_FIRST_BANK = 56             # the SID (PlaySoniq) music; bank 63 stays free
SID_MAX_BANKS = 7               # (src/scc.asm's scratch bank)

# names the engine uses (src/sound.asm callers); a set may leave some out
NAMES = ["STAGE", "STAGE2", "STAGE3", "STAGE4", "BOSS", "CLEAR", "DEATH", "GAME_OVER",
         "WHIP", "HIT", "HEART", "ITEM", "HURT", "THROW", "HOLY", "STOPWATCH",
         "SPLASH", "DOOR", "KILL", "TICK", "TALLY", "STAGE5", "STAGE6", "STAGE7", "MONEY",
         "CROSS", "AXE", "BREAK", "TREASURE", "ONEUP", "ENDING", "DRACULA"]


# names that play another name's sound (one table entry: 8 bytes of bank 0)
ALIASES = {"HURT": "HEART"}

MUSIC = {"STAGE", "STAGE2", "STAGE3", "STAGE4", "STAGE5", "STAGE6", "STAGE7", "BOSS", "CLEAR", "DEATH", "GAME_OVER",
         "ENDING", "DRACULA"}


def chip_table(out_dir, table, chip_sounds, prefix, first, max_banks):
    """Another chip's music (the SCC's, MSX-MUSIC's): <prefix>_bank<n>.bin
    from bank first, and <prefix>_table (snd_table's format; bank 0: none)
    per sound -> the include lines"""
    blob = bytearray()
    where_of = {}
    for name, data, loop in chip_sounds:
        start = len(blob)
        blob += data
        where_of[name] = (start, start + (loop if loop is not None else 0))
    nb = (len(blob) + BANK_SIZE - 1) // BANK_SIZE
    if nb > max_banks:
        raise SystemExit(f"{prefix} music needs {nb} banks, only {max_banks}")

    def where(off):
        return first + off // BANK_SIZE, 0x8000 + off % BANK_SIZE

    up = prefix.upper()
    inc = [f"{up}_BANKS equ {nb}", f"{prefix}_table:                       ; (bank 0 = none)"]
    for name, *_rest in table:
        if name in where_of:
            b, a = where(where_of[name][0])
            lb, la = where(where_of[name][1])
            inc.append(f"        db {b}, {a & 0xFF}, {a >> 8}, {lb}, {la & 0xFF}, {la >> 8}, 4, 0  ; {name}")
        else:
            inc.append(f"        db 0, 0, 0, 0, 0, 0, 0, 0  ; {name}")
    for f in os.listdir(out_dir):
        if f.startswith(f"{prefix}_bank") and f.endswith(".bin"):
            os.remove(os.path.join(out_dir, f))
    for k in range(nb):
        with open(os.path.join(out_dir, f"{prefix}_bank{first + k}.bin"), "wb") as f:
            f.write(bytes(blob[k * BANK_SIZE:(k + 1) * BANK_SIZE]))
    return inc


def write(out_dir, sounds, scc_sounds=(), fm_sounds=(), pcm=b"", sid_sounds=()):
    """sounds: list of (name, data bytes, loop offset or None, channel mask).
    scc_sounds, fm_sounds: (name, data bytes, loop offset or None) of the
    music played on an SCC or MSX-MUSIC (src/sound.asm): their own banks
    from SCC_FIRST_BANK, FM_FIRST_BANK, and scc_table, fm_table. pcm:
    Simon's hurt sound for the turbo R's PCM (pcm_hurt.bin, PCM_HURT_LEN;
    none: 0, the PSG's effect then). sid_sounds: the music for a PlaySoniq's
    SID, from SID_FIRST_BANK, sid_table."""
    blob = bytearray()
    table = []
    for name, data, loop, mask in sounds:
        start = len(blob)
        blob += data
        lp = start + (loop if loop is not None else 0)
        table.append((name, start, lp, mask))
    banks = (len(blob) + BANK_SIZE - 1) // BANK_SIZE
    if banks > MAX_BANKS:
        raise SystemExit(f"sound data needs {banks} banks, only {MAX_BANKS}")

    def where(off):
        return FIRST_BANK + off // BANK_SIZE, 0x8000 + off % BANK_SIZE

    inc = ["; generated sound table - do not edit",
           f"SOUND_COUNT equ {len(table)}",
           f"PCM_HURT_LEN equ {len(pcm)}"]
    with open(os.path.join(out_dir, "pcm_hurt.bin"), "wb") as f:
        f.write(pcm)
    numbers = {name: i for i, (name, *_rest) in enumerate(table)}
    for n in NAMES:
        inc.append(f"SND_{n:<10} equ {numbers.get(n, numbers.get(ALIASES.get(n), 0xFF))}")
    inc.append("snd_table:")
    for name, start, lp, mask in table:
        b, a = where(start)
        lb, la = where(lp)
        inc.append(f"        db {b}, {a & 0xFF}, {a >> 8}, {lb}, {la & 0xFF}, {la >> 8}, {mask}, 0"
                   f"  ; {name}")
    if not table:
        inc.append("        db 0")
    chips = ["; generated: the SCC's and MSX-MUSIC's music tables - do not edit",
             "; (in the RAM code's bank: src/ramcode.asm)"]
    chips += chip_table(out_dir, table, scc_sounds, "scc", SCC_FIRST_BANK, SCC_MAX_BANKS)
    chips += chip_table(out_dir, table, fm_sounds, "fm", FM_FIRST_BANK, FM_MAX_BANKS)
    chips += chip_table(out_dir, table, sid_sounds, "sid", SID_FIRST_BANK, SID_MAX_BANKS)
    with open(os.path.join(out_dir, "chip_tables.inc"), "w") as f:
        f.write("\n".join(chips) + "\n")
    with open(os.path.join(out_dir, "sound.inc"), "w") as f:
        f.write("\n".join(inc) + "\n")

    # names and kinds for the debug menu's sound test (src/debugmenu.asm)
    names = ["; generated sound names - do not edit", "snd_names:"]
    for name, *_rest in table:
        names.append(f'        db "{name.replace("_", " ")[:10]:<10}"')
    names.append("snd_is_music:")
    names.append("        db " + ", ".join("1" if n in MUSIC else "0" for n, *_r in table) if table else "        db 0")
    with open(os.path.join(out_dir, "sound_names.inc"), "w") as f:
        f.write("\n".join(names) + "\n")

    asm = ["; generated: sound banks - do not edit"]
    for k in range(MAX_BANKS):
        chunk = bytes(blob[k * BANK_SIZE:(k + 1) * BANK_SIZE])
        asm += ["", f"; ---- bank {FIRST_BANK + k}: sound ----", "        ORG 0x8000"]
        if chunk:
            path = f"snd_bank{FIRST_BANK + k}.bin"
            with open(os.path.join(out_dir, path), "wb") as f:
                f.write(chunk)
            asm.append(f'        INCBIN "{path}"')
        asm.append("        ds 0xC000-$, 0xFF")
    with open(os.path.join(out_dir, "sound_banks.asm"), "w") as f:
        f.write("\n".join(asm) + "\n")
    return len(blob), banks
