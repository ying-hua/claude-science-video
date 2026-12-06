"""Generate a backing track of an exact length, so a video needs no music file (and has no copyright to clear).
  python vk_music.py --list
  python vk_music.py --total 180 --style wonder --seed 3 --out out/bgm.wav
In audio.py:
  music = compose(S.TOTAL, 'wonder', seed=3, arc=[(0, .2), (40, .6), (150, 1), (S.TOTAL, .2)])
`arc` is the energy curve, [(seconds, 0..1)], linearly interpolated: layers join as it rises (pad -> arpeggio -> bass
-> drums -> lead), so the music can swell under the climax scene and thin out under a quiet one. `scale_notes(style)`
gives the pentatonic MIDI notes of the track's key, for pitched SFX that should not clash with it.
Everything is synthesized from vk_audio instruments; the same (total, style, seed, ...) always gives the same track.
"""
import argparse, os, sys
import numpy as np
import vk_audio as A
from vk_audio import SR, Bus, mtof

MODES = {'major': (0, 2, 4, 5, 7, 9, 11), 'minor': (0, 2, 3, 5, 7, 8, 10), 'dorian': (0, 2, 3, 5, 7, 9, 10)}
PENTA = {'major': (0, 1, 2, 4, 5), 'minor': (0, 2, 3, 4, 6), 'dorian': (0, 2, 3, 4, 6)}     # scale degrees

# root = MIDI note of the tonic (48 = C3). prog = one scale degree (0 = tonic) per bar, looped.
# drums: None | 'soft' (kick 1+3, light hat) | 'four' (kick on every beat) | 'big' (kick 1, roomy snare 3)
STYLES = {
    'wonder':  dict(desc='好奇、明亮：电钢琴琶音 + 柔和铺底，后段加轻鼓。通用默认',
                    bpm=84, root=50, mode='major', prog=(0, 4, 5, 3), arp='epiano', step=2, lead='epiano', drums='soft'),
    'calm':    dict(desc='安静、沉思：慢速铺底 + 稀疏电钢琴，无鼓。适合自然、宇宙、慢节奏',
                    bpm=66, root=48, mode='major', prog=(0, 5, 3, 4), arp='epiano', step=1, lead=None, drums=None),
    'drive':   dict(desc='推进、悬疑：小调拨弦琶音 + 四拍底鼓 + 低音。适合解谜、竞速、倒计时',
                    bpm=112, root=45, mode='minor', prog=(0, 5, 2, 6), arp='pluck', step=2, lead='square', drums='four'),
    'epic':    dict(desc='宏大、史诗：合唱铺底 + 低音 + 慢鼓，逐层堆高。适合长片和人类接力式的故事',
                    bpm=72, root=50, mode='minor', prog=(0, 5, 2, 6), arp='pluck', step=2, lead='epiano', drums='big',
                    choir=True),
    'playful': dict(desc='轻快、俏皮：木琴琶音 + 轻鼓。适合生活现象、趣味数学',
                    bpm=104, root=53, mode='major', prog=(0, 3, 4, 0), arp='marimba', step=2, lead='pluck', drums='soft'),
    'retro':   dict(desc='8-bit 芯片音乐：方波琶音 + 三角波低音。适合游戏、计算机、像素风',
                    bpm=120, root=48, mode='dorian', prog=(0, 3, 6, 4), arp='square', step=2, lead='square', drums='four',
                    chip=True),
}

_cache = {}


def _note(inst, m, d):
    """one cached note of instrument `inst` at MIDI pitch m lasting d seconds (short tails: nothing rings on)"""
    k = (inst, m, round(d, 3))
    if k not in _cache:
        f = mtof(m)
        if inst == 'epiano':
            x = A.epiano(f, d)
        elif inst == 'pluck':
            x = A.pluck_exact(f, d)
        elif inst == 'marimba':
            x = A.marimba(f, d)
        elif inst == 'square':
            x = A.square(f, d, top=3500.0) * 0.5
        elif inst == 'tri':
            x = A.tri(f, d)
        elif inst == 'sub':
            x = A.sub(f, d)
        else:
            raise KeyError(inst)
        nr = min(len(x), int(0.06 * SR))
        x = x.copy()
        x[-nr:] *= np.linspace(1, 0, nr)
        _cache[k] = x
    return _cache[k]


