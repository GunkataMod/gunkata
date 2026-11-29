"""An original procedural synth score for Gunkata's 96-second cinematic scene."""
from array import array
from functools import lru_cache
import math
from pathlib import Path
import random
import sys
import wave

CINEMATIC_BPM = 120
CINEMATIC_DURATION = 96
SAMPLE_RATE = 44100
BEAT = 60 / CINEMATIC_BPM
BAR = 4 * BEAT
TAU = 2 * math.pi

# Voicings favor the open fifth and octave. The last harmony adds chromatic tension.
HARMONY = (
    (38, (50, 57, 60, 64)),
    (34, (46, 53, 57, 60)),
    (43, (50, 55, 58, 62)),
    (33, (45, 52, 55, 61)),
)
MOTIF = ((0, 74, 0.68), (0.75, 69, 0.21), (1.25, 72, 0.23),
         (2, 76, 0.47), (2.75, 77, 0.22), (3.5, 73, 0.23))


def _frequency(note):
    return 440 * 2 ** ((note - 69) / 12)


@lru_cache(maxsize=160)
def _voice(note, seconds, mode):
    """Render a single enveloped, band-limited oscillator voice."""
    step = TAU * _frequency(note) / SAMPLE_RATE
    size = round(seconds * SAMPLE_RATE)
    output = array('f')
    append = output.append
    sin, exp = math.sin, math.exp
    if mode == 'pad':
        for index in range(size):
            age = index / SAMPLE_RATE
            angle = index * step
            envelope = min(1, age * 5, (seconds - age) * 3.5)
            shimmer = 0.7 + 0.3 * sin(age * 3.7)
            tone = sin(angle) + 0.24 * (sin(angle * 1.003) + sin(angle * 0.996))
            tone += shimmer * (0.15 * sin(2 * angle + 0.7) + 0.09 * sin(3 * angle))
            append(0.59 * envelope * tone)
    elif mode == 'bass':
        for index in range(size):
            age = index / SAMPLE_RATE
            angle = index * step
            envelope = min(1, age * 180, (seconds - age) * 33)
            upper = exp(-age * 10)
            tone = sin(angle) + 0.20 * sin(2 * angle)
            tone += upper * (0.28 * sin(3 * angle) + 0.15 * sin(4 * angle) + 0.11 * sin(5 * angle))
            append(0.64 * envelope * tone)
    else:
        for index in range(size):
            age = index / SAMPLE_RATE
            angle = index * step
            envelope = min(1, age * 140, (seconds - age) * 9) * exp(-age * 2.1)
            if mode == 'bell':
                tone = sin(angle + exp(-age * 7) * sin(angle * 1.498))
                tone += 0.24 * exp(-age * 10) * sin(angle * 2.502)
            else:
                tone = sin(angle * 1.003) + 0.36 * sin(angle * 0.996 + 0.2)
                tone += 0.20 * sin(2 * angle + 1.0) + 0.10 * sin(3 * angle + 1.9)
            append(0.69 * envelope * tone)
    return output


