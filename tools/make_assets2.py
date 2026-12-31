#!/usr/bin/env python3
"""Pail's Party assets: sprite file (hand-drawn characters + items + tiles),
levels and comic story files.

usage: make_assets2.py <app dir> <cut-out character PNG dir> <preview dir>"""
import struct, sys, os
from PIL import Image

APP, CHARS, OUT = sys.argv[1], sys.argv[2], sys.argv[3]

# ---------------------------------------------------------------- palette
def riscos_palette():
    pal = []
    for n in range(256):
        tint = n & 3
        r = (((n >> 4) & 1) << 3) | (((n >> 2) & 1) << 2) | tint
        g = (((n >> 6) & 1) << 3) | (((n >> 5) & 1) << 2) | tint
        b = (((n >> 7) & 1) << 3) | (((n >> 3) & 1) << 2) | tint
        pal.append((r * 17, g * 17, b * 17))
    return pal

PAL = riscos_palette()
_cache = {}
def nearest(rgb):
    if rgb not in _cache:
        r, g, b = rgb
        _cache[rgb] = min(range(256), key=lambda i: (PAL[i][0]-r)**2*3 + (PAL[i][1]-g)**2*4 + (PAL[i][2]-b)**2*2)
    return _cache[rgb]

# ---------------------------------------------------------------- drawing
def new(w=32, h=None):
    return [[None] * w for _ in range(h or w)]

def put(c, x, y, col):
    if 0 <= y < len(c) and 0 <= x < len(c[0]):
        c[y][x] = col

def rect(c, x0, y0, x1, y1, col):
    for y in range(y0, y1 + 1):
        for x in range(x0, x1 + 1):
            put(c, x, y, col)

def ell(c, cx, cy, rx, ry, col, ymin=0, ymax=999):
    for y in range(max(0, ymin), min(len(c) - 1, ymax) + 1):
        for x in range(len(c[0])):
            if ((x + 0.5 - cx) / rx) ** 2 + ((y + 0.5 - cy) / ry) ** 2 <= 1.0:
                c[y][x] = col

def outline(c, col):
    H, W = len(c), len(c[0])
    edge = []
    for y in range(H):
        for x in range(W):
            if c[y][x] is None:
                for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    xx, yy = x + dx, y + dy
                    if 0 <= xx < W and 0 <= yy < H and c[yy][xx] is not None:
                        edge.append((x, y))
                        break
    for x, y in edge:
        c[y][x] = col

def rnd(seed):
    while True:
        seed = (seed * 1103515245 + 12345) & 0x7FFFFFFF
        yield seed >> 8

DARK = (16, 16, 16)

# ---------------------------------------------------------------- hand-drawn cast
def character(name, height):
    """The cut-out drawing, shrunk to 'height' pixels tall.  Nothing is redrawn."""
    im = Image.open(os.path.join(CHARS, name + ".png")).convert("RGBA")
    w = max(4, round(im.width * height / im.height))
    pre = im.convert("RGBa").resize((w, height), Image.LANCZOS).convert("RGBA")
    pad = (-w) % 4
    c = new(w + pad, height)
    off = pad // 2
    for y in range(height):
        for x in range(w):
            r, g, b, a = pre.getpixel((x, y))
            if a >= 128:
                c[y][x + off] = (r, g, b)
    return c

# Drawings that face left on the paper.  The game expects every picture of
# a character to face right (it makes the left-facing walking picture itself
# by flipping), so these are turned round, small and big alike.
FACES_LEFT = {"tony"}

def turned(who, c):
    return [row[::-1] for row in c] if who in FACES_LEFT else c

def walking(who):
    """The small picture used for walking about, facing right."""
    return turned(who, character(who, SMALL[who]))

def portrait(who):
    """The big picture used on the choosing page, in the comics and so on."""
    return turned(who, character(who, BIG))

SMALL = {"wand": 56, "monnieman": 46, "mable": 66, "box": 52, "boohaloo": 56, "gray": 56,
         "carbs": 64, "tony": 48, "flapjack": 42, "colby": 62, "mick": 56, "albert": 56}
BIG = 96
NAME = {"wand": "wand", "monnieman": "monnie", "mable": "mable", "box": "box",
        "boohaloo": "boo", "gray": "gray", "pail": "pail",
        "carbs": "carbs", "tony": "tony", "flapjack": "flap", "colby": "colby", "taksee": "taksee",
        "mick": "mick", "albert": "albert"}

# ---------------------------------------------------------------- items (plain, generic)
def heart():
    c = new()
    ell(c, 10, 11, 7.5, 7.5, (232, 40, 56)); ell(c, 22, 11, 7.5, 7.5, (232, 40, 56))
    for y in range(13, 29):
        half = int(14.5 * (1 - (y - 13) / 16.0))
        rect(c, 16 - half, y, 15 + half, y, (232, 40, 56))
    ell(c, 9, 9, 2.5, 2.5, (255, 190, 200))
    outline(c, (96, 0, 16))
    return c

def shield():
    c = new()
    for y in range(4, 29):
        half = 11 if y < 14 else int(11 * (1 - (y - 14) / 15.0) + 0.5)
        rect(c, 16 - half, y, 15 + half, y, (64, 136, 232))
        if half > 3:
            rect(c, 16 - half + 3, y, 15, y, (120, 184, 248))
    for i in range(7):                              # a shine across it
        rect(c, 9 + i, 13 - i, 10 + i, 13 - i, (255, 255, 255))
    outline(c, (16, 40, 104))
    return c

def star():
    import math
    c = new()
    pts = []
    for i in range(10):
        ang = -math.pi / 2 + i * math.pi / 5
        rad = 14 if i % 2 == 0 else 6
        pts.append((16 + rad * math.cos(ang), 16.5 + rad * math.sin(ang)))
    for y in range(32):
        for x in range(32):
            inside = False
            j = 9
            for i in range(10):
                xi, yi = pts[i]; xj, yj = pts[j]
                if (yi > y + 0.5) != (yj > y + 0.5) and x + 0.5 < (xj - xi) * (y + 0.5 - yi) / (yj - yi) + xi:
                    inside = not inside
                j = i
            if inside:
                c[y][x] = (255, 224, 48) if x + y < 34 else (248, 180, 16)
    rect(c, 13, 13, 14, 15, (255, 255, 255))
    outline(c, (136, 84, 0))
    return c

