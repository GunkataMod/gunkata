"""gun_sounds.py - the sounds of the kit's guns in the gun case (pw_gun.GUNS): shots and reloads. numpy and the
standard library only, seeded, the same bytes every time.

Where the sounds come from
  * The Boltgun's shot is synthesised here from nothing: noise in nine octave bands, a pitched thump and a tick.
  * The Magnum's shot is a public-domain recording of a .45 pistol shot under a synthesised blast (noise in nine
    octave bands, no pitched part), which gives it its long hang.
  * The Boltgun's and the Magnum's reloads are public-domain recordings, cut and closed up.
  * The Blaster's shot and reload are synthesised here from nothing (no recording, nothing from any film): a struck
    steel cable's dispersive sweep, and a cell click and charge whine. Three shot and two reload candidates are
    kept; BLASTER_SHOT and BLASTER_RELOAD name the ones a build uses. Approved by ear on the files: the "cable" shot
    and the "cell" reload (not yet heard in a headset).
  The recordings are CC0 (https://creativecommons.org/publicdomain/zero/1.0/), from OpenGameArt:
    magnum_shot_cc0.wav      "The Free Firearm Sound Library" (1911, one shot)   opengameart.org/content/the-free-firearm-sound-library
    magnum_reload_cc0.wav    "Handgun reload sound effect" by zer0_sol            opengameart.org/content/handgun-reload-sound-effect
    boltgun_reload_cc0.wav   "Gun reload sounds" by SpringySpringo (rifle magazine change and shotgun rack, pitched
                             down)                                                opengameart.org/content/gun-reload-sounds
  * The Flintlock's and the Revolver's shots are CC0 recordings under a synthesised blast (the Magnum's recipe), and
    their reloads CC0 recordings: three shot and two reload candidates each, cut and closed up into a file each.
    FLINTLOCK_SHOT, FLINTLOCK_RELOAD, REVOLVER_SHOT and REVOLVER_RELOAD name the ones a build uses. Not yet approved
    by ear. From freesound.org, each page marked "Creative Commons 0", and OpenGameArt:
    flintlock_shot_pan_cc0.wav         "old musket bang.wav" by bruno.auzet           freesound.org/people/bruno.auzet/sounds/538795/
    flintlock_shot_flash_cc0.wav       "S20-32 Flintlock fire" by craigsmith          freesound.org/people/craigsmith/sounds/675617/
    flintlock_shot_musket_cc0.wav      "musket.wav" by fennelliott                    freesound.org/people/fennelliott/sounds/347647/
    flintlock_reload_ratchet_cc0.wav   "old flintlock primer gun clicking" by N3pomuk freesound.org/people/N3pomuk/sounds/656397/
    flintlock_reload_halfcock_cc0.wav  "Revolver Half Cock - Remington 1875" by Guy_Personface  freesound.org/people/Guy_Personface/sounds/795315/
    revolver_shot_service_cc0.wav      "The Free Firearm Sound Library" (S&W 642 .38, V_22P)  opengameart.org/content/the-free-firearm-sound-library
    revolver_shot_blackpowder_cc0.wav  "44_black_powder.wav" by Jon285               freesound.org/people/Jon285/sounds/34708/
    revolver_shot_range_cc0.wav        "Weapon_Revolver_Shots_Stereo.wav" by Nox_Sound freesound.org/people/Nox_Sound/sounds/541818/
    revolver_reload_break_cc0.wav      "Revolver Reload Break 2" by tkane0512         freesound.org/people/tkane0512/sounds/722902/
    revolver_reload_clicks_cc0.wav     "revolvercock1.wav" by Dredile, with the hinge of "Revolver Reload Break 2" by tkane0512
                                       freesound.org/people/Dredile/sounds/111676/ and .../tkane0512/sounds/722902/
    (the freesound files were taken from the pages' public high-quality previews, 128 kbit/s)
  The reload files of the Magnum and the Boltgun are stored 150 cents sharp: the game plays every pistol reload 150 cents down (+-100 at random).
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
SOUND_FILES = ('magnum_shot_cc0.wav', 'magnum_reload_cc0.wav', 'boltgun_reload_cc0.wav')   # and the Flintlock's and Revolver's (below)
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


# ------------------------------------------------------------------ the Blaster's shot
# Synthesised here from nothing, no recording. The classic blaster sound is a strike on a long taut steel cable: the
# blow runs along the cable as a bending wave, which is dispersive (high frequencies travel faster), so at the
# listener it arrives as a fast downward sweep, and each reflection from the cable's ends comes back later and more
# spread out ("pew-ew"). That is modelled directly: one impulse, given in the frequency domain the group delay of
# such a wave, tau(f) = delay + spread * k * (f^-curve - f_top^-curve) (curve .5 is a bending wave; k is set so the
# direct wave sweeps from f_top to f_low in `sweep` seconds), for the direct wave and for each echo (the
# n-th echo travels n + 1 times as far: n * echo later, spread n + 1, a little duller and quieter). Over it a short
# noise crack (the strike), and a low noise push under the first 50 ms (the body; noise, not a pitched thump, which
# reads as a drum). The whole shot is laid out on one timeline and cut into the game's four layers as the Magnum's
# is: the first 20 ms are the trigger, the kick (low) and boom (high) carry it to 100..160 ms, the tail the rest.
# Every take has the same sweep (the game mixes takes of different layers), only the crack and the colour vary.
#
# Three candidates; BLASTER_SHOT is the one the build uses. The owner approved "cable" by ear, on the files the
# assistant sent (README, "Making a gun's sounds"); not yet heard in a headset.
BLASTER_SHOTS = {
    # bright and clean: the strike, then a singing sweep and two echoes
    'cable': dict(seed=0xB1A57, sweep=.15, curve=.5, f_top=8000., f_low=300., echo=.034, echoes=3, decay=.55,
                  dull=5500., tilt=-2.0, grit=.35, crack=.55, body=.6, drive=1.6, length=.55),
    # heavier and shorter: an even sweep down the octaves, more crack, grit and body, echoes close together
    'heavy': dict(seed=0xB1A58, sweep=.11, curve=.3, f_top=6500., f_low=220., echo=.026, echoes=3, decay=.45,
                  dull=4000., tilt=-3.0, grit=.7, crack=.75, body=.8, drive=2.2, length=.48),
    # springy: a longer sweep, four echoes that keep ringing
    'spring': dict(seed=0xB1A59, sweep=.19, curve=.5, f_top=9000., f_low=330., echo=.041, echoes=4, decay=.65,
                   dull=7000., tilt=-1.0, grit=.25, crack=.45, body=.55, drive=1.4, length=.68),
}
BLASTER_SHOT = 'cable'
BLASTER_LEVEL = {'cable': 1.48, 'heavy': 1.77, 'spring': 1.39}     # the whole shot, set so it is as loud as the Magnum's
BLASTER_TAIL_END = .78                                          # s after the trigger: the tail layer is over by then


def blaster_dur(name):
    return {'trigger': 0.024, 'kick': 0.22, 'boom': 0.22, 'tail': BLASTER_TAIL_END - DELAY['tail']}


BLASTER_DUR = blaster_dur(BLASTER_SHOT)


def _blaster_parts(name, variant, ch, sr=48000):
    """one whole shot of candidate `name` on the trigger's timeline -> (low, high), float"""
    p = BLASTER_SHOTS[name]; n = int(sr * BLASTER_TAIL_END) + int(.3 * sr); t = np.arange(n) / sr
    f = np.fft.rfftfreq(n, 1.0 / sr); fs = np.maximum(f, 1.0)
    rng = np.random.default_rng([p['seed'], variant, ch])
    a = p['curve']; k = p['sweep'] / (p['f_low'] ** -a - p['f_top'] ** -a) * (1.0 + .012 * (ch - .5))  # a hair apart per ear
    band = 1.0 / np.sqrt(1 + (p['f_low'] / fs) ** 8) / np.sqrt(1 + (fs / p['f_top']) ** 6)
    band *= (fs / 1000.0) ** (p['tilt'] / 20.0 * 3.32)                 # tilt in dB per octave about 1 kHz
    band[0] = 0
    burst = rng.standard_normal(int(.004 * sr)) * np.hanning(int(.004 * sr))    # the grit: a short noise burst, dispersed too
    B = np.fft.rfft(burst, n); B /= np.sqrt((np.abs(B) ** 2).mean())
    source = band * (1.0 + p['grit'] * B)
    X = np.zeros(len(f), complex)
    for e in range(p['echoes']):
        spread = e + 1; delay = .0015 + e * p['echo']
        # tau(f) = delay + spread * k * (f^-a - f_top^-a); the phase is its integral over f
        tau_phase = f * delay + spread * k * (fs ** (1 - a) / (1 - a) - f * p['f_top'] ** -a)
        gain = (p['decay'] ** e) * np.exp(-e * f / p['dull'])
        X += source * gain * np.exp(-2j * np.pi * tau_phase)
    cable = np.fft.irfft(X, n)
    cable *= np.clip(1 - (t - (p['length'] - .12)) / .12, 0, 1)        # gone by `length`
    cable /= np.abs(cable).max()
    crack = _band_noise(rng, n, 1500, 12000, sr) * np.exp(-t / .0025) * (1 + .1 * rng.uniform(-1, 1))
    push = _band_noise(rng, n, 45, 220, sr, order=6) * np.exp(-t / .045) * np.clip(t / .002, 0, 1)
    edge = 600.0                                                         # the kick takes what is under this, the boom the rest
    C = np.fft.rfft(cable); low_c = np.fft.irfft(C * (f < edge), n); high_c = cable - low_c
    low = .5 * low_c + p['body'] * .35 * push
    high = high_c + p['crack'] * .30 * crack
    sat = lambda x: np.tanh(p['drive'] * x) / p['drive']
    return sat(low), sat(high)


