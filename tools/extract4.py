#!/usr/bin/env python3
"""Cut Danky Boy, SuperBall, Derp 10.53 and the Dank Bomb out of their
scanned cards.  Nothing is redrawn: the figure is whatever marker is
joined to the biggest blob in its box; the lilac card, the name written
above it, stray dots and the smudge by Derp's arm are left behind."""
import os, sys
import numpy as np
from PIL import Image, ImageFilter
from scipy import ndimage as ndi
Image.MAX_IMAGE_PIXELS = None
SRC = "/home/claude/work4/scan4.png"
OUT = "/home/claude/work4/out"
K = 6.0                       # scan dots for one dot of the overview picture
BOX = {                       # in overview dots: left, top, right, bottom
    "danky":     (50, 121, 500, 720),
    "superball": (600, 280, 920, 580),
    "derp":      (1045, 225, 1450, 720),
    "dankbomb":  (1640, 120, 1900, 490),
}

def cut(name, scan):
    x0, y0, x1, y1 = [int(v * K) for v in BOX[name]]
    im = scan.crop((x0, y0, min(scan.width, x1), y1))
    im = im.resize((im.width // 2, im.height // 2), Image.LANCZOS)
    im = im.filter(ImageFilter.MedianFilter(5))
    a = np.asarray(im).astype(np.int16)
    mx, mn = a.max(axis=2), a.min(axis=2)
    colour = (mx - mn) > 42
    # Black marker is very black and thick.  The smudge by Derp's arm is
    # dark grey: it is not black enough to count, and anything that is not
    # within a hair of true black marker is left out.
    core = ndi.binary_opening(mx < 55, structure=np.ones((9, 9)))
    black = ndi.binary_dilation(core, structure=np.ones((7, 7))) & (mx < 110)
    fg = black | ndi.binary_opening(colour, structure=np.ones((5, 5)))
    joined = ndi.binary_closing(fg, structure=np.ones((9, 9)))
    lab, n = ndi.label(joined, structure=np.ones((3, 3)))
    sizes = ndi.sum(joined, lab, range(1, n + 1))
    keep = lab == 1 + int(np.argmax(sizes))
    fg &= keep
    lab, n = ndi.label(fg, structure=np.ones((3, 3)))            # loose specks go too
    sizes = ndi.sum(fg, lab, range(1, n + 1))
    fg = np.isin(lab, [i + 1 for i in range(n) if sizes[i] >= 600])
    holes = ndi.binary_fill_holes(fg) & ~fg
    rgba = np.zeros(a.shape[:2] + (4,), dtype=np.uint8)
    rgba[..., :3] = np.asarray(im)
    rgba[holes & (mx > 150), :3] = 255       # card showing through: make it white
    rgba[black & fg, :3] = np.minimum(rgba[black & fg, :3], 40)
    rgba[..., 3] = np.where(fg | holes, 255, 0)
    ys, xs = np.where(rgba[..., 3] > 0)
    out = Image.fromarray(rgba, "RGBA").crop((xs.min(), ys.min(), xs.max() + 1, ys.max() + 1))
    out.save(os.path.join(OUT, name + ".png"))
    print(name, out.size)
    return out

def turn(layer, centre, degrees_up):
    """Turn a picture about a point, clockwise on the page for a part that
    points down and to the left, so that it swings up towards level."""
    return np.asarray(Image.fromarray(layer, "RGBA").rotate(-degrees_up, resample=Image.BICUBIC,
                                                            center=centre)).copy()

def derp_firing():
    """Derp 10.53 with his arm cannon held out straight and level.  The arm
    is his own.  It is lifted off the body; the fist is swung about the
    elbow until it points the way the upper arm does; the whole arm is
    turned about the shoulder until it lies flat; and each column is slid
    up or down a little so that the arm is straight."""
    who = Image.open(os.path.join(OUT, "derp.png")).convert("RGBA")
    a = np.asarray(who).copy()
    h, w = a.shape[:2]
    dark = (a[..., 3] > 0) & (a[..., :3].max(axis=2) < 60)
    red = (a[..., 3] > 0) & (a[..., 0] > 110) & (a[..., 1] < 70) & (a[..., 2] < 70)
    ys, xs = np.where(red)
    torso_left, torso_top, torso_bottom = xs.min(), ys.min(), ys.max()
    cut_x = torso_left - 18                              # where the arm leaves the body
    zone = np.zeros_like(dark)
    zone[torso_top - 10: torso_bottom + 60, :cut_x] = True
    lab, n = ndi.label(dark & zone, structure=np.ones((3, 3)))
    sizes = ndi.sum(dark & zone, lab, range(1, n + 1))
    arm = lab == 1 + int(np.argmax(sizes))
    arm = ndi.binary_dilation(arm, structure=np.ones((5, 5))) & (a[..., 3] > 0) & zone
    ys, xs = np.where(arm)
    shoulder = (float(cut_x), float(ys[xs >= cut_x - 6].mean()))
    # the fist is the part below the row where the arm stops reaching the shoulder
    reach = np.array([xs[ys == y].max() if (ys == y).any() else -1 for y in range(h)])
    below = [y for y in range(int(shoulder[1]), h) if 0 <= reach[y] < cut_x - 40]
    notch = below[0]
    fist = arm & (np.arange(h)[:, None] >= notch)
    upper = arm & ~fist
    fy, fx = np.where(fist)
    top = fy <= notch + 6
    elbow = (float(fx[top].mean()), float(notch))
    droop = np.degrees(np.arctan2(fy.mean() - elbow[1], elbow[0] - fx.mean()))
    pad = 600
    def lifted(mask):
        layer = np.zeros((h + 2 * pad, w + 2 * pad, 4), dtype=np.uint8)
        layer[pad:pad + h, pad:pad + w][mask] = a[mask]
        return layer
    f = turn(lifted(fist), (elbow[0] + pad, elbow[1] + pad), droop)
    # bring the fist up level with the middle of the upper arm at the elbow
    uy, ux = np.where(upper)
    near = np.abs(ux - elbow[0]) < 30
    rise = int(round(elbow[1] - uy[near].mean())) if near.any() else 0
    f = np.roll(f, -rise, axis=0)
    whole = Image.fromarray(lifted(upper), "RGBA")
    whole.alpha_composite(Image.fromarray(f, "RGBA"))
    l = np.asarray(whole).copy()
    alpha = l[..., 3] > 128
    ly, lx = np.where(alpha)
    tip = lx <= lx.min() + 60
    slope = np.degrees(np.arctan2(ly[tip].mean() - (shoulder[1] + pad), (shoulder[0] + pad) - lx[tip].mean()))
    l = turn(l, (shoulder[0] + pad, shoulder[1] + pad), slope)
    # straighten: slide each column so the middle of the arm sits at shoulder height
    alpha = l[..., 3] > 128
    cols = np.where(alpha.any(axis=0))[0]
    mid = np.array([np.where(alpha[:, c])[0].mean() for c in cols])
    mid = ndi.uniform_filter1d(mid, size=61, mode="nearest")
    for c, m in zip(cols, mid):
        l[:, c] = np.roll(l[:, c], int(round(shoulder[1] + pad - m)), axis=0)
    # the body keeps the first bit of the arm, just as drawn, so the level
    # arm has a shoulder to join on to
    body = a.copy()
    body[arm & (np.arange(w)[None, :] < cut_x - 70)] = 0
    canvas = np.zeros((h + 2 * pad, w + 2 * pad, 4), dtype=np.uint8)
    canvas[pad:pad + h, pad:pad + w] = body
    out = Image.fromarray(canvas, "RGBA")
    out.alpha_composite(Image.fromarray(l, "RGBA"))
    o = np.asarray(out)
    xs = np.where((o[..., 3] > 0).any(axis=0))[0]
    # same height and same right-hand edge as the resting picture, so that
    # only the arm side grows and the two pictures line up in the game
    out = out.crop((xs.min(), pad, pad + w, pad + h))
    out.save(os.path.join(OUT, "derp_fire.png"))
    print("derp_fire", out.size, "fist swung %.0f degrees, arm turned %.0f, grows %d wider" % (droop, slope, out.width - w))

if __name__ == "__main__":
    scan = Image.open(SRC).convert("RGB")
    for name in (sys.argv[1:] or BOX):
        cut(name, scan)
    derp_firing()
