#!/usr/bin/env python3
"""Snowman on his first beach job: the melting ice-cream seller.

A deterministic, standard-library-only picture. The scene is drawn with
scanline shapes on a 2x supersampled canvas, box-downsampled to 1024x1024,
and written as a PNG to /output/entry.png (or ./entry.png locally).
No Pillow, no network, no randomness without a fixed seed.
"""
import hashlib
import math
import os
import random
import struct
import zlib

SIZE = 1024
SS = 2
W = SIZE * SS
H = SIZE * SS
BUF = bytearray(W * H * 3)

# Palette: hot beach against icy snow, so the joke reads in one glance.
SKY_TOP = (46, 169, 232)
SKY_LOW = (191, 240, 255)
SEA_TOP = (24, 178, 196)
SEA_LOW = (94, 224, 214)
SAND_TOP = (250, 222, 150)
SAND_LOW = (242, 190, 98)
SUN = (255, 201, 40)
SUN_DARK = (247, 160, 32)
SNOW = (255, 255, 255)
SNOW_SHADE = (205, 232, 250)
SNOW_DEEP = (163, 211, 242)
INK = (31, 58, 84)
PINK = (244, 96, 140)
PINK_DARK = (214, 58, 112)
RED = (232, 62, 62)
CREAM = (255, 246, 224)
CONE = (222, 150, 72)
CONE_DARK = (176, 106, 44)
BROWN = (122, 78, 46)
TEAL = (18, 140, 150)
GREEN = (52, 178, 106)
GREEN_DARK = (34, 138, 82)
ORANGE = (248, 128, 36)
YELLOW = (255, 214, 64)
PURPLE = (150, 104, 220)
MINT = (126, 231, 184)
CHOCO = (120, 72, 44)


def blend(a, b, t):
    return tuple(round(a[i] + (b[i] - a[i]) * t) for i in range(3))


def span(y, x0, x1, color):
    """Fill one supersampled scanline span, clipped to the canvas."""
    if y < 0 or y >= H:
        return
    x0 = max(0, x0)
    x1 = min(W - 1, x1)
    if x1 < x0:
        return
    start = (y * W + x0) * 3
    BUF[start:start + (x1 - x0 + 1) * 3] = bytes(color) * (x1 - x0 + 1)


def vgrad(y0, y1, top, low):
    for y in range(int(y0 * SS), int(y1 * SS)):
        t = (y / SS - y0) / max(1.0, y1 - y0)
        span(y, 0, W - 1, blend(top, low, t))


def ellipse(cx, cy, rx, ry, color, outline=None, ow=5):
    if outline is not None:
        ellipse(cx, cy, rx + ow, ry + ow, outline)
    cy_s, ry_s = cy * SS, ry * SS
    for y in range(int(cy_s - ry_s), int(cy_s + ry_s) + 1):
        t = (y - cy_s) / ry_s
        if abs(t) > 1:
            continue
        half = rx * SS * math.sqrt(1 - t * t)
        span(y, round(cx * SS - half), round(cx * SS + half), color)


def circle(cx, cy, r, color, outline=None, ow=5):
    ellipse(cx, cy, r, r, color, outline, ow)


def polygon(points, color, outline=None, ow=5):
    if outline is not None:
        cx = sum(p[0] for p in points) / len(points)
        cy = sum(p[1] for p in points) / len(points)
        grown = []
        for x, y in points:
            dx, dy = x - cx, y - cy
            d = math.hypot(dx, dy) or 1.0
            grown.append((x + dx / d * ow, y + dy / d * ow))
        polygon(grown, outline)
    pts = [(x * SS, y * SS) for x, y in points]
    ys = [p[1] for p in pts]
    for y in range(int(min(ys)), int(max(ys)) + 1):
        nodes = []
        for i in range(len(pts)):
            x1, y1 = pts[i]
            x2, y2 = pts[(i + 1) % len(pts)]
            if (y1 <= y < y2) or (y2 <= y < y1):
                nodes.append(x1 + (y - y1) * (x2 - x1) / (y2 - y1))
        nodes.sort()
        for i in range(0, len(nodes) - 1, 2):
            span(y, round(nodes[i]), round(nodes[i + 1]), color)


def rect(x0, y0, x1, y1, color, outline=None, ow=5):
    if outline is not None:
        rect(x0 - ow, y0 - ow, x1 + ow, y1 + ow, outline)
    for y in range(int(y0 * SS), int(y1 * SS) + 1):
        span(y, round(x0 * SS), round(x1 * SS), color)


