"""Read a headset recording of the restart probe (gunkata/levels/probe_restart.py) and answer its questions.

    python3 -m gunkata.probe_read VIDEO.mp4 --level "local-scenes/Gunkata Probe - Restart.zip"
    python3 -m gunkata.probe_read --self-test local-scenes/probe-selftest      # synthetic recordings, three hypotheses

How it reads a recording:

1. The sound. The probe's audio is a click track whose every beat carries a tone of its own pitch, so any two
   seconds of it are unlike any other two. The recording's audio is matched against it window by window: each
   stretch of video where the song plays gets its song time (to about 10 ms), a restart shows as the song going back
   to 0, a pause as the song stopping and resuming. Runs are numbered in order.
2. The picture. For a frame at song time t the player's eye is at (0, 1.65, 3t). The bone frames and letters of the
   stations, rendered from the level's own art for that eye (tools/preview_scene.py), are matched against the bone
   pixels of the frame: that gives the head's turn as a shift of the picture (and, once, the recording's field of
   view). Each instrument's lamps and bars are then sampled where they must be: a bar's lit length, a rail lamp's
   place along its rail, a bulb lit or not.
3. The answers: one table per question, from the readings and the nominal times in the probe map.

The self-test renders recordings with the desktop simulator under three made-up hypotheses about the game (a model
in this file decides what every prop does) and checks that the reader recovers each one. It proves the reader, not
the game: desktop frames are not headset frames.
"""
from bisect import bisect_right
from dataclasses import dataclass, field
import json
import math
from pathlib import Path
import subprocess
import sys
import tempfile
import zipfile

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
AUDIO_RATE = 11025
FEATURE_HOP = AUDIO_RATE // 100           # 100 feature frames a second
WINDOW = 2.0                              # seconds of recording matched at a time
STEP = .5


# -- audio ------------------------------------------------------------------------------------------------------------
def reference_audio():
    from .levels import probe_restart

    return probe_restart.click_track(rate=AUDIO_RATE)


