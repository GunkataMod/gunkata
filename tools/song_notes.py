"""The music of one recording as note events: drum hits by class, notes per instrument, sung syllables, beats.

    VENV/bin/python tools/song_notes.py "song.mp3" --stems local-scenes/separated/htdemucs_6s/song -o local-scenes/song.notes.json

It is the note-level layer under `tools/score_sheet.py`, which prints a song bar by bar with these layers (and a
chart beside them) so a chart can be written against what is actually played: which drum, which note of which
riff, which syllable. docs/patterns.md, "Hearing a song at note level", says what each layer is good for.

The stems are demucs's six-stem model for the same file (drums, bass, guitar, piano, other, vocals):

    python3 -m demucs -n htdemucs_6s -o local-scenes/separated "song.mp3"

The four-stem model (htdemucs) works too; guitar and piano are then inside `other`.

Each layer uses the best tool that is installed and falls back to a plain detector, and the output says which was
used (`tool` fields). The tools, all from PyPI or GitHub, in one Python 3.12 venv:

    python3.12 -m venv ~/.gunkata/hear-venv
    ~/.gunkata/hear-venv/bin/pip install torch torchaudio numpy scipy soundfile librosa faster-whisper onnxruntime
    ~/.gunkata/hear-venv/bin/pip install "git+https://github.com/xavriley/ADTOF-pytorch"   # drum transcription
    ~/.gunkata/hear-venv/bin/pip install "git+https://github.com/CPJKU/beat_this"          # beats and downbeats
    ~/.gunkata/hear-venv/bin/pip install --no-deps basic-pitch                              # notes (ONNX model)

| layer | best tool | fallback |
| --- | --- | --- |
| drums: kick, snare, hihat, tom, cymbal with velocity | ADTOF (frame RNN) on the drum stem | band-split onsets on the drum stem (kick, snare, hihat only) |
| notes per stem: onset, offset, MIDI pitch, amplitude | basic-pitch | none (onsets only) |
| onsets per stem with strength | librosa spectral flux | the same |
| sung words as timed syllables (no text is kept) | faster-whisper (model small) on the vocal stem | vocal-stem onsets |
| beats and downbeats (a check of the level's grid) | beat_this | none |
| loudness of the mix and each stem, every 0.1 s | numpy | the same |

The output derives from the recording: keep it in local-scenes/ with the song. Lyrics are not written: a word is
kept as its start, end, a syllable count and the recogniser's confidence.
"""
import argparse
import contextlib
import io
import json
import os
import re
import sys
import time
from pathlib import Path

STEMS = ('drums', 'bass', 'guitar', 'piano', 'other', 'vocals')


def _stem(folder, name):
    for ext in ('.wav', '.flac', '.mp3', '.ogg'):
        p = Path(folder) / f'{name}{ext}'
        if p.exists():
            return p
    return None


def syllables(word):
    """A rough syllable count: groups of vowels (at least one)."""
    return max(1, len(re.findall(r'[aeiouy]+', str(word).lower())))


def pick_peaks(env, hop, sr, min_gap=0.05, rel=0.04):
    """Onsets from an onset envelope: local maxima above an adaptive threshold, strength normalised so that about 0.3
    is a clear hit and 1.0 a strong one (the 99.5th percentile)."""
    import numpy as np
    import scipy.ndimage as ndi
    if len(env) == 0:
        return []
    ref = float(np.percentile(env, 99.5)) or 1.0
    med = ndi.median_filter(env, size=int(0.5 * sr / hop) | 1)
    out, last = [], -1e9
    for i in range(1, len(env) - 1):
        if env[i] >= env[i - 1] and env[i] > env[i + 1] and env[i] > med[i] + rel * ref:
            t = i * hop / sr
            if t - last >= min_gap:
                out.append([round(t, 3), round(float(min(2.0, env[i] / ref)), 2)])
                last = t
    return out


def onsets(path, sr=22050, hop=256):
    import librosa
    y, _ = librosa.load(str(path), sr=sr, mono=True)
    env = librosa.onset.onset_strength(y=y, sr=sr, hop_length=hop)
    return pick_peaks(env, hop, sr)


def drums_adtof(path):
    import numpy as np
    import torch
    from adtof_pytorch import create_frame_rnn_model, calculate_n_bins, load_pytorch_weights, \
        get_default_weights_path, PeakPicker
    from adtof_pytorch.model import load_audio_for_model
    model = create_frame_rnn_model(calculate_n_bins())
    model.eval()
    model = load_pytorch_weights(model, get_default_weights_path())
    x = load_audio_for_model(str(path))
    with torch.no_grad():
        act = model(x).numpy()[0]
    picked = PeakPicker().pick(act)[0]
    labels = (35, 38, 47, 42, 49)            # the model's classes, in its output columns
    names = {35: 'kick', 38: 'snare', 47: 'tom', 42: 'hihat', 49: 'cymbal'}
    out = {}
    for col, label in enumerate(labels):
        events = []
        for t in picked.get(label, ()):
            f = int(round(float(t) * 100))   # 100 frames a second
            vel = float(act[max(0, f - 2):f + 3, col].max())
            events.append([round(float(t), 3), round(vel, 2)])
        out[names[label]] = events
    return out


def drums_bands(path, sr=22050, hop=128):
    """Fallback: onsets in three bands of the drum stem."""
    import numpy as np
    import librosa
    y, _ = librosa.load(str(path), sr=sr, mono=True)
    S = np.abs(librosa.stft(y, n_fft=1024, hop_length=hop))
    freqs = librosa.fft_frequencies(sr=sr, n_fft=1024)
    out = {}
    for name, lo, hi in (('kick', 30, 120), ('snare', 150, 3000), ('hihat', 6000, 11000)):
        band = S[(freqs >= lo) & (freqs < hi)]
        flux = np.maximum(0, np.diff(np.log1p(band), axis=1)).sum(0)
        out[name] = pick_peaks(np.concatenate([[0], flux]), hop, sr, min_gap=0.06)
    return out


