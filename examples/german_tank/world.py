"""Drawing helpers for 《德国坦克问题》: dusk battlefield, tank silhouettes, intel desk, plotting board."""
import math
import numpy as np
import cairo, cv2
from vk_core import *

GOLD = (1.0, 0.78, 0.36)
RED = (1.0, 0.34, 0.28)
CYAN = (0.52, 0.86, 1.0)
INKD = (0.10, 0.08, 0.07)
PAPER = (0.88, 0.83, 0.71)
TANKC = (0.075, 0.062, 0.07)

# --------------------------------------------------------------------------- tank silhouette (unit length 1)
_PARTS = [
    [(-0.43, 0.0), (-0.49, -0.04), (-0.47, -0.15), (-0.42, -0.175), (0.44, -0.175), (0.50, -0.14), (0.48, -0.035),
     (0.42, 0.0)],                                                    # running gear / tracks
    [(-0.47, -0.165), (-0.46, -0.29), (0.20, -0.29), (0.50, -0.20), (0.50, -0.165)],          # hull
    [(-0.21, -0.29), (-0.17, -0.405), (0.08, -0.415), (0.15, -0.29)],                          # turret
    [(-0.14, -0.40), (-0.13, -0.445), (-0.06, -0.445), (-0.05, -0.405)],                       # cupola
    [(0.12, -0.388), (0.74, -0.377), (0.74, -0.360), (0.12, -0.352)],                          # gun
    [(0.73, -0.393), (0.80, -0.393), (0.80, -0.344), (0.73, -0.344)],                          # muzzle brake
]


def _area(p):
    return sum(p[i][0] * p[(i + 1) % len(p)][1] - p[(i + 1) % len(p)][0] * p[i][1] for i in range(len(p)))


_PARTS = [p if _area(p) > 0 else p[::-1] for p in _PARTS]          # same winding -> nonzero fill = union
_SIMPLE = [_PARTS[0], _PARTS[1], _PARTS[2], _PARTS[4]]
WHEELS = [(-0.385 + i * 0.11, -0.085) for i in range(8)]
WHEEL_R = 0.058


def tank_path(ctx, x, y, s, face=1, simple=False):
    for p in (_SIMPLE if simple else _PARTS):
        ctx.move_to(x + face * p[0][0] * s, y + p[0][1] * s)
        for u, v in p[1:]:
            ctx.line_to(x + face * u * s, y + v * s)
        ctx.close_path()


def draw_tank(ctx, x, y, s, col=TANKC, alpha=1.0, face=1, simple=None, wheels=None):
    if alpha <= 0.003 or s < 1.5:
        return
    if simple is None:
        simple = s < 40
    tank_path(ctx, x, y, s, face, simple)
    ctx.set_fill_rule(cairo.FILL_RULE_WINDING)
    if col is TANKC and s > 20:
        lg = cairo.LinearGradient(0, y - 0.45 * s, 0, y)
        lg.add_color_stop_rgba(0, 0.42, 0.33, 0.26, alpha)
        lg.add_color_stop_rgba(0.45, 0.24, 0.20, 0.18, alpha)
        lg.add_color_stop_rgba(1, 0.09, 0.08, 0.08, alpha)
        ctx.set_source(lg)
    else:
        ctx.set_source_rgba(*col, alpha)
    ctx.fill()
    if wheels:
        wc, wa = wheels
        ctx.set_line_width(max(1.0, s * 0.006))
        for u, v in WHEELS:
            ctx.arc(x + face * u * s, y + v * s, WHEEL_R * s, 0, TAU)
            ctx.close_path()
        ctx.set_source_rgba(*wc, wa * alpha)
        ctx.stroke()
        for u, v in WHEELS:
            ctx.arc(x + face * u * s, y + v * s, WHEEL_R * s * 0.32, 0, TAU)
            ctx.close_path()
        ctx.set_source_rgba(*wc, wa * alpha * 0.7)
        ctx.fill()


_RIM = [[(-0.46, -0.29), (0.20, -0.29), (0.50, -0.20)], [(-0.17, -0.405), (0.08, -0.415), (0.15, -0.29)],
        [(0.12, -0.388), (0.80, -0.393)]]


def tank_rim(ctx, x, y, s, col, alpha, face=1, lw=2.0):
    if alpha <= 0.003:
        return
    for p in _RIM:
        ctx.move_to(x + face * p[0][0] * s, y + p[0][1] * s)
        for u, v in p[1:]:
            ctx.line_to(x + face * u * s, y + v * s)
    ctx.set_line_width(lw)
    ctx.set_source_rgba(*col, alpha)
    ctx.stroke()