def features(samples):
    """Log energy in 24 bands (300-5000 Hz) at 100 frames a second, each band normalised over time."""
    n = 512
    pad = np.concatenate([np.zeros(n // 2), samples, np.zeros(n)])
    count = max(1, (len(pad) - n) // FEATURE_HOP)
    idx = np.arange(n)[None, :] + FEATURE_HOP * np.arange(count)[:, None]
    spec = np.abs(np.fft.rfft(pad[idx] * np.hanning(n), axis=1))
    freqs = np.fft.rfftfreq(n, 1 / AUDIO_RATE)
    edges = np.geomspace(300, 5000, 25)
    bands = np.stack([spec[:, (freqs >= a) & (freqs < b)].sum(1) for a, b in zip(edges, edges[1:])], 1)
    return np.log1p(bands * 50)


def _norm(block):
    block = block - block.mean(0)
    return block / (np.linalg.norm(block) + 1e-9)


def align(recording, reference):
    """[(video seconds, song seconds, score)] for windows of the recording that match the click track."""
    rec, ref = features(recording), features(reference)
    win = int(WINDOW * 100)
    out = []
    ref_n = len(ref)
    # Correlate each window with every lag through the FFT, band by band.
    size = 1 << int(math.ceil(math.log2(ref_n + win)))
    ref_c = ref - ref.mean(0)
    ref_f = np.fft.rfft(ref_c, size, axis=0)
    energy = np.sqrt(np.convolve((ref_c ** 2).sum(1), np.ones(win), 'valid'))
    for start in range(0, len(rec) - win, int(STEP * 100)):
        block = rec[start:start + win]
        if block.std() < 1e-3:
            continue
        block = block - block.mean(0)
        norm = np.linalg.norm(block)
        if norm < 1e-6:
            continue
        corr = np.fft.irfft(ref_f * np.conj(np.fft.rfft(block, size, axis=0)), size, axis=0).sum(1)[:len(energy)]
        score = corr / (energy * norm + 1e-9)
        lag = int(np.argmax(score))
        sec = FEATURE_HOP / AUDIO_RATE
        out.append((start * sec, lag * sec, float(score[lag])))
    return out


@dataclass
class Segment:
    video0: float           # video time of song time 0 for this stretch
    v_start: float
    v_end: float
    s_start: float
    s_end: float


@dataclass
class Run:
    index: int
    segments: list = field(default_factory=list)

    def song(self, v):
        """Song time at video time v, or None (pause, loading)."""
        for seg in self.segments:
            if seg.v_start - 1.2 <= v <= seg.v_end + .6:
                if seg is self.segments[0] or v >= seg.v_start - .2:
                    return v - seg.video0
        return None

    def video(self, s):
        """Video time of song time s in this run (the stretch that holds it)."""
        for seg in self.segments:
            if s <= seg.s_end + .6:
                return seg.video0 + s
        return self.segments[-1].video0 + s

    @property
    def start(self):
        return self.segments[0].video0

    @property
    def last(self):
        return self.segments[-1].s_end

    def pauses(self):
        return [(a.s_end, b.video0 - a.video0) for a, b in zip(self.segments, self.segments[1:])]


def segment(matches, threshold=.6):
    good = [m for m in matches if m[2] >= threshold]
    segs = []
    for v, s, score in good:
        offset = v - s
        if segs and abs(offset - segs[-1][0]) < .08 and v - segs[-1][2] < 3.5:
            o, v0, _, s0, _, offs = segs[-1]
            offs.append(offset)
            segs[-1] = (o, v0, v + WINDOW, s0, s + WINDOW, offs)
        else:
            segs.append((offset, v, v + WINDOW, s, s + WINDOW, [offset]))
    out = []
    for offset, v0, v1, s0, s1, offs in segs:
        if v1 - v0 < 2.9:
            continue
        o = float(np.median(offs[1:-1] if len(offs) > 4 else offs))
        out.append(Segment(o, v0, v1, s0, s1))
    runs = []
    for seg in out:
        if not runs or seg.s_start < runs[-1].segments[-1].s_end - 3.0:
            runs.append(Run(len(runs) + 1))
        runs[-1].segments.append(seg)
    return runs


def read_audio(video):
    raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', str(video), '-ac', '1', '-ar', str(AUDIO_RATE), '-f', 's16le',
                          '-'], capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.int16).astype(float) / 32768


# -- the picture ------------------------------------------------------------------------------------------------------
def _preview():
    sys.path.insert(0, str(ROOT / 'tools'))
    import preview_scene

    return preview_scene


def project(point, t, size, hfov, speed=3.0, eye=1.65, shift=(0, 0)):
    width, height = size
    focal = width / (2 * math.tan(math.radians(hfov / 2)))
    x, y, z = point[0], point[1] - eye, point[2] - speed * t
    if z < .3:
        return None
    return (width / 2 + focal * x / z + shift[0], height / 2 - focal * y / z + shift[1], z)


def classify(frame):
    """Masks of the probe's colours in an RGB frame (uint8): red, blue, gold, bone."""
    f = frame.astype(float) / 255
    mx, mn = f.max(2), f.min(2)
    delta = mx - mn + 1e-9
    sat = delta / (mx + 1e-9)
    r, g, b = f[..., 0], f[..., 1], f[..., 2]
    hue = np.where(mx == r, ((g - b) / delta) % 6, np.where(mx == g, (b - r) / delta + 2, (r - g) / delta + 4)) * 60
    lit = mx > .16
    # The flat blue of the reference lamps is fully saturated and bright (saturation over .85, value over .9 in the
    # headset recording of 2026-12-01); the probe's dark sockets, rails and road take the act's blue light at the same
    # hue but darker (value under .4), and with saturation .4 they read as blue across whole boards.
    return {
        'red': lit & (sat > .5) & ((hue < 18) | (hue > 340)),
        'blue': (mx > .7) & (sat > .75) & (hue > 195) & (hue < 255),
        'gold': lit & (sat > .45) & (hue > 30) & (hue < 62),
        'bone': (mx > .28) & (sat > .06) & (sat < .4) & (hue > 20) & (hue < 70),
    }


def _blur(mask, k=3):
    a = mask.astype(float)
    for axis in (0, 1):
        a = sum(np.roll(a, d, axis) for d in range(-k, k + 1))
    return a


def register(observed_bone, predicted_bone, limit):
    """(dx, dy, score): the shift that best lays the predicted bone pixels on the observed ones."""
    a, b = _blur(observed_bone), _blur(predicted_bone)
    if b.sum() < 1 or a.sum() < 1:
        return 0, 0, 0.0
    fa, fb = np.fft.rfft2(a - a.mean()), np.fft.rfft2(b - b.mean())
    corr = np.fft.irfft2(fa * np.conj(fb), a.shape)
    h, w = a.shape
    ys = np.r_[0:limit[1] + 1, h - limit[1]:h]
    xs = np.r_[0:limit[0] + 1, w - limit[0]:w]
    sub = corr[np.ix_(ys, xs)]
    iy, ix = np.unravel_index(np.argmax(sub), sub.shape)
    dy, dx = ys[iy], xs[ix]
    dy = dy - h if dy > h // 2 else dy
    dx = dx - w if dx > w // 2 else dx
    score = float(sub[iy, ix] / (np.sqrt((a - a.mean()).ravel() @ (a - a.mean()).ravel()
                                         * (b - b.mean()).ravel() @ (b - b.mean()).ravel()) + 1e-9))
    return int(dx), int(dy), score


_PREDICTOR = {}


def _bone_worker(args):
    level, t, size, hfov = args
    if level not in _PREDICTOR:
        _PREDICTOR.clear()
        _PREDICTOR[level] = Predictor(level)
    return (round(t, 2), size, hfov), _PREDICTOR[level].bone(t, size, hfov)


class Predictor:
    """Renders the level's static picture (bone parts) for an eye at song time t, for registration."""

    def __init__(self, level):
        self.preview = _preview()
        self.scene = self.preview.Scene(level, encounters=False)
        self.cache = {}

    def prefill(self, level, times, size, hfov, workers=8):
        """Render the predicted pictures for many song times at once, in parallel."""
        from multiprocessing import Pool

        wanted = sorted({round(t, 2) for t in times} - {key[0] for key in self.cache if key[1:] == (size, hfov)})
        if not wanted:
            return
        with Pool(workers) as pool:
            for key, mask in pool.imap_unordered(_bone_worker, [(str(level), t, size, hfov) for t in wanted], 8):
                self.cache[key] = mask

    def bone(self, t, size, hfov):
        key = (round(t, 2), size, hfov)
        if key not in self.cache:
            half = (size[0] // 2, size[1] // 2)
            image, _ = self.preview.render(self.scene, round(t, 2), half, eye_x=0.0, eye_y=1.65, speed=3.0, fov=hfov)
            mask = classify(np.asarray(image))['bone']
            self.cache[key] = np.repeat(np.repeat(mask, 2, 0), 2, 1)[:size[1], :size[0]]
        return self.cache[key]


def sample_segment(masks, colour, a, b, n=80, band=2):
    """Lit flags along the projected segment a->b (pixels), checking `band` pixels across it."""
    mask = masks[colour]
    h, w = mask.shape
    flags = []
    d = np.array(b[:2]) - np.array(a[:2])
    normal = np.array([-d[1], d[0]]) / (np.linalg.norm(d) + 1e-9)
    for i in range(n):
        p = np.array(a[:2]) + d * (i + .5) / n
        hit = False
        for k in range(-band, band + 1):
            x, y = (p + normal * k).astype(int)
            if 0 <= x < w and 0 <= y < h and mask[y, x]:
                hit = True
                break
        flags.append(hit)
    return np.array(flags)


def bar_fraction(flags):
    """Lit length from the anchor end, in [0, 1] (gaps of two samples are bridged)."""
    last = -1
    gap = 0
    for i, f in enumerate(flags):
        if f:
            last, gap = i, 0
        else:
            gap += 1
            if gap > 3 and i > 3:
                break
    return (last + 1) / len(flags)


def rail_place(flags):
    lit = np.flatnonzero(flags)
    if len(lit) == 0:
        return None, 0
    # the biggest cluster
    groups = np.split(lit, np.flatnonzero(np.diff(lit) > 2) + 1)
    best = max(groups, key=len)
    return (best.mean() + .5) / len(flags), len(best) / len(flags)


def read_instrument(inst, masks, t, size, hfov, shift):
    """-> value or None: bar fraction, (rail place, blob width) or bulb lit share."""
    if inst['kind'] == 'bulb':
        p = project(inst['at'], t, size, hfov, shift=shift)
        if p is None or not (5 < p[0] < size[0] - 5 and 5 < p[1] < size[1] - 5) or not 4 < p[2] < 20:
            return None
        focal = size[0] / (2 * math.tan(math.radians(hfov / 2)))
        r = max(1, int(.12 * focal / p[2]))
        x, y = int(p[0]), int(p[1])
        patch = masks[inst['colour']][max(0, y - r):y + r + 1, max(0, x - r):x + r + 1]
        return float(patch.mean()) if patch.size else None
    a = project(inst['p0'], t, size, hfov, shift=shift)
    b = project(inst['p1'], t, size, hfov, shift=shift)
    if a is None or b is None or not (4 < min(a[2], b[2]) and max(a[2], b[2]) < 20):
        return None
    for p in (a, b):
        if not (2 < p[0] < size[0] - 2 and 2 < p[1] < size[1] - 2):
            return None
    flags = sample_segment(masks, inst['colour'], a, b, n=80 if inst['kind'] == 'bar' else 60)
    if inst['kind'] == 'bar':
        return bar_fraction(flags)
    return rail_place(flags)


# The song-time windows each station is read in (its gantry between about 18 and 5 m away).
def station_window(inst):
    z = (inst.get('at') or inst['p0'])[2]
    return max(0.0, (z - 19) / 3), (z - 5) / 3


def frames(video, times, size):
    """Decoded RGB frames at the given video times (seconds), scaled to `size`."""
    out = {}
    if not times:
        return out
    w, h = size
    for t in times:
        raw = subprocess.run(['ffmpeg', '-v', 'error', '-ss', f'{t:.3f}', '-i', str(video), '-frames:v', '1',
                              '-vf', f'scale={w}:{h}', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'],
                             capture_output=True).stdout
        if len(raw) == w * h * 3:
            out[t] = np.frombuffer(raw, np.uint8).reshape(h, w, 3)
    return out


def video_info(video):
    out = subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries',
                          'stream=width,height,r_frame_rate', '-show_entries', 'format=duration', '-of', 'json',
                          str(video)], capture_output=True, check=True).stdout
    data = json.loads(out)
    stream = data['streams'][0]
    num, den = map(float, stream['r_frame_rate'].split('/'))
    return stream['width'], stream['height'], num / den, float(data['format']['duration'])


def decode_all(video, size, fps):
    """Every frame at `fps` (resampled), as {video time: frame}."""
    w, h = size
    proc = subprocess.run(['ffmpeg', '-v', 'error', '-i', str(video), '-vf', f'fps={fps},scale={w}:{h}', '-f',
                           'rawvideo', '-pix_fmt', 'rgb24', '-'], capture_output=True, check=True).stdout
    count = len(proc) // (w * h * 3)
    data = np.frombuffer(proc[:count * w * h * 3], np.uint8).reshape(count, h, w, 3)
    return {i / fps: data[i] for i in range(count)}


# -- reading ----------------------------------------------------------------------------------------------------------
def read_recording(video, level, *, fps=10, width=640, hfov=None, log=print):
    """-> (runs, readings): readings[run][instrument id] = [(song t, value)]."""
    from .levels import probe_restart

    pmap = probe_restart.probe_map('A')
    audio = read_audio(video)
    runs = segment(align(audio, reference_audio()))
    log(f'{len(runs)} runs found in the sound.')
    vw, vh, vfps, _ = video_info(video)
    size = (width, int(round(width * vh / vw / 2)) * 2)
    predictor = Predictor(level)
    all_frames = decode_all(video, size, min(fps, vfps))
    times = sorted(all_frames)
    instruments = pmap['instruments']
    windows = {inst['id']: station_window(inst) for inst in instruments}
    if hfov is None:
        hfov = calibrate_fov(runs, all_frames, times, predictor, size, log, level)
    readings = {}
    limit = (int(size[0] * .2), int(size[1] * .2))
    wanted = [t for run in runs for v in times if (t := run.song(v)) is not None and -.2 <= t <= pmap['duration']]
    log(f'rendering the expected picture at {len({round(t, 2) for t in wanted})} moments')
    predictor.prefill(level, wanted, size, hfov)
    for run in runs:
        got = readings[run.index] = {}
        for v in times:
            t = run.song(v)
            if t is None or t < -.2 or t > pmap['duration']:
                continue
            active = [inst for inst in instruments if windows[inst['id']][0] <= t <= windows[inst['id']][1]]
            if not active:
                continue
            masks = classify(all_frames[v])
            dx, dy, score = register(masks['bone'], predictor.bone(t, size, hfov), limit)
            if score < .1:
                continue
            for inst in active:
                value = read_instrument(inst, masks, t, size, hfov, (dx, dy))
                if value is not None:
                    got.setdefault(inst['id'], []).append((round(t, 3), value))
    return runs, readings, hfov


def calibrate_fov(runs, all_frames, times, predictor, size, log, level=None):
    if not runs:
        return 94.0
    run = runs[0]
    picks = [v for v in times if (t := run.song(v)) is not None and .6 <= t <= 2.4][::3][:5]
    best = (-1, 94.0)
    limit = (int(size[0] * .2), int(size[1] * .2))
    for fov in range(70, 116, 3):
        if level is not None:
            predictor.prefill(level, [run.song(v) for v in picks], size, float(fov))
        total = 0.0
        for v in picks:
            masks = classify(all_frames[v])
            total += register(masks['bone'], predictor.bone(run.song(v), size, float(fov)), limit)[2]
        best = max(best, (total, float(fov)))
    log(f'field of view of the recording: about {best[1]:.0f} degrees across')
    return best[1]


# -- answers ----------------------------------------------------------------------------------------------------------
def bar_start(series, seconds, lo=.04, hi=.96):
    """Median start time of a growing bar from its readings, or 'never' / 'full'."""
    starts = [t - f * seconds for t, f in series if lo < f < hi]
    if len(starts) >= 2:
        return float(np.median(starts))
    if series and all(f <= lo for _, f in series):
        return 'never'
    if series and all(f >= hi for _, f in series):
        return 'full'
    return None


def rail_series(series):
    return [(t, v[0], v[1]) for t, v in series if v[0] is not None]


def _fmt(value, digits=2):
    if value is None:
        return '-'
    if isinstance(value, str):
        return value
    return f'{value:.{digits}f}'


def analyse(runs, readings, pmap, transitions=None):
    """-> (text, answers dict). transitions: what ended each run ('restart', 'results', 'quit'); the probe script's
    order by default."""
    inst = {i['id']: i for i in pmap['instruments']}
    transitions = transitions or ['restart', 'results', 'quit', 'end']
    lines, answers = [], {}

    def series(run, ident, lo=-1, hi=1e9):
        return [(t, v) for t, v in readings.get(run, {}).get(ident, ()) if lo <= t <= hi]

    lines.append('RUNS (from the sound)')
    for run in runs:
        pauses = ', '.join(f'paused at {s:.1f} s for {d:.1f} s' for s, d in run.pauses())
        lines.append(f'  run {run.index}: song 0 at video {run.start:.2f} s, played to {run.last:.1f} s'
                     + (f'; {pauses}' if pauses else ''))
    for a, b in zip(runs, runs[1:]):
        gap = b.start - (a.segments[-1].video0 + a.last)
        lines.append(f'  between run {a.index} and {b.index}: {gap:.1f} s from the song stopping to the next song 0')

    # Q1: persistence. Q1.scale rests off and Q1.move rests left; both switched at persist_at.
    lines.append('\nQ1  Does a prop keep what an event did to it in the last run? (START, right panel, before 1.4 s)')
    q1 = answers['Q1'] = {}
    for run in runs[1:]:
        on = [v for t, v in series(run.index, 'Q1.scale', 0, 1.4)]
        moved = [v[0] for t, v in series(run.index, 'Q1.move', 0, 1.4) if v[0] is not None]
        lit = np.mean(on) > .3 if on else None
        place = float(np.median(moved)) if moved else None
        kept = None if lit is None and place is None else bool(lit or (place is not None and place > .5))
        how = transitions[run.index - 2] if run.index - 2 < len(transitions) else '?'
        q1[how] = kept
        lines.append(f'  after {how:8s} (run {run.index}): scaled lamp {"lit" if lit else "dark" if lit is not None else "-"},'
                     f' moved lamp at {_fmt(place)} of its rail (rest .08, moved .92) -> '
                     + ('KEPT' if kept else 'reset to rest' if kept is not None else 'not seen'))

    # Q2: snap to the start value or continue.
    lines.append('\nQ2  When an event fires, does its tween start from its authored start value? (START, top rows)')
    q2 = answers['Q2'] = {}
    t_info = inst['Q2.test']
    for run in runs:
        before = [p for t, p, _ in rail_series(series(run.index, 'Q2.test', 0, t_info['fires'] - .05))]
        during = rail_series(series(run.index, 'Q2.test', t_info['fires'] + .15, t_info['fires'] + 1.7))
        if not during:
            lines.append(f'  run {run.index}: not seen')
            continue
        b0 = float(np.median(before)) if before else t_info['rest']
        errs = {'snap': [], 'continue': []}
        for t, p, _ in during:
            k = min(1, max(0, (t - t_info['fires']) / t_info['seconds']))
            errs['snap'].append(abs(p - (t_info['start'] + (t_info['end'] - t_info['start']) * k)))
            errs['continue'].append(abs(p - (b0 + (t_info['end'] - b0) * k)))
        e = {name: float(np.mean(v)) for name, v in errs.items()}
        verdict = 'snaps to its start' if e['snap'] < e['continue'] - .02 else (
            'continues from where it is' if e['continue'] < e['snap'] - .02 else 'cannot tell')
        q2[run.index] = verdict
        lines.append(f'  run {run.index}: before the event at {_fmt(b0)} of the rail (rest .02, start .25, end .80); '
                     f'error snap {e["snap"]:.3f}, continue {e["continue"]:.3f} -> {verdict}')

    # Q3: scripts running at the restart.
    lines.append('\nQ3  Do scripts still running when the run ends carry into the next run? (START rows 3-5, first 3 s)')
    q3 = answers['Q3'] = {}
    sweep = inst['Q3.sweep']
    span = sweep['end'] - sweep['start']
    # Calibration: the twin at R, started at the same moment as the START sweep, seen running in the first run.
    rate, u0 = span / sweep['seconds'], sweep['start']
    twin = rail_series(series(runs[0].index, 'R.sweep', inst['R.sweep']['fires'] + .3)) if runs else []
    if len(twin) >= 3:
        ts, ps = np.array([a for a, _, _ in twin]), np.array([b for _, b, _ in twin])
        rate, u0 = np.polyfit(ts - inst['R.sweep']['fires'], ps, 1)
        u0 += sweep['p0'][0] * 0           # the twin's rail matches the START rail (same x span)
    lines.append(f'  the twin sweep at R moves {rate * 11.6:.3f} m/s (authored {span * 11.6 / sweep["seconds"]:.3f})')
    for prev, run in zip(runs, runs[1:]):
        how = transitions[run.index - 2] if run.index - 2 < len(transitions) else '?'
        row = {}
        for ident, started in (('Q3.sweep', pmap['stale_start']), ('Q3.endsweep', pmap['end_sweep'])):
            pts = rail_series(series(run.index, ident, 0, 3.3))
            if started > prev.last or len(pts) < 2:
                continue
            ts, ps = np.array([a for a, _, _ in pts]), np.array([b for _, b, _ in pts])
            slope = np.polyfit(ts, ps, 1)[0] if np.ptp(ts) > .3 else 0.0
            at0 = float(np.polyval(np.polyfit(ts, ps, 1), 0)) if np.ptp(ts) > .3 else float(ps.mean())
            elapsed = (at0 - u0) / rate if rate else None
            real = run.start - prev.video(started)
            game = prev.last - started
            moving = abs(slope) > .3 * rate
            if abs(at0 - sweep['rest']) < .03 and not moving:
                verdict = 'at rest: cancelled and put back'
            elif moving:
                verdict = ('running on, by real time' if abs(elapsed - real) < 1.5 else
                           'running on, by the game clock (stopped while paused and loading)' if abs(elapsed - game) < 1.5
                           else f'running on, {elapsed:.1f} s into its script')
            else:
                verdict = f'frozen {elapsed:.1f} s into its script (the last run played {game:.1f} s of it)'
            row[ident] = verdict
            lines.append(f'  after {how:8s} (run {run.index}) {ident[3:]:9s}: at song 0 {_fmt(at0, 3)} of the rail, '
                         f'moving {slope * 11.6:+.2f} m/s; {_fmt(elapsed, 1)} s into its script; real time since its '
                         f'event {real:.1f} s, game time {game:.1f} s -> {verdict}')
        steps = rail_series(series(run.index, 'Q3.step', 0, 3.3))
        if steps:
            ks = [round((p - inst['Q3.step']['start']) / ((inst['Q3.step']['end'] - inst['Q3.step']['start']) / 19)) for _, p, _ in steps]
            hops = len(set(ks)) - 1
            row['Q3.step'] = 'hopping' if hops > 0 else ('at rest' if min(ks) < 0 else f'stopped at step {ks[0]}')
            lines.append(f'  after {how:8s} (run {run.index}) stepper: steps seen {sorted(set(ks))} -> {row["Q3.step"]}')
        q3[how] = row

    # Q4: waits.
    lines.append('\nQ4  How long does a wait inside a script last? (start of each red bar minus its blue twin)')
    q4 = answers['Q4'] = {}
    for run in runs:
        rows = []
        for station in ('W', 'W2'):
            for i in pmap['instruments']:
                if i['station'] != station or not i['id'].startswith(f'{station}.test'):
                    continue
                w = i['wait']
                ref_id = f'{station}.ref{w:g}'
                ts = bar_start(series(run.index, i['id']), i['seconds'])
                rs = bar_start(series(run.index, ref_id), i['seconds'])
                if isinstance(ts, float) and isinstance(rs, float):
                    rows.append((station, w, ts - i['fires'], rs - i['fires'], ts - rs))
                    lines.append(f'  run {run.index} {station:2s} wait {w:>3g} s: red started {ts - i["fires"]:.2f} s after '
                                 f'its event, blue twin {rs - i["fires"]:.2f} s -> wait lasted {ts - i["fires"]:.2f} s '
                                 f'({ts - rs:+.2f} s against the twin)')
                elif ts is not None or rs is not None:
                    lines.append(f'  run {run.index} {station:2s} wait {w:>3g} s: red {_fmt(ts)}, blue {_fmt(rs)}')
        if rows:
            ws = np.array([r[1] for r in rows])
            lasted = np.array([r[2] - (r[3] - r[1]) for r in rows])          # corrected by the twin's own lateness
            err = lasted - ws
            k = float(np.polyfit(ws, lasted, 1)[0]) if len(set(ws)) > 1 else None
            verdict = ('exact' if np.all(np.abs(err) < .25) else
                       f'short by a constant {-np.mean(err):.2f} s' if np.std(err) < .25 else
                       f'proportional: lasts {k:.2f} x its length' if k is not None and np.std(lasted - k * ws) < .25 else
                       'irregular')
            if np.all(lasted < .2):
                verdict = 'skipped (no wait at all)'
            q4[run.index] = verdict
            lines.append(f'  run {run.index}: {verdict}')
        # the pause station (run with a pause)
        if run.pauses():
            pz = bar_start(series(run.index, 'PZ.run'), inst['PZ.run']['seconds'])
            pw = bar_start(series(run.index, 'PZ.wait'), inst['PZ.wait']['seconds'])
            pr = bar_start(series(run.index, 'PZ.ref'), inst['PZ.ref']['seconds'])
            (ps, pd), = run.pauses()[:1]
            if isinstance(pz, float):
                clock = ('the game clock (stood still in the pause)' if abs(pz - inst['PZ.run']['fires']) < .4
                         else 'real time (ran on in the pause)' if abs(pz - (inst['PZ.run']['fires'] - pd)) < .6
                         else f'neither ({pz:.2f})')
                q4[f'pause{run.index}'] = 'game' if 'game' in clock else 'real' if 'real' in clock else '?'
                lines.append(f'  run {run.index} paused {pd:.1f} s at {ps:.1f} s: the running bar reads as started at '
                             f'{pz:.2f} s (fired {inst["PZ.run"]["fires"]} s) -> scripts run on {clock}; '
                             f'[wait 4] bar {_fmt(pw)}, twin {_fmt(pr)}')
    run1 = runs[0].index if runs else None
    if run1 is not None:
        for i in range(len(probe_wake := [x for x in pmap['instruments'] if x['id'].startswith('WK.test')])):
            ts = bar_start(series(run1, f'WK.test{i}'), 10.0)
            rs = bar_start(series(run1, f'WK.ref{i}'), 10.0)
            seen = bool(series(run1, f'WK.test{i}'))
            lines.append(f'  run {run1} WK slice {probe_wake[i]["wake_slice"]:>2}: red {_fmt(ts)}, blue {_fmt(rs)}'
                         + ('' if seen else ' (not drawn while in view)'))
            q4[f'wake{probe_wake[i]["wake_slice"]}'] = (round(ts - rs, 1) if isinstance(ts, float) and isinstance(rs, float)
                                                       else ts if seen else 'unseen')

    # Q5: early events.
    lines.append('\nQ5  Do events in the first second fire? (START, left panel: bar i was fired at the time shown)')
    q5 = answers['Q5'] = {}
    for run in runs:
        out = []
        for i, at in enumerate(pmap['early']):
            s = bar_start(series(run.index, f'Q5.early{i}', 0, 3.5), 4.0)
            out.append(s)
        fired = [i for i, s in enumerate(out) if isinstance(s, float)]
        order = sorted(fired, key=lambda i: out[i])
        q5[run.index] = {at: (round(s, 2) if isinstance(s, float) else s) for at, s in zip(pmap['early'], out)}
        lines.append(f'  run {run.index}: ' + ', '.join(f'{at:g}->{_fmt(s)}' for at, s in zip(pmap['early'], out))
                     + f'; order {"as written" if order == sorted(fired) else "CHANGED " + str(order)}')

    # Q6: repeated event name.
    lines.append('\nQ6  Does one event name fired four times start its tween each time? (RP)')
    q6 = answers['Q6'] = {}
    for run in runs:
        s = series(run.index, 'Q6.repeat', 13.6, 17.9)
        refs = sum(1 for i in range(4) if any(v > .5 for _, v in series(run.index, f'Q6.ref{i}')))
        if not s:
            continue
        peaks, last = 0, -9.0
        for t, v in s:
            if v > .45 and t - last > .6:          # a fill; one dropped frame does not make two
                peaks, last = peaks + 1, t
        q6[run.index] = peaks
        lines.append(f'  run {run.index}: the red bar filled {peaks} times (blue twins: {refs} of 4) -> '
                     + ('retriggers every time' if peaks >= 4 else 'only once' if peaks == 1 else f'{peaks} times'))

    # Q7: two pairs on a node; a script that drives another node.
    lines.append('\nQ7  Two tween/receiver pairs on one node; a script on one node that moves another (Q7 board)')
    q7 = answers['Q7'] = {}
    d = inst['Q7.dual']
    for run in runs:
        pts = rail_series(series(run.index, 'Q7.dual'))
        if not pts:
            continue

        def state(lo, hi):
            got = [(p, w) for t, p, w in pts if lo <= t <= hi]
            if not got:
                return None
            p, w = np.median([g[0] for g in got]), np.median([g[1] for g in got])
            return ('left' if abs(p - d['end']) < abs(p - d['rest']) else 'middle',
                    'big' if w > .075 else 'small')
        before, after_b, after_a = state(0, 4.4), state(4.65, 4.95), state(5.2, 7.8)
        verdict = {('middle', 'big'): 'B ran B (its own pair)', ('left', 'small'): 'B ran A (the first tween)',
                   ('left', 'big'): 'B ran both', ('middle', 'small'): 'B ran nothing'}.get(after_b, '-')
        q7[f'dual{run.index}'] = (after_b, after_a)
        lines.append(f'  run {run.index} dual lamp: before {before}, after event B {after_b} -> {verdict}; '
                     f'after event A {after_a}')
        for scope in ('child', 'sibling', 'other', 'parent'):
            x = inst[f'Q7.x{scope}']
            moved = [p for t, p, _ in rail_series(series(run.index, f'Q7.x{scope}', x['fires'] + .2, 8.0))]
            twin = [p for t, p, _ in rail_series(series(run.index, f'Q7.x{scope}ref', x['fires'] + .2, 8.0))]
            m = (float(np.median(moved)) > (x['rest'] + x['end']) / 2) if moved else None
            q7[f'{scope}{run.index}'] = m
            lines.append(f'      script on a carrier moving its {scope:7s}: target '
                         f'{"MOVED" if m else "did not move" if m is not None else "not seen"}'
                         f' (twin {"moved" if twin and np.median(twin) > (x["rest"] + x["end"]) / 2 else "-"})')

    # Q8: names the game might fire.
    lines.append('\nQ8  Does the game fire any of these event names itself? (START, Q8 lamps; the blue lamp is ours, 2.5 s)')
    q8 = answers['Q8'] = {}
    for run in runs:
        lit = [name for name in pmap['game_events']
               if np.mean([v for _, v in series(run.index, f'Q8.{name}', 0, 3.3)] or [0]) > .3]
        ctl = any(v > .3 for _, v in series(run.index, 'Q8.control', 2.7, 3.3))
        q8[run.index] = lit
        lines.append(f'  run {run.index}: lit {lit or "none"}; control lamp {"lit" if ctl else "dark"}')

    # The clock: event latency.
    lines.append('\nCLOCK  When each gold lamp flashed, against its beat (event latency plus the recording\'s sound/picture offset)')
    for run in runs:
        lags = []
        for i in pmap['instruments']:
            if i['question'] != 'clock':
                continue
            s = series(run.index, i['id'], i['fires'] - .6, i['fires'] + .6)
            on = [t for t, v in s if v > .3]
            if on and any(t < on[0] for t, _ in s):
                lags.append(on[0] - i['fires'])
        if lags:
            answers.setdefault('clock', {})[run.index] = float(np.median(lags))
            lines.append(f'  run {run.index}: {len(lags)} flashes, median {np.median(lags) * 1000:+.0f} ms '
                         f'(frames are {1000 / 10:.0f} ms apart at the reading rate)')
    lines.append('\nQ9  Loading: the gaps between runs above; for the load probes run this on their recording and '
                 'read the gaps (and --counter for the prop counter).')
    return '\n'.join(lines), answers


def counter_changes(video, roi, fps=30):
    """Video times at which the pixels of `roi` (x, y, w, h in the video's pixels) change: the loader's counter."""
    vw, vh, vfps, _ = video_info(video)
    x, y, w, h = roi
    raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', str(video), '-vf', f'fps={min(fps, vfps)},crop={w}:{h}:{x}:{y}',
                          '-f', 'rawvideo', '-pix_fmt', 'gray', '-'], capture_output=True, check=True).stdout
    n = len(raw) // (w * h)
    data = np.frombuffer(raw[:n * w * h], np.uint8).reshape(n, h, w).astype(float)
    diff = np.abs(np.diff(data, axis=0)).mean((1, 2))
    return [(i + 1) / min(fps, vfps) for i in np.flatnonzero(diff > 6)]


