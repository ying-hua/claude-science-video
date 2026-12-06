"""Chaos-game point clouds (computed once per process, deterministic)."""
import math
import numpy as np
from scipy.signal import lfilter

SIDE = 900.0
V = np.array([[270.0, 960.0], [1170.0, 960.0], [720.0, 960.0 - SIDE * math.sqrt(3) / 2]])   # A left, B right, C top
P0 = np.array([600.0, 450.0])            # start point (inside, off the holes)
NMAX = 210000


def chaos(p0, verts, rolls, r):
    """p_k = p_{k-1} + r (V[roll_k] - p_{k-1}); returns (n+1, 2) incl. p0"""
    out = np.empty((len(rolls) + 1, 2))
    out[0] = p0
    for c in range(2):
        out[1:, c] = lfilter([r], [1, -(1 - r)], verts[rolls, c], zi=[(1 - r) * p0[c]])[0]
    return out


_rng = np.random.default_rng(7)
DIE = np.zeros(NMAX + 1, int)
DIE[1:] = _rng.integers(1, 7, NMAX)
DIE[1:6] = [3, 6, 1, 4, 5]               # first slow steps: right, top, left, right, top
R = np.maximum(DIE - 1, 0) // 2          # 1,2 -> A   3,4 -> B   5,6 -> C
R[0] = R[1]
POS = chaos(P0, V, R[1:], 0.5)           # POS[k] = k-th dot (POS[0] = start)

# address digits of each dot: a1 = last roll, a2 = the one before, a3 ...
A1 = R.copy()
A2 = np.roll(R, 1)
A3 = np.roll(R, 2)
A4 = np.roll(R, 3)

# ---- other games (twists)
_r2 = np.random.default_rng(11)


def square_game(n=110000, cx=960.0, cy=610.0, s=700.0):
    vs = np.array([[cx - s / 2, cy - s / 2], [cx + s / 2, cy - s / 2], [cx + s / 2, cy + s / 2], [cx - s / 2, cy + s / 2]])
    rl = _r2.integers(0, 4, n)
    return vs, chaos(np.array([cx + 13, cy - 31]), vs, rl, 0.5)[1:], rl


def carpet_game(n=120000, cx=500.0, cy=600.0, s=560.0):
    h = s / 2
    vs = np.array([[cx - h, cy - h], [cx, cy - h], [cx + h, cy - h], [cx + h, cy], [cx + h, cy + h], [cx, cy + h],
                   [cx - h, cy + h], [cx - h, cy]])
    rl = _r2.integers(0, 8, n)
    return vs, chaos(np.array([cx, cy]), vs, rl, 2 / 3)[1:], rl


def penta_game(n=120000, cx=1420.0, cy=630.0, rad=320.0):
    ang = -math.pi / 2 + np.arange(5) * math.tau / 5
    vs = np.stack([cx + rad * np.cos(ang), cy + rad * np.sin(ang)], 1)
    rl = _r2.integers(0, 5, n)
    r = 1 - 1 / (1 + (1 + math.sqrt(5)) / 2)          # move 0.618 of the way
    return vs, chaos(np.array([cx, cy]), vs, rl, r)[1:], rl


def fern_game(n=200000, cx=960.0, base=1045.0, sc=86.0):
    maps = [(0.0, 0.0, 0.0, 0.16, 0.0, 0.0), (0.85, 0.04, -0.04, 0.85, 0.0, 1.6),
            (0.2, -0.26, 0.23, 0.22, 0.0, 1.6), (-0.15, 0.28, 0.26, 0.24, 0.0, 0.44)]
    pr = np.array([0.01, 0.85, 0.07, 0.07])
    rl = _r2.choice(4, n, p=pr)
    out = np.empty((n, 2))
    x = y = 0.0
    for i in range(n):
        a, b, c, d, e, f = maps[rl[i]]
        x, y = a * x + b * y + e, c * x + d * y + f
        out[i, 0] = x
        out[i, 1] = y
    hgt = out[:, 1].copy()
    scr = np.stack([cx + sc * out[:, 0], base - sc * out[:, 1]], 1)
    return scr, hgt, rl
