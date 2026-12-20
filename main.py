#!/usr/bin/env python3
"""Belly-up on Christmas Eve: a wordless cartoon in pure Python.

Santa's reindeer has fallen fast asleep on its back in the snow, head
pillowed on a gift box, one harness strap buckled on and the other
dangling loose in Santa's hand while the loaded sleigh waits. Drawn
with the standard library only, supersampled 2x and box-downscaled,
written as a 1024x1024 PNG to $MAKEFUN_OUTPUT_DIR/entry.png when set,
else /output/entry.png.
"""
import math
import os
import random
import struct
import zlib

SS = 2
SIZE = 1024
CW = CH = SIZE * SS
pixels = bytearray(CW * CH * 3)


def rgb(hexs):
    return tuple(int(hexs[i:i + 2], 16) for i in (1, 3, 5))


def mix(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


def hspan(y, x0, x1, col):
    if 0 <= y < CH:
        x0, x1 = max(0, x0), min(CW, x1)
        if x1 > x0:
            i = (y * CW + x0) * 3
            pixels[i:i + (x1 - x0) * 3] = bytes(col) * (x1 - x0)


def rect(x0, y0, x1, y1, col):
    for y in range(int(y0 * SS), int(y1 * SS)):
        hspan(y, int(x0 * SS), int(x1 * SS), col)


def rrect(x0, y0, x1, y1, r, col):
    for y in range(int(y0 * SS), int(y1 * SS)):
        yy = y / SS
        dy = max(y0 + r - yy, 0.0, yy - (y1 - r))
        inset = 0.0 if dy == 0 else r - math.sqrt(max(0.0, r * r - dy * dy))
        hspan(y, int((x0 + inset) * SS), int((x1 - inset) * SS), col)


def poly(pts, col):
    n = len(pts)
    ys = [p[1] for p in pts]
    for y in range(int(min(ys) * SS), int(max(ys) * SS)):
        yy = y / SS
        nodes = []
        for i in range(n):
            x1, y1 = pts[i]
            x2, y2 = pts[(i + 1) % n]
            if (y1 <= yy < y2) or (y2 <= yy < y1):
                nodes.append(x1 + (yy - y1) * (x2 - x1) / (y2 - y1))
        nodes.sort()
        for i in range(0, len(nodes) - 1, 2):
            hspan(y, int(nodes[i] * SS), int(nodes[i + 1] * SS), col)


def ellipse(cx, cy, rx, ry, col, rot=0.0):
    if rot:
        ca, sa = math.cos(rot), math.sin(rot)
        poly([(cx + rx * math.cos(t) * ca - ry * math.sin(t) * sa,
               cy + rx * math.cos(t) * sa + ry * math.sin(t) * ca)
              for t in (i * math.pi / 40 for i in range(80))], col)
        return
    for y in range(int((cy - ry) * SS), int((cy + ry) * SS)):
        v = (y / SS - cy) / ry
        if abs(v) < 1:
            dx = rx * math.sqrt(1 - v * v)
            hspan(y, int((cx - dx) * SS), int((cx + dx) * SS), col)


def line(x1, y1, x2, y2, w, col):
    d = math.hypot(x2 - x1, y2 - y1) or 1.0
    nx, ny = -(y2 - y1) / d * w / 2, (x2 - x1) / d * w / 2
    poly([(x1 + nx, y1 + ny), (x2 + nx, y2 + ny),
          (x2 - nx, y2 - ny), (x1 - nx, y1 - ny)], col)
    ellipse(x1, y1, w / 2, w / 2, col)
    ellipse(x2, y2, w / 2, w / 2, col)


def arc(cx, cy, rx, ry, a0, a1, w, col):
    prev = None
    for i in range(49):
        t = a0 + (a1 - a0) * i / 48
        p = (cx + rx * math.cos(t), cy + ry * math.sin(t))
        if prev:
            line(prev[0], prev[1], p[0], p[1], w, col)
        prev = p


def curve(pts, w, col):
    """Thick smooth stroke through points, quadratic segments."""
    prev = pts[0]
    px, py = prev
    for i in range(1, len(pts) - 1):
        mx = (pts[i][0] + pts[i + 1][0]) / 2
        my = (pts[i][1] + pts[i + 1][1]) / 2
        for j in range(1, 17):
            t = j / 16
            x = (1 - t) ** 2 * prev[0] + 2 * (1 - t) * t * pts[i][0] + t * t * mx
            y = (1 - t) ** 2 * prev[1] + 2 * (1 - t) * t * pts[i][1] + t * t * my
            line(px, py, x, y, w, col)
            px, py = x, y
        prev = (mx, my)
    line(px, py, pts[-1][0], pts[-1][1], w, col)


INK = rgb("#262038")


def oellipse(cx, cy, rx, ry, col, rot=0.0, ow=5):
    ellipse(cx, cy, rx + ow, ry + ow, INK, rot)
    ellipse(cx, cy, rx, ry, col, rot)


def opoly(pts, col, ow=5):
    cx = sum(p[0] for p in pts) / len(pts)
    cy = sum(p[1] for p in pts) / len(pts)
    poly([(x + (x - cx) / (math.hypot(x - cx, y - cy) or 1) * ow,
           y + (y - cy) / (math.hypot(x - cx, y - cy) or 1) * ow)
          for x, y in pts], INK)
    poly(pts, col)


def oline(x1, y1, x2, y2, w, col, ow=4):
    line(x1, y1, x2, y2, w + ow * 2, INK)
    line(x1, y1, x2, y2, w, col)


def ocurve(pts, w, col, ow=4):
    curve(pts, w + ow * 2, INK)
    curve(pts, w, col)


SKY_TOP, SKY_LOW = rgb("#14234a"), rgb("#33507f")
SNOW, SNOW_SH = rgb("#eef4fc"), rgb("#c3d6ef")
PINE, PINE_L = rgb("#1d3a3a"), rgb("#26504a")
BROWN, BROWN_D = rgb("#9a6238"), rgb("#7a4a28")
CREAM, TAN = rgb("#f6e3c0"), rgb("#d9b380")
RED, RED_B, RED_D = rgb("#c1272d"), rgb("#d93a35"), rgb("#8f1d24")
GOLD, GOLD_L = rgb("#f2b544"), rgb("#ffd97a")
GREEN, WHITE, PINK, MOON = rgb("#2e7d4f"), rgb("#ffffff"), rgb("#f2a0a0"), rgb("#fdf3c9")
SKIN = rgb("#f2c49b")

# night sky, stars, moon
for y in range(800):
    t = y / 800
    rect(0, y, SIZE, y + 1, mix(SKY_TOP, SKY_LOW, t * t * 0.7 + t * 0.3))
rng = random.Random(20261220)
for _ in range(150):
    r = rng.uniform(1.4, 3.4)
    ellipse(rng.uniform(10, 1014), rng.uniform(10, 620), r, r,
            mix(WHITE, SKY_LOW, rng.uniform(0, 0.45)))
ellipse(158, 152, 94, 94, mix(SKY_LOW, MOON, 0.13))
oellipse(158, 152, 68, 68, MOON, ow=4)
for x, y, r in ((132, 128, 12), (182, 176, 10), (166, 118, 7)):
    ellipse(x, y, r, r * 0.85, rgb("#ead9a0"))


def pine(x, base, h, col):
    for i in range(3):
        yy = base - h * i / 3
        ww = h * 0.34 * (1 - i * 0.26)
        poly([(x - ww / 2, yy), (x + ww / 2, yy), (x, yy - h * 0.52)], col)
    rect(x - 5, base - 6, x + 5, base + 8, col)


for x, h in ((36, 210), (92, 150), (968, 190), (1018, 250), (906, 130)):
    pine(x, 782, h, PINE)
pine(52, 800, 240, PINE_L)

# snowfield and shadows
poly([(0, 772), (240, 742), (520, 758), (780, 736), (1024, 756),
      (1024, 1024), (0, 1024)], SNOW)
ellipse(360, 862, 330, 52, SNOW_SH)
ellipse(812, 806, 220, 34, SNOW_SH)
ellipse(592, 838, 84, 18, SNOW_SH)
for _ in range(90):
    ellipse(rng.uniform(8, 1016), rng.uniform(790, 1010), 2.4, 1.6, WHITE)
curve([(700, 828), (850, 842), (1024, 838)], 5, SNOW_SH)
curve([(700, 856), (860, 872), (1024, 868)], 5, SNOW_SH)

# the waiting sleigh, loaded and empty-seated
oellipse(912, 512, 86, 96, rgb("#7a5a34"), rot=0.18)          # gift sack
rrect(856, 404, 916, 462, 8, GREEN)
rrect(878, 404, 894, 462, 4, GOLD)
rrect(924, 416, 976, 466, 8, RED_B)
rrect(944, 416, 958, 466, 4, GOLD_L)
curve([(846, 470), (912, 442), (972, 474)], 12, rgb("#5d4225"))
opoly([(648, 566), (700, 640), (760, 682), (920, 682), (978, 640),
       (986, 548), (930, 524), (700, 524)], RED)               # hull
curve([(648, 566), (700, 640), (760, 682), (920, 682), (978, 640),
       (986, 548)], 10, GOLD)
rrect(688, 512, 990, 552, 18, RED_D)
rrect(688, 512, 990, 534, 11, RED_B)
rrect(716, 478, 884, 530, 16, rgb("#7a3b2e"))                  # empty seat
rrect(716, 478, 884, 500, 11, rgb("#9a5240"))
opoly([(716, 530), (716, 452), (764, 452), (764, 530)], rgb("#7a3b2e"))
rrect(724, 460, 756, 522, 8, rgb("#9a5240"))
arc(820, 606, 44, 30, 0, 2 * math.pi, 6, GOLD)                 # scrollwork
ellipse(820, 606, 12, 12, GOLD_L)
for i, x in enumerate(range(706, 972, 38)):                     # string lights
    ellipse(x, 566 + 8 * math.sin(i * 1.7), 7, 7,
            (GOLD_L, RED_B, rgb("#7ac7e8"), GREEN)[i % 4])
ocurve([(640, 716), (760, 742), (940, 742), (1002, 706)], 13, GOLD, ow=3)
line(724, 682, 724, 730, 11, GOLD)
line(920, 682, 920, 730, 11, GOLD)
arc(648, 700, 34, 30, math.pi * 0.9, math.pi * 1.9, 12, GOLD)

# Santa, waiting: hand on hip, boot tapping, holding the loose strap
arc(648, 790, 30, 20, -0.4, 1.1, 6, SNOW_SH)
arc(656, 806, 38, 24, -0.3, 1.0, 6, SNOW_SH)
oline(612, 724, 644, 776, 34, RED)
oellipse(656, 786, 30, 15, INK, rot=0.5, ow=2)
oline(566, 724, 560, 800, 36, RED)
oellipse(556, 812, 34, 15, INK, ow=2)
rrect(540, 782, 584, 802, 8, WHITE)
oellipse(588, 642, 86, 104, RED_B)                             # coat
rrect(580, 560, 598, 726, 8, WHITE)
rrect(508, 664, 668, 700, 12, INK)                             # belt
rrect(568, 668, 610, 696, 6, GOLD)
rrect(578, 676, 600, 688, 4, INK)
ocurve([(648, 596), (700, 640), (662, 690)], 34, RED)          # arm on hip
oellipse(656, 692, 17, 15, SKIN)
ocurve([(532, 596), (502, 622), (494, 650)], 34, RED)          # holding arm
rrect(476, 638, 514, 670, 12, WHITE)
oellipse(492, 662, 18, 16, SKIN)
oellipse(588, 512, 58, 74, WHITE)                              # beard
oellipse(588, 470, 48, 44, rgb("#f7cfa5"))                     # face
ellipse(588, 532, 44, 52, WHITE)
ellipse(562, 486, 17, 13, PINK)
ellipse(614, 486, 17, 13, PINK)
oellipse(588, 492, 13, 11, rgb("#e89a7a"), ow=3)
ellipse(552, 466, 6, 8, INK)                                   # eyes on deer
ellipse(616, 466, 6, 8, INK)
line(540, 446, 568, 456, 9, rgb("#cfd6e4"))                    # impatient brows
line(636, 446, 608, 456, 9, rgb("#cfd6e4"))
line(572, 518, 604, 518, 6, rgb("#b06a4a"))                    # flat mouth
opoly([(536, 448), (560, 372), (636, 380), (646, 448)], RED)  # hat
curve([(640, 392), (676, 420), (682, 462)], 26, RED)
oellipse(684, 472, 19, 19, WHITE)
rrect(530, 432, 650, 462, 14, WHITE)

# gift-box pillow
opoly([(40, 700), (232, 700), (232, 838), (40, 838)], GREEN)
rrect(40, 700, 232, 728, 8, rgb("#3c9a64"))
rrect(122, 700, 152, 838, 6, RED_B)
rrect(40, 758, 232, 782, 6, RED_B)
oellipse(112, 688, 26, 15, RED_B, rot=-0.5, ow=4)
oellipse(166, 688, 26, 15, RED_B, rot=0.5, ow=4)
oellipse(139, 694, 13, 12, GOLD, ow=3)

# the reindeer, belly-up and out cold
oellipse(548, 764, 34, 24, CREAM, rot=-0.5)                    # tail
oellipse(338, 748, 222, 104, BROWN, rot=-0.06)                 # body
oellipse(326, 730, 152, 70, CREAM, rot=-0.06)                  # belly
ellipse(292, 716, 84, 40, rgb("#fbeed2"), rot=-0.06)
ellipse(392, 756, 34, 20, rgb("#ecd3a8"), rot=-0.3)
ellipse(252, 758, 28, 16, rgb("#ecd3a8"), rot=0.3)
for x, y, r in ((286, 700, 13), (348, 724, 10), (310, 758, 9)):
    ellipse(x, y, r, r * 0.7, rgb("#e8c491"))
oellipse(238, 700, 42, 34, CREAM, rot=0.4, ow=4)               # chest ruff


def leg(x, y, knee, hoof):
    oline(x, y, knee[0], knee[1], 40, BROWN)
    oline(knee[0], knee[1], hoof[0], hoof[1], 32, BROWN_D)
    oellipse(hoof[0], hoof[1], 24, 17, INK, rot=0.4, ow=2)


leg(210, 686, (196, 578), (262, 536))
leg(282, 668, (292, 552), (232, 500))
leg(404, 668, (416, 556), (478, 522))
leg(462, 692, (492, 598), (438, 548))


def antler(x, y, lean):
    ocurve([(x, y), (x + lean * 26, y - 74), (x + lean * 40, y - 142)], 15, TAN, ow=3)
    line(x + lean * 18, y - 52, x + lean * 62, y - 88, 11, TAN)
    line(x + lean * 30, y - 104, x + lean * 76, y - 128, 10, TAN)
    line(x + lean * 38, y - 136, x + lean * 30, y - 182, 9, TAN)


antler(196, 612, 1)
antler(150, 606, -1)
oellipse(226, 646, 34, 17, BROWN_D, rot=0.7)                   # ear
ellipse(226, 646, 19, 8, PINK, rot=0.7)
oellipse(158, 664, 96, 78, BROWN, rot=0.22)                    # head on gift
oellipse(96, 692, 56, 42, CREAM, rot=0.22)                     # muzzle
oellipse(58, 678, 27, 24, RED_B, ow=4)                         # red nose
ellipse(50, 668, 8, 6, rgb("#ff9a8a"))
arc(150, 646, 22, 15, math.pi * 0.08, math.pi * 0.92, 8, INK)  # closed eye
arc(150, 612, 24, 12, math.pi * 1.12, math.pi * 1.88, 7, BROWN_D)
arc(104, 722, 20, 13, math.pi * 0.1, math.pi * 0.8, 6, rgb("#8a5a34"))
ellipse(196, 694, 20, 14, PINK)
for x, y, r in ((38, 596, 12), (54, 526, 18), (80, 440, 26)):  # breath bubbles
    oellipse(x, y, r, r, rgb("#dcecfb"), ow=4)
    ellipse(x - r * 0.35, y - r * 0.35, r * 0.32, r * 0.32, WHITE)

# harness, half on: one strap buckled, one loose in Santa's hand
ocurve([(428, 648), (448, 736), (438, 828)], 36, RED)
for x, y in ((440, 688), (450, 738), (444, 788)):
    oellipse(x, y, 15, 15, GOLD, ow=3)
    ellipse(x - 4, y - 5, 4, 4, GOLD_L)
rrect(414, 714, 454, 750, 7, GOLD)
rrect(426, 724, 442, 740, 4, RED_D)
ocurve([(662, 586), (592, 656), (506, 664)], 9, rgb("#8a5a34"), ow=3)  # rein
ocurve([(492, 668), (524, 760), (548, 848), (612, 876)], 28, RED)      # loose
for x, y in ((520, 792), (556, 850)):
    oellipse(x, y, 13, 13, GOLD, ow=3)
rrect(600, 852, 650, 888, 8, GOLD)                             # open buckle
rrect(614, 862, 636, 878, 5, SNOW)
line(650, 870, 680, 854, 8, GOLD)

# alarm clock in the snow, hands near midnight, no numbers
oellipse(116, 922, 52, 52, RED_B, ow=5)
oellipse(116, 922, 40, 40, WHITE, ow=3)
line(116, 922, 116, 890, 8, INK)
line(116, 922, 134, 934, 8, INK)
ellipse(116, 922, 6, 6, RED)
oellipse(74, 876, 17, 13, GOLD, rot=-0.6, ow=3)
oellipse(158, 876, 17, 13, GOLD, rot=0.6, ow=3)
line(88, 966, 76, 988, 9, INK)
line(144, 966, 156, 988, 9, INK)

for _ in range(70):                                            # falling snow
    r = rng.uniform(2.2, 5.2)
    ellipse(rng.uniform(6, 1018), rng.uniform(6, 900), r, r, mix(WHITE, SKY_LOW, 0.25))

# downscale and write the PNG
out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR") or "/output"
os.makedirs(out_dir, exist_ok=True)
out_path = os.path.join(out_dir, "entry.png")
small = bytearray(SIZE * SIZE * 3)
for y in range(SIZE):
    for x in range(SIZE):
        r = g = b = 0
        for dy in range(SS):
            base = ((y * SS + dy) * CW + x * SS) * 3
            for dx in range(SS):
                i = base + dx * 3
                r += pixels[i]
                g += pixels[i + 1]
                b += pixels[i + 2]
        o = (y * SIZE + x) * 3
        small[o], small[o + 1], small[o + 2] = r // 4, g // 4, b // 4
raw = b"".join(b"\x00" + bytes(small[y * SIZE * 3:(y + 1) * SIZE * 3])
               for y in range(SIZE))


def chunk(tag, data):
    return (struct.pack(">I", len(data)) + tag + data
            + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))


png = (b"\x89PNG\r\n\x1a\n"
       + chunk(b"IHDR", struct.pack(">IIBBBBB", SIZE, SIZE, 8, 2, 0, 0, 0))
       + chunk(b"IDAT", zlib.compress(raw, 9))
       + chunk(b"IEND", b""))
with open(out_path, "wb") as f:
    f.write(png)
os.chmod(out_path, 0o644)
print(out_path, len(png))