# -- the game model (for synthetic recordings) -----------------------------------------------------------------------
@dataclass
class Hypothesis:
    name: str
    persist: dict = field(default_factory=lambda: {'restart': False, 'results': False, 'quit': False})
    snap: bool = True
    stale: str = 'cancel'                # 'cancel' (stop where they are, at the pause) or 'real' (run on, real time)
    clock: str = 'game'                  # scripts' time in a pause: 'game' stands still, 'real' runs on
    wait: tuple = ('exact',)             # ('exact',) ('minus', c) ('times', k) ('skip',)
    early_lost: dict = field(default_factory=dict)      # run kind -> events before this song time are lost
    repeat: bool = True
    dual: str = 'each'                   # 'each', 'first', 'all'
    cross: tuple = ('child', 'sibling', 'other', 'parent')
    game_events: dict = field(default_factory=dict)     # run kind -> names fired at song 0

    def wait_of(self, w):
        kind = self.wait[0]
        if kind == 'minus':
            return max(0.0, w - self.wait[1])
        if kind == 'times':
            return w * self.wait[1]
        if kind == 'skip':
            return 0.0
        return w


def parse_script(text):
    fields, steps, i = text.rstrip(';').split(';'), [], 0
    while i < len(fields):
        if fields[i][:1] == 'W':
            steps.append(('W', float(fields[i][1:])))
            i += 1
        else:
            op, target = fields[i][0], fields[i][1:]
            start = tuple(map(float, fields[i + 1].split(',')))
            end = tuple(map(float, fields[i + 2].split(',')))
            steps.append((op, target, start, end, float(fields[i + 3])))
            i += 4
    return steps