def make_blaster_shot(name):
    def synth(layer, variant, channels, sr=48000):
        assert sr == 48000
        n_all = int(sr * BLASTER_TAIL_END); t = np.arange(n_all) / sr
        xf = np.clip((t - .10) / .06, 0, 1); head = (t < .020).astype(float)        # report -> tail, 100..160 ms
        window = {'trigger': head, 'boom': (1 - head) * (1 - xf), 'kick': (1 - head) * (1 - xf), 'tail': xf}[layer]
        dur = blaster_dur(name); q, n = int(DELAY[layer] * sr), int(dur[layer] * sr); outs = []
        for ch in range(channels):
            low, high = _blaster_parts(name, 0 if layer == 'trigger' else variant, ch if layer in ('kick', 'tail') else 0, sr)
            y = {'trigger': low + high, 'boom': high, 'kick': low, 'tail': low + high}[layer][:n_all] * window
            y = y[q:q + n] * BLASTER_LEVEL[name] * 10 ** (-GAIN_DB[layer] / 20.0)
            y = np.pad(y, (0, max(0, n - len(y))))
            fade = np.minimum(1.0, (len(y) - 1 - np.arange(len(y))) / (.004 * sr))
            y = np.tanh(y * fade); on = np.nonzero(y)[0]
            if len(on):                       # take the DC out with a smooth bump over the sound, so the ends stay silent
                bump = np.zeros(len(y)); bump[on[0]:on[-1] + 1] = np.sin(np.linspace(0, np.pi, on[-1] + 1 - on[0])) ** 2
                y -= bump * y.sum() / bump.sum()
            outs.append(y * min(1.0, .98 / max(np.abs(y).max(), 1e-9)))
        return _pcm(outs)
    return synth