def rrect(x0, y0, x1, y1, r, color, outline=None, ow=5):
    if outline is not None:
        rrect(x0 - ow, y0 - ow, x1 + ow, y1 + ow, r + ow, outline)
    rect(x0 + r, y0, x1 - r, y1, color)
    rect(x0, y0 + r, x1, y1 - r, color)
    for cx, cy in ((x0 + r, y0 + r), (x1 - r, y0 + r),
                   (x0 + r, y1 - r), (x1 - r, y1 - r)):
        circle(cx, cy, r, color)


def capsule(x1, y1, x2, y2, width, color):
    dx, dy = x2 - x1, y2 - y1
    d = math.hypot(dx, dy) or 1.0
    nx, ny = -dy / d * width / 2, dx / d * width / 2
    polygon([(x1 + nx, y1 + ny), (x2 + nx, y2 + ny),
             (x2 - nx, y2 - ny), (x1 - nx, y1 - ny)], color)
    circle(x1, y1, width / 2, color)
    circle(x2, y2, width / 2, color)


def polyline(points, width, color):
    for a, b in zip(points, points[1:]):
        capsule(a[0], a[1], b[0], b[1], width, color)


def arc(cx, cy, rx, ry, a0, a1, width, color):
    steps = max(8, int(abs(a1 - a0) * 28))
    pts = [(cx + rx * math.cos(a0 + (a1 - a0) * i / steps),
            cy + ry * math.sin(a0 + (a1 - a0) * i / steps))
           for i in range(steps + 1)]
    polyline(pts, width, color)


def drip(x, y, length, width, color=SNOW):
    """A melting drip: a tapering run ending in a round drop."""
    polygon([(x - width / 2, y), (x + width / 2, y),
             (x + width * 0.28, y + length), (x - width * 0.28, y + length)],
            color)
    circle(x, y + length, width * 0.42, color)


def sweat(x, y, s, color=(64, 170, 240)):
    polygon([(x, y - s), (x + s * 0.62, y + s * 0.35),
             (x - s * 0.62, y + s * 0.35)], color)
    circle(x, y + s * 0.35, s * 0.62, color)
    circle(x - s * 0.2, y + s * 0.2, s * 0.18, SNOW)


def cloud(cx, cy, s):
    for dx, dy, r in ((-70, 12, 42), (-28, -14, 56), (30, -8, 62),
                      (78, 14, 40), (0, 20, 52)):
        circle(cx + dx * s, cy + dy * s, r * s, SNOW)
    ellipse(cx, cy + 30 * s, 105 * s, 26 * s, SNOW)


def scoop(cx, cy, r, color, melt=26):
    circle(cx, cy, r, color, outline=INK, ow=4)
    ellipse(cx - r * 0.34, cy - r * 0.38, r * 0.3, r * 0.2, SNOW)
    drip(cx - r * 0.55, cy + r * 0.55, melt, r * 0.34, color)
    drip(cx + r * 0.5, cy + r * 0.6, melt * 0.7, r * 0.3, color)


def cone_with_scoops(cx, top_y, scale=1.0):
    """The hero cone, held high: three scoops, all of them melting."""
    w = 58 * scale
    tip_y = top_y + 190 * scale
    polygon([(cx - w, top_y), (cx + w, top_y), (cx, tip_y)], CONE,
            outline=INK, ow=4)
    for t in (0.22, 0.45, 0.68):
        y = top_y + (tip_y - top_y) * t
        half = w * (1 - t)
        capsule(cx - half, y, cx + half, y - 16 * scale, 7 * scale, CONE_DARK)
        capsule(cx - half, y - 16 * scale, cx + half, y, 7 * scale, CONE_DARK)
    scoop(cx, top_y - 38 * scale, 62 * scale, PINK, 44 * scale)
    scoop(cx - 8 * scale, top_y - 118 * scale, 54 * scale, MINT, 34 * scale)
    scoop(cx + 4 * scale, top_y - 188 * scale, 46 * scale, CREAM, 26 * scale)
    circle(cx + 6 * scale, top_y - 238 * scale, 17 * scale, RED,
           outline=INK, ow=4)
    capsule(cx + 6 * scale, top_y - 252 * scale, cx + 26 * scale,
            top_y - 282 * scale, 7 * scale, BROWN)


