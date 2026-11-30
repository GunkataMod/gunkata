"""gun_sounds.py - the sounds of the kit's guns in the gun case (pw_gun.GUNS): shots and reloads. numpy and the
standard library only, seeded, the same bytes every time.

Where the sounds come from
  * The Boltgun's shot is synthesised here from nothing: noise in nine octave bands, a pitched thump and a tick.
  * The Magnum's shot is a public-domain recording of a .45 pistol shot under a synthesised blast (noise in nine
    octave bands, no pitched part), which gives it its long hang.
  * Both reloads are public-domain recordings, cut and closed up.
  The recordings are CC0 (https://creativecommons.org/publicdomain/zero/1.0/), from OpenGameArt:
    magnum_shot_cc0.wav      "The Free Firearm Sound Library" (1911, one shot)   opengameart.org/content/the-free-firearm-sound-library
    magnum_reload_cc0.wav    "Handgun reload sound effect" by zer0_sol            opengameart.org/content/handgun-reload-sound-effect
    boltgun_reload_cc0.wav   "Gun reload sounds" by SpringySpringo (rifle magazine change and shotgun rack, pitched
                             down)                                                opengameart.org/content/gun-reload-sounds
  The reload files are stored 150 cents sharp: the game plays every pistol reload 150 cents down (+-100 at random).
  Nothing here is taken from Pistol Whip or from any other game.

How the game plays them (read from its sound bank: modkit/README.md, "A gun's own sounds")
  shot    four layers: trigger at once (mono), kick (stereo) and boom (mono) 20 ms later, tail (stereo) 100 ms later;
          five takes of each but the trigger, chosen at random.
  reload  one event: a stereo sample at once (five takes) and a mono one 0.3 s later (six takes). The whole reload
          is in the first; the second is silence, because the first is pitched at random and the two would drift.

Every function here is a synthesiser in pw_gun's sense: f(layer, variant, channels, sample_rate) -> int16 (n, channels).
"""
import os
import wave

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
SOUND_FILES = ('magnum_shot_cc0.wav', 'magnum_reload_cc0.wav', 'boltgun_reload_cc0.wav')
DELAY = {'trigger': 0.0, 'kick': 0.020, 'boom': 0.020, 'tail': 0.100}        # as pw_modkit.BOLTER_DELAY
GAIN_DB = {'trigger': -8.5, 'kick': 0.0, 'boom': 0.0, 'tail': 0.0}           # as pw_modkit.BOLTER_GAIN_DB
EDGES = (30, 60, 120, 250, 500, 1000, 2000, 4000, 8000, 16000)
MAX_SHOT = 1.25                       # s after the trigger by which a shot is over (the stock tails ring for 7 s)
_cache = {}


def recording(name):
    """a file of SOUND_FILES as float mono, full scale 1.0 (48 kHz, 16 bit, mono)"""
    if name not in _cache:
        with wave.open(os.path.join(HERE, name), 'rb') as f:
            assert (f.getnchannels(), f.getsampwidth(), f.getframerate()) == (1, 2, 48000), name
            _cache[name] = np.frombuffer(f.readframes(f.getnframes()), '<i2').astype(float) / 32768.0
    return _cache[name]


def _pcm(channels_list):
    y = np.stack(channels_list, axis=1); y = y - y.mean(axis=0); y[-1] = 0.0
    return np.round(np.clip(y, -1.0, 1.0) * 32767).astype('<i2')


def _band_noise(rng, n, lo, hi, sr, order=8):
    f = np.fft.rfftfreq(n, 1.0 / sr); X = np.fft.rfft(rng.standard_normal(n))
    H = 1.0 / np.sqrt(1 + (lo / np.maximum(f, 1.0)) ** order) / np.sqrt(1 + (f / hi) ** order); H[0] = 0
    y = np.fft.irfft(X * H, n); return y / np.sqrt((y * y).mean() + 1e-20)


# ------------------------------------------------------------------ the Boltgun's shot
# A heavy report, the round's motor lighting 52 ms later (a second thump), a rough 70 Hz roar that hangs for a third
# of a second and a low rumble under it. Each band: level (dB), hold (s) and decay (s), for the report (boom and
# kick layers) and for the room (tail layer).
BOLTER_DUR = {'trigger': 0.11, 'kick': 0.70, 'boom': 0.62, 'tail': 1.05}
BOLTER_PEAK = {'trigger': 0.70, 'kick': 0.70, 'boom': 0.92, 'tail': 0.28}
_B = dict(
    seed=0xB017E6, roar=.07, rumble=.14,
    report=dict(level=(-2, 0, 0, -1, -4, -6, -6, -6, -8), hold=(.30, .28, .26, .22, .20, .18, .18, .17, .15),
                tau=(.11, .10, .09, .07, .065, .06, .055, .05, .04)),
    room=dict(level=(0, -1, -4, -9, -10, -12, -13, -14, -18), hold=(.58, .54, .40, .24, .20, .18, .17, .16, .14),
              tau=(.10, .10, .10, .09, .08, .08, .07, .06, .05)),
    thump=dict(f0=150, f1=44, sweep=.06, tau=.07, level=1.0, second=(.052, .9)),
    crack=dict(level=.9, tau=.006, band=(500, 7000)), flutter=dict(rate=71, depth=.45),
    tick=((1650, .009, 1.0), (2630, .007, .8), (4100, .005, .5)))