synth_blaster = make_blaster_shot(BLASTER_SHOT)


# ------------------------------------------------------------------ the Blaster's reload
# Synthesised too (no recording): the spent power cell clicks out, a fresh one clicks home, and the gun charges with
# a rising whine that settles on a short ready tone. Stored 150 cents sharp, as the recorded reloads are. Two
# candidates; BLASTER_RELOAD is the one the build uses. The owner approved "cell" by ear, on the files: the first
# synthesised reload accepted (README, "Making a gun's sounds").
BLASTER_RELOADS = {
    # two clicks a third of a second apart, then a whine rising over 0.35 s to a bright ready ping
    'cell': dict(seed=0xCE11, clicks=((.02, 1.0, 2400.), (.30, 1.2, 1800.)), charge=(.36, .34, 420., 2600.),
                 buzz=.25, whine=.7, ping=(2900., .6), length=.95, peak=.88),
    # one heavy latch, then a pulsing capacitor charge (a buzz that speeds up as it rises) and a low lock thunk
    'capacitor': dict(seed=0xCA9A, clicks=((.02, 1.2, 1500.), (.10, .6, 3200.)), charge=(.16, .52, 220., 1700.),
                      buzz=.6, whine=.45, ping=(1150., .35), length=.92, peak=.48),
}
BLASTER_RELOAD = 'cell'
CENTS_UP = 2 ** (150 / 1200.0)


