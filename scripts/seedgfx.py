"""Drawing helpers for the procedural demo product images (Pillow + numpy)."""
import math
import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

W, H = 2400, 1800            # working canvas (downsampled 2x on export)
FONT_BOLD = next((p for p in ("/usr/share/fonts/opentype/inter/Inter-Bold.otf",
                              "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf") if __import__("os").path.exists(p)), None)


def hex2rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def font(size):
    return ImageFont.truetype(FONT_BOLD, size) if FONT_BOLD else ImageFont.load_default()


# ------------------------------------------------------------------ noise & patterns
def noise(w, h, cell, seed=0):
    rng = np.random.default_rng(seed)
    small = rng.random((max(2, int(h / cell) + 2), max(2, int(w / cell) + 2))).astype("float32")
    img = Image.fromarray((small * 255).astype("uint8")).resize((w, h), Image.BICUBIC)
    return np.asarray(img, dtype="float32") / 255.0


def _grid(w, h):
    y, x = np.mgrid[0:h, 0:w].astype("float32")
    return x, y


def to_img(arr):
    return Image.fromarray(np.clip(arr, 0, 255).astype("uint8"), "RGB")


def tint(shade, color):
    """Multiply a 0..~1.4 shade map by an RGB colour -> RGB image."""
    base = np.array(hex2rgb(color), dtype="float32")
    return to_img(shade[..., None] * base[None, None, :])


def p_leather(w, h, color, seed=1, coarse=7, fine=2.2):
    s = 0.90 + 0.09 * noise(w, h, coarse, seed) + 0.05 * noise(w, h, fine, seed + 7)
    return tint(s, color)


def p_suede(w, h, color, seed=2):
    s = 0.86 + 0.14 * noise(w, h, 1.6, seed) + 0.05 * noise(w, h, 18, seed + 3)
    return tint(s, color)


def p_quilt(w, h, color, stitch="#d9d9d9", cell=190, seed=3, puff=0.42):
    x, y = _grid(w, h)
    u, v = (x + y) / cell, (x - y) / cell
    fu, fv = u % 1.0, v % 1.0
    pillow = np.sin(np.pi * fu) * np.sin(np.pi * fv)
    light = 0.12 * (fv - fu)                       # lit from the upper left
    shade = (0.70 + puff * pillow + light) * (0.93 + 0.07 * noise(w, h, 5, seed))
    img = tint(shade, color)
    arr = np.asarray(img, dtype="float32")
    edge = np.minimum(np.minimum(fu, 1 - fu), np.minimum(fv, 1 - fv)) * cell * 0.7071
    groove = np.clip(1 - edge / 7.0, 0, 1)[..., None]
    arr = arr * (1 - 0.35 * groove)
    line = np.clip(1 - np.abs(edge - 5.5) / 2.2, 0, 1)[..., None] * (0.5 + 0.5 * np.sin((x - y) * 0.11 > 0))[..., None]
    arr = arr * (1 - line) + np.array(hex2rgb(stitch), dtype="float32") * line
    return to_img(arr)


def p_ribs(w, h, color, period=70, seed=4, angle=False):
    x, y = _grid(w, h)
    t = (x if angle else y) / period % 1.0
    shade = 0.62 + 0.45 * np.sin(np.pi * t) ** 1.4
    shade *= 0.94 + 0.06 * noise(w, h, 4, seed)
    return tint(shade, color)