class Art:
    """The level's props as the game model needs them: nodes by (prop, name), receivers, rest values."""

    def __init__(self, level):
        with zipfile.ZipFile(level) as archive:
            meta = json.loads(archive.read('level.pw'))
            art = json.loads(archive.read(meta['sharedLevelArt']))
            ev = json.loads(archive.read(meta['maps'][0] + '.pw_event'))
            rate = self._rate(archive.read(meta['songLocation'])[:64])
        self.events = sorted((int(e['startSample']) / rate, e['payload'])
                             for track in ev['eventsData'] if track['track'] == 'Event' for e in track['events'])
        self.rest, self.receivers, self.parent, self.prop_of = {}, {}, {}, {}
        self.ranges = {}
        for group in art['dynamicCullingRanges'] + art.get('staticCullingRanges', []):
            lo, hi = map(int, group['range'].split(','))
            for member in group['members']:
                self.ranges[member['name']] = (lo, hi)
        for model in art['propsDictionary']:
            self._walk(model['key'], model['object'], None)

    @staticmethod
    def _rate(header):
        pos = header.find(b'\x01vorbis') + 12
        return int.from_bytes(header[pos:pos + 4], 'little')

    def _walk(self, key, node, parent):
        name = node['name']
        if name != parent:                  # the holder of a prop and its root node share the prop's name
            self.parent[(key, name)] = parent
        self.prop_of.setdefault(name, key)
        comps = node.get('components', [])
        transform = next((c for c in comps if c['type'] == 'Transform'), None)
        if transform:
            v = tuple(map(float, transform['values'].split(',')))
            self.rest[(key, name, 'T')] = v[:3]
            self.rest[(key, name, 'S')] = v[7:10]
        tweens = [c for c in comps if c['type'] == 'ScriptedTween']
        listens = [c['EventId'] for c in comps if c['type'] == 'LevelEventReceiver']
        for index, signal in enumerate(listens):
            self.receivers.setdefault(signal, []).append((key, name, index, [parse_script(t['Script']) for t in tweens]))
        for child in node.get('children', []):
            self._walk(key, child, name)

    def relation(self, key, carrier, target):
        if target == carrier:
            return 'self'
        node = self.parent.get((key, target))
        if (key, target) in self.parent:
            n, seen = node, set()
            while n is not None and n not in seen:
                if n == carrier:
                    return 'child'
                seen.add(n)
                n = self.parent.get((key, n))
            n, seen = self.parent.get((key, carrier)), set()
            while n is not None and n not in seen:
                if n == target:
                    return 'parent'
                seen.add(n)
                n = self.parent.get((key, n))
            return 'sibling'
        return 'other'