def fast():
    c = new()
    ell(c, 16, 16, 13, 13, (48, 120, 232))
    for y, x0, x1 in ((5, 15, 21), (6, 14, 20), (7, 14, 19), (8, 13, 18), (9, 13, 17), (10, 12, 17), (11, 12, 16),
                      (12, 11, 16), (13, 11, 20), (14, 11, 20), (15, 12, 19), (16, 14, 19), (17, 14, 18), (18, 13, 18),
                      (19, 13, 17), (20, 12, 17), (21, 12, 16), (22, 11, 15), (23, 11, 15), (24, 10, 14), (25, 10, 13), (26, 10, 12)):
        rect(c, x0, y, x1, y, (255, 232, 64))
    outline(c, (16, 40, 104))
    return c

def arrow_badge(up, colour, dark):
    c = new()
    ell(c, 16, 16, 13, 13, colour)
    for i in range(8):
        y = (6 + i) if up else (25 - i)
        rect(c, 16 - i - 1, y, 16 + i, y, (255, 255, 255))
    if up: rect(c, 13, 14, 18, 25, (255, 255, 255))
    else:  rect(c, 13, 6, 18, 17, (255, 255, 255))
    outline(c, dark)
    return c

def radio():
    c = new(96, 80)
    rect(c, 70, 2, 71, 26, (120, 124, 140)); ell(c, 70.5, 3, 2.5, 2.5, (232, 40, 56))    # aerial
    rect(c, 6, 26, 89, 73, (150, 92, 44))
    rect(c, 6, 26, 89, 29, (188, 128, 72)); rect(c, 6, 70, 89, 73, (104, 60, 24))
    rect(c, 10, 74, 22, 78, (72, 44, 20)); rect(c, 73, 74, 85, 78, (72, 44, 20))          # feet
    ell(c, 32, 50, 19, 19, (60, 60, 72)); ell(c, 32, 50, 16, 16, (200, 204, 216))         # speaker
    for gy in range(38, 63, 5):
        for gx in range(20, 45, 5):
            if (gx - 32) ** 2 + (gy - 50) ** 2 < 14 ** 2:
                rect(c, gx, gy, gx + 1, gy + 1, (60, 60, 72))
    rect(c, 58, 34, 84, 44, (255, 244, 200)); rect(c, 66, 34, 67, 44, (232, 40, 56))      # tuning window
    for tx in range(60, 84, 4):
        rect(c, tx, 41, tx, 44, (60, 60, 72))
    ell(c, 63, 59, 5, 5, (40, 40, 48)); ell(c, 79, 59, 5, 5, (40, 40, 48))                # knobs
    rect(c, 63, 55, 63, 58, (255, 255, 255)); rect(c, 79, 55, 79, 58, (255, 255, 255))
    outline(c, (40, 24, 12))
    return c

def magic():
    c = new(16)
    for i in range(8):
        rect(c, 7, i, 8, 15 - i, (255, 232, 96)); rect(c, i, 7, 15 - i, 8, (255, 232, 96))
    rect(c, 5, 5, 10, 10, (232, 96, 232)); rect(c, 6, 6, 9, 9, (255, 255, 255))
    for x, y in ((3, 3), (12, 3), (3, 12), (12, 12)):
        put(c, x, y, (232, 96, 232))
    return c

def bullet():
    c = new(12, 8)
    rect(c, 1, 2, 7, 5, (216, 168, 40)); rect(c, 1, 2, 7, 2, (255, 228, 120))
    rect(c, 8, 2, 9, 5, (168, 172, 188)); rect(c, 10, 3, 10, 4, (168, 172, 188))
    outline(c, (56, 40, 8))
    return c

def dice():
    c = new(16)
    rect(c, 2, 2, 13, 13, (255, 255, 255)); rect(c, 2, 13, 13, 13, (200, 204, 216)); rect(c, 13, 2, 13, 13, (200, 204, 216))
    for x, y in ((4, 4), (10, 4), (7, 7), (4, 10), (10, 10)):
        rect(c, x, y, x + 1, y + 1, DARK)
    outline(c, DARK)
    return c

def laser():
    c = new(24, 8)
    rect(c, 1, 2, 22, 5, (255, 48, 48)); rect(c, 3, 3, 20, 4, (255, 232, 232))
    outline(c, (136, 0, 0))
    return c

def dark():
    c = new(16)
    ell(c, 8, 8, 7, 7, (88, 40, 136)); ell(c, 8, 8, 4.5, 4.5, (24, 8, 40)); put(c, 6, 5, (200, 160, 255))
    outline(c, (16, 0, 32))
    return c

# ---------------------------------------------------------------- tiles
def earth():
    c = new()
    rect(c, 0, 0, 31, 31, (160, 104, 52))
    g = rnd(7)
    for _ in range(46):
        x, y = next(g) % 32, next(g) % 32
        put(c, x, y, (124, 80, 36)); put(c, x + 1, y, (124, 80, 36))
    for _ in range(26):
        x, y = next(g) % 32, next(g) % 32
        put(c, x, y, (188, 136, 80))
    return c

def ground():
    c = earth()
    for x in range(32):
        depth = 6 + (0, 1, 2, 1)[x % 4]
        for y in range(depth + 1):
            c[y][x] = (64, 176, 64)
        c[depth + 1][x] = (40, 120, 44)
        c[0][x] = (136, 224, 96)
        c[1][x] = (136, 224, 96) if x % 3 else (64, 176, 64)
    return c

def plank():
    c = new()
    rect(c, 0, 0, 31, 31, (208, 156, 92))
    g = rnd(3)
    for _ in range(14):
        x, y = next(g) % 26, next(g) % 32
        rect(c, x, y, x + 4, y, (224, 180, 120))
    rect(c, 0, 0, 31, 0, (232, 196, 140))
    rect(c, 0, 15, 31, 16, (136, 92, 44))
    rect(c, 0, 31, 31, 31, (136, 92, 44))
    rect(c, 0, 0, 0, 31, (168, 116, 60))
    rect(c, 31, 0, 31, 31, (136, 92, 44))
    for x, y in ((3, 7), (27, 7), (3, 23), (27, 23)):
        rect(c, x, y, x + 1, y + 1, (96, 64, 32))
    return c

