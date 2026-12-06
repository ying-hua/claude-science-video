"""《二战盟军怎样用坦克序列号，算出德国造了多少坦克》 German tank problem.  Contract: TOTAL, render_frame(t, idx)."""
import math, bisect, os
import numpy as np
import cairo
import vk_core
from vk_core import *
from world import *

# a sans pairing for this film; where these Windows fonts are missing the kit's default fonts are used instead
_FONTS = dict(cjk='C:/Windows/Fonts/NotoSansSC-VF.ttf', cjk_sans='C:/Windows/Fonts/NotoSansSC-VF.ttf',
              lat='C:/Windows/Fonts/bahnschrift.ttf', lat2='C:/Windows/Fonts/bahnschrift.ttf')
if all(os.path.exists(p) for p in _FONTS.values()):
    set_fonts(**_FONTS)
KEY = GOLD
set_tags({'k': GOLD, 'r': RED, 'c': CYAN, 'd': DIMC, 'w': CREAM})
CAPY = H - 96


def cap(cv, t, t0, t1, text, y=CAPY, size=50, first=False, **kw):
    a = win(t, t0, t1, 0.0 if first else 0.2, 0.3)
    if a > 0:
        add_text(cv, text, W / 2, y, size=size, alpha=a, t=(9.0 if first else t - t0), **kw)


def stamp(cv, t, t0, t1, text, x, y, size, **kw):
    if t0 <= t <= t1:
        k = ease_out((t - t0) / 0.28)
        a0 = kw.pop('a0', 0.0)
        fo = kw.pop('fo', 0.4)
        add_text(cv, text, x, y, size=size, alpha=min(1, a0 + (t - t0) / 0.12) * win(t, t0, t1, 0, fo), anim=None,
                 scale=1 + 0.35 * (1 - k), **kw)


def caps(cv, t, lst, **kw):
    for i, (t0, t1, s) in enumerate(lst):
        cap(cv, t, t0, t1, s, first=(i == 0 and t0 <= 0 and kw.get('first0', False)),
            **{k: v for k, v in kw.items() if k != 'first0'})


class Section:
    name, dur, cues, events, xin = '', 1.0, [], [], 0.0

    def draw(self, cv, t):
        pass


def _A():
    import vk_audio
    return vk_audio


def chime_f():
    A = _A()
    return A.chime(notes=(A.mtof(77), A.mtof(84), A.mtof(89)), gap=0.08, d=1.6)


def bell_f():
    A = _A()
    return A.bell_hit(f=A.mtof(65), d=2.6)


def rumble(d=4.0):
    def f():
        A = _A()
        x = A.filt(A.noise(d), 'low', 160) * 2.5 + A.filt(A.noise(d), 'band', [60, 420]) * 0.6
        x = x * (0.8 + 0.2 * np.sin(2 * np.pi * 9 * A.tt(d)))
        return A.norm(A.fade_io(x, 0.6, 1.0), 0.6)
    return f


def soft_spark():
    return _A().sparkle(d=1.4, n=16, lo=1200, hi=2600)


ARMY = None


def army_pts():
    global ARMY
    if ARMY is None:
        ARMY = army(n=1400)
        rng = np.random.default_rng(11)
        real = np.zeros(len(ARMY), bool)
        real[rng.choice(len(ARMY), 246, replace=False)] = True
        ARMY = (ARMY, real)
    return ARMY


def draw_army(cv, t, hz, zoom, ghost_a, real_k, ghost_fade=None, real_only=False, ember=True):
    """ghost_a: alpha of red ghost tanks; real_k: 0 red -> 1 gold-rimmed real tanks.
    ghost_fade(u) -> alpha multiplier per ghost (dissolve)."""
    pts, real = army_pts()
    c, g = cv.c, cv.g
    for (X, z, u), r in zip(pts, real):
        x, y, s = proj(X, z, hz, zoom)
        if x < -s or x > W + s:
            continue
        if r:
            col = mix((0.62, 0.12, 0.09), (0.30, 0.20, 0.10), real_k)
            draw_tank(c, x, y, s, col, 1.0, face=1)
            if real_k > 0 and s > 4:
                draw_tank(g, x, y, s, (0.55, 0.36, 0.12), 0.35 * real_k, face=1, simple=True)
            if real_k > 0 and s > 6:
                tank_rim(g, x, y, s, GOLD, 0.75 * real_k * min(1, s / 40), lw=max(1.0, s * 0.02))
                tank_rim(c, x, y, s, GOLD, 0.6 * real_k, lw=max(0.8, s * 0.012))
        elif not real_only:
            a = ghost_a * (ghost_fade(u) if ghost_fade else 1.0)
            if a > 0.01:
                yy = y - (1 - a) * s * 0.4 * (ghost_fade is not None)
                draw_tank(c, x, yy, s, (0.50, 0.09, 0.07), 0.9 * a)
                if s > 12:
                    tank_rim(c, x, yy, s, (1.0, 0.42, 0.32), 0.7 * a, lw=max(1.0, s * 0.012))
                if s > 25:
                    tank_rim(g, x, y, s, RED, 0.35 * a, lw=max(1, s * 0.015))
            if ember and ghost_fade and 0.02 < a < 0.98 and s > 10:
                e = 1 - a
                g.arc(x, y - s * 0.3 - e * s * 0.9, max(1.2, s * 0.02), 0, TAU)
                g.set_source_rgba(1.0, 0.45, 0.2, 0.8 * a)
                g.fill()


# ====================================================================== 1. HOOK
class Hook(Section):
    name, dur = 'hook', 10.5
    cues = [(0.0, 'boom', 0.8, 0.0), (0.0, rumble(3.0), 0.5, 0.0), (1.55, soft_spark, 0.35, 0.0),
            (1.8, 'stamp', 0.8, -0.2), (3.6, 'stamp', 0.8, 0.2), (3.62, chime_f, 0.3, 0.0),
            (6.0, 'whoosh_in', 0.5, 0.0), (6.1, 'hit_soft', 0.9, 0.0)]
    HZ = 0.47

    def draw(self, cv, t):
        zoom = 1.0 + 0.012 * t
        paint_img(cv.c, field_bg(self.HZ, 0.66, 1))
        smoke(cv, t, W * 0.18, H * 0.47, 1.4, seed=1, alpha=0.25)
        smoke(cv, t, W * 0.86, H * 0.49, 1.0, seed=2, alpha=0.2)
        fire(cv, t, W * 0.18, H * 0.47, 1.2)

        def fade(u):
            td = 1.45 + 0.8 * u
            return 1 - ss(td, td + 0.35, t)
        rk = ss(1.5, 2.4, t)
        draw_army(cv, t, self.HZ, zoom, 1.0, rk, ghost_fade=fade)
        dust_motes(cv, t, n=60, col=(1.0, 0.6, 0.3), alpha=0.45)
        letterbox(cv, 0.75, 0.75)
        a1 = win(t, -1, 6.0, 0, 0.4)
        add_text(cv, '情报估计：每月 [r]1400[/] 辆', W / 2, 105, 66, alpha=a1 * (1 - 0.45 * ss(1.8, 2.3, t)), anim=None,
                 glow=0.12)
        if 1.8 <= t:
            stamp(cv, t, 1.8, 6.0, '统计估算：每月 [k]246[/] 辆', W / 2, 200, 66, glow=0.2)
        if 3.6 <= t:
            stamp(cv, t, 3.6, 6.0, '战后德国档案：每月 [w]245[/] 辆', W / 2, 292, 54, glow=0.1)
        stamp(cv, t, 6.0, 11.0, '德国坦克问题', W / 2, H * 0.30, 128, glow=0.3, color=GOLD, fo=0.5)
        stamp(cv, t, 6.4, 11.0, 'THE GERMAN TANK PROBLEM', W / 2, H * 0.30 + 100, 34, color=DIMC, fo=0.5)
        cap(cv, t, 0, 5.8, '只看了几辆坦克上的编号，凭什么算得这么准？', size=56, first=True, color=CREAM, glow=0.1)
        cap(cv, t, 6.0, 10.5, '这就是二战里著名的统计谜题：德国坦克问题')
        cv.flash = 0.18 * math.exp(-t * 5) + 0.12 * math.exp(-max(0, t - 1.8) * 9) * (t >= 1.8)


