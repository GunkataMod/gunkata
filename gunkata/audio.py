"""Analyze local audio and create the original Gunkata practice loop."""

from array import array
from dataclasses import dataclass
from pathlib import Path
import math
import shutil
import subprocess
import sys
import tempfile
import wave

SAMPLE_RATE = 8000
MAX_SECONDS = 900
HOP = 80
INPUT_OPTIONS = ("-protocol_whitelist", "file,pipe", "-format_whitelist",
                 "mp3,wav,ogg,mov,mp4,m4a,3gp,3g2,mj2,flac,aiff,aac,matroska,webm")


class AudioError(ValueError):
    pass


@dataclass(frozen=True)
class AudioAnalysis:
    duration: float
    bpm: float
    offset: float
    confidence: str
    waveform: list


def _ffmpeg(*args, stdout=subprocess.PIPE):
    executable = shutil.which("ffmpeg")
    if executable is None:
        raise AudioError("Install FFmpeg and relaunch Gunkata to open audio files.")
    try:
        result = subprocess.run(
            [executable, "-nostdin", "-hide_banner", "-loglevel", "error", *map(str, args)],
            stdout=stdout, stderr=subprocess.PIPE, timeout=120,
        )
    except subprocess.TimeoutExpired as exc:
        raise AudioError("Audio processing took too long. Try a shorter track.") from exc
    if result.returncode:
        raise AudioError("FFmpeg could not read or encode this audio. Try an ordinary MP3, WAV, or Ogg file.")
    return result.stdout


def analyze_audio(path):
    raw = _ffmpeg(*INPUT_OPTIONS, "-i", path, "-map", "0:a:0",
                  "-t", MAX_SECONDS + 1, "-vn", "-ac", 1, "-ar", SAMPLE_RATE,
                  "-f", "s16le", "pipe:1")
    samples = array("h", raw)
    if sys.byteorder != "little":
        samples.byteswap()
    duration = len(samples) / SAMPLE_RATE
    if not 12 <= duration <= MAX_SECONDS:
        raise AudioError("Choose an audio track between 12 seconds and 15 minutes.")

    envelopes = []
    previous_sample = previous_level = 0
    for start in range(0, len(samples), HOP):
        power = edge = 0
        for sample in samples[start:start + HOP]:
            power += abs(sample)
            edge += abs(sample - previous_sample)
            previous_sample = sample
        level = math.log1p((power + 0.65 * edge) / HOP)
        envelopes.append(max(0.0, level - previous_level))
        previous_level = level

    # Compare onset strength with delayed copies. A weak prior breaks slow/fast ties.
    # Downsample the score to a 20 ms grid to keep long songs inexpensive.
    onsets = [max(envelopes[i:i + 2]) for i in range(0, len(envelopes), 2)]
    frame = 2 * HOP / SAMPLE_RATE
    mean = sum(onsets) / len(onsets)
    onsets = [max(0.0, value - mean) for value in onsets]
    power = sum(value * value for value in onsets)
    scores = {}
    if power > 1e-6:
        for lag in range(15, 65):
            bpm = 60 / (lag * frame)
            direct = sum(a * b for a, b in zip(onsets, onsets[lag:])) / power
            double = sum(a * b for a, b in zip(onsets, onsets[2 * lag:])) / power
            prior = 1.0 - 0.12 * abs(math.log2(bpm / 120))
            scores[lag] = (direct + 0.35 * double) * prior

    lag = max(scores, key=scores.get) if scores else 25
    confidence = "estimated" if scores.get(lag, 0) >= 0.36 else "low"
    delta = 0
    if lag - 1 in scores and lag + 1 in scores:
        before, peak, after = (scores[i] for i in (lag - 1, lag, lag + 1))
        denominator = 2 * (before - 2 * peak + after)
        if denominator < 0:
            delta = (before - after) / denominator
    period = (lag + delta) * frame

    # Find a phase near the start, where accumulated tempo error is smallest.
    phase = [0.0] * lag
    for index, value in enumerate(onsets[:min(len(onsets), 1200)]):
        phase[round((index * frame % period) / period * lag) % lag] += value
    strongest = max(range(lag), key=phase.__getitem__)
    offset = strongest * period / lag
    bin_size = math.ceil(len(samples) / 320)
    waveform = [round(max(abs(s) for s in samples[i:i + bin_size]) / 32768, 3)
                for i in range(0, len(samples), bin_size)]
    return AudioAnalysis(round(duration, 3), round(60 / period, 2),
                         round(offset, 3), confidence, waveform)


