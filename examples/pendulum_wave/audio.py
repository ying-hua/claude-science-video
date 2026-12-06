"""python audio.py -> out/soundtrack.wav (scene sfx + music: your own file, or a generated track)"""
import os
import numpy as np
from vk_audio import *
import vk_audio
from vk_music import compose
import scenes as S

BGM = None                                    # path to your own music file; None -> generate one
MUSIC = dict(style='wonder', seed=1, root=50)  # D major, the key of the pendulum notes below
ARC = None                                    # default energy curve: quiet start, build, come down
PENTA = [0, 2, 4, 7, 9, 12, 14, 16, 19, 21, 24, 26, 28, 31, 33]
BASE = 50                                     # D3


def note(n):
    return mtof(BASE + PENTA[n])


def soft(x, f=4200):
    return filt(x, 'low', f)


def tock():
    d = 0.18
    x = np.sin(2 * np.pi * 620 * tt(d)) * env(d, 0.001, 40) + filt(noise(d), 'band', [500, 1800]) * env(d, 0.0005, 90) * 0.4
    return norm(x, 0.6)


def shimmer():
    d = 2.2
    e = np.sin(np.pi * np.clip(tt(d) / d, 0, 1)) ** 2
    x = P(soft(noise(d), 2400) * 0.25, *(np.sin(2 * np.pi * note(n) * 2 * tt(d)) * 0.12 for n in (5, 7, 9)))
    return norm(soft(x * e, 3000), 0.4)


def chord():
    d = 3.6
    out = np.zeros(int(d * SR))
    for n in range(S.N):
        m = marimba(note(n), d, 0.8)
        out[:len(m)] += m
    sb = sub(mtof(BASE - 12), d, 0.6)
    m = min(len(sb), len(out))
    out[:m] += sb[:m]
    return norm(soft(out, 5000) * env(d, 0.002, 1.2), 0.85)


def release():
    return norm(P(whoosh(0.5, 250, 1600) * 0.7, filt(noise(0.04), 'band', [800, 3000]) * env(0.04, 0.0005, 120)), 0.5)


def grp(k):
    d = 2.4
    out = np.zeros(int(d * SR))
    for j in range(k):
        m = marimba(note(4 + 3 * j), d - 0.1 * j, 0.9)
        i = int(0.09 * j * SR)
        out[i:i + len(m)] += m[:len(out) - i]
    return norm(soft(out, 4500), 0.7)


LIB = {'tock': tock, 'shimmer': shimmer, 'chord': chord, 'release': release,
       'mar_hi': lambda: marimba(note(9), 0.6), 'mar_lo': lambda: marimba(note(4), 0.9),
       'grp2': lambda: grp(2), 'grp3': lambda: grp(3), 'grp4': lambda: grp(4),
       'riser': lambda: soft(vk_audio.riser(2.5), 3000), 'tickrun': lambda: soft(tick_run(4.2), 5000),
       'chime': lambda: soft(vk_audio.chime(), 6000)}
for _n in range(S.N):
    LIB[f'n{_n}'] = (lambda n: (lambda: marimba(note(n), 1.0)))(_n)


def music_track():
    """your own file if BGM is set, otherwise a generated track of exactly the film's length"""
    if BGM and os.path.exists(BGM):
        return load_bgm(BGM, S.TOTAL)
    return compose(S.TOTAL, arc=ARC, **MUSIC)


def build():
    sfx = Bus(S.TOTAL)
    render_cues(sfx, S.all_cues(), lib=LIB)
    music = music_track()
    music = level(music, ratio=0.4)
    mix = duck(music, sfx.x, amount=0.8) * 0.62 + sfx.x * 0.55
    os.makedirs('out', exist_ok=True)
    master(mix, S.TOTAL, 'out/soundtrack.wav', fade_out=2.5)


if __name__ == '__main__':
    build()