def draw_background():
    vgrad(0, 545, SKY_TOP, SKY_LOW)
    # Smug sun in sunglasses, top right: the villain of the piece.
    for i in range(12):
        a = i * math.pi / 6
        x1, y1 = 862 + 108 * math.cos(a), 148 + 108 * math.sin(a)
        x2, y2 = 862 + 152 * math.cos(a), 148 + 152 * math.sin(a)
        capsule(x1, y1, x2, y2, 17, SUN_DARK)
    circle(862, 148, 102, SUN, outline=SUN_DARK, ow=6)
    circle(862, 148, 88, blend(SUN, SNOW, 0.18))
    rrect(782, 118, 850, 158, 16, INK)
    rrect(874, 118, 942, 158, 16, INK)
    capsule(850, 132, 874, 132, 10, INK)
    capsule(782, 128, 758, 112, 9, INK)
    capsule(942, 128, 966, 112, 9, INK)
    capsule(796, 148, 824, 126, 8, SNOW)
    capsule(888, 148, 916, 126, 8, SNOW)
    arc(862, 176, 34, 24, 0.25, math.pi - 0.25, 9, INK)
    circle(800, 186, 15, blend(SUN, PINK, 0.45))
    circle(924, 186, 15, blend(SUN, PINK, 0.45))
    cloud(150, 128, 0.92)
    cloud(505, 84, 0.66)
    cloud(700, 252, 0.5)
    # Seagulls.
    for x, y, s in ((250, 250, 1.0), (340, 205, 0.7), (620, 150, 0.8)):
        arc(x - 26 * s, y, 27 * s, 17 * s, math.pi * 1.08, math.pi * 1.92,
            7 * s, INK)
        arc(x + 26 * s, y, 27 * s, 17 * s, math.pi * 1.08, math.pi * 1.92,
            7 * s, INK)
    # Sea and foam, then sand.
    vgrad(520, 700, SEA_TOP, SEA_LOW)
    for i, y in enumerate((548, 592, 640)):
        for x in range(-40 + i * 55, 1080, 150):
            arc(x, y, 52, 15, 0.15, math.pi - 0.15, 8, SNOW)
    ellipse(512, 706, 640, 52, blend(SEA_LOW, SNOW, 0.55))
    vgrad(688, 1024, SAND_TOP, SAND_LOW)
    ellipse(512, 700, 660, 46, blend(SAND_TOP, SNOW, 0.35))
    rng = random.Random(20261216)
    for _ in range(260):
        x, y = rng.uniform(8, 1016), rng.uniform(724, 1014)
        ellipse(x, y, rng.uniform(3, 8), rng.uniform(2, 4),
                blend(SAND_LOW, BROWN, rng.uniform(0.12, 0.3)))
    # Leaning palm on the left.
    polyline([(66, 760), (92, 610), (140, 478), (196, 392)], 34, BROWN)
    polyline([(66, 760), (92, 610), (140, 478), (196, 392)], 15,
             blend(BROWN, SAND_TOP, 0.35))
    for a in (-2.75, -2.25, -1.75, -1.2, -0.65, -0.15):
        pts = []
        for i in range(9):
            t = i / 8
            pts.append((196 + 205 * t * math.cos(a),
                        392 + 150 * t * math.sin(a) + 118 * t * t))
        polyline(pts, 17, GREEN_DARK)
        polyline([(x, y - 6) for x, y in pts], 8, GREEN)
    circle(182, 404, 21, BROWN, outline=INK, ow=4)
    circle(218, 410, 19, BROWN, outline=INK, ow=4)


