#!/usr/bin/env python3
"""First loaf, held like a trophy: a flour-dusted robot baker.

One original square 1024x1024 family-friendly picture, drawn
procedurally with the Python standard library only and written to
/output/entry.png (an optional first argument overrides the path for
local testing). Gate: whole PNG, 1024x1024, at most 1 MiB.

The one comic idea, readable in a glance with no caption:
  * A tiny earnest kitchen robot fills the frame, chef hat sliding
    sideways, face lit with closed-eye pride, rosy cheek lights on.
  * Both arms hoist a tray chest-high like a trophy, and on it sits
    the joke: a sourdough loaf that is all ambition on the left --
    one huge risen dome -- and a sad flat slope on the right,
    leaning hard, scored with three brave slashes.
  * Flour tells the story of the effort: a handprint on the belly,
    splats on the hat and cheek, a tipped flour sack, dust puffs,
    and a white trail across the floorboards.
  * A coral ribbon under the tray reads FIRST LOAF! -- the robot
    clearly does not know, or does not care, that it is lopsided.
  * Supporting set dressing stays quiet: teal bakery wall, a warm
    arched oven glow, a shelf of jars, eggs and a rolling pin.

Presentation follows the large-subject rule: the robot and loaf
occupy most of the frame in saturated cream, coral and gold against
a contrasting teal ground, warm ink outlines on every main shape so
the moment survives thumbnail size, no pale wash, no near-black
field.

Rendering: an RGB buffer at 2x supersampling, scanline span fills
for ellipses and polygons, circle-stamped thick lines, a 2x2 box
downsample to 1024x1024, and a hand-written PNG encoder (zlib +
struct). Deterministic: identical bytes on every run; the only
pseudo-randomness is a seeded LCG for flour speckles.
"""

import math
import os
import struct
import sys
import zlib

W = H = 1024
SS = 2
BW, BH = W * SS, H * SS

INK = (58, 38, 46)          # warm plum-brown outlines
TEAL_TOP = (0, 128, 140)
TEAL_LOW = (0, 172, 168)
TEAL_DARK = (0, 96, 110)
CREAM = (255, 243, 214)
METAL = (255, 236, 196)     # robot body, warm cream enamel
METAL_SH = (244, 196, 140)
MINT = (120, 224, 196)
CORAL = (255, 92, 84)
CORAL_D = (224, 58, 74)
GOLD = (255, 190, 64)
LOAF = (232, 150, 62)
LOAF_L = (250, 196, 110)
LOAF_D = (196, 106, 38)
WOOD = (176, 106, 62)
WOOD_D = (140, 78, 44)
FLOUR = (255, 252, 244)
FACE = (24, 62, 72)         # dark teal face screen
EYE = (140, 255, 220)
PINK = (255, 150, 150)
OVEN = (255, 150, 60)
OVEN_L = (255, 205, 110)

buf = bytearray(BW * BH * 3)


def _span(y, x0, x1, col):
    if y < 0 or y >= BH:
        return
    x0 = max(0, int(x0))
    x1 = min(BW - 1, int(x1))
    if x1 < x0:
        return
    row = (y * BW + x0) * 3
    buf[row:row + (x1 - x0 + 1) * 3] = bytes(col) * (x1 - x0 + 1)


def rect(x0, y0, x1, y1, col):
    for y in range(int(y0 * SS), int(y1 * SS) + 1):
        _span(y, x0 * SS, x1 * SS, col)


def ell(cx, cy, rx, ry, col, outline=0):
    if outline:
        ell(cx, cy, rx + outline, ry + outline, INK)
    for yy in range(int((cy - ry) * SS), int((cy + ry) * SS) + 1):
        t = (yy / SS - cy) / ry
        if abs(t) > 1:
            continue
        dx = rx * math.sqrt(1 - t * t)
        _span(yy, (cx - dx) * SS, (cx + dx) * SS, col)


def poly(points, col, outline=0):
    pts = [(x * SS, y * SS) for x, y in points]
    ys = [p[1] for p in pts]
    for yy in range(int(min(ys)), int(max(ys)) + 1):
        xs = []
        for i in range(len(pts)):
            x1, y1 = pts[i]
            x2, y2 = pts[(i + 1) % len(pts)]
            if (y1 <= yy < y2) or (y2 <= yy < y1):
                xs.append(x1 + (yy - y1) * (x2 - x1) / (y2 - y1))
        xs.sort()
        for i in range(0, len(xs) - 1, 2):
            _span(yy, xs[i], xs[i + 1], col)
    if outline:
        for i in range(len(points)):
            line(points[i], points[(i + 1) % len(points)], outline, INK)