# ====================================================================== 2. INTEL DESK
CARDS = [('间谍报告', 420), ('航拍照片', 960), ('俘虏口供', 1500)]


def card_icon(cv, i, x, y, a):
    c = cv.c
    if i == 0:      # spy silhouette: hat + coat
        c.set_source_rgba(*INKD, 0.9 * a)
        c.save()
        c.translate(x, y + 10)
        c.scale(1.0, 0.25)
        c.arc(0, -300, 70, 0, TAU)
        c.restore()
        c.fill()
        c.move_to(x - 42, y - 65)
        c.curve_to(x - 40, y - 115, x + 40, y - 115, x + 42, y - 65)
        c.close_path()
        c.fill()
        c.arc(x, y - 40, 30, 0, TAU)
        c.fill()
        c.move_to(x - 80, y + 70)
        c.curve_to(x - 70, y - 5, x + 70, y - 5, x + 80, y + 70)
        c.close_path()
        c.fill()
    elif i == 1:    # aerial photo
        c.set_source_rgba(0.38, 0.40, 0.36, a)
        c.rectangle(x - 130, y - 85, 260, 170)
        c.fill()
        c.set_source_rgba(0.55, 0.55, 0.5, 0.6 * a)
        c.set_line_width(7)
        c.move_to(x - 130, y + 40)
        c.curve_to(x - 40, y + 10, x + 30, y + 60, x + 130, y - 20)
        c.stroke()
        for j in range(9):
            px = x - 110 + hrand(j, 1) * 220
            py = y - 70 + hrand(j, 2) * 140
            c.save()
            c.translate(px, py)
            c.rotate(hrand(j, 3) * 3)
            c.set_source_rgba(0.12, 0.12, 0.11, 0.9 * a)
            c.rectangle(-9, -5, 18, 10)
            c.fill()
            c.restore()
        c.set_source_rgba(1, 1, 1, 0.12 * a)
        c.rectangle(x - 130, y - 85, 260, 170)
        c.set_line_width(2)
        c.stroke()
    else:           # typed transcript
        for j in range(7):
            w = 220 - 60 * hrand(j, 9)
            c.set_source_rgba(*INKD, 0.75 * a)
            c.rectangle(x - 120, y - 80 + j * 24, w, 7)
            c.fill()
        c.set_source_rgba(*RED, 0.8 * a)
        c.set_line_width(3)
        c.move_to(x - 120, y + 2)
        c.line_to(x + 60, y - 2)
        c.stroke()


class Desk(Section):
    name, dur = 'desk', 16.0
    cues = [(0.0, 'whoosh', 0.35, 0.0), (5.2, 'cloth', 0.7, -0.5), (6.1, 'cloth', 0.7, 0.0), (7.0, 'cloth', 0.7, 0.5),
            (10.5, 'stamp', 1.0, 0.0), (10.5, 'thud', 0.6, 0.0), (13.4, 'click', 0.6, 0.4), (13.6, chime_f, 0.3, 0.4)]

    def draw(self, cv, t):
        c = cv.c
        zoom = 1.04 - 0.03 * ease_io(t / 16)
        cv.set_cam(zoom, W / 2, H / 2)
        paint_img(c, desk_bg())
        # date card / title paper
        paper(cv, 960, 140, 560, 120, 0.0, a=win(t, 0.2, 6.0, 0.5, 0.5))
        for i, (lab, x) in enumerate(CARDS):
            t0 = 5.2 + 0.9 * i
            k = ease_out((t - t0) / 0.7)
            if k <= 0:
                continue
            gather = ease_io((t - 9.8) / 0.7)
            cx = lerp(x, 960 + (i - 1) * 40, gather)
            cy = lerp(H + 300, 470, k) + gather * (i - 1) * 10
            rot = (i - 1) * 0.05 * (1 - gather) + (i - 1) * 0.08 * gather
            paper(cv, cx, cy, 400, 330, rot)
            card_icon(cv, i, cx, cy - 20, 1.0 - 0.7 * gather)
            if gather < 0.95:
                add_text(cv, lab, cx, cy + 125, 38, color=INKD, shadow=0, alpha=k * (1 - gather), anim=None)
        if t >= 10.5:      # red stamp
            k = ease_out((t - 10.5) / 0.22)
            s = 1 + 0.4 * (1 - k)
            a = min(1, (t - 10.5) / 0.08)
            c.save()
            c.translate(960, 480)
            c.rotate(-0.06)
            c.scale(s, s)
            c.set_source_rgba(0.78, 0.12, 0.10, 0.85 * a)
            c.set_line_width(9)
            rrect(c, -390, -95, 780, 190, 14)
            c.stroke()
            c.restore()
            add_text(cv, '每月 1400 辆', 960, 480, int(118), color=(0.82, 0.13, 0.10), alpha=0.95 * a, anim=None,
                     scale=s, shadow=0)
        # steel plate glint (foreshadow)
        if t > 12.8:
            k = ease_out((t - 12.8) / 0.8)
            steel_plate(cv, lerp(W + 250, 1580, k), 800, 300, 110, 'Nr. 0060', a=1.0,
                        glint=(t - 13.4) / 0.9)
        cv.reset_cam()
        add_text(cv, '1943', 960, 140, 74, color=INKD, shadow=0, alpha=win(t, 0.3, 6.0, 0.5, 0.5), anim=None)
        cap(cv, t, 0.2, 5.0, '1943年，盟军最想知道一件事：德国一个月到底能造多少辆坦克？')
        cap(cv, t, 5.0, 10.4, '间谍、航拍、审问俘虏……情报部门汇总出一个吓人的数字')
        cap(cv, t, 10.5, 16.0, '每月1400辆。可有几位统计学家，盯上了一样不起眼的东西')


# ====================================================================== 3. SERIAL NUMBERS
CALLOUTS = [('发动机', 'Nr. 8813', (-0.38, -0.25), (300, 230)), ('底盘', 'Nr. 0212', (-0.05, -0.22), (760, 150)),
            ('变速箱', 'Nr. 4127', (0.42, -0.21), (1250, 150)), ('负重轮', 'Nr. 1735', (0.165, -0.085), (1660, 300))]
