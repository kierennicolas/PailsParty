#!/usr/bin/env python3
"""Pail's Party 4: the pictures and the map of the real house.

Nothing here is a photograph.  The walls, floors and furniture are drawn
from scratch by the little routines below, in colours like the real
rooms'; the rooms themselves follow the plans drawn on squared paper
(the upstairs hallway and the living room), and the rest is made up."""
import math, random, struct
from PIL import Image, ImageDraw

# ------------------------------------------------------------ the 256 colours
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
_near = {}
def nearest(rgb):
    if rgb not in _near:
        r, g, b = rgb
        _near[rgb] = min(range(256), key=lambda i: (PAL[i][0] - r) ** 2 * 3 + (PAL[i][1] - g) ** 2 * 4 + (PAL[i][2] - b) ** 2 * 2)
    return _near[rgb]

def blob(name, im):
    """A picture as a 256-colour RISC OS sprite; dots with no alpha are see-through."""
    im = im.convert("RGBA")
    w, h = im.size
    assert w % 4 == 0 and len(name) <= 12, name
    px = im.load()
    img, msk, masked = bytearray(), bytearray(), False
    for y in range(h):
        for x in range(w):
            r, g, b, a = px[x, y]
            if a < 128:
                img.append(0); msk.append(0); masked = True
                continue
            img.append(nearest((r // 4 * 4, g // 4 * 4, b // 4 * 4))); msk.append(255)
    total = 44 + len(img) + (len(msk) if masked else 0)
    hdr = struct.pack("<I12sIIIIIII", total, name.encode().ljust(12, b"\0"), w // 4 - 1, h - 1, 0, 31,
                      44, 44 + len(img) if masked else 44, 28)
    return hdr + bytes(img) + (bytes(msk) if masked else b"")

# ------------------------------------------------------------ drawing helpers
def canvas(w=64, h=96, col=(0, 0, 0, 255)):
    im = Image.new("RGBA", (w, h), col)
    return im, ImageDraw.Draw(im)

def vary(col, r, amount):
    d = r.randint(-amount, amount)
    return tuple(max(0, min(255, c + d)) for c in col[:3]) + (255,)

def speckle(im, r, amount):
    px = im.load()
    for y in range(im.size[1]):
        for x in range(im.size[0]):
            c = px[x, y]
            if c[3] < 128: continue
            d = r.randint(-amount, amount)
            px[x, y] = (max(0, min(255, c[0] + d)), max(0, min(255, c[1] + d)), max(0, min(255, c[2] + d)), 255)

def boards(d, r, x0, y0, x1, y1, base, wide, upright=True, line=None, knots=True):
    """Wooden boards with a line between each and a knot here and there."""
    line = line or tuple(int(c * 0.72) for c in base)
    pos = x0 if upright else y0
    end = x1 if upright else y1
    while pos < end:
        c = vary(base, r, 12)
        box = [pos, y0, min(pos + wide, end) - 1, y1 - 1] if upright else [x0, pos, x1 - 1, min(pos + wide, end) - 1]
        d.rectangle(box, fill=c)
        if upright: d.line([pos, y0, pos, y1 - 1], fill=line)
        else:       d.line([x0, pos, x1 - 1, pos], fill=line)
        if knots and r.random() < 0.5:
            kx = pos + wide // 2 if upright else r.randint(x0 + 2, x1 - 3)
            ky = r.randint(y0 + 2, y1 - 3) if upright else pos + wide // 2
            d.ellipse([kx - 1, ky - 1, kx + 1, ky + 1], fill=(150, 84, 20, 255))
        pos += wide

PINE, PINE_DARK = (214, 160, 84), (176, 120, 62)
PAPER, PLASTER, MARBLE = (214, 210, 200), (206, 200, 190), (232, 228, 220)

def pine(seed=1, h=96):
    r = random.Random(seed); im, d = canvas(64, h)
    boards(d, r, 0, 0, 64, h, PINE, 4)
    return im, d, r

def paper(seed=2):
    r = random.Random(seed); im, d = canvas(col=PAPER + (255,))
    for y in range(0, 96, 8): d.line([0, y, 63, y], fill=(221, 221, 221, 255))
    d.rectangle([0, 90, 63, 95], fill=(196, 150, 90, 255))     # skirting board
    return im, d, r

def plaster(seed=3):
    r = random.Random(seed); im, d = canvas(col=PLASTER + (255,))
    for _ in range(14):
        x, y, s = r.randint(0, 63), r.randint(0, 95), r.randint(4, 12)
        d.ellipse([x - s, y - s, x + s, y + s], fill=vary((196, 190, 182), r, 8))
    speckle(im, r, 3)
    return im, d, r

def marble(seed=4):
    r = random.Random(seed); im, d = canvas(col=MARBLE + (255,))
    for _ in range(9):
        x, y = r.randint(0, 63), r.randint(0, 95)
        pts = [(x, y)]
        for _ in range(6):
            x += r.randint(-9, 9); y += r.randint(4, 12); pts.append((x, y))
        d.line(pts, fill=(196, 194, 196, 255))
    for y in (0, 32, 64): d.line([0, y, 63, y], fill=(205, 198, 188, 255))
    d.line([0, 0, 0, 95], fill=(205, 198, 188, 255)); d.line([32, 0, 32, 95], fill=(205, 198, 188, 255))
    speckle(im, r, 3)
    return im, d, r

def view(d, x0, y0, x1, y1):
    """What the windows look out on: grey sky, the lake, firs."""
    hgt = y1 - y0
    d.rectangle([x0, y0, x1, y1], fill=(187, 187, 255, 255))
    d.rectangle([x0, y0 + hgt * 55 // 100, x1, y0 + hgt * 62 // 100], fill=(68, 102, 68, 255))    # far shore
    d.rectangle([x0, y0 + hgt * 62 // 100, x1, y1], fill=(153, 153, 221, 255))                     # the lake
    cx = x0 + (x1 - x0) * 3 // 4
    for k in range(5):                                                                              # a fir
        top = y0 + hgt * (10 + k * 16) // 100
        d.polygon([(cx, top), (cx - 3 - k * 2, top + hgt // 5), (cx + 3 + k * 2, top + hgt // 5)], fill=(34, 102, 34, 255))
    d.line([x0 + 3, y0, x0 + 6, y1], fill=(70, 62, 58, 255))                                        # a bare birch

def frame_window(d, x0, y0, x1, y1, panes=2):
    d.rectangle([x0, y0, x1, y1], fill=(240, 240, 234, 255))
    wide = (x1 - x0 - 3) // panes
    for p in range(panes):
        view(d, x0 + 3 + p * wide, y0 + 3, x0 + p * wide + wide - 1, y1 - 3)
    d.rectangle([x0 - 2, y1 + 1, x1 + 2, y1 + 3], fill=(226, 222, 212, 255))                        # the sill

def books(d, r, x0, y0, x1, y1, shelf, back, rows):
    d.rectangle([x0, y0, x1, y1], fill=back)
    step = (y1 - y0) // rows
    for k in range(rows):
        top = y0 + k * step
        x = x0 + 2
        while x < x1 - 2:
            wide = r.choice([2, 2, 3, 3, 4]); tall = step - 3 - r.randint(0, 4)
            col = r.choice([(170, 40, 40), (40, 70, 130), (220, 200, 120), (60, 110, 70), (230, 230, 220), (40, 40, 44),
                            (190, 110, 50), (120, 60, 110), (210, 130, 150)])
            if r.random() < 0.9: d.rectangle([x, top + step - 2 - tall, min(x + wide - 1, x1 - 2), top + step - 2], fill=col + (255,))
            x += wide
        d.rectangle([x0, top + step - 1, x1, top + step], fill=shelf)
    d.rectangle([x0, y0, x0 + 1, y1], fill=shelf); d.rectangle([x1 - 1, y0, x1, y1], fill=shelf); d.rectangle([x0, y0, x1, y0 + 1], fill=shelf)

# ------------------------------------------------------------ walls (64 by 96)
def t_pine(): return pine()[0]
def t_paper(): return paper()[0]
def t_plaster(): return plaster()[0]
def t_marble(): return marble()[0]

def t_door():
    r = random.Random(11); im, d = canvas(col=(196, 132, 58, 255))
    d.rectangle([0, 0, 63, 95], outline=(150, 96, 40, 255), width=3)
    for (x0, y0, x1, y1) in [(8, 6, 28, 22), (35, 6, 55, 22), (8, 28, 28, 58), (35, 28, 55, 58), (8, 64, 28, 90), (35, 64, 55, 90)]:
        d.rectangle([x0, y0, x1, y1], fill=vary((210, 148, 70), r, 6), outline=(150, 96, 40, 255))
    d.ellipse([9, 49, 14, 54], fill=(226, 190, 80, 255)); d.rectangle([9, 58, 17, 60], fill=(226, 190, 80, 255))
    speckle(im, r, 5)
    return im

def t_doorx():                                      # the way out to the garden
    r = random.Random(12); im, d = canvas(col=(42, 42, 48, 255))
    d.rectangle([0, 0, 63, 95], outline=(196, 150, 90, 255), width=3)
    d.rectangle([24, 14, 38, 70], fill=(120, 164, 232, 255), outline=(20, 20, 24, 255))
    for y in range(16, 70, 6): d.line([25, y, 37, y], fill=(150, 190, 244, 255))
    d.ellipse([10, 50, 16, 56], fill=(226, 190, 80, 255))
    speckle(im, r, 4)
    return im

def t_dooroob():                                    # "out of bounds"
    im = t_door(); d = ImageDraw.Draw(im)
    d.ellipse([18, 26, 46, 54], fill=(214, 40, 40, 255), outline=(250, 250, 250, 255), width=2)
    d.rectangle([23, 37, 41, 43], fill=(250, 250, 250, 255))
    return im

def t_window():
    im, d, r = pine(21); frame_window(d, 4, 24, 59, 62, 2)
    return im

def t_windowp():                                    # with grey curtains, over the desk
    im, d, r = paper(22); frame_window(d, 10, 22, 53, 62, 2)
    for x0 in (0, 54):
        d.rectangle([x0, 8, x0 + 9, 88], fill=(170, 170, 164, 255))
        for x in range(x0 + 2, x0 + 9, 3): d.line([x, 8, x, 88], fill=(146, 146, 142, 255))
    d.rectangle([0, 6, 63, 8], fill=(196, 150, 90, 255))
    return im

def t_books():
    im, d, r = paper(23); books(d, r, 0, 4, 63, 90, (240, 240, 236, 255), (206, 204, 198, 255), 5)
    return im

def t_booksp():
    im, d, r = pine(24); books(d, r, 2, 20, 61, 92, (190, 126, 56, 255), (120, 80, 44, 255), 4)
    return im

def t_tv():
    im, d, r = pine(25)
    d.rectangle([6, 22, 57, 52], fill=(22, 22, 26, 255)); d.rectangle([8, 24, 55, 50], fill=(34, 36, 44, 255))
    d.polygon([(10, 26), (26, 26), (14, 48), (10, 48)], fill=(52, 56, 66, 255)); d.rectangle([30, 53, 33, 54], fill=(220, 40, 40, 255))
    d.line([32, 53, 36, 96], fill=(236, 232, 224, 255))
    return im

def t_picture():
    im, d, r = pine(26)
    d.rectangle([10, 22, 53, 58], fill=(242, 238, 226, 255))
    d.rectangle([13, 25, 50, 55], fill=(170, 200, 232, 255)); d.ellipse([-4, 40, 40, 80], fill=(74, 140, 84, 255))
    d.ellipse([26, 44, 70, 84], fill=(92, 160, 96, 255)); d.rectangle([10, 56, 53, 58], fill=(242, 238, 226, 255))
    d.ellipse([38, 28, 46, 36], fill=(250, 226, 120, 255))
    d.rectangle([10, 22, 53, 58], outline=(250, 246, 236, 255), width=3)
    return im

def t_dials():                                      # three brass dials, and antlers
    im, d, r = pine(27)
    d.rectangle([4, 36, 59, 56], fill=(96, 44, 36, 255)); d.rectangle([7, 39, 56, 53], fill=(236, 230, 214, 255))
    for cx in (18, 32, 46):
        d.ellipse([cx - 6, 40, cx + 6, 52], fill=(214, 176, 80, 255)); d.ellipse([cx - 4, 42, cx + 4, 50], fill=(246, 244, 236, 255))
        d.line([cx, 46, cx + 2, 43], fill=(30, 30, 30, 255))
    d.polygon([(26, 30), (38, 30), (32, 18)], fill=(232, 226, 210, 255))
    for sx in (-1, 1):
        d.line([32 + sx * 3, 20, 32 + sx * 14, 8], fill=(70, 50, 36, 255), width=2); d.line([32 + sx * 9, 13, 32 + sx * 9, 4], fill=(70, 50, 36, 255))
        d.line([32 + sx * 14, 8, 32 + sx * 19, 3], fill=(70, 50, 36, 255))
    return im

def t_coats():
    im, d, r = pine(28)
    d.rectangle([2, 22, 61, 25], fill=(120, 80, 44, 255))
    for x, col, tall in ((5, (88, 100, 70), 50), (20, (30, 32, 38), 58), (35, (70, 96, 150), 46), (48, (150, 150, 170), 40)):
        d.polygon([(x + 5, 24), (x - 1, 34), (x, 24 + tall), (x + 11, 24 + tall), (x + 12, 34)], fill=col + (255,))
        d.line([x + 5, 30, x + 5, 24 + tall], fill=tuple(int(c * 0.7) for c in col) + (255,))
    return im

def t_shelf():                                      # white shelves full of boxes
    r = random.Random(29); im, d = canvas(col=(232, 230, 224, 255))
    for k in range(5):
        top = 2 + k * 19
        d.rectangle([2, top, 61, top + 16], fill=(200, 198, 192, 255))
        x = 4
        while x < 56:
            wide, tall = r.randint(8, 16), r.randint(7, 14)
            col = r.choice([(170, 130, 90), (236, 236, 232), (60, 150, 70), (40, 40, 44), (210, 60, 50), (236, 200, 60), (140, 90, 160)])
            d.rectangle([x, top + 16 - tall, min(x + wide, 60), top + 16], fill=col + (255,)); x += wide + 2
        d.rectangle([0, top + 17, 63, top + 18], fill=(244, 244, 240, 255))
    return im

def t_chimney():                                    # the tall dark heater in the living room
    r = random.Random(30); im, d = canvas(col=(26, 36, 32, 255))
    for x in range(0, 64, 4):
        d.line([x, 0, x, 95], fill=(46, 62, 54, 255)); d.line([x + 1, 0, x + 1, 95], fill=(16, 22, 20, 255))
    d.rectangle([0, 0, 63, 3], fill=(60, 74, 66, 255)); d.rectangle([0, 90, 63, 95], fill=(14, 18, 16, 255))
    return im

def t_stove():                                      # the grey stone stove, with its black pipe
    r = random.Random(31); im, d = canvas(col=(232, 230, 224, 255))
    d.rectangle([24, 0, 38, 26], fill=(26, 26, 30, 255)); d.rectangle([27, 0, 30, 26], fill=(60, 60, 66, 255))
    for row, top in enumerate((26, 44, 62, 80)):
        d.rectangle([2, top, 61, top + 17], fill=vary((152, 162, 160), r, 6), outline=(112, 120, 120, 255))
        for _ in range(4):
            x = r.randint(4, 54); d.line([x, top + r.randint(2, 15), x + r.randint(4, 10), top + r.randint(2, 15)], fill=(176, 184, 182, 255))
    d.rectangle([2, 24, 61, 27], fill=(120, 128, 128, 255))
    d.rectangle([20, 46, 50, 84], fill=(18, 18, 20, 255)); d.rectangle([23, 49, 47, 81], fill=(44, 30, 24, 255))
    for x in range(25, 46, 4): d.polygon([(x, 80), (x + 4, 80), (x + 2, 80 - r.randint(8, 20))], fill=(240, 140, 40, 255))
    return im

def t_logs():                                       # firewood stacked to the ceiling
    r = random.Random(32); im, d = canvas(col=(52, 36, 26, 255))
    for y in range(0, 96, 8):
        x = -r.randint(0, 6)
        while x < 64:
            wide = r.randint(8, 13); col = vary((222, 180, 112), r, 16)
            d.polygon([(x, y + 7), (x + wide - 1, y + 7), (x + wide // 2, y)], fill=col) if r.random() < 0.5 else d.ellipse([x, y, x + wide - 1, y + 7], fill=col)
            d.point((x + wide // 2, y + 5), fill=(150, 100, 56, 255))
            x += wide
    return im

def t_washer():
    im, d, r = plaster(33)
    d.rectangle([6, 34, 57, 95], fill=(236, 238, 240, 255), outline=(150, 152, 156, 255))
    d.rectangle([6, 34, 57, 44], fill=(38, 40, 46, 255)); d.rectangle([34, 37, 52, 41], fill=(140, 220, 230, 255))
    d.ellipse([16, 50, 48, 82], fill=(60, 62, 70, 255)); d.ellipse([21, 55, 43, 77], fill=(16, 18, 24, 255)); d.arc([23, 57, 41, 75], 200, 280, fill=(120, 130, 150, 255))
    d.rectangle([8, 86, 55, 94], fill=(214, 216, 220, 255))
    return im

def t_sstove():                                     # the sauna stove, with its stones
    im, d, r = plaster(34)
    d.rectangle([26, 0, 36, 40], fill=(44, 40, 46, 255))
    d.rectangle([12, 44, 51, 95], fill=(66, 62, 62, 255), outline=(30, 28, 28, 255)); d.rectangle([22, 52, 41, 66], fill=(86, 80, 80, 255))
    d.rectangle([20, 72, 43, 92], fill=(28, 26, 26, 255), outline=(96, 90, 88, 255)); d.rectangle([40, 80, 44, 83], fill=(170, 90, 60, 255))
    for _ in range(26):
        x, y = r.randint(11, 48), r.randint(34, 44); d.ellipse([x, y, x + r.randint(4, 8), y + r.randint(3, 6)], fill=vary((150, 152, 150), r, 22))
    return im

def t_kitchen():
    r = random.Random(35); im, d = canvas(col=(236, 232, 222, 255))
    for x in range(0, 64, 16):                                                      # cupboards on the wall
        d.rectangle([x + 1, 2, x + 14, 30], fill=(246, 246, 242, 255), outline=(190, 188, 180, 255)); d.rectangle([x + 11, 24, x + 12, 27], fill=(150, 150, 150, 255))
    for y in range(34, 54, 5): d.line([0, y, 63, y], fill=(206, 200, 188, 255))     # tiles
    for x in range(0, 64, 8): d.line([x, 34, x, 54], fill=(206, 200, 188, 255))
    d.rectangle([0, 54, 63, 58], fill=(180, 122, 60, 255))                         # the worktop
    for x in range(0, 64, 16):
        d.rectangle([x + 1, 60, x + 14, 93], fill=(246, 246, 242, 255), outline=(190, 188, 180, 255)); d.rectangle([x + 3, 63, x + 4, 68], fill=(150, 150, 150, 255))
    d.rectangle([17, 60, 30, 93], fill=(40, 40, 46, 255)); d.rectangle([19, 66, 28, 84], fill=(18, 18, 22, 255)); d.rectangle([19, 62, 28, 63], fill=(200, 200, 204, 255))
    d.rectangle([36, 46, 40, 54], fill=(190, 194, 200, 255)); d.rectangle([36, 46, 46, 47], fill=(190, 194, 200, 255))
    return im

def t_shower():
    im, d, r = marble(36)
    d.rectangle([30, 6, 32, 80], fill=(176, 180, 188, 255)); d.rectangle([20, 8, 30, 10], fill=(176, 180, 188, 255))
    d.ellipse([12, 8, 24, 14], fill=(150, 154, 162, 255)); d.rectangle([24, 74, 38, 82], fill=(160, 164, 172, 255))
    pts = [(34, 76 - k * 6 + (2 if k % 2 else -2)) for k in range(10)]
    d.line([(36 + (k % 2) * 4, 78 - k * 7) for k in range(10)], fill=(200, 202, 206, 255))
    for k in range(6): d.line([14 + k * 2, 16, 13 + k * 2, 26], fill=(170, 200, 236, 255))
    return im

def t_tank():                                       # the green hot-water tank
    im, d, r = marble(37)
    d.rectangle([6, 0, 57, 6], fill=(206, 150, 84, 255))
    d.rounded_rectangle([12, 8, 51, 56], radius=8, fill=(150, 160, 112, 255), outline=(110, 120, 80, 255))
    for y in (20, 44): d.line([12, y, 51, y], fill=(120, 130, 88, 255))
    d.rectangle([28, 56, 34, 72], fill=(96, 96, 100, 255)); d.rectangle([14, 70, 48, 72], fill=(150, 150, 156, 255))
    d.rectangle([36, 60, 50, 72], fill=(96, 120, 190, 255))
    return im

def t_balcony():                                    # the glass door to the balcony
    im, d, r = paper(38)
    d.rectangle([4, 4, 59, 92], fill=(240, 240, 234, 255)); view(d, 8, 8, 55, 86)
    d.rectangle([30, 4, 33, 92], fill=(240, 240, 234, 255)); d.rectangle([34, 46, 36, 54], fill=(180, 180, 176, 255))
    d.rectangle([8, 60, 55, 62], fill=(120, 96, 70, 255))                           # the balcony rail
    for x in range(10, 55, 6): d.line([x, 62, x, 86], fill=(120, 96, 70, 255))
    return im

def t_firs():                                       # the garden's edge: snowy firs and sky
    r = random.Random(39); im, d = canvas(col=(204, 204, 255, 255))
    for k in range(7):
        cx = k * 10 + r.randint(-2, 2); top = r.randint(2, 26)
        for j in range(5):
            y = top + j * 14
            d.polygon([(cx, y), (cx - 5 - j * 2, y + 20), (cx + 5 + j * 2, y + 20)], fill=vary((34, 102, 34), r, 10))
            d.polygon([(cx, y), (cx - 3 - j, y + 7), (cx + 3 + j, y + 7)], fill=(236, 242, 248, 255))
    d.rectangle([0, 86, 63, 95], fill=(236, 240, 248, 255))
    return im

WALLS = [t_pine, t_paper, t_plaster, t_marble, t_door, t_doorx, t_dooroob, t_window, t_windowp, t_books, t_booksp, t_tv,
         t_picture, t_dials, t_coats, t_shelf, t_chimney, t_stove, t_logs, t_washer, t_sstove, t_kitchen, t_shower,
         t_tank, t_balcony, t_firs]

# ------------------------------------------------------------ floors and ceilings (64 by 64)
def f_boards():
    r = random.Random(41); im, d = canvas(64, 64); boards(d, r, 0, 0, 64, 64, (202, 150, 86), 8, upright=False)
    for k in range(8): d.line([r.randint(0, 63), k * 8, r.randint(0, 63), k * 8], fill=(150, 104, 56, 255))
    for k in range(8): x = r.randint(0, 63); d.line([x, k * 8, x, k * 8 + 7], fill=(150, 104, 56, 255))
    return im
def f_parquet():
    r = random.Random(42); im, d = canvas(64, 64); boards(d, r, 0, 0, 64, 64, (192, 122, 60), 4, upright=False, knots=False)
    for k in range(16): x = r.randint(0, 63); d.line([x, k * 4, x, k * 4 + 3], fill=(140, 84, 40, 255))
    return im
def f_laminate():
    r = random.Random(43); im, d = canvas(64, 64); boards(d, r, 0, 0, 64, 64, (216, 206, 190), 16, upright=False, line=(190, 180, 164), knots=False)
    speckle(im, r, 4); return im
def f_tiles():
    r = random.Random(44); im, d = canvas(64, 64, (120, 92, 62, 255))
    for y in range(0, 64, 16):
        for x in range(0, 64, 16): d.rectangle([x + 1, y + 1, x + 15, y + 15], fill=vary((226, 216, 196), r, 6))
    return im
def f_rug():                                        # a striped rag rug
    r = random.Random(45); im, d = canvas(64, 64)
    cols = [(206, 190, 160), (120, 86, 66), (200, 120, 130), (110, 140, 100), (150, 150, 156), (60, 56, 60), (220, 206, 180), (140, 100, 150)]
    for y in range(0, 64, 4): d.rectangle([0, y, 63, y + 3], fill=cols[(y // 4) % len(cols)] + (255,))
    speckle(im, r, 10); return im
def f_snow():
    r = random.Random(46); im, d = canvas(64, 64, (236, 240, 248, 255))
    for _ in range(40):
        x, y = r.randint(0, 63), r.randint(0, 63); d.ellipse([x, y, x + r.randint(2, 6), y + r.randint(1, 3)], fill=(216, 224, 240, 255))
    return im
def f_ceiling():
    r = random.Random(47); im, d = canvas(64, 64); boards(d, r, 0, 0, 64, 64, PINE_DARK, 4); return im

FLOORS = [f_boards, f_parquet, f_laminate, f_tiles, f_rug, f_snow, f_ceiling]

# ------------------------------------------------------------ furniture: sides are 64 by 32, tops 64 by 64
def cloth(seed, base, w=64, h=64, quilt=0):
    r = random.Random(seed); im, d = canvas(w, h, base + (255,))
    if quilt:
        for k in range(-h, w, quilt):
            d.line([k, 0, k + h, h], fill=tuple(int(c * 0.86) for c in base) + (255,)); d.line([k + h, 0, k, h], fill=tuple(int(c * 0.86) for c in base) + (255,))
    speckle(im, r, 6); return im, d, r

def b_sofa():
    im, d, r = cloth(51, (112, 32, 52), 64, 32, 8)
    d.rectangle([0, 0, 5, 31], fill=(96, 26, 44, 255)); d.rectangle([58, 0, 63, 31], fill=(96, 26, 44, 255)); d.line([0, 12, 63, 12], fill=(84, 22, 38, 255))
    return im
def b_quilt(): return cloth(52, (118, 34, 56), quilt=8)[0]
def b_lace():
    im, d, r = cloth(53, (236, 226, 202))
    for y in range(0, 64, 16):
        for x in range(0, 64, 16):
            d.polygon([(x + 8, y + 1), (x + 15, y + 8), (x + 8, y + 15), (x + 1, y + 8)], outline=(200, 186, 160, 255)); d.point((x + 8, y + 8), fill=(190, 176, 150, 255))
    return im
def b_flower():
    im, d, r = cloth(54, (244, 242, 236))
    for _ in range(16):
        x, y = r.randint(4, 59), r.randint(4, 59); col = r.choice([(226, 70, 60), (240, 150, 40), (236, 110, 120)])
        for a in range(6): d.ellipse([x + 3 * math.cos(a) - 2, y + 3 * math.sin(a) - 2, x + 3 * math.cos(a) + 2, y + 3 * math.sin(a) + 2], fill=col + (255,))
        d.ellipse([x - 1, y - 1, x + 1, y + 1], fill=(250, 220, 80, 255))
    return im
def chest(seed, w, h):
    r = random.Random(seed); im, d = canvas(w, h); boards(d, r, 0, 0, w, h, (78, 46, 34), 8, upright=False, knots=False)
    for x in (10, w - 12): d.rectangle([x, 0, x + 2, h - 1], fill=(24, 22, 22, 255))
    return im, d
def b_chest():
    im, d = chest(55, 64, 32); d.rectangle([0, 9, 63, 10], fill=(30, 20, 16, 255))
    d.rectangle([28, 8, 36, 18], fill=(214, 176, 80, 255)); d.ellipse([31, 11, 33, 13], fill=(30, 24, 20, 255)); d.rectangle([32, 13, 32, 16], fill=(30, 24, 20, 255))
    return im
def b_chesttop(): return chest(56, 64, 64)[0]
def b_chestopen():
    im, d = chest(55, 64, 32); d.rectangle([0, 0, 63, 6], fill=(214, 176, 80, 255)); d.rectangle([0, 6, 63, 8], fill=(20, 12, 10, 255))
    return im
def b_chestin():
    im, d = canvas(64, 64, (26, 16, 12, 255)); d.rectangle([0, 0, 63, 63], outline=(98, 60, 44, 255), width=4)
    for k in range(5): d.ellipse([10 + k * 9, 20 + (k % 2) * 12, 16 + k * 9, 26 + (k % 2) * 12], fill=(214, 176, 80, 255))
    return im
def b_bed():
    im, d, r = cloth(57, (170, 178, 128), 64, 32)
    for x in range(4, 64, 12):
        for y in (8, 22): d.ellipse([x, y - 3, x + 6, y + 3], outline=(196, 160, 90, 255))
    d.rectangle([0, 28, 63, 31], fill=(150, 100, 56, 255)); return im
def b_blanket():
    im, d, r = cloth(58, (202, 200, 196))
    for x in range(0, 64, 3): d.line([x, 0, x, 63], fill=(190, 188, 184, 255))
    return im
def b_bed2():
    im, d, r = cloth(59, (120, 122, 134), 64, 32, 10); d.rectangle([0, 0, 63, 7], fill=(112, 190, 200, 255)); return im
def b_blue(): return cloth(60, (112, 190, 200))[0]
def b_desk():
    r = random.Random(61); im, d = canvas(64, 32, (122, 62, 42, 255))
    for x in (2, 44):
        for y in (4, 13, 22): d.rectangle([x, y, x + 17, y + 7], fill=vary((136, 72, 48), r, 6), outline=(80, 40, 28, 255)); d.rectangle([x + 6, y + 3, x + 11, y + 4], fill=(190, 170, 110, 255))
    d.rectangle([22, 4, 41, 31], fill=(40, 26, 20, 255)); d.rectangle([0, 0, 63, 2], fill=(150, 80, 54, 255)); return im
def b_wood():
    r = random.Random(62); im, d = canvas(64, 64); boards(d, r, 0, 0, 64, 64, (192, 132, 62), 16, upright=False); return im
def b_dark():
    r = random.Random(63); im, d = canvas(64, 64); boards(d, r, 0, 0, 64, 64, (98, 72, 46), 8, upright=False); return im
def b_cab():
    r = random.Random(64); im, d = canvas(64, 32, (186, 126, 58, 255))
    for x in (1, 33):
        d.rectangle([x, 3, x + 29, 29], fill=vary((196, 136, 64), r, 5), outline=(140, 90, 40, 255))
    d.ellipse([26, 13, 30, 17], fill=(226, 180, 110, 255)); d.ellipse([34, 13, 38, 17], fill=(226, 180, 110, 255))
    d.rectangle([0, 0, 63, 2], fill=(206, 146, 74, 255)); return im
def b_half():
    im, d, r = pine(65, 32); d.rectangle([0, 0, 63, 2], fill=(226, 176, 100, 255)); return im
def b_slat():
    r = random.Random(66); im, d = canvas(64, 64, (30, 20, 16, 255))
    for y in range(0, 64, 6): d.rectangle([0, y, 63, y + 3], fill=vary((88, 54, 36), r, 8))
    return im
def b_white():
    r = random.Random(67); im, d = canvas(64, 64, (242, 242, 242, 255)); d.ellipse([10, 10, 53, 53], fill=(226, 228, 232, 255), outline=(200, 202, 206, 255))
    return im
def b_trolley():
    r = random.Random(68); im, d = canvas(64, 64, (150, 166, 130, 255))
    for y in (0, 21, 42): d.rectangle([0, y, 63, y + 3], fill=(126, 142, 108, 255))
    for _ in range(14):
        x, y = r.randint(2, 56), r.choice([6, 27, 48]); d.rectangle([x, y, x + 5, y + 12], fill=r.choice([(244, 244, 244), (90, 56, 40), (150, 200, 220), (40, 44, 48), (226, 200, 70)]) + (255,))
    return im
def b_steps():                                      # stairs: wood, with grey carpet on each step
    r = random.Random(69); im, d = canvas(64, 64, (198, 138, 68, 255))
    for y in range(0, 64, 16):
        d.rectangle([3, y + 2, 60, y + 11], fill=vary((152, 152, 150), r, 6)); d.rectangle([0, y + 13, 63, y + 15], fill=(120, 76, 36, 255))
    speckle(im, r, 5); return im

BLOCKS = [b_sofa, b_quilt, b_lace, b_flower, b_chest, b_chesttop, b_chestopen, b_chestin, b_bed, b_blanket, b_bed2, b_blue,
          b_desk, b_wood, b_dark, b_cab, b_half, b_slat, b_white, b_trolley, b_steps]

# ------------------------------------------------------------ things (see-through round the edges)
def clear(w, h): return canvas(w, h, (0, 0, 0, 0))

def cog(turn):
    im, d = clear(32, 32)
    for k in range(8):
        a = turn + k * math.pi / 4
        d.polygon([(16 + 15 * math.cos(a - 0.16), 16 + 15 * math.sin(a - 0.16)), (16 + 15 * math.cos(a + 0.16), 16 + 15 * math.sin(a + 0.16)),
                   (16 + 9 * math.cos(a + 0.3), 16 + 9 * math.sin(a + 0.3)), (16 + 9 * math.cos(a - 0.3), 16 + 9 * math.sin(a - 0.3))], fill=(214, 160, 30, 255))
    d.ellipse([5, 5, 26, 26], fill=(246, 206, 60, 255), outline=(170, 120, 20, 255)); d.ellipse([12, 12, 19, 19], fill=(0, 0, 0, 0), outline=(170, 120, 20, 255))
    d.arc([8, 8, 23, 23], 200, 280, fill=(255, 244, 170, 255))
    return im
def s_cog(): return cog(0.0)
def s_cog2(): return cog(math.pi / 8)

def chair(seat, back, frame, rockers=True, throw=None):
    im, d = clear(48, 64)
    d.rounded_rectangle([8, 4, 39, 38], radius=6, fill=back + (255,), outline=frame + (255,))
    if throw:                                           # a patterned rug over the back
        for y in range(8, 34, 5):
            for x in range(12, 36, 5): d.rectangle([x, y, x + 3, y + 3], fill=throw[((x + y) // 5) % len(throw)] + (255,))
    d.rectangle([6, 36, 41, 46], fill=seat + (255,), outline=frame + (255,))
    d.rectangle([4, 26, 8, 44], fill=frame + (255,)); d.rectangle([39, 26, 43, 44], fill=frame + (255,))
    d.rectangle([8, 46, 11, 58], fill=frame + (255,)); d.rectangle([36, 46, 39, 58], fill=frame + (255,))
    if rockers: d.arc([0, 44, 47, 62], 20, 160, fill=frame + (255,), width=3)
    return im
def s_rocker(): return chair((190, 186, 176), (176, 176, 170), (86, 52, 34), True, [(200, 70, 50), (110, 120, 70), (236, 210, 120), (60, 50, 44)])
def s_rocker2(): return chair((244, 240, 226), (246, 242, 230), (236, 236, 232), True)
def s_armchair(): return chair((66, 74, 90), (58, 66, 82), (40, 44, 56), False)

def s_globe():
    im, d = clear(40, 64)
    d.ellipse([4, 2, 35, 33], fill=(196, 214, 232, 255), outline=(120, 130, 150, 255))
    for box, col in (([8, 6, 20, 16], (236, 180, 170)), ([18, 8, 32, 20], (240, 226, 150)), ([10, 18, 18, 28], (170, 210, 150)), ([24, 22, 30, 30], (236, 170, 110))):
        d.ellipse(box, fill=col + (255,))
    d.arc([1, 0, 38, 36], 290, 110, fill=(40, 40, 44, 255), width=2); d.rectangle([18, 33, 21, 40], fill=(30, 30, 34, 255))
    d.ellipse([6, 38, 33, 46], fill=(40, 30, 28, 255)); d.rectangle([17, 44, 22, 60], fill=(40, 30, 28, 255)); d.ellipse([8, 58, 31, 63], fill=(40, 30, 28, 255))
    return im
def s_plant():
    r = random.Random(71); im, d = clear(40, 56)
    for k in range(14):
        a = -math.pi * (0.1 + 0.8 * k / 13); ln = r.randint(16, 26)
        d.line([20, 34, 20 + ln * math.cos(a), 34 + ln * math.sin(a)], fill=vary((40, 120, 60), r, 20), width=3)
    d.polygon([(10, 36), (30, 36), (27, 55), (13, 55)], fill=(196, 150, 120, 255), outline=(150, 100, 76, 255))
    return im
def s_panda():                                      # the woolly panda hat
    im, d = clear(32, 24)
    d.ellipse([3, 0, 11, 8], fill=(20, 20, 22, 255)); d.ellipse([20, 0, 28, 8], fill=(20, 20, 22, 255))
    d.ellipse([4, 3, 27, 21], fill=(244, 242, 236, 255)); d.rectangle([4, 14, 27, 21], fill=(244, 242, 236, 255))
    d.ellipse([8, 8, 14, 15], fill=(20, 20, 22, 255)); d.ellipse([17, 8, 23, 15], fill=(20, 20, 22, 255))
    d.point((11, 11), fill=(255, 255, 255, 255)); d.point((20, 11), fill=(255, 255, 255, 255)); d.ellipse([14, 16, 17, 18], fill=(20, 20, 22, 255))
    d.ellipse([0, 19, 5, 23], fill=(20, 20, 22, 255)); d.ellipse([26, 19, 31, 23], fill=(20, 20, 22, 255))
    return im
def s_bucket():                                     # the sauna's bucket and ladle
    im, d = clear(28, 32)
    d.line([20, 2, 14, 16], fill=(120, 80, 44, 255), width=2)
    d.polygon([(4, 12), (23, 12), (21, 31), (6, 31)], fill=(176, 130, 80, 255), outline=(110, 74, 40, 255))
    d.rectangle([4, 16, 23, 17], fill=(110, 74, 40, 255)); d.rectangle([5, 26, 22, 27], fill=(110, 74, 40, 255)); d.ellipse([4, 9, 23, 15], fill=(226, 206, 60, 255), outline=(110, 74, 40, 255))
    return im
def s_machine():                                    # the machine that takes everybody home
    r = random.Random(72); im, d = clear(72, 96)
    d.rectangle([10, 36, 61, 92], fill=(120, 126, 140, 255), outline=(60, 64, 76, 255), width=2)
    d.rectangle([4, 90, 67, 95], fill=(70, 74, 86, 255))
    d.rectangle([16, 42, 40, 58], fill=(20, 30, 30, 255)); d.line([18, 54, 24, 46, 30, 52, 38, 44], fill=(90, 240, 120, 255))
    for k, col in enumerate(((230, 60, 50), (240, 200, 60), (70, 200, 90))): d.ellipse([46, 42 + k * 7, 51, 47 + k * 7], fill=col + (255,))
    im.alpha_composite(cog(0.2), (12, 60)); im.alpha_composite(cog(0.6).resize((20, 20)), (40, 66))
    d.rectangle([32, 14, 39, 36], fill=(90, 96, 110, 255)); d.pieslice([14, -8, 57, 30], 20, 160, fill=(200, 206, 220, 255), outline=(90, 96, 110, 255))
    d.line([36, 14, 36, 2], fill=(90, 96, 110, 255), width=2); d.ellipse([33, 0, 39, 6], fill=(250, 220, 90, 255))
    d.line([61, 50, 68, 44, 68, 70, 61, 76], fill=(190, 120, 60, 255), width=3)
    return im
def portal(turn):
    im, d = clear(64, 80)
    for k, col in enumerate(((60, 110, 230), (120, 190, 250), (230, 244, 255), (90, 150, 240), (250, 250, 255))):
        s = k * 5; d.ellipse([s, s, 63 - s, 79 - s], fill=col + (255,))
    for k in range(10):
        a = turn + k * 0.63; rad = 6 + k * 2.6
        d.ellipse([32 + rad * math.cos(a) - 2, 40 + rad * 1.2 * math.sin(a) - 2, 32 + rad * math.cos(a) + 2, 40 + rad * 1.2 * math.sin(a) + 2], fill=(255, 255, 255, 255))
    return im
def s_portal(): return portal(0.0)
def s_portal2(): return portal(0.9)
def s_snowball():
    im, d = clear(16, 16); d.ellipse([1, 1, 14, 14], fill=(244, 248, 255, 255), outline=(190, 204, 226, 255)); d.ellipse([4, 3, 8, 6], fill=(255, 255, 255, 255)); return im

THINGS = [s_cog, s_cog2, s_rocker, s_rocker2, s_armchair, s_globe, s_plant, s_panda, s_bucket, s_machine, s_portal, s_portal2, s_snowball]

def pictures():
    """(name, picture) for everything the house needs"""
    out = []
    for fn in WALLS + FLOORS + BLOCKS + THINGS:
        out.append((fn.__name__ if fn.__name__ != "t_dooroob" else "t_oob", fn()))
    return out

def sprite_blobs():
    pics = pictures()
    return len(pics), b"".join(blob(n, im) for n, im in pics)

# ------------------------------------------------------------ the house itself
HOUSE = r"""; PAIL'S PARTY 4 - THE REAL HOUSE
;
; Three floors, from the top down.  Each floor is a map made of letters,
; one letter for each square of floor (a square is about 40 cm across).
; Lines starting with ; are remarks.  Change the maps and the house changes!
;
;   .  floor              1 to 6  floor, and "this is room number..."
;   +  where you arrive   ~  a rag rug
;   *  a piece of the machine on the floor
;   $  a piece lying on top of the furniture next to it
;   ?  maybe a piece (the room's line says how many of its ? and % are used)
;   %  maybe a piece on top of the furniture next to it
;   7 8 9  a note on the wall with the RED, BLUE and GREEN number of the code
;
; Walls:      #  pine boards   W  wallpaper   P  plaster   M  marble   F  fir trees
; On walls:   =  window   w  window with curtains   B  white bookcase   b  pine bookcase
;             T  television   J  painting   I  clocks and antlers   N  coats   Z  shelves
;             C  chimney   V  stone stove   L  firewood   A  washing machine
;             Y  sauna stove   K  kitchen   R  shower   Q  water tank   g  balcony door
; Furniture:  s  sofa   t  table   l  flowery table   x  THE CHEST (needs its code)
;             e  bed   k  blue bed   d  desk   n  bench   v  high bench   u  cupboard
;             h  half-height wall   f  folded table   o  toilet   j  trolley
;             U  the stairs you came down
; Things:     r c a  chairs   q  globe   y  plant   ^  panda hat (on a bed)
;             z  bucket (on a bench)   m  the machine   !  where Pail turns up
;             & ( )  Albert, Carbs roller, Tony
;
; @room number  floor-picture  ceiling-picture (or sky)  how-many-maybes  name
; @door letter rooms        a door that opens when those rooms have no pieces left
; @stairs letter rooms      stairs down, open when those rooms are done
; @shut letter picture words   a door that never opens, and what it says
; @say letter words         what a friend says when you come near
; @face N, E, S or W        which way you look when you arrive

@floor THE TOP FLOOR
@room 1 f_boards f_ceiling 0 Jude's Room
@room 2 f_boards f_ceiling 0 The Upstairs Hallway
@door D 1
@stairs S 2
@shut O t_oob OUT OF BOUNDS!  NOBODY GOES IN THERE.
@say & ALBERT: FIND EVERY PIECE OF THE MACHINE!
@say ( CARBS ROLLER: BAZINGER!
@face W
@map
#TTT##====#bbb###
#u$uhSSSSS....$e#
#...hSSSSS..*.ee#
#..*hhhhhh.*..ee#
#.2...........ee#
#....a........ee#
7........*...*..#
#......xxx....r.#
#..*...xxx......9
#.c.t$..........#
#*.............q#
###8####OO##DD#######
          #.1....$e#
          b...~~~.eeJ
          b&..~~~+e^#
          b.(.~~~.ee#
          #*......ee#
          #y.dd$...*#
          ###===#####
@end

@floor THE GROUND FLOOR
@room 1 f_parquet f_ceiling 0 The Living Room
@room 2 f_parquet f_ceiling 0 The Hallway
@room 3 f_tiles f_ceiling 0 The Kitchen
@room 4 f_tiles f_ceiling 0 The Toilet
@door D 1
@door E 2
@door G 2
@stairs S 1234
@shut X t_doorx THE FRONT DOOR IS LOCKED.  IT IS COLD OUT THERE!
@shut g t_balcony BRRR!  THE BALCONY IS TOO COLD TODAY.
@say ) TONY: I DID NOT EAT THE BISCUITS.  HONEST.
@face S
@map
WWWWWWWBBwwWWWW8WWW
WWWg....*d$Bff....W
WWWg.......B...xx.W
WWWW........UU....W
Wss*.*.tt...UU....W
Wss..tttt.*.UU....9
7ss...t$....1+....W
Ws$.......*..hhh..W
Wss.......CCCSSSSSW
W........*CCCSSSSSW
WBBBWDDBBBWWWWWWWWW
W2......*W3......uW
W....*...E...tt..uW
W.*......E...t$).$W
WMGGMWWXXW*......uW
M4..oM   W.....*..W
M*...M   WKKKKKKKKW
M...*M
MMMMMM
@end

@floor THE BOTTOM FLOOR
@room 1 f_laminate f_ceiling 4 The Second Living Room
@room 2 f_tiles f_ceiling 2 The Laundry
@room 3 f_tiles f_ceiling 3 The Shower Room
@room 4 f_tiles f_ceiling 2 The Sauna
@room 5 f_snow sky 0 The Garden
@door D 1
@door E 1
@door G 3
@door X 1234 t_doorx
@face E
@map
######ZZZ####PPPPP########
#UU........1D2.?..A#######
#UU+........D.?..?A#######
#....?......N?...?P#######
#V..ll..?..NPPPPPP########
#V..l%.~~~..E3.?..MY4..v##
#L...?.~~~.?E.j..?G.?.nv##
#e^..kk%kk..#?....G...zv##
##XX##===####..?..M?..nv##
F...........#.?...M..?%v##
F...........#MRRQMM#######
F...........##############
F...5....................F
F........................F
F................m.......F
F........................F
F........................F
F....................!...F
F........................F
FFFFFFFFFFFFFFFFFFFFFFFFFF
@end
"""

if __name__ == "__main__":
    pics = pictures()
    sheet = Image.new("RGB", (11 * 70 + 6, 7 * 102 + 6), (60, 60, 70))
    for i, (name, im) in enumerate(pics):
        back = Image.new("RGBA", im.size, (255, 0, 255, 255)); back.alpha_composite(im)
        sheet.paste(back.convert("RGB"), (6 + (i % 11) * 70, 6 + (i // 11) * 102))
    sheet = sheet.resize((sheet.width * 2, sheet.height * 2), Image.NEAREST)
    sheet.save("/tmp/house_sheet.png")
    print(len(pics), "pictures;", len(sprite_blobs()[1]), "bytes")
