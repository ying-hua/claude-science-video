"""Pendulum wave - 15 pendulums over a moonlit pond.  Contract: TOTAL, render_frame(t, idx)."""
import math, bisect
import numpy as np
import cairo
import vk_core
from vk_core import *

KEY = (0.45, 0.88, 1.0)
GOLD = (1.0, 0.80, 0.42)
set_tags({'k': KEY, 'h': GOLD, 'd': DIMC})

# ------------------------------------------------------------------ physics
N, GAM, K0, A0 = 15, 60.0, 51, 0.36
FREQ = (K0 + np.arange(N)) / GAM            # swings per second (51..65 per minute)
OMG = TAU * FREQ
LEN_M = 9.81 / OMG ** 2                      # metres: 0.344 .. 0.212
LEN = LEN_M * 10.0                           # world units
SP = 0.62
XS = (np.arange(N) - 7) * SP
PY = 4.2
BEAM_X = 5.0
BOB_R = 0.19
FPS = 30.0

_PAL = [(1.0, 0.70, 0.28), (1.0, 0.47, 0.40), (0.97, 0.38, 0.70), (0.70, 0.46, 1.0), (0.40, 0.60, 1.0),
        (0.30, 0.85, 1.0), (0.42, 1.0, 0.76)]


def palette(u):
    u = min(max(u, 0), 1) * (len(_PAL) - 1)
    i = min(int(u), len(_PAL) - 2)
    return mix(_PAL[i], _PAL[i + 1], u - i)


COLS = [palette(i / (N - 1)) for i in range(N)]
GCOL = [GOLD, KEY, (1.0, 0.50, 0.62), (0.55, 1.0, 0.60)]


class Pend:
    def __init__(self, piv, L, A, w, ph=0.0, axis=(0, 0, 1), r=BOB_R, col=GOLD, alpha=1.0, hold=None):
        self.piv = np.asarray(piv, float)
        self.L, self.A, self.w, self.ph = L, A, w, ph
        self.axis = np.asarray(axis, float)
        self.r, self.col, self.alpha, self.hold = r, col, alpha, hold

    def pos(self, s):
        s = np.asarray(s, float)
        th = self.A * np.cos(self.w * s + self.ph) if self.hold is None else np.full_like(s, self.hold)
        return (self.piv + np.multiply.outer(-self.L * np.cos(th), [0, 1, 0])
                + np.multiply.outer(self.L * np.sin(th), self.axis))


def rig(alpha=1.0):
    return [Pend((XS[n], PY, 0), LEN[n], A0, OMG[n], col=COLS[n], alpha=alpha) for n in range(N)]


def keyed(t, keys):
    """Hermite through (t, value, slope) keys; linear extrapolation outside"""
    if t <= keys[0][0]:
        t0, a0, s0 = keys[0]
        return a0 + (t - t0) * s0
    for (t0, a0, s0), (t1, a1, s1) in zip(keys, keys[1:]):
        if t <= t1:
            h = t1 - t0
            u = (t - t0) / h
            return ((2 * u ** 3 - 3 * u ** 2 + 1) * a0 + (u ** 3 - 2 * u ** 2 + u) * h * s0
                    + (-2 * u ** 3 + 3 * u ** 2) * a1 + (u ** 3 - u ** 2) * h * s1)
    t1, a1, s1 = keys[-1]
    return a1 + (t - t1) * s1


# ------------------------------------------------------------------ camera
HERO = (-0.60, 0.13, 13.8, -0.8, 2.2, 0.0, 50)
TOP = (0.0, 1.36, 13.6, 0.0, 2.0, -0.55, 52)
FRONT = (0.0, 0.10, 12.6, 0.0, 2.3, 0.0, 50)


def vlerp(a, b, k):
    return tuple(x + (y - x) * k for x, y in zip(a, b))


def cam_of(v):
    az, el, dist, tx, ty, tz, fov = v
    tgt = np.array([tx, ty, tz])
    pos = tgt + dist * np.array([math.sin(az) * math.cos(el), math.sin(el), math.cos(az) * math.cos(el)])
    c = Cam(pos, tgt, fov)
    c.el = el
    return c


def P2(cam, p):
    x, y, z = cam.proj(np.asarray(p, float))
    return float(x), float(y), float(z)


# ------------------------------------------------------------------ world: sky, hills, pond
_rs = np.random.default_rng(7)
STAR_D = []
for _ in range(420):
    b = _rs.uniform(-1.6, 2.2)
    e = _rs.uniform(0.01, 0.75) ** 1.4
    STAR_D.append((math.sin(b) * math.cos(e), math.sin(e), -math.cos(b) * math.cos(e)))
STAR_D = np.array(STAR_D)
STAR_M = _rs.uniform(0.2, 1.0, len(STAR_D)) ** 2
STAR_PH = _rs.uniform(0, TAU, len(STAR_D))
MOON_D = np.array([0.208, 0.075, -0.978])
MOON_D /= np.linalg.norm(MOON_D)
LANTERNS = [(_rs.uniform(-15, 15), _rs.uniform(-14, 2.5), _rs.uniform(0, 1)) for _ in range(16)]
LANTERNS = [(x, z, u) for x, z, u in LANTERNS if not (abs(x) < 5.5 and abs(z) < 2.2)]
FLIES = [(_rs.uniform(-8, 8), _rs.uniform(0.6, 5.5), _rs.uniform(-5, 3), _rs.uniform(0, 100)) for _ in range(18)]


def horizon_y(cam):
    fx, fz = cam.f[0], cam.f[2]
    fh = math.hypot(fx, fz)
    if fh < 0.05:
        return -1e4, 0.0
    d = np.array([fx / fh, 0, fz / fh])
    P = cam.p + d * 4000
    P[1] = 0
    x, y, z = cam.proj(P)
    return float(y), math.atan2(fx, -fz)


def ridge(b, layer):
    if layer == 0:
        return 0.040 + 0.020 * math.sin(2.7 * b + 1.0) + 0.012 * math.sin(6.3 * b + 2.0) + 0.006 * math.sin(15 * b)
    return 0.018 + 0.010 * math.sin(4.1 * b + 4.0) + 0.006 * math.sin(9.7 * b + 1.3) + 0.003 * math.sin(23 * b)