PROC_V, PROC_SP, GATE = 280.0, 175.0, 250.0
HITS = [(12.6, 7), (14.0, 12), (15.4, 15), (16.8, 20)]


class Serials(Section):
    name, dur = 'serials', 18.5
    cues = ([(0.0, 'whoosh_in', 0.5, 0.0)] + [(1.0 + 0.9 * i, 'pop', 0.6, -0.6 + 0.4 * i) for i in range(4)] +
            [(6.0, 'whoosh', 0.4, 0.0), (6.2, rumble(12.0), 0.55, 0.0)] +
            [(th, 'impact', 0.5, 0.0) for th, _ in HITS] + [(th + 0.7, 'pop', 0.5, 0.6) for th, _ in HITS])

    def draw(self, cv, t):
        c = cv.c
        if t < 6.3:
            self.wreck(cv, t)
        if t > 5.7:
            a = ss(5.7, 6.3, t)
            vk_core.group(cv, lambda cv: self.procession(cv, t), a)
        cap(cv, t, 0.2, 6.0, '德国人做事一丝不苟：底盘、发动机、变速箱，连负重轮都打着编号')
        cap(cv, t, 6.2, 12.2, '而且是按生产顺序，从1号开始，一辆一辆往上编')
        cap(cv, t, 12.4, 18.5, '每缴获或击毁一辆坦克，就能抄下它的编号。光靠这些数字，能算出总数吗？')

    def wreck(self, cv, t):
        c = cv.c
        zoom = 1.0 + 0.03 * t
        cv.set_cam(zoom, W / 2, H * 0.6)
        paint_img(c, field_bg(0.62, 0.30, 4))
        x, y, s = W * 0.48, H * 0.84, 1150
        smoke(cv, t + 3, *tank_pt(x, y, s, -0.36, -0.29), 1.6, seed=5, alpha=0.32)
        draw_tank(c, x, y, s, TANKC, 1.0, wheels=((0.25, 0.20, 0.18), 1.0))
        tank_rim(cv.g, x, y, s, (1.0, 0.55, 0.25), 0.5, lw=4)
        tank_rim(c, x, y, s, (1.0, 0.6, 0.3), 0.5, lw=2.5)
        fire(cv, t, *tank_pt(x, y, s, -0.36, -0.30), 1.4)
        for i, (lab, nr, (u, v), (lx, ly)) in enumerate(CALLOUTS):
            t0 = 1.0 + 0.9 * i
            k = ease_out((t - t0) / 0.4)
            if k <= 0:
                continue
            px, py = tank_pt(x, y, s, u, v)
            # convert world -> screen for the labels (camera zoom)
            sx, sy = W / 2 + (px - W / 2) * zoom, H / 2 + (py - H * 0.6) * zoom
            cv.reset_cam()
            dashed_line(cv, (sx, sy), (lx, ly + 40), GOLD, alpha=0.8, width=2.5, k=k, glow=0.4)
            for ctx, al in ((cv.c, 0.9), (cv.g, 0.6)):
                ctx.arc(sx, sy, 9, 0, TAU)
                ctx.set_source_rgba(*GOLD, al * k)
                ctx.fill()
            steel_plate(cv, lx, ly + 60, 220, 62, nr, a=k, glint=(t - t0 - 0.2) / 0.7)
            add_text(cv, lab, lx, ly - 5, 44, color=GOLD, alpha=k, t=t - t0, glow=0.15)
            cv.set_cam(zoom, W / 2, H * 0.6)
        cv.reset_cam()
        letterbox(cv, 0.3, 0.7)

    def procession(self, cv, t):
        c = cv.c
        paint_img(c, field_bg(0.50, 0.75, 2))
        smoke(cv, t, W * 0.08, H * 0.36, 1.2, seed=8, alpha=0.3, rise=300)
        RY = H * 0.72
        road(cv, RY + 8, 60)
        tl = t - 6.0 + 3.6
        hit_n = {n: th for th, n in HITS}
        for n in range(1, 60):
            x = GATE + (tl - n * PROC_SP / PROC_V) * PROC_V + 40
            if x < GATE - 80 or x > W + 120:
                continue
            s = 145
            draw_tank(c, x, RY + 20, s, TANKC, 1.0, wheels=((0.3, 0.24, 0.2), 0.9))
            tank_rim(cv.g, x, RY + 20, s, (1.0, 0.6, 0.3), 0.35, lw=2)
            caught = n in hit_n and t >= hit_n[n]
            col = GOLD if caught else (0.85, 0.80, 0.72)
            world_text(c, str(n), x, RY - 60, 30, col, 0.95, face='Bahnschrift')
            if n in hit_n:
                th = hit_n[n]
                if th - 0.5 < t < th + 0.9:
                    k = ease_out((t - th + 0.5) / 0.5)
                    reticle(cv, x, RY - 10, 90 - 30 * k, RED, rot=t * 2, alpha=win(t, th - 0.5, th + 0.9, 0.1, 0.3))
                if th <= t < th + 0.6:
                    impact(cv, (x + 10, RY - 10), (t - th) / 0.6, col=(1.0, 0.7, 0.4), s=1.3, seed=n)
        # factory gate
        c.set_source_rgba(0.05, 0.04, 0.05, 1)
        c.rectangle(0, RY - 260, GATE + 40, 300)
        c.fill()
        c.rectangle(60, RY - 420, 46, 180)
        c.fill()
        rg = cairo.LinearGradient(GATE - 40, 0, GATE + 40, 0)
        rg.add_color_stop_rgba(0, 1.0, 0.6, 0.25, 0.0)
        rg.add_color_stop_rgba(1, 1.0, 0.6, 0.25, 0.35)
        cv.g.set_source(rg)
        cv.g.rectangle(GATE - 40, RY - 120, 80, 150)
        cv.g.fill()
        for k in range(5):
            cv.g.rectangle(30 + k * 40, RY - 220, 18, 26)
        cv.g.set_source_rgba(1.0, 0.7, 0.35, 0.35)
        cv.g.fill()
        # notebook of captured numbers
        nb_a = ss(12.0, 12.6, t)
        if nb_a > 0:
            paper(cv, 1640, 210, 380, 290, -0.03, a=nb_a)
            add_text(cv, '缴获记录', 1640, 108, 36, color=INKD, shadow=0, alpha=nb_a, anim=None)
            for j, (th, n) in enumerate(HITS):
                if t < th + 0.7:
                    continue
                k = ease_out((t - th - 0.7) / 0.3)
                world_text(c, f'Nr. {n}', 1640, 160 + j * 52, 38, (0.15, 0.08, 0.06), k, face='Consolas')
            for th, n in HITS:
                if th < t < th + 0.7:      # number flies to notebook
                    k = ease_io((t - th) / 0.7)
                    x0 = GATE + (th - 6 + 3.6 - n * PROC_SP / PROC_V) * PROC_V + 40
                    j = [h[1] for h in HITS].index(n)
                    fx, fy = lerp(x0, 1640, k), lerp(RY - 60, 160 + j * 52, k) - 120 * math.sin(k * math.pi)
                    world_text(c, str(n), fx, fy, 38, GOLD, 1.0, face='Bahnschrift')
                    cv.g.arc(fx, fy, 22, 0, TAU)
                    cv.g.set_source_rgba(*GOLD, 0.3)
                    cv.g.fill()
        letterbox(cv, 0.2, 0.7)


