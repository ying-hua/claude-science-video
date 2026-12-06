"""TEMPLATE audio.py - SFX from scene cues + music.
  python audio.py            -> out/soundtrack.wav   (vk_finalize does loudnorm later)
Music comes from one of three places, in this order:
  1. BGM  - your own music file (mp3/wav)
  2. score(bus) - a score you write by hand with the vk_audio instruments (set SCORE = True)
  3. vk_music.compose - a generated track of exactly the video's length (default)
"""
import os
from vk_audio import *
from vk_music import compose, scale_notes
import scenes as S

BGM = None                  # path to a supplied bgm (mp3/wav); None -> no file, generate or compose instead
SCORE = False               # True -> use score() below instead of the generator
MUSIC = dict(style='wonder', seed=1)     # generator settings: python vk_music.py --list
# energy curve of the generated track, [(seconds, 0..1)]; None = quiet start, build, come down at the end.
# Put the 1.0 under the climax scene and a dip under the quiet "aha" beat.
ARC = None


def score(bus):
    """Hand-written score, used when SCORE is True. Placeholder: replace with your own."""
    bpm = 90
    beat = 60 / bpm
    for k in range(int(S.TOTAL / beat)):
        bus.add(kick(0.8), k * beat, 0.5)


def build():
    sfx = Bus(S.TOTAL)
    render_cues(sfx, S.all_cues())
    if BGM and os.path.exists(BGM):
        music = load_bgm(BGM, S.TOTAL)
    elif SCORE:
        mb = Bus(S.TOTAL)
        score(mb)
        music = mb.x
    else:
        music = compose(S.TOTAL, arc=ARC, **MUSIC)
    mix = duck(music, sfx.x) * 0.62 + sfx.x * 0.55
    os.makedirs('out', exist_ok=True)
    master(mix, S.TOTAL, 'out/soundtrack.wav')


if __name__ == '__main__':
    build()