def _blaster_reload_take(name, variant, sr=48000):
    p = BLASTER_RELOADS[name]; rng = np.random.default_rng([p['seed'], variant])
    n = int(sr * p['length']); t = np.arange(n) / sr; y = np.zeros(n)
    for at, level, ring in p['clicks']:                              # a click: a noise snap and a short metal ring
        at += rng.uniform(-.006, .006); u = np.maximum(t - at, 0); on = t >= at
        y += level * .8 * _band_noise(rng, n, 800, 9000, sr) * np.exp(-u / .003) * on
        y += level * .35 * np.sin(2 * np.pi * ring * CENTS_UP * u) * np.exp(-u / .018) * on
        y += level * .25 * _band_noise(rng, n, 120, 600, sr) * np.exp(-u / .012) * on
    start, dur, f0, f1 = p['charge']; u = np.clip((t - start) / dur, 0, 1); on = (t >= start) & (t <= start + dur + .06)
    freq = (f0 + (f1 - f0) * u ** 1.6) * CENTS_UP
    ph = 2 * np.pi * np.cumsum(freq) / sr
    whine = np.sin(ph) + .35 * np.sin(2 * ph + .7) + .15 * np.sin(3.01 * ph)
    pulse = 1 - p['buzz'] * (.5 + .5 * np.sign(np.sin(2 * np.pi * np.cumsum(18 + 70 * u) / sr)))
    env = np.clip((t - start) / .03, 0, 1) * (.35 + .65 * u) * np.clip(1 - (t - start - dur) / .06, 0, 1)
    y += p['whine'] * whine * pulse * env * on
    y += .08 * _band_noise(rng, n, 2000, 8000, sr) * env * on
    pf, plevel = p['ping']; at = start + dur; w = np.maximum(t - at, 0)
    y += plevel * .5 * (np.sin(2 * np.pi * pf * CENTS_UP * w) + .3 * np.sin(2 * np.pi * 2.76 * pf * CENTS_UP * w)) * np.exp(-w / .07) * (t >= at)
    y *= np.minimum(1.0, (n - 1 - np.arange(n)) / (.03 * sr))
    return p['peak'] * y / np.abs(y).max() * 10 ** (-0.25 * variant / 20.0)     # peak: as loud as the Magnum's reload


def make_blaster_reload(name):
    def synth(layer, variant, channels, sr=48000):
        assert sr == 48000
        if layer != 'reload':                              # the second sample of the game's reload: silence (see the top)
            return np.zeros((int(.05 * sr), channels), '<i2')
        x = _blaster_reload_take(name, variant, sr)
        return _pcm([x] * channels)
    return synth