def cut_short(source, output, ends, fade=1.2):
    """Write `source` up to `ends` seconds as a WAV, faded out over its last `fade` seconds: the song of a level that
    ends before its recording does (Level.ends)."""
    _ffmpeg("-y", *INPUT_OPTIONS, "-i", source, "-map", "0:a:0", "-t", f"{ends:.3f}", "-af",
            f"afade=t=out:st={max(ends - fade, 0):.3f}:d={fade}", "-map_metadata", "-1", "-vn", "-ar", 48000, "-ac", 2,
            "-c:a", "pcm_s16le", output, stdout=subprocess.DEVNULL)


def convert_to_ogg(source, output):
    options = ("-y", *INPUT_OPTIONS, "-i", source, "-map", "0:a:0", "-t", MAX_SECONDS,
               "-map_metadata", "-1", "-vn", "-ar", 48000, "-ac", 2)
    try:
        _ffmpeg(*options, "-c:a", "libvorbis", "-q:a", 5, output, stdout=subprocess.DEVNULL)
    except AudioError:
        # Some FFmpeg builds only ship the built-in stereo encoder.
        _ffmpeg(*options, "-c:a", "vorbis", "-strict", "experimental", "-q:a", 5,
                output, stdout=subprocess.DEVNULL)


DEMO_DURATION = 32
DEMO_BPM = 120


def make_demo(path):
    """Write an original 16-bar synth loop without external samples."""
    path = Path(path)
    sample_rate = 22050
    samples = array("h")
    bass_notes = (55, 55, 65.406, 49, 55, 73.416, 65.406, 49)
    for index in range(DEMO_DURATION * sample_rate):
        time = index / sample_rate
        beat = int(time * 2)
        age = time % 0.5
        hat_age = time % 0.25
        kick = math.sin(2 * math.pi * (52 * age + 2.1 * (1 - math.exp(-28 * age))))
        kick *= math.exp(-age * 23) * min(1, age * 600)
        frequency = bass_notes[(beat // 2) % len(bass_notes)]
        bass = (math.sin(2 * math.pi * frequency * time) +
                0.28 * math.sin(4 * math.pi * frequency * time))
        bass *= math.exp(-age * 5) * min(1, age * 110)
        hat = math.sin(index * 1.57) * math.sin(index * 2.26) * math.exp(-hat_age * 85)
        voice = 0.48 * kick + 0.24 * bass + 0.07 * hat
        if 8 <= time < 28:
            step = (1, 1.5, 2, 1.25)[int(time * 4) % 4]
            voice += 0.075 * math.sin(2 * math.pi * 220 * step * time) * math.exp(-hat_age * 18)
        samples.append(round(32767 * voice * min(1, (DEMO_DURATION - time) * 5)))
    if sys.byteorder != "little":
        samples.byteswap()
    with path.open("xb") as destination:
        with wave.open(destination, "wb") as track:
            track.setparams((1, 2, sample_rate, 0, "NONE", "not compressed"))
            track.writeframes(samples.tobytes())


def make_demo_ogg(output):
    with tempfile.TemporaryDirectory(prefix="gunkata-audio-") as folder:
        wav = Path(folder) / "practice.wav"
        make_demo(wav)
        convert_to_ogg(wav, output)