def tank_pt(x, y, s, u, v, face=1):
    return x + face * u * s, y + v * s


# --------------------------------------------------------------------------- dusk battlefield backdrop
_BG = {}
_BUF = []


def field_bg(hz=0.50, sun_x=0.70, seed=1):
    key = ('field', hz, sun_x, seed)
    if key in _BG:
        return _BG[key]
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    Y = yy / H
    hzp = hz
    img = np.zeros((H, W, 3), np.float32)
    # sky gradient
    stops = [(0.0, (0.035, 0.04, 0.10)), (hzp * 0.45, (0.12, 0.08, 0.18)), (hzp * 0.80, (0.50, 0.22, 0.20)),
             (hzp, (0.95, 0.52, 0.24))]
    for c in range(3):
        img[..., c] = np.interp(Y, [s[0] for s in stops], [s[1][c] for s in stops])
    # clouds
    n = fbm(H // 4, W // 4, seed=seed, octaves=5, base=3)
    n = cv2.resize(n.astype(np.float32), (W, H), interpolation=cv2.INTER_CUBIC)
    n2 = cv2.resize(cv2.resize(n, (W, H // 5)), (W, H), interpolation=cv2.INTER_CUBIC)   # horizontal streaks
    cl = np.clip((n2 - 0.52) * 3.0, 0, 1) * np.clip(Y / hzp, 0, 1) ** 1.5 * (Y < hzp)
    clc = np.stack([0.95 * np.ones_like(Y), 0.45 + 0.2 * (1 - Y / hzp), 0.32 * np.ones_like(Y)], -1)
    img = img * (1 - cl[..., None] * 0.55) + clc * cl[..., None] * 0.45
    # sun glow
    d2 = ((xx - W * sun_x) ** 2 + ((yy - H * hzp) * 1.6) ** 2)
    img += np.array([1.0, 0.55, 0.25], np.float32) * (np.exp(-d2 / (2 * 260 ** 2)) * 0.45 +
                                                      np.exp(-d2 / (2 * 60 ** 2)) * 0.5)[..., None] * (Y < hzp + 0.01)[..., None]
    # distant hills
    xs = np.arange(W) / W
    ridge1 = H * hzp - (14 + 26 * (0.5 + 0.5 * np.sin(xs * 9.0 + 1.3)) * (0.6 + 0.4 * np.sin(xs * 23 + 0.4)))
    ridge2 = H * hzp + 6 - (6 + 14 * (0.5 + 0.5 * np.sin(xs * 15 + 2.1)))
    m1 = yy > ridge1[None, :]
    img[m1] = img[m1] * 0.35 + np.array([0.20, 0.10, 0.14], np.float32) * 0.65
    m2 = yy > ridge2[None, :]
    img[m2] = img[m2] * 0.2 + np.array([0.10, 0.055, 0.075], np.float32) * 0.8
    # ground
    g = Y > hzp + 0.01
    gt = np.clip((Y - hzp) / (1 - hzp), 0, 1)
    gn = cv2.resize(fbm(H // 6, W // 3, seed=seed + 5, octaves=5).astype(np.float32), (W, H))
    gcol = (np.array([0.13, 0.075, 0.07], np.float32)[None, None] * (1 - gt[..., None]) +
            np.array([0.035, 0.03, 0.035], np.float32)[None, None] * gt[..., None]) * (0.75 + 0.5 * gn[..., None])
    img[g] = gcol[g]
    # warm haze at horizon
    img += np.array([0.55, 0.25, 0.15], np.float32) * np.exp(-((Y - hzp) / 0.035) ** 2)[..., None] * 0.35
    surf = to_surface(np.clip(img, 0, 1), persist=True)
    _BG[key] = surf
    return surf


def smoke(cv, t, x0, y0, scale=1.0, seed=0, alpha=0.2, n=14, rise=380, drift=140):
    c = cv.c
    for i in range(n):
        ph = (t * 0.07 + i / n + hrand(seed, i) * 0.05) % 1.0
        r = (18 + ph * 95) * scale
        x = x0 + (ph * drift + 16 * math.sin(ph * 7 + i)) * scale
        y = y0 - ph * rise * scale
        a = alpha * (1 - ph) * min(1, ph * 6)
        rg = cairo.RadialGradient(x, y, 0, x, y, r)
        rg.add_color_stop_rgba(0, 0.10, 0.08, 0.09, a)
        rg.add_color_stop_rgba(1, 0.10, 0.08, 0.09, 0)
        c.set_source(rg)
        c.arc(x, y, r, 0, TAU)
        c.fill()


def fire(cv, t, x, y, s=1.0, a=1.0):
    g = cv.g
    fl = 0.75 + 0.25 * math.sin(t * 17 + x) * math.sin(t * 7.3)
    rg = cairo.RadialGradient(x, y, 0, x, y, 40 * s)
    rg.add_color_stop_rgba(0, 1.0, 0.6, 0.25, 0.55 * a * fl)
    rg.add_color_stop_rgba(1, 1.0, 0.3, 0.1, 0)
    g.set_source(rg)
    g.arc(x, y, 40 * s, 0, TAU)
    g.fill()


def letterbox(cv, top=0.55, bot=0.65):
    c = cv.c
    g = cairo.LinearGradient(0, 0, 0, H)
    g.add_color_stop_rgba(0, 0, 0, 0, top)
    g.add_color_stop_rgba(0.25, 0, 0, 0, 0)
    g.add_color_stop_rgba(0.78, 0, 0, 0, 0)
    g.add_color_stop_rgba(1, 0, 0, 0, bot)
    c.set_source(g)
    c.paint()


def road(cv, y, h=46, a=1.0):
    c = cv.c
    g = cairo.LinearGradient(0, y - h / 2, 0, y + h / 2)
    g.add_color_stop_rgba(0, 0.17, 0.11, 0.09, 0.9 * a)
    g.add_color_stop_rgba(1, 0.09, 0.06, 0.06, 0.9 * a)
    c.set_source(g)
    c.rectangle(-10, y - h / 2, W + 20, h)
    c.fill()
    c.set_source_rgba(0.95, 0.6, 0.35, 0.18 * a)
    c.set_line_width(1.5)
    c.move_to(0, y - h / 2)
    c.line_to(W, y - h / 2)
    c.stroke()


# --------------------------------------------------------------------------- tank army in perspective
F_FIELD, CAMH, TANK_L = 1400.0, 1.0, 0.55


def army(hz=0.47, n=1400, seed=7):
    """world positions of n tanks on a ground plane, sorted far -> near; returns array (X, z, u)"""
    rng = np.random.default_rng(seed)
    pts = []
    z = 4.6
    while z < 95:
        half = 0.66 * W * z / F_FIELD
        dx = 0.86
        k = int(2 * half / dx)
        for j in range(k):
            X = -half + (j + 0.5 + rng.uniform(-0.3, 0.3)) * dx
            pts.append((X, z * (1 + rng.uniform(-0.03, 0.03))))
        z *= 1.12
    pts = np.array(pts)
    idx = rng.choice(len(pts), size=min(n, len(pts)), replace=False)
    pts = pts[idx]
    pts = pts[np.argsort(-pts[:, 1])]
    u = rng.random(len(pts))
    return np.column_stack([pts, u])


def proj(X, z, hz, zoom=1.0):
    f = F_FIELD * zoom
    return W / 2 + f * X / z, H * hz + f * CAMH / z, f * TANK_L / z


# --------------------------------------------------------------------------- intel desk
def desk_bg(seed=3, lamp=(0.47, 0.40)):
    key = ('desk', seed, lamp)
    if key in _BG:
        return _BG[key]
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    n = cv2.resize(fbm(H // 4, W // 16, seed=seed, octaves=5).astype(np.float32), (W, H), interpolation=cv2.INTER_CUBIC)
    gr = 0.5 + 0.5 * np.sin((yy / H * 34 + n * 7.0) * math.pi)
    gr = gr ** 2
    dark = np.array([0.12, 0.065, 0.035], np.float32)
    light = np.array([0.30, 0.17, 0.085], np.float32)
    img = dark + (light - dark) * (0.35 * gr + 0.65 * n)[..., None]
    # planks
    for py in (0.22, 0.51, 0.80):
        img[np.abs(yy - H * py) < 2] *= 0.45
    d2 = ((xx - W * lamp[0]) / (W * 0.55)) ** 2 + ((yy - H * lamp[1]) / (H * 0.70)) ** 2
    pool = 0.22 + 0.95 * np.exp(-d2 * 1.6)
    img = img * pool[..., None]
    img += np.array([0.25, 0.14, 0.05], np.float32) * np.exp(-d2 * 4)[..., None] * 0.25
    surf = to_surface(np.clip(img, 0, 1), persist=True)
    _BG[key] = surf
    return surf


def paper(cv, x, y, w, h, rot=0.0, a=1.0, col=PAPER, shadow=True):
    c = cv.c
    c.save()
    c.translate(x, y)
    c.rotate(rot)
    if shadow:
        for k in range(4):
            c.set_source_rgba(0, 0, 0, 0.10 * a)
            rrect(c, -w / 2 + 6 + k * 3, -h / 2 + 10 + k * 3, w, h, 6)
            c.fill()
    g = cairo.LinearGradient(-w / 2, -h / 2, w / 2, h / 2)
    g.add_color_stop_rgba(0, *col, a)
    g.add_color_stop_rgba(1, col[0] * 0.86, col[1] * 0.84, col[2] * 0.80, a)
    c.set_source(g)
    rrect(c, -w / 2, -h / 2, w, h, 4)
    c.fill()
    c.restore()


def board(cv, a=1.0, x0=70, y0=60, x1=W - 70, y1=H - 150):
    """dark plotting board lying on the desk"""
    c = cv.c
    for k in range(5):
        c.set_source_rgba(0, 0, 0, 0.12 * a)
        rrect(c, x0 + 6 + k * 3, y0 + 10 + k * 3, x1 - x0, y1 - y0, 10)
        c.fill()
    g = cairo.LinearGradient(0, y0, 0, y1)
    g.add_color_stop_rgba(0, 0.075, 0.095, 0.10, 0.97 * a)
    g.add_color_stop_rgba(1, 0.045, 0.055, 0.06, 0.97 * a)
    c.set_source(g)
    rrect(c, x0, y0, x1 - x0, y1 - y0, 10)
    c.fill()
    c.set_line_width(1)
    c.set_source_rgba(0.5, 0.7, 0.75, 0.05 * a)
    for gx in np.arange(x0 + 40, x1, 40):
        c.move_to(gx, y0 + 8)
        c.line_to(gx, y1 - 8)
    for gy in np.arange(y0 + 40, y1, 40):
        c.move_to(x0 + 8, gy)
        c.line_to(x1 - 8, gy)
    c.stroke()
    c.set_line_width(3)
    c.set_source_rgba(0.55, 0.42, 0.25, 0.6 * a)
    rrect(c, x0, y0, x1 - x0, y1 - y0, 10)
    c.stroke()


def steel_plate(cv, x, y, w, h, text, a=1.0, size=None, glint=-1.0, col=(0.95, 0.82, 0.55)):
    c = cv.c
    g = cairo.LinearGradient(x - w / 2, y - h / 2, x + w / 2, y + h / 2)
    g.add_color_stop_rgba(0, 0.36, 0.35, 0.34, a)
    g.add_color_stop_rgba(0.5, 0.22, 0.215, 0.21, a)
    g.add_color_stop_rgba(1, 0.30, 0.29, 0.28, a)
    c.set_source(g)
    rrect(c, x - w / 2, y - h / 2, w, h, 6)
    c.fill_preserve()
    c.set_source_rgba(0.6, 0.58, 0.55, 0.6 * a)
    c.set_line_width(2)
    c.stroke()
    for sx in (-1, 1):
        for sy in (-1, 1):
            c.arc(x + sx * (w / 2 - 11), y + sy * (h / 2 - 11), 4, 0, TAU)
            c.set_source_rgba(0.55, 0.53, 0.5, a)
            c.fill()
    world_text(c, text, x + 1.5, y + 1.5, size or h * 0.48, (0.05, 0.05, 0.05), a * 0.8)
    world_text(c, text, x, y, size or h * 0.48, col, a)
    if 0 <= glint <= 1:
        gx = x - w / 2 + glint * (w + 120) - 60
        lg = cairo.LinearGradient(gx - 40, 0, gx + 40, 0)
        lg.add_color_stop_rgba(0, 1, 0.9, 0.7, 0)
        lg.add_color_stop_rgba(0.5, 1, 0.9, 0.7, 0.5 * a)
        lg.add_color_stop_rgba(1, 1, 0.9, 0.7, 0)
        cv.g.set_source(lg)
        rrect(cv.g, x - w / 2, y - h / 2, w, h, 6)
        cv.g.fill()