# ====================================================================== 4. QUIZ
SAMPLE = [19, 40, 42, 60]
QX = [330, 760, 1190, 1620]
QRY = H * 0.74


class Quiz(Section):
    name, dur = 'quiz', 14.5
    cues = ([(0.0, rumble(2.6), 0.6, 0.0)] + [(0.7 + 0.35 * i, 'stamp', 0.55, -0.6 + 0.4 * i) for i in range(4)] +
            [(5.0, 'whoosh_in', 0.5, 0.0), (5.1, 'hit_soft', 0.7, 0.0)] +
            [(7.5 + i, 'tick', 0.9, 0.0) for i in range(3)] + [(10.5, bell_f, 0.5, 0.0)])

    def draw(self, cv, t):
        c = cv.c
        paint_img(c, field_bg(0.50, 0.70, 3))
        smoke(cv, t, W * 0.9, H * 0.5, 1.0, seed=3, alpha=0.2)
        road(cv, QRY + 8, 60)
        for i, (n, x) in enumerate(zip(SAMPLE, QX)):
            k = ease_out((t - 0.0 - 0.35 * i) / 1.0)
            xx = lerp(-300, x, k)
            draw_tank(c, xx, QRY + 20, 250, TANKC, 1.0, wheels=((0.3, 0.24, 0.2), 0.9))
            tank_rim(cv.g, xx, QRY + 20, 250, GOLD, 0.45, lw=3)
            tank_rim(c, xx, QRY + 20, 250, GOLD, 0.5, lw=2)
            pa = ss(0.7 + 0.35 * i, 0.9 + 0.35 * i, t)
            if pa > 0:
                steel_plate(cv, x, QRY - 160, 200, 80, f'Nr. {n}', a=pa, glint=(t - 0.8 - 0.35 * i) / 0.8, size=44)
        dust_motes(cv, t, n=40, col=(1.0, 0.6, 0.3), alpha=0.35)
        letterbox(cv, 0.7, 0.7)
        stamp(cv, t, 5.0, 14.5, '你先猜一下', W / 2, 110, 84, color=GOLD, glow=0.25)
        stamp(cv, t, 5.4, 14.5, '德国一共造了多少辆坦克？', W / 2, 205, 60)
        if 7.5 <= t < 11.2:      # countdown ring
            u = (t - 7.5) / 3.0
            a = win(t, 7.5, 11.2, 0.15, 0.4)
            cx, cy, r = W / 2, 395, 78
            for ctx, al in ((cv.c, 0.25), (cv.g, 0.0)):
                ctx.arc(cx, cy, r, 0, TAU)
                ctx.set_source_rgba(1, 1, 1, al * a)
                ctx.set_line_width(8)
                ctx.stroke()
            for ctx, al in ((cv.c, 0.95), (cv.g, 0.6)):
                ctx.arc(cx, cy, r, -math.pi / 2, -math.pi / 2 + TAU * min(1, u))
                ctx.set_source_rgba(*GOLD, al * a)
                ctx.set_line_width(8)
                ctx.stroke()
            num = max(1, 3 - int(t - 7.5)) if u < 1 else 0
            if num:
                kk = (t - 7.5) % 1.0
                add_text(cv, str(num), cx, cy, 92, color=CREAM, alpha=a, anim=None, scale=1 + 0.3 * math.exp(-kk * 8))
        cap(cv, t, 0.2, 5.0, '假设你缴获了4辆坦克，编号分别是19、40、42、60')
        cap(cv, t, 5.0, 11.0, '你先猜一下：德国一共造了多少辆？给你3秒钟')
        cap(cv, t, 11.0, 14.5, '想好了吗？我们一步一步来')


# ====================================================================== 5. NUMBER LINE
RY5 = H * 0.62
SP5, X05 = 20.0, 95.0
GAPS = [(1, 18), (20, 39), (41, 41), (43, 59)]
GAP_T = [11.8, 13.4, 15.0, 16.6]
GAP_LY = [RY5 + 118, RY5 + 118, RY5 + 118, RY5 + 118]


def sx5(i):
    return X05 + (i - 0.5) * SP5


def bracket(cv, x0, x1, y, col, a, up=False, glow=0.4, lw=3):
    d = -14 if up else 14
    for ctx, al in ((cv.c, 0.95), (cv.g, glow)):
        ctx.move_to(x0, y - d)
        ctx.line_to(x0, y)
        ctx.line_to(x1, y)
        ctx.line_to(x1, y - d)
        ctx.set_source_rgba(*col, al * a)
        ctx.set_line_width(lw)
        ctx.stroke()


