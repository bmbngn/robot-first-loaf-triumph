#!/usr/bin/env python3
"""MY FIRST LOAF! -- a tiny flour-dusted robot on tiptoe, proudly
presenting a hilariously lopsided sourdough loaf like a trophy.

Design notes (v2, auto-resubmit after v1 scored 0.447):
  v1 staged a small robot in a busy bakery with a ribbon; at thumbnail
  size the joke (proud robot + lopsided loaf) was lost in the set.
  This version follows the top-games presentation findings: ONE huge
  saturated subject pair filling the frame, a single comic moment
  readable in two seconds, near-black kept to outlines only.

  The moment: the loaf rose like a leaning tower -- one giant dome,
  one slumped shoulder -- and the robot, flour handprint on its belly
  and chef hat sliding off, stands on tiptoe holding the tray as high
  as its stubby arms reach, eyes up, grinning, a tiny "1st" flag
  planted in the dome. Sunburst backdrop, no kitchen clutter.

Everything is drawn procedurally with a small supersampling rasterizer
(scanline polygons, ellipses, capsules, thick strokes, a hand-coded
bitmap font), downsampled to 1024x1024 and PNG-encoded with
zlib/struct. Standard library only, deterministic, well under 1 MiB.
"""
import math, os, struct, sys, zlib

SS = 2
W = H = 1024

def hx(s):
    return tuple(int(s[i:i+2], 16) for i in (1, 3, 5))

INK    = hx("#22304a")   # outline navy (only near-dark in frame)
TEAL   = hx("#12b5a5")   # saturated backdrop
TEAL_D = hx("#0a8f86")
CREAM  = hx("#fff3d6")
CORAL  = hx("#ff5d47")
GOLD   = hx("#ffb627")
CRUST  = hx("#d97b2f")
CRUST_D= hx("#a8541c")
CRUMB  = hx("#f7c873")
WHITE  = hx("#ffffff")
ROBOT  = hx("#fdf6e3")
ROBOT_D= hx("#e8d9b0")
PINK   = hx("#ff9d9d")
EYE    = hx("#1b2a44")

class Canvas:
    def __init__(self):
        self.w = W * SS
        self.px = bytearray(self.w * self.w * 3)
    def set(self, x, y, c):
        if 0 <= x < self.w and 0 <= y < self.w:
            i = (y * self.w + x) * 3
            self.px[i:i+3] = bytes(c)
    def fill(self, c):
        self.px[:] = bytes(c) * (self.w * self.w)
    def span(self, y, x0, x1, c):
        if y < 0 or y >= self.w:
            return
        x0 = max(0, x0); x1 = min(self.w - 1, x1)
        if x1 < x0:
            return
        i = (y * self.w + x0) * 3
        self.px[i:i + (x1 - x0 + 1) * 3] = bytes(c) * (x1 - x0 + 1)
    def poly(self, pts, c):
        pts = [(x * SS, y * SS) for x, y in pts]
        ys = [p[1] for p in pts]
        for y in range(max(0, int(min(ys))), min(self.w - 1, int(max(ys))) + 1):
            nodes = []
            for (x0, y0), (x1, y1) in zip(pts, pts[1:] + pts[:1]):
                if (y0 <= y < y1) or (y1 <= y < y0):
                    nodes.append(x0 + (y - y0) * (x1 - x0) / (y1 - y0))
            nodes.sort()
            for a, b in zip(nodes[::2], nodes[1::2]):
                self.span(y, int(math.ceil(a)), int(math.floor(b)), c)
    def ellipse(self, cx, cy, rx, ry, c, rot=0.0):
        ca, sa = math.cos(rot), math.sin(rot)
        R = max(rx, ry)
        for yy in range(int((cy - R) * SS), int((cy + R) * SS) + 1):
            y = yy / SS - cy
            # solve quadratic for x extent on this row
            A = (ca / rx) ** 2 + (sa / ry) ** 2
            B = 2 * y * ca * sa * (1 / rx**2 - 1 / ry**2)
            Cc = (y * sa / rx) ** 2 + (y * ca / ry) ** 2 - 1
            disc = B * B - 4 * A * Cc
            if disc < 0:
                continue
            sq = math.sqrt(disc)
            x0 = cx + (-B - sq) / (2 * A); x1 = cx + (-B + sq) / (2 * A)
            self.span(yy, int(math.ceil(x0 * SS)), int(math.floor(x1 * SS)), c)
    def circle(self, cx, cy, r, c):
        self.ellipse(cx, cy, r, r, c)
    def capsule(self, x0, y0, x1, y1, r, c):
        steps = max(2, int(math.hypot(x1 - x0, y1 - y0) / 3))
        for i in range(steps + 1):
            t = i / steps
            self.circle(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t, r, c)
    def stroke(self, pts, r, c, close=False):
        seq = pts + [pts[0]] if close else pts
        for a, b in zip(seq, seq[1:]):
            self.capsule(a[0], a[1], b[0], b[1], r, c)
    def arc(self, cx, cy, rx, ry, a0, a1, r, c):
        steps = max(8, int(abs(a1 - a0) * max(rx, ry) / 3))
        prev = None
        for i in range(steps + 1):
            a = a0 + (a1 - a0) * i / steps
            p = (cx + rx * math.cos(a), cy + ry * math.sin(a))
            if prev:
                self.capsule(prev[0], prev[1], p[0], p[1], r, c)
            prev = p
    def rrect(self, x, y, w, h, r, c):
        self.poly([(x + r, y), (x + w - r, y), (x + w, y + r), (x + w, y + h - r),
                   (x + w - r, y + h), (x + r, y + h), (x, y + h - r), (x, y + r)], c)
        for cx, cy in [(x + r, y + r), (x + w - r, y + r), (x + r, y + h - r), (x + w - r, y + h - r)]:
            self.circle(cx, cy, r, c)
        self.poly([(x + r, y), (x + w - r, y), (x + w - r, y + h), (x + r, y + h)], c)
        self.poly([(x, y + r), (x + w, y + r), (x + w, y + h - r), (x, y + h - r)], c)
    def blob(self, cx, cy, rx, ry, c, wob=0.08, seed=1, rot=0.0):
        pts = []
        for i in range(48):
            a = 2 * math.pi * i / 48
            k = 1 + wob * math.sin(3 * a + seed) + wob * 0.6 * math.sin(5 * a + seed * 2)
            x, y = rx * k * math.cos(a), ry * k * math.sin(a)
            ca, sa = math.cos(rot), math.sin(rot)
            pts.append((cx + x * ca - y * sa, cy + x * sa + y * ca))
        self.poly(pts, c)
        return pts
    def outlined_blob(self, cx, cy, rx, ry, c, ow=7, **kw):
        self.blob(cx, cy, rx + ow, ry + ow, INK, **kw)
        return self.blob(cx, cy, rx, ry, c, **kw)
    def outlined_ellipse(self, cx, cy, rx, ry, c, ow=7, rot=0.0):
        self.ellipse(cx, cy, rx + ow, ry + ow, INK, rot)
        self.ellipse(cx, cy, rx, ry, c, rot)

