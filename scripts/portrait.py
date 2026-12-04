"""Generate assets/portrait.svg: a halftone dot portrait in a terminal-window frame.

Positive halftone: dot size follows brightness, so skin and the whites of the
eyes get dots while hair, beard, glasses frames, pupils and the black shirt stay
dark. Highlights are compressed so the image never turns into a white blob.

Usage: python3 scripts/portrait.py path/to/photo.jpg [assets/portrait.svg]
Needs Pillow and numpy.
"""
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageOps

# Frame
W, H, BAR = 360, 407, 34
BG, BAR_BG, BORDER = "#12100e", "#25211d", "#f1ebe32b"
INK = "#d7c7b4"          # main dot colour
INK_DIM = "#3b352f"      # silhouette dots on the shirt / hair
FONT = "ui-monospace,SFMono-Regular,Menlo,Consolas,'Liberation Mono',monospace"

# Halftone grid (in SVG px)
PITCH = 3.5
R_MAX = 0.42 * PITCH     # dots never touch: caps white coverage at ~40 %
GAMMA = 1.45              # >1 pushes mid-tones down, keeps skin from glowing
R_MIN_DRAW = 0.3        # smaller dots are dropped
R_SIL = 0.5             # dim dot drawn where the person is but tone is dark

# Crop of the source photo (fractions of width/height): head and shoulders
CROP = (0.20, 0.045, 0.80, 0.66)


