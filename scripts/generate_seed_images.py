"""Regenerate the demo catalogue images in app/seed/images/ (run: python scripts/generate_seed_images.py).

Seven products use real photos already in the project (client reference + uploads); everything
else is drawn with Pillow/numpy so the demo needs no downloads.
"""
import math
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageOps

sys.path.insert(0, str(Path(__file__).parent))
from seedgfx import *  # noqa: F401,F403,E402

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "app" / "seed" / "images"
STATIC = ROOT / "app" / "static"


# ------------------------------------------------------------------ real photos
def photo(src, pad_white=False, crop=None):
    im = Image.open(src).convert("RGB")
    if crop:
        im = im.crop(crop)
    if pad_white:
        im = ImageOps.contain(im, (1200, 900), Image.LANCZOS)
        bg = Image.new("RGB", (1200, 900), (255, 255, 255))
        bg.paste(im, ((1200 - im.width) // 2, (900 - im.height) // 2))
        return bg
    return ImageOps.fit(im, (1200, 900), Image.LANCZOS, centering=(0.5, 0.5))


REF = STATIC / "images" / "client-reference"
UP = STATIC / "uploads"
UPLOAD_STEER = next(UP.glob("ed19dde2*.webp"), None)
UPLOAD_VINYL = next(UP.glob("4c925bb8*.webp"), None)


# ------------------------------------------------------------------ object renderers
def seat(side="#15181d", centre="#15181d", stitch="#d8d8d8", pattern="quilt", accent=None):
    c = studio()
    for cx in (620, 1780):
        _seat_at(c, cx, side, centre, stitch, pattern, accent)
    return finish(c)


def _seat_at(c, cx, side, centre, stitch, pattern, accent):
    floor_shadow(c, cx, 1640, 640, 60)
    fills = {"side": p_leather(W, H, side), "centre": None}
    if pattern == "quilt":
        fills["centre"] = p_quilt(W, H, centre, stitch, cell=170)
    elif pattern == "mesh":
        fills["centre"] = p_mesh(W, H, centre, pitch=24)
    else:
        fills["centre"] = p_perforated(W, H, centre, pitch=36)
    # headrest + posts
    for px in (cx - 90, cx + 90):
        place(c, rrect((px - 24, 400, px + 24, 520), 12), p_brushed(W, H, "#9aa4b2"), drop=False)
    head = rrect((cx - 190, 170, cx + 190, 450), 110)
    place(c, head, p_leather(W, H, side), light=0.18)
    place(c, rrect((cx - 140, 215, cx + 140, 405), 80), fills["centre"], drop=False, rim=0.15)
    stitch_path(c, head, 26, stitch)
    # backrest
    back = rrect((cx - 470, 470, cx + 470, 1300), 190)
    place(c, back, fills["side"], light=0.2)
    centre_m = rrect((cx - 290, 540, cx + 290, 1230), 90)
    place(c, centre_m, fills["centre"], drop=False, rim=0.25)
    if accent:
        for sx in (-1, 1):
            band = rrect((cx + sx * 350 - 24, 600, cx + sx * 350 + 24, 1170), 24)
            place(c, band, p_leather(W, H, accent), drop=False, rim=0.1)
    stitch_path(c, centre_m, 14, stitch)
    stitch_path(c, back, 30, stitch)
    # cushion
    cush = rrect((cx - 560, 1330, cx + 560, 1620), 140)
    place(c, cush, fills["side"], light=0.2, dy=50)
    cm = rrect((cx - 340, 1375, cx + 340, 1580), 70)
    place(c, cm, fills["centre"], drop=False, rim=0.2)
    stitch_path(c, cm, 12, stitch)
    stitch_path(c, cush, 30, stitch)


def mats(color="#14171c", binding="#14171c", pattern="ribs", stitch=None):
    c = studio()
    boxes = [((250, 150, 1130, 1010), True), ((1270, 150, 2150, 1010), False),
             ((250, 1110, 1130, 1630), False), ((1270, 1110, 2150, 1630), False)]

    def mat_mask(box, inset=0, heel=False):
        x0, y0, x1, y1 = [b + (inset if k in (0, 1) else -inset) for k, b in enumerate(box)]
        m = rrect((x0, y0, x1, y1), 90)
        cut = poly([(x0 - 2, y0 - 2), (x0 + 330, y0 - 2), (x0 - 2, y0 + 250)])
        return ImageChops.subtract(m, cut) if heel else m

    for n, (box, heel) in enumerate(boxes):
        outer = mat_mask(box, 0, heel)
        inner = mat_mask(box, 34, heel)
        place(c, outer, p_satin(W, H, binding) if binding != color else p_leather(W, H, binding), light=0.15, dy=26, blur=26)
        if pattern == "ribs":
            fill = p_ribs(W, H, color, period=62)
        elif pattern == "diamond":
            fill = p_quilt(W, H, color, stitch or "#c8c8c8", cell=150, puff=0.5)
        else:
            fill = p_carpet(W, H, color)
        place(c, inner, fill, drop=False, rim=0.18, light=0.12)
        if stitch and pattern != "diamond":
            stitch_path(c, inner, 12, stitch)
        if heel:
            pad = rrect((box[0] + 220, box[3] - 330, box[0] + 600, box[3] - 120), 90)
            place(c, pad, p_leather(W, H, "#101216"), drop=False, rim=0.2)
    return finish(c)


def steering(color="#15181d", stitch="#2f7bff", pattern="perf", grip=None):
    c = studio()
    cx, cy = W // 2, 880
    floor_shadow(c, cx, 1560, 760, 60, 0.18)
    # hub and spokes (the wheel behind the cover)
    hub = ellipse((cx - 230, cy - 230, cx + 230, cy + 230))
    spokes = ImageChops.lighter(rrect((cx - 560, cy - 70, cx + 560, cy + 70), 60), rrect((cx - 70, cy, cx + 70, cy + 600), 60))
    place(c, spokes, p_brushed(W, H, "#3a424f"), drop=False)
    place(c, hub, p_leather(W, H, "#1c2027"), light=0.25)
    # ring
    outer = ellipse((cx - 700, cy - 700, cx + 700, cy + 700))
    inner = ellipse((cx - 500, cy - 500, cx + 500, cy + 500))
    ring = ImageChops.subtract(outer, inner)
    if pattern == "perf":
        fill = p_perforated(W, H, color, pitch=30, hole=0.32)
    elif pattern == "carbon":
        fill = p_carbon(W, H, "#15191f", tile=22)
    else:
        fill = p_suede(W, H, color)
    x, y = np.mgrid[0:H, 0:W].astype("float32")[::-1][0], None
    place(c, ring, fill, light=0.1, dy=42, blur=40)
    # conic highlight to suggest a rounded rim
    yy, xx = np.mgrid[0:H, 0:W].astype("float32")
    theta = np.arctan2(yy - cy, xx - cx)
    spec = 0.5 + 0.5 * np.cos(theta + math.radians(135))
    radial = np.sqrt((xx - cx) ** 2 + (yy - cy) ** 2)
    crown = np.clip(1 - np.abs(radial - 600) / 100, 0, 1) ** 2
    hi = Image.fromarray((np.clip(crown * spec * 150, 0, 255)).astype("uint8"))
    c.paste(Image.new("RGBA", (W, H), (255, 255, 255, 255)), (0, 0), ImageChops.multiply(hi, ring))
    # stitching along the middle of the rim
    mid = ImageChops.subtract(ellipse((cx - 608, cy - 608, cx + 608, cy + 608)), ellipse((cx - 592, cy - 592, cx + 592, cy + 592)))
    arr = np.asarray(mid)
    ys, xs = np.nonzero(arr)
    order = np.argsort(np.arctan2(ys - cy, xs - cx))
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    for n, k in enumerate(order):
        if n % 30 < 18:
            d.ellipse((xs[k] - 4, ys[k] - 4, xs[k] + 4, ys[k] + 4), fill=hex2rgb(stitch) + (255,))
    c.alpha_composite(layer)
    if grip:
        for sx in (-1, 1):
            g = ellipse((cx + sx * 600 - 85, cy - 130, cx + sx * 600 + 85, cy + 130))
            place(c, ImageChops.multiply(g, ring), p_leather(W, H, grip), drop=False, rim=0.3)
    return finish(c)


def roll(kind="carbon", color="#15181d", tint2=None):
    c = studio()
    floor_shadow(c, W // 2, 1560, 900, 70, 0.2)
    sheet = poly([(430, 1130), (1990, 1130), (2280, 1640), (260, 1640)])
    top, bottom = 560, 1160

    def tex(w, h):
        if kind == "carbon":
            return p_carbon(w, h, color)
        if kind == "chrome":
            return p_chrome(w, h)
        return p_satin(w, h, color)

    place(c, sheet, tex(W, H), light=0.1, rim=0.2, dy=18, blur=20, opacity=0.25)
    body = rrect((520, top, 1840, bottom), 24)
    prof = vgradient(W, H, ((0, "#555555"), (.18, "#f0f0f0"), (.34, "#ffffff"), (.62, "#a9a9a9"), (1, "#3d3d3d")))
    base = tex(W, H)
    shade = ImageChops.multiply(base, prof)
    boosted = ImageChops.add(shade, base.point(lambda v: int(v * 0.25)))
    place(c, body, boosted, light=0.0, rim=0.05, dy=34)
    end = ellipse((440, top, 640, bottom))
    place(c, end, p_satin(W, H, "#f2f2f2"), drop=False, rim=0.2)
    core = ellipse((505, top + 230, 575, bottom - 230))
    place(c, core, p_satin(W, H, "#3a3a3a"), drop=False)
    sw = ellipse((1790, top, 1890, bottom))
    place(c, sw, ImageChops.multiply(tex(W, H), vgradient(W, H, ((0, "#2b2b2b"), (1, "#101010")))), drop=False, rim=0.0)
    return finish(c)


def swatches(specs, bolt=True):
    c = studio()
    floor_shadow(c, W // 2, 1600, 900, 70, 0.18)
    angles = [-9, 3, 12]
    centres = [(760, 930), (1240, 900), (1680, 960)]
    for (kind, color), ang, (cx, cy) in zip(specs, angles, centres):
        layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        w2, h2 = 560, 740
        m = rrect((cx - w2 // 2, cy - h2 // 2, cx + w2 // 2, cy + h2 // 2), 28)
        if kind == "leather":
            fill = p_leather(W, H, color, coarse=9)
        elif kind == "suede":
            fill = p_suede(W, H, color)
        else:
            fill = p_perforated(W, H, color, pitch=38)
        tmp = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        place(tmp, m, fill, light=0.12)
        stitch_path(tmp, m, 28, "#e9e9e9", dash=30, gap=18)
        fold = poly([(cx + w2 // 2 - 140, cy - h2 // 2), (cx + w2 // 2, cy - h2 // 2), (cx + w2 // 2, cy - h2 // 2 + 140)])
        tmp.paste(Image.new("RGBA", (W, H), (255, 255, 255, 90)), (0, 0), ImageChops.multiply(fold, m))
        rot = tmp.rotate(ang, resample=Image.BICUBIC, center=(cx, cy))
        c.alpha_composite(rot)
    return finish(c)


def car_cover(color="#aab3bf", body="sedan", logo="#0a66e8", quilted=False):
    c = studio()
    x0, x1, y0, y1 = 150, 2250, 470, 1470
    floor_shadow(c, W // 2, 1620, 1000, 60, 0.3)
    shapes = {
        "sedan": [(0, 1), (0, .62), (.07, .5), (.25, .44), (.35, .16), (.5, 0), (.66, .02), (.77, .38), (.92, .5), (1, .72), (1, 1)],
        "suv": [(0, 1), (0, .55), (.09, .44), (.19, .12), (.31, 0), (.8, 0), (.9, .2), (.97, .5), (1, .72), (1, 1)],
    }
    pts = [(x0 + x * (x1 - x0), y0 + y * (y1 - y0)) for x, y in chaikin(shapes[body], 2)]
    for wx in (0.2, 0.78):
        cx, cy = x0 + wx * (x1 - x0), y1 - 20
        place(c, ellipse((cx - 190, cy - 190, cx + 190, cy + 190)), p_leather(W, H, "#101318"), drop=False)
        place(c, ellipse((cx - 105, cy - 105, cx + 105, cy + 105)), p_brushed(W, H, "#8a95a4"), drop=False)
    mask = poly(pts)
    yy, xx = np.mgrid[0:H, 0:W].astype("float32")
    folds = 0.84 + 0.16 * np.sin(xx / 105.0 + yy / 240.0) * np.sin(xx / 330.0 + 1.0)
    src = p_quilt(W, H, color, "#c9d6e6", cell=240, puff=0.3) if quilted else p_fabric(W, H, color)
    base = np.asarray(src, dtype="float32") * folds[..., None]
    base = base * (1 - 0.30 * np.clip((yy - 1330) / 140.0, 0, 1)[..., None])
    place(c, mask, to_img(base), light=0.30, rim=0.4, dy=30)
    strap = rrect((x0 + 40, y1 - 150, x1 - 40, y1 - 120), 12)
    place(c, ImageChops.multiply(strap, mask), p_leather(W, H, "#1a1d22"), drop=False, rim=0.0)
    badge = rrect((1560, 760, 1860, 840), 26)
    place(c, ImageChops.multiply(badge, mask), p_satin(W, H, logo), drop=False, rim=0.1)
    return finish(c)


def led_dash(color_a="#27d3ff", color_b="#7a5cff"):
    c = studio(dark=True)
    dash = poly([(-20, 980), (500, 740), (1300, 680), (2000, 740), (2420, 860), (2420, 1820), (-20, 1820)])
    place(c, dash, vgradient(W, H, ((0, "#34496b"), (.5, "#1a2740"), (1, "#0b121f"))), light=0.05, drop=False, rim=0.35)
    pane = poly([(-20, 1180), (560, 960), (1320, 900), (2000, 950), (2420, 1060), (2420, 1820), (-20, 1820)])
    place(c, pane, vgradient(W, H, ((0, "#1b2a45"), (1, "#080d18"))), drop=False, rim=0.2)
    wheel = ImageChops.subtract(ellipse((160, 940, 1000, 1780)), ellipse((300, 1080, 860, 1640)))
    place(c, wheel, p_leather(W, H, "#243149"), drop=False, rim=0.5)
    screen = rrect((1000, 1030, 1560, 1290), 34)
    place(c, screen, vgradient(W, H, ((0, "#15395f"), (1, "#0c1d33"))), drop=False, rim=0.3)
    for k in range(3):
        place(c, rrect((1030 + k * 170, 1070, 1160 + k * 170, 1130), 14), p_satin(W, H, "#2a6fb0"), drop=False, rim=0.0)
    for k in range(4):
        place(c, rrect((1700 + k * 150, 1120, 1790 + k * 150, 1300), 18), p_leather(W, H, "#0e1624"), drop=False, rim=0.3)

    def lines(dr):
        dr.line([(40, 1150), (540, 950), (1320, 890), (2020, 940), (2380, 1050)], fill=hex2rgb(color_a) + (255,), width=18, joint="curve")
        dr.line([(40, 1225), (560, 1025), (1330, 965), (2020, 1015), (2380, 1125)], fill=hex2rgb(color_b) + (255,), width=12, joint="curve")
        dr.line([(980, 1010), (1580, 1010)], fill=hex2rgb(color_a) + (255,), width=8)
        dr.arc((1500, 1380, 2500, 2380), 200, 262, fill=hex2rgb(color_b) + (255,), width=14)
    glow_layer(c, lines, blur=30, boost=2)
    return finish(c)


def sill_plates(text="AUTOLUXE", led="#37a7ff", zoom=False):
    c = studio()
    plates = [(220, 250, 2180, 560), (220, 700, 2180, 1010), (220, 1150, 1180, 1460), (1220, 1150, 2180, 1460)]
    if zoom:
        plates = [(80, 560, 2320, 1000)]
    for (x0, y0, x1, y1) in plates:
        m = rrect((x0, y0, x1, y1), 70)
        place(c, m, p_brushed(W, H, "#cbd3dd"), light=0.2, rim=0.5, dy=30)
        inner = rrect((x0 + 28, y0 + 28, x1 - 28, y1 - 28), 48)
        place(c, inner, p_brushed(W, H, "#aeb8c5", seed=21), drop=False, rim=0.2, light=0.1)
        ImageDraw.Draw(c).rounded_rectangle((x0 + 26, y0 + 26, x1 - 26, y1 - 26), radius=48, outline=hex2rgb(led) + (255,), width=6)
        f = font(int((y1 - y0) * 0.36))
        tw = ImageDraw.Draw(c).textlength(text, font=f)
        d = ImageDraw.Draw(c)
        d.text(((x0 + x1) / 2 - tw / 2 + 3, (y0 + y1) / 2 - (y1 - y0) * 0.2 + 4), text, font=f, fill=(255, 255, 255, 140))
        d.text(((x0 + x1) / 2 - tw / 2, (y0 + y1) / 2 - (y1 - y0) * 0.2), text, font=f, fill=(46, 56, 72, 255))

        def edge(dr, b=(x0 + 26, y0 + 26, x1 - 26, y1 - 26)):
            dr.rounded_rectangle(b, radius=48, outline=hex2rgb(led) + (255,), width=9)
        glow_layer(c, edge, blur=14, boost=1)
    return finish(c)


def handles(style="chrome"):
    c = studio()
    pos = [(300, 300), (1280, 300), (300, 1010), (1280, 1010)]
    for (x0, y0) in pos:
        m = ImageChops.subtract(rrect((x0, y0, x0 + 820, y0 + 400), 190), rrect((x0 + 120, y0 + 130, x0 + 700, y0 + 270), 70))
        fill = local_gradient((x0, y0, x0 + 820, y0 + 400), CHROME) if style == "chrome" else p_carbon(W, H, "#14181e", tile=24)
        place(c, m, fill, light=0.0, rim=0.5, dy=34)
        place(c, rrect((x0 + 120, y0 + 130, x0 + 700, y0 + 270), 70).filter(ImageFilter.GaussianBlur(1)), p_leather(W, H, "#1b212b"), drop=False, rim=0.0, light=0.0) if False else None
    return finish(c)


def mirrors():
    c = studio()
    outline = chaikin([(0, .5), (.12, .08), (.7, 0), (1, .22), (1, .8), (.7, 1), (.12, .92)], 3)
    for flip, ox in ((False, 280), (True, 1290)):
        pts = [(ox + (1 - x if flip else x) * 830, 560 + y * 640) for x, y in outline]
        body = poly(pts)
        place(c, body, p_carbon(W, H, "#14181e", tile=24), light=0.05, rim=0.55, dy=44)
        fx = ox + (80 if not flip else 150)
        face = rrect((fx, 650, fx + 600, 1110), 230)
        place(c, face, local_gradient((fx, 650, fx + 600, 1110), ((0, "#6d7f99"), (.45, "#d4deec"), (1, "#25303f"))), drop=False, rim=0.3)
    return finish(c)


def caps(blue="#1a73ff", single=False):
    c = studio()
    pos = [(1200, 900)] if single else [(700, 560), (1700, 560), (700, 1230), (1700, 1230)]
    r = 560 if single else 270
    yy, xx = np.mgrid[0:H, 0:W].astype("float32")
    for (cx, cy) in pos:
        circle = ellipse((cx - r, cy - r, cx + r, cy + r))
        theta = np.arctan2(yy - cy, xx - cx)
        rad = np.sqrt((xx - cx) ** 2 + (yy - cy) ** 2) / r
        s = (0.72 + 0.30 * np.cos(2 * theta + 0.5) ** 2) * (0.92 + 0.08 * np.sin(rad * 60))
        base = np.asarray(p_brushed(W, H, "#c9d1db"), dtype="float32") * s[..., None] * 0.95
        place(c, circle, to_img(base), light=0.1, rim=0.5, dy=30)
        ring = ImageChops.subtract(ellipse((cx - r * 0.62, cy - r * 0.62, cx + r * 0.62, cy + r * 0.62)),
                                   ellipse((cx - r * 0.5, cy - r * 0.5, cx + r * 0.5, cy + r * 0.5)))
        place(c, ring, p_satin(W, H, blue), drop=False, rim=0.3)
        place(c, ellipse((cx - r * 0.34, cy - r * 0.34, cx + r * 0.34, cy + r * 0.34)), p_brushed(W, H, "#8d98a8", seed=33), drop=False, rim=0.35)
    return finish(c)


def phone_holder(body="#12161c", screen=("#1d5fd6", "#2fd4c7")):
    c = studio()
    floor_shadow(c, W // 2, 1560, 900, 60, 0.2)
    dash = rrect((200, 1320, 2200, 1700), 90)
    place(c, dash, p_leather(W, H, "#1b2028"), light=0.12, rim=0.25)
    pad = rrect((1040, 1250, 1360, 1345), 40)
    place(c, pad, p_satin(W, H, "#0e1217"), drop=False)
    stem = rrect((1170, 1050, 1230, 1280), 28)
    place(c, stem, p_brushed(W, H, "#8c97a6"), drop=False)
    ball = ellipse((1130, 990, 1270, 1130))
    place(c, ball, p_brushed(W, H, "#a2adbb"), drop=False)
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ph = rrect((860, 140, 1540, 1060), 90)
    place(layer, ph, p_satin(W, H, body), light=0.1, rim=0.5, dy=40)
    scr = rrect((885, 175, 1515, 1025), 68)
    place(layer, scr, vgradient(W, H, ((0, screen[0]), (1, screen[1]))), drop=False, rim=0.1, light=0.0)
    d = ImageDraw.Draw(layer)
    for k in range(4):
        d.rounded_rectangle((950, 320 + k * 150, 1450, 420 + k * 150), radius=26, fill=(255, 255, 255, 60 + k * 10))
    d.rounded_rectangle((1090, 195, 1310, 225), radius=14, fill=(8, 12, 20, 255))
    c.alpha_composite(layer.rotate(-9, resample=Image.BICUBIC, center=(1200, 1040)))
    ring = ellipse((1075, 805, 1325, 1055))
    place(c, ImageChops.subtract(ring, ellipse((1115, 845, 1285, 1015))), p_brushed(W, H, "#b8c2d0"), drop=False, rim=0.3)
    return finish(c)


def sunshade(folded=False):
    c = studio()
    floor_shadow(c, W // 2, 1560, 900, 60, 0.2)
    shape = poly([(430, 380), (1970, 380), (2180, 1500), (220, 1500)])
    notch = rrect((1090, 330, 1310, 520), 30)
    shape = ImageChops.subtract(shape, notch)
    place(c, shape, p_foil(W, H), light=0.16, rim=0.4, dy=40)
    bind = ImageChops.subtract(shape, shape.filter(ImageFilter.MinFilter(21)))
    place(c, bind, p_leather(W, H, "#14171c"), drop=False, rim=0.0)
    sun = ellipse((1010, 780, 1390, 1160))
    place(c, sun, p_satin(W, H, "#1b212b"), drop=False, rim=0.2)
    d = ImageDraw.Draw(c)
    f = font(120)
    tw = d.textlength("AL", font=f)
    d.text((1200 - tw / 2, 905), "AL", font=f, fill=(230, 238, 250, 255))
    return finish(c)


def window_pane(vlt=35, label=None):
    c = studio(dark=False)
    sky = vgradient(W, H, ((0, "#4aa3ef"), (.40, "#bfe0fa"), (.58, "#ffe9c4"), (.59, "#6a8f5a"), (1, "#3f5a3a")))
    glass = poly(chaikin([(260, 1520), (520, 560), (1000, 340), (1500, 330), (1960, 470), (2160, 1520)], 1))
    place(c, glass, sky, light=0.0, rim=0.45, dy=40)
    alpha = int(255 * (1 - vlt / 100.0) * 0.9)
    right = ImageChops.multiply(glass, poly([(1200, 0), (W, 0), (W, H), (1200, H)]))
    veil = Image.new("RGBA", (W, H), (6, 10, 16, 0))
    veil.putalpha(right.point(lambda v: v * alpha // 255))
    c.alpha_composite(veil)
    d = ImageDraw.Draw(c)
    d.line([(1200, 340), (1200, 1520)], fill=(255, 255, 255, 230), width=6)
    f = font(120)
    for txt, x in (("CLEAR", 700), (label or f"{vlt}% VLT", 1700)):
        tw = d.textlength(txt, font=f)
        d.text((x - tw / 2, 1300), txt, font=f, fill=(255, 255, 255, 240))
    return finish(c)


# ------------------------------------------------------------------ close-up "detail" shots
def macro(pattern, seam=False, stitch="#dcdcdc"):
    img = pattern(W, H).convert("RGBA")
    if seam:
        half = ImageChops.multiply(rrect((-40, -40, 1200, H + 40), 0), rrect((-40, -40, 1200, H + 40), 0))
        shade = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        ImageDraw.Draw(shade).rectangle((1180, 0, 1220, H), fill=(0, 0, 0, 110))
        img.alpha_composite(shade.filter(ImageFilter.GaussianBlur(18)))
        d = ImageDraw.Draw(img)
        for y in range(40, H, 70):
            d.rounded_rectangle((1186, y, 1214, y + 40), radius=12, fill=hex2rgb(stitch) + (255,))
    xx, yy = np.mgrid[0:H, 0:W].astype("float32")[1], np.mgrid[0:H, 0:W].astype("float32")[0]
    v = 1 - 0.45 * np.clip((np.sqrt(((xx - W / 2) / (W * 0.62)) ** 2 + ((yy - H / 2) / (H * 0.7)) ** 2)) - 0.35, 0, 1)
    arr = np.asarray(img.convert("RGB"), dtype="float32") * v[..., None]
    gain = min(2.4, max(1.0, 95.0 / max(float(arr.mean()), 1.0)))   # keep dark materials readable
    return to_img(arr * gain).resize((W // 2, H // 2), Image.LANCZOS)


# ------------------------------------------------------------------ catalogue map
def build():
    P = {}
    # real photos (primary) + a drawn detail
    P["diamond-stitch-leather-seat-covers-black-cream"] = [
        lambda: photo(REF / "reference-07.jpg", pad_white=True),
        lambda: macro(lambda w, h: p_quilt(w, h, "#16181c", "#e9dfc9", cell=240), seam=True, stitch="#e9dfc9")]
    P["4d-carbon-fibre-vinyl-wrap-roll-black"] = [
        lambda: photo(REF / "reference-06.jpg", pad_white=True),
        lambda: macro(lambda w, h: p_carbon(w, h, "#161a20", tile=44))]
    P["leather-neck-rest-pillows-pair"] = [
        lambda: photo(REF / "reference-04.jpg", pad_white=True),
        lambda: macro(lambda w, h: p_perforated(w, h, "#15181d", pitch=40))]
    P["ceramic-window-tint-film-rolls"] = [
        lambda: photo(REF / "reference-05.jpg", crop=(0, 200, 1536, 1352)),
        lambda: window_pane(5, "5% LIMO")]
    P["diamond-quilted-door-panel-retrim-cream-black"] = [
        lambda: photo(REF / "reference-08.jpg"),
        lambda: macro(lambda w, h: p_quilt(w, h, "#d9cdb4", "#2a2a2a", cell=260, puff=0.5), seam=True, stitch="#2a2a2a")]
    if UPLOAD_STEER:
        P["perforated-leather-steering-cover-blue-stitch"] = [
            lambda: photo(UPLOAD_STEER),
            lambda: macro(lambda w, h: p_perforated(w, h, "#16191f", pitch=38), seam=True, stitch="#2f7bff")]
    if UPLOAD_VINYL:
        P["satin-colour-vinyl-wrap-rolls-assorted"] = [
            lambda: photo(UPLOAD_VINYL),
            lambda: macro(lambda w, h: p_satin(w, h, "#c1272d"))]
    # drawn products
    P["sport-quilted-seat-covers-black-red"] = [
        lambda: seat("#14171c", "#14171c", "#e03a3a", "quilt", accent="#c4262c"),
        lambda: macro(lambda w, h: p_quilt(w, h, "#17191e", "#e03a3a", cell=210), seam=True, stitch="#e03a3a")]
    P["breathable-mesh-seat-covers-grey"] = [
        lambda: seat("#5d6672", "#9aa3af", "#f0f0f0", "mesh"),
        lambda: macro(lambda w, h: p_mesh(w, h, "#8e98a6", pitch=44))]
    P["all-weather-rubber-floor-mats-ribbed"] = [
        lambda: mats("#16181c", "#16181c", "ribs"),
        lambda: macro(lambda w, h: p_ribs(w, h, "#181a1f", period=120))]
    P["5d-diamond-leather-floor-mats-black-red"] = [
        lambda: mats("#17191e", "#c4262c", "diamond", stitch="#d8d8d8"),
        lambda: macro(lambda w, h: p_quilt(w, h, "#17191e", "#c8c8c8", cell=300, puff=0.55), seam=True, stitch="#c4262c")]
    P["carpet-floor-mats-beige-black-trim"] = [
        lambda: mats("#cdbf9f", "#1a1c20", "carpet", stitch="#8c8066"),
        lambda: macro(lambda w, h: p_carpet(w, h, "#cdbf9f"))]
    P["carbon-look-sport-steering-cover-red-stitch"] = [
        lambda: steering("#15191f", "#e03a3a", "carbon"),
        lambda: macro(lambda w, h: p_carbon(w, h, "#15191f", tile=40), seam=True, stitch="#e03a3a")]
    P["suede-grip-steering-cover-black-grey"] = [
        lambda: steering("#23262c", "#9aa3af", "suede", grip="#101216"),
        lambda: macro(lambda w, h: p_suede(w, h, "#2a2d34"), seam=True, stitch="#9aa3af")]
    P["chrome-blue-mirror-vinyl-wrap"] = [
        lambda: roll("chrome"),
        lambda: macro(lambda w, h: p_chrome(w, h, ((0, "#dff0ff"), (.3, "#1e6fe0"), (.55, "#0a2a66"), (.8, "#6fb5ff"), (1, "#eaf5ff"))))]
    P["premium-automotive-leatherette-black-per-metre"] = [
        lambda: swatches([("leather", "#17191d"), ("leather", "#2a2c31"), ("leather", "#5a4636")]),
        lambda: macro(lambda w, h: p_leather(w, h, "#16181c", coarse=12))]
    P["alcantara-style-suede-fabric-charcoal-per-metre"] = [
        lambda: swatches([("suede", "#3a3d44"), ("suede", "#7b2430"), ("suede", "#1c2a46")]),
        lambda: macro(lambda w, h: p_suede(w, h, "#3a3d44"))]
    P["perforated-sport-leatherette-black-per-metre"] = [
        lambda: swatches([("perf", "#17191d"), ("perf", "#8a1f26"), ("perf", "#2a4a8a")]),
        lambda: macro(lambda w, h: p_perforated(w, h, "#17191d", pitch=52))]
    P["waterproof-sedan-car-cover-silver"] = [
        lambda: car_cover("#aeb7c3", "sedan"),
        lambda: macro(lambda w, h: p_fabric(w, h, "#aeb7c3"))]
    P["uv-resistant-suv-car-cover-black"] = [
        lambda: car_cover("#2b2f36", "suv", logo="#c4262c"),
        lambda: macro(lambda w, h: p_fabric(w, h, "#2b2f36"))]
    P["padded-hail-guard-car-cover-blue-grey"] = [
        lambda: car_cover("#6f86a3", "sedan", logo="#f0b429", quilted=True),
        lambda: macro(lambda w, h: p_quilt(w, h, "#6f86a3", "#a9bbd1", cell=300, puff=0.35))]
    P["rgb-ambient-led-interior-light-kit"] = [
        lambda: led_dash("#27d3ff", "#7a5cff"),
        lambda: led_dash("#ff4fa0", "#ffb02e")]
    P["illuminated-door-sill-plates-set-of-4"] = [
        lambda: sill_plates(),
        lambda: sill_plates(zoom=True, led="#ff4fa0")]
    P["chrome-door-handle-covers-set-of-4"] = [
        lambda: handles("chrome"),
        lambda: macro(lambda w, h: p_chrome(w, h))]
    P["carbon-fibre-mirror-covers-pair"] = [
        lambda: mirrors(),
        lambda: macro(lambda w, h: p_carbon(w, h, "#14181e", tile=50))]
    P["alloy-wheel-centre-caps-set-of-4"] = [
        lambda: caps(),
        lambda: caps(single=True, blue="#e03a3a")]
    P["magnetic-dashboard-phone-holder"] = [
        lambda: phone_holder(),
        lambda: phone_holder("#e9ecf1", ("#f0703a", "#ffd166"))]
    P["reflective-windscreen-sunshade"] = [
        lambda: sunshade(),
        lambda: macro(lambda w, h: p_foil(w, h))]
    P["anti-glare-dark-tint-film-20-percent"] = [
        lambda: window_pane(20),
        lambda: macro(lambda w, h: vgradient(w, h, ((0, "#202833"), (1, "#05080d"))))]
    P["heat-rejection-clear-windscreen-film"] = [
        lambda: window_pane(70, "70% VLT"),
        lambda: macro(lambda w, h: vgradient(w, h, ((0, "#cfe8f7"), (1, "#8cc3e8"))))]
    return P


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    only = set(sys.argv[1:])
    for slug, makers in build().items():
        if only and slug not in only:
            continue
        for n, make in enumerate(makers, 1):
            img = make()
            img.save(OUT / f"{slug}-{n}.webp", "WEBP", quality=82, method=6)
        print("ok", slug)
