"""Chaos game -> Sierpinski triangle. Contract: TOTAL, render_frame(t, idx)."""
import math, bisect
import numpy as np
import cairo
import cv2
import vk_core
from vk_core import *
import sim
from sim import V, P0, POS, R, DIE, A1, A2, A3, A4

# ---------------------------------------------------------------- palette
BG_TOP, BG_BOT = (0.016, 0.020, 0.055), (0.045, 0.028, 0.080)
CORAL = (1.0, 0.46, 0.50)
CYAN = (0.40, 0.86, 1.0)
GOLD = (1.0, 0.80, 0.36)
VIOLET = (0.66, 0.54, 1.0)
GREEN = (0.45, 0.95, 0.55)
COL = np.array([CORAL, CYAN, GOLD], np.float32)
VC = [CORAL, CYAN, GOLD]
set_tags({'w': CREAM, 'h': GOLD, 'k': CYAN, 'r': CORAL, 'v': VIOLET, 'd': DIMC, 'g': GREEN})

TX = 1540.0                      # right text column centre
VA, VB, VCC = [tuple(v) for v in V]
MID = [((V[i] + V[(i + 1) % 3]) / 2) for i in range(3)]      # AB, BC, CA midpoints
HOLE = [tuple(MID[0]), tuple(MID[1]), tuple(MID[2])]
CEN = tuple(V.mean(0))

# dot colours: last roll + a bit of the one before
DCOL = (0.72 * COL[A1] + 0.28 * COL[A2]).astype(np.float32)