def line(p, q, width, col):
    steps = max(2, int(math.hypot(q[0] - p[0], q[1] - p[1]) * SS))
    for i in range(steps + 1):
        t = i / steps
        ell(p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t,
            width / 2, width / 2, col)


def rrect(x0, y0, x1, y1, r, col, outline=0):
    if outline:
        rrect(x0 - outline, y0 - outline, x1 + outline, y1 + outline,
              r + outline, INK)
    rect(x0 + r, y0, x1 - r, y1, col)
    rect(x0, y0 + r, x1, y1 - r, col)
    for cx, cy in ((x0 + r, y0 + r), (x1 - r, y0 + r),
                   (x0 + r, y1 - r), (x1 - r, y1 - r)):
        ell(cx, cy, r, r, col)


def arc(cx, cy, rx, ry, a0, a1, width, col):
    steps = 48
    prev = None
    for i in range(steps + 1):
        a = math.radians(a0 + (a1 - a0) * i / steps)
        p = (cx + rx * math.cos(a), cy + ry * math.sin(a))
        if prev:
            line(prev, p, width, col)
        prev = p


# Tiny 5x7 bitmap font, only the glyphs this picture needs.
FONT = {
    "F": ["11111", "10000", "10000", "11110", "10000", "10000", "10000"],
    "I": ["11111", "00100", "00100", "00100", "00100", "00100", "11111"],
    "R": ["11110", "10001", "10001", "11110", "10100", "10010", "10001"],
    "S": ["01111", "10000", "10000", "01110", "00001", "00001", "11110"],
    "T": ["11111", "00100", "00100", "00100", "00100", "00100", "00100"],
    "L": ["10000", "10000", "10000", "10000", "10000", "10000", "11111"],
    "O": ["01110", "10001", "10001", "10001", "10001", "10001", "01110"],
    "A": ["01110", "10001", "10001", "11111", "10001", "10001", "10001"],
    "!": ["00100", "00100", "00100", "00100", "00100", "00000", "00100"],
    " ": ["00000"] * 7,
}


def text(cx, cy, s, scale, col):
    width = len(s) * 6 * scale - scale
    x = cx - width / 2
    for ch in s:
        glyph = FONT[ch]
        for gy, row in enumerate(glyph):
            for gx, bit in enumerate(row):
                if bit == "1":
                    rect(x + gx * scale, cy + gy * scale,
                         x + (gx + 1) * scale - 1,
                         cy + (gy + 1) * scale - 1, col)
        x += 6 * scale


def speckle(seed, n, x0, x1, y0, y1, col, rmax=3.0):
    state = seed
    for _ in range(n):
        state = (state * 1103515245 + 12345) & 0x7FFFFFFF
        fx = x0 + (state % 10000) / 10000 * (x1 - x0)
        state = (state * 1103515245 + 12345) & 0x7FFFFFFF
        fy = y0 + (state % 10000) / 10000 * (y1 - y0)
        state = (state * 1103515245 + 12345) & 0x7FFFFFFF
        r = 1.0 + (state % 100) / 100 * rmax
        ell(fx, fy, r, r * 0.7, col)


def background():
    # Teal bakery wall, lighter toward the floor.
    for y in range(0, 820):
        t = y / 820
        col = tuple(int(TEAL_TOP[i] + (TEAL_LOW[i] - TEAL_TOP[i]) * t)
                    for i in range(3))
        rect(0, y, 1024, y + 1, col)
    # Subtle wall tiles.
    for x in range(0, 1025, 128):
        rect(x, 0, x + 3, 820, TEAL_DARK)
    for y in range(64, 820, 128):
        rect(0, y, 1024, y + 3, TEAL_DARK)
    # Arched oven glow, left background.
    rrect(52, 300, 252, 700, 90, WOOD_D, outline=7)
    rrect(78, 326, 226, 674, 70, OVEN)
    ell(152, 560, 62, 90, OVEN_L)
    ell(152, 610, 40, 55, (255, 235, 170))
    rect(52, 660, 252, 700, WOOD)
    # Shelf with jars, right background.
    rect(772, 330, 992, 348, WOOD_D)
    for i, (jx, col) in enumerate(((800, GOLD), (866, CORAL), (932, MINT))):
        rrect(jx, 252, jx + 48, 330, 10, col, outline=5)
        rect(jx - 4, 238, jx + 52, 254, WOOD_D)
        ell(jx + 24, 292, 13, 18, CREAM)
    # Hanging lamp, top right.
    line((884, 0), (884, 96), 6, INK)
    poly([(824, 168), (944, 168), (906, 96), (862, 96)], CORAL, outline=6)
    ell(884, 182, 26, 18, GOLD, outline=4)
    # Wooden floor.
    rect(0, 820, 1024, 1024, WOOD)
    for y in (872, 928, 984):
        rect(0, y, 1024, y + 5, WOOD_D)
    for x in range(40, 1024, 190):
        rect(x, 820, x + 5, 1024, WOOD_D)
    # Flour trail across the floor.
    ell(430, 930, 300, 42, FLOUR)
    ell(640, 962, 220, 34, FLOUR)
    speckle(1234567, 90, 120, 920, 850, 1000, FLOUR, 3.5)


