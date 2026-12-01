#!/usr/bin/env python3
"""Makes src/moon.inc: the title screen's crescent moon (drawn for this port).

    python3 tools/gen_moon.py
"""
# The title screen's moon, drawn for this port: a crescent 48x48 px (6x6
# tiles) opening to the upper right; MSX palette slots (the title's palette,
# src/screens.asm): 1 black sky, 10 orange body, 13 darker orange inner edge
BLACK, BODY, CRATER = 1, 10, 13
cx, cy, R = 23.5, 24.5, 21.5            # the moon's disc
ix, iy, IR = 33.0, 15.0, 20.5           # the shadow that cuts it
px = [[BLACK] * 48 for _ in range(48)]
for y in range(48):
    for x in range(48):
        d_out = ((x - cx) ** 2 + (y - cy) ** 2) ** 0.5
        d_in = ((x - ix) ** 2 + (y - iy) ** 2) ** 0.5
        if d_out <= R and d_in > IR:
            px[y][x] = CRATER if d_in <= IR + 2.2 else BODY
pat, col = [], []
for ty in range(6):
    for tx in range(6):
        for y in range(8):
            row = px[ty * 8 + y][tx * 8:tx * 8 + 8]
            if len(set(row)) > 2:              # (black, body and crater: no crater)
                row = [BODY if v == CRATER else v for v in row]
            cs = sorted(set(row))
            fg = BODY if BODY in cs else (CRATER if CRATER in cs else BLACK)
            if len(cs) == 2:
                fg = [c for c in cs if c != BLACK][0] if BLACK in cs else BODY
                bg = [c for c in cs if c != fg][0]
            else:
                bg = BLACK
            bits = sum(0x80 >> x for x, v in enumerate(row) if v == fg)
            if len(cs) == 1 and cs[0] == BLACK:
                bits = 0
            pat.append(bits)
            col.append(fg << 4 | bg)
def db(name, data):
    lines = [f"{name}:"]
    for i in range(0, len(data), 8):
        lines.append("        db " + ", ".join(f"0x{v:02X}" for v in data[i:i + 8]))
    return "\n".join(lines)
out = ["; The title screen's moon: 6x6 tiles (48x48 px), drawn for this port",
       "; (a crescent: orange, darker along its inner edge; the title palette's",
       "; slots 10, 13 on black). Tile order: rows of 6, top left first; 8 bytes",
       "; each. Made by tools/gen_moon.py.",
       db("moon_pgt", pat), db("moon_ct", col)]
open('src/moon.inc', 'w').write("\n".join(out) + "\n")
print(len(pat), "pattern bytes")
