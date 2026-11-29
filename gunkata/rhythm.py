"""Measure musical attacks and energy separately from the estimated beat grid."""
from bisect import bisect_left, bisect_right
import json
from math import isfinite

from .audio import AudioError, INPUT_OPTIONS, MAX_SECONDS, _ffmpeg, analyze_audio

BANDS = (("bass", 42, 120), ("mid", 120, 1400), ("bright", 1400, 8200))
RATE = 22050
FRAME = 1024
HOP = 110


def _band_energy(samples, np):
    padded = np.pad(samples, (FRAME // 2, FRAME // 2))
    frames = np.lib.stride_tricks.sliding_window_view(padded, FRAME)[::HOP]
    weights = np.hanning(FRAME)
    freqs = np.fft.rfftfreq(FRAME, 1 / RATE)
    bins = [(freqs >= low) & (freqs < high) for _, low, high in BANDS]
    energies = np.empty((len(frames), len(BANDS)))
    for start in range(0, len(frames), 512):
        spectrum = abs(np.fft.rfft(frames[start:start + 512] * weights)) ** 2
        energies[start:start + len(spectrum)] = np.sqrt(
            np.stack([spectrum[:, mask].sum(axis=1) for mask in bins], axis=1)
        ) / weights.sum()
    return energies


def _onsets(energies, np):
    flux = np.maximum(np.diff(np.log1p(1500 * energies), axis=0, prepend=0), 0)
    for index in range(len(BANDS)):
        flux[:, index] = np.convolve(flux[:, index], [.19, .62, .19], mode="same")
    baseline = np.maximum(.012, np.quantile(flux, .95, axis=0))
    relative = flux / baseline
    neighborhoods = np.lib.stride_tricks.sliding_window_view(relative, 13, axis=0)
    peaks = np.argwhere((neighborhoods[:, :, 6] >= 1.0) &
                        (neighborhoods[:, :, 6] == neighborhoods.max(axis=2)))
    groups = []
    for frame, band in peaks:
        frame += 6
        if not groups or frame - groups[-1][0][0] > 6:
            groups.append([])
        groups[-1].append((frame, band))
    result = []
    for group in groups:
        frame = int(round(np.median([index for index, _ in group])))
        strengths = {BANDS[band][0]: round(float(relative[index, band]), 2) for index, band in group}
        result.append({"at": round(frame * HOP / RATE, 3), **strengths})
    return result


def _beat_file(path, duration):
    """Read the two-column time and beat-type TSV written by Beat This!."""
    result = []
    with path.open(encoding="utf-8") as stream:
        for line_number, line in enumerate(stream, 1):
            if not line.strip() or line.lstrip().startswith("#"):
                continue
            try:
                seconds, position = line.split()
                at, index = float(seconds), int(position)
                if (not 0 <= at <= duration + .025 or index < 1 or
                        (result and at <= result[-1]["at"])):
                    raise ValueError
            except ValueError:
                raise AudioError(f"Beat file line {line_number} needs increasing seconds and a positive beat index.")
            result.append({"at": at, "downbeat": index == 1})
    if not result:
        raise AudioError("No beats found in the supplied beat file.")
    return result


def measure_rhythm(path, *, bpm=None, offset=None, beat_file=None):
    """Describe a recording as data that an editor or authoring model can use."""
    try:
        import numpy as np
    except ImportError:
        raise AudioError("Install NumPy to analyze musical attacks (python3 -m pip install numpy).")
    analysis = analyze_audio(path)
    bpm = analysis.bpm if bpm is None else bpm
    offset = analysis.offset if offset is None else offset
    if not (isfinite(bpm) and 20 <= bpm <= 320 and 0 <= offset < analysis.duration):
        raise AudioError("Use a BPM from 20 to 320 and a nonnegative offset within the recording.")
    raw = _ffmpeg(*INPUT_OPTIONS, "-i", path, "-map", "0:a:0", "-vn", "-t", MAX_SECONDS,
                  "-ac", 1, "-ar", RATE, "-f", "f32le", "pipe:1")
    energies = _band_energy(np.frombuffer(raw, dtype="<f4"), np)
    onsets = [entry for entry in _onsets(energies, np) if entry["at"] < analysis.duration]
    levels = np.maximum(1e-5, np.quantile(energies, .90, axis=0))
    width = round(2 * RATE / HOP)
    windows = []
    for start in range(0, len(energies), width):
        at = start * HOP / RATE
        if at >= analysis.duration:
            break
        energy = np.sqrt(np.mean(energies[start:start + width] ** 2, axis=0)) / levels
        windows.append({"start": round(at, 3),
                        "end": round(min(analysis.duration, (start + width) * HOP / RATE), 3),
                        **{name: round(float(value), 3) for (name, _, _), value in zip(BANDS, energy)}})
    doc = {"version": 1, "duration": analysis.duration,
           "grid": {"bpm": bpm, "offset": offset, "confidence": analysis.confidence},
           "onsets": onsets, "energy_windows": windows}
    if beat_file:
        doc["beat_track"] = _beat_file(beat_file, analysis.duration)
    return doc


def compare_actions(path, draft, tolerance=.055):
    """Report the proximity of intended action times to observed attacks."""
    with path.open(encoding="utf-8") as stream:
        try:
            rhythm = json.load(stream)
            duration = rhythm["duration"]
            if (rhythm["version"] != 1 or type(duration) not in (int, float) or not isfinite(duration)):
                raise ValueError
            onsets = sorted(row["at"] for row in rhythm["onsets"])
            if not all(type(at) in (int, float) and isfinite(at) and 0 <= at < duration for at in onsets):
                raise ValueError
        except (KeyError, TypeError, ValueError):
            raise AudioError("Use the JSON file written by gunkata rhythm.")
    if abs(duration - draft["duration"]) > .05:
        raise AudioError("Rhythm analysis and chart use different recording lengths.")
    off_attack = []
    for event in draft["events"]:
        at = event["impact_time"]
        nearest = bisect_left(onsets, at)
        options = onsets[max(nearest - 1, 0):nearest + 1]
        if not options or min(abs(at - option) for option in options) > tolerance:
            off_attack.append(at)
    return len(draft["events"]) - len(off_attack), sorted(off_attack)


def peak_in_window(times, seconds):
    """Count the largest number of sorted timestamps in a half-open window."""
    end = 0
    peak = 0
    for start, at in enumerate(times):
        while end < len(times) and times[end] < at + seconds:
            end += 1
        peak = max(peak, end - start)
    return peak


def planned_pacing(draft, window=8):
    """Compare intended action timing and whole-body recovery across phrases."""
    shots, whips, movement = [], [], []
    for event in draft["events"]:
        if event["kind"] != "target":
            movement.append(event["impact_time"])
        elif "hand" in event:
            whips.append(event["impact_time"])
        else:
            shots.append(event["impact_time"])
    shots.sort()
    whips.sort()
    movement.sort()
    attacks = sorted(shots + whips)
    bounds = [0, *movement, draft["duration"]]
    rest_start, rest_end = max(zip(bounds, bounds[1:]), key=lambda gap: gap[1] - gap[0])
    return {
        "window": window,
        "peak_attacks": peak_in_window(attacks, window),
        "peak_movement": peak_in_window(movement, window),
        "movement_rest": (rest_start, rest_end),
        "attacks_during_rest": bisect_left(attacks, rest_end) - bisect_right(attacks, rest_start),
        "sections": [
            (section["name"],
             *(bisect_left(times, section["end"]) - bisect_left(times, section["start"])
               for times in (shots, whips, movement)))
            for section in draft["phases"]
        ],
    }