def notes_basic_pitch(path, bass=False):
    from basic_pitch.inference import predict, Model
    from basic_pitch import ICASSP_2022_MODEL_PATH
    kw = dict(minimum_frequency=30, maximum_frequency=400) if bass else {}
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        _, _, events = predict(str(path), Model(ICASSP_2022_MODEL_PATH), **kw)
    return sorted([round(a, 3), round(b, 3), int(m), round(float(v), 3)] for a, b, m, v, *_ in events)


def words_whisper(path):
    from faster_whisper import WhisperModel
    model = WhisperModel('small', device='cpu', compute_type='int8', cpu_threads=4)
    import librosa
    audio, _ = librosa.load(str(path), sr=16000, mono=True)       # an array: no decoder needed
    segments, info = model.transcribe(audio, word_timestamps=True, vad_filter=True)
    out = []
    for seg in segments:
        for w in seg.words or ():
            out.append([round(w.start, 3), round(w.end, 3), syllables(w.word), round(float(w.probability), 2)])
    return out, f'faster-whisper small, language {info.language} (p={info.language_probability:.2f}); text not kept'


def beats_beat_this(path):
    import numpy as np
    import soundfile as sf
    import torch
    from beat_this.inference import Audio2Beats
    y, sr = sf.read(str(path), dtype='float32', always_2d=True)
    dev = 'mps' if torch.backends.mps.is_available() else 'cpu'
    beats, downs = Audio2Beats(checkpoint_path='final0', device=dev, dbn=False)(y.mean(1), sr)
    return [round(float(t), 3) for t in np.asarray(beats)], [round(float(t), 3) for t in np.asarray(downs)]


def loudness(path, hop_s=0.1):
    import numpy as np
    import soundfile as sf
    y, sr = sf.read(str(path), dtype='float32', always_2d=True)
    y = y.mean(1)
    hop = int(sr * hop_s)
    frames = len(y) // hop
    rms = np.sqrt(np.mean(y[:frames * hop].reshape(frames, hop) ** 2, axis=1) + 1e-12)
    return [round(float(v), 1) for v in 20 * np.log10(rms)]


def analyse(audio, stems, log=print):
    out = {'audio': Path(audio).name, 'tools': {}}
    seconds = {}

    def step(name, fn, *a, **k):
        t0 = time.time()
        try:
            return fn(*a, **k)
        except Exception as error:          # an optional tool that is missing or fails: say so and fall back
            log(f'  {name}: {type(error).__name__}: {str(error)[:120]}')
            return None
        finally:
            seconds[name] = round(time.time() - t0, 1)
    drum_path = _stem(stems, 'drums') if stems else None
    drums = step('adtof', drums_adtof, drum_path or audio)
    if drums:
        out['tools']['drums'] = 'ADTOF-pytorch on the ' + ('drum stem' if drum_path else 'mix')
    else:
        drums = step('drum bands', drums_bands, drum_path or audio) or {}
        out['tools']['drums'] = 'band-split onsets (fallback)'
    out['drums'] = drums
    out['notes'], out['onsets'] = {}, {}
    for s in STEMS:
        p = _stem(stems, s) if stems else None
        if not p:
            continue
        out['onsets'][s] = step(f'onsets {s}', onsets, p) or []
        if s != 'drums':
            n = step(f'notes {s}', notes_basic_pitch, p, bass=(s == 'bass'))
            if n is not None:
                out['notes'][s] = n
    out['tools']['notes'] = 'basic-pitch' if out['notes'] else 'none'
    vocal = _stem(stems, 'vocals') if stems else None
    if vocal:
        got = step('whisper', words_whisper, vocal)
        if got:
            out['words'], out['tools']['words'] = got
    got = step('beat_this', beats_beat_this, audio)
    if got:
        out['beats'], out['downbeats'] = got
        out['tools']['beats'] = 'beat_this final0'
    out['loudness'] = {'hop': 0.1, 'mix': step('loudness', loudness, audio) or []}
    for s in STEMS:
        p = _stem(stems, s) if stems else None
        if p:
            out['loudness'][s] = step(f'loudness {s}', loudness, p) or []
    out['seconds'] = seconds
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('audio')
    ap.add_argument('--stems', help="demucs's folder for this recording (htdemucs_6s or htdemucs)")
    ap.add_argument('-o', '--out', required=True)
    args = ap.parse_args(argv)
    os.environ.setdefault('TOKENIZERS_PARALLELISM', 'false')
    result = analyse(args.audio, args.stems, log=lambda m: print(m, file=sys.stderr))
    missing = []
    if not any(result.get('drums', {}).values()):
        missing.append('drums (ADTOF or band detector)')
    if not any(result.get('notes', {}).values()):
        missing.append('notes (basic-pitch and instrument stems)')
    if not result.get('words'):
        missing.append('words (faster-whisper and a vocal stem)')
    if len(missing) == 3:
        print('error: no drum hits, notes or words; missing or failed: ' + ', '.join(missing)
              + '. See --help for installation and stem instructions.', file=sys.stderr)
        return 1
    if missing:
        print('warning: missing layers: ' + ', '.join(missing) + '. See --help for installation.', file=sys.stderr)
    Path(args.out).write_text(json.dumps(result))
    counts = {k: len(v) for k, v in result['drums'].items()}
    print(f"{args.out}: drums {counts} ({result['tools']['drums']}), notes "
          f"{ {k: len(v) for k, v in result['notes'].items()} }, words {len(result.get('words', []))}")
    return 0


if __name__ == '__main__':
    sys.exit(main())