@dataclass
class PlanRun:
    kind: str                # how it began: 'fresh', 'restart', 'results', 'quit'
    real0: float             # real time of song 0
    stop: float              # song time it stops at
    pauses: list = field(default_factory=list)       # (song time, seconds)
    gap_after: float = 0.0   # real seconds from the stop to the next run's song 0 (menus, loading)

    def real(self, t):
        return self.real0 + t + sum(d for s, d in self.pauses if s < t)

    def game_at(self, real):
        """Game time (song time) at a real time inside this run (stands still in pauses)."""
        t = real - self.real0
        for s, d in self.pauses:
            if t > s:
                t = max(s, t - d)
        return t


class GameModel:
    """What every prop shows at any moment of a session, under one Hypothesis."""

    def __init__(self, art, hyp, plan):
        self.art, self.hyp, self.plan = art, hyp, plan
        self.instances = []          # (run index, start real, step list, key, carrier, end_real_cap)
        for r, run in enumerate(plan):
            fired = set()
            events = list(art.events)
            ours = len(events)
            for name in hyp.game_events.get(run.kind, ()):
                events.append((0.0, name))
            game = set(events[ours:])
            for t, signal in sorted(events):
                if t > run.stop or ((t, signal) not in game and t < hyp.early_lost.get(run.kind, -1)):
                    continue
                if not hyp.repeat and signal in fired:
                    continue
                fired.add(signal)
                for key, carrier, index, scripts in art.receivers.get(signal, ()):
                    lo, hi = art.ranges.get(key, (-1, 99))
                    if not lo <= math.floor(t * 3 / 16) <= hi:
                        continue
                    chosen = {'each': [index], 'first': [0], 'all': range(len(scripts))}[hyp.dual]
                    for c in chosen:
                        if c < len(scripts):
                            self.instances.append((r, run.real(t), scripts[c], key, carrier))
        self.instances.sort(key=lambda item: item[1])

    def _elapsed(self, inst, real, r_now):
        r, start, *_ = inst
        run = self.plan[r]
        stop_real = run.real(run.stop)
        if self.hyp.clock == 'game':
            if r == r_now:
                game = run.game_at(min(real, stop_real)) - run.game_at(start)
                if r != r_now and self.hyp.stale == 'real':
                    game += max(0.0, real - stop_real)
                return game
            game = run.stop - run.game_at(start)
            if self.hyp.stale == 'real':
                game += real - stop_real
            return game
        return real - start

    def _writes(self, steps, elapsed, before):
        """{(op, target): value} the script has written by `elapsed` seconds of script time."""
        out = {}
        for step in steps:
            if step[0] == 'W':
                elapsed -= self.hyp.wait_of(step[1])
                if elapsed < 0:
                    break
                continue
            op, target, start, end, seconds = step
            begin = start if self.hyp.snap else out.get((op, target), before(op, target))
            k = 1.0 if seconds <= 0 else min(1.0, max(0.0, elapsed / seconds))
            out[(op, target)] = tuple(a + (b - a) * k for a, b in zip(begin, end))
            elapsed -= seconds
            if elapsed < 0:
                break
        return out

    def length(self, steps):
        return sum(self.hyp.wait_of(st[1]) if st[0] == 'W' else st[4] for st in steps)

    def _apply(self, values, inst, real, r_now, basis=None):
        r, start, steps, key, carrier = inst
        elapsed = self._elapsed(inst, real, r_now)
        if elapsed < 0:
            return
        basis = values if basis is None else basis

        def before(op, target):
            return basis.get((key, target, op), self.art.rest.get((key, target, op), (0, 0, 0)))
        for (op, target), value in self._writes(steps, elapsed, before).items():
            scope = self.art.relation(key, carrier, target)
            if scope != 'self' and scope not in self.hyp.cross:
                continue
            owner = key if scope != 'other' else self.art.prop_of.get(target, key)
            values[(owner, target, op)] = value

    def raw(self, r_now, t):
        """{(prop, node, op): value} at song time t of run r_now."""
        run = self.plan[r_now]
        real = run.real(t)
        values = dict(self._carried(r_now))
        if r_now and self.hyp.stale == 'real' and run.kind != 'quit':
            prev = self.plan[r_now - 1]
            for inst in self.instances:
                # scripts of the last run still running when it stopped run on
                if inst[0] == r_now - 1 and self._elapsed(inst, prev.real(prev.stop), r_now - 1) < self.length(inst[2]):
                    self._apply(values, inst, real, r_now, basis=self._carried(r_now - 1))
        for inst in self.instances:
            if inst[0] == r_now and inst[1] <= real:
                self._apply(values, inst, real, r_now)
        return values

    def state(self, r_now, t):
        """{prop key: {(op, node name): value}} at song time t of run r_now (for the simulator)."""
        out = {}
        for (key, name, op), value in self.raw(r_now, t).items():
            out.setdefault(key, {})[(op, name)] = np.asarray(value, dtype=float)
        return out

    def _carried(self, r_now):
        if r_now == 0 or not self.hyp.persist.get(self.plan[r_now].kind, False):
            return {}
        cache = self.__dict__.setdefault('_carry', {})
        if r_now not in cache:
            prev = self.plan[r_now - 1]
            cache[r_now] = self.raw(r_now - 1, prev.stop)
        return cache[r_now]