class Line(Section):
    name, dur = 'line', 41.0
    cues = ([(0.0, 'whoosh', 0.5, 0.0), (1.8, 'riser_short', 0.35, 0.0), (2.6, 'hit_soft', 0.6, 0.0),
             (6.0, 'mystery', 0.25, 0.4)] +
            [(tg, 'pop', 0.8, -0.8 + 0.4 * i) for i, tg in enumerate(GAP_T)] +
            [(19.2, 'whoosh_in', 0.4, 0.0), (22.2, 'riser_short', 0.4, 0.5), (26.0, 'stamp', 0.8, 0.0),
             (26.05, chime_f, 0.35, 0.0), (33.0, 'whoosh', 0.45, 0.0), (33.2, 'hit_soft', 0.7, 0.0)])
    events = [(22.4 + 0.11 * j, 0.6, 0.6) for j in range(14)]

    def draw(self, cv, t):
        c = cv.c
        paint_img(c, field_bg(0.50, 0.70, 3))
        # dim backdrop for chart legibility
        c.set_source_rgba(0.02, 0.015, 0.03, 0.35 * ss(0, 1.2, t))
        c.paint()
        road(cv, RY5 + 2, 40)
        la = ss(0.3, 1.3, t)
        # ticks
        c.set_line_width(2)
        for i in range(1, 86):
            known = i <= 60
            al = la * (0.55 if known else 0.25 + 0.0 * i)
            h = 16 if i % 10 == 0 else 8
            c.move_to(sx5(i), RY5 + 24)
            c.line_to(sx5(i), RY5 + 24 + h)
            c.set_source_rgba(0.95, 0.88, 0.75, al)
            c.stroke()
            if i % 10 == 0:
                world_text(c, str(i), sx5(i), RY5 + 58, 26, (0.85, 0.8, 0.72), la * (0.8 if known else 0.4),
                           face='Bahnschrift')
        world_text(c, '1', sx5(1), RY5 + 58, 26, (0.85, 0.8, 0.72), la * 0.8, face='Bahnschrift')
        # fog beyond 60
        fa = ss(5.0, 6.0, t) * (1 - 0.6 * ss(22.0, 23.0, t))
        if fa > 0:
            for j in range(9):
                fx = sx5(63 + j * 3) + 20 * math.sin(t * 0.4 + j)
                fy = RY5 - 30 + 25 * math.sin(t * 0.3 + j * 1.7)
                rr = 110 + 30 * hrand(j, 8)
                fg = cairo.RadialGradient(fx, fy, 0, fx, fy, rr)
                fg.add_color_stop_rgba(0, 0.62, 0.6, 0.7, 0.16 * fa)
                fg.add_color_stop_rgba(1, 0.62, 0.6, 0.7, 0)
                c.set_source(fg)
                c.arc(fx, fy, rr, 0, TAU)
                c.fill()
            for j in range(6):
                qx = sx5(64 + j * 3.6) + 12 * math.sin(t * 0.9 + j)
                qy = RY5 - 60 - 40 * hrand(j, 4) + 8 * math.sin(t * 1.3 + j * 2)
                add_text(cv, '?', qx, qy, 44 + 12 * hrand(j, 5), color=(0.8, 0.8, 0.9),
                         alpha=fa * 0.55 * (1 - ss(19, 20, t)), anim=None, shadow=0.3)
        # hidden tanks inside gaps
        for gi, (a0, a1) in enumerate(GAPS):
            k = ss(GAP_T[gi], GAP_T[gi] + 0.5, t) * (1 - 0.5 * ss(33, 34, t))
            if k <= 0:
                continue
            for i in range(a0, a1 + 1):
                kk = ss(GAP_T[gi] + 0.02 * (i - a0), GAP_T[gi] + 0.3 + 0.02 * (i - a0), t)
                draw_tank(c, sx5(i), RY5 + 16, 22, CYAN, 0.6 * kk * k, simple=True)
            bracket(cv, sx5(a0) - 8, sx5(a1) + 8, RY5 + 82, CYAN, k)
            add_text(cv, f'{a1 - a0 + 1}', (sx5(a0) + sx5(a1)) / 2, GAP_LY[gi], 48, color=CYAN, alpha=k,
                     t=t - GAP_T[gi], glow=0.2)
        # extrapolated slots 61..74
        for j in range(14):
            i = 61 + j
            k = ss(22.4 + 0.11 * j, 22.7 + 0.11 * j, t)
            if k > 0:
                draw_tank(c, sx5(i), RY5 + 16, 22, GOLD, 0.75 * k, simple=True)
                cv.g.arc(sx5(i), RY5 + 8, 4, 0, TAU)
                cv.g.set_source_rgba(*GOLD, 0.5 * k)
                cv.g.fill()
        kb = ss(22.4, 23.0, t)
        if kb > 0:
            bracket(cv, sx5(61) - 8, sx5(74) + 8, RY5 + 82, GOLD, kb)
            add_text(cv, '约14', (sx5(61) + sx5(74)) / 2, RY5 + 118, 48, color=GOLD, alpha=kb, t=t - 22.4, glow=0.2)
        # captured tanks + labels
        for i, n in enumerate(SAMPLE):
            k = ease_io(t / 1.6)
            x = lerp(QX[i], sx5(n), k)
            y = lerp(QRY + 20, RY5 + 18, k)
            s = lerp(250, 64, k)
            draw_tank(c, x, y, s, TANKC, 1.0)
            tank_rim(cv.g, x, y, s, GOLD, 0.8, lw=3)
            tank_rim(c, x, y, s, GOLD, 0.8, lw=2)
            ly = RY5 - (128 if n == 40 else 78)
            la2 = ss(1.2, 1.7, t)
            if la2 > 0:
                if n == 40:
                    c.move_to(sx5(n), ly + 20)
                    c.line_to(sx5(n), RY5 - 30)
                    c.set_source_rgba(*GOLD, 0.6 * la2)
                    c.set_line_width(1.5)
                    c.stroke()
                world_text(c, str(n), sx5(n), ly, 40, GOLD, la2, face='Bahnschrift')
                cv.g.arc(sx5(n), ly, 24, 0, TAU)
                cv.g.set_source_rgba(*GOLD, 0.12 * la2)
                cv.g.fill()
        # 'at least 60' bracket
        ka = win(t, 2.4, 10.6, 0.5, 0.5)
        if ka > 0:
            bracket(cv, sx5(1) - 8, sx5(60) + 8, RY5 - 190, CREAM, ka, up=True, glow=0.25)
            add_text(cv, '至少 [k]60[/] 辆', (sx5(1) + sx5(60)) / 2, RY5 - 240, 52, alpha=ka, t=t - 2.4)
        # average-gap formula (screen element)
        kf = win(t, 19.2, 26.0, 0.4, 0.4)
        if kf > 0:
            add_text(cv, '[c](18 + 20 + 1 + 17) ÷ 4[/] = [k]14[/]', W / 2, 190, 62, alpha=kf, t=t - 19.2, glow=0.15)
            add_text(cv, '平均每段空隙', W / 2, 110, 40, color=DIMC, alpha=kf, t=t - 19.2)
        # estimate 74
        ke = win(t, 26.0, 33.2, 0.0, 0.4)
        if ke > 0:
            stamp(cv, t, 26.0, 33.2, '60 + 14 ≈ [k]74[/] 辆', W / 2, 180, 92, glow=0.25)
            bracket(cv, sx5(1) - 8, sx5(74) + 8, RY5 - 190, GOLD, ke * ss(26.2, 26.8, t), up=True)
        # general formula
        km = ss(33.2, 34.0, t)
        if km > 0:
            c.set_source_rgba(0.02, 0.02, 0.04, 0.55 * km)
            rrect(c, W / 2 - 520, 70, 1040, 330, 18)
            c.fill()
            add_math(cv, r'N \approx m + \frac{m}{k} - 1', W / 2, 160, 92, color=CREAM, alpha=km, glow=0.2)
            k2 = ss(34.6, 35.4, t)
            add_math(cv, r'74 = 60 + \frac{60}{4} - 1', W / 2, 290, 64, color=GOLD, alpha=k2, glow=0.2)
            k3 = ss(35.4, 36.0, t)
            add_text(cv, '[k]m[/]：见过的最大编号　　[k]k[/]：缴获的数量', W / 2, 370, 34, color=DIMC, alpha=k3,
                     t=t - 35.4)
        cap(cv, t, 0.3, 5.2, '先把编号排在一条路上。至少有60辆，因为你亲眼见过60号')
        cap(cv, t, 5.2, 11.0, '但你偏偏缴获到最后一辆的机会很小，60号后面多半还有')
        cap(cv, t, 11.2, 19.0, '看，这4个编号把路切成了几段空隙：18个、20个、1个、17个')
        cap(cv, t, 19.2, 26.0, '平均一段空隙大约14个。那60号后面，多半也藏着差不多一段')
        cap(cv, t, 26.0, 33.0, '所以估计总数就是60再加14，大约74辆')
        cap(cv, t, 33.2, 41.0, '写成公式：最大编号，加上最大编号除以缴获数量，再减1')