def robot():
    # Stubby legs and big shoes.
    rrect(408, 812, 478, 902, 24, METAL_SH, outline=6)
    rrect(546, 812, 616, 902, 24, METAL_SH, outline=6)
    ell(438, 918, 72, 34, CORAL, outline=6)
    ell(586, 918, 72, 34, CORAL, outline=6)
    rect(380, 892, 496, 908, CREAM)
    rect(528, 892, 644, 908, CREAM)
    # Body: warm cream enamel, mint belly panel, brass buttons.
    rrect(322, 452, 702, 848, 86, METAL, outline=8)
    rrect(402, 560, 622, 800, 56, MINT, outline=6)
    for i, col in enumerate((CORAL, GOLD, TEAL_DARK)):
        ell(512, 612 + i * 62, 17, 17, col, outline=4)
    # Flour handprint on the belly, left of the buttons.
    ell(452, 700, 26, 32, FLOUR)
    for dx, dy in ((-30, -34), (-11, -44), (9, -45), (28, -36)):
        ell(452 + dx, 700 + dy, 9, 20, FLOUR)
    ell(578, 640, 34, 16, FLOUR)
    # Neck ring and ears.
    rect(462, 428, 562, 466, GOLD)
    ell(306, 352, 34, 52, CORAL, outline=6)
    ell(718, 352, 34, 52, CORAL, outline=6)
    ell(306, 352, 15, 28, GOLD)
    ell(718, 352, 15, 28, GOLD)
    # Head with dark teal face screen.
    rrect(318, 196, 706, 470, 96, METAL, outline=8)
    rrect(356, 232, 668, 436, 72, FACE, outline=5)
    # Closed happy eyes (proud arcs), raised brows, big smile.
    arc(438, 330, 46, 38, 200, 340, 13, EYE)
    arc(586, 330, 46, 38, 200, 340, 13, EYE)
    arc(438, 282, 50, 30, 215, 325, 9, GOLD)
    arc(586, 282, 50, 30, 215, 325, 9, GOLD)
    arc(512, 356, 62, 52, 25, 155, 13, EYE)
    ell(398, 386, 34, 20, PINK)
    ell(626, 386, 34, 20, PINK)
    # Flour splat on the cheek and forehead.
    ell(648, 262, 30, 18, FLOUR)
    ell(624, 246, 16, 12, FLOUR)
    ell(382, 252, 22, 13, FLOUR)
    # Chef hat, sliding to the robot's left.
    ell(430, 150, 108, 82, FLOUR, outline=7)
    ell(548, 122, 116, 92, FLOUR, outline=7)
    ell(636, 162, 78, 62, FLOUR, outline=7)
    poly([(356, 196), (680, 160), (688, 226), (364, 262)], FLOUR, outline=7)
    line((392, 238), (676, 202), 7, (226, 216, 196))
    ell(520, 108, 44, 22, FLOUR)
    speckle(777, 26, 360, 690, 60, 240, (240, 230, 210), 2.5)