def p_carbon(w, h, color="#161a20", tile=26, seed=5):
    x, y = _grid(w, h)
    i, j = (x // tile).astype(int), (y // tile).astype(int)
    checker = ((i + j) % 2).astype("float32")
    fx, fy = (x % tile) / tile, (y % tile) / tile
    a = 0.55 + 0.40 * np.sin(np.pi * fx)       # strands running one way
    b = 0.55 + 0.40 * np.sin(np.pi * fy)       # ...and the other
    shade = (checker * a + (1 - checker) * b) * (0.9 + 0.1 * noise(w, h, 3, seed))
    sheen = 0.75 + 0.5 * np.clip(np.sin((x * 0.6 + y * 0.9) / 420.0 + 0.6), 0, 1)
    return tint(shade * sheen * 1.5, color)


def p_perforated(w, h, color, pitch=34, hole=0.30, seed=6, base="leather"):
    img = p_leather(w, h, color, seed) if base == "leather" else p_suede(w, h, color, seed)
    arr = np.asarray(img, dtype="float32")
    x, y = _grid(w, h)
    row_h = pitch * 0.866
    row = np.floor(y / row_h)
    fx = ((x / pitch) + (row % 2) * 0.5) % 1.0 - 0.5
    fy = ((y / row_h) % 1.0 - 0.5) * 0.866
    d = np.sqrt(fx ** 2 + fy ** 2)
    holes = np.clip((hole - d) / 0.05, 0, 1)[..., None]
    rim = np.clip(1 - np.abs(d - hole) / 0.05, 0, 1)[..., None] * 0.10
    return to_img(arr * (1 - 0.82 * holes) * (1 + rim))


def p_mesh(w, h, color, pitch=22):
    x, y = _grid(w, h)
    a = 0.55 + 0.45 * np.abs(np.sin(np.pi * x / pitch)) * np.abs(np.sin(np.pi * y / pitch))
    cross = 0.8 + 0.2 * np.sin((x + y) * np.pi / pitch)
    return tint(a * cross * (0.92 + 0.08 * noise(w, h, 3, 9)), color)


def p_carpet(w, h, color, seed=8):
    s = 0.78 + 0.28 * noise(w, h, 1.4, seed) + 0.1 * noise(w, h, 9, seed + 1)
    return tint(s, color)


def p_brushed(w, h, color="#c9d1db", seed=10, angle=0.0):
    rng = np.random.default_rng(seed)
    streak = rng.random((h, max(8, w // 90))).astype("float32")
    img = Image.fromarray((streak * 255).astype("uint8")).resize((w, h), Image.BICUBIC)
    s = np.asarray(img, dtype="float32") / 255.0
    x, y = _grid(w, h)
    band = 0.78 + 0.32 * np.sin((x + y * 0.15) / 330.0 + 1.1) ** 2
    return tint((0.80 + 0.30 * s) * band, color)


def p_satin(w, h, color):
    x, y = _grid(w, h)
    sheen = 0.78 + 0.30 * np.sin((x * 0.8 + y) / 380.0 + 0.4) ** 2
    return tint(sheen * (0.97 + 0.03 * noise(w, h, 10, 11)), color)


def p_chrome(w, h, stops=((0, "#f4f8fc"), (.22, "#8aa0bd"), (.46, "#e6eef8"), (.58, "#2f4668"), (.82, "#b9c9de"), (1, "#f4f8fc"))):
    return vgradient(w, h, stops)


def p_foil(w, h, seed=12):
    x, y = _grid(w, h)
    fold = np.abs(((x / 120.0) % 1.0) - 0.5) * 2
    s = 0.78 + 0.28 * fold ** 1.5 + 0.07 * noise(w, h, 6, seed)
    return tint(s, "#cfd6df")


def p_fabric(w, h, color, seed=13):
    x, y = _grid(w, h)
    weave = 0.92 + 0.08 * np.sin(x * 2 * np.pi / 6) * np.sin(y * 2 * np.pi / 6)
    return tint(weave * (0.9 + 0.1 * noise(w, h, 40, seed)), color)


def vgradient(w, h, stops):
    ys = np.linspace(0, 1, h, dtype="float32")
    pos = [s[0] for s in stops]
    cols = np.array([hex2rgb(s[1]) for s in stops], dtype="float32")
    col = np.stack([np.interp(ys, pos, cols[:, k]) for k in range(3)], axis=1)
    return to_img(np.repeat(col[:, None, :], w, axis=1))


# ------------------------------------------------------------------ compositing
def studio(dark=False):
    x, y = _grid(W, H)
    cx, cy = W * 0.5, H * 0.42
    d = np.sqrt(((x - cx) / (W * 0.75)) ** 2 + ((y - cy) / (H * 0.8)) ** 2)
    if dark:
        a, b = np.array(hex2rgb("#16263f"), "float32"), np.array(hex2rgb("#050a14"), "float32")
    else:
        a, b = np.array(hex2rgb("#fbfcfe"), "float32"), np.array(hex2rgb("#d3dae5"), "float32")
    t = np.clip(d, 0, 1)[..., None] ** 1.3
    return to_img(a * (1 - t) + b * t).convert("RGBA")


def new_mask():
    return Image.new("L", (W, H), 0)


def rrect(box, radius):
    m = new_mask()
    ImageDraw.Draw(m).rounded_rectangle(box, radius=radius, fill=255)
    return m


def ellipse(box):
    m = new_mask()
    ImageDraw.Draw(m).ellipse(box, fill=255)
    return m


def poly(points):
    m = new_mask()
    ImageDraw.Draw(m).polygon(points, fill=255)
    return m


def chaikin(points, n=3):
    pts = points
    for _ in range(n):
        out = []
        for i in range(len(pts)):
            p, q = pts[i], pts[(i + 1) % len(pts)]
            out += [(0.75 * p[0] + 0.25 * q[0], 0.75 * p[1] + 0.25 * q[1]), (0.25 * p[0] + 0.75 * q[0], 0.25 * p[1] + 0.75 * q[1])]
        pts = out
    return pts


def shadow(canvas, mask, dx=0, dy=40, blur=38, opacity=0.34):
    sh = ImageChops.offset(mask, dx, dy).filter(ImageFilter.GaussianBlur(blur))
    sh = sh.point(lambda v: int(v * opacity))
    canvas.paste(Image.new("RGBA", (W, H), (10, 20, 40, 255)), (0, 0), sh)


def floor_shadow(canvas, cx, cy, rx, ry, opacity=0.25):
    m = ellipse((cx - rx, cy - ry, cx + rx, cy + ry)).filter(ImageFilter.GaussianBlur(60))
    canvas.paste(Image.new("RGBA", (W, H), (10, 20, 40, 255)), (0, 0), m.point(lambda v: int(v * opacity)))


def place(canvas, mask, fill, light=0.22, rim=0.30, drop=True, dy=36, blur=34, opacity=0.34, dx=0):
    """Paint `fill` (RGB image, canvas-sized) through `mask` with shading, rim light and a soft shadow."""
    if drop:
        shadow(canvas, mask, dx, dy, blur, opacity)
    arr = np.asarray(fill.convert("RGB"), dtype="float32")
    y = np.linspace(1 + light, 1 - light, H, dtype="float32")[:, None, None]
    arr = arr * y
    inner = mask.filter(ImageFilter.GaussianBlur(10))
    edge = ImageChops.subtract(mask, inner)
    e = np.asarray(edge, dtype="float32")[..., None] / 255.0
    arr = arr + 255 * rim * e * 0.55 - 40 * rim * e * np.linspace(0, 1, H, dtype="float32")[:, None, None]
    out = to_img(arr).convert("RGBA")
    canvas.paste(out, (0, 0), mask)


def stitch_path(canvas, mask, inset, color="#e8e8e8", dash=26, gap=16, width=6):
    """Dashed stitching that follows the inside edge of `mask`."""
    eroded = mask.filter(ImageFilter.MinFilter(3))
    for _ in range(max(1, inset // 2)):
        eroded = eroded.filter(ImageFilter.MinFilter(3))
    contour = ImageChops.subtract(eroded, eroded.filter(ImageFilter.MinFilter(3)))
    arr = np.asarray(contour, dtype="uint8")
    ys, xs = np.nonzero(arr)
    if len(xs) == 0:
        return
    order = np.arctan2(ys - ys.mean(), xs - xs.mean())
    idx = np.argsort(order)
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    step = dash + gap
    for n, k in enumerate(idx):
        if (n % step) < dash:
            d.ellipse((xs[k] - width / 2, ys[k] - width / 2, xs[k] + width / 2, ys[k] + width / 2), fill=hex2rgb(color) + (235,))
    canvas.alpha_composite(layer)


def glow_layer(canvas, draw_fn, blur=24, boost=1.6):
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    draw_fn(ImageDraw.Draw(layer))
    soft = layer.filter(ImageFilter.GaussianBlur(blur))
    for _ in range(int(boost)):
        canvas.alpha_composite(soft)
    canvas.alpha_composite(layer.filter(ImageFilter.GaussianBlur(2)))


def finish(canvas, vignette=True):
    img = canvas.convert("RGB")
    return img.resize((W // 2, H // 2), Image.LANCZOS)


def local_gradient(box, stops):
    """Vertical gradient confined to `box`, returned as a canvas-sized RGB image."""
    x0, y0, x1, y1 = [int(v) for v in box]
    img = Image.new("RGB", (W, H), (0, 0, 0))
    img.paste(vgradient(max(1, x1 - x0), max(1, y1 - y0), stops), (x0, y0))
    return img


CHROME = ((0, "#fbfdff"), (.18, "#7f93ad"), (.40, "#eef4fb"), (.52, "#1f334f"), (.75, "#a9bad1"), (1, "#f2f7fc"))