def synth_boltgun(layer, variant, channels, sr=48000):
    g = _B; li = ['trigger', 'kick', 'boom', 'tail'].index(layer)
    rng = np.random.default_rng([g['seed'], li, variant])
    n = int(sr * BOLTER_DUR[layer]); t = np.arange(n) / sr; t0 = DELAY[layer]
    jit = lambda lo, hi: float(rng.uniform(lo, hi))
    k = jit(0.95, 1.05)

    def env(hold, tau, attack=.002):                       # in shot time: full for `hold` after the report, then exponential
        u = t + t0 - .020
        return np.clip(u / attack, 0, 1) * np.exp(-np.maximum(u - hold, 0) / tau)

    def flutter(r):
        fl = g['flutter']; ph = r.uniform(0, 6.283)
        return 1.0 + fl['depth'] * np.sin(2 * np.pi * fl['rate'] * jit(.93, 1.07) * (t + t0) + ph) * np.exp(-(t + t0) / .5)

    def bands(part, which, r):
        y = np.zeros(n)
        for b in which:
            a = 10 ** ((part['level'][b] + jit(-1.2, 1.2)) / 20.0)
            y += a * _band_noise(r, n, EDGES[b], EDGES[b + 1], sr) * env(part['hold'][b] * jit(.9, 1.1), part['tau'][b] * jit(.9, 1.1))
        return y
    sat = lambda x, d: np.tanh(d * x) / np.tanh(d)
    if layer == 'trigger':
        y = 1.1 * _band_noise(rng, n, 1800, 10000, sr) * .25 * np.exp(-t / .0013)
        for f0, tau, a in g['tick']:
            y += a * np.sin(2 * np.pi * f0 * k * jit(.97, 1.03) * t + jit(0, 6.28)) * np.exp(-t / tau)
        outs = [sat(.5 * y, 1.5)] * channels
    elif layer == 'boom':
        c = g['crack']; y = bands(g['report'], range(3, 9), rng) * flutter(rng) * g['roar']
        y += c['level'] * _band_noise(rng, n, c['band'][0], c['band'][1], sr) * .9 * (np.exp(-t / c['tau']) + .35 * np.exp(-t / (6 * c['tau'])))
        L = int(.0003 * sr); y[:L] += 1.2; y[L:2 * L] -= 1.2
        outs = [sat(y, 1.6)] * channels
    elif layer == 'kick':
        th = g['thump']

        def thump(delay, level):
            u = np.maximum(t - delay, 0)
            ph = 2 * np.pi * np.cumsum(th['f1'] * k + (th['f0'] - th['f1']) * k * np.exp(-u / th['sweep'])) / sr
            return level * (np.sin(ph) + .35 * np.sin(2 * ph)) * np.exp(-u / th['tau']) * (t >= delay)
        core = th['level'] * thump(0.0, 1.0) + thump(th['second'][0] * jit(.9, 1.1), th['second'][1])
        outs = []
        for ch in range(channels):
            r = np.random.default_rng([g['seed'], li, variant, ch])
            outs.append(sat(core + g['rumble'] * bands(g['report'], range(0, 3), r) * flutter(r), 1.8))
    else:
        outs = []
        for ch in range(channels):
            r = np.random.default_rng([g['seed'], li, variant, ch])
            y = bands(g['room'], range(0, 9), r) * flutter(r)
            for _ in range(3):                             # a few distinct slaps on top of the wash
                d = jit(.01, .12); a = jit(.3, .6)
                y += a * _band_noise(r, n, 300, 5000, sr) * np.exp(-np.maximum(t - d, 0) / .012) * (t >= d)
            outs.append(y)
    fade = np.minimum(1.0, (n - 1 - np.arange(n)) / ((.02 if layer != 'trigger' else .004) * sr))
    y = np.stack([o * fade for o in outs], axis=1); y = y - y.mean(axis=0); y[-1] = 0.0; y *= BOLTER_PEAK[layer] / np.abs(y).max()
    return np.round(y * 32767).astype('<i2')