def tray_and_loaf():
    # Arms hoisting the tray like a trophy.
    line((340, 560), (238, 690), 52, METAL_SH)
    line((340, 560), (238, 690), 40, METAL)
    line((684, 560), (786, 690), 52, METAL_SH)
    line((684, 560), (786, 690), 40, METAL)
    ell(232, 700, 42, 36, CORAL, outline=6)
    ell(792, 700, 42, 36, CORAL, outline=6)
    # The lopsided loaf: one huge risen dome on the left, a low
    # slumped lump on the right, joined by a leaning slope.
    poly([(292, 692), (300, 612), (560, 540), (736, 636), (742, 692)],
         LOAF)
    ell(648, 640, 102, 58, LOAF_D)          # slumped right lump
    ell(648, 628, 88, 46, LOAF)
    ell(438, 596, 156, 112, INK)            # dome outline pass
    ell(438, 596, 148, 104, LOAF)           # huge left dome
    ell(438, 576, 126, 82, LOAF_L)
    ell(420, 552, 88, 54, (255, 222, 150))
    rect(292, 668, 742, 694, LOAF)          # flat baked base
    line((292, 692), (742, 692), 8, INK)
    line((300, 640), (306, 690), 8, INK)
    line((736, 648), (740, 690), 8, INK)
    arc(648, 640, 102, 58, -30, 55, 8, INK)
    # Three brave score slashes across the dome.
    for (x, y) in ((372, 560), (452, 534), (528, 552)):
        line((x - 36, y + 18), (x + 36, y - 18), 16, CREAM)
        line((x - 36, y + 18), (x + 36, y - 18), 8, FLOUR)
    # One hopeful slash on the slumped side too.
    line((616, 640), (678, 618), 13, CREAM)
    # A few seeds and a flour dusting on top.
    speckle(4242, 30, 330, 720, 500, 660, FLOUR, 2.6)
    for (x, y) in ((420, 612), (520, 596), (612, 656), (356, 640)):
        ell(x, y, 10, 6, WOOD_D)
    # Short steam wisps just above the crust, clear of the face.
    for cx in (400, 510, 620):
        arc(cx, 478, 17, 24, 290, 110, 8, FLOUR)
    # Tray.
    poly([(196, 692), (828, 692), (772, 752), (252, 752)], GOLD, outline=7)
    rect(252, 738, 772, 752, (224, 150, 40))
    # Coral ribbon with the verdict.
    poly([(330, 786), (694, 786), (724, 822), (694, 858), (330, 858),
          (300, 822)], CORAL, outline=6)
    poly([(330, 786), (262, 766), (286, 822), (262, 878), (330, 858)],
         CORAL_D, outline=6)
    poly([(694, 786), (762, 766), (738, 822), (762, 878), (694, 858)],
         CORAL_D, outline=6)
    text(512, 800, "FIRST LOAF!", 6, CREAM)


def props():
    # Tipped flour sack, bottom left, spilling.
    poly([(96, 880), (128, 764), (238, 748), (268, 880)], CREAM, outline=7)
    poly([(128, 764), (238, 748), (252, 796), (140, 812)], (240, 222, 188),
         outline=5)
    ell(186, 836, 40, 28, GOLD, outline=4)
    ell(300, 906, 96, 30, FLOUR)
    ell(240, 884, 60, 24, FLOUR)
    # Bowl of eggs, bottom right.
    poly([(788, 872), (968, 872), (924, 946), (832, 946)], TEAL_DARK,
         outline=7)
    rect(788, 856, 968, 876, MINT)
    for (x, y) in ((838, 848), (888, 836), (932, 850)):
        ell(x, y, 27, 34, FLOUR, outline=5)
    # Rolling pin leaning by the sack.
    line((120, 970), (330, 1006), 34, WOOD)
    line((120, 970), (330, 1006), 24, (222, 170, 110))
    line((84, 962), (128, 970), 18, WOOD_D)
    line((322, 1004), (368, 1012), 18, WOOD_D)
    # Flour dust puffs in the air.
    for (x, y, r) in ((250, 470, 30), (292, 430, 20), (776, 452, 26),
                      (736, 410, 17), (180, 620, 22), (852, 620, 24)):
        ell(x, y, r, r * 0.72, FLOUR)
    speckle(999, 60, 60, 970, 120, 800, FLOUR, 2.2)


def render():
    background()
    robot()
    tray_and_loaf()
    props()


def write_png(path):
    raw = bytearray()
    for y in range(H):
        raw.append(0)
        for x in range(W):
            acc = [0, 0, 0]
            for dy in range(SS):
                base = ((y * SS + dy) * BW + x * SS) * 3
                for dx in range(SS):
                    i = base + dx * 3
                    acc[0] += buf[i]
                    acc[1] += buf[i + 1]
                    acc[2] += buf[i + 2]
            raw += bytes((acc[0] // 4, acc[1] // 4, acc[2] // 4))

    def chunk(kind, data):
        c = struct.pack(">I", len(data)) + kind + data
        return c + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)

    png = b"\x89PNG\r\n\x1a\n"
    png += chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
    png += chunk(b"IDAT", zlib.compress(bytes(raw), 9))
    png += chunk(b"IEND", b"")
    assert len(png) <= 1024 * 1024, len(png)
    parent = os.path.dirname(path)
    if parent:
        os.makedirs(parent, exist_ok=True)
    with open(path, "wb") as fh:
        fh.write(png)
    print(f"wrote {W}x{H} PNG, {len(png)} bytes to {path}")


def main():
    render()
    out = sys.argv[1] if len(sys.argv) > 1 else "/output/entry.png"
    write_png(out)


if __name__ == "__main__":
    main()