def _deg(spec, d, lo):
    """MIDI note of scale degree d (may exceed 6: next octave), moved to the octave starting at `lo`"""
    sc = MODES[spec['mode']]
    m = spec['root'] + sc[d % 7] + 12 * (d // 7)
    while m < lo:
        m += 12
    while m >= lo + 12:
        m -= 12
    return m


def scale_notes(style='wonder', root=None, lo=60, octaves=2):
    """pentatonic MIDI notes of the style's key from `lo` upward, for pitched SFX that should sit in key"""
    spec = dict(STYLES[style])
    if root is not None:
        spec['root'] = root
    base = sorted(_deg(spec, d, lo) for d in PENTA[spec['mode']])
    return [m + 12 * o for o in range(octaves) for m in base]


def _arc(arc, total):
    if arc is None:        # quiet start, build to the last third, come down at the end
        arc = [(0, 0.15), (0.12 * total, 0.35), (0.4 * total, 0.6), (0.62 * total, 0.9), (0.86 * total, 1.0),
               (0.94 * total, 0.5), (total, 0.15)]
    ts, es = zip(*sorted(arc))
    return lambda t: float(np.interp(t, ts, es))


def compose(total, style='wonder', seed=0, bpm=None, root=None, prog=None, arc=None):
    """-> stereo float array of int(total * SR) + SR samples (same shape as vk_audio.load_bgm), peak 0.8.
    bpm / root (tonic MIDI note) / prog (scale degrees, one per bar) override the style; arc = [(sec, energy 0..1)]."""
    spec = dict(STYLES[style])
    for k, v in (('bpm', bpm), ('root', root), ('prog', prog)):
        if v is not None:
            spec[k] = v
    r = np.random.default_rng(seed)
    saved, A.rng = A.rng, np.random.default_rng(seed + 1)          # noise in drums: reproducible per seed
    try:
        return _compose(total, spec, r, _arc(arc, total))
    finally:
        A.rng = saved


def _compose(total, spec, r, energy):
    beat = 60.0 / spec['bpm']
    bar = 4 * beat
    nbars = int(np.ceil(total / bar)) + 1
    prog = list(spec['prog'])
    chip = spec.get('chip')
    pads, mel, drums = Bus(total + 4), Bus(total + 4), Bus(total + 4)

    # per-seed material: arpeggio shape, lead motif (A A B A over 4-bar phrases), which bars get a fill
    shapes = [(0, 1, 2, 3, 2, 1, 2, 1), (0, 2, 1, 3, 2, 3, 1, 2), (0, 1, 2, 1, 3, 2, 1, 2), (3, 2, 1, 0, 1, 2, 3, 2)]
    shape = shapes[int(r.integers(len(shapes)))]
    penta = PENTA[spec['mode']]

    def motif():
        m, cur = [], int(r.integers(1, 4))
        for s in range(8):
            if s in (0, 4) or r.random() < 0.5:
                cur = int(np.clip(cur + r.choice((-2, -1, 1, 2)), 0, 6))
                m.append(cur)
            else:
                m.append(None)
        return m
    mA, mB = motif(), motif()
    lead_lo = 72 if not chip else 67

    for b in range(nbars):
        t0 = b * bar
        if t0 >= total + 1:
            break
        e = energy(min(t0 + bar / 2, total))
        last = t0 + bar >= total - 0.5 * bar                      # close on the tonic
        d = 0 if last else prog[b % len(prog)]
        chord = [d, d + 2, d + 4]
        low = [_deg(spec, c, 45) for c in chord]                  # pad voicing, fundamentals 110-210 Hz
        # ---- pad (always on)
        if chip:
            for hb in (0, 2):                                     # two short stabs per bar, not one held chord
                for m in low:
                    pads.add(_note('tri', m, min(0.7, 1.8 * beat)), t0 + hb * beat, 0.10 * (0.6 + 0.4 * e))
        else:
            pads.add(A.pad(low, bar + 0.8, bright=600 + 500 * e), t0, 0.8 * (0.55 + 0.45 * e))
            if spec.get('choir') and e >= 0.6:
                pads.add(A.choir(low, bar + 0.8, a=min(1.2, bar / 3)), t0, 0.5 * (e - 0.4))
        # ---- bass
        if e >= 0.4:
            bm = _deg(spec, d, 36)
            inst = 'tri' if chip else 'sub'
            hits = [(k * 0.5, 0.5) for k in range(8)] if spec['drums'] == 'four' and e >= 0.7 else [(0, 2.0), (2.5, 1.5)]
            for bt, bl in hits:
                pads.add(_note(inst, bm, bl * beat * 0.92), t0 + bt * beat, 0.16 if not chip else 0.14)
        # ---- arpeggio
        if e >= 0.2:
            tones = [_deg(spec, c, 60) for c in chord] + [_deg(spec, d, 60) + 12]
            tones.sort()
            nslot = 4 * spec['step']
            for s in range(nslot):
                sparse = e < 0.45 and spec['step'] > 1
                if sparse and s % 2:
                    continue                                       # low energy: only on the beat
                m = tones[shape[(s // 2 if sparse else s * 8 // nslot) % 8] % len(tones)]
                dur = min(0.5, beat * 1.2)
                g = (0.34 if s % spec['step'] == 0 else 0.24) * (0.6 + 0.4 * e)
                mel.add(_note(spec['arp'], m, dur), t0 + s * beat / spec['step'], g, pan=0.35 if s % 2 else -0.35)
        # ---- lead
        if spec['lead'] and e >= 0.75 and not last:
            mot = mB if (b // 1) % 4 == 2 else mA
            for s, deg in enumerate(mot):
                if deg is None:
                    continue
                m = _deg(spec, penta[deg % 5], lead_lo) + 12 * (deg // 5)
                mel.add(_note(spec['lead'], m, min(0.5, beat * 1.0)), t0 + s * beat / 2, 0.26, pan=0.1)
        # ---- drums
        kind = spec['drums']
        if kind and e >= 0.55 and not last:
            kicks = {'soft': (0, 2), 'four': (0, 1, 2, 3), 'big': (0,)}[kind]
            for k in kicks:
                drums.add(A.kick(0.9), t0 + k * beat, 0.30 if kind != 'big' else 0.42)
            if kind == 'big':
                drums.add(A.reverb(A.snare(0.8), 1.2, 0.35, 3000), t0 + 2 * beat, 0.4)
            if e >= 0.7 and kind != 'big':
                for k in range(8):
                    drums.add(A.hat(0.6 if k % 2 else 0.9), t0 + k * beat / 2, 0.16, pan=0.2)
            if e >= 0.85 and kind != 'big':
                for k in (1, 3):
                    drums.add(A.snare(0.6), t0 + k * beat, 0.26)

    wet = A.reverb(mel.x, 1.1, 0.16, 3500)[:len(mel.x)]
    mix = pads.x + wet + drums.x
    mix = A.filt(mix, 'low', 8000)
    n = int(total * SR)
    out = np.zeros((n + SR, 2))
    out[:n] = mix[:n]
    fi, fo = int(0.05 * SR), min(n, int(2.5 * SR))
    out[:fi] *= np.linspace(0, 1, fi)[:, None]
    out[n - fo:n] *= (np.cos(np.linspace(0, np.pi / 2, fo)) ** 2)[:, None]
    return out / (np.abs(out).max() + 1e-9) * 0.8


def main():
    ap = argparse.ArgumentParser(description='generate a backing track of an exact length')
    ap.add_argument('--list', action='store_true', help='list styles')
    ap.add_argument('--total', type=float, help='length in seconds')
    ap.add_argument('--style', default='wonder', choices=sorted(STYLES))
    ap.add_argument('--seed', type=int, default=0)
    ap.add_argument('--bpm', type=float)
    ap.add_argument('--root', type=int, help='tonic as a MIDI note (48 = C3)')
    ap.add_argument('--out', default='out/bgm.wav')
    a = ap.parse_args()
    if a.list or a.total is None:
        for k, s in STYLES.items():
            sys.stdout.buffer.write(f"{k:8s} {s['bpm']:3d} bpm  {s['mode']:6s}  {s['desc']}\n".encode('utf-8'))
        return
    from scipy.io import wavfile
    x = compose(a.total, a.style, a.seed, a.bpm, a.root)[:int(a.total * SR)]
    os.makedirs(os.path.dirname(a.out) or '.', exist_ok=True)
    wavfile.write(a.out, SR, (x * 32767).astype(np.int16))
    print('wrote', a.out, f'{a.total:.1f}s', a.style, 'seed', a.seed, 'key notes', scale_notes(a.style, a.root))


if __name__ == '__main__':
    main()