def background(cv, cam, tg):
    c = cv.c
    hy, bear = horizon_y(cam)
    # sky
    lg = cairo.LinearGradient(0, hy - 900, 0, hy)
    lg.add_color_stop_rgb(0, 0.012, 0.018, 0.055)
    lg.add_color_stop_rgb(0.7, 0.045, 0.055, 0.13)
    lg.add_color_stop_rgb(1, 0.20, 0.17, 0.30)
    c.set_source(lg)
    c.paint()
    if hy > 0:
        # stars
        D = cam.p + STAR_D * 2000
        sx, sy, sz = cam.proj(D)
        for i in np.nonzero((sz > 0) & (sx > -5) & (sx < W + 5) & (sy < hy - 30) & (sy > -5))[0]:
            tw = 0.65 + 0.35 * math.sin(tg * 2.3 + STAR_PH[i])
            a = STAR_M[i] * tw * min(1, (hy - 30 - sy[i]) / 120)
            c.arc(sx[i], sy[i], 0.9 + 1.1 * STAR_M[i], 0, TAU)
            c.set_source_rgba(0.85, 0.88, 1.0, a)
            c.fill()
        # moon
        mx, my, mz = P2(cam, cam.p + MOON_D * 3000)
        if mz > 0 and -200 < mx < W + 200:
            gg = cairo.RadialGradient(mx, my, 0, mx, my, 260)
            gg.add_color_stop_rgba(0, 0.55, 0.55, 0.65, 0.35)
            gg.add_color_stop_rgba(1, 0.2, 0.2, 0.4, 0)
            c.set_source(gg)
            c.arc(mx, my, 260, 0, TAU)
            c.fill()
            mg = cairo.RadialGradient(mx - 10, my - 10, 4, mx, my, 38)
            mg.add_color_stop_rgb(0, 1.0, 0.98, 0.90)
            mg.add_color_stop_rgb(1, 0.85, 0.82, 0.72)
            c.set_source(mg)
            c.arc(mx, my, 38, 0, TAU)
            c.fill()
            cv.g.set_source_rgba(0.35, 0.33, 0.28, 1)
            cv.g.arc(mx, my, 46, 0, TAU)
            cv.g.fill()
        # hills (two layers)
        for layer, col in ((0, (0.11, 0.12, 0.22)), (1, (0.05, 0.055, 0.11))):
            c.move_to(-10, hy + 2)
            for x in range(-10, W + 21, 14):
                b = bear + math.atan((x - W / 2) / cam.foc)
                c.line_to(x, hy - cam.foc * math.tan(ridge(b, layer)))
            c.line_to(W + 20, hy + 2)
            c.close_path()
            c.set_source_rgb(*col)
            c.fill()
        # horizon mist
        lg = cairo.LinearGradient(0, hy - 60, 0, hy + 30)
        lg.add_color_stop_rgba(0, 0.25, 0.25, 0.40, 0)
        lg.add_color_stop_rgba(0.75, 0.25, 0.25, 0.40, 0.18)
        lg.add_color_stop_rgba(1, 0.25, 0.25, 0.40, 0)
        c.set_source(lg)
        c.rectangle(0, hy - 60, W, 90)
        c.fill()
    # water
    y0 = max(hy, -10)
    lg = cairo.LinearGradient(0, y0, 0, H)
    lg.add_color_stop_rgb(0, 0.075, 0.085, 0.16)
    lg.add_color_stop_rgb(0.25, 0.030, 0.042, 0.090)
    lg.add_color_stop_rgb(1, 0.010, 0.016, 0.036)
    c.set_source(lg)
    c.rectangle(0, y0, W, H - y0)
    c.fill()
    # moon glitter path
    if hy > 0:
        mx, my, mz = P2(cam, cam.p + MOON_D * 3000)
        if mz > 0 and -200 < mx < W + 200:
            for k in range(70):
                u = (k + 0.5) / 70
                yy = hy + 4 + (u ** 1.6) * (H - hy) * 0.95
                wob = math.sin(tg * 1.7 + k * 1.3) * 6 + math.sin(tg * 0.9 + k * 0.7) * 10 * u
                wd = (8 + 60 * u) * (0.6 + 0.4 * math.sin(tg * 3.1 + k * 2.1))
                a = 0.28 * (1 - u) ** 1.2 * (0.5 + 0.5 * math.sin(tg * 2.6 + k * 1.9))
                c.set_source_rgba(0.85, 0.82, 0.70, a)
                c.set_line_width(1.5 + 2 * u)
                c.move_to(mx + wob - wd / 2, yy)
                c.line_to(mx + wob + wd / 2, yy)
                c.stroke()
    # ripple strokes
    for k in range(46):
        u = hrand(k, 3)
        yy = y0 + (H - y0) * (0.03 + 0.97 * u ** 1.5)
        x = (hrand(k, 4) * (W + 400) + tg * (8 + 20 * u)) % (W + 400) - 200
        ln = 30 + 140 * u
        c.set_source_rgba(0.45, 0.55, 0.85, 0.035 + 0.04 * u)
        c.set_line_width(1 + 1.5 * u)
        c.move_to(x, yy)
        c.line_to(x + ln, yy)
        c.stroke()


def lanterns(cv, cam, tg):
    c = cv.c
    for i, (x0, z0, u) in enumerate(LANTERNS):
        x = (x0 + tg * (0.10 + 0.08 * u) + 15) % 30 - 15
        z = z0 + 0.3 * math.sin(tg * 0.2 + i)
        bob = 0.03 * math.sin(tg * 1.3 + i * 2)
        sx, sy, sz = P2(cam, (x, 0.12 + bob, z))
        if sz < 1:
            continue
        s = cam.foc / sz
        fl = 0.8 + 0.2 * math.sin(tg * 7 + i * 3) * math.sin(tg * 4.3 + i)
        rx, ry, _ = P2(cam, (x, -0.25, z))
        # reflection
        gg = cairo.RadialGradient(rx, ry, 0, rx, ry, 0.5 * s)
        gg.add_color_stop_rgba(0, 1.0, 0.6, 0.25, 0.22 * fl)
        gg.add_color_stop_rgba(1, 1.0, 0.5, 0.2, 0)
        c.set_source(gg)
        c.save()
        c.translate(rx, ry)
        c.scale(0.7, 1.15)
        c.translate(-rx, -ry)
        c.arc(rx, ry, 0.5 * s, 0, TAU)
        c.fill()
        c.restore()
        # boat
        c.set_source_rgba(0.10, 0.06, 0.05, 0.9)
        c.move_to(sx - 0.18 * s, sy + 0.04 * s)
        c.line_to(sx + 0.18 * s, sy + 0.04 * s)
        c.line_to(sx + 0.12 * s, sy + 0.10 * s)
        c.line_to(sx - 0.12 * s, sy + 0.10 * s)
        c.close_path()
        c.fill()
        # paper lantern body
        c.set_source_rgba(1.0, 0.72, 0.38, 0.95 * fl)
        c.rectangle(sx - 0.07 * s, sy - 0.12 * s, 0.14 * s, 0.16 * s)
        c.fill()
        cv.g.set_source_rgba(0.9, 0.55, 0.22, 0.55 * fl)
        cv.g.arc(sx, sy - 0.04 * s, 0.16 * s, 0, TAU)
        cv.g.fill()