@lru_cache(maxsize=24)
def _drum(instrument, variation=0):
    instrument_info = {
        'kick': (0.38, 10), 'clap': (0.22, 11), 'hat': (0.12, 12),
        'tom': (0.34, 13), 'impact': (1.2, 14), 'riser': (2.0, 15),
        'crash': (1.2, 16),
    }
    seconds, seed = instrument_info[instrument]
    rng = random.Random(seed + variation * 100)
    output = array('f')
    append = output.append
    smooth = slower = 0
    sin, exp = math.sin, math.exp
    for index in range(round(seconds * SAMPLE_RATE)):
        age = index / SAMPLE_RATE
        noise = rng.uniform(-1, 1)
        smooth += (noise - smooth) * 0.24
        slower += (noise - slower) * 0.035
        high = noise - slower
        band = smooth - slower
        if instrument == 'kick':
            body = sin(TAU * (45 * age + 2.4 * (1 - exp(-48 * age)))) * exp(-age * 12)
            tone = body + 0.12 * high * exp(-age * 140)
        elif instrument == 'clap':
            burst = sum(exp(-(age - attack) * 150) for attack in (0, 0.009, 0.019) if age >= attack)
            tone = (0.70 * band + 0.20 * high) * (burst + 0.72 * exp(-age * 29))
            tone += 0.14 * sin(TAU * 181 * age) * exp(-age * 45)
        elif instrument == 'hat':
            metal = sin(TAU * 3907 * age) * sin(TAU * 5303 * age)
            tone = (0.76 * high + 0.24 * metal) * exp(-age * (36 if variation else 62))
        elif instrument == 'tom':
            tone = sin(TAU * ((88 + variation * 26) * age + 1.4 * (1 - exp(-30 * age))))
            tone = (0.82 * tone + 0.13 * band) * exp(-age * 15)
        elif instrument == 'impact':
            tone = 0.72 * sin(TAU * (37 * age + 1.6 * (1 - exp(-19 * age)))) * exp(-age * 7)
            tone += (0.54 * band + 0.10 * high) * exp(-age * 4)
        elif instrument == 'riser':
            progress = age / seconds
            tone = (0.50 * high + 0.33 * sin(TAU * (90 * age + 36 * age ** 3))) * progress ** 2
        else:
            tone = (0.62 * high + 0.46 * band) * exp(-age * 4)
        append(tone * min(1, age * 1500, (seconds - age) * 45))
    return output


def _mix(stereo, sample, seconds, level, pan=0):
    start = round(seconds * SAMPLE_RATE)
    angle = (pan + 1) * math.pi / 4
    left_gain, right_gain = level * math.cos(angle), level * math.sin(angle)
    left, right = stereo
    for index in range(min(len(sample), len(left) - start)):
        value = sample[index]
        left[start + index] += left_gain * value
        right[start + index] += right_gain * value