def hell_tile(top):
    c = new()
    rect(c, 0, 0, 31, 31, (72, 24, 20))
    g = rnd(23 if top else 31)
    for _ in range(40):
        x, y = next(g) % 32, next(g) % 32
        put(c, x, y, (44, 12, 12)); put(c, x + 1, y, (44, 12, 12))
    for _ in range(5):                               # glowing cracks
        x, y = next(g) % 26, 8 + next(g) % 20
        for i in range(6):
            put(c, x + i, y + (i // 2) % 2 + i // 3, (255, 136, 24))
            put(c, x + i, y + 1 + (i // 2) % 2 + i // 3, (200, 56, 8))
    if top:                                          # a crust of embers on top
        for x in range(32):
            depth = 3 + (0, 1, 2, 1)[x % 4]
            for y in range(depth + 1):
                c[y][x] = (224, 72, 16) if y > 0 else (255, 200, 48)
            c[depth + 1][x] = (120, 24, 8)
    return c

def roof():
    c = new()
    rect(c, 0, 0, 31, 31, (112, 104, 128))
    for y0, off in ((0, 0), (11, 8), (22, 0)):          # rows of stone blocks
        rect(c, 0, y0 + 9, 31, y0 + 10, (64, 56, 84))
        for x in range(off, 32, 16):
            rect(c, x, y0, x, y0 + 9, (64, 56, 84))
        rect(c, 0, y0, 31, y0, (148, 140, 164))
    g = rnd(11)
    for _ in range(18):
        x, y = next(g) % 32, next(g) % 32
        put(c, x, y, (88, 80, 104))
    rect(c, 0, 31, 31, 31, (40, 36, 56))
    return c

def coin():
    c = new()
    ell(c, 16, 16, 10, 10, (248, 196, 24))
    ell(c, 16, 16, 7, 7, (255, 228, 96))
    rect(c, 15, 11, 16, 20, (200, 140, 0))
    rect(c, 10, 9, 11, 10, (255, 255, 255))
    put(c, 12, 8, (255, 255, 255))
    outline(c, (120, 76, 0))
    return c

def spikes():
    c = new()
    for i in range(4):
        cx = 4 + 8 * i
        for y in range(12, 32):
            half = (y - 12) * 4 // 20
            for x in range(cx - half - 1, cx + half + 1):
                put(c, x, y, (208, 212, 224) if x < cx else (136, 140, 156))
    outline(c, (48, 48, 64))
    return c

def flag(pose):
    c = new()
    rect(c, 4, 29, 12, 31, (96, 96, 112))
    rect(c, 7, 3, 8, 30, (188, 188, 200))
    ell(c, 8, 3, 2.2, 2.2, (248, 196, 24))
    mid, reach = (10.5, 17) if pose == 0 else (12.0, 14)
    for y in range(5, 20):
        length = int(reach * (1 - abs(y - mid) / 6.0))
        for x in range(9, 9 + max(length, 0)):
            put(c, x, y, (236, 48, 104) if y < mid else (196, 32, 84))
    outline(c, (48, 32, 48))
    return c

def checkpoint(reached):
    c = new()
    board = (64, 184, 72) if reached else (168, 172, 184)
    rect(c, 15, 14, 17, 31, (136, 92, 44))
    rect(c, 11, 30, 21, 31, (96, 64, 32))
    rect(c, 5, 4, 26, 15, board)
    rect(c, 5, 4, 26, 4, (255, 255, 255)); rect(c, 5, 15, 26, 15, (72, 76, 92) if not reached else (32, 112, 40))
    if reached:
        for x, y in ((10, 10), (11, 11), (12, 12), (13, 11), (14, 10), (15, 9), (16, 8), (17, 7), (18, 6)):
            rect(c, x, y, x + 1, y + 1, (255, 255, 255))
    else:
        rect(c, 9, 9, 18, 10, (255, 255, 255))
        for i in range(4):
            rect(c, 18 + i, 6 + i, 18 + i, 13 - i, (255, 255, 255))
    outline(c, (40, 40, 56))
    return c

SPRITES = []
for who in ("wand", "monnieman", "mable", "box", "boohaloo", "gray"):
    SPRITES.append((NAME[who], walking(who)))
for who in ("wand", "monnieman", "mable", "box", "boohaloo", "gray", "pail"):
    SPRITES.append((NAME[who] + "_big", portrait(who)))
SPRITES += [("radio", radio()), ("heart", heart()), ("shield", shield()),
            ("star", star()), ("fast", fast()),
            ("grow", arrow_badge(True, (72, 184, 72), (16, 80, 24))),
            ("shrink", arrow_badge(False, (232, 96, 168), (104, 16, 64))),
            ("magic", magic()), ("bullet", bullet()), ("dice", dice()),
            ("laser", laser()), ("dark", dark()),
            ("ground", ground()), ("earth", earth()),
            ("hellground", hell_tile(True)), ("hellearth", hell_tile(False)), ("plank", plank()), ("roof", roof()),
            ("coin", coin()), ("spikes", spikes()),
            ("flag", flag(0)), ("flag2", flag(1)),
            ("checkpoint", checkpoint(False)), ("checkpoint2", checkpoint(True))]

# ---------------------------------------------------------------- Act 2 things (plain, generic)
def orb(inner, outer, dark, flame):
    c = new()
    ell(c, 16, 16, 13, 13, outer); ell(c, 16, 16, 10, 10, inner)
    ell(c, 11, 10, 3, 2.5, (255, 255, 255))
    if flame:                                        # a little flame in the middle
        for y in range(10, 25):
            half = int(5 * (1 - abs(y - 19) / 9.0))
            rect(c, 16 - half, y, 15 + half, y, (255, 224, 64))
        rect(c, 15, 7, 16, 11, (255, 224, 64))
    else:                                            # a drop of water
        ell(c, 16, 19, 5, 5, (255, 255, 255))
        for y in range(9, 18):
            half = (y - 9) // 2
            rect(c, 16 - half, y, 15 + half, y, (255, 255, 255))
    outline(c, dark)
    return c

def fireball():
    c = new()
    for y in range(4, 31):                           # a tail of flame behind it
        half = int(9 * (1 - (y - 4) / 27.0) ** 0.6) if y > 14 else 9
        rect(c, 16 - half, y, 15 + half, y, (255, 104, 16))
    ell(c, 16, 12, 10, 10, (255, 104, 16)); ell(c, 16, 12, 7, 7, (255, 184, 32)); ell(c, 16, 11, 4, 4, (255, 240, 128))
    put(c, 13, 10, DARK); put(c, 19, 10, DARK); put(c, 13, 11, DARK); put(c, 19, 11, DARK)
    outline(c, (136, 24, 0))
    return c

def bubble():
    c = new()
    ell(c, 16, 16, 12, 12, (200, 236, 255)); ell(c, 16, 16, 10, 10, None) if False else None
    for y in range(32):
        for x in range(32):
            if ((x + 0.5 - 16) ** 2 + (y + 0.5 - 16) ** 2) < 100: c[y][x] = None
    ell(c, 11, 11, 2.5, 2.5, (255, 255, 255))
    return c

def cage():
    c = new(48, 64)
    rect(c, 0, 0, 47, 5, (104, 104, 120)); rect(c, 0, 58, 47, 63, (104, 104, 120))
    for x in range(2, 48, 9):
        rect(c, x, 6, x + 2, 57, (168, 168, 184)); rect(c, x + 2, 6, x + 2, 57, (88, 88, 104))
    rect(c, 20, 26, 27, 35, (232, 192, 48)); rect(c, 22, 29, 25, 32, DARK)     # the padlock
    return c

def lava(frame):
    c = new()
    rect(c, 0, 0, 31, 31, (232, 72, 8))
    for x in range(32):
        top = 3 + (0, 1, 2, 3, 2, 1, 0, 0)[(x + frame * 4) % 8]
        for y in range(top): c[y][x] = None
        c[top][x] = (255, 232, 96); c[top + 1][x] = (255, 168, 32)
    g = rnd(41 + frame)
    for _ in range(7):
        x, y = next(g) % 26, 9 + next(g) % 20
        rect(c, x, y, x + 4, y + 1, (255, 168, 32))
    return c

def dark_tile(top):
    c = new()
    rect(c, 0, 0, 31, 31, (40, 24, 64))
    for y in (0, 16):                                # crooked purple bricks
        rect(c, 0, y, 31, y, (16, 8, 32))
        for x in ((5, 21) if y == 0 else (13, 29)):
            rect(c, x, y, x, y + 15, (16, 8, 32))
    g = rnd(77 if top else 91)
    for _ in range(18):
        put(c, next(g) % 32, next(g) % 32, (72, 48, 104))
    if top:
        for x in range(32):
            depth = 2 + (0, 1, 1, 2, 1, 0)[x % 6]
            for y in range(depth + 1): c[y][x] = (136, 232, 120) if y == 0 else (56, 152, 88)
            c[depth + 1][x] = (16, 56, 40)
    else:
        ell(c, 16, 16, 5, 3, (232, 232, 200)); ell(c, 16, 16, 2, 2, (16, 8, 32))    # an eye in the wall
    return c

def fist():
    c = new(28, 24)
    ell(c, 15, 12, 11, 10, (232, 56, 48)); rect(c, 2, 6, 9, 17, (248, 248, 248))
    rect(c, 18, 5, 24, 6, (255, 168, 160)); rect(c, 12, 12, 22, 12, (136, 16, 16))
    outline(c, (72, 8, 8))
    return c

def beam():
    c = new(32, 6)
    rect(c, 0, 0, 31, 5, (64, 255, 96)); rect(c, 0, 2, 31, 3, (232, 255, 232))
    return c

def pellet():
    c = new(16, 16)
    ell(c, 8, 8, 6, 6, (248, 248, 248)); ell(c, 6, 6, 2, 2, (200, 216, 255))
    outline(c, DARK)
    return c

def bolt():
    c = new(24, 24)
    for i, (x0, x1) in enumerate([(12, 17), (10, 15), (8, 13), (6, 16), (11, 18), (9, 14), (7, 12), (5, 10)]):
        rect(c, x0, i * 3, x1, i * 3 + 2, (255, 240, 64))
    outline(c, (48, 88, 255))
    return c

for who in ("carbs", "tony", "flapjack", "colby", "taksee"):
    SPRITES.append((NAME[who] + "_big", portrait(who)))
for who in ("carbs", "tony", "flapjack", "colby"):
    SPRITES.append((NAME[who], walking(who)))
SPRITES += [("fireshield", orb((255, 136, 24), (232, 56, 16), (112, 16, 0), True)),
            ("watershield", orb((64, 152, 248), (24, 96, 216), (8, 32, 112), False)),
            ("fireball", fireball()), ("bubble", bubble()), ("cage", cage()),
            ("lava", lava(0)), ("lava2", lava(1)),
            ("darkground", dark_tile(True)), ("darkearth", dark_tile(False)),
            ("fist", fist()), ("beam", beam()), ("pellet", pellet()), ("bolt", bolt())]

# ---------------------------------------------------------------- Act 3 things
def gun():
    c = new(24, 12)
    rect(c, 0, 2, 23, 6, (72, 72, 84)); rect(c, 15, 0, 23, 1, (120, 120, 136)); rect(c, 2, 7, 7, 11, (104, 64, 32))
    rect(c, 20, 3, 23, 5, (176, 176, 192)); rect(c, 9, 7, 11, 9, (40, 40, 48))
    return c

def boot():
    c = new(28, 24)
    rect(c, 4, 0, 15, 15, (120, 72, 32)); rect(c, 4, 12, 26, 20, (120, 72, 32)); rect(c, 2, 20, 27, 23, (48, 28, 12))
    rect(c, 6, 2, 13, 3, (176, 120, 64)); rect(c, 20, 13, 25, 15, (176, 120, 64))
    outline(c, (32, 16, 8))
    return c

def slug():
    c = new(16, 8)
    rect(c, 0, 1, 15, 6, (255, 208, 64)); rect(c, 2, 3, 13, 4, (255, 248, 200))
    return c

def note():
    c = new(24, 20)
    rect(c, 1, 1, 22, 18, (248, 240, 208))
    for y in (5, 9, 13): rect(c, 4, y, 19 if y != 13 else 12, y, (48, 64, 160))
    outline(c, (96, 72, 32))
    return c

def city_tile(top):
    c = new()
    rect(c, 0, 0, 31, 31, (112, 112, 120) if top else (84, 84, 92))
    g = rnd(53 if top else 59)
    for _ in range(22): put(c, next(g) % 32, next(g) % 32, (136, 136, 144) if top else (64, 64, 72))
    x, y = 6, 8                                         # a crack
    for _ in range(14):
        put(c, x, y, (40, 40, 48)); x += 1 + next(g) % 2; y += (next(g) % 3) - 1
        if x > 31 or y < 0 or y > 31: break
    if top:
        rect(c, 0, 0, 31, 2, (60, 60, 68)); rect(c, 4, 1, 14, 1, (240, 208, 64)); rect(c, 20, 1, 29, 1, (240, 208, 64))
    return c

def floor_tile(top):
    c = new()
    rect(c, 0, 0, 31, 31, (176, 128, 72) if top else (132, 92, 52))
    for y in (0, 11, 22): rect(c, 0, y, 31, y, (96, 60, 28))          # long boards
    for x, y, y2 in ((12, 0, 10), (27, 11, 21), (5, 22, 31)): rect(c, x, y, x, y2, (96, 60, 28))
    g = rnd(67 if top else 71)
    for _ in range(10):
        x, y = next(g) % 28, next(g) % 32
        rect(c, x, y, x + 3, y, (200, 152, 96) if top else (112, 76, 40))
    if top: rect(c, 0, 0, 31, 1, (224, 184, 120))
    return c

for who in ("mick", "albert"):
    SPRITES.append((NAME[who] + "_big", portrait(who)))
    SPRITES.append((NAME[who], walking(who)))
SPRITES += [("gun", gun()), ("boot", boot()), ("slug", slug()), ("note", note()),
            ("cityground", city_tile(True)), ("cityearth", city_tile(False)),
            ("floorground", floor_tile(True)), ("floorearth", floor_tile(False))]

# ---------------------------------------------------------------- the secret level
def fitted(name, height, flip=False):
    """A cut-out at this height; flipped if it was drawn facing left."""
    c = character(name, height)
    return [row[::-1] for row in c] if flip else c

def lazer_ball():
    c = new(16)
    ell(c, 8, 8, 7, 7, (64, 224, 255)); ell(c, 8, 8, 4.5, 4.5, (255, 255, 255))
    outline(c, (0, 72, 160))
    return c

def eye_beam():
    c = new(28, 8)
    rect(c, 1, 2, 26, 5, (72, 255, 96)); rect(c, 3, 3, 24, 4, (232, 255, 232))
    outline(c, (0, 104, 24))
    return c

def inverted(c):
    """The same picture in inverted colours, for the Danky world."""
    return [[None if q is None else (255 - q[0], 255 - q[1], 255 - q[2]) for q in row] for row in c]

# Derp 10.53 was drawn with his arm cannon on the left; he is turned round
# so that it points the way he runs.  "derp_fire" is the same drawing with
# the arm held out level (made by tools/extract4.py from his own arm).
SPRITES += [("derp", fitted("derp", 56, True)), ("derp_big", fitted("derp", BIG, True)),
            ("derp_fire", fitted("derp_fire", 56, True)),
            ("danky_big", fitted("danky", BIG)), ("superball", fitted("superball", 36)),
            ("minitak", fitted("taksee", 48)), ("dankbomb", fitted("dankbomb", 30)),
            ("lazer", lazer_ball()), ("eyebeam", eye_beam())]
# the scenery of the Danky world: the ordinary outdoor pieces, inverted
PLAIN = dict(SPRITES)
for name in ("ground", "earth", "plank", "roof", "coin", "spikes", "flag", "flag2",
             "checkpoint", "checkpoint2", "heart", "star", "fast", "grow", "shrink"):
    SPRITES.append((name.replace("checkpoint", "check") + "_d", inverted(PLAIN[name])))

# ---------------------------------------------------------------- sprite files
def sprite_bytes(name, c):
    h, w = len(c), len(c[0])
    assert w % 4 == 0 and len(name) <= 12, name
    img = bytearray(); msk = bytearray()
    for row in c:
        for p in row:
            img.append(0 if p is None else nearest(p))
            msk.append(0 if p is None else 255)
    total = 44 + len(img) + len(msk)
    hdr = struct.pack("<I12sIIIIIII", total, name.encode().ljust(12, b"\0"),
                      w // 4 - 1, h - 1, 0, 31, 44, 44 + len(img), 28)
    return hdr + bytes(img) + bytes(msk)

def sprite_file(items, more=(0, b"")):
    body = b"".join(sprite_bytes(n, c) for n, c in items) + more[1]
    return struct.pack("<III", len(items) + more[0], 16, 16 + len(body)) + body

# ...and the walls, floors and furniture of the real house in Pail's Party 4
import house_assets
open(os.path.join(APP, "Sprites"), "wb").write(sprite_file(SPRITES, house_assets.sprite_blobs()))
icon = Image.open(os.path.join(CHARS, "pail.png")).convert("RGBA")
ic = character("pail", 34)
row_w = len(ic[0])
icon_c = new(36, 34)
for y in range(34):
    for x in range(row_w):
        if x + (36 - row_w) // 2 < 36:
            icon_c[y][x + (36 - row_w) // 2] = ic[y][x]
open(os.path.join(APP, "!Sprites"), "wb").write(sprite_file([("!pailsparty", icon_c)]))

# ---------------------------------------------------------------- levels
class Level:
    def __init__(self, width, story, sky="day", music=1):
        self.w = width
        self.story = story
        self.sky = sky
        self.music = music
        self.g = [[" "] * width for _ in range(15)]
    def ground(self, c0, c1, top=13):
        for c in range(c0, c1 + 1):
            for r in range(top, 15):
                self.g[r][c] = "#"
    def fill(self, ch, row, c0, c1=None):
        for c in range(c0, (c1 if c1 is not None else c0) + 1):
            self.g[row][c] = ch
    def roof(self):
        """A stone roof along the top, with bits hanging down where there is room."""
        for c in range(self.w):
            if self.g[0][c] == " ":
                self.g[0][c] = "R"
            clear = all(self.g[r][cc] == " " for r in range(1, 6)
                        for cc in range(max(0, c - 1), min(self.w, c + 2)))
            if clear and c % 9 in (3, 4, 5):
                self.g[1][c] = "R"
                if c % 9 == 4 and c % 2 == 0:
                    self.g[2][c] = "R"
        return self
    def text(self):
        return "\n".join("".join(r).rstrip() for r in self.g) + "\n"

def level1():
    L = Level(72, ["* LEVEL 1 - Get away from the party!"], "day", 1)
    L.ground(0, 17); L.fill("P", 12, 2)
    L.fill("o", 11, 6, 8)
    for c, r in ((17, 10), (18, 9), (19, 9), (20, 10)): L.fill("o", r, c)
    L.ground(20, 34)
    L.fill("h", 12, 23)
    L.fill("#", 12, 26, 28); L.fill("o", 10, 26, 28)
    L.fill("B", 12, 32)
    L.ground(38, 52)
    L.fill("C", 12, 39)
    L.fill("=", 10, 41, 44); L.fill("o", 9, 41, 44)
    L.fill("=", 7, 46, 49);  L.fill("o", 6, 46, 49)
    L.fill("^", 12, 50, 51)
    L.ground(55, 71)
    L.fill("o", 10, 53, 54)
    L.fill("B", 12, 62); L.fill("o", 11, 63, 65)
    L.fill("F", 12, 68)
    return L

def level2():
    L = Level(92, ["* LEVEL 2 - Pail's helpers are everywhere."], "sunset", 2)
    L.ground(0, 11); L.fill("P", 12, 2)
    L.fill("o", 11, 5, 6)
    L.fill("#", 12, 9, 11); L.fill("#", 11, 10, 11); L.fill("#", 10, 11)
    L.fill("=", 10, 14, 16); L.fill("o", 8, 14, 16)
    L.fill("=", 10, 19, 21); L.fill("o", 8, 19, 21)
    L.ground(24, 45)
    L.fill("h", 12, 25); L.fill("o", 11, 27, 28)
    L.fill("G", 12, 31)
    L.fill("^", 12, 33, 34); L.fill("o", 9, 33, 34)
    L.fill("B", 12, 40)
    L.fill("#", 12, 44, 45); L.fill("#", 11, 44, 45)
    L.fill("o", 9, 44, 45)
    L.ground(49, 62)
    L.fill("C", 12, 49); L.fill("h", 12, 50)
    L.fill("=", 10, 52, 55); L.fill("o", 9, 52, 55)
    L.fill("^", 12, 53, 54)
    L.fill("G", 12, 60)
    L.ground(66, 91)
    L.fill("o", 9, 63, 65)
    L.fill("#", 12, 70, 72); L.fill("#", 11, 71, 72); L.fill("#", 10, 72)
    L.fill("o", 8, 72); L.fill("o", 9, 74, 75)
    L.fill("B", 12, 80); L.fill("^", 12, 84)
    L.fill("o", 10, 83, 85)
    L.fill("F", 12, 88)
    return L

def level3():
    L = Level(126, ["* LEVEL 11 - A giant Crazy Boohaloo guards the way out."], "night", 3)
    L.ground(0, 8); L.fill("P", 12, 2)
    L.fill("o", 11, 5, 7)
    L.fill("=", 12, 11, 13); L.fill("o", 10, 11, 13)
    L.fill("=", 10, 16, 18); L.fill("o", 8, 16, 18)
    L.fill("=", 8, 21, 23);  L.fill("o", 6, 21, 23)
    L.fill("=", 11, 26, 28); L.fill("o", 9, 26, 28)
    L.ground(31, 50)
    L.fill("h", 12, 32); L.fill("C", 12, 33)
    L.fill("G", 12, 36); L.fill("^", 12, 38, 39); L.fill("B", 12, 43)
    L.fill("o", 9, 38, 39)
    L.fill("#", 12, 47, 50); L.fill("#", 11, 48, 50); L.fill("#", 10, 49, 50)
    L.fill("o", 8, 49, 50)
    L.fill("=", 9, 53, 55);  L.fill("o", 7, 53, 55)
    L.fill("=", 9, 58, 60);  L.fill("o", 7, 59)
    L.fill("=", 11, 63, 65); L.fill("o", 9, 63, 65)
    L.ground(68, 85)
    L.fill("C", 12, 68); L.fill("h", 12, 69)
    L.fill("^", 12, 71); L.fill("o", 10, 71)
    L.fill("B", 12, 75)
    L.fill("=", 10, 77, 80); L.fill("o", 9, 77, 80)
    L.fill("^", 12, 78, 79)
    L.fill("G", 12, 83)
    L.fill("=", 12, 88, 89); L.fill("o", 10, 88, 89)
    L.ground(92, 125)
    L.fill("C", 12, 93); L.fill("h", 12, 94); L.fill("+", 12, 95)
    L.fill("#", 12, 96)
    L.fill("=", 9, 100, 101); L.fill("h", 8, 100)
    L.fill("=", 9, 115, 116); L.fill("h", 8, 116)
    L.fill("o", 10, 105, 110)
    L.fill("T", 12, 109)
    L.fill("F", 12, 119)
    for r in range(5, 13):
        L.fill("#", r, 122, 125)
    return L

def level4():
    L = Level(64, ["* LEVEL 12 - Pail is waiting."], "cave", 4)
    L.ground(0, 9); L.fill("P", 12, 2)
    L.fill("h", 12, 5); L.fill("o", 11, 7, 8)
    L.fill("=", 11, 12, 14); L.fill("o", 9, 12, 14)
    L.fill("=", 9, 17, 19);  L.fill("o", 7, 17, 19)
    L.ground(22, 63)
    L.fill("B", 12, 26); L.fill("G", 12, 30)
    L.fill("o", 11, 23, 24)
    L.fill("C", 12, 32); L.fill("h", 12, 33)
    L.fill("#", 12, 34)
    L.fill("=", 9, 38, 39); L.fill("h", 8, 38)
    L.fill("=", 9, 53, 54); L.fill("h", 8, 54)
    L.fill("o", 10, 44, 48)
    L.fill("K", 12, 46)
    L.fill("F", 12, 57)
    for r in range(5, 13):
        L.fill("#", r, 60, 63)
    return L

HEADER = """; Pail's Party - level {n}
; The LAST line of this file is the bottom of the screen.
;   # ground    = plank    R roof    o coin    ^ spikes    h heart
;   B Crazy Boohaloo    G Gray    T giant Crazy Boohaloo    K Pail
;   P the player starts here   F the flag   C checkpoint
;   power-ups:  * star (nothing hurts you)    > super speed
;               + grow to twice the size      - shrink to mini
;   (the flag only appears when T and K in the level are beaten)
; Act 2 pieces:
;   L lava    f lava that fireballs leap out of    J fire shield
;   W water   b air bubbles (in water)   ~ puddle   A water shield
;   Y Colby   X Taksee (boss)   M Pail in his machine (boss)
;   1 2 3 a cage holding Carbs roller, Tony, Flapjack
;   w wanted poster   V Gray's vortex (ends the level, like the flag)
; Act 3 pieces:
;   Z Taksee who knocks you flying (boss)   D Pail's machine (boss)
;   4 The Mick   5 Albert   6 7 Mable and Carbs roller, locked up
;   n a note   O giant Tony (ends the level)   ? a lucky-dip power-up
; Lines that start with ; like these ones are ignored.
; Lines that start with " are comic panels shown before the level,
; written the same way as in the Intro file.
; @background can be day, sunset, night, cave, forest, snow, desert,
; sea, city, space, volcano, party, mountains, underwater, jungle,
; factory, storm, candy, clouds, haunted, hell, hellcave, hellcastle,
; clocks, eyes, stairs, upside, chess, ruins, subway, neon, overgrown
; or house.  @music can be 1 to 47.
"""
import json, glob
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import levelgen
if os.environ.get("SHORT_TEST"):                 # short levels, for testing how the game flows
    levelgen.LONGER = 1
    SEEDS = {str(n): n * 100 for n in range(1, levelgen.LAST + 1)}
    SEEDS.update({"a%d" % k: 7000 + k * 100 for k in range(1, levelgen.LAST2 + 1)})
    SEEDS.update({"c%d" % k: 11000 + k * 100 for k in range(1, levelgen.LAST3 + 1)})
    SEEDS.update({"d%d" % k: 14000 + k * 100 for k in range(1, levelgen.LAST4 + 1)})
else:
    SEEDS = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "seeds.json")))
for old in (glob.glob(os.path.join(APP, "Levels", "Level*")) + glob.glob(os.path.join(APP, "Levels", "Hell*"))
            + glob.glob(os.path.join(APP, "Levels", "Act2*")) + glob.glob(os.path.join(APP, "Levels", "Vortex"))
            + glob.glob(os.path.join(APP, "Levels", "Act3*")) + glob.glob(os.path.join(APP, "Levels", "Act4*"))):
    os.remove(old)
LEVELS = []
def write_level(leaf, title, sky, music, story, body):
    open(os.path.join(APP, "Levels", leaf), "w").write(
        HEADER.format(n=title) + "@background %s\n@music %d\n" % (sky, music)
        + "".join('"%s\n' % line for line in story) + body)
    print(leaf, "is", max(len(r) for r in body.split("\n")), "blocks long with",
          body.count("C"), "checkpoints,", sum(body.count(ch) for ch in "BGTKYXMZD"), "baddies")
for n in range(1, levelgen.LAST + 1):
    sky, music, story, body = levelgen.story_level(n, SEEDS[str(n)])
    write_level("Level%d" % n, str(n), sky, music, story, body)
for n in range(1, levelgen.LAST2 + 1):
    sky, music, story, body = levelgen.act2_level(n, SEEDS["a%d" % n])
    write_level("Act2L%d" % n, "Act 2, level %d" % n, sky, music, story, body)


# a small starter world for the level maker, so there is something to play with
W = Level(120, [], "day", 1)
W.ground(0, 119)
W.fill("P", 12, 2); W.fill("o", 11, 6, 9); W.fill("h", 12, 12)
W.fill("=", 10, 15, 18); W.fill("o", 9, 15, 18)
W.fill("B", 12, 22); W.fill("^", 12, 27, 28); W.fill("F", 12, 34)
W.fill("R", 0, 0, 119)
open(os.path.join(APP, "Worlds", "World1"), "w").write(
    "; World 1 - made with the Pail's Party level maker\n@background day\n@music 1\n" + W.text())

COMIC_HELP = """; HOW TO WRITE THE COMIC
; Each line below is one comic panel.  Three panels fit on a page.
;
;   who: words        a speech bubble
;   who/Name: words   who's picture, but with Name on the name tag
;   * words           a yellow storyteller box
;   > who: words      who runs away across the panel
;   --                start a new page
;
; who can be:  wand  monnie  mable  box  pail  boo  gray  radio
;              carbs  tony  flapjack  colby  taksee  mick  albert
;              derp  danky
; Keep each bubble to about 100 letters.
; Lines starting with ; (like these) are ignored.
"""
INTRO = COMIC_HELP + """wand: I'm excited for Pail's Party.
monnie: Let's go inside.
* An evil laugh comes through the radio....
--
radio/Pail: This was no party. I was never any of your friends. Prepare to die.
"""
ENDING = COMIC_HELP + """pail: You may have got me this time..... But not the next!
> pail: Then Pail runs away.
"""
open(os.path.join(APP, "Levels", "Intro"), "w").write(INTRO)
open(os.path.join(APP, "Levels", "Ending"), "w").write(ENDING)
ACT2_INTRO = COMIC_HELP + """* You follow Pail's footprints. Down... and down... and down.
* It gets hotter. And hotter. Everything glows red.
pail: You followed me?! Welcome to my REAL home!
--
* Pail has gone to... HELL!
* Fireballs leap out of the lava. With a FIRE SHIELD you can walk right through.
* And three new friends are locked in cages down here. Set them free!
"""
VORTEX = COMIC_HELP + """taksee: Ow. Fine. Go on, then. You won't like it in there.
gray: Nobody comes back from the crazy world!
* The vortex spins faster... and faster... and FASTER...
"""
ACT2_END = COMIC_HELP + """pail: No! NO! There's water in my machine!
* The machine fizzes, bangs, and falls to bits.
> pail: I'll get you one day!
--
* And so everybody went home - with three new friends.
* THE END
"""
for n in range(1, levelgen.LAST3 + 1):
    sky, music, story, body = levelgen.act3_level(n, SEEDS["c%d" % n])
    write_level("Act3L%d" % n, "Act 3, level %d" % n, sky, music, story, body)

# the secret level (through the hole in the roof of Act 3 level 1)
sky, music, story, body = levelgen.secret_level(SEEDS["secret"])
write_level("Act3L99", "the secret level", sky, music, story, body)

# ---- Act 4: Pail's Party 4
for n in range(1, levelgen.LAST4 + 1):
    sky, music, story, body = levelgen.act4_level(n, SEEDS.get("d%d" % n, 14000 + n * 100))
    write_level("Act4L%d" % n, "Act 4, level %d" % n, sky, music, story, body)

ACT4_INTRO = COMIC_HELP + """* PAIL'S PARTY 4: BACK TO REALITY
* The mass destruction machine is in bits. Pail has gone. Everybody is home again.
wand: It is quiet at last.
--
albert: Too quiet. Can you hear that humming?
* It is coming from over the hills. And it is getting louder.
flapjack: That is NOT one of my inventions.
"""
PORTAL = COMIC_HELP + """* There it is: a portal, bright and cold, spinning in the air.
wand: Where does it go?
~ albert: We should go in. All the others have been terrible - so this one MUST be good!
--
* Nobody moves.
! carbs: BAZINGER!
* Carbs roller pushes EVERYBODY in.
"""
HOUSE_END = COMIC_HELP + """* The machine hums, the portal opens, and everybody tumbles through.
< wand: Flat again! I like being a cartoon.
albert: This is not home. Look at the flags: blue, black and white.
--
* The machine was NEARLY right. This is the cartoon world... but it is cartoon ESTONIA.
tony: Is there any food in Estonia?
* Home is a long way off. Best foot forward!
"""
ACT4_END = COMIC_HELP + """* Pail's new machine fizzes, pops, and falls in a heap.
~ pail: Two machines. TWO! And you have broken both of them.
wand: Pail, there is a party going on. A real one. Do you want to come?
--
* The choir starts up again. Thousands of voices.
pail: ...Is there cake?
< carbs: Bazinger!
--
* And that was Pail's party at last - with everybody invited.
* Aitah! That means thank you. THE END
"""
for leaf, words in (("Act4Intro", ACT4_INTRO), ("Portal", PORTAL), ("HouseEnd", HOUSE_END), ("Act4End", ACT4_END)):
    open(os.path.join(APP, "Levels", leaf), "w").write(words)
open(os.path.join(APP, "Levels", "House"), "w").write(house_assets.HOUSE)

SECRET_END = COMIC_HELP + """danky: My lasers! My lovely lasers! All right, all right. You win.
> danky: This is NOT over!
* Behind him, a cage door swings open...
--
derp: Derp 10.53, at your service. Thanks for getting me out of there!
* DERP 10.53 can now be played. His arm cannon fires lazer balls.
* And the level maker has a new page of secret pieces.
"""
open(os.path.join(APP, "Levels", "SecretEnd"), "w").write(SECRET_END)

ACT3_INTRO = COMIC_HELP + """; A line can also start with a sign that makes the picture move:
;   < walks in    ~ thinks for three seconds first    ! rushes in
;   [note] words     holds a note up to read
;   name+note: words     that character has the note in their hand
* Back home on the mainland. The sun is shining.
< flapjack: Come and see! My newest invention is in this room!
* Everybody crowds in through the door. But where the machine should be...
--
mable: There is just a note.
~ carbs+note: I can't read.
! monnie+note: Give it to me!
--
* Monnieman reads it out loud.
[note] I've stolen your machine, from Pail xxx
wand: Then we had better go and find Pail!
"""
NOTE10 = COMIC_HELP + """* On the floor in front of Tony there is another note.
[note] I am inside Tony. From Pail xxx
tony: Don't look at me! I only yawned.
--
flapjack: Then there is only one way to find him...
* Everybody takes a deep breath - and jumps in.
"""
ALBERT = COMIC_HELP + """albert: Looking for Pail? You are going the wrong way!
albert: He climbed back out - to YOUR house, and he took the machine.
* Follow the road to the very end, then climb. Home is at the top.
"""
ACT3_END = COMIC_HELP + """* The mass destruction machine falls to bits.
< mable: We're free! Thank you!
< carbs: Bazinger!
--
wand: Pail... why did you do all this?
~ pail: All of you have some sort of power....
pail: I can use all of that to be the star of BFX and win.
--
flapjack: You could have just asked for a go on it.
* THE END
"""
for leaf, words in (("Act3Intro", ACT3_INTRO), ("Note10", NOTE10), ("Albert", ALBERT), ("Act3End", ACT3_END)):
    open(os.path.join(APP, "Levels", leaf), "w").write(words)

for old in ("HellIntro", "HellEnd"):
    if os.path.exists(os.path.join(APP, "Levels", old)): os.remove(os.path.join(APP, "Levels", old))
open(os.path.join(APP, "Levels", "Act2Intro"), "w").write(ACT2_INTRO)
open(os.path.join(APP, "Levels", "Vortex"), "w").write(VORTEX)
open(os.path.join(APP, "Levels", "Act2End"), "w").write(ACT2_END)

# ---------------------------------------------------------------- preview sheet
def tile_image(c):
    im = Image.new("RGBA", (len(c[0]), len(c)), (0, 0, 0, 0))
    for y in range(len(c)):
        for x in range(len(c[0])):
            if c[y][x] is not None:
                im.putpixel((x, y), PAL[nearest(c[y][x])] + (255,))
    return im

IM = {n: tile_image(c) for n, c in SPRITES}
rows = [[n for n, _ in SPRITES if n.endswith("_big")],
        [n for n, _ in SPRITES if not n.endswith("_big")]]
W = max(sum(IM[n].width + 10 for n in r) for r in rows) + 10
sheet = Image.new("RGBA", (W, 96 + 96 + 30), (128, 192, 240, 255))
y = 10
for r in rows:
    x = 10
    for n in r:
        sheet.alpha_composite(IM[n], (x, y + 96 - IM[n].height)); x += IM[n].width + 10
    y += 106
sheet.resize((sheet.width * 2, sheet.height * 2), Image.NEAREST).save(os.path.join(OUT, "sheet2.png"))
print(len(SPRITES), "sprites,", os.path.getsize(os.path.join(APP, "Sprites")), "bytes")
for n, c in SPRITES[:13]: print(" ", n, len(c[0]), "x", len(c))