# -- synthetic recordings -----------------------------------------------------------------------------------------------
def default_plan():
    """The owner's script with plausible human timings: (runs, real seconds before run 1)."""
    return [
        PlanRun('fresh', 6.0, 34.2, [], 7.0),
        PlanRun('restart', 0.0, 62.0, [], 9.0),
        PlanRun('results', 0.0, 34.4, [], 11.0),
        PlanRun('quit', 0.0, 34.0, [(20.3, 3.0)], 2.0),
    ]


def _fix_plan(plan):
    real = plan[0].real0
    for i, run in enumerate(plan):
        if i:
            prev = plan[i - 1]
            run.real0 = prev.real(prev.stop) + prev.gap_after
    return plan


_WORKER = {}


def _render_worker(args):
    level, hyp, plan, r, t, size, fov = args
    key = (level, hyp.name)
    if key not in _WORKER:
        preview = _preview()
        scene = preview.Scene(level, encounters=True)
        model = GameModel(Art(level), hyp, plan)

        _WORKER.clear()
        _WORKER[key] = (preview, scene, model)
    preview, scene, model = _WORKER[key]
    state = model.state(r, t)
    view_slice = math.floor(t * 3 / 16)

    def geometry(at, reference_z):
        yield from scene.world
        for name, center, transform, node, scripts, windows in scene.placements:
            if not any(lo <= view_slice <= hi for lo, hi in windows):
                continue
            for triangles, material in preview.transformed(node, transform, state.get(name, {})):
                yield triangles, material, name
    scene.geometry = geometry
    image, _ = preview.render(scene, t, size, eye_x=0.0, eye_y=1.65, speed=3.0, fov=fov)
    return np.asarray(image)