# ------------------------------------------------------------------ the Magnum's shot
# The recording is the gun; the blast is the hang. The blast is noise only, its level per octave band (rows) at
# the times of MAGNUM_TIMES (columns), in dB: strong at once, held for a third of a second, gone inside a second.
MAGNUM_DUR = {'trigger': 0.024, 'kick': 0.50, 'boom': 0.42, 'tail': 0.90}
MAGNUM_LEN = 1.0
MAGNUM_TIMES = (0.0, .012, .03, .06, .10, .16, .25, .36, .50, .70, .92, 1.0)
MAGNUM_SHAPE = ((-32, -30, -27, -27, -27, -27, -28, -29, -36, -44, -56, -90),
                (-30, -26, -17, -19, -21, -23, -24, -25, -33, -43, -55, -90),
                (-30, -24, -21, -21, -22, -23, -24, -26, -33, -44, -56, -90),
                (-21, -20, -22, -18, -18, -21, -23, -24, -34, -45, -57, -90),
                (-16, -18, -21, -18, -19, -19, -21, -22, -31, -41, -54, -90),
                (-19, -18, -23, -25, -24, -25, -26, -29, -36, -46, -60, -90),
                (-24, -22, -24, -27, -27, -29, -30, -33, -41, -51, -64, -90),
                (-25, -22, -22, -25, -27, -29, -33, -37, -46, -57, -70, -90),
                (-34, -27, -30, -31, -33, -38, -41, -45, -58, -70, -82, -90))
MAGNUM_BLAST, MAGNUM_GUN, MAGNUM_LEVEL = 1.15, 0.75, 1.15       # the blast, the recording, and the whole shot


def _magnum_blast(variant, ch, sr):
    """the blast over MAGNUM_LEN seconds as (low bands, high bands)"""
    rng = np.random.default_rng([0x3A6D14, variant, ch]); n = int(sr * MAGNUM_LEN); t = np.arange(n) / sr
    tilt = rng.uniform(-1.0, 1.0); stretch = rng.uniform(.94, 1.06); out = [np.zeros(n), np.zeros(n)]
    for b in range(9):
        y = _band_noise(rng, n, EDGES[b], EDGES[b + 1], sr, order=10)
        db = np.interp(t, np.array(MAGNUM_TIMES) * stretch, MAGNUM_SHAPE[b]) + tilt * (b - 4) / 4.0 + rng.uniform(-.8, .8)
        out[0 if b < 3 else 1] += y * 10 ** (db / 20.0)
    return out


def synth_magnum(layer, variant, channels, sr=48000):
    assert sr == 48000
    n_all = int(sr * MAGNUM_LEN); t = np.arange(n_all) / sr
    gun = np.zeros(n_all); rec = recording('magnum_shot_cc0.wav'); at = int(.020 * sr)      # the report is at 20 ms
    m = min(len(rec), n_all - at); gun[at:at + m] = rec[:m] * (1.0 + 0.015 * (variant - 2))
    xf = np.clip((t - .10) / .12, 0, 1); head = (t < .020).astype(float)                     # report -> room, 100..220 ms
    window = {'trigger': head, 'boom': (1 - head) * (1 - xf), 'kick': (1 - head) * (1 - xf), 'tail': xf}[layer]
    q, n = int(DELAY[layer] * sr), int(MAGNUM_DUR[layer] * sr); outs = []
    for ch in range(channels):
        low, high = _magnum_blast(0 if layer == 'trigger' else variant, ch if layer in ('kick', 'tail') else 0, sr)
        y = {'trigger': .55 * MAGNUM_BLAST * (low + high), 'boom': MAGNUM_BLAST * high + MAGNUM_GUN * gun, 'kick': MAGNUM_BLAST * low,
             'tail': MAGNUM_BLAST * (low + high) + MAGNUM_GUN * gun}[layer] * window
        y = y[q:q + n] * MAGNUM_LEVEL * 10 ** (-GAIN_DB[layer] / 20.0)
        fade = np.minimum(1.0, (len(y) - 1 - np.arange(len(y))) / (.004 * sr))
        outs.append(np.tanh(y * fade))
    return _pcm(outs)


# ------------------------------------------------------------------ reloads
def _reload(name):
    def synth(layer, variant, channels, sr=48000):
        assert sr == 48000
        if layer != 'reload':                              # the second sample of the game's reload: silence (see the top)
            return np.zeros((int(.05 * sr), channels), '<i2')
        x = recording(name) * 10 ** (-0.25 * variant / 20.0)       # five takes: the game pitches each at random
        return _pcm([x] * channels)
    return synth


synth_magnum_reload = _reload('magnum_reload_cc0.wav')
synth_boltgun_reload = _reload('boltgun_reload_cc0.wav')