FONT = {
 'A': ["01110","10001","10001","11111","10001","10001","10001"],
 'F': ["11111","10000","10000","11110","10000","10000","10000"],
 'I': ["01110","00100","00100","00100","00100","00100","01110"],
 'L': ["10000","10000","10000","10000","10000","10000","11111"],
 'M': ["10001","11011","10101","10101","10001","10001","10001"],
 'O': ["01110","10001","10001","10001","10001","10001","01110"],
 'R': ["11110","10001","10001","11110","10100","10010","10001"],
 'S': ["01111","10000","10000","01110","00001","00001","11110"],
 'T': ["11111","00100","00100","00100","00100","00100","00100"],
 'Y': ["10001","10001","01010","00100","00100","00100","00100"],
 '!': ["00100","00100","00100","00100","00100","00000","00100"],
 '1': ["00100","01100","00100","00100","00100","00100","01110"],
 ' ': ["00000"] * 7,
}
def text(cv, s, cx, cy, scale, c, shadow=None):
    w = len(s) * 6 * scale - scale
    x = cx - w / 2; y = cy - 3.5 * scale
    for ch in s:
        glyph = FONT.get(ch, FONT[' '])
        for gy, row in enumerate(glyph):
            for gx, bit in enumerate(row):
                if bit == '1':
                    if shadow:
                        cv.rrect(x + gx * scale + scale * 0.35, y + gy * scale + scale * 0.35,
                                 scale, scale, scale * 0.3, shadow)
                    cv.rrect(x + gx * scale, y + gy * scale, scale, scale, scale * 0.3, c)
        x += 6 * scale
    return w

def star(cv, cx, cy, r, c):
    pts = []
    for i in range(8):
        a = math.pi / 4 * i - math.pi / 2
        rr = r if i % 2 == 0 else r * 0.32
        pts.append((cx + rr * math.cos(a), cy + rr * math.sin(a)))
    cv.poly(pts, c)

def handprint(cv, cx, cy, s, c):
    cv.ellipse(cx, cy + 14 * s, 20 * s, 24 * s, c)
    for dx, dy, ln in [(-24, -6, 26), (-9, -14, 34), (7, -15, 36), (22, -8, 28)]:
        cv.capsule(cx + dx * s, cy + dy * s, cx + dx * 1.15 * s, cy + (dy - ln) * s, 6.5 * s, c)
    cv.capsule(cx - 20 * s, cy + 16 * s, cx - 38 * s, cy + 2 * s, 6.5 * s, c)