# ====================================================================== 6. SIMULATION
SIM_N, SIM_K, SIM_T = 250, 5, 1000
_rng = np.random.default_rng(42)
SIM = np.array([np.sort(_rng.choice(SIM_N, SIM_K, replace=False) + 1) for _ in range(SIM_T)])
SIM_M = SIM[:, -1].astype(float)
SIM_E = SIM_M + SIM_M / SIM_K - 1
SLOW = [6.8, 8.6, 10.4]
FAST0, FAST1 = 12.0, 22.0
SIM_TT = np.array(SLOW + list(FAST0 + (FAST1 - FAST0) * (np.arange(SIM_T - 3) / (SIM_T - 4)) ** 0.55))
V0, V1, HX0, HX1 = 100.0, 310.0, 180.0, 1740.0
BINW = 5.0
NB = int((V1 - V0) / BINW)
HA_Y, HB_Y, HH = 575.0, 875.0, 210.0
STRIP_Y = 215.0
MEAN_M, MEAN_E = SIM_M.mean(), SIM_E.mean()


def hx(v):
    return HX0 + (v - V0) / (V1 - V0) * (HX1 - HX0)


def sslot(i):
    return HX0 + (i - 0.5) / SIM_N * (HX1 - HX0)


def _bins(vals):
    return np.clip(((vals - V0) // BINW).astype(int), 0, NB - 1)


BIN_M, BIN_E = _bins(SIM_M), _bins(SIM_E)
_full = max(np.bincount(BIN_M, minlength=NB).max(), np.bincount(BIN_E, minlength=NB).max())
BAR_U = HH / _full


class Sim(Section):
    name, dur = 'sim', 27.0
    cues = ([(0.0, 'whoosh', 0.4, 0.0), (4.6, 'riser_short', 0.3, 0.0)] +
            [(ts, 'click', 0.7, 0.0) for ts in SLOW] + [(ts + 0.6, 'pop', 0.5, -0.3) for ts in SLOW] +
            [(ts + 0.75, 'pop', 0.5, 0.3) for ts in SLOW] + [(22.3, 'stamp', 0.6, -0.3), (23.3, 'stamp', 0.6, 0.3),
                                                             (23.35, chime_f, 0.3, 0.3)])
    events = [(float(ts), 0.5, float(np.clip((hx(SIM_E[j]) - W / 2) / W * 1.6, -0.8, 0.8)))
              for j, ts in enumerate(SIM_TT) if j >= 3]

    def draw(self, cv, t):
        c = cv.c
        paint_img(c, desk_bg(5, (0.5, 0.45)))
        board(cv, 1.0, 70, 50, W - 70, H - 150)
        ba = ss(0.3, 1.2, t)
        add_text(cv, '模拟：真实总数 [k]250[/] 辆，每场随机缴获 [k]5[/] 辆', W / 2, 105, 42, alpha=ba, t=t - 0.3)
        nt = int(np.searchsorted(SIM_TT, t, side='right'))
        # slots strip
        c.set_source_rgba(0.75, 0.75, 0.7, 0.35 * ba)
        for i in range(1, SIM_N + 1):
            c.rectangle(sslot(i) - 1.2, STRIP_Y - 9, 2.4, 18)
        c.fill()
        world_text(c, '1', sslot(1), STRIP_Y + 32, 20, (0.7, 0.7, 0.66), ba, face='Bahnschrift')
        world_text(c, '250', sslot(250), STRIP_Y + 32, 20, (0.7, 0.7, 0.66), ba, face='Bahnschrift')
        if nt > 0:
            j = nt - 1
            tj = SIM_TT[j]
            age = t - tj
            fl = math.exp(-age * (2.0 if j < 3 else 10.0))
            for v in SIM[j]:
                big = v == SIM[j][-1]
                for ctx, al in ((cv.c, 0.95), (cv.g, 0.8)):
                    ctx.rectangle(sslot(v) - 2.5, STRIP_Y - 16, 5, 32)
                    ctx.set_source_rgba(*(RED if big else GOLD), al * max(fl, 0.35 if j < 3 else 0.0))
                    ctx.fill()
            if j < 3 and age < 1.8:
                a = win(t, tj, tj + 1.8, 0.1, 0.3)
                world_text(c, f'max {int(SIM_M[j])}', sslot(SIM_M[j]), STRIP_Y - 38, 26, RED, a, face='Bahnschrift')
        # histograms
        for (yb, bins, col, lab, mean) in ((HA_Y, BIN_M, (0.55, 0.70, 0.95), '只看最大编号', MEAN_M),
                                           (HB_Y, BIN_E, GOLD, '用公式估算', MEAN_E)):
            c.set_source_rgba(0.85, 0.82, 0.75, 0.5 * ba)
            c.set_line_width(2)
            c.move_to(HX0, yb)
            c.line_to(HX1, yb)
            c.stroke()
            add_text(cv, lab, HX0 + 4, yb - HH - 10, 38, color=col, alpha=ba, anchor='l', t=t - 0.3)
            cnt = np.bincount(bins[:nt], minlength=NB) if nt else np.zeros(NB, int)
            bw = (HX1 - HX0) / NB
            for b in range(NB):
                if cnt[b]:
                    hgt = cnt[b] * BAR_U
                    c.rectangle(HX0 + b * bw + 2, yb - hgt, bw - 4, hgt)
            c.set_source_rgba(*col, 0.85)
            c.fill()
            for v in (100, 150, 200, 250, 300):
                world_text(c, str(v), hx(v), yb + 22, 20, (0.7, 0.7, 0.66), ba * 0.9, face='Bahnschrift')
            km = ss(22.3 if yb == HA_Y else 23.3, (22.3 if yb == HA_Y else 23.3) + 0.4, t)
            if km > 0:
                for ctx, al in ((cv.c, 1.0), (cv.g, 0.5)):
                    ctx.move_to(hx(mean), yb + 4)
                    ctx.line_to(hx(mean), yb - HH * 0.95)
                    ctx.set_source_rgba(*col, al * km)
                    ctx.set_line_width(4)
                    ctx.stroke()
                add_text(cv, f'平均 {mean:.0f}', hx(mean) - 18, yb - HH * 0.8, 44, color=col, alpha=km, anchor='r',
                         t=t - 22.3, glow=0.2)
        # slow-trial falling markers
        for j in range(3):
            tj = SLOW[j]
            for (v, yb, col, dt) in ((SIM_M[j], HA_Y, (0.55, 0.70, 0.95), 0.6), (SIM_E[j], HB_Y, GOLD, 0.75)):
                u = (t - tj - dt + 0.45) / 0.45
                if 0 < u < 1:
                    x = lerp(sslot(SIM_M[j]), hx(v), ease_io(u))
                    y = lerp(STRIP_Y + 20, yb - 12, u * u)
                    for ctx, al in ((cv.c, 1.0), (cv.g, 0.8)):
                        ctx.arc(x, y, 9, 0, TAU)
                        ctx.set_source_rgba(*col, al)
                        ctx.fill()
                if j < 3 and tj + dt < t < tj + 1.8:
                    world_text(c, f'{v:.0f}', hx(v), yb - 40, 26, col, win(t, tj + dt, tj + 1.8, 0.05, 0.3),
                               face='Bahnschrift')
        # truth line
        dashed_line(cv, (hx(250), STRIP_Y + 60), (hx(250), HB_Y + 6), CREAM, alpha=0.8 * ba, width=2.5, glow=0.3)
        add_text(cv, '真实值 250', hx(250), STRIP_Y + 82, 30, color=CREAM, alpha=ba, t=t - 0.3)
        add_text(cv, f'已模拟 {nt} 场', HX1, 105, 34, color=DIMC, alpha=ss(11.5, 12, t), anchor='r', anim=None)
        cap(cv, t, 0.3, 6.4, '这招靠谱吗？让电脑模拟1000场战争来检验一下')
        cap(cv, t, 6.5, 12.6, '假设德国真的造了250辆，每场随机缴获5辆，用两种方法来估计')
        cap(cv, t, 12.8, 19.6, '只看最大编号，永远不可能超过真实值，所以总是猜少了')
        cap(cv, t, 19.8, 27.0, '用公式算，有时多一点有时少一点，但平均下来正好落在250')


# ====================================================================== 7. HISTORY: WHEELS + BARS
WX, WY, WS = W * 0.33, H * 0.86, 720
GRID_X0, GRID_Y0, CELL = 1330.0, 140.0, 66.0
BARS = [('1940年6月', 169, 1000, 122), ('1941年6月', 244, 1550, 271), ('1942年8月', 327, 1550, 342)]
GX = [500, 960, 1420]
BASE_Y, BSCALE = 830.0, 520 / 1600


def wheel_src(j):
    """source point of wheel j on the tank (first 32: this tank, rest: second tank off-screen right)"""
    u, v = WHEELS[j % 8]
    x, y = tank_pt(WX, WY, WS, u, v)
    return x, y


def wheel_icon(cv, x, y, r, a, num=None, glow=0.0):
    c = cv.c
    c.arc(x, y, r, 0, TAU)
    c.set_source_rgba(0.20, 0.18, 0.17, a)
    c.fill_preserve()
    c.set_source_rgba(*GOLD, 0.8 * a)
    c.set_line_width(2)
    c.stroke()
    c.arc(x, y, r * 0.35, 0, TAU)
    c.set_source_rgba(0.4, 0.36, 0.32, a)
    c.fill()
    if glow > 0:
        cv.g.arc(x, y, r, 0, TAU)
        cv.g.set_source_rgba(*GOLD, 0.35 * glow * a)
        cv.g.set_line_width(3)
        cv.g.stroke()
    if num is not None:
        world_text(c, num, x, y + r + 12, 15, (0.9, 0.85, 0.75), a, face='Bahnschrift')


class History(Section):
    name, dur = 'history', 37.0
    cues = ([(0.0, 'whoosh_in', 0.5, 0.0), (0.0, rumble(3.0), 0.4, 0.0)] +
            [(0.8 + 0.12 * j, 'tick', 0.5, -0.4) for j in range(8)] +
            [(8.2, 'stamp', 0.8, 0.0), (8.25, chime_f, 0.3, 0.0), (14.2, 'stamp', 0.9, 0.0), (14.25, 'thud', 0.5, 0.0),
             (20.0, 'whoosh', 0.5, 0.0)] +
            [(21.0 + 1.5 * g + 0.25 * b, 'pop', 0.45, -0.5 + 0.5 * g) for g in range(3) for b in range(3)] +
            [(29.5, 'riser_short', 0.3, 0.0), (30.3, 'hit_soft', 0.6, 0.0)])
    events = [(2.4 + j * 0.06, 0.5, 0.5) for j in range(64)]

    def draw(self, cv, t):
        if t < 20.6:
            a = 1 - ss(19.9, 20.6, t)
            vk_core.group(cv, lambda cv: self.wheels(cv, t), a) if a < 1 else self.wheels(cv, t)
        if t > 19.9:
            b = ss(19.9, 20.6, t)
            vk_core.group(cv, lambda cv: self.bars(cv, t, 1.0), b) if b < 1 else self.bars(cv, t, 1.0)
        cap(cv, t, 0.2, 7.0, '真实的分析更巧：盟军只拆了两辆黑豹坦克的负重轮，一共64个')
        cap(cv, t, 7.2, 14.0, '从轮子上的编号推算出模具数量，再算出：1944年2月大约造了270辆')
        cap(cv, t, 14.1, 20.0, '战后翻出德国档案一对：实际是276辆')
        cap(cv, t, 20.2, 28.6, '再看几个月份：金色是统计估算，红色是情报估计，白色是德国档案')
        cap(cv, t, 28.8, 37.0, '情报一次次夸大了好几倍，统计和档案却几乎贴在一起')

    def wheels(self, cv, t):
        c = cv.c
        paint_img(c, field_bg(0.55, 0.62, 6))
        smoke(cv, t, W * 0.06, H * 0.55, 1.0, seed=9, alpha=0.25)
        draw_tank(c, WX, WY, WS, TANKC, 1.0, wheels=((0.3, 0.24, 0.2), 1.0))
        tank_rim(cv.g, WX, WY, WS, (1.0, 0.55, 0.25), 0.45, lw=3)
        tank_rim(c, WX, WY, WS, (1.0, 0.6, 0.3), 0.5, lw=2)
        # highlight wheels
        for j in range(8):
            k = ss(0.8 + 0.12 * j, 1.0 + 0.12 * j, t) * (1 - ss(6, 7, t) * 0.6)
            x, y = wheel_src(j)
            for ctx, al in ((cv.c, 0.9), (cv.g, 0.6)):
                ctx.arc(x, y, WHEEL_R * WS + 4, 0, TAU)
                ctx.set_source_rgba(*GOLD, al * k)
                ctx.set_line_width(4)
                ctx.stroke()
        add_text(cv, '黑豹坦克 × 2', WX - 60, H * 0.38, 46, color=GOLD, alpha=ss(0.6, 1.0, t), t=t - 0.6, glow=0.15)
        add_text(cv, '负重轮 32 × 2 = [k]64[/] 个', WX - 60, H * 0.38 + 66, 40, alpha=ss(1.6, 2.0, t), t=t - 1.6)
        # flying wheels into grid
        for j in range(64):
            t0 = 2.4 + j * 0.06
            u = (t - t0) / 0.7
            if u <= 0:
                continue
            gx = GRID_X0 + (j % 8) * CELL
            gy = GRID_Y0 + (j // 8) * CELL
            if j < 32:
                sx, sy = wheel_src(j)
            else:
                sx, sy = W + 60, WY - 100 + (j % 8) * 6
            k = ease_io(min(1, u))
            x = lerp(sx, gx, k)
            y = lerp(sy, gy, k) - 160 * math.sin(math.pi * min(1, u)) * (1 if j < 32 else 0.3)
            num = f'{int(2000 + hrand(j, 7) * 7000)}' if t > 5.0 else None
            wheel_icon(cv, x, y, 22, 1.0, num=num if u >= 1 else None, glow=math.exp(-max(0, u - 1) * 4))
        ka = ss(8.2, 8.6, t)
        if ka > 0:
            c.set_source_rgba(0.02, 0.02, 0.04, 0.6 * ka)
            rrect(c, 140, 70, 900, 260, 16)
            c.fill()
            stamp(cv, t, 8.2, 25, '估算：1944年2月 ≈ [k]270[/] 辆', 590, 150, 58, glow=0.2)
        if t >= 14.2:
            stamp(cv, t, 14.2, 25, '德国档案：[w]276[/] 辆', 590, 250, 58, glow=0.15)
        letterbox(cv, 0.25, 0.7)

    def bars(self, cv, t, a):
        c = cv.c
        paint_img(c, desk_bg(5, (0.5, 0.45)))
        board(cv, a, 70, 50, W - 70, H - 150)
        cols = [GOLD, RED, CREAM]
        names = ['统计估算', '情报估计', '德国档案']
        la = ss(20.4, 21.0, t)
        for i, (nm, col) in enumerate(zip(names, cols)):
            lx = W / 2 - 430 + i * 320
            c.rectangle(lx - 70, 112, 30, 30)
            c.set_source_rgba(*col, la)
            c.fill()
            add_text(cv, nm, lx - 28, 127, 36, color=col, alpha=la, anchor='l', anim=None)
        c.set_source_rgba(0.85, 0.82, 0.75, 0.6 * a)
        c.set_line_width(2)
        c.move_to(180, BASE_Y)
        c.line_to(W - 180, BASE_Y)
        c.stroke()
        dim_r = 1 - 0.55 * ss(29.5, 30.3, t)
        for g, (lab, st, intel, rec) in enumerate(BARS):
            add_text(cv, lab, GX[g], BASE_Y + 42, 36, color=DIMC, alpha=ss(21.0 + 1.5 * g - 0.3, 21.0 + 1.5 * g, t),
                     anim=None)
            for b, (v, col) in enumerate(zip((st, intel, rec), cols)):
                t0 = 21.0 + 1.5 * g + 0.25 * b
                k = ease_out((t - t0) / 0.8)
                if k <= 0:
                    continue
                hgt = v * BSCALE * k
                x = GX[g] + (b - 1) * 108
                al = dim_r if b == 1 else 1.0
                c.rectangle(x - 46, BASE_Y - hgt, 92, hgt)
                c.set_source_rgba(*col, 0.88 * al)
                c.fill()
                if b != 1:
                    cv.g.rectangle(x - 46, BASE_Y - hgt, 92, 4)
                    cv.g.set_source_rgba(*col, 0.5 * ss(29.5, 30.3, t))
                    cv.g.fill()
                world_text(c, str(v), x, BASE_Y - hgt - 24, 30, col, min(1, k * 1.5) * al, face='Bahnschrift')
        if t > 30.3:
            for g, (lab, st, intel, rec) in enumerate(BARS):
                stamp(cv, t, 30.3 + 0.3 * g, 40, f'×{intel / rec:.0f}', GX[g], BASE_Y - intel * BSCALE - 80, 46,
                      color=RED, glow=0.2)


# ====================================================================== 8. ENDING
class Ending(Section):
    name, dur = 'ending', 21.0
    cues = [(0.0, 'whoosh_in', 0.5, 0.0), (0.0, 'braam', 0.45, 0.0), (0.5, 'pop', 0.5, 0.0), (1.4, 'stamp', 0.6, 0.0),
            (2.3, 'stamp', 0.7, 0.0), (6.4, 'mystery', 0.25, 0.0), (12.4, 'hit_soft', 0.8, 0.0),
            (12.45, bell_f, 0.45, 0.0)]

    def draw(self, cv, t):
        c = cv.c
        zoom = 1.04 + 0.012 * t
        paint_img(c, field_bg(0.47, 0.66, 1))
        smoke(cv, t + 10, W * 0.18, H * 0.47, 1.4, seed=1, alpha=0.25)
        fire(cv, t, W * 0.18, H * 0.47, 1.2)
        ga = win(t, 6.3, 11.6, 0.8, 1.2) * 0.7
        draw_army(cv, t, 0.47, zoom, ga, 1.0)
        dust_motes(cv, t, n=60, col=(1.0, 0.6, 0.3), alpha=0.45)
        letterbox(cv, 0.75, 0.75)
        ta = win(t, 0.4, 11.8, 0.3, 0.5)
        stamp(cv, t, 0.5, 11.8, '情报估计：每月 [r]1400[/] 辆', W / 2, 105, 62, glow=0.1)
        stamp(cv, t, 1.4, 11.8, '统计估算：每月 [k]246[/] 辆', W / 2, 195, 62, glow=0.2)
        stamp(cv, t, 2.3, 11.8, '德国档案：每月 [w]245[/] 辆', W / 2, 285, 62, glow=0.1)
        if t > 3.0:       # strike the intel line
            k = ease_out((t - 3.0) / 0.5) * ta
            w = text_width('情报估计：每月 1400 辆', 62)
            for ctx, al in ((cv.c, 0.9), (cv.g, 0.5)):
                ctx.move_to(W / 2 - w / 2 - 10, 108)
                ctx.line_to(W / 2 - w / 2 - 10 + (w + 20) * k, 108)
                ctx.set_source_rgba(*RED, al * ta)
                ctx.set_line_width(5)
                ctx.stroke()
        stamp(cv, t, 12.4, 22, '编号不会说谎', W / 2, H * 0.30, 120, color=GOLD, glow=0.3, fo=0.01)
        stamp(cv, t, 13.0, 22, '德国坦克问题 · 统计学的胜利', W / 2, H * 0.30 + 100, 40, color=DIMC, fo=0.01)
        cap(cv, t, 0.3, 6.2, '1940到1942年：情报说每月1400辆，统计说246辆，档案记录是245辆')
        cap(cv, t, 6.4, 12.2, '情报会被恐惧和传言放大，编号却不会说谎')
        cap(cv, t, 12.4, 21.0, '下次看到连续的订单号、工号，你也能估一估：背后到底有多少？')
        cv.fade = 1 - ss(19.8, 21.0, t)


SECTIONS = [Hook(), Desk(), Serials(), Quiz(), Line(), Sim(), History(), Ending()]
STARTS = list(np.cumsum([0] + [s.dur for s in SECTIONS])[:-1])
TOTAL = float(sum(s.dur for s in SECTIONS))


def locate(t):
    i = max(0, bisect.bisect_right(STARTS, t) - 1)
    return i, t - STARTS[i]


def all_cues():
    return [(t0 + tl, n, g, p) for s, t0 in zip(SECTIONS, STARTS) for (tl, n, g, p) in s.cues]


def all_events():
    return [(t0 + tl, st, p) for s, t0 in zip(SECTIONS, STARTS) for (tl, st, p) in s.events]


def _one(sec, tl, idx):
    cv = Canvas()
    sec.draw(cv, tl)
    return finish(cv, idx)


XF = 0.45


def render_frame(t, idx=0):
    i, tl = locate(t)
    sec = SECTIONS[i]
    img = _one(sec, tl, idx)
    if i > 0 and tl < XF:
        prev = SECTIONS[i - 1]
        a = ease_io(tl / XF)
        img = (img * a + _one(prev, prev.dur + tl, idx) * (1 - a) + 0.5).astype(np.uint8)
    vk_core._KEEP.clear()
    return img