synth_blaster_reload = make_blaster_reload(BLASTER_RELOAD)


# ------------------------------------------------------------------ recorded shots: the Flintlock and the Revolver
# Each candidate is a CC0 recording (cut and closed up into a file of its own: the header names its source) under a
# synthesised noise blast shaped per octave band over time, the Magnum's recipe, which the owner accepted by ear: the
# recording is the gun, the blast is the weight and the hang. A candidate may lower the recording's pitch (`pitch`
# < 1: heavier) and gives the blast its own shape (rows: the nine octave bands; columns: RECORDED_TIMES, seconds).
# The recording starts at once: its first 20 ms are the trigger layer, the kick (low) and boom (high) carry it to
# 100..220 ms, the tail the rest, as for the Magnum. Takes differ in the blast and by a hair in pitch and level.
RECORDED_TIMES = (0.0, .012, .03, .06, .10, .16, .25, .36, .50, .70, .92, 1.15)
_BLACK_POWDER = ((-26, -22, -16, -15, -15, -16, -17, -19, -24, -31, -42, -90),     # 30-60 Hz: the deep boom
                 (-24, -19, -13, -14, -15, -16, -18, -20, -25, -32, -44, -90),
                 (-24, -19, -16, -16, -17, -18, -20, -22, -27, -35, -47, -90),
                 (-22, -20, -20, -18, -19, -21, -23, -25, -31, -39, -51, -90),
                 (-18, -19, -21, -20, -21, -22, -24, -27, -33, -42, -54, -90),
                 (-20, -20, -23, -25, -25, -27, -29, -32, -38, -47, -60, -90),
                 (-24, -23, -25, -28, -29, -31, -33, -36, -43, -52, -65, -90),
                 (-26, -24, -25, -28, -30, -33, -36, -40, -48, -58, -70, -90),
                 (-34, -28, -31, -33, -35, -40, -44, -48, -60, -70, -82, -90))       # 8-16 kHz
_HEAVY_REVOLVER = ((-30, -26, -20, -20, -21, -23, -26, -30, -38, -48, -60, -90),
                   (-28, -22, -15, -17, -19, -21, -24, -28, -36, -46, -58, -90),
                   (-28, -21, -18, -19, -20, -22, -25, -29, -36, -46, -58, -90),
                   (-20, -19, -21, -18, -19, -22, -25, -28, -36, -46, -58, -90),
                   (-15, -17, -21, -19, -20, -22, -24, -27, -34, -44, -56, -90),
                   (-18, -18, -23, -26, -26, -28, -30, -33, -40, -50, -63, -90),
                   (-23, -22, -25, -28, -29, -31, -34, -37, -45, -55, -67, -90),
                   (-25, -22, -23, -27, -30, -33, -37, -41, -50, -60, -72, -90),
                   (-34, -27, -31, -33, -36, -41, -45, -49, -61, -72, -84, -90))