def synthesize(level, hyp, out, *, fps=8, size=(640, 360), fov=94, plan=None, workers=8):
    """Write a synthetic recording (mp4 with the click track's sound) of the owner's script under `hyp`."""
    from multiprocessing import Pool

    plan = _fix_plan(plan or default_plan())
    end_real = plan[-1].real(plan[-1].stop) + 1.0
    count = int(end_real * fps)
    jobs, kinds = [], []
    for i in range(count):
        real = i / fps
        found = None
        for r, run in enumerate(plan):
            if run.real0 - .3 <= real <= run.real(run.stop):
                t = run.game_at(real)
                if not any(s < t and run.real(s) <= real <= run.real(s) + d for s, d in run.pauses):
                    found = (r, t)
        kinds.append(found)
        if found:
            jobs.append((str(level), hyp, plan, found[0], found[1], size, fov))
    with Pool(workers) as pool:
        rendered = pool.map(_render_worker, jobs, chunksize=4)
    # the sound: the click track wherever a run's song plays
    ref = reference_audio()
    audio = np.zeros(int(end_real * AUDIO_RATE) + AUDIO_RATE)
    for run in plan:
        bounds = [0.0] + [s for s, _ in run.pauses] + [run.stop]
        for a, b in zip(bounds, bounds[1:]):
            r0 = int(run.real(a + 1e-6) * AUDIO_RATE)
            seg = ref[int(a * AUDIO_RATE):int(b * AUDIO_RATE)]
            audio[r0:r0 + len(seg)] += seg
    audio += np.random.default_rng(1).normal(0, .01, len(audio))
    with tempfile.TemporaryDirectory() as tmp:
        wav = Path(tmp) / 'a.raw'
        wav.write_bytes((np.clip(audio, -1, 1) * 32000).astype(np.int16).tobytes())
        cmd = ['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{size[0]}x{size[1]}',
               '-r', str(fps), '-i', '-', '-f', 's16le', '-ar', str(AUDIO_RATE), '-ac', '1', '-i', str(wav),
               '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-crf', '20', '-c:a', 'aac', '-shortest', str(out)]
        proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
        frames_iter = iter(rendered)
        blank = np.zeros((size[1], size[0], 3), np.uint8)
        menu = np.full((size[1], size[0], 3), 70, np.uint8)
        for found in kinds:
            proc.stdin.write((next(frames_iter) if found else blank).tobytes())
        proc.stdin.close()
        proc.wait()
    return plan