def draw_cart():
    # Ground shadow first.
    ellipse(748, 918, 245, 34, blend(SAND_LOW, BROWN, 0.28))
    # Awning poles and the striped canopy.
    capsule(586, 646, 586, 884, 13, INK)
    capsule(918, 646, 918, 884, 13, INK)
    canopy = [(548, 652), (956, 652), (902, 548), (602, 548)]
    polygon(canopy, SNOW, outline=INK, ow=5)
    for i in range(6):
        x_top = 602 + i * 50
        x_bot = 548 + i * 68
        if i % 2 == 0:
            polygon([(x_top, 548), (x_top + 50, 548),
                     (x_bot + 68, 652), (x_bot, 652)], PINK)
    rect(548, 626, 956, 656, SNOW)
    for i in range(6):
        if i % 2 == 0:
            rect(548 + i * 68, 626, 548 + (i + 1) * 68, 656, PINK)
    for i in range(12):
        cx = 565 + i * 34
        circle(cx, 656, 17, PINK if (i // 2) % 2 == 0 else SNOW,
               outline=INK, ow=3)
    rect(548, 626, 956, 652, SNOW)
    for i in range(6):
        if i % 2 == 0:
            rect(548 + i * 68, 626, 548 + (i + 1) * 68, 652, PINK)
    capsule(548, 652, 956, 652, 6, INK)
    # Thermometer on the right pole: the mercury has given up.
    rrect(926, 664, 956, 792, 15, SNOW, outline=INK, ow=4)
    rect(937, 682, 945, 776, RED)
    circle(941, 784, 16, RED, outline=INK, ow=4)
    for y in (688, 712, 736, 760):
        capsule(945, y, 954, y, 4, INK)
    # Counter with tubs of scoops.
    rrect(566, 700, 938, 898, 22, TEAL, outline=INK, ow=6)
    rrect(566, 700, 938, 756, 22, blend(TEAL, SNOW, 0.3))
    rect(566, 736, 938, 756, blend(TEAL, SNOW, 0.3))
    tubs = [(648, PINK), (752, MINT), (856, PURPLE)]
    for cx, color in tubs:
        scoop(cx, 694, 47, color, 30)
        rrect(cx - 58, 716, cx + 58, 762, 12, blend(TEAL, INK, 0.22),
              outline=INK, ow=4)
    # Front panel: one big proud cone emblem, no words needed.
    rrect(612, 776, 872, 884, 18, CREAM, outline=INK, ow=5)
    polygon([(660, 816), (740, 816), (700, 880)], CONE, outline=INK, ow=4)
    capsule(672, 838, 728, 824, 6, CONE_DARK)
    capsule(672, 824, 728, 838, 6, CONE_DARK)
    scoop(700, 796, 40, PINK, 24)
    # Wheels and a puddle creeping out from under the cart.
    for cx in (640, 864):
        circle(cx, 902, 34, INK)
        circle(cx, 902, 15, blend(SAND_TOP, SNOW, 0.4))
    ellipse(640, 936, 150, 24, SNOW_SHADE)
    ellipse(880, 942, 105, 19, SNOW_SHADE)


def draw_snowman():
    # Melt puddle he is standing in, spreading wider than he is.
    ellipse(392, 922, 292, 58, SNOW_DEEP)
    ellipse(392, 912, 272, 50, SNOW_SHADE)
    ellipse(300, 902, 120, 26, SNOW)
    ellipse(520, 934, 90, 17, SNOW)
    circle(120, 940, 17, SNOW_SHADE)
    circle(668, 916, 14, SNOW_SHADE)
    # Squashed, sagging body: wider at the bottom, slumping to one side.
    ellipse(400, 688, 222, 208, SNOW, outline=INK, ow=6)
    ellipse(330, 620, 120, 150, SNOW)
    ellipse(492, 760, 105, 105, SNOW_SHADE)
    ellipse(400, 838, 196, 66, SNOW)
    drip(560, 706, 92, 38, SNOW_SHADE)
    drip(478, 830, 52, 30, SNOW_SHADE)
    # Apron with pink stripes and a pocket.
    polygon([(322, 612), (486, 612), (528, 842), (282, 842)], CREAM,
             outline=INK, ow=5)
    for x in (348, 404, 460):
        capsule(x, 626, x + (x - 404) * 0.28, 828, 15, PINK)
    rrect(448, 752, 512, 812, 10, SNOW, outline=PINK_DARK, ow=5)
    capsule(456, 772, 504, 772, 7, PINK)
    # Coal buttons above the apron.
    circle(404, 566, 13, INK)
    # Left stick arm: tiny parasol, shading almost none of him.
    polyline([(238, 612), (148, 502), (104, 408)], 17, BROWN)
    capsule(104, 408, 150, 300, 10, INK)
    for i, color in enumerate((PINK, SNOW, PINK, SNOW, PINK)):
        a0 = math.pi + i * math.pi / 5
        a1 = math.pi + (i + 1) * math.pi / 5
        pts = [(150, 300)]
        for j in range(7):
            a = a0 + (a1 - a0) * j / 6
            pts.append((150 + 118 * math.cos(a), 300 + 92 * math.sin(a)))
        polygon(pts, color, outline=INK, ow=4)
    circle(150, 292, 11, YELLOW, outline=INK, ow=4)
    # Right stick arm raised high, presenting the hero cone.
    polyline([(566, 596), (664, 492), (706, 412)], 17, BROWN)
    polyline([(664, 492), (716, 478)], 12, BROWN)
    polyline([(664, 492), (684, 438)], 12, BROWN)
    cone_with_scoops(716, 408, 0.94)
    drip(706, 420, 40, 20, PINK)
    # Head: big, round, and visibly softening at the edges.
    circle(404, 368, 164, SNOW, outline=INK, ow=6)
    ellipse(322, 292, 86, 66, SNOW)
    ellipse(492, 452, 74, 62, SNOW_SHADE)
    drip(276, 452, 66, 32, SNOW_SHADE)
    drip(528, 420, 84, 36, SNOW_SHADE)
    drip(452, 512, 48, 28, SNOW_SHADE)
    # Vendor cap, tilted with first-day pride.
    polygon([(292, 270), (308, 192), (466, 166), (514, 240)], PINK,
             outline=INK, ow=6)
    polygon([(336, 252), (348, 198), (400, 188), (400, 246)], SNOW)
    polygon([(436, 242), (438, 180), (488, 192), (498, 234)], SNOW)
    ellipse(472, 254, 82, 24, PINK_DARK, outline=INK, ow=5)
    circle(392, 172, 23, SNOW, outline=INK, ow=5)
    # Face: brave grin, raised brows, one eye squinting against the sun.
    arc(330, 330, 42, 26, math.pi * 1.12, math.pi * 1.88, 11, INK)
    arc(478, 318, 42, 26, math.pi * 1.12, math.pi * 1.88, 11, INK)
    circle(336, 372, 17, INK)
    circle(342, 366, 6, SNOW)
    arc(478, 374, 34, 20, math.pi * 0.12, math.pi * 0.88, 12, INK)
    # Carrot nose pointing at the cone he is so proud of.
    polygon([(398, 378), (566, 408), (402, 430)], ORANGE, outline=INK, ow=5)
    capsule(452, 394, 448, 420, 7, blend(ORANGE, RED, 0.45))
    capsule(502, 402, 496, 420, 7, blend(ORANGE, RED, 0.45))
    # Determined open grin with a tongue, pretending all is well.
    ellipse(398, 476, 60, 38, INK)
    ellipse(398, 494, 36, 17, PINK)
    rrect(362, 446, 434, 468, 8, SNOW)
    capsule(398, 448, 398, 466, 5, SNOW_SHADE)
    arc(336, 458, 26, 30, math.pi * 0.45, math.pi * 1.05, 10, INK)
    arc(460, 458, 26, 30, -math.pi * 0.05, math.pi * 0.55, 10, INK)
    circle(288, 442, 30, blend(PINK, SNOW, 0.35))
    circle(522, 446, 28, blend(PINK, SNOW, 0.35))
    # Red bow tie under the chin.
    polygon([(404, 548), (336, 516), (336, 580)], RED, outline=INK, ow=5)
    polygon([(404, 548), (472, 516), (472, 580)], RED, outline=INK, ow=5)
    circle(404, 548, 19, PINK_DARK, outline=INK, ow=5)
    # Sweat flying off: he is fine. He is absolutely fine.
    sweat(238, 300, 30)
    sweat(196, 386, 24)
    sweat(590, 292, 27)
    sweat(618, 380, 21)
    sweat(300, 196, 20)


def draw_foreground():
    # First customer: a crab with a coin, looking up in admiration.
    ellipse(862, 968, 92, 20, blend(SAND_LOW, BROWN, 0.3))
    for dx in (-58, -34, 34, 58):
        polyline([(862 + dx, 946), (862 + dx * 1.7, 972)], 13, RED)
    ellipse(862, 928, 72, 46, RED, outline=INK, ow=5)
    ellipse(862, 914, 50, 30, blend(RED, ORANGE, 0.4))
    capsule(838, 892, 830, 856, 10, RED)
    capsule(886, 892, 894, 856, 10, RED)
    circle(828, 848, 17, SNOW, outline=INK, ow=4)
    circle(896, 848, 17, SNOW, outline=INK, ow=4)
    circle(824, 842, 7, INK)
    circle(892, 842, 7, INK)
    arc(862, 930, 24, 16, 0.3, math.pi - 0.3, 7, INK)
    circle(806, 936, 15, blend(PINK, SNOW, 0.3))
    circle(918, 936, 15, blend(PINK, SNOW, 0.3))
    # Raised claw holding a gold coin out to the seller.
    polyline([(796, 918), (782, 872)], 16, RED)
    circle(778, 858, 29, RED, outline=INK, ow=5)
    polygon([(778, 858), (752, 820), (796, 824)], CREAM)
    circle(772, 800, 23, YELLOW, outline=SUN_DARK, ow=5)
    circle(772, 800, 12, blend(YELLOW, SUN_DARK, 0.35))
    polyline([(928, 918), (972, 946)], 16, RED)
    circle(982, 954, 27, RED, outline=INK, ow=5)
    # Bucket, spade, starfish and shells on the left.
    polygon([(96, 902), (196, 902), (182, 986), (110, 986)], PINK,
             outline=INK, ow=5)
    rect(92, 884, 200, 906, PINK_DARK, outline=INK, ow=4)
    arc(146, 884, 52, 40, math.pi, 2 * math.pi, 9, INK)
    ellipse(146, 888, 44, 15, SAND_TOP)
    capsule(206, 986, 252, 920, 13, YELLOW)
    polygon([(252, 920), (292, 884), (306, 928), (268, 950)], TEAL,
            outline=INK, ow=4)
    star = []
    for i in range(10):
        a = -math.pi / 2 + i * math.pi / 5
        r = 46 if i % 2 == 0 else 20
        star.append((286 + r * math.cos(a), 958 + r * math.sin(a)))
    polygon(star, ORANGE, outline=INK, ow=4)
    for dx, dy in ((-16, -8), (12, -16), (0, 14), (-24, 16), (24, 10)):
        circle(286 + dx, 958 + dy, 5, CREAM)
    for x, y, color in ((520, 972, PINK), (580, 946, PURPLE), (96, 812, CREAM)):
        ellipse(x, y, 30, 20, color, outline=INK, ow=4)
        for t in (-0.55, -0.25, 0.05, 0.35):
            capsule(x, y + 14, x + 52 * t, y - 14, 5,
                    blend(color, INK, 0.25))
    # Beach ball resting on the sand at the far left.
    circle(70, 806, 46, SNOW, outline=INK, ow=5)
    polygon([(70, 760), (36, 788), (50, 842), (70, 852)], RED)
    polygon([(70, 760), (106, 790), (92, 844), (70, 852)], TEAL)
    circle(70, 806, 14, YELLOW, outline=INK, ow=4)


def render():
    draw_background()
    draw_cart()
    draw_snowman()
    draw_foreground()
    # Box-downsample 2x2 for clean anti-aliased edges.
    out = bytearray(SIZE * SIZE * 3)
    for y in range(SIZE):
        row0 = (2 * y) * W * 3
        row1 = (2 * y + 1) * W * 3
        dst = y * SIZE * 3
        for x in range(SIZE):
            i0 = row0 + 6 * x
            i1 = row1 + 6 * x
            j = dst + 3 * x
            out[j] = (BUF[i0] + BUF[i0 + 3] + BUF[i1] + BUF[i1 + 3]) // 4
            out[j + 1] = (BUF[i0 + 1] + BUF[i0 + 4] +
                          BUF[i1 + 1] + BUF[i1 + 4]) // 4
            out[j + 2] = (BUF[i0 + 2] + BUF[i0 + 5] +
                          BUF[i1 + 2] + BUF[i1 + 5]) // 4
    return bytes(out)


def png_bytes(rgb):
    raw = bytearray()
    stride = SIZE * 3
    for y in range(SIZE):
        raw.append(0)
        raw += rgb[y * stride:(y + 1) * stride]

    def chunk(kind, data):
        return (struct.pack(">I", len(data)) + kind + data +
                struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF))

    ihdr = struct.pack(">IIBBBBB", SIZE, SIZE, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) +
            chunk(b"IDAT", zlib.compress(bytes(raw), 9)) +
            chunk(b"IEND", b""))


EXPECTED_BYTES = 80034
EXPECTED_SHA256 = (
    "81dd7e38b89081df4b40e99aeda7612587dc01347de849f75fa7e7af18a3b461"
)


def main():
    data = png_bytes(render())
    digest = hashlib.sha256(data).hexdigest()
    # Pinned output: any change to the picture must update these on purpose.
    assert len(data) == EXPECTED_BYTES, len(data)
    assert digest == EXPECTED_SHA256, digest
    print(f"entry.png {len(data)} bytes sha256 {digest}")
    if os.path.isdir("/output"):
        path = "/output/entry.png"
    else:
        path = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                            "entry.png")
    with open(path, "wb") as fh:
        fh.write(data)


if __name__ == "__main__":
    main()