RECORDED_SHOTS = {
    # The Flintlock: the pan's flash, then the charge. 'pan': a musket fired outdoors, the pan's hiss brought up and
    # the wait before the report cut to 90 ms; 'flash': a flintlock fired, its flash and report as one rush; 'musket':
    # a musket's ignition and report, close.
    'flintlock pan': dict(file='flintlock_shot_pan_cc0.wav', pitch=1.0, shape=_BLACK_POWDER, blast=1.0, gun=.85, seed=0xF1A1),
    'flintlock flash': dict(file='flintlock_shot_flash_cc0.wav', pitch=.97, shape=_BLACK_POWDER, blast=1.0, gun=.95, seed=0xF1A2),
    'flintlock musket': dict(file='flintlock_shot_musket_cc0.wav', pitch=.94, shape=_BLACK_POWDER, blast=.9, gun=.75, seed=0xF1A3),
    # The Revolver: a short crack, then a boom, lower and rounder than the Magnum. 'service': a .38 service revolver
    # at mid distance, lowered a fifth of an octave; 'blackpowder': a .44 black-powder revolver; 'range': a revolver
    # at a range with a wall's slap behind it, lowered a little.
    'revolver service': dict(file='revolver_shot_service_cc0.wav', pitch=.86, shape=_HEAVY_REVOLVER, blast=1.0, gun=.85, seed=0x4E01),
    'revolver blackpowder': dict(file='revolver_shot_blackpowder_cc0.wav', pitch=.95, shape=_HEAVY_REVOLVER, blast=1.05, gun=.8, seed=0x4E02),
    'revolver range': dict(file='revolver_shot_range_cc0.wav', pitch=.90, shape=_HEAVY_REVOLVER, blast=1.0, gun=.8, seed=0x4E03),
}
# the whole shot's level, set so each candidate is as loud as the Magnum's shot over its first half second
RECORDED_LEVEL = {'flintlock pan': 0.859,
                  'flintlock flash': 0.687,
                  'flintlock musket': 0.548,
                  'revolver service': 1.253,
                  'revolver blackpowder': 0.756,
                  'revolver range': 1.025}
RECORDED_DUR = {'trigger': 0.024, 'kick': 0.55, 'boom': 0.50, 'tail': 1.10}     # the tail is over 1.2 s after the trigger
FLINTLOCK_SHOT, REVOLVER_SHOT = 'flintlock pan', 'revolver service'           # the candidates a build uses: NOT APPROVED BY EAR
SOUND_FILES += tuple(sorted({c['file'] for c in RECORDED_SHOTS.values()}))


def _blast(shape, seed, variant, ch, sr, length):
    """noise in nine octave bands, each at the levels of `shape` over RECORDED_TIMES -> (low bands, high bands)"""
    rng = np.random.default_rng([seed, variant, ch]); n = int(sr * length); t = np.arange(n) / sr
    tilt = rng.uniform(-1.0, 1.0); stretch = rng.uniform(.95, 1.05); out = [np.zeros(n), np.zeros(n)]
    for b in range(9):
        y = _band_noise(rng, n, EDGES[b], EDGES[b + 1], sr, order=10)
        db = np.interp(t, np.array(RECORDED_TIMES) * stretch, shape[b]) + tilt * (b - 4) / 4.0 + rng.uniform(-.8, .8)
        out[0 if b < 3 else 1] += y * 10 ** (db / 20.0)
    return out


def recorded_dur(name):
    return dict(RECORDED_DUR)


def make_recorded_shot(name):
    c = RECORDED_SHOTS[name]

    def synth(layer, variant, channels, sr=48000):
        assert sr == 48000
        length = DELAY['tail'] + RECORDED_DUR['tail']; n_all = int(sr * length); t = np.arange(n_all) / sr
        v = 0 if layer == 'trigger' else variant
        rec = recording(c['file']); k = c['pitch'] * (1.0 + .008 * (v - 2))           # a hair apart per take
        src = np.arange(0, len(rec) - 1, k); gun = np.zeros(n_all); m = min(len(src), n_all)
        gun[:m] = np.interp(src[:m], np.arange(len(rec)), rec) * (1.0 + .015 * (v - 2))
        gun *= np.clip((length - .04 - t) / .30, 0, 1)                    # the recording's own echoes die with the tail
        xf = np.clip((t - .10) / .12, 0, 1); head = (t < .020).astype(float)
        window = {'trigger': head, 'boom': (1 - head) * (1 - xf), 'kick': (1 - head) * (1 - xf), 'tail': xf}[layer]
        q, n = int(DELAY[layer] * sr), int(RECORDED_DUR[layer] * sr); outs = []
        for ch in range(channels):
            low, high = _blast(c['shape'], c['seed'], v, ch if layer in ('kick', 'tail') else 0, sr, length)
            B, Gn = c['blast'], c['gun']
            y = {'trigger': .55 * B * (low + high) + Gn * gun, 'boom': B * high + Gn * gun, 'kick': B * low,
                 'tail': B * (low + high) + Gn * gun}[layer] * window
            y = y[q:q + n] * RECORDED_LEVEL[name] * 10 ** (-GAIN_DB[layer] / 20.0)
            y = np.pad(y, (0, max(0, n - len(y))))
            fade = np.minimum(1.0, (len(y) - 1 - np.arange(len(y))) / ((.008 if layer == 'trigger' else .02) * sr))
            y = np.tanh(y * fade); on = np.nonzero(y)[0]
            if len(on):                       # take the DC out with a smooth bump over the sound, so the ends stay silent
                bump = np.zeros(len(y)); bump[on[0]:on[-1] + 1] = np.sin(np.linspace(0, np.pi, on[-1] + 1 - on[0])) ** 2
                y -= bump * y.sum() / bump.sum()
            outs.append(y)
        y = np.stack(outs, axis=1); y[-1] = 0.0
        return np.round(np.clip(y, -1.0, 1.0) * 32767).astype('<i2')
    return synth