def fireflies(cv, cam, tg, a=1.0):
    for i, (x0, y0, z0, ph) in enumerate(FLIES):
        x = x0 + 0.6 * math.sin(tg * 0.31 + ph)
        y = y0 + 0.3 * math.sin(tg * 0.47 + ph * 1.7)
        z = z0 + 0.6 * math.sin(tg * 0.23 + ph * 0.6)
        sx, sy, sz = P2(cam, (x, y, z))
        if sz < 1:
            continue
        bl = max(0.0, math.sin(tg * (0.8 + 0.4 * hrand(i, 9)) + ph)) ** 3 * a
        if bl < 0.02:
            continue
        r = max(1.0, 0.022 * cam.foc / sz)
        cv.c.set_source_rgba(0.95, 1.0, 0.65, 0.7 * bl)
        cv.c.arc(sx, sy, r, 0, TAU)
        cv.c.fill()
        cv.g.set_source_rgba(0.30, 0.42, 0.12, 0.8 * bl)
        cv.g.arc(sx, sy, r * 3, 0, TAU)
        cv.g.fill()


def beam(cv, cam, tg, refl=1.0, a=1.0):
    c = cv.c
    wood = (0.32, 0.21, 0.14)
    for sgn in (1, -1):
        if sgn < 0 and refl <= 0:
            continue
        al = a if sgn > 0 else a * 0.25 * refl
        for px in (-BEAM_X, BEAM_X):
            x0, y0, z0 = P2(cam, (px, sgn * (PY + 0.25), 0))
            x1, y1, z1 = P2(cam, (px, 0, 0))
            c.set_line_width(max(2, 0.16 * cam.foc / ((z0 + z1) / 2)))
            c.set_source_rgba(*wood, al)
            c.move_to(x0, y0)
            c.line_to(x1, y1)
            c.stroke()
        x0, y0, z0 = P2(cam, (-BEAM_X - 0.3, sgn * (PY + 0.12), 0))
        x1, y1, z1 = P2(cam, (BEAM_X + 0.3, sgn * (PY + 0.12), 0))
        lw = max(3, 0.20 * cam.foc / ((z0 + z1) / 2))
        c.set_line_width(lw)
        c.set_source_rgba(*wood, al)
        c.move_to(x0, y0)
        c.line_to(x1, y1)
        c.stroke()
        if sgn > 0:
            c.set_line_width(max(1, lw * 0.18))
            c.set_source_rgba(0.85, 0.62, 0.38, 0.55 * a)
            c.move_to(x0, y0 - lw * 0.38)
            c.line_to(x1, y1 - lw * 0.38)
            c.stroke()


def orb(cv, x, y, r, col, a=1.0, glow=1.0):
    c = cv.c
    hi = mix(col, (1, 1, 1), 0.7)
    g = cairo.RadialGradient(x - r * 0.35, y - r * 0.4, r * 0.05, x, y, r)
    g.add_color_stop_rgba(0, *hi, a)
    g.add_color_stop_rgba(0.45, *col, a)
    g.add_color_stop_rgba(1, *(v * 0.35 for v in col), a)
    c.set_source(g)
    c.arc(x, y, r, 0, TAU)
    c.fill()
    if glow > 0:
        gg = cairo.RadialGradient(x, y, 0, x, y, r * 2.8)
        gg.add_color_stop_rgba(0, *(v * 0.55 for v in col), glow * a)
        gg.add_color_stop_rgba(1, 0, 0, 0, 0)
        cv.g.set_source(gg)
        cv.g.arc(x, y, r * 2.8, 0, TAU)
        cv.g.fill()


def draw_pends(cv, cam, pends, s, ds, tg, refl=1.0, trails=1.0, glow=1.0):
    """pends: list of Pend; s = sim time; ds = sim time advanced per video frame (motion trails)"""
    c = cv.c
    refl = refl * (1 - ss(0.5, 1.0, cam.el))
    data = []
    for p in pends:
        if p.alpha <= 0.003:
            continue
        b = p.pos(s)
        x, y, z = P2(cam, b)
        px, py, pz = P2(cam, p.piv)
        data.append((z, p, b, x, y, px, py))
    # reflections
    if refl > 0:
        for z, p, b, x, y, px, py in data:
            rb = b * [1, -1, 1]
            rx, ry, rz = P2(cam, rb)
            qx, qy, qz = P2(cam, p.piv * [1, -1, 1])
            wob = 4 * math.sin(ry * 0.045 + tg * 2.4)
            c.set_source_rgba(0.8, 0.8, 0.9, 0.10 * refl * p.alpha)
            c.set_line_width(1)
            c.move_to(qx, qy)
            c.line_to(rx + wob, ry)
            c.stroke()
            r = p.r * cam.foc / rz
            gg = cairo.RadialGradient(rx + wob, ry, 0, rx + wob, ry, r * 1.6)
            gg.add_color_stop_rgba(0, *p.col, 0.42 * refl * p.alpha)
            gg.add_color_stop_rgba(1, *p.col, 0)
            c.set_source(gg)
            c.arc(rx + wob, ry, r * 1.6, 0, TAU)
            c.fill()
    # hooks + strings
    for z, p, b, x, y, px, py in data:
        c.set_source_rgba(0.88, 0.86, 0.92, 0.42 * p.alpha)
        c.set_line_width(1.3)
        c.move_to(px, py)
        c.line_to(x, y)
        c.stroke()
        c.set_source_rgba(0.85, 0.65, 0.35, p.alpha)
        c.arc(px, py, max(2.0, 0.05 * cam.foc / z), 0, TAU)
        c.fill()
    # trails (emission)
    if trails > 0:
        for z, p, b, x, y, px, py in data:
            span = min(abs(ds) * 1.1 + 0.07, TAU / p.w * 0.95)
            m = 14
            ss_ = s - math.copysign(span, ds if ds != 0 else 1) * (1 - np.arange(m + 1) / m)
            pts = p.pos(ss_)
            X, Y, Z = cam.proj(pts)
            r = p.r * cam.foc / z
            for k in range(m):
                a = (k + 1) / m
                cv.g.set_source_rgba(*(v * 0.40 * a * trails * p.alpha for v in p.col))
                cv.g.set_line_width(r * (0.25 + 0.5 * a))
                cv.g.move_to(X[k], Y[k])
                cv.g.line_to(X[k + 1], Y[k + 1])
                cv.g.stroke()
    # bobs far -> near
    for z, p, b, x, y, px, py in sorted(data, key=lambda d: -d[0]):
        orb(cv, x, y, p.r * cam.foc / z, p.col, p.alpha, 0.55 * glow)
    return {id(p): (x, y, z) for z, p, b, x, y, px, py in data}