def _compose(stereo, *, siege=False):
    def drum(name, time, level, pan=0, variation=0):
        _mix(stereo, _drum(name, variation), time, level, pan)

    def note(pitch, time, seconds, level, mode, pan=0):
        _mix(stereo, _voice(pitch, seconds, mode), time, level, pan)

    iron_harmony = (
        (35, (47, 54, 57, 61)), (32, (44, 51, 55, 59)),
        (40, (47, 52, 55, 59)), (33, (45, 52, 57, 62)),
    )
    march = ((0, 59, 0.77), (1.5, 54, 0.32), (2.5, 56, 0.32), (3.25, 53, 0.30))
    progression = iron_harmony if siege else HARMONY
    phrase = march if siege else MOTIF

    for bar in range(48):
        time = bar * BAR
        root, chord = progression[(bar // 2) % len(progression)]
        if bar >= 44:
            root, chord = progression[0 if bar >= 46 else 3]
        if bar % 2 == 0:
            if bar < 8 or 24 <= bar < 32:
                pad_gain = 0.105
            else:
                pad_gain = 0.087 if bar < 32 else 0.107
            # Let the arrangement cut cleanly at 16, 48, and 64 seconds.
            for pitch, pan in zip(chord, (-0.7, 0.55, -0.44, 0.76)):
                note(pitch, time + 0.02, 3.96, pad_gain, 'pad', pan)
            if bar < 8 or 24 <= bar < 32:
                note(root, time + 0.03, 3.95, 0.150, 'pad')

        if bar < 8:  # Arrival
            if bar in (0, 4):
                drum('impact', time, 0.38)
            if bar >= 2:
                for beat in (0, 2.5):
                    drum('kick', time + beat * BEAT, 0.24 if bar < 6 else 0.32)
            if bar in (1, 3, 5, 7):
                for beat, pitch, length in phrase[:3]:
                    at = time + beat * BEAT
                    note(pitch, at, length, 0.14, 'bell', -0.43)
                    note(pitch, at + 0.375, length, 0.053, 'bell', 0.52)
            if bar == 7:
                drum('riser', time, 0.38)
        elif bar < 24 or 32 <= bar < 47:  # Pursuit and finale
            finale = bar >= 32
            for beat in range(4):
                at = time + beat * BEAT
                drum('kick', at, 0.72 if finale else 0.64)
                if beat in (1, 3):
                    drum('clap', at, 0.41 if finale else 0.34, 0.08)
                drum('hat', at + 0.5 * BEAT, 0.21 if finale else 0.15,
                     0.32 if beat % 2 else -0.4, variation=beat % 2)
                if finale or (bar >= 16 and beat == 3):
                    drum('hat', at + 0.75 * BEAT, 0.07, 0.55, variation=1)
            runs = ((0.5, 0), (1, 0), (1.5, 12), (2.25, 0), (3, 7), (3.5, 0))
            for beat, interval in runs:
                note(root + interval, time + beat * BEAT + 0.025, 0.18, 0.30, 'bass')
            if finale or bar in (11, 15, 19, 23):
                melody = phrase if bar % 2 == 0 or not finale else phrase[2:]
                for beat, pitch, length in melody:
                    at = time + beat * BEAT
                    note(pitch, at, length, 0.20 if finale else 0.13,
                         'lead' if finale else 'bell', -0.24)
                    note(pitch if finale else pitch + 12, at + 0.1875, length,
                         0.064, 'bell', 0.63)
                    if finale and bar >= 40:
                        note(pitch - 12, at, length, 0.082, 'lead', 0.44)
            if siege:
                for beat in (0, 1.75, 3):
                    drum('tom', time + beat * BEAT, 0.30, -0.24, variation=int(beat == 3))
                if bar % 2 == 0:
                    drum('impact', time, 0.24, 0.18)
            if bar in (8, 16, 32, 40, 44):
                drum('crash', time, 0.31, -0.35)
            if bar == 32:
                drum('impact', time, 0.43)
            if bar % 4 == 3:
                for beat in (3, 3.5, 3.75):
                    drum('tom', time + beat * BEAT, 0.21, -0.2, variation=int(beat != 3))
        elif bar < 32:  # Blackout
            if bar == 24:
                drum('impact', time, 0.61)
            if bar >= 25:
                drum('kick', time, 0.41)
                drum('tom', time + 2 * BEAT, 0.24, -0.4)
            if bar >= 28:
                drum('kick', time + 3 * BEAT, 0.39)
                note(root + 24, time + BEAT, 0.48, 0.13, 'bell', 0.52)
            if bar == 31:
                drum('riser', time, 0.60)
                for beat in (1, 2, 2.5, 3, 3.5, 3.75):
                    drum('tom', time + beat * BEAT, 0.29, 0.1, variation=int(beat >= 2.5))
        else:  # Final hit and tail
            drum('kick', time, 0.72)
            drum('impact', time, 0.49)
            drum('crash', time, 0.34, 0.36)
            note(root, time, 1.5, 0.28, 'bass')
            note(root + 36, time, 1.7, 0.22, 'lead', -0.15)
            note(root + 43, time + 0.375, 1.35, 0.083, 'bell', 0.56)


def write_cinematic_score(path, *, siege=False):
    """Write an original stereo, 16-bit PCM WAV with a 120 BPM beat grid."""
    size = CINEMATIC_DURATION * SAMPLE_RATE
    stereo = array('f', [0]) * size, array('f', [0]) * size
    _compose(stereo, siege=siege)
    maximum = max(max(abs(value) for value in channel) for channel in stereo)
    normalize = min(1.32, 0.96 / maximum)
    pcm = array('h')
    extend = pcm.extend
    tanh = math.tanh
    tail = int(SAMPLE_RATE * 0.8)
    for index, (left, right) in enumerate(zip(*stereo)):
        gain = normalize * min(1, (size - index - 1) / tail)
        extend((round(29900 * tanh(left * gain * 1.54)),
                round(29900 * tanh(right * gain * 1.54))))
    if sys.byteorder != 'little':
        pcm.byteswap()
    with Path(path).open('xb') as file:
        with wave.open(file, 'wb') as output:
            output.setparams((2, 2, SAMPLE_RATE, 0, 'NONE', 'not compressed'))
            output.writeframes(pcm.tobytes())
