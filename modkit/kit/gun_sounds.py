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
  * The Laser Sword's sounds (a melee weapon: swing, hit, ignition when it comes out, the Deflector's impact) are
    synthesised here from nothing: no recording, nothing from any film or game. Three candidates for the swing, the
    hit and the ignition, two for the impact; LASERSWORD_SWING, _HIT, _IGNITE and _IMPACT name the ones a build uses
    (swing A, hit kind 2, ignition A, impact A: the owner's final choice, 2026-12-02, by ear on the files).
  The reload files of the Magnum and the Boltgun are stored 150 cents sharp: the game plays every pistol reload 150 cents down (+-100 at random).
  Nothing here is taken from Pistol Whip or from any other game.

How the game plays them (read from its sound bank: modkit/README.md, "A gun's own sounds")
  shot    four layers: trigger at once (mono), kick (stereo) and boom (mono) 20 ms later, tail (stereo) 100 ms later;
          five takes of each but the trigger, chosen at random.
  reload  one event: a stereo sample at once (five takes) and a mono one 0.3 s later (six takes). The whole reload
          is in the first; the second is silence, because the first is pitched at random and the two would drift.

  swing, hit, swap, impact (a melee weapon): see "the Laser Sword" below.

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


# ------------------------------------------------------------------ the Laser Sword (a melee weapon: no shot, no reload)
# Synthesised here from nothing: no recording, nothing from any film or game. Made the way the films' weapon was made
# from real-world sources, with each source modelled instead of recorded:
#   the HUM BED   an idling motor (a stack of five or six harmonic-rich voices round 80..105 Hz, a few cents apart, so
#                 they beat slowly, each with its own slow pitch and level wander) under the buzz a mains-fed picture
#                 tube puts into an unshielded cable (60 Hz: odd harmonics with a rectified edge); a tube-like soft clip
#                 (twice oversampled, so it adds no aliases), the band 60 Hz .. 6 kHz with a presence bump at 300..800 Hz,
#                 then a short small-room reverb. Made once per candidate and ear, 4 s long; a take reads its own part.
#   SWING, HIT, DEFLECT, IGNITE   since round three: parametric models over that bed (a swing: the hum swelling on a
#                 plateau, its pitch carried up on the way in and down on the way out, a low-pass opening with the level,
#                 a little air; a clash: the hum surging with a pitch jump, continuous arcing crackle and noise held for
#                 most of a second, a low thump; a deflection: a long bright sizzle, crackle and descending zings over the
#                 hum; the ignition: a snap, the hum rising, overshooting and settling, hiss on the rise), each take's
#                 numbers fitted to its own example of a reference recording the owner chose (LASERSWORD_FITS; the
#                 recording itself is not in the kit and never was), then a final tilt and shelf. Round two's swing
#                 measured too bright and too short at its peak, its clashes and deflections decayed in 0.2..0.4 s where
#                 the reference holds about a second, and its clashes had too much above 2.5 kHz.
#   Round four replaced the hit (short kinds, LASERSWORD_HIT_KINDS) and the deflection (LASERSWORD_PEWS); see there.
# The game plays these layers pitched (the template containers' own Pitch, read from the bank: LASERSWORD_GAME_CENTS;
# the swing's heavy, light and medium also at random +-100 / +-50 cents, which stays). So every sample is stored that
# much lower: rendered at a sample rate that much higher, so that the game's playback gives back the sound as designed.
# MeleeVelocity, the game's swing-speed parameter, crossfades the swing's heavy, light and medium layers (in the
# template's blend container, which the copy keeps); the blade layer always plays. Three candidates of each event,
# darker and older (B), the classic (A), brighter and more aggressive (C); LASERSWORD_SWING, _HIT, _IGNITE and _IMPACT
# name the ones a build uses: the owner's final choice (2026-12-02), swing A, ignition A, hit kind 2, impact (deflection) A.
# And the containers' levels (Volume and MakeUpGain on the way, also read from the bank: LASERSWORD_GAME_DB): the swing's
# heavy layer plays 9 dB above the others, so it is stored 9 dB lower; the swap plays its stereo sample 16 dB below its
# mono one, so the whole ignition goes into the mono sample (played at 0 dB) and the stereo one carries the same
# ignition as a quiet stereo halo.
LASERSWORD_GAME_CENTS = {'blade': 230, 'heavy': 480, 'light': 680, 'medium': 680, 'hit': 480, 'ignite': 0, 'click': -830, 'impact': 460}
LASERSWORD_GAME_DB = {'blade': -6, 'heavy': 3, 'light': -6, 'medium': -6, 'hit': -4, 'ignite': -16, 'click': 0, 'impact': -6}
LASERSWORD_STORE_DB = {'heavy': -9.0}          # the heavy layer's 9 dB above the swing's other layers, taken back
LASERSWORD_HUMS = {
    'A': dict(seed=0x4A11, f0=92., voices=5, spread=11., tilt=.95, odd=.25, wander=.006, flutter=.13, mains=60., buzz=.45,
              edge=.35, drive=1.7, lp=5800., presence=(520., 4.), room=(.16, .26)),
    'B': dict(seed=0x4B22, f0=82., voices=6, spread=14., tilt=1.15, odd=.15, wander=.007, flutter=.15, mains=60., buzz=.30,
              edge=.20, drive=1.4, lp=4300., presence=(400., 3.), room=(.22, .34)),
    'C': dict(seed=0x4C33, f0=104., voices=4, spread=9., tilt=.80, odd=.45, wander=.005, flutter=.10, mains=60., buzz=.70,
              edge=.55, drive=2.4, lp=6000., presence=(700., 5.), room=(.12, .20)),
}
# Round three (2026-12-01): every take is a parametric model fitted, one take to one or two examples, to a reference
# recording of the films' effects the owner chose (used only to measure; none of it is in the kit): third-octave
# spectra at the peak and in the tail and three band envelopes, matched by search (LASERSWORD_FITS). Each candidate
# plays the same fitted takes on its own hum bed: A the classic (hum A, 92 Hz), B darker and older (hum B, 82 Hz, a
# tenth less pitch movement), C brighter and buzzier (hum C, 104 Hz, a tenth more). A tilt per candidate was tried and
# moved them away from the reference. The ignition's candidate B is round two's A, which the owner liked, as it was.
LASERSWORD_CANDIDATES = {'A': dict(hum='A', tilt=0.0, pitch=1.0), 'B': dict(hum='B', tilt=0.0, pitch=.9), 'C': dict(hum='C', tilt=0.0, pitch=1.1)}
LASERSWORD_SWINGS = LASERSWORD_IGNITES = LASERSWORD_CANDIDATES
LASERSWORD_HITS = {'1': 'searing slash', '2': 'abrupt strike', '3': 'short spike', '4': 'burst over the hum'}   # round four: kinds
LASERSWORD_IMPACTS = {'A': 'clean', 'B': 'lower', 'C': 'brighter'}       # round four: see LASERSWORD_PEW_CANDIDATES
LASERSWORD_IGNITE_ROUND2 = dict(hum='A', seed=0x1A61, start=.42, rise=.11, over=(.20, .07, .09), hold=.78, length=1.15, hiss=.55, crackle=.25)
# the swing's layers: the blade layer is takes 0..4 of the fits, the speed layers takes 5..10, each speed layer the
# same swing quieter (dB) and with less (light) or more (heavy) air
LASERSWORD_SPEED_LAYERS = {'light': (-10.0, .7), 'medium': (-6.0, 1.0), 'heavy': (-3.0, 1.3)}
# FITS BEGIN (written by the fitting script from the reference measurements; numbers only)
LASERSWORD_FITS = {
    'swing': [   # each fitted to reference example(s): [0], [1], [2], [3], [4], [5], [6], [7], [8], [9], [10]
        dict(a=0.2537, s=0.5917, r=0.2363, floor=0.1543, cross=0.7992, up=5.63, down=2.498, k=2.785, lp0=1052, lp1=3003, air=0.3681, alo=514.2, ahi=3166, tilt=-1.739, low=4.721, hc=1.168e+04),
        dict(a=0.05881, s=0.3332, r=0.2038, floor=0.072, cross=0.7655, up=2.132, down=1.463, k=2.691, lp0=617.2, lp1=5013, air=0.6, alo=1017, ahi=2962, tilt=-1.693, low=1.368, hc=1.485e+04),
        dict(a=0.1229, s=0.4679, r=0.0827, floor=0.2859, cross=0.4994, up=5.611, down=3.646, k=2.385, lp0=955.6, lp1=4042, air=0.2434, alo=183, ahi=7090, tilt=-2.015, low=-9.344, hc=7785),
        dict(a=0.07481, s=0.4296, r=0.3829, floor=0.03663, cross=0.4202, up=1.59, down=3.395, k=2.501, lp0=539.6, lp1=2456, air=0.4545, alo=580, ahi=8495, tilt=-1.557, low=-2.33, hc=5200),
        dict(a=0.1425, s=0.5954, r=0.3911, floor=0.266, cross=0.4888, up=0.5849, down=2.068, k=1.138, lp0=1155, lp1=3116, air=0.263, alo=890.9, ahi=1.028e+04, tilt=-0.3908, low=3.874, hc=5238),
        dict(a=0.05144, s=0.1663, r=0.4139, floor=0.3068, cross=0.6478, up=5.996, down=5.896, k=2.587, lp0=202.5, lp1=5385, air=0.5627, alo=150.2, ahi=2505, tilt=-2.072, low=0.9194, hc=1.225e+04),
        dict(a=0.08647, s=0.1906, r=0.2409, floor=0.09887, cross=0.6792, up=3.39, down=3.294, k=1.215, lp0=948.9, lp1=7992, air=0.3778, alo=1424, ahi=1.123e+04, tilt=-0.4983, low=-2.363, hc=4006),
        dict(a=0.1804, s=0.5795, r=0.4348, floor=0.2577, cross=0.5457, up=5.367, down=5.045, k=2.797, lp0=201.7, lp1=2327, air=0.5445, alo=279.4, ahi=5704, tilt=-1.604, low=-0.7165, hc=1.448e+04),
        dict(a=0.1953, s=0.2577, r=0.2104, floor=0.1236, cross=0.2213, up=1.237, down=4.823, k=1.102, lp0=1089, lp1=3234, air=0.2806, alo=1430, ahi=2524, tilt=-0.9152, low=-3.195, hc=1.56e+04),
        dict(a=0.15, s=0.3077, r=0.3307, floor=0.03289, cross=0.2004, up=1.57, down=6, k=1.301, lp0=828.2, lp1=6427, air=0.5684, alo=1500, ahi=1713, tilt=-1.086, low=3.602, hc=1.156e+04),
        dict(a=0.1656, s=0.2395, r=0.2257, floor=0.05956, cross=0.2667, up=1.772, down=1.591, k=0.3165, lp0=1062, lp1=2728, air=0.238, alo=436.2, ahi=3131, tilt=0.3428, low=1.719, hc=1.304e+04),
    ],
    'ignite': [   # each fitted to reference example(s): [0, 1, 2, 3, 4, 5, 6, 7]
        dict(len=1.12, start=0.307, rise=0.09379, over=0.1724, oa=0.3075, ow=0.1137, att=0.07351, steady=0.1226, settle=0.1676, hold=1.098, lp0=1488, lp1=5170, hiss=1.062, hlo=1926, hhi=7456, hdec=0.6685, snap=0.9604, tilt=0.3399, low=5.808, hc=7072),
    ],
}
# FITS END
LASERSWORD_SWING, LASERSWORD_IGNITE = 'A', 'A'          # the owner's choice, by ear on the files (round three)
LASERSWORD_HIT, LASERSWORD_IMPACT = '2', 'A'           # round four: the owner's final choice (2026-12-02): hit kind 2, deflect A
_beds = {}


def _smooth_noise(rng, n, fc, sr):
    """noise with nothing above fc, scaled to an rms of 1"""
    f = np.fft.rfftfreq(n, 1.0 / sr); X = np.fft.rfft(rng.standard_normal(n)) * (f < fc); X[0] = 0
    y = np.fft.irfft(X, n); return y / np.sqrt((y * y).mean() + 1e-20)


def _filter(y, sr, fn):
    """y through a zero-phase filter whose gain at f is fn(f)"""
    n = len(y); f = np.maximum(np.fft.rfftfreq(n, 1.0 / sr), 1e-3); return np.fft.irfft(np.fft.rfft(y) * fn(f), n)


def _lp(fc, order=4): return lambda f: 1.0 / np.sqrt(1 + (f / fc) ** (2 * order))
def _hp(fc, order=2): return lambda f: 1.0 / np.sqrt(1 + (fc / f) ** (2 * order))


def _soft_clip(y, drive, asym=.12):
    """a tube-like soft clip (a little asymmetric: some even harmonics) at twice the rate, filtered back down"""
    n = len(y); Y = np.fft.rfft(y); Y2 = np.zeros(n + 1, complex); Y2[:len(Y)] = Y
    y2 = np.fft.irfft(Y2, 2 * n) * 2; peak = max(np.abs(y2).max(), 1e-9); x = y2 / peak
    z = (np.tanh(drive * (x + asym)) - np.tanh(drive * asym)) / np.tanh(drive)
    Z = np.fft.rfft(z)[:len(Y)]; Z[-1] = 0
    return np.fft.irfft(Z, n) / 2 * 2


def _shape(y, sr, lp, presence):
    pf, pdb = presence; g = 10 ** (pdb / 20.0)
    bell = lambda f: 1 + (g - 1) * np.exp(-np.log2(f / pf) ** 2 / (2 * .7 ** 2))
    top = min(lp, .45 * sr)
    return _filter(y, sr, lambda f: _hp(60.)(f) * _lp(top)(f) * bell(f))


def _room(y, sr, rng, wet, rt):
    """a short small-room reverb: a few early reflections and a dense, darkening tail of length about rt (RT60)."""
    L = int(rt * 1.2 * sr); t = np.arange(L) / sr; ir = np.zeros(L)
    for d, g in ((.0031, .55), (.0053, .45), (.0079, .38), (.0113, .30), (.0147, .24), (.0193, .18)):
        ir[int(d * sr * (1 + rng.uniform(-.08, .08)))] += g * rng.choice([-1, 1])
    tail = rng.standard_normal(L) * np.exp(-6.9 * t / rt) * np.clip((t - .006) / .01, 0, 1) * .35
    ir += _filter(tail, sr, lambda f: _lp(4500., 2)(f) * _hp(120.)(f))
    ir /= np.sqrt((ir * ir).sum())
    m = len(y) + L; wetv = np.fft.irfft(np.fft.rfft(y, m) * np.fft.rfft(ir, m), m)
    return np.pad(y, (0, L)) * (1 - wet) + wetv * wet * 1.4


def _hum_bed(hum, sr, ch=0):
    """4 s of a candidate's hum bed at rate sr (any, also not whole), peak 1. Cached: the same bytes every time."""
    key = (hum, round(sr, 6), ch)
    if key in _beds: return _beds[key]
    h = LASERSWORD_HUMS[hum]; rng = np.random.default_rng([h['seed'], ch, int(round(sr))])
    n = int(4.0 * sr); t = np.arange(n) / sr; motor = np.zeros(n); top = min(h['lp'] * 1.25, .45 * sr)
    for v in range(h['voices']):
        f = h['f0'] * 2 ** (rng.uniform(-1, 1) * h['spread'] / 1200.0)
        wander = 1 + h['wander'] * np.clip(_smooth_noise(rng, n, 2.5, sr), -3, 3)
        ph = 2 * np.pi * np.cumsum(f * wander) / sr; K = int(top / (f * 1.01))
        k = np.arange(1, K + 1); amp = (1.0 / k ** h['tilt']) * (1 + h['odd'] * (k % 2)) * rng.uniform(.7, 1.3, K); phs = rng.uniform(0, 2 * np.pi, K)
        voice = np.zeros(n)
        for kk, a, p0 in zip(k, amp, phs): voice += a * np.sin(kk * ph + p0)
        motor += voice / np.abs(voice).max() * (1 + h['flutter'] * np.clip(_smooth_noise(rng, n, 7., sr), -3, 3))
    mph = 2 * np.pi * h['mains'] * t * (1 + .0005 * np.clip(_smooth_noise(rng, n, .5, sr), -3, 3))
    K = int(top / h['mains']); odd = sum(np.sin(k * mph) / k for k in range(1, K + 1, 2))
    rect = sum(np.cos(2 * k * mph) / (4 * k * k - 1) for k in range(1, K // 2 + 1))      # a rectified sine's series
    buzz = odd / np.abs(odd).max() * (1 - h['edge']) + rect / np.abs(rect).max() * h['edge']
    buzz *= 1 + .25 * np.clip(_smooth_noise(rng, n, 3., sr), -3, 3)                 # the cable's pick-up comes and goes
    y = motor / np.abs(motor).max() + h['buzz'] * buzz
    y = _shape(_soft_clip(y, h['drive']), sr, h['lp'], h['presence'])
    _beds[key] = y / np.abs(y).max(); return _beds[key]


def _read(bed, pos):
    """bed read at fractional sample positions"""
    return np.interp(pos, np.arange(len(bed)), bed)


def _crackle(rng, n, sr, rate, bands, q, broad=.35):
    """electrical arcing: impulses at `rate` per second (an array: it bursts and sputters), sizes heavy-tailed, through
    resonant band-passes (a spark gap's ring) and a little straight through, high-passed."""
    ev = rng.random(n) < rate / sr
    imp = np.where(ev, rng.standard_exponential(n) ** 1.7 * rng.choice([-1.0, 1.0], n), 0.0)
    fs = [fc * (1 + rng.uniform(-.06, .06)) for fc in bands if fc < .42 * sr]
    def H(f):
        h = broad * _hp(900., 2)(f) * _lp(.4 * sr, 2)(f)
        for i, fc in enumerate(fs): h = h + (1.0 / (1 + i * .25)) / np.abs(1 + 1j * q * (f / fc - fc / f))
        return h
    y = _filter(imp, sr, H); return y / max(np.abs(y).max(), 1e-9)


def _gate(rng, n, sr, on_ms, off_ms):
    """a random on/off gate (exponential lengths), slightly smoothed: the sputter of a dying arc"""
    g = np.zeros(n); i = 0; on = True
    while i < n:
        d = max(1, int(rng.exponential((on_ms if on else off_ms) / 1000.0) * sr)); g[i:i + d] = 1.0 if on else 0.0; i += d; on = not on
    k = np.hanning(max(3, int(.0015 * sr))); k /= k.sum(); return np.convolve(g, k, 'same')


def _finish(y, sr, peak, fade_in=.0015, fade_out=.03):
    """fades at both ends, the DC taken out with a smooth bump over the sound (so the ends stay silent), the peak set"""
    n = len(y); i = np.arange(n)
    y = y * np.minimum(1.0, i / max(1.0, fade_in * sr)) * np.clip((n - 1 - i) / (fade_out * sr), 0, 1) ** 1.5
    on = np.nonzero(np.abs(y) > 1e-9)[0]
    if len(on):
        bump = np.zeros(n); bump[on[0]:on[-1] + 1] = np.sin(np.linspace(0, np.pi, on[-1] + 1 - on[0])) ** 2
        y = y - bump * y.sum() / bump.sum()
    y[-1] = 0.0
    return y * peak / max(np.abs(y).max(), 1e-9)


def _tail(y, sr, rng, hum):
    """the candidate's room on a sound, with room for the tail"""
    wet, rt = LASERSWORD_HUMS[hum]['room']; return _room(y, sr, rng, wet, rt)


def _ignite_round2(ch=0, sr=48000):
    """the weapon coming out, float, as heard: the snap-hiss (a snap, the hum rising, overshooting and settling, hiss
    on the rise, then dying away). ch: 0 or 1, the two ears (a hair apart in the hum's part and the room)."""
    p = LASERSWORD_IGNITE_ROUND2; rng = np.random.default_rng([p['seed'], 0, ch])
    n = int(p['length'] * sr); t = np.arange(n) / sr
    oa, ow, ol = p['over']
    ratio = 1 + (p['start'] - 1) * np.exp(-t / p['rise']) + ol * np.exp(-((t - oa) / ow) ** 2)
    bed = _hum_bed(p['hum'], sr, ch); hum = _read(bed, rng.uniform(.3, 1.5) * sr + np.cumsum(ratio))
    opening = np.clip(t / (p['rise'] * 2.5), 0, 1)
    hum = _filter(hum, sr, _lp(700.)) * (1 - opening) + hum * opening
    env = np.clip(t / .035, 0, 1) ** 1.5 * (1 + .35 * np.exp(-((t - oa) / (ow * 1.4)) ** 2))
    env *= np.cos(np.clip((t - p['hold']) / (p['length'] - p['hold']), 0, 1) * np.pi / 2) ** 2
    rise = np.exp(-((t - p['rise'] * 1.2) / (p['rise'] * 1.3)) ** 2)
    hiss = _filter(rng.standard_normal(n), sr, lambda f: _hp(2500.)(f) * _lp(min(9000., .42 * sr))(f))
    hiss *= rise * (1 + .5 * np.clip(_smooth_noise(rng, n, 60., sr), -3, 3)) / max(np.abs(hiss).max(), 1e-9)
    snap = _crackle(rng, n, sr, 30000. * np.exp(-t / .006) + 1500. * p['crackle'] * rise, (1900., 3300., 5100., 7600.), 7.)
    thump = _filter(rng.standard_normal(n), sr, lambda f: _hp(40.)(f) * _lp(220.)(f)) * np.exp(-t / .03)
    y = hum * env + p['hiss'] * .5 * hiss + .9 * snap * (np.exp(-t / .02) + p['crackle'] * rise) + .4 * thump / max(np.abs(thump).max(), 1e-9)
    y = _tail(np.pad(y, (0, int(.02 * sr))), sr, rng, p['hum'])
    return _finish(y, sr, .90, fade_in=.0005, fade_out=.06)



def _smooth(x):
    x = np.clip(x, 0, 1); return x * x * (3 - 2 * x)


def _plateau(t, t0, a, s, r):
    return _smooth((t - t0) / max(a, 1e-3)) * (1 - _smooth((t - t0 - a - s) / max(r, 1e-3)))


def _eq(y, sr, tilt, low, hc, lc=40.):
    """a final tilt (dB per octave about 500 Hz), a low shelf (dB below 150 Hz), a high cut and a low cut"""
    def g(f):
        db = tilt * np.log2(f / 500.) + low / (1 + (f / 150.) ** 2)
        return 10 ** (db / 20.) * _lp(min(hc, .45 * sr), 3)(f) * _hp(lc, 2)(f)
    return _filter(y, sr, g)


def _bright_hum(hum, sr, gate, lo, hi):
    """hum whose low-pass opens with gate (0..1): a blend of a dark and a bright version"""
    dark, bright = _filter(hum, sr, _lp(lo, 2)), _filter(hum, sr, _lp(hi, 2))
    return dark + (bright - dark) * gate


def _noise(rng, n, sr, lo, hi):
    y = _filter(rng.standard_normal(n), sr, lambda f: _hp(lo, 2)(f) * _lp(min(hi, .45 * sr), 2)(f)); return y / (np.abs(y).max() + 1e-12)


def _m_swing(p, sr, rng, hum='A', start=None):
    pre, post = .08, .30
    dur = pre + p['a'] + p['s'] + p['r'] + post; n = int(dur * sr); t = np.arange(n) / sr; t0 = pre
    pl = _plateau(t, t0, p['a'], p['s'], p['r'])
    fl = p['floor'] * _smooth(t / pre) * (1 - _smooth((t - (dur - post * .8)) / (post * .8)))
    g = np.maximum(pl, fl)
    mid = t0 + p['a'] + p['s'] * p['cross']
    st = p['up'] * (1 - _smooth((t - t0) / (mid - t0))) - p['down'] * _smooth((t - mid) / (p['s'] * (1 - p['cross']) + p['r'] + 1e-3))
    ratio = 2 ** (st / 12.0)
    bed = _hum_bed(hum, sr); s0 = (rng.uniform(.3, 2.0) if start is None else start) * sr
    h = _read(bed, s0 + np.cumsum(ratio))
    h = _bright_hum(h, sr, pl ** p['k'], p['lp0'], p['lp1']) * g
    turb = 1 + .4 * np.clip(_smooth_noise(rng, n, 40., sr), -3, 3)
    air = _noise(rng, n, sr, p['alo'], p['ahi']) * pl ** 2 * turb * p['air']
    y = _eq(h + air, sr, p['tilt'], p['low'], p['hc'])
    return _finish(y, sr, .89, fade_in=.004, fade_out=.06)


def _m_hit(p, sr, rng, hum='A'):
    n = int(p['len'] * sr); t = np.arange(n) / sr
    env = np.exp(-t / p['d1']) * (1 - p['sus']) + p['sus'] * (1 - _smooth((t - p['hold']) / p['rel']))
    env *= _smooth(t / .003)
    ratio = 1 + (p['jump'] - 1) * np.exp(-t / p['jt'])
    h = _read(_hum_bed(hum, sr), rng.uniform(.3, 2.0) * sr + np.cumsum(ratio)) * env * p['hum']
    rate = p['rate'] * (np.exp(-t / p['d1']) * 2 + p['sus']) * (1 - _smooth((t - p['hold']) / p['rel']))
    cr = _crackle(rng, n, sr, rate, tuple(p['band'] * k for k in (1., 1.6, 2.5, 3.9)), p['q']) * p['crk']
    nz = _noise(rng, n, sr, p['nlo'], p['nhi']) * env * p['noise'] * (1 + .5 * np.clip(_smooth_noise(rng, n, 80., sr), -3, 3))
    thump = _noise(rng, n, sr, 35., 160.) * np.exp(-t / .05) * p['thump']
    y = _eq(h + cr * (env ** .5) + nz + thump, sr, p['tilt'], p['low'], p['hc'])
    y = _soft_clip(y, p['drive'], .05)
    return _finish(y, sr, .9, fade_in=.0005, fade_out=.06)


def _m_ignite(p, sr, rng, hum='A', ch=0):
    n = int(p['len'] * sr); t = np.arange(n) / sr
    ratio = 1 + (p['start'] - 1) * np.exp(-t / p['rise']) + p['over'] * np.exp(-((t - p['oa']) / p['ow']) ** 2)
    h = _read(_hum_bed(hum, sr, ch), rng.uniform(.3, 1.5) * sr + np.cumsum(ratio))
    peak = _smooth(t / p['att'])
    lvl = peak * (p['steady'] + (1 - p['steady']) * np.exp(-np.maximum(t - p['att'], 0) / p['settle']))
    lvl *= 1 - _smooth((t - p['hold']) / (p['len'] - p['hold']))
    h = _bright_hum(h, sr, np.clip(lvl * 1.2, 0, 1), p['lp0'], p['lp1']) * lvl
    hs = _noise(rng, n, sr, p['hlo'], p['hhi']) * p['hiss'] * peak * np.exp(-np.maximum(t - p['att'], 0) / p['hdec']) * (1 - _smooth((t - p['hold']) / (p['len'] - p['hold'])))
    hs *= 1 + .5 * np.clip(_smooth_noise(rng, n, 60., sr), -3, 3)
    snap = _crackle(rng, n, sr, 30000. * np.exp(-t / .008), (1900., 3300., 5100., 7600.), 7.) * p['snap'] * np.exp(-t / .03)
    y = _eq(h + hs + snap, sr, p['tilt'], p['low'], p['hc'])
    return _finish(y, sr, .9, fade_in=.0005, fade_out=.08)




def _cand(name, p):
    """a fitted take's parameters for candidate `name`: its tilt added, its pitch moves scaled"""
    c = LASERSWORD_CANDIDATES[name]; q = dict(p); q['tilt'] = q['tilt'] + c['tilt']
    for k in ('up', 'down'):
        if k in q: q[k] = q[k] * c['pitch']
    if 'jump' in q: q['jump'] = 1 + (q['jump'] - 1) * c['pitch']
    return q, c['hum']


def lasersword_swing_take(name, layer, variant, sr=48000, ch=0):
    """one take of a swing layer, float, as heard: 'blade' (takes 0..4 of the fits; always plays) or 'light' /
    'medium' / 'heavy' (takes 5..10, quieter; the game crossfades them by swing speed)."""
    fits = LASERSWORD_FITS['swing']
    if layer == 'blade': p, db = fits[variant % 5], 0.0
    else:
        db, air = LASERSWORD_SPEED_LAYERS[layer]; p = dict(fits[5 + variant % 6]); p['air'] = min(1.0, p['air'] * air)
    q, hum = _cand(name, p)
    y = _m_swing(q, sr, np.random.default_rng([0x5A3, ord(name), ['blade', 'light', 'medium', 'heavy'].index(layer), variant, ch]), hum)
    return y * 10 ** (db / 20.0)


# Round four (2026-12-01), the hit: the owner on round three, "the wrong part of the video for the hit". A hit is the
# blade striking an enemy, layered over the game's punch, in a strike run on the beat: it has to read in about a
# quarter of a second. Four kinds of reference moment are offered to the owner (hit_reference_choices.txt, beside the
# audition files); each kind's takes are the hit model held short (at most 0.45 s) and fitted to that kind's examples
# over their first 0.3 s, with the hum running before the onset subtracted. LASERSWORD_HIT names the kind a build uses.
# HITS BEGIN
LASERSWORD_HIT_KINDS = {
    '1': [   # fitted to the reference at 362.20, 360.19 s
        dict(len=0.2765, d1=0.01, sus=0.2155, hold=0.1458, rel=0.15, jump=1.486, jt=0.2183, hum=0.4055, rate=6542, band=930.6, q=2.532, crk=1.115, noise=0.6161, nlo=941.2, nhi=8979, thump=0.3561, tilt=0.5264, low=2.786, hc=1.175e+04, drive=2.862),
        dict(len=0.2957, d1=0.1187, sus=0.4, hold=0.1373, rel=0.1433, jump=1.094, jt=0.2927, hum=1.963, rate=1.128e+04, band=830.8, q=4.045, crk=1.043, noise=1.252, nlo=818.6, nhi=5124, thump=0.1386, tilt=1.79, low=4.459, hc=5137, drive=2.347),
    ],
    '2': [   # fitted to the reference at 345.00, 345.32, 330.50 s
        dict(len=0.4016, d1=0.1186, sus=0.09931, hold=0.08052, rel=0.08219, jump=1.113, jt=0.1592, hum=1.257, rate=300, band=2835, q=12, crk=0.2708, noise=0.9612, nlo=289.2, nhi=1.056e+04, thump=0.06396, tilt=-3.63, low=-8.812, hc=1.45e+04, drive=3.052),
        dict(len=0.3529, d1=0.1195, sus=0.4, hold=0.1421, rel=0.1428, jump=1.143, jt=0.05317, hum=0.2992, rate=3038, band=2094, q=8.03, crk=0.1659, noise=1.41, nlo=1300, nhi=1.2e+04, thump=0.2964, tilt=-2.435, low=6, hc=1.6e+04, drive=2.755),
        dict(len=0.3872, d1=0.1178, sus=0.3422, hold=0.1455, rel=0.03384, jump=1.068, jt=0.267, hum=1.218, rate=1494, band=1241, q=8.408, crk=1.216, noise=1.445, nlo=1826, nhi=1.165e+04, thump=1.019, tilt=-0.8015, low=6, hc=1.591e+04, drive=3.5),
    ],
    '3': [   # fitted to the reference at 297.43, 293.69, 346.56 s
        dict(len=0.3191, d1=0.1158, sus=0.01341, hold=0.1208, rel=0.1422, jump=1.316, jt=0.02, hum=0.9356, rate=1.129e+04, band=1290, q=6.956, crk=0.6046, noise=1.389, nlo=1939, nhi=9558, thump=1.354, tilt=-4.665, low=4.057, hc=4208, drive=2.09),
        dict(len=0.3942, d1=0.1195, sus=0.03105, hold=0.09153, rel=0.1259, jump=1.26, jt=0.02, hum=1.331, rate=444.7, band=3000, q=2.758, crk=0.9237, noise=0.1162, nlo=1569, nhi=1727, thump=1.136, tilt=-1.003, low=-3.247, hc=1.314e+04, drive=3.482),
        dict(len=0.3612, d1=0.1181, sus=0.007977, hold=0.03856, rel=0.1239, jump=1.174, jt=0.07485, hum=0.3748, rate=1.001e+04, band=2707, q=9.549, crk=0.644, noise=0.9615, nlo=999.7, nhi=9329, thump=0.08703, tilt=-4.693, low=4.651, hc=1.161e+04, drive=2.769),
    ],
    '4': [   # fitted to the reference at 341.13, 357.20, 357.75 s
        dict(len=0.3465, d1=0.1112, sus=0.2742, hold=0.1136, rel=0.15, jump=1.593, jt=0.2627, hum=2.405, rate=3157, band=2968, q=3.182, crk=0.878, noise=0.686, nlo=1517, nhi=1.078e+04, thump=1.183, tilt=-0.2111, low=3.369, hc=8817, drive=3.5),
        dict(len=0.3809, d1=0.12, sus=0.04464, hold=0.06567, rel=0.03328, jump=1.038, jt=0.3, hum=1.161, rate=2445, band=856.2, q=3.992, crk=1.357, noise=0.4338, nlo=2000, nhi=1.034e+04, thump=0.917, tilt=0.02763, low=3.603, hc=5392, drive=1.857),
        dict(len=0.4375, d1=0.1197, sus=0.01636, hold=0.07705, rel=0.07659, jump=1, jt=0.2608, hum=2.268, rate=9257, band=1158, q=11.69, crk=1.5, noise=1.219, nlo=612.8, nhi=1.121e+04, thump=0.008356, tilt=-2.759, low=3.289, hc=7035, drive=2.806),
    ],
}
# HITS END


def lasersword_hit_take(name, variant, sr=48000):
    """one hit, float, as heard: kind `name` ('1'..'4'), take `variant` (the three samples cycle through its takes)."""
    fits = LASERSWORD_HIT_KINDS[name]
    return _m_hit(dict(fits[variant % len(fits)]), sr, np.random.default_rng([0x417, ord(name), variant]), 'A')


def lasersword_ignite_take(name, ch=0, sr=48000):
    """the weapon coming out, float, as heard: the snap-hiss. Candidate B is round two's A, as the owner heard it."""
    if name == 'B': return _ignite_round2(ch, sr)
    q, hum = _cand(name, LASERSWORD_FITS['ignite'][0])
    return _m_ignite(q, sr, np.random.default_rng([0x1A6, ord(name), ch]), hum, ch)


# Round four (2026-12-01), the deflection: the owner on round three, "way too buzzy … the real effect is more like a pew,
# a single deflection". So one clean, short shot turned back and nothing under it: a sharp transient and a single
# pitched ricochet tone falling fast, with a brief tail; no sizzle, no hum, one tone. The four takes are four single
# deflections of the reference, measured as ridges standing 15..30 dB over its bed (their start and end pitch and
# length, the longest held to 0.24 s; the bed is the video's own, not part of a deflection): (start Hz, end Hz, length s).
LASERSWORD_PEWS = [(4750., 2500., .16), (3200., 1600., .12), (5300., 3000., .24), (5400., 3500., .14)]
# per candidate: pitch factor, length factor, transient level, harmonic richness, a little bolt-like wobble
LASERSWORD_PEW_CANDIDATES = {'A': dict(pitch=1.0, length=1.0, snap=.55, rich=.25, wobble=0.0),
                             'B': dict(pitch=.8, length=1.15, snap=.35, rich=.15, wobble=0.0),
                             'C': dict(pitch=1.15, length=.9, snap=.8, rich=.4, wobble=.012)}


def lasersword_impact_take(name, variant, sr=48000):
    """a shot turned back, float, as heard: a click and one falling tone, under 0.4 s (round four)."""
    c = LASERSWORD_PEW_CANDIDATES[name]; f0, f1, dur = LASERSWORD_PEWS[variant % len(LASERSWORD_PEWS)]
    rng = np.random.default_rng([0x9E3, ord(name), variant])
    f0, f1, dur = f0 * c['pitch'], f1 * c['pitch'], dur * c['length']
    n = int((dur + .07) * sr); t = np.arange(n) / sr
    u = np.clip(t / dur, 0, 1); f = f0 * (f1 / f0) ** (u ** .7)                       # falls fast, then slower
    f *= 1 + c['wobble'] * np.sin(2 * np.pi * 70 * t)
    ph = 2 * np.pi * np.cumsum(f) / sr
    tone = np.sin(ph) + c['rich'] * np.sin(2 * ph + .4) + c['rich'] * .3 * np.sin(3 * ph + 1.1)
    tone = np.where(3 * f < .45 * sr, tone, np.sin(ph))
    env = _smooth(t / .002) * np.exp(-t / (dur * .8)) * (1 - _smooth((t - dur * .7) / (dur * .3 + .07)))
    click = _filter(rng.standard_normal(n), sr, lambda fr: _hp(1500.)(fr) * _lp(min(12000., .42 * sr))(fr)) * np.exp(-t / .003)
    click /= max(np.abs(click).max(), 1e-9)
    y = tone * env + c['snap'] * click
    y = _room(y, sr, rng, .08, .08)[:n]                 # a touch of room, cut at the tone's end
    return _finish(y, sr, .88, fade_in=.0003, fade_out=.03)


def _stored_rate(layer, sr):
    """the rate a sample is rendered at so that the game's own pitch on its layer gives the designed sound back"""
    return sr * 2 ** (LASERSWORD_GAME_CENTS[layer] / 1200.0)


def make_lasersword(event, name):
    """a synthesiser (pw_gun's sense) for one of the Laser Sword's events: 'swing', 'hit', 'swap' or 'impact'. Its
    samples are the takes above rendered at _stored_rate: lower by the game's pitch on their layer."""
    def synth(layer, variant, channels, sr=48000):
        vr = _stored_rate(layer, sr)
        if event == 'swing':
            g = 10 ** (LASERSWORD_STORE_DB.get(layer, 0.0) / 20.0)
            return _pcm([g * lasersword_swing_take(name, layer, variant, vr, ch) for ch in range(channels)])
        if event == 'hit':
            assert layer == 'hit'; x = lasersword_hit_take(name, variant, vr)
        elif event == 'swap':          # the mono sample ('click', 0 dB) is the ignition; the stereo one ('ignite', -16 dB) its halo
            assert layer in ('ignite', 'click')
            if layer == 'ignite': return _pcm([lasersword_ignite_take(name, ch, vr) for ch in range(channels)])
            x = lasersword_ignite_take(name, 0, vr)
        else:
            assert event == 'impact' and layer == 'impact'; x = lasersword_impact_take(name, variant, vr)
        return _pcm([x] * channels)
    return synth


synth_lasersword_swing = make_lasersword('swing', LASERSWORD_SWING)
synth_lasersword_hit = make_lasersword('hit', LASERSWORD_HIT)
synth_lasersword_swap = make_lasersword('swap', LASERSWORD_IGNITE)
synth_lasersword_impact = make_lasersword('impact', LASERSWORD_IMPACT)