def world(cv, cam, tg, pends, s, ds, refl=1.0, beam_a=1.0, flies=1.0, trails=1.0):
    background(cv, cam, tg)
    lanterns(cv, cam, tg)
    beam(cv, cam, tg, refl * (1 - ss(0.5, 1.0, cam.el)), beam_a)
    scr = draw_pends(cv, cam, pends, s, ds, tg, refl, trails)
    fireflies(cv, cam, tg, flies)
    return scr


# ------------------------------------------------------------------ overlays
def cap(cv, t, t0, t1, text, y=H - 96, size=50, **kw):
    a = win(t, t0, t1, 0.2, 0.3)
    if a > 0:
        add_text(cv, text, W / 2, y, size=size, alpha=a, t=t - t0, **kw)


def stamp(cv, t, t0, t1, text, x, y, size, **kw):
    if t0 <= t <= t1:
        k = ease_out((t - t0) / 0.28)
        a0 = kw.pop('a0', 0.0)
        add_text(cv, text, x, y, size=size, alpha=min(1, a0 + (t - t0) / 0.12) * win(t, t0, t1, 0, 0.4), anim=None,
                 scale=1 + 0.35 * (1 - k), **kw)


def clock(cv, tau, a=1.0, ds=0.0):
    if a <= 0:
        return
    add_text(cv, f'第 {max(tau, 0):4.1f} 秒', W - 50, 40, size=32, alpha=a, anim=None, anchor='r', weight=700,
             color=(0.88, 0.9, 1.0))
    sp = abs(ds) * FPS
    if sp > 2.2:
        tag = '倒放' if ds < 0 else '快进'
        add_text(cv, f'{tag} ×{sp:.0f}', W - 50, 80, size=26, alpha=a * min(1, (sp - 2.2) / 1.5), anim=None,
                 anchor='r', weight=700, color=GOLD)


def dim(cv, a, box=None):
    if a > 0:
        cv.c.set_source_rgba(0.0, 0.0, 0.02, a)
        cv.c.paint()
        g = cv.g
        g.save()
        g.set_operator(cairo.OPERATOR_OVER)
        g.set_source_rgba(0, 0, 0, a)
        g.paint()
        if box:
            rrect(g, *box)
            g.set_source_rgba(0, 0, 0, 0.85 * a)
            g.fill()
        g.restore()


def pivot_scr(cam, n, dy=0.0):
    return P2(cam, (XS[n], PY + dy, 0))


def count_labels(cv, cam, tau, a, dy=0.5, final=None, size=30, t_in=None):
    if a <= 0:
        return
    for n in range(N):
        al = a
        if t_in is not None:
            al = a * clamp01((t_in - 0.12 * n) / 0.25)
            if al <= 0:
                continue
        x, y, z = pivot_scr(cam, n, dy)
        v = int(math.floor(FREQ[n] * max(tau, 0) + 1e-6)) if final is None else final[n]
        add_text(cv, str(v), x, y, size=size, alpha=al, anim=None, weight=800, color=mix(COLS[n], CREAM, 0.35),
                 glow=0.15)


def dials(cv, cam, tau, a, y=172, tips=0.0, r=27):
    if a <= 0:
        return
    c = cv.c
    pts = []
    for n in range(N):
        x, _, _ = pivot_scr(cam, n)
        al = a * clamp01(a * 15 - n * 0.6) if a < 1 else a
        ang = -math.pi / 2 + OMG[n] * tau
        c.set_source_rgba(0.02, 0.03, 0.07, 0.65 * al)
        c.arc(x, y, r, 0, TAU)
        c.fill()
        c.set_source_rgba(*COLS[n], 0.55 * al)
        c.set_line_width(2)
        c.arc(x, y, r, 0, TAU)
        c.stroke()
        c.set_source_rgba(1, 1, 1, 0.5 * al)
        c.move_to(x, y - r + 2)
        c.line_to(x, y - r + 8)
        c.stroke()
        tx, ty = x + math.cos(ang) * r * 0.86, y + math.sin(ang) * r * 0.86
        pts.append((tx, ty))
        for ctx, w_, k in ((c, 3.2, 1.0), (cv.g, 5, 0.55)):
            ctx.set_source_rgba(*(v * k * al for v in COLS[n]), 1 if ctx is cv.g else al)
            ctx.set_line_width(w_)
            ctx.move_to(x, y)
            ctx.line_to(tx, ty)
            ctx.stroke()
        c.set_source_rgba(*CREAM, al)
        c.arc(x, y, 3, 0, TAU)
        c.fill()
    if tips > 0:
        c.set_source_rgba(*GOLD, 0.5 * tips * a)
        c.set_line_width(1.6)
        polyline(c, pts, close=False)
        c.stroke()


def bob_line(cv, scr, pends, a, col=GOLD, width=2.5):
    if a <= 0:
        return
    pts = [scr[id(p)][:2] for p in pends if id(p) in scr]
    cv.c.set_source_rgba(*(v * 0.75 for v in col), a)
    cv.c.set_line_width(width)
    polyline(cv.c, pts, close=False)
    cv.c.stroke()
    cv.g.set_source_rgba(*(v * 0.35 * a for v in col))
    cv.g.set_line_width(width)
    polyline(cv.g, pts, close=False)
    cv.g.stroke()


def hidden_wave(cv, cam, tau, a):
    if a <= 0:
        return
    s = np.linspace(-0.45, 14.45, 1400)
    x = (s - 7) * SP
    w = TAU * (K0 + s) / GAM
    L = 9.81 / w ** 2 * 10
    th = A0 * np.cos(w * tau)
    P = np.stack([x, PY - L * np.cos(th), L * np.sin(th)], -1)
    X, Y, Z = cam.proj(P)
    pts = list(zip(X, Y))
    cv.c.set_source_rgba(0.75, 0.92, 1.0, 0.55 * a)
    cv.c.set_line_width(2.0)
    polyline(cv.c, pts, close=False)
    cv.c.stroke()
    cv.g.set_source_rgba(0.12, 0.30, 0.45, a)
    cv.g.set_line_width(5)
    polyline(cv.g, pts, close=False)
    cv.g.stroke()


