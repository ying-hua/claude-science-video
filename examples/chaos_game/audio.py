"""Scene cues + marimba plinks for each dot (pitch = target vertex) + dice rattles + music (your own file, or a generated track).
python audio.py -> out/soundtrack.wav (+ out/sfx_bus.wav for the whine check)"""
import os
import numpy as np
from scipy.io import wavfile
from vk_audio import *
from vk_music import compose
import scenes as S
import sim

BGM = None                                   # path to your own music file; None -> generate one
MUSIC = dict(style='playful', seed=2, root=48)   # C major, the key of the vertex notes below
RNG = np.random.default_rng(3)
ST = dict(zip([s.name for s in S.SECTIONS], S.STARTS))
VNOTE = [67, 72, 76]                        # A, B, C
PAN = [-0.5, 0.5, 0.0]

_MC = {}


def plink(m):
    if m not in _MC:
        _MC[m] = filt(marimba(mtof(m), 0.9), 'low', 3000)
    return _MC[m]


_RAT = [filt(noise(0.03), 'band', [500 + 220 * k, 2600]) * env(0.03, 0.0003, 120) for k in range(4)]


def rattle(bus, t0, t1, g=0.12):
    t = t0
    while t < t1:
        for _ in range(2):
            bus.add(_RAT[RNG.integers(4)], t + RNG.uniform(0, 0.04), g * RNG.uniform(0.5, 1.0), RNG.uniform(0.2, 0.7))
        t += 0.07
    bus.add(thud(), t1, 0.18, 0.4)


def dot_note(bus, t, k, g):
    r = int(sim.R[k])
    bus.add(plink(VNOTE[r] + (12 if RNG.random() < 0.15 else 0)), t, g, PAN[r])


def sampled(bus, t0, t1, nfun, rate, g, fps=60):
    """plinks for dots appearing between t0 and t1 (section-local nfun), thinned to about `rate` per second"""
    prev = nfun(0.0)
    tt = 0.0
    while tt < t1 - t0:
        tt += 1 / fps
        n = nfun(tt)
        new = int(n) - int(prev)
        if new > 0:
            ex = new if new * fps <= rate else rate / fps
            m = min(new, int(ex) + int(RNG.random() < ex - int(ex)))
            if m > 0:
                for k in RNG.choice(np.arange(int(prev) + 1, int(n) + 1), size=m, replace=False):
                    dot_note(bus, t0 + tt + RNG.uniform(0, 1 / fps), int(k), g * RNG.uniform(0.6, 1.0))
        prev = n


# energy curve of the generated track: it lifts where the dots start to pour in (scenes.DROP inside the first
# section after the hook), stays up through the reveal, dips for the explanation and comes back for the gallery
ARC = [(0, 0.3), (ST['rules'] + S.DROP - 0.5, 0.35), (ST['rules'] + S.DROP + 1.5, 0.8), (ST['why'], 0.45),
       (ST['nest'], 0.7), (ST['gallery'], 1.0), (ST['outro'] + 4, 0.5), (S.TOTAL, 0.2)]


def music_track():
    """your own file if BGM is set, otherwise a generated track of exactly the film's length"""
    if BGM and os.path.exists(BGM):
        return load_bgm(BGM, S.TOTAL)
    return compose(S.TOTAL, arc=ARC, **MUSIC)


def build():
    sfx = Bus(S.TOTAL)
    lib = {'sparkle': lambda: sparkle(1.2, lo=1200.0, hi=2500.0)}
    render_cues(sfx, S.all_cues(), lib=lib)
    # hook: rain of dots
    sampled(sfx, ST['hook'], ST['hook'] + 4.4, S.hook_n, 9, 0.13)
    # rules
    t0 = ST['rules']
    for i, ts in enumerate(S.STEP_T):
        rattle(sfx, t0 + ts - 1.0, t0 + ts - 0.2)
        sfx.add(whoosh(0.4, 400, 1800), t0 + ts, 0.08, 0.0)
        dot_note(sfx, t0 + ts + S.HOP, i + 1, 0.55)
        sfx.add(pop(), t0 + ts + S.HOP, 0.12, 0.0)
    sampled(sfx, t0 + S.DROP, t0 + S.Rules.dur, lambda tt: S.rules_n(S.DROP + tt)[0], 30, 0.32)
    # reveal fast-forward
    t0 = ST['reveal']
    sampled(sfx, t0, t0 + 10.5, S.reveal_n, 14, 0.16)
    # forget: two hoppers, same rolls
    t0 = ST['forget']
    for j in range(len(S.FR)):
        ts = t0 + S.F_T0 + j * S.F_DT
        rattle(sfx, ts - 0.9, ts - 0.2, g=0.07)
        r = S.FR[j]
        sfx.add(plink(VNOTE[r]), ts + 0.45, 0.35, -0.4)
        sfx.add(plink(VNOTE[r] + 12), ts + 0.47, 0.18, 0.4)
    # zoom: a soft note each time the magnification doubles
    t0 = ST['zoom']
    lzp = 0.0
    for q in range(1, int(S.ZB[0] * 60)):
        tt = q / 60
        lz = S.zoom_state(tt)[1]
        if int(lz) > int(lzp):
            k = int(lz)
            sfx.add(plink([60, 64, 67, 72, 76, 79, 84, 88, 91][min(k - 1, 8)]), t0 + tt, 0.22, 0.25 * (-1) ** k)
        lzp = lz
    # twists
    t0 = ST['square']
    n_sq = lambda tt: 0 if tt < 3.3 else 20 * (S.SQ_P.shape[0] / 20) ** min(1.0, (tt - 3.3) / 3.0)
    sq_notes = [64, 67, 72, 76]
    tt = 3.3
    while tt < 6.3:
        k = int(n_sq(tt))
        r = int(S.SQ_R[min(k, len(S.SQ_R) - 1)])
        sfx.add(plink(sq_notes[r]), t0 + tt, 0.14 * RNG.uniform(0.6, 1), [-0.5, 0.5, 0.5, -0.5][r])
        tt += 1 / 10
    for nm, dur, cnt in (('gallery', 6.0, 11), ('fern', 7.8, 9)):
        t0 = ST[nm]
        tt = 0.4
        while tt < dur:
            sfx.add(plink(int(RNG.choice([62, 64, 67, 69, 72, 74, 76]))), t0 + tt, 0.12 * RNG.uniform(0.6, 1),
                    RNG.uniform(-0.6, 0.6))
            tt += 1 / cnt
    # outro: the lonely first dots before the hit
    t0 = ST['outro']
    last = 0
    for q in range(1, 200):
        tt = q / 60
        if tt >= S.O_HIT:
            break
        n = int(1 + 18 * tt / S.O_HIT)
        if n > last:
            dot_note(sfx, t0 + tt, n, 0.22)
            last = n
    os.makedirs('out', exist_ok=True)
    x = sfx.x[:int(S.TOTAL * SR)]
    wavfile.write('out/sfx_bus.wav', SR, (np.clip(x / max(1e-9, np.abs(x).max()), -1, 1) * 32000).astype(np.int16))
    music = music_track()
    music = level(music)
    mix = duck(music, sfx.x, amount=0.6) * 0.62 + sfx.x * 0.6
    mix = level(mix, ratio=0.4)
    master(mix, S.TOTAL, 'out/soundtrack.wav')


if __name__ == '__main__':
    build()