# ---------------------------------------------------------------- background (cached)
def _bg_tex():
    yy = np.linspace(0, 1, H, dtype=np.float32)[:, None, None]
    img = np.array(BG_TOP, np.float32) * (1 - yy) + np.array(BG_BOT, np.float32) * yy
    img = np.broadcast_to(img, (H, W, 3)).copy()
    n1 = cv2.resize(fbm(H // 4, W // 4, seed=31, octaves=5, base=3), (W, H))
    n2 = cv2.resize(fbm(H // 4, W // 4, seed=47, octaves=5, base=3), (W, H))
    xx = np.linspace(0, 1, W, dtype=np.float32)[None, :]
    yv = np.linspace(0, 1, H, dtype=np.float32)[:, None]
    m1 = np.clip((n1 - 0.45) * 2.2, 0, 1) ** 2 * (0.5 + 0.5 * xx)
    m2 = np.clip((n2 - 0.5) * 2.2, 0, 1) ** 2 * (1 - 0.5 * yv)
    img += m1[..., None] * np.array([0.09, 0.04, 0.15], np.float32) + m2[..., None] * np.array([0.02, 0.06, 0.11], np.float32)
    rng = np.random.default_rng(5)
    st = np.zeros((H, W), np.float32)
    xs, ys = rng.integers(0, W, 800), rng.integers(0, H, 800)
    st[ys, xs] = rng.random(800) ** 3 * 0.8
    st = cv2.GaussianBlur(st, (0, 0), 0.8) * 3
    img += st[..., None] * np.array([0.8, 0.85, 1.0], np.float32)
    return to_surface(np.clip(img, 0, 1), persist=True)


_BG = None


def background(cv, a=1.0):
    global _BG
    if _BG is None:
        _BG = _bg_tex()
    cv.c.save()
    cv.c.identity_matrix()
    paint_img(cv.c, _BG, alpha=a)
    cv.c.restore()


# ---------------------------------------------------------------- text helpers
def say(cv, t, t0, t1, text, y, size=46, x=None, fin=0.3, fout=0.4, sans=True, **kw):
    a = win(t, t0, t1, fin, fout)
    if a > 0:
        add_text(cv, text, TX if x is None else x, y, size=size, alpha=a, t=t - t0, sans=sans, **kw)


def stamp(cv, t, t0, t1, text, x, y, size, **kw):
    if t0 <= t <= t1:
        k = ease_out((t - t0) / 0.28)
        a0 = kw.pop('a0', 0.0)
        add_text(cv, text, x, y, size=size, alpha=min(1, a0 + (t - t0) / 0.12) * win(t, t0, t1, 0, 0.4), anim=None,
                 scale=1 + 0.35 * (1 - k), **kw)


def fmt(n):
    return f'{int(n):,}'


# ---------------------------------------------------------------- point-cloud rendering
def _lg(n):
    return math.log10(max(1.0, n))


def cloud_style(n):
    """sigma, peak brightness, glow factor for a cloud of n dots on the 900 px triangle"""
    L = _lg(n)
    sig = float(np.interp(L, [1, 3, 4.7], [2.6, 1.3, 0.8]))
    b = float(np.interp(L, [1, 3, 5.3], [1.6, 0.85, 0.17]))
    gl = float(np.interp(L, [1, 3, 5.3], [0.8, 0.40, 0.14]))
    return sig, b * TAU * sig * sig, gl


def splat_rgb(img, xs, ys, rgb, flux):
    h, w = img.shape[:2]
    ok = (xs >= 0) & (ys >= 0) & (xs < w - 1) & (ys < h - 1)
    if not ok.any():
        return
    xs, ys, rgb = xs[ok], ys[ok], rgb[ok]
    f = np.broadcast_to(np.asarray(flux, np.float32), ok.shape)[ok]
    x0, y0 = np.floor(xs).astype(np.int64), np.floor(ys).astype(np.int64)
    fx, fy = (xs - x0).astype(np.float32), (ys - y0).astype(np.float32)
    base = y0 * w + x0
    idx = np.concatenate([base, base + 1, base + w, base + w + 1])
    wt = np.concatenate([f * (1 - fx) * (1 - fy), f * fx * (1 - fy), f * (1 - fx) * fy, f * fx * fy])
    for c in range(3):
        img[..., c] += np.bincount(idx, wt * np.tile(rgb[:, c], 4), h * w).reshape(h, w).astype(np.float32)


def paint_cloud(cv, img, sigma, alpha=1.0, glow=0.4):
    if sigma > 0:
        img = cv2.GaussianBlur(img, (0, 0), sigma)
    img = img / (1 + 0.25 * img)
    if alpha < 1:
        img = img * alpha
    c = cv.c
    c.save()
    c.identity_matrix()
    c.set_operator(cairo.OPERATOR_ADD)
    c.set_source_surface(to_surface(img), 0, 0)
    c.paint()
    c.restore()
    if glow > 0:
        sm = cv2.resize(img, (W // 2, H // 2), interpolation=cv2.INTER_AREA) * glow
        g = cv.g
        g.save()
        g.identity_matrix()
        g.set_source_surface(to_surface(sm), 0, 0)
        g.paint()
        g.restore()


class Cam:
    """screen = S + z * (p - F): world point F shown at screen point S"""

    def __init__(self, z=1.0, F=(W / 2, H / 2), S=(W / 2, H / 2)):
        self.z, self.F, self.S = z, F, S

    def scr(self, p):
        return (self.S[0] + self.z * (p[0] - self.F[0]), self.S[1] + self.z * (p[1] - self.F[1]))

    def apply(self, cv):
        cx = self.F[0] + (W / 2 - self.S[0]) / self.z
        cy = self.F[1] + (H / 2 - self.S[1]) / self.z
        cv.set_cam(self.z, cx, cy)


ID = Cam()


def cloud(cv, n, alpha=1.0, cam=ID, hi=0, hi_gain=3.0, lo=1, style_n=None):
    """dots POS[lo..n] (n may be fractional: the last dot fades in)"""
    n_int = int(n)
    if n_int < lo or alpha <= 0:
        return
    sig, flux, gl = cloud_style(style_n or n)
    sig = sig * min(1.6, max(1.0, cam.z ** 0.25))
    p = POS[lo:n_int + 1]
    xs = cam.S[0] + cam.z * (p[:, 0] - cam.F[0])
    ys = cam.S[1] + cam.z * (p[:, 1] - cam.F[1])
    fl = np.full(len(p), flux, np.float32)
    if hi > 0:
        m = min(hi, len(fl))
        fl[-m:] *= np.linspace(1, hi_gain, m, dtype=np.float32)
    frac = n - n_int
    if n_int + 1 < len(POS) and frac > 0.02:
        q = POS[n_int + 1]
        xs = np.append(xs, cam.S[0] + cam.z * (q[0] - cam.F[0]))
        ys = np.append(ys, cam.S[1] + cam.z * (q[1] - cam.F[1]))
        fl = np.append(fl, flux * frac * (hi_gain if hi else 1))
        rgb = DCOL[lo:n_int + 2]
    else:
        rgb = DCOL[lo:n_int + 1]
    img = np.zeros((H, W, 3), np.float32)
    splat_rgb(img, xs, ys, rgb, fl)
    paint_cloud(cv, img, sig, alpha, gl)


def generic_cloud(cv, pts, rgb, n, alpha=1.0, n_style=None, gain=1.0):
    n = int(n)
    if n < 1 or alpha <= 0:
        return
    sig, flux, gl = cloud_style(n_style or n)
    img = np.zeros((H, W, 3), np.float32)
    splat_rgb(img, pts[:n, 0], pts[:n, 1], rgb[:n], flux * gain)
    paint_cloud(cv, img, sig, alpha, gl)


# ---------------------------------------------------------------- shapes
def tri_path(ctx, pts):
    ctx.new_path()
    ctx.move_to(*pts[0])
    ctx.line_to(*pts[1])
    ctx.line_to(*pts[2])
    ctx.close_path()


def tri_fill(cv, pts, col, a=0.3, line=0.0, lw=2.0, glow=0.0):
    c = cv.c
    tri_path(c, pts)
    c.set_source_rgba(*col, a)
    if line > 0:
        c.fill_preserve()
        c.set_line_width(lw)
        c.set_source_rgba(*col, line)
        c.stroke()
    else:
        c.fill()
    if glow > 0:
        tri_path(cv.g, pts)
        cv.g.set_line_width(lw * 2)
        cv.g.set_source_rgba(*[v * glow for v in col], 1)
        cv.g.stroke()


def tri_dash(cv, pts, col, a=1.0, lw=2.5, glow=0.3, off=0.0, dash=(12, 9)):
    for i in range(3):
        dashed_line(cv, pts[i], pts[(i + 1) % 3], col, alpha=a, width=lw, dash=dash, offset=off, glow=glow)


def shrink(pts, v, s):
    """move each vertex the fraction s/2 of the way toward v (s=1: the half-size copy at v)"""
    return [(p[0] + (v[0] - p[0]) * 0.5 * s, p[1] + (v[1] - p[1]) * 0.5 * s) for p in pts]


TRI = [VA, VB, VCC]


def beacon(cv, p, col, a=1.0, pulse=0.0, r=9.0):
    if a <= 0:
        return
    c, g = cv.c, cv.g
    rr = r * (1 + 0.35 * pulse)
    c.new_path()
    c.arc(p[0], p[1], rr + 7, 0, TAU)
    c.set_source_rgba(*col, 0.18 * a)
    c.fill()
    c.arc(p[0], p[1], rr, 0, TAU)
    c.set_source_rgba(*mix(col, (1, 1, 1), 0.45), a)
    c.fill()
    g.new_path()
    g.arc(p[0], p[1], rr * 2.6, 0, TAU)
    g.set_source_rgba(*[v * (0.55 + 0.6 * pulse) * a for v in col], 1)
    g.fill()
    if pulse > 0.02:
        c.new_path()
        c.arc(p[0], p[1], rr + 10 + 40 * (1 - pulse), 0, TAU)
        c.set_line_width(2.5)
        c.set_source_rgba(*col, 0.7 * pulse * a)
        c.stroke()


def beacons(cv, a=1.0, pulses=(0, 0, 0), cam=ID):
    for i in range(3):
        beacon(cv, cam.scr(V[i]), VC[i], a, pulses[i])


def hopper(cv, p, a=1.0, r=6.0, col=(1.0, 0.97, 0.9)):
    if a <= 0:
        return
    cv.c.new_path()
    cv.c.arc(p[0], p[1], r, 0, TAU)
    cv.c.set_source_rgba(*col, a)
    cv.c.fill()
    cv.g.new_path()
    cv.g.arc(p[0], p[1], r * 3.2, 0, TAU)
    cv.g.set_source_rgba(*[v * 0.9 * a for v in col], 1)
    cv.g.fill()


def ring(cv, p, k, col, a=1.0, r0=6, r1=46):
    if not 0 <= k <= 1 or a <= 0:
        return
    cv.c.new_path()
    cv.c.arc(p[0], p[1], r0 + (r1 - r0) * ease_out(k), 0, TAU)
    cv.c.set_line_width(2.5)
    cv.c.set_source_rgba(*col, a * (1 - k))
    cv.c.stroke()


PIPS = {1: [(0, 0)], 2: [(-1, -1), (1, 1)], 3: [(-1, -1), (0, 0), (1, 1)], 4: [(-1, -1), (1, -1), (-1, 1), (1, 1)],
        5: [(-1, -1), (1, -1), (0, 0), (-1, 1), (1, 1)], 6: [(-1, -1), (1, -1), (-1, 0), (1, 0), (-1, 1), (1, 1)]}


def die(cv, x, y, s, face, a=1.0, rot=0.0, col=None, glow=0.25):
    if a <= 0:
        return
    col = col or CREAM
    c = cv.c
    c.save()
    c.translate(x, y)
    c.rotate(rot)
    rrect(c, -s / 2, -s / 2, s, s, s * 0.18)
    c.set_source_rgba(0.10, 0.10, 0.17, 0.92 * a)
    c.fill_preserve()
    c.set_line_width(max(2.0, s * 0.035))
    c.set_source_rgba(*col, 0.85 * a)
    c.stroke()
    for (u, v) in PIPS[int(face)]:
        c.new_path()
        c.arc(u * s * 0.26, v * s * 0.26, s * 0.085, 0, TAU)
        c.set_source_rgba(*col, a)
        c.fill()
    c.restore()
    if glow > 0:
        cv.g.save()
        cv.g.translate(x, y)
        cv.g.rotate(rot)
        rrect(cv.g, -s / 2, -s / 2, s, s, s * 0.18)
        cv.g.set_line_width(s * 0.06)
        cv.g.set_source_rgba(*[v * glow * a for v in col], 1)
        cv.g.stroke()
        cv.g.restore()


def face_col(face):
    return VC[(int(face) - 1) // 2]


def rolling_die(cv, x, y, s, t, t0, t1, face, a=1.0, seed=0):
    """tumbles between t0 and t1 then lands on `face`"""
    if t < t0:
        return
    if t < t1:
        k = (t - t0) / (t1 - t0)
        f = 1 + int(hrand(seed, int(t * 14)) * 6)
        rot = (1 - ease_out(k)) * 5.0
        die(cv, x, y - 30 * math.sin(math.pi * k), s * (0.92 + 0.08 * k), f, a, rot)
    else:
        land = math.exp(-(t - t1) * 6)
        die(cv, x, y, s * (1 + 0.08 * land), face, a, 0.0, col=mix(CREAM, face_col(face), min(1, (t - t1) * 5)),
            glow=0.25 + 0.6 * land)


def corner_dice(cv, a=1.0):
    """little die pairs beside each vertex: A=1,2  B=3,4  C=5,6"""
    if a <= 0:
        return
    spots = [((VA[0] - 10, VA[1] + 52), (1, 2)), ((VB[0] + 10, VB[1] + 52), (3, 4)), ((VCC[0], VCC[1] - 70), (5, 6))]
    for i, ((x, y), fs) in enumerate(spots):
        die(cv, x - 26, y, 40, fs[0], a, col=VC[i], glow=0.15)
        die(cv, x + 26, y, 40, fs[1], a, col=VC[i], glow=0.15)


# ---------------------------------------------------------------- sections
class Section:
    name, dur, cues = '', 1.0, []
    xin = 0.0

    def draw(self, cv, t):
        pass

    def post(self, img, t):
        return img


# 1 ---- hook: the finished picture, still raining, then rewind
H_N0, H_N1 = 60000, 120000


def hook_n(t):
    if t < 4.4:
        return H_N0 + (H_N1 - H_N0) * t / 4.4
    e = ease_io((t - 4.4) / 2.2)
    return max(0.0, math.exp(math.log(H_N1 + 1) * (1 - e)) - 1)


class Hook(Section):
    name, dur = 'hook', 7.0
    cues = [(0.0, 'hit_soft', 0.55, 0.0), (0.0, 'impact', 0.35, -0.2), (4.35, 'rewind', 0.45, 0.0),
            (4.4, 'whoosh', 0.25, 0.3)]

    def draw(self, cv, t):
        background(cv)
        n = hook_n(t)
        rew = t > 4.4
        cloud(cv, n, hi=0 if rew else 400, hi_gain=4.0)
        k = int(n)
        if n >= 1:
            for j in range(3):
                if k - j >= 1:
                    a = 0.35 * (1 - j / 3)
                    cv.c.new_path()
                    cv.c.move_to(*POS[k - j - 1])
                    cv.c.line_to(*POS[k - j])
                    cv.c.set_line_width(1.5)
                    cv.c.set_source_rgba(1, 1, 1, a)
                    cv.c.stroke()
            hopper(cv, POS[k], 0.9, 5)
        else:
            hopper(cv, P0, ss(6.2, 6.8, t), 7)
        beacons(cv, 1.0)
        add_text(cv, '随便乱点', TX, 300, size=74, anim=None, glow=0.1)
        add_text(cv, '为什么画出了', TX, 405, size=74, anim=None, glow=0.1)
        add_text(cv, '[h]完美的三角形[/]？', TX, 515, size=84, anim=None, glow=0.3)
        lab = '已经随机点了' if not rew else '◀◀ 倒带'
        add_text(cv, lab, TX, 660, size=36, anim=None, color=DIMC, sans=True)
        add_text(cv, fmt(n) + ' 个点', TX, 730, size=56, anim=None, color=CREAM, glow=0.15)
        say(cv, t, 1.6, 4.4, '规则里，根本没有“三角形”', 840, 40)
        say(cv, t, 4.6, 7.2, '倒回去，从第一个点看', 840, 40, fout=0.3)
        cv.flash = 0.10 * math.exp(-t * 5)
        cv.ca = 2.5 * win(t, 4.4, 6.6, 0.3, 0.4)


# 2 ---- the rule
STEP_T = [2.6, 4.7, 6.5, 8.1]
HOP = 0.5
DROP = 9.9          # local time of the BGM drop
R_END = 120


def rules_n(t):
    """returns (dots placed as float, hop progress for the hopper or None)"""
    if t < DROP:
        k = 0
        for i, ts in enumerate(STEP_T):
            if t >= ts + HOP:
                k = i + 1
            elif t >= ts:
                return float(i), (t - ts) / HOP
        return float(k), None
    u = clamp01((t - DROP) / 7.0)
    return 4 + (R_END - 4) * u ** 1.6, None


class Rules(Section):
    name, dur = 'rules', 17.0
    cues = [(0.3, 'pop', 0.3, 0.3)]
    DY = 640

    def draw(self, cv, t):
        background(cv)
        n, hop = rules_n(t)
        k = int(n)
        pulses = [0.0, 0.0, 0.0]
        # previous dots
        if k >= 1:
            cloud(cv, n if hop is None else k, style_n=max(10, n))
        # start marker
        a0 = 1 - ss(DROP, DROP + 2, t)
        cv.c.new_path()
        cv.c.arc(*P0, 11, 0, TAU)
        cv.c.set_line_width(2.5)
        cv.c.set_source_rgba(*CREAM, 0.8 * a0)
        cv.c.stroke()
        if t < STEP_T[0] + 0.6:
            add_text(cv, '起点：随便选', P0[0], P0[1] - 42, size=32, sans=True, alpha=win(t, 0.4, STEP_T[0] + 0.6, 0.3, 0.3) * a0,
                     t=t - 0.4)
        corner_dice(cv, ss(0.8, 1.6, t))
        # slow steps
        if t < DROP:
            for i, ts in enumerate(STEP_T):
                face = DIE[i + 1]
                v = V[R[i + 1]]
                src, dst = POS[i], POS[i + 1]
                if ts - 1.0 <= t < ts + 1.2:
                    vis = win(t, ts - 0.6, ts + 1.2, 0.2, 0.4)
                    dashed_line(cv, tuple(src), tuple(v), face_col(face), alpha=0.7 * vis, width=2.5,
                                k=ss(ts - 0.55, ts - 0.1, t), glow=0.4)
                    pulses[R[i + 1]] = max(pulses[R[i + 1]], math.exp(-max(0, t - (ts - 0.15)) * 3) * (t > ts - 0.15))
                    if i == 0:
                        mp = tuple(dst)
                        add_text(cv, '走一半', mp[0] + 10, mp[1] - 40, size=34, sans=True, color=face_col(face),
                                 alpha=win(t, ts + 0.3, ts + 1.9, 0.2, 0.3), t=t - ts - 0.3)
                if ts <= t < ts + 1.0:
                    ring(cv, tuple(dst), (t - ts - HOP) / 0.6, face_col(face))
            # hopper
            if hop is not None:
                i = k
                p = lerp2(tuple(POS[i]), tuple(POS[i + 1]), ease_io(hop))
            else:
                p = tuple(POS[k])
            hopper(cv, p, 1.0, 6.5)
        else:
            m = int(n)
            hopper(cv, tuple(POS[m]), 0.9, 5.5)
            for j in range(2):
                if m - j >= 1:
                    cv.c.new_path()
                    cv.c.move_to(*POS[m - j - 1])
                    cv.c.line_to(*POS[m - j])
                    cv.c.set_line_width(1.5)
                    cv.c.set_source_rgba(1, 1, 1, 0.3 * (1 - j / 2))
                    cv.c.stroke()
            pulses[R[m]] = 0.6
        beacons(cv, 1.0, pulses)
        # column
        say(cv, t, 0.2, 99, '规则只有一条：', 250, 54, sans=False, glow=0.1)
        say(cv, t, 0.9, 99, '① 掷一次骰子', 345, 44)
        say(cv, t, 1.4, 99, '② 朝对应的角，走[h]一半[/]', 415, 44)
        say(cv, t, 1.9, 99, '③ 点一个点，然后重复', 485, 44)
        # die
        if t < DROP:
            for i, ts in enumerate(STEP_T):
                nxt = STEP_T[i + 1] if i + 1 < len(STEP_T) else DROP
                if ts - 1.0 <= t < nxt - 1.0 or (i == len(STEP_T) - 1 and t >= ts - 1.0):
                    rolling_die(cv, TX, self.DY, 120, t, ts - 1.0, ts - 0.2, DIE[i + 1], seed=i)
        else:
            m = max(1, int(n))
            die(cv, TX, self.DY, 120, DIE[m], 1.0, col=face_col(DIE[m]), glow=0.4)
            say(cv, t, DROP + 0.2, 99, '越点越快……', 790, 44)
            add_text(cv, f'已点 {fmt(n)} 个', TX, 870, size=40, anim=None, color=DIMC, sans=True,
                     alpha=ss(DROP, DROP + 0.4, t))


# 3 ---- quiz
class Quiz(Section):
    name, dur = 'quiz', 10.0
    cues = [(0.2, 'whoosh_in', 0.3, 0.3), (5.5, 'tick', 0.5, 0), (6.5, 'tick', 0.5, 0), (7.5, 'tick', 0.6, 0),
            (8.5, 'pop', 0.4, 0)]

    def draw(self, cv, t):
        background(cv)
        cloud(cv, R_END, style_n=R_END)
        hopper(cv, tuple(POS[R_END]), 0.9, 5.5)
        beacons(cv, 1.0)
        a = ss(0.6, 1.4, t)
        pul = 0.5 + 0.5 * math.sin(t * 4)
        tri_fill(cv, HOLE, GOLD, a=0.06 * a + 0.04 * a * pul)
        tri_dash(cv, HOLE, GOLD, a=0.9 * a, lw=3, glow=0.35, off=-t * 30)
        add_text(cv, '?', CEN[0], CEN[1] + 70, size=110, alpha=a, anim=None, color=GOLD, glow=0.4)
        stamp(cv, t, 0.2, 99, '你先猜', TX, 240, 92, color=GOLD, glow=0.3)
        say(cv, t, 1.0, 99, '一直点下去，点一百万次', 360, 42)
        say(cv, t, 1.6, 99, '中间这块，[h]会被填上吗？[/]', 430, 46)
        ca = win(t, 2.6, 99, 0.3)
        cb = win(t, 3.0, 99, 0.3)
        for (txt, y, aa) in (('A  迟早会被填满', 560, ca), ('B  永远空着', 645, cb)):
            if aa > 0:
                panel(cv, TX - 250, y - 38, 500, 76, alpha=aa, col=CREAM, fill=(0.07, 0.07, 0.13), fill_a=0.8, r=14)
                add_text(cv, txt, TX - 210, y, size=42, alpha=aa, anim=None, anchor='l', sans=True)
        for i, tt in enumerate((5.5, 6.5, 7.5)):
            if tt <= t < tt + 1.0:
                k = (t - tt)
                add_text(cv, str(3 - i), TX, 820, size=120, alpha=1 - ss(0.6, 1.0, k), anim=None,
                         scale=1 + 0.4 * (1 - ease_out(k / 0.3)), color=GOLD, glow=0.3)
        say(cv, t, 4.0, 5.4, '想好了吗？', 820, 44)


# 4 ---- reveal
REV_N = 200000


def reveal_n(t):
    u = clamp01((t - 0.3) / 10.0)
    return R_END * (REV_N / R_END) ** (u ** 1.25)


class Reveal(Section):
    name, dur = 'reveal', 18.0
    cues = [(0.2, 'riser', 0.25, 0.0), (10.6, 'hit_soft', 0.6, 0.0), (10.6, 'impact', 0.25, 0.0),
            (13.0, 'whoosh', 0.2, -0.3), (14.2, 'chime', 0.18, 0.2)]

    def draw(self, cv, t):
        background(cv)
        n = reveal_n(t)
        ff = t < 10.5
        cloud(cv, n, hi=300 if ff else 0, hi_gain=3.5)
        m = int(n)
        if ff:
            hopper(cv, tuple(POS[m]), 0.9, 5)
        beacons(cv, 1.0, [0.5 if (ff and R[m] == i) else 0 for i in range(3)])
        # hole outline
        a = win(t, 0.0, 2.0, 0, 1.5)
        tri_dash(cv, HOLE, GOLD, a=0.8 * a, lw=3, glow=0.3, off=-t * 30)
        ah = win(t, 10.5, 99, 0.2)
        tri_dash(cv, HOLE, GOLD, a=ah * (0.7 + 0.3 * math.sin(t * 5)), lw=3.5, glow=0.5, off=-t * 30)
        # second level holes
        a2 = ss(14.0, 14.8, t)
        if a2 > 0:
            for i in range(3):
                sub = shrink(HOLE, V[i], 1.0)
                tri_dash(cv, sub, VC[i], a=a2 * 0.9, lw=2.5, glow=0.3, off=-t * 25, dash=(9, 7))
        a3 = ss(15.6, 16.4, t)
        if a3 > 0:
            for i in range(3):
                for j in range(3):
                    sub = shrink(shrink(HOLE, V[j], 1.0), V[i], 1.0)
                    tri_dash(cv, sub, VC[i], a=a3 * 0.7, lw=1.8, glow=0.2, off=-t * 20, dash=(6, 5))
        # column
        if ff:
            add_text(cv, '▶▶ 快进', TX, 250, size=40, anim=None, color=DIMC, sans=True, alpha=0.6 + 0.4 * math.sin(t * 8))
        add_text(cv, fmt(n), TX, 350, size=88, anim=None, glow=0.2, alpha=1 - 0.5 * ss(10.5, 11.0, t))
        add_text(cv, '个点', TX, 430, size=38, anim=None, color=DIMC, sans=True, alpha=1 - 0.5 * ss(10.5, 11.0, t))
        stamp(cv, t, 10.6, 99, '答案：[h]B[/]', TX, 560, 80, glow=0.3)
        say(cv, t, 11.3, 99, '中间[h]一个点都进不去[/]', 650, 46)
        say(cv, t, 13.0, 99, '更怪的是——', 760, 42)
        say(cv, t, 14.0, 99, '每个角里，[h]还有更小的洞[/]', 830, 44)
        say(cv, t, 15.6, 99, '洞里还套着洞……', 900, 40, color=DIMC)


# 5 ---- why: half-size copies
class Why(Section):
    name, dur = 'why', 28.0
    cues = [(0.2, 'whoosh_in', 0.3, 0.2), (6.0, 'whoosh', 0.25, -0.5), (9.0, 'whoosh', 0.2, 0.5),
            (10.5, 'whoosh', 0.2, 0.0), (12.0, 'chime', 0.15, 0.0), (15.5, 'deny', 0.25, 0.0),
            (18.0, 'whoosh', 0.2, 0.0), (20.2, 'whoosh', 0.25, 0.0), (21.0, 'pop', 0.4, 0.0),
            (24.0, 'lock', 0.3, 0.0)]

    def cam(self, t):
        k = ss(17.0, 18.5, t) * (1 - ss(25.5, 27.0, t))
        z = lerp(1.0, 0.62, k)
        # keep the triangle centre where it is horizontally, show the area below
        F = (720.0, lerp(570.0, 900.0, k))
        S = (720.0, lerp(570.0, 520.0, k))
        return Cam(z, F, S)

    def draw(self, cv, t):
        background(cv)
        cam = self.cam(t)
        cloud(cv, REV_N, alpha=lerp(1.0, 0.22, ss(1.0, 3.0, t)), cam=cam, style_n=REV_N)
        beacons(cv, 1.0, cam=cam)
        S = cam.scr
        T = [S(p) for p in TRI]
        # full triangle (all possible positions)
        af = ss(3.2, 4.2, t)
        if af > 0:
            fill_a = af * (1 - ss(10.5, 12.0, t))
            tri_fill(cv, T, CREAM, a=0.20 * fill_a, line=0.0)
            tri_dash(cv, T, CREAM, a=0.55 * af, lw=2, glow=0.0, dash=(8, 8))
        # copies
        times = [(6.0, 8.0), (9.0, 10.4), (10.5, 11.9)]
        for i, (t0, t1) in enumerate(times):
            if t >= t0:
                s = ease_io((t - t0) / (t1 - t0))
                pts = [S(p) for p in shrink(TRI, V[i], s)]
                col = mix(CREAM, VC[i], s)
                tri_fill(cv, pts, col, a=0.30 * af, line=0.9 * af, lw=2.5, glow=0.35 * s)
        # forbidden hole
        ah = ss(15.5, 16.0, t)
        if ah > 0:
            Hh = [S(p) for p in HOLE]
            tri_fill(cv, Hh, CORAL, a=0.10 * ah * (0.7 + 0.3 * math.sin(t * 6)))
            tri_dash(cv, Hh, CORAL, a=ah, lw=3.5, glow=0.4, off=-t * 30)
            add_text(cv, '禁区', S(CEN)[0], S(CEN)[1] + 40, size=int(52 * cam.z ** 0.5), anim=None, color=CORAL,
                     alpha=ah, glow=0.3)
        # preimage of the hole under "jump toward C": triangle A, B, A+B-C (below the base)
        ap = ss(18.6, 19.4, t) * (1 - ss(25.0, 26.0, t))
        if ap > 0:
            pre = [VA, VB, (VA[0] + VB[0] - VCC[0], VA[1] + VB[1] - VCC[1])]
            Pp = [S(p) for p in pre]
            tri_fill(cv, Pp, GOLD, a=0.12 * ap)
            tri_dash(cv, Pp, GOLD, a=ap, lw=3, glow=0.4, off=-t * 30)
            # a sample point jumping from below into the hole
            x0 = (720.0, 1440.0)
            x1 = (720.0, (1440.0 + VCC[1]) / 2)
            k = ease_io((t - 20.2) / 0.8)
            if t >= 19.4:
                q = S(lerp2(x0, x1, k))
                dashed_line(cv, S(x0), S(VCC), GOLD, alpha=0.6 * ap, width=2, k=ss(19.4, 20.1, t), glow=0.3)
                hopper(cv, q, ap, 6.5, col=mix(CREAM, GOLD, 0.4))
                if t > 21.0:
                    ring(cv, q, (t - 21.0) / 0.7, GOLD, ap)
            add_text(cv, '起跳点', S((720.0, 1300.0))[0] + 120, S((720.0, 1300.0))[1], size=34, sans=True,
                     color=GOLD, alpha=ap, t=t - 18.6)
        # column
        stamp(cv, t, 0.2, 99, '为什么？', TX, 210, 88, glow=0.2, color=GOLD)
        f1 = 1 - ss(16.5, 17.2, t)
        say(cv, t, 1.6, 17.2, '秘密就在“走一半”', 320, 46)
        say(cv, t, 3.4, 17.2, '假设点可能在[w]三角形里任何地方[/]', 395, 38)
        say(cv, t, 6.0, 17.2, '全部朝[r]左下角[/]走一半：', 470, 42)
        say(cv, t, 7.6, 17.2, '整块缩成[r]一半大[/]', 535, 42)
        say(cv, t, 9.0, 17.2, '朝[k]右下[/]、朝[h]顶上[/]也一样', 610, 42)
        say(cv, t, 12.5, 17.2, '跳一步之后，只可能落在[h]这三块[/]里', 700, 38)
        say(cv, t, 15.6, 17.2, '中间这块，没人跳得进去', 780, 42, color=CORAL)
        # part 2 (camera pulled back)
        say(cv, t, 17.6, 99, '想跳进洞里？', 330, 50, sans=False)
        say(cv, t, 18.8, 99, '起跳点只能在[h]三角形外面[/]', 420, 42)
        say(cv, t, 22.0, 99, '可点一旦进了三角形，', 540, 42)
        say(cv, t, 23.2, 99, '就再也[h]出不去[/]了', 610, 42)
        say(cv, t, 24.6, 99, '所以这个洞[r]永远空着[/]', 720, 46)


# 6 ---- holes in holes (deterministic subdivision)
SUB_T = [0.9, 2.4, 3.9, 5.4, 6.9, 8.2]


def tris_level(L):
    out = [(tuple(TRI), [])]
    for _ in range(L):
        nxt = []
        for pts, w in out:
            for i in range(3):
                nxt.append((shrink(pts, pts[i], 1.0), w + [i]))
        out = nxt
    return out


_LV = {}


def level_tris(L):
    if L not in _LV:
        _LV[L] = tris_level(L)
    return _LV[L]


class Nest(Section):
    name, dur = 'nest', 13.4
    cues = [(tt, 'pop', 0.25 + 0.03 * i, 0.0) for i, tt in enumerate(SUB_T)] + [(9.0, 'chime', 0.2, 0.0),
                                                                              (10.8, 'sparkle', 0.15, 0.0)]

    def draw(self, cv, t):
        background(cv)
        cloud(cv, REV_N, alpha=lerp(0.22, 1.0, ss(10.8, 12.8, t)), style_n=REV_N)
        beacons(cv, 1.0)
        L = sum(1 for tt in SUB_T if t >= tt)
        k = 1.0
        if L > 0:
            k = ease_io((t - SUB_T[L - 1]) / 0.7)
        sa = 1 - ss(10.8, 12.4, t)
        if sa > 0:
            if L == 0:
                tri_fill(cv, TRI, CREAM, a=0.28 * sa * ss(0.0, 0.5, t), line=0.6 * sa)
            else:
                parents = level_tris(L - 1)
                lw = max(0.8, 2.5 - 0.3 * L)
                for pts, w in parents:
                    for i in range(3):
                        child = shrink(pts, pts[i], k)
                        top = (w + [i])[0]
                        col = VC[top]
                        if len(w) >= 1:
                            col = mix(VC[w[0]], VC[(w + [i])[1]], 0.3)
                        tri_fill(cv, child, col, a=0.34 * sa, line=0.75 * sa, lw=lw, glow=0.0)
        add_text(cv, f'{3 ** L:,} 块', TX, 860, size=46, anim=None, color=DIMC, sans=True,
                 alpha=ss(0.9, 1.3, t) * (1 - ss(10.5, 11.0, t)))
        say(cv, t, 0.2, 99, '同样的“缩印”，再做一遍', 240, 44)
        say(cv, t, 3.0, 99, '每一块里，又是三块', 320, 44)
        say(cv, t, 5.6, 99, '洞套洞，[h]无穷无尽[/]', 400, 48)
        stamp(cv, t, 8.4, 99, '谢尔宾斯基三角形', TX, 530, 66, color=GOLD, glow=0.35)
        say(cv, t, 9.2, 99, 'Sierpiński triangle · 1915', 600, 32, color=DIMC)
        say(cv, t, 10.8, 99, '混沌游戏，就是在[h]随机地描[/]它', 720, 42)


# 7 ---- infinite zoom
ZT = (0.4, 12.4)
ZB = (12.6, 14.4)
ZMAX = 9.0
XSTAR = tuple((4 * V[2] + 2 * V[0] + V[1]) / 7)           # fixed point of the C-A-B cycle
SMAX = 760.0
MMAX = 90000
_ZB = 1200                                                 # cloud offset (skip the transient)


def ramp(u, r):
    """0..1 with constant speed in the middle and smooth ramps of length r at both ends"""
    u = clamp01(u)
    v = 1.0 / (1 - r)
    if u < r:
        return 0.5 * v * u * u / r
    if u > 1 - r:
        return 1 - 0.5 * v * (1 - u) ** 2 / r
    return 0.5 * v * r + v * (u - r)


def zoom_state(t):
    if t < ZB[0]:
        lz = ZMAX * ramp((t - ZT[0]) / (ZT[1] - ZT[0]), 0.12)
        s = ease_io(clamp01((t - ZT[0]) / 3.0))
    else:
        e = ease_io((t - ZB[0]) / (ZB[1] - ZB[0]))
        lz = ZMAX * (1 - e)
        s = 1 - e
    return 2 ** lz, lz, lerp2(XSTAR, (W / 2, H / 2), s)


def leaves(z, S):
    out = []
    stack = [((0.0, 0.0), 1.0, ())]
    while stack:
        o, s, w = stack.pop()
        pts = [(o[0] + s * v[0], o[1] + s * v[1]) for v in V]
        sp = [(S[0] + z * (p[0] - XSTAR[0]), S[1] + z * (p[1] - XSTAR[1])) for p in pts]
        xs, ys = [p[0] for p in sp], [p[1] for p in sp]
        if max(xs) < -10 or min(xs) > W + 10 or max(ys) < -10 or min(ys) > H + 10:
            continue
        side = sim.SIDE * s * z
        if side <= SMAX or len(w) >= 22:
            out.append((o, s, w, side))
        else:
            for i in range(3):
                stack.append(((o[0] + s * V[i][0] / 2, o[1] + s * V[i][1] / 2), s / 2, w + (i,)))
    return out


_AD = np.stack([A1, A2, A3, A4], 1)


def zoom_cloud(cv, z, lz, S, alpha=1.0):
    sig, flux, gl = cloud_style(REV_N)
    flux *= (REV_N * (SMAX / sim.SIDE) ** 1.585) / MMAX
    sig *= 1.15
    img = np.zeros((H, W, 3), np.float32)
    jA = math.floor(lz + 1e-9)
    fr = lz - jA
    for (o, s, w, side) in leaves(z, S):
        M = int(MMAX * (side / SMAX) ** 1.585)
        if M < 50:
            continue
        p = POS[_ZB:_ZB + M]
        xs = S[0] + z * (o[0] + s * p[:, 0] - XSTAR[0])
        ys = S[1] + z * (o[1] + s * p[:, 1] - XSTAR[1])
        ad = _AD[_ZB:_ZB + M]
        k = len(w)

        def digit(j):
            if j < k:
                return np.full(M, w[j], int)
            return ad[:, min(3, j - k)]

        def colj(j):
            return 0.72 * COL[digit(j)] + 0.28 * COL[digit(j + 1)]

        rgb = colj(jA) * (1 - fr) + colj(jA + 1) * fr
        splat_rgb(img, xs, ys, rgb.astype(np.float32), flux)
    paint_cloud(cv, img, sig, alpha, gl)


class Zoom(Section):
    name, dur = 'zoom', 15.0
    xin = 0.0
    cues = [(0.0, 'impact', 0.45, 0.0), (0.0, 'hit_soft', 0.4, 0.0), (0.3, 'riser', 0.12, 0.0), (12.5, 'whoosh', 0.4, 0.0),
            (12.6, 'rewind', 0.25, 0.0)]

    def draw(self, cv, t):
        background(cv)
        z, lz, S = zoom_state(t)
        zoom_cloud(cv, z, lz, S)
        lg = cairo.LinearGradient(0, H - 300, 0, H)
        lg.add_color_stop_rgba(0, 0, 0, 0, 0)
        lg.add_color_stop_rgba(0.55, 0.01, 0.01, 0.03, 0.72)
        lg.add_color_stop_rgba(1, 0.01, 0.01, 0.03, 0.85)
        cv.c.rectangle(0, H - 300, W, 300)
        cv.c.set_source(lg)
        cv.c.fill()
        rg = cairo.RadialGradient(W - 170, 130, 10, W - 170, 130, 190)
        rg.add_color_stop_rgba(0, 0.01, 0.01, 0.03, 0.75)
        rg.add_color_stop_rgba(1, 0.01, 0.01, 0.03, 0)
        cv.c.rectangle(W - 400, 0, 400, 330)
        cv.c.set_source(rg)
        cv.c.fill()
        cam = Cam(z, XSTAR, S)
        if z < 30:
            beacons(cv, 1.0 - ss(1, 8, z), cam=cam)
        # zoom badge
        ab = win(t, 0.8, 12.6, 0.4, 0.3)
        add_text(cv, f'×{z:.1f}' if z < 10 else f'×{z:,.0f}', W - 170, 110, size=60, anim=None, alpha=ab, glow=0.2)
        add_text(cv, '放大倍数', W - 170, 170, size=30, anim=None, alpha=ab, color=DIMC, sans=True)
        Y = H - 120
        say(cv, t, 1.8, 5.1, '放大 2 倍，看到 [h]3 个[/]自己', Y, 50, x=W / 2)
        say(cv, t, 5.3, 8.4, '长度 ×2，份数 ×3', Y - 30, 46, x=W / 2)
        a = win(t, 6.0, 8.4, 0.4, 0.4)
        if a > 0:
            add_math(cv, r'd=\log_2 3\approx 1.585', W / 2 - 40, Y + 40, size=52, color=GOLD, alpha=a, glow=0.25)
            add_text(cv, '维', W / 2 + 190, Y + 40, size=46, alpha=a, anim=None, sans=True, color=GOLD)
        say(cv, t, 8.7, 10.6, '比线多，比面少：[h]分形[/]', Y, 50, x=W / 2)
        say(cv, t, 10.8, 12.6, '放大 512 倍，还是它', Y, 50, x=W / 2)


# 8 ---- forgetting the start + addresses
FR = [1, 2, 0, 0, 1, 2, 0, 1, 0, 2]                         # rolls; last = C, then A, then B
FD = [2 * r + 1 + (i % 2) for i, r in enumerate(FR)]
QA = np.array([330.0, 300.0])
QB = np.array([1190.0, 360.0])
F_T0, F_DT = 2.6, 0.95
TRA = sim.chaos(QA, V, np.array(FR), 0.5)
TRB = sim.chaos(QB, V, np.array(FR), 0.5)


def forget_step(t):
    """completed steps, hop progress"""
    if t < F_T0:
        return 0, 0.0
    j = int((t - F_T0) / F_DT)
    if j >= len(FR):
        return len(FR), 0.0
    return j, clamp01((t - F_T0 - j * F_DT) / 0.45)


class Forget(Section):
    name, dur = 'forget', 19.6
    cues = [(0.2, 'whoosh_in', 0.25, 0.0), (12.4, 'whoosh', 0.2, 0.0), (13.8, 'pop', 0.3, 0.0),
            (15.0, 'pop', 0.33, 0.0), (16.2, 'pop', 0.36, 0.0), (17.6, 'chime', 0.18, 0.0)]

    def draw(self, cv, t):
        background(cv)
        cloud(cv, REV_N, alpha=0.20, style_n=REV_N)
        j, hp = forget_step(t)
        hv = [0.0, 0.0, 0.0]
        a_two = 1 - ss(12.2, 12.8, t)
        for tr, col in ((TRA, CORAL), (TRB, CYAN)):
            ar = ss(0.6, 1.2, t)
            # trail dots
            for i in range(1, j + 1):
                p = tuple(tr[i])
                cv.c.new_path()
                cv.c.arc(p[0], p[1], 4.5, 0, TAU)
                cv.c.set_source_rgba(*col, 0.85 * a_two)
                cv.c.fill()
            for i in range(0, j):
                cv.c.new_path()
                cv.c.move_to(*tr[i])
                cv.c.line_to(*tr[i + 1])
                cv.c.set_line_width(1.6)
                cv.c.set_source_rgba(*col, 0.35 * a_two)
                cv.c.stroke()
            if j < len(FR) and t >= F_T0:
                p = lerp2(tuple(tr[j]), tuple(tr[j + 1]), ease_io(hp))
            else:
                p = tuple(tr[j])
            hopper(cv, p, ar, 7, col=mix(col, (1, 1, 1), 0.35))
        if t < F_T0:
            for q, col in ((QA, CORAL), (QB, CYAN)):
                add_text(cv, '起点', q[0], q[1] - 40, size=32, sans=True, color=col, alpha=win(t, 0.8, F_T0 + 0.5), t=t - 0.8)
        if 0 < j <= len(FR) and t < F_T0 + len(FR) * F_DT + 0.5:
            hv[FR[min(j, len(FR)) - 1]] = math.exp(-(t - F_T0 - (j - 1) * F_DT) * 2.5) if j <= len(FR) else 0
        # connector + distance
        if j < len(FR):
            pa = lerp2(tuple(TRA[j]), tuple(TRA[j + 1]), ease_io(hp)) if t >= F_T0 else tuple(QA)
            pb = lerp2(tuple(TRB[j]), tuple(TRB[j + 1]), ease_io(hp)) if t >= F_T0 else tuple(QB)
        else:
            pa, pb = tuple(TRA[-1]), tuple(TRB[-1])
        dist = math.dist(pa, pb)
        dashed_line(cv, pa, pb, CREAM, alpha=0.55 * ss(1.0, 1.6, t) * a_two, width=2, glow=0.2)
        beacons(cv, 1.0, hv)
        # address highlight
        if t > 12.6:
            fin = tuple(TRA[-1])
            pts = TRI
            for lvl, tt in enumerate((13.8, 15.0, 16.2)):
                d = FR[-1 - lvl]
                pts = shrink(pts, pts[d], 1.0)
                a = ss(tt, tt + 0.5, t)
                if a > 0:
                    tri_fill(cv, pts, VC[d], a=0.14 * a, line=0.95 * a, lw=3.2 - 0.6 * lvl, glow=0.4)
            hopper(cv, fin, 1.0, 6, col=CREAM)
            ring(cv, fin, ((t - 12.6) % 1.4) / 1.0, CREAM, 0.8)
        # column
        f1 = (12.2, 12.6)
        say(cv, t, 0.2, f1[0], '可起点是乱选的呀？', 220, 50, sans=False)
        say(cv, t, 1.2, f1[0], '两个起点，掷[h]同一串[/]骰子', 300, 42)
        if F_T0 - 1.0 <= t < 12.2:
            jj = min(j, len(FR) - 1) if t >= F_T0 else 0
            rolling_die(cv, TX, 430, 100, t, F_T0 - 0.9 + jj * F_DT - (0 if jj == 0 else 0.0) - 0.0,
                        F_T0 - 0.2 + jj * F_DT, FD[jj], a=win(t, F_T0 - 1.0, 12.2, 0.3, 0.4), seed=40 + jj)
        say(cv, t, 4.4, f1[0], '每跳一步，距离[h]减半[/]', 560, 44)
        a = win(t, 1.6, f1[0], 0.3, 0.4)
        if a > 0:
            add_text(cv, f'两点相距  {dist:,.1f} 像素' if dist < 10 else f'两点相距  {dist:,.0f} 像素', TX, 640,
                     size=40, anim=None, alpha=a, color=CREAM, sans=True)
        say(cv, t, 9.6, f1[0], '10 步后：[h]不到 1 像素[/]', 730, 44)
        say(cv, t, 10.8, f1[0], '起点，被[h]彻底忘掉[/]了', 810, 46)
        say(cv, t, 12.8, 99, '点在哪，只看[h]最近几次[/]骰子', 240, 42)
        say(cv, t, 13.8, 99, f'最后一次 → 哪个大角', 340, 40, color=VC[FR[-1]])
        say(cv, t, 15.0, 99, f'前一次 → 角里的哪个小角', 410, 40, color=VC[FR[-2]])
        say(cv, t, 16.2, 99, f'再前一次 → 更小的角……', 480, 40, color=VC[FR[-3]])
        say(cv, t, 17.6, 99, '骰子乱掷，就把[h]每个地址[/]', 600, 42)
        say(cv, t, 18.2, 99, '都走了一遍', 665, 42)


# 9a ---- square
SQ_V, SQ_P, SQ_R = sim.square_game()
SQ_COL = np.array([CORAL, CYAN, GOLD, VIOLET], np.float32)[SQ_R]


class Square(Section):
    name, dur = 'square', 9.0
    xin = 0.6
    cues = [(0.2, 'whoosh_in', 0.3, 0.0), (1.4, 'tick', 0.4, 0.0), (2.2, 'tick', 0.4, 0.0), (3.0, 'tick', 0.45, 0.0),
            (3.3, 'riser_short', 0.2, 0.0), (6.6, 'deny', 0.3, 0.0), (7.2, 'pop', 0.3, 0.0)]

    def draw(self, cv, t):
        background(cv)
        n = 0 if t < 3.3 else 20 * (SQ_P.shape[0] / 20) ** clamp01((t - 3.3) / 3.0)
        generic_cloud(cv, SQ_P, SQ_COL, n, n_style=max(10, n))
        sq = [tuple(v) for v in SQ_V]
        c = cv.c
        polyline(c, sq, close=True)
        c.set_line_width(2)
        c.set_source_rgba(*CREAM, 0.35)
        c.stroke()
        for i, v in enumerate(sq):
            beacon(cv, v, [CORAL, CYAN, GOLD, VIOLET][i], 1.0)
        if n > 2:
            hopper(cv, tuple(SQ_P[int(n) - 1]), 0.8 * (1 - ss(6.0, 6.6, t)), 5)
        a = ss(7.0, 7.6, t)
        if a > 0:
            cx, cy = SQ_V.mean(0)
            for i, v in enumerate(sq):
                q = [(v[0] + (p[0] - v[0]) * 0.5, v[1] + (p[1] - v[1]) * 0.5) for p in sq]
                tri = q
                polyline(c, tri, close=True)
                c.set_line_width(3)
                c.set_source_rgba(*[CORAL, CYAN, GOLD, VIOLET][i], 0.9 * a)
                c.stroke()
        stamp(cv, t, 0.2, 99, '[h]再猜一次[/]：换成正方形，四个角呢？', W / 2, 120, 56, glow=0.2)
        say(cv, t, 6.6, 99, '……什么图案都没有！', 195, 44, x=W / 2)
        say(cv, t, 7.4, 99, '四块“缩印”正好铺满，一条缝都不留', H - 50, 40, x=W / 2)


# 9b ---- gallery: carpet + pentagon
CA_V, CA_P, CA_R = sim.carpet_game()
PE_V, PE_P, PE_R = sim.penta_game()
_c8 = [CORAL, GOLD, CYAN, VIOLET, CORAL, GOLD, CYAN, VIOLET]
CA_COL = np.array(_c8, np.float32)[CA_R] * 0.75 + np.array(_c8, np.float32)[np.roll(CA_R, 1)] * 0.25
_c5 = [GOLD, CORAL, VIOLET, CYAN, GREEN]
PE_COL = np.array(_c5, np.float32)[PE_R] * 0.75 + np.array(_c5, np.float32)[np.roll(PE_R, 1)] * 0.25


class Gallery(Section):
    name, dur = 'gallery', 9.0
    xin = 0.5
    cues = [(0.3, 'riser', 0.15, 0.0), (6.8, 'chime', 0.18, 0.0)]

    def draw(self, cv, t):
        background(cv)
        u = clamp01((t - 0.4) / 5.5)
        n = 20 * (120000 / 20) ** (u ** 1.1)
        generic_cloud(cv, CA_P, CA_COL, n, n_style=max(10, n * 0.6))
        generic_cloud(cv, PE_P, PE_COL, n, n_style=max(10, n * 0.8))
        for i, v in enumerate(CA_V):
            beacon(cv, tuple(v), _c8[i], 0.9, r=6)
        for i, v in enumerate(PE_V):
            beacon(cv, tuple(v), _c5[i], 0.9, r=6)
        stamp(cv, t, 0.1, 99, '换一条规则，就换一幅画', W / 2, 110, 56, glow=0.2)
        say(cv, t, 1.0, 99, '8 个点 · 每次走 [h]2/3[/]', H - 70, 38, x=500)
        say(cv, t, 1.4, 99, '5 个点 · 每次走 [h]0.618[/]', H - 70, 38, x=1420)


# 9c ---- fern
FE_P, FE_H, FE_R = sim.fern_game()
_fh = np.clip(FE_H / 10.0, 0, 1)[:, None]
FE_COL = (np.array([0.20, 0.75, 0.45], np.float32) * (1 - _fh) + np.array([0.75, 1.0, 0.45], np.float32) * _fh)
FE_COL = (FE_COL * np.where(FE_R[:, None] >= 2, 1.15, 1.0)).astype(np.float32)


class Fern(Section):
    name, dur = 'fern', 11.0
    xin = 0.6
    cues = [(0.3, 'riser', 0.15, 0.0), (8.2, 'chime', 0.2, 0.0)]

    def draw(self, cv, t):
        background(cv)
        u = clamp01((t - 0.3) / 7.5)
        n = 20 * (FE_P.shape[0] / 20) ** (u ** 1.1)
        generic_cloud(cv, FE_P, FE_COL, n, n_style=max(10, n * 0.7))
        if n < FE_P.shape[0] - 1:
            hopper(cv, tuple(FE_P[int(n)]), 0.8, 4.5, col=(0.85, 1.0, 0.8))
        say(cv, t, 0.6, 99, '4 条“缩印”规则', 380, 48, x=380)
        say(cv, t, 1.4, 99, '+ 掷骰子', 460, 48, x=380)
        stamp(cv, t, 8.0, 99, '= [g]一片蕨叶[/]', 380, 580, 76, glow=0.3)
        say(cv, t, 3.0, 99, '每一片小叶', 420, 44, x=1540)
        say(cv, t, 3.6, 99, '都是整片叶子的[g]缩小版[/]', 490, 44, x=1540)
        say(cv, t, 6.0, 99, '大自然也爱“自己套自己”', 620, 40, x=1540, color=DIMC)


# 10 ---- outro
O_HIT = 2.9


class Outro(Section):
    name, dur = 'outro', 16.0
    xin = 0.8
    cues = [(O_HIT, 'impact', 0.5, 0.0), (O_HIT, 'hit_soft', 0.6, 0.0), (O_HIT + 0.05, 'sparkle', 0.2, 0.0),
            (3.6, 'whoosh', 0.2, 0.3)]

    def draw(self, cv, t):
        background(cv)
        if t < O_HIT:
            n = 1 + 18 * clamp01(t / O_HIT)
            cloud(cv, n, style_n=max(10, n))
            hopper(cv, tuple(POS[int(n)]), 0.9, 6)
            beacons(cv, 0.7)
        else:
            k = t - O_HIT
            # radial reveal from the top vertex
            cloud(cv, REV_N, style_n=REV_N, alpha=1.0)
            beacons(cv, 1.0, [math.exp(-k * 2)] * 3)
            rad = 1400 * ease_out(k / 1.2)
            if rad < 1390:
                c = cv.c
                c.save()
                c.new_path()
                c.rectangle(0, 0, W, H)
                c.arc_negative(VCC[0], VCC[1], max(1, rad), TAU, 0)
                c.set_fill_rule(cairo.FILL_RULE_EVEN_ODD)
                c.clip()
                background(cv)
                c.restore()
                c.new_path()
                c.arc(VCC[0], VCC[1], max(1, rad), 0, TAU)
                c.set_line_width(3)
                c.set_source_rgba(*GOLD, 0.5 * (1 - k / 1.2))
                c.stroke()
            cv.flash = 0.18 * math.exp(-k * 4)
            stamp(cv, t, O_HIT + 0.3, 99, '随便乱点', TX, 300, 76, glow=0.15)
            stamp(cv, t, O_HIT + 0.9, 99, '其实[h]一点都不乱[/]', TX, 410, 76, glow=0.3)
            say(cv, t, O_HIT + 2.6, 99, '形状早就藏在规则里，', 560, 44)
            say(cv, t, O_HIT + 3.4, 99, '随机只负责把它[h]描出来[/]', 630, 44)
            say(cv, t, O_HIT + 5.6, 99, '混沌游戏 · 谢尔宾斯基三角形', 760, 36, color=DIMC)
        cv.fade = 1 - ss(self.dur - 1.6, self.dur - 0.05, t)


SECTIONS = [Hook(), Rules(), Quiz(), Reveal(), Why(), Nest(), Zoom(), Forget(), Square(), Gallery(), Fern(), Outro()]
STARTS = list(np.cumsum([0] + [s.dur for s in SECTIONS])[:-1])
TOTAL = float(sum(s.dur for s in SECTIONS))


def locate(t):
    i = max(0, bisect.bisect_right(STARTS, t) - 1)
    return i, t - STARTS[i]


def all_cues():
    return [(t0 + tl, n, g, p) for s, t0 in zip(SECTIONS, STARTS) for (tl, n, g, p) in s.cues]


def _one(sec, tl, idx):
    cv = Canvas()
    cv.grain = 0.45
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