def groups(cv, scr, pends, k, a):
    if a <= 0 or k < 2:
        return
    for j in range(k):
        mem = [pends[n] for n in range(j, N, k)]
        bob_line(cv, scr, mem, a * 0.8, GCOL[j % 4], 2.2)
        for p in mem:
            x, y, z = scr[id(p)]
            cv.c.set_source_rgba(*GCOL[j % 4], 0.8 * a)
            cv.c.set_line_width(2.5)
            cv.c.arc(x, y, 34, 0, TAU)
            cv.c.stroke()


# ------------------------------------------------------------------ sections
class Section:
    name, dur, cues, xin = '', 1.0, [], 0.0
    t0 = 0.0

    def draw(self, cv, t):
        pass

    def post(self, img, t):
        return img


class Hook(Section):
    name, dur = 'hook', 9.5
    KEYS = [(0, 5.0, 1), (3.0, 8.0, 1), (4.0, 23.0, 1), (5.6, 24.6, 1), (6.6, 59.0, 1), (9.5, 61.9, 1)]
    cues = [(0.0, 'hit_soft', 0.7, 0), (0.0, 'shimmer', 0.35, 0), (3.0, 'whoosh', 0.45, 0.2),
            (5.6, 'whoosh', 0.5, -0.2), (7.6, 'chord', 0.9, 0), (7.6, 'hit_soft', 0.6, 0)]

    def tau(self, t):
        return keyed(t, self.KEYS)

    def cam(self, t):
        return vlerp(HERO, (-0.46, 0.15, 13.2, -0.6, 2.2, 0.0, 50), ease_io(t / 9.5))

    def draw(self, cv, t):
        tau = self.tau(t)
        ds = tau - self.tau(t - 1 / FPS)
        cam = cam_of(self.cam(t))
        world(cv, cam, self.t0 + t, rig(), tau, ds)
        cv.flash = 0.20 * math.exp(-max(0, t - 7.6) * 5) if t >= 7.6 else 0
        clock(cv, tau, 1.0, ds)
        stamp(cv, t, 0.0, 7.4, '15个单摆，为什么能跳出[h]蛇形舞[/]？', W / 2, 122, 72, glow=0.25, a0=1.0)
        cap(cv, t, 0.9, 3.1, '没人指挥，它们自己排成了一条蛇……')
        cap(cv, t, 3.9, 5.8, '下一秒，突然[d]乱成一团[/]……')
        cap(cv, t, 6.6, 9.5, '可到了第60秒——[h]全体重新对齐[/]！')


class Quiz(Section):
    name, dur = 'quiz', 10.5
    cues = [(0.3, 'pop', 0.4, 0), (1.0, 'pop', 0.3, -0.2), (1.4, 'pop', 0.3, 0), (1.8, 'pop', 0.3, 0.2),
            (4.4, 'tock', 0.6, 0), (5.4, 'tock', 0.6, 0), (6.4, 'tock', 0.6, 0), (7.4, 'chime', 0.35, 0),
            (7.4, 'hit_soft', 0.5, 0)]

    def tau(self, t):
        return 61.9 + t

    def draw(self, cv, t):
        tau = self.tau(t)
        cam = cam_of(vlerp((-0.46, 0.15, 13.2, -0.6, 2.2, 0.0, 50), (-0.36, 0.16, 14.2, -0.4, 2.25, 0, 50),
                           ease_io(t / self.dur)))
        world(cv, cam, self.t0 + t, rig(), tau, 1 / FPS)
        clock(cv, tau, win(t, -1, 1.2, 0, 0.5))
        a = win(t, 0.0, self.dur + 1, 0.4, 0.3)
        dim(cv, 0.45 * a, (W / 2 - 600, 175, 1200, 520, 18))
        panel(cv, W / 2 - 600, 175, 1200, 520, a, fill=(0.02, 0.03, 0.07), fill_a=0.70, r=18)
        add_text(cv, '先猜一猜：它们靠什么保持“默契”？', W / 2, 250, 62, alpha=a, t=t - 0.3, glow=0.15)
        opts = ['A.  横梁把振动悄悄传给了彼此', 'B.  空气带着它们一起摆', 'C.  谁也不理谁，各摆各的']
        rv = ease_out((t - 7.4) / 0.4) if t > 7.4 else 0
        for i, o in enumerate(opts):
            ti = t - 1.0 - 0.4 * i
            if ti < 0:
                continue
            y = 375 + i * 100
            if i == 2:
                al, col = a, mix(CREAM, GOLD, rv)
                if rv > 0:
                    c = cv.c
                    rrect(c, W / 2 - 520, y - 40, 1040, 80, 14)
                    c.set_source_rgba(*GOLD, 0.16 * rv * a)
                    c.fill_preserve()
                    c.set_line_width(2.5)
                    c.set_source_rgba(*GOLD, 0.8 * rv * a)
                    c.stroke()
            else:
                al, col = a * (1 - 0.65 * rv), CREAM
            add_text(cv, o, W / 2 - 470, y, 48, alpha=al, t=ti, anchor='l', color=col, weight=700)
        for k, tk in enumerate((4.4, 5.4, 6.4)):
            if tk <= t < tk + 1.0:
                u = t - tk
                add_text(cv, str(3 - k), W / 2 + 470, 475, 130, alpha=a * (1 - ss(0.6, 1.0, u)), anim=None,
                         scale=1 + 0.4 * (1 - ease_out(u / 0.25)), color=GOLD, glow=0.3)
        cap(cv, t, 7.6, self.dur + 1, '答案是 C：它们之间[h]没有任何联系[/]，每个摆只管自己')


T_ONE = TAU * math.sqrt(0.30 / 9.81)
T_SH = TAU * math.sqrt(0.10 / 9.81)
T_LG = TAU * math.sqrt(0.40 / 9.81)


def _w(Lu):
    return math.sqrt(9.81 / (Lu / 10))