def person_mask(img):
    """True where the pixel belongs to the person (background is a light, flat wall)."""
    a = np.asarray(img.convert("RGB")).astype(np.float32)
    lum = a.mean(axis=2)
    sat = a.max(axis=2) - a.min(axis=2)
    bg_like = (lum > 175) & (sat < 45)
    m = Image.fromarray(np.where(bg_like, 255, 0).astype(np.uint8))
    m = m.filter(ImageFilter.MaxFilter(3)).filter(ImageFilter.MinFilter(3))
    # Flood the wall in from the top corners and sides; whatever is not reached is the person.
    w, h = m.size
    for seed in [(0, 0), (w - 1, 0), (0, h // 3), (w - 1, h // 3), (w // 2, 0)]:
        if m.getpixel(seed) == 255:
            ImageDraw.floodfill(m, seed, 128)
    bg = np.asarray(m) == 128
    person = Image.fromarray(np.where(bg, 0, 255).astype(np.uint8))
    person = person.filter(ImageFilter.MinFilter(5)).filter(ImageFilter.MaxFilter(5))
    return np.asarray(person) > 127


def _blur(a, r):
    im = Image.fromarray(np.clip(a * 255, 0, 255).astype(np.uint8))
    return np.asarray(im.filter(ImageFilter.GaussianBlur(r))).astype(np.float32) / 255.0


def tone(img, mask):
    """Luminance in 0..1, side lighting evened out and fine detail (eyes, lens rims) sharpened."""
    rgb = np.asarray(img).astype(np.float32) / 255.0
    g = rgb.mean(axis=2)
    # The photo is lit from one side. Fit a smooth plane to the skin brightness only
    # (warm, mid-tone pixels) and divide it out, so both cheeks get similar dots.
    skin = mask & (rgb[..., 0] - rgb[..., 2] > 0.08) & (g > 0.35) & (g < 0.92)
    ys, xs = np.nonzero(skin)
    A = np.c_[np.ones(len(xs)), xs / img.width, ys / img.height,
              (xs / img.width) ** 2, (ys / img.height) ** 2]
    coef, *_ = np.linalg.lstsq(A, g[ys, xs], rcond=None)
    yy, xx = np.mgrid[0:img.height, 0:img.width]
    illum = (coef[0] + coef[1] * xx / img.width + coef[2] * yy / img.height
             + coef[3] * (xx / img.width) ** 2 + coef[4] * (yy / img.height) ** 2)
    flat = g * float(np.median(illum[skin])) / np.clip(illum, 0.2, None)
    # Sharpen fine detail on top.
    # Local contrast at eye scale, so sclera vs iris and skin vs frame separate.
    m = mask.astype(np.float32)
    r = img.width / 40
    mean = _blur(np.clip(flat, 0, 1) * m, r) / np.maximum(_blur(m, r), 1e-3)
    flat = flat + 0.9 * (flat - mean)
    fine = flat + 0.8 * (flat - _blur(np.clip(flat, 0, 1), 2))
    return np.clip(fine, 0, 1.2), skin


def main(src, out):
    img = Image.open(src).convert("RGB")
    w, h = img.size
    box = tuple(int(v) for v in (CROP[0] * w, CROP[1] * h, CROP[2] * w, CROP[3] * h))
    img = img.crop(box)

    area_w, area_h = W - 20, H - BAR - 14
    scale = min(area_w / img.width, area_h / img.height)
    ox = (W - img.width * scale) / 2
    oy = BAR + 8 + (area_h - img.height * scale) / 2

    mask = person_mask(img)
    t, skin = tone(img, mask)

    # Normalise tone over the face region (skin + eyes) so the brightest skin maps near 1.
    face = t[skin]
    lo, hi = np.percentile(face, 3), np.percentile(face, 97)

    step = PITCH / scale  # source pixels per cell
    bright, dim = [], []
    y = oy + PITCH / 2
    while y < H - 8:
        x = PITCH / 2 + 4
        row = 0
        while x < W - 4:
            sx, sy = (x - ox) / scale, (y - oy) / scale
            x0, y0 = int(sx - step / 2), int(sy - step / 2)
            x1, y1 = int(sx + step / 2) + 1, int(sy + step / 2) + 1
            if x0 >= 0 and y0 >= 0 and x1 <= img.width and y1 <= img.height:
                cm = mask[y0:y1, x0:x1]
                if cm.mean() > 0.55:
                    v = float(t[y0:y1, x0:x1][cm].mean())
                    v = min(max((v - lo) / (hi - lo), 0.0), 1.0)
                    # Fade the neck and shoulders so the face carries the light.
                    fy = (y - BAR) / (H - BAR)
                    v *= 1.0 - 0.75 * min(max((fy - 0.70) / 0.25, 0.0), 1.0)
                    r = R_MAX * v ** GAMMA
                    if r >= R_MIN_DRAW:
                        bright.append((x, y, r))
                    else:
                        dim.append((x, y))
            x += PITCH
            row += 1
        y += PITCH

    def dots(items, colour, levels=12):
        """Dots as zero-length round-capped strokes, one path per size level (keeps the file small)."""
        by_level = {}
        for cx, cy, r in items:
            lvl = max(1, round(r / R_MAX * levels))
            by_level.setdefault(lvl, []).append(f"M{cx:.1f} {cy:.1f}h0")
        return "".join(
            f'<path d="{"".join(segs)}" stroke="{colour}" stroke-width="{2 * R_MAX * lvl / levels:.2f}"/>'
            for lvl, segs in sorted(by_level.items())
        )

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img">',
        f'<rect x="0" y="0" width="{W}" height="{H}" rx="14" fill="{BG}" stroke="{BORDER}"/>',
        f'<rect x="0" y="0" width="{W}" height="{BAR}" rx="12" fill="{BAR_BG}" stroke="{BORDER}"/>',
        '<circle cx="18" cy="17" r="4.5" fill="#ec7a4e"/>',
        '<circle cx="34" cy="17" r="4.5" fill="#b0a699"/>',
        '<circle cx="50" cy="17" r="4.5" fill="#7f776c"/>',
        f'<text x="{W / 2:.1f}" y="21" font-family="{FONT}" font-size="11" fill="#7f776c" '
        'text-anchor="middle">ghulam@github: ~/portrait.png</text>',
        '<g fill="none" stroke-linecap="round">',
        f'<path d="{"".join(f"M{cx:.1f} {cy:.1f}h0" for cx, cy in dim)}" stroke="{INK_DIM}" stroke-width="{2 * R_SIL}"/>',
        dots(bright, INK),
        "</g>",
        "</svg>",
    ]
    with open(out, "w") as f:
        f.write("".join(parts) + "\n")
    print(f"{out}: {len(bright)} dots, {len(dim)} silhouette dots")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    main(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else "assets/portrait.svg")
