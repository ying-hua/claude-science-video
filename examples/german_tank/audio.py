"""SFX from scene cues + click rain + music (your own file, or a generated track).  python audio.py -> out/soundtrack.wav"""
import os, sys
from vk_audio import *
from vk_music import compose
import scenes as S

BGM = None                                   # path to your own music file; None -> generate one
MUSIC = dict(style='drive', seed=1)
ARC = None                                   # default energy curve: quiet start, build, come down


def music_track():
    """your own file if BGM is set, otherwise a generated track of exactly the film's length"""
    if BGM and os.path.exists(BGM):
        return load_bgm(BGM, S.TOTAL)
    return compose(S.TOTAL, arc=ARC, **MUSIC)


def build():
    sfx = Bus(S.TOTAL)
    render_cues(sfx, S.all_cues())
    click_rain(sfx, S.all_events(), base_gain=0.09, dens_ref=40.0)
    music = level(music_track())
    mix = duck(music, sfx.x, amount=0.8) * 0.6 + sfx.x * 0.55
    os.makedirs('out', exist_ok=True)
    if '--stems' in sys.argv:
        from scipy.io import wavfile
        wavfile.write('out/sfx_bus.wav', SR, (np.clip(sfx.x, -1, 1) * 32767).astype(np.int16))
    master(mix, S.TOTAL, 'out/soundtrack.wav', fade_out=2.5)


if __name__ == '__main__':
    build()