class Rhythm(Section):
    name, dur, xin = 'rhythm', 25.0, 0.8
    cues = ([(k * T_ONE, 'tock', 0.35, 0) for k in range(1, 7)]
            + [(7.5, 'whoosh_in', 0.25, 0)] + [(7.5 + k * T_ONE, 'tock', 0.35, 0) for k in range(1, 3)]
            + [(11.0, 'whoosh_in', 0.25, 0)] + [(11.0 + k * T_ONE, 'tock', 0.35, 0) for k in range(1, 3)]
            + [(14.5, 'whoosh_in', 0.3, 0)]
            + [(14.5 + k * T_SH, 'mar_hi', 0.35, -0.35) for k in range(1, 16)]
            + [(14.5 + k * T_LG, 'mar_lo', 0.45, 0.35) for k in range(1, 8)])

    def draw(self, cv, t):
        cam = cam_of(vlerp(FRONT, (0.05, 0.10, 12.0, 0.0, 2.3, 0.0, 50), ease_io(t / self.dur)))
        X = (1, 0, 0)
        ps, s, labels = [], t, []
        if t < 7.5:
            a = win(t, -1, 7.5, 0, 0.3)
            ps = [Pend((0, PY, 0), 3.0, 0.42, _w(3.0), axis=X, col=GOLD, alpha=a)]
        elif t < 11.0:
            s = t - 7.5
            a = win(t, 7.5, 11.0, 0.3, 0.3)
            ps = [Pend((-2.2, PY, 0), 3.0, 0.42, _w(3.0), axis=X, r=0.13, col=KEY, alpha=a),
                  Pend((2.2, PY, 0), 3.0, 0.42, _w(3.0), axis=X, r=0.29, col=GOLD, alpha=a)]
            labels = [('轻', -2.2, 3.0), ('重', 2.2, 3.0)]
        elif t < 14.5:
            s = t - 11.0
            a = win(t, 11.0, 14.5, 0.3, 0.3)
            ps = [Pend((-2.2, PY, 0), 3.0, 0.20, _w(3.0), axis=X, col=KEY, alpha=a),
                  Pend((2.2, PY, 0), 3.0, 0.50, _w(3.0), axis=X, col=GOLD, alpha=a)]
            labels = [('摆幅小', -2.2, 3.0), ('摆幅大', 2.2, 3.0)]
        else:
            s = t - 14.5
            a = win(t, 14.5, 99, 0.3, 0.3)
            ps = [Pend((-2.2, PY, 0), 1.0, 0.42, _w(1.0), axis=X, col=KEY, alpha=a),
                  Pend((2.2, PY, 0), 4.0, 0.42, _w(4.0), axis=X, col=GOLD, alpha=a)]
            labels = [('绳长 L', -2.2, 1.0), ('绳长 4L', 2.2, 4.0)]
        world(cv, cam, self.t0 + t, ps, s, 1 / FPS, beam_a=1.0)
        for p in ps:
            th = np.linspace(-p.A, p.A, 40)
            pts = [P2(cam, p.piv + np.array([p.L * math.sin(a_), -p.L * math.cos(a_), 0]))[:2] for a_ in th]
            cv.c.set_source_rgba(1, 1, 1, 0.18 * p.alpha)
            cv.c.set_line_width(1.5)
            cv.c.set_dash([6, 8])
            polyline(cv.c, pts, close=False)
            cv.c.stroke()
            cv.c.set_dash([])
        for txt, x, L in labels:
            lx, ly, _ = P2(cam, (x + math.copysign(1.25, x), PY - 0.62 * L, 0))
            add_text(cv, txt, lx, ly, 40, alpha=ps[0].alpha, t=1e9, anim=None, weight=700)
        if t < 7.5:
            add_text(cv, '周期 T ≈ 1.1 秒', W / 2 + 330, 300, 46, alpha=win(t, 2.6, 7.5, 0.3, 0.3), t=t - 2.6,
                     color=GOLD)
            # period ring
            u = (t % T_ONE) / T_ONE
            bx, by, _ = P2(cam, (0, PY, 0))
            cv.c.set_source_rgba(*GOLD, 0.7 * win(t, 1.0, 7.5))
            cv.c.set_line_width(4)
            cv.c.arc(bx, by - 70, 28, -math.pi / 2, -math.pi / 2 + TAU * u)
            cv.c.stroke()
            cv.c.set_source_rgba(1, 1, 1, 0.15 * win(t, 1.0, 7.5))
            cv.c.arc(bx, by - 70, 28, 0, TAU)
            cv.c.stroke()
        if t > 15.8:
            al = win(t, 15.8, 99, 0.4, 0.3)
            add_math(cv, r'T = 2\pi\sqrt{L/g}', W / 2, 330, 60, color=GOLD, alpha=al, glow=0.2)
        cap(cv, t, 0.3, 7.4, '先看一个摆：来回一趟的时间，叫作[k]周期[/]')
        cap(cv, t, 7.7, 10.9, '换一个重得多的球？——[k]节奏不变[/]')
        cap(cv, t, 11.2, 14.4, '摆得远一点？——几乎[k]也不变[/]（角度不大时）')
        cap(cv, t, 14.7, 18.0, '真正决定节奏的，是[k]绳长[/]')
        cap(cv, t, 18.0, 21.4, '绳长4倍，周期只变2倍：短的摆两下，长的才摆一下')
        cap(cv, t, 21.5, 25.6, '所以：剪准每根绳的长度，就能给每个摆[h]定好节拍[/]')


NOTE_T = 3.4