synth_flintlock = make_recorded_shot(FLINTLOCK_SHOT)
synth_revolver = make_recorded_shot(REVOLVER_SHOT)


# ------------------------------------------------------------------ recorded reloads: the Flintlock and the Revolver
# CC0 recordings cut and closed up into a file each, played as the game plays every pistol reload (one stereo sample
# at once, 150 cents down at random +-100): so the synthesiser raises them 150 cents, as the Magnum's file is stored.
# Each is levelled to the Magnum's reload: the same peak (RELOAD_PEAK, as the game plays the Magnum's), and a soft
# limit (`drive`) brings the clicks' bodies up towards its loudness (clicks are sparse: matching their RMS by gain
# alone would clip them).
RECORDED_RELOADS = {
    # the Flintlock: the cock drawn back to full cock. 'ratchet': a flintlock-style gun's hammer, a soft click, a hard
    # one and a last tick; 'halfcock': a single-action revolver's hammer drawn back slowly, two clicks
    'flintlock ratchet': dict(file='flintlock_reload_ratchet_cc0.wav', drive=2.0),
    'flintlock halfcock': dict(file='flintlock_reload_halfcock_cc0.wav', drive=3.0),
    # the Revolver: a top-break. 'break': the barrel broken open, then shut with a snap; 'clicks': a latch click, the
    # hinge opening, the close's snap (two recordings joined)
    'revolver break': dict(file='revolver_reload_break_cc0.wav', drive=3.0),
    'revolver clicks': dict(file='revolver_reload_clicks_cc0.wav', drive=1.5),
}
RELOAD_PEAK = .86
FLINTLOCK_RELOAD, REVOLVER_RELOAD = 'flintlock ratchet', 'revolver break'    # NOT APPROVED BY EAR
SOUND_FILES += tuple(sorted({c['file'] for c in RECORDED_RELOADS.values()}))


def make_recorded_reload(name):
    c = RECORDED_RELOADS[name]

    def synth(layer, variant, channels, sr=48000):
        assert sr == 48000
        if layer != 'reload':                              # the second sample of the game's reload: silence (see the top)
            return np.zeros((int(.05 * sr), channels), '<i2')
        rec = recording(c['file']); src = np.arange(0, len(rec) - 1, CENTS_UP)
        x = np.interp(src, np.arange(len(rec)), rec); x /= np.abs(x).max()
        d = c['drive']; x = np.tanh(d * x) / np.tanh(d)                 # a soft limit: the clicks' bodies come up
        x *= RELOAD_PEAK * 10 ** (-0.25 * variant / 20.0)
        x *= np.minimum(1.0, (len(x) - 1 - np.arange(len(x))) / (.02 * sr))
        return _pcm([x] * channels)
    return synth


synth_flintlock_reload = make_recorded_reload(FLINTLOCK_RELOAD)
synth_revolver_reload = make_recorded_reload(REVOLVER_RELOAD)