def scene(cv):
    # --- saturated sunburst backdrop (no kitchen clutter) ---
    cv.fill(TEAL)
    cx, cy = 512, 430
    for i in range(24):
        if i % 2:
            continue
        a0 = 2 * math.pi * i / 24; a1 = 2 * math.pi * (i + 1) / 24
        cv.poly([(cx, cy),
                 (cx + 900 * math.cos(a0), cy + 900 * math.sin(a0)),
                 (cx + 900 * math.cos(a1), cy + 900 * math.sin(a1))], TEAL_D)
    cv.ellipse(512, 925, 450, 78, hx("#0d9c8e"))
    cv.ellipse(512, 918, 400, 62, CREAM)

    # sparkles celebrating the loaf
    for x, y, r in [(120, 130, 34), (905, 105, 40), (955, 330, 28),
                    (70, 380, 26), (180, 60, 22), (845, 520, 24)]:
        star(cv, x, y, r, GOLD)

    # --- arms first, routed OUTSIDE the head so the hoist reads ---
    for sx, ex, hx_ in [(405, 285, 300), (620, 740, 725)]:
        cv.capsule(sx, 815, ex, 690, 37, INK)
        cv.capsule(ex, 690, hx_, 535, 37, INK)
        cv.capsule(sx, 815, ex, 690, 28, ROBOT)
        cv.capsule(ex, 690, hx_, 535, 28, ROBOT)
        # flour smear on forearm
        cv.blob(ex + (14 if ex < 512 else -14), 625, 24, 38, WHITE, wob=0.25, seed=sx)

    # --- THE LOAF: leaning-tower dome + slumped shoulder drooping ---
    # slumped side first (low, right, spilling over the tray edge)
    cv.outlined_blob(745, 420, 185, 118, CRUST, ow=8, wob=0.05, seed=3, rot=0.22)
    cv.blob(770, 455, 130, 72, CRUMB, wob=0.06, seed=5, rot=0.22)
    # giant risen dome (high, left)
    cv.outlined_blob(470, 285, 285, 215, CRUST, ow=8, wob=0.04, seed=7, rot=-0.10)
    cv.blob(445, 255, 225, 160, hx("#e8933f"), wob=0.04, seed=7, rot=-0.10)
    cv.blob(400, 205, 140, 88, CRUMB, wob=0.05, seed=9, rot=-0.10)
    # scoring slashes on the dome (diagonal cuts, not a face)
    for dx, dy in [(-120, -20), (-15, -70), (95, -35)]:
        cv.capsule(470 + dx - 48, 285 + dy + 26, 470 + dx + 48, 285 + dy - 26, 13, CREAM)
        cv.capsule(470 + dx - 48, 285 + dy + 26, 470 + dx + 48, 285 + dy - 26, 6, CRUST_D)
    # flour dusting on crust
    for x, y, r in [(330, 150, 34), (560, 130, 26), (640, 260, 30), (760, 380, 24)]:
        cv.blob(x, y, r, r * 0.55, WHITE, wob=0.3, seed=x)
    # tiny victory flag planted in the dome
    cv.capsule(505, 95, 505, 215, 7, INK)
    cv.poly([(505, 92), (640, 122), (505, 158)], INK)
    cv.poly([(512, 100), (622, 122), (512, 148)], CORAL)
    text(cv, "1ST", 558, 124, 4.2, WHITE)

    # --- tray the robot is hoisting ---
    cv.poly([(205, 500), (855, 500), (800, 548), (260, 548)], INK)
    cv.poly([(222, 506), (838, 506), (792, 540), (268, 540)], hx("#c7d2e0"))
    cv.poly([(222, 506), (838, 506), (828, 518), (232, 518)], WHITE)
    # hands gripping the tray underside, clear of the head
    for hx_ in (300, 725):
        cv.outlined_ellipse(hx_, 540, 40, 30, ROBOT, ow=7)
        for fx in (-22, 0, 22):
            cv.arc(hx_ + fx, 528, 11, 13, math.radians(180), math.radians(360), 5, INK)
    # flour puffs escaping at the tray edges
    for x, y, r in [(215, 470, 34), (255, 440, 24), (845, 465, 30), (805, 435, 20)]:
        cv.blob(x, y, r, r * 0.8, WHITE, wob=0.22, seed=x)

    # --- robot head: huge, earnest, eyes up at the loaf ---
    # ear knobs
    for ex in (322, 702):
        cv.outlined_ellipse(ex, 665, 34, 44, CORAL, ow=7)
        cv.circle(ex, 665, 15, GOLD)
    cv.rrect(330, 525, 364, 285, 95, INK)
    cv.rrect(339, 534, 346, 267, 88, ROBOT)
    # face screen
    cv.rrect(378, 575, 268, 180, 70, INK)
    cv.rrect(387, 584, 250, 162, 62, hx("#2c4a73"))
    # eyes looking UP at the loaf, starry with pride
    for ex in (455, 570):
        cv.ellipse(ex, 650, 42, 52, WHITE)
        cv.circle(ex, 622, 24, EYE)
        cv.circle(ex + 9, 612, 9, WHITE)
        star(cv, ex - 13, 638, 10, GOLD)
    # proud open grin (dark mouth, white teeth strip, pink tongue)
    cv.ellipse(512, 712, 46, 34, hx("#7a2e2e"))
    cv.poly([(472, 692), (552, 692), (546, 710), (478, 710)], WHITE)
    cv.ellipse(512, 732, 28, 13, PINK)
    cv.arc(512, 700, 50, 38, math.radians(20), math.radians(160), 6, WHITE)
    # rosy cheeks + flour splat on the head corner
    cv.ellipse(408, 725, 30, 19, PINK)
    cv.ellipse(616, 725, 30, 19, PINK)
    cv.blob(655, 560, 42, 26, WHITE, wob=0.3, seed=4)
    cv.blob(372, 775, 36, 22, WHITE, wob=0.3, seed=6)

    # chef hat sliding off sideways, hanging by one corner
    cv.blob(300, 560, 78, 62, INK, wob=0.10, seed=2, rot=-0.5)
    cv.blob(300, 560, 70, 54, WHITE, wob=0.10, seed=2, rot=-0.5)
    cv.blob(262, 512, 52, 44, INK, wob=0.12, seed=8)
    cv.blob(262, 512, 44, 36, WHITE, wob=0.12, seed=8)
    cv.capsule(330, 600, 385, 545, 17, INK)
    cv.capsule(330, 600, 385, 545, 11, hx("#dfe9f5"))

    # --- body: coral apron, flour handprint, tiptoe feet ---
    cv.rrect(392, 795, 240, 140, 55, INK)
    cv.rrect(401, 804, 222, 122, 48, ROBOT)
    cv.poly([(445, 804), (580, 804), (600, 926), (425, 926)], CORAL)
    cv.poly([(445, 804), (580, 804), (586, 845), (439, 845)], hx("#ff7a63"))
    handprint(cv, 512, 885, 0.95, WHITE)
    # stubby legs on tiptoe, wobbling with effort
    for lx, tilt in [(455, -14), (570, 14)]:
        cv.capsule(lx, 925, lx + tilt, 962, 21, INK)
        cv.capsule(lx, 925, lx + tilt, 962, 14, ROBOT_D)
        cv.outlined_ellipse(lx + tilt + (18 if tilt > 0 else -18), 968, 42, 17,
                            CORAL, ow=6, rot=math.radians(18 if tilt > 0 else -18))
    # wobble lines
    for x, y in [(345, 900), (680, 900)]:
        cv.arc(x, y, 34, 52, math.radians(110), math.radians(250) if x < 512
               else math.radians(-70), 6, WHITE)

    # falling flour motes
    for x, y, r in [(150, 620, 9), (880, 640, 10), (120, 780, 8), (910, 810, 9),
                    (250, 700, 7), (790, 730, 7), (180, 300, 8), (940, 200, 8)]:
        cv.circle(x, y, r, WHITE)

    # --- caption banner ---
    cv.poly([(0, 1024), (0, 958), (1024, 958), (1024, 1024)], CORAL)
    cv.poly([(0, 958), (1024, 958), (1024, 966), (0, 966)], GOLD)
    text(cv, "MY FIRST LOAF!", 512, 994, 5.0, WHITE, shadow=INK)

def write_png(cv, path):
    n = W
    raw = bytearray()
    px = cv.px; w2 = cv.w
    for y in range(n):
        raw.append(0)
        row0 = (2 * y) * w2 * 3; row1 = (2 * y + 1) * w2 * 3
        for x in range(n):
            i0 = row0 + 6 * x; i1 = row1 + 6 * x
            for ch in range(3):
                raw.append((px[i0+ch] + px[i0+3+ch] + px[i1+ch] + px[i1+3+ch] + 2) // 4)
    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xffffffff)
    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", n, n, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
           + chunk(b"IEND", b""))
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "wb") as f:
        f.write(png)
    return len(png)

def main():
    out = sys.argv[1] if len(sys.argv) > 1 else "/output/entry.png"
    cv = Canvas()
    scene(cv)
    size = write_png(cv, out)
    print(f"wrote {out}: {W}x{W}, {size} bytes")

if __name__ == "__main__":
    main()