class Tuning(Section):
    name, dur, xin = 'tuning', 32.0, 0.8
    cues = ([(0.2, 'cloth', 0.4, 0), (2.0, 'release', 0.6, 0)]
            + [(NOTE_T + 0.12 * n, f'n{n}', 0.38, -0.6 + 1.2 * n / 14) for n in range(N)]
            + [(15.0, 'chime', 0.18, 0)])

    def tau(self, t):
        return max(0.0, t - 2.0)

    def draw(self, cv, t):
        tau = self.tau(t)
        ds = self.tau(t) - self.tau(t - 1 / FPS)
        cam = cam_of(vlerp(HERO, (-0.40, 0.16, 14.0, -0.5, 2.25, 0.0, 50), ease_io(t / self.dur)))
        ps = rig()
        world(cv, cam, self.t0 + t, ps, tau, ds)
        clock(cv, tau, win(t, 0, 99, 0.5))
        la = win(t, NOTE_T - 0.1, 26.8, 0, 0.4)
        count_labels(cv, cam, tau, la, dy=0.55, final=[51 + n for n in range(N)], size=30, t_in=t - NOTE_T)
        if la > 0:
            x, y, _ = pivot_scr(cam, 0, 1.15)
            add_text(cv, '每分钟摆动次数', x + 40, y - 6, 30, alpha=la * clamp01((t - NOTE_T - 1.6) / 0.4), anim=None,
                     anchor='l', color=DIMC, weight=700)
        if 21.0 < t < 27.0:
            al = win(t, 21.0, 26.8, 0.4, 0.4)
            for n, txt in ((0, '34.4 cm'), (N - 1, '21.2 cm')):
                x, y, _ = P2(cam, (XS[n], PY - LEN[n] - 0.55, 0))
                add_text(cv, txt, x, y + 10, 34, alpha=al, anim=None, color=COLS[n], weight=800, glow=0.15)
        cap(cv, t, 0.3, 2.6, '把15个摆拉到同一侧，同时松手——')
        cap(cv, t, 2.8, 9.0, '每根绳的长度，都是精确算好的')
        cap(cv, t, 9.0, 15.0, '60秒里，最长的摆[k]51[/]次，下一根52次……最短的[k]65[/]次')
        cap(cv, t, 15.0, 21.0, '规律只有一条：[h]每根都比左边的邻居，多摆一次[/]')
        cap(cv, t, 21.0, 26.5, '所以绳长从34.4厘米，一根根缩短到21.2厘米')
        cap(cv, t, 26.5, 32.6, '可是，“多摆一次”怎么就变出了一条蛇？')


class Dials(Section):
    name, dur, xin = 'dials', 16.4, 0.6
    cues = [(0.0, 'rewind', 0.55, 0), (0.8, 'rewind', 0.35, 0), (2.4, 'shimmer', 0.3, 0), (3.9, 'release', 0.5, 0)]

    def tau(self, t):
        if t < 2.0:
            return 30.0 * (1 - ease_io(t / 2.0))
        return max(0.0, t - 3.9)

    def draw(self, cv, t):
        tau = self.tau(t)
        ds = tau - self.tau(t - 1 / FPS)
        k = ease_io(clamp01(t / 2.2))
        cam = cam_of(vlerp((-0.40, 0.16, 14.0, -0.5, 2.25, 0.0, 50), TOP, k))
        ps = rig()
        scr = world(cv, cam, self.t0 + t, ps, tau, ds)
        clock(cv, tau, 1.0, ds)
        da = clamp01((t - 2.2) / 0.8)
        dials(cv, cam, tau, da, tips=clamp01((t - 7.0) / 0.6))
        bob_line(cv, scr, ps, 0.7 * clamp01((t - 12.0) / 0.8), GOLD, 2.5)
        if t > 7.0:
            al = win(t, 7.0, 99, 0.4)
            add_text(cv, f'相邻两根相差：6° × {tau:4.1f} 秒 = [h]{6 * tau:5.1f}°[/]', W - 60, H - 190, 40, alpha=al,
                     anim=None, anchor='r', weight=700)
        cap(cv, t, 0.2, 2.2, '倒回起点，换个角度，从上往下看')
        cap(cv, t, 2.4, 7.0, '给每个摆配一根“进度指针”：摆一个来回，指针转一圈')
        cap(cv, t, 7.0, 12.0, '每过1秒，每根指针都比左边的邻居[k]多转6°[/]')
        cap(cv, t, 12.0, 16.7, '相邻差得一样多，连起来就是一条[k]平滑的波[/]')


class Patterns(Section):
    name, dur = 'patterns', 32.6
    KEYS = [(0, 12.5, 1), (9.5, 22.0, 1), (11.0, 27.5, 1), (15.5, 32.0, 1), (17.0, 37.5, 1), (32.6, 53.1, 1)]
    MOM = [(2.5, 4, 15), (7.5, 3, 20), (13.5, 2, 30), (19.5, 3, 40), (24.5, 4, 45)]
    cues = ([(0.0, 'hit_soft', 0.5, 0)] + [(m, f'grp{k}', 0.45, 0) for m, k, _ in MOM]
            + [(9.5, 'whoosh', 0.45, 0), (15.5, 'whoosh', 0.45, 0)])

    def tau(self, t):
        return keyed(t, self.KEYS)

    def draw(self, cv, t):
        tau = self.tau(t)
        ds = tau - self.tau(t - 1 / FPS)
        cam = cam_of(vlerp(TOP, (0.06, 1.32, 13.2, 0.0, 2.0, -0.5, 52), ease_io(t / self.dur)))
        ps = rig()
        scr = world(cv, cam, self.t0 + t, ps, tau, ds)
        clock(cv, tau, 1.0, ds)
        dials(cv, cam, tau, 0.85, tips=0.6)
        bob_line(cv, scr, ps, 0.25, GOLD, 1.5)
        for m, k, sec in self.MOM:
            a = win(t, m - 1.4, m + 1.6, 0.4, 0.5)
            if a > 0:
                groups(cv, scr, ps, k, a)
                name = {2: '2 队', 3: '3 队', 4: '4 队'}[k]
                add_text(cv, name, W - 60, H - 200, 64, alpha=a, anim=None, anchor='r', color=GOLD, glow=0.3,
                         scale=1 + 0.25 * (1 - ease_out(clamp01((t - m + 1.4) / 0.3))))
        cap(cv, t, 0.0, 5.0, '第15秒：相邻差90°，每4个一循环——排成[k]4队[/]')
        cap(cv, t, 5.0, 9.4, '第20秒：相邻差120°——[k]3队[/]')
        cap(cv, t, 11.0, 15.4, '第30秒：相邻差180°，一个左一个右——[k]拉链[/]！')
        cap(cv, t, 15.6, 18.0, '在这些时刻之间，看上去就是[d]一团乱[/]')
        cap(cv, t, 18.0, 25.6, '第40秒又是3队，第45秒又是4队……')
        cap(cv, t, 25.6, 32.8, '过了30秒，所有图案开始[k]倒着重演[/]一遍')