HYPOTHESES = [
    Hypothesis('clean'),
    Hypothesis('sticky', persist={'restart': True, 'results': True, 'quit': False}, snap=False, stale='real',
               clock='real', wait=('minus', .4), early_lost={'restart': .3, 'results': .3}, repeat=False,
               dual='first', cross=('child',), game_events={'restart': ('OnRestart',)}),
    Hypothesis('mixed', persist={'restart': True, 'results': False, 'quit': False}, snap=True, stale='cancel',
               clock='game', wait=('times', .5), early_lost={'fresh': 1.0, 'restart': 1.0, 'results': 1.0, 'quit': 1.0},
               repeat=True, dual='all', cross=('child', 'sibling')),
]


def expected(hyp):
    """What analyse() must report for a synthetic recording made under `hyp` (the parts it can decide)."""
    exp = {'Q1': {how: hyp.persist[how] for how in ('restart', 'results', 'quit')},
           'Q2': 'snaps to its start' if hyp.snap else 'continues from where it is',
           'Q6': 4 if hyp.repeat else 1,
           'Q7dual': {'each': ('middle', 'big'), 'first': ('left', 'small'), 'all': ('left', 'big')}[hyp.dual],
           'Q7cross': {s: s in hyp.cross for s in ('child', 'sibling', 'other', 'parent')},
           'Q8restart': list(hyp.game_events.get('restart', ())),
           'pause': hyp.clock}
    w = {'exact': 'exact', 'minus': 'short by a constant', 'times': 'proportional', 'skip': 'skipped'}[hyp.wait[0]]
    exp['Q4'] = w
    exp['Q5fresh_first'] = (hyp.early_lost.get('fresh', -1) < .05)
    if hyp.stale == 'real':
        exp['Q3'] = 'running on, by real time' if hyp.clock == 'real' else 'running on, by the game clock'
    else:
        exp['Q3'] = 'frozen' if hyp.persist['restart'] else 'at rest'
    return exp


def check(answers, hyp):
    """[(what, wanted, got, ok)]"""
    exp = expected(hyp)
    rows = []
    for how, want in exp['Q1'].items():
        got = answers['Q1'].get(how)
        rows.append((f'Q1 kept after {how}', want, got, got == want))
    got = answers['Q2'].get(1)
    rows.append(('Q2 run 1', exp['Q2'], got, got == exp['Q2']))
    got = answers['Q6'].get(1)
    rows.append(('Q6 run 1 fills', exp['Q6'], got, got == exp['Q6']))
    got = answers['Q7'].get('dual1', (None,))[0]
    rows.append(('Q7 dual after B', exp['Q7dual'], got, got == exp['Q7dual']))
    for scope, want in exp['Q7cross'].items():
        got = answers['Q7'].get(f'{scope}1')
        rows.append((f'Q7 cross {scope}', want, got, got == want))
    got = answers['Q8'].get(2)
    rows.append(('Q8 run 2 lit', exp['Q8restart'], got, got == exp['Q8restart']))
    got = answers['Q4'].get(1, '')
    rows.append(('Q4 run 1 waits', exp['Q4'], got, got.startswith(exp['Q4'])))
    got = answers['Q4'].get('pause4')
    rows.append(('Q4 pause clock', exp['pause'], got, got == exp['pause']))
    got = answers['Q3'].get('restart', {}).get('Q3.sweep', '')
    rows.append(('Q3 sweep after restart', exp['Q3'], got, got.startswith(exp['Q3'])))
    first = answers['Q5'].get(1, {}).get(.05)
    ok = isinstance(first, float) if exp['Q5fresh_first'] else first in ('never', None)
    rows.append(('Q5 run 1 event at 0.05', 'fired' if exp['Q5fresh_first'] else 'lost', first, ok))
    return rows


def self_test(folder, level, hypotheses=None, fps=8):
    from .levels import probe_restart

    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    pmap = probe_restart.probe_map('A')
    failures = 0
    for hyp in hypotheses or HYPOTHESES:
        video = folder / f'synthetic-{hyp.name}.mp4'
        print(f'== {hyp.name}: rendering {video}')
        synthesize(level, hyp, video, fps=fps)
        runs, readings, fov = read_recording(video, level, fps=fps, width=640)
        text, answers = analyse(runs, readings, pmap)
        (folder / f'synthetic-{hyp.name}.txt').write_text(text)
        print(text)
        for what, want, got, ok in check(answers, hyp):
            failures += not ok
            print(f'  {"ok  " if ok else "FAIL"} {what}: wanted {want}, read {got}')
    print(f'self-test: {failures} failure(s)')
    return failures


def main(argv=None):
    import argparse

    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('video', nargs='?', type=Path)
    parser.add_argument('--level', type=Path, default=ROOT / 'local-scenes' / 'Gunkata Probe - Restart.zip')
    parser.add_argument('--fps', type=float, default=10, help='frames a second read from the recording')
    parser.add_argument('--width', type=int, default=960, help='width the frames are read at')
    parser.add_argument('--fov', type=float, help='horizontal field of view of the recording (found when left out)')
    parser.add_argument('--self-test', type=Path, metavar='FOLDER')
    parser.add_argument('--counter', type=int, nargs=4, metavar=('X', 'Y', 'W', 'H'),
                        help='print the times the loader\'s counter (this box of the video) changes')
    parser.add_argument('--json', type=Path, help='also write the answers here')
    parser.add_argument('--transitions', nargs='+', choices=('restart', 'results', 'quit', 'end'),
                        help='how each run ended, in order, if not as the probe script says (restart results quit)')
    args = parser.parse_args(argv)
    if args.self_test:
        return 1 if self_test(args.self_test, args.level) else 0
    if args.video is None:
        parser.error('give a recording, or --self-test FOLDER')
    if args.counter:
        times = counter_changes(args.video, args.counter)
        print(f'{len(times)} changes of the counter box: ' + ', '.join(f'{t:.2f}' for t in times))
        return 0
    from .levels import probe_restart

    runs, readings, fov = read_recording(args.video, args.level, fps=args.fps, width=args.width, hfov=args.fov)
    text, answers = analyse(runs, readings, probe_restart.probe_map('A'), args.transitions)
    print(text)
    if args.json:
        args.json.write_text(json.dumps(answers, indent=1, default=str))
    return 0


if __name__ == '__main__':
    sys.exit(main())