class Hidden(Section):
    name, dur, xin = 'hidden', 20.0, 0.6
    KEYS = [(5.5, 9.9, 1), (12.5, 26.0, 1), (20.0, 33.5, 1)]
    cues = [(0.0, 'rewind', 0.55, 0), (0.8, 'rewind', 0.35, 0), (2.0, 'shimmer', 0.45, 0), (5.5, 'whoosh', 0.35, 0),
            (16.5, 'grp2', 0.4, 0)]

    def tau(self, t):
        if t < 1.6:
            return 53.1 + (6.0 - 53.1) * ease_io(t / 1.6)
        if t < 5.5:
            return 6.0 + (t - 1.6)
        return keyed(t, self.KEYS)

    def draw(self, cv, t):
        tau = self.tau(t)
        ds = tau - self.tau(t - 1 / FPS)
        cam = cam_of(vlerp((0.06, 1.32, 13.2, 0.0, 2.0, -0.5, 52), (0.0, 1.36, 12.4, 0.0, 2.0, -0.1, 52),
                           ease_io(t / self.dur)))
        ps = rig()
        tgx = self.t0 + t
        background(cv, cam, tgx)
        lanterns(cv, cam, tgx)
        beam(cv, cam, tgx, 0)
        hidden_wave(cv, cam, tau, clamp01((t - 2.0) / 1.2))
        draw_pends(cv, cam, ps, tau, ds, tgx, 0)
        fireflies(cv, cam, tgx)
        clock(cv, tau, 1.0, ds)
        cap(cv, t, 0.2, 2.0, '再倒回开头——')
        cap(cv, t, 2.0, 6.0, '想象相邻两个摆之间，还藏着[k]无数个看不见的摆[/]')
        cap(cv, t, 6.0, 10.5, '它们连成一条真正的波，15个摆只是波上的15个点')
        cap(cv, t, 10.5, 13.8, '时间越久，这条波拧得越[k]密[/]')
        cap(cv, t, 13.8, 17.0, '密到15个点“跟不上”时，我们看到的就是[d]一团乱[/]')
        cap(cv, t, 17.0, 20.3, '就像视频里飞转的车轮，看起来反而在倒转')


class Return(Section):
    name, dur, xin = 'return', 13.9, 0.8
    KEYS = [(0, 33.5, 1), (2.0, 35.5, 1), (9.5, 55.6, 1), (13.9, 60.0, 1)]
    cues = [(2.0, 'riser', 0.25, 0), (4.6, 'tickrun', 0.25, 0)]

    def tau(self, t):
        return keyed(t, self.KEYS)

    def draw(self, cv, t):
        tau = self.tau(t)
        ds = tau - self.tau(t - 1 / FPS)
        k = ease_io(clamp01(t / 2.6))
        cam = cam_of(vlerp((0.0, 1.36, 12.4, 0.0, 2.0, -0.1, 52), (-0.55, 0.16, 14.0, -0.7, 2.25, 0.0, 50), k))
        ps = rig()
        world(cv, cam, self.t0 + t, ps, tau, ds)
        clock(cv, tau, 1.0, ds)
        count_labels(cv, cam, tau, clamp01((t - 4.5) / 0.5), dy=0.55, size=30)
        cap(cv, t, 0.3, 4.5, '可它们为什么一定会[h]重新对齐[/]？')
        cap(cv, t, 4.5, 9.3, '数一数，每个摆一共摆了几次——')
        cap(cv, t, 9.5, 13.0, '到第60秒：51次、52次……65次，全是[k]整数[/]')
        cv.fade = 1 - 0.55 * ss(12.9, 13.8, t)


class Finale(Section):
    name, dur = 'finale', 16.6
    cues = [(0.0, 'chord', 1.0, 0), (0.0, 'hit_soft', 0.8, 0), (0.0, 'whoosh_in', 0.4, 0), (13.5, 'shimmer', 0.3, 0)]

    def tau(self, t):
        return 60.0 + t

    def draw(self, cv, t):
        tau = self.tau(t)
        cam = cam_of(vlerp((-0.55, 0.16, 14.0, -0.7, 2.25, 0.0, 50), (-0.30, 0.15, 15.0, -0.4, 2.3, 0.0, 50),
                           ease_io(t / self.dur)))
        ps = rig()
        world(cv, cam, self.t0 + t, ps, tau, 1 / FPS)
        cv.flash = 0.35 * math.exp(-t * 4.5)
        clock(cv, tau, win(t, -1, 12.8, 0, 0.5))
        count_labels(cv, cam, tau, win(t, -1, 1.1, 0, 0.4), dy=0.55, final=[51 + n for n in range(N)], size=30)
        stamp(cv, t, 1.0, 4.4, '第60秒：[h]全员归位[/]', W / 2, 150, 96, glow=0.3)
        cap(cv, t, 0.4, 4.2, '每个摆都恰好摆完整数次，一起回到起点')
        cap(cv, t, 4.2, 9.0, '秩序 → 混乱 → 秩序，只因为一条规则：[k]相邻多摆一次[/]')
        cap(cv, t, 9.0, 13.4, '雷达和5G天线也用这招：一排天线“相邻差一点”，波束就会转向')
        if t > 13.3:
            a = win(t, 13.3, 99, 0.6)
            dim(cv, 0.5 * a)
            add_text(cv, '摆 波', W / 2, H / 2 - 60, 120, alpha=a, t=t - 13.3, glow=0.35, color=GOLD)
            add_text(cv, 'PENDULUM WAVE', W / 2, H / 2 + 50, 40, alpha=a * 0.8, t=t - 13.6, tracking=0.3, weight=700)
            add_text(cv, '开头那道题，你猜对了吗？', W / 2, H - 100, 46, alpha=a, t=t - 13.9)
        cv.fade = 1 - ss(self.dur - 1.3, self.dur, t)


SECTIONS = [Hook(), Quiz(), Rhythm(), Tuning(), Dials(), Patterns(), Hidden(), Return(), Finale()]
STARTS = list(np.cumsum([0] + [s.dur for s in SECTIONS])[:-1])
for _s, _t in zip(SECTIONS, STARTS):
    _s.t0 = float(_t)
TOTAL = float(sum(s.dur for s in SECTIONS))


def locate(t):
    i = max(0, bisect.bisect_right(STARTS, t) - 1)
    return i, t - STARTS[i]


def all_cues():
    return [(t0 + tl, n, g, p) for s, t0 in zip(SECTIONS, STARTS) for (tl, n, g, p) in s.cues]


def _one(sec, tl, idx):
    cv = Canvas()
    cv.grain = 0.6
    sec.draw(cv, tl)
    return sec.post(finish(cv, idx), tl)


def render_frame(t, idx=0):
    i, tl = locate(t)
    sec = SECTIONS[i]
    img = _one(sec, tl, idx)
    if i > 0 and tl < sec.xin:
        prev = SECTIONS[i - 1]
        a = ease_io(tl / sec.xin)
        img = (img * a + _one(prev, prev.dur + tl, idx) * (1 - a) + 0.5).astype(np.uint8)
    vk_core._KEEP.clear()
    return img
