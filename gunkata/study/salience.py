"""Retrain the salience model from your own study: python3 -m gunkata study train-salience --game-file OBB.

    python3 -m gunkata study train-salience --game-file "/path/to/main.2105...obb" --torch-python VENV/bin/python
    python3 -m gunkata study train-salience ... --grid-free          # the variant that does not read bar phase
    python3 -m gunkata study train-salience ... --epochs 1 --scenes Shred,Work   # a quick check that it runs

The shipped weights (gunkata/data/models/, docs/hearing.md "A proposal map") make this unnecessary: it is here so the
model can be rebuilt, checked or changed from the same game, not because hearing needs it.

What it reads, in the study folder (local-data/study/ or --out):
  pack/<Scene>.json     the event packs (python3 -m gunkata study --only geo,layout,pack): each thing's due time on
                        the song's grid, which is what the shipped model learned. Without them it falls back to the
                        charts' written cue times (charts/<Scene>_Hard.json), printed as such: close, not the same.
  songs/INDEX.json      which .wem holds each scene's music (python3 -m gunkata study songs)
and the music itself from your game file: each recording is copied to the temporary folder, decoded with vgmstream-cli,
turned into the same spectrogram `hear salience` reads (gunkata/hear/salience.py) and deleted. Nothing of the songs
is written: the spectrograms stay in memory.

Training needs PyTorch, which Gunkata does not otherwise use and does not install. Give a Python that has it with
--torch-python (or $GUNKATA_TORCH_PYTHON); this command runs the training step there. Writes
<study>/salience/salience.npz (or salience_gridfree.npz) and a card beside it; `hear salience --model PATH` uses it.
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

import numpy as np

from . import common as C

ENEMYISH = {'enemy', 'rider', 'turret', 'bomb', 'boss', 'guard'}
WEM = 'assets/Audio/GeneratedSoundBanks/Android/%s.wem'
LABELS = ('act', 'enemy', 'punch', 'obstacle')


def _sixteenths(beat_times):
    bt = np.asarray(beat_times, float)
    if len(bt) < 2:
        return bt
    steps = [bt[i] + j * (bt[i + 1] - bt[i]) / 4 for i in range(len(bt) - 1) for j in range(4)]
    return np.array(steps + [bt[-1]])


def _label(step_t, items):
    """items: (time, kind, is_punch). The study's rule: the nearest sixteenth, if within 0.6 of a sixteenth."""
    n = len(step_t)
    lab = np.zeros((n, 4), np.uint8)
    dt = step_t[1] - step_t[0] if n > 1 else 0.1
    for t, kind, punch in items:
        i = int(np.argmin(np.abs(step_t - t)))
        if abs(step_t[i] - t) > 0.6 * dt:
            continue
        if kind == 'obstacle':
            lab[i, 0] = lab[i, 3] = 1
        elif kind in ENEMYISH:
            lab[i, 0] = lab[i, 1] = 1
            if punch:
                lab[i, 2] = 1
    return lab


def labels_from_pack(pack):
    """step times, bar phase, labels and bpm from an event pack (gunkata/body's format)."""
    music = pack.get('music') or {}
    step_t = np.asarray(music['step_t'], float) if music.get('step_t') else _sixteenths(pack['grid']['beat_times'])
    items = []
    for e in pack['events']:
        t = e.get('t_contact', e.get('t')) if e['kind'] == 'obstacle' else e.get('t_due')
        if t is not None:
            items.append((float(t), e['kind'], e['kind'] == 'guard' or e.get('range') == 'Near'))
    return step_t, np.arange(len(step_t)) % 16, _label(step_t, items), float(pack['grid']['bpm'])


def labels_from_chart(chart):
    """The fallback without an event pack: the chart's own tempo grid and its written cue times."""
    from .pack import koreography_grid
    grid = koreography_grid(chart, chart['meta']['songLength'])
    step_t = _sixteenths(grid['beat_times'])
    items = []
    kinds = {'Shield': 'guard', 'FlyingBomb': 'bomb', 'Mounted Enemy': 'rider', 'Normal Turret': 'turret',
             'Minigun Turret': 'turret', 'Boss': 'boss'}
    for b in chart['beats']:
        for t in b['targets']:
            kind = kinds.get(t['enemyType'], 'enemy')
            items.append((float(b['time']), kind, kind == 'guard' or t.get('distance') == 'Near'))
        for _ in b['obstacles'] + b['dynamicObstacles']:
            items.append((float(b['time']), 'obstacle', False))
    return step_t, np.arange(len(step_t)) % 16, _label(step_t, items), float(grid['bpm'])


def scene_labels(scene):
    p = C.PACK / ('%s.json' % scene)
    if p.is_file():
        return labels_from_pack(json.loads(p.read_text())) + ('event pack',)
    c = C.CHARTS / ('%s_Hard.json' % scene)
    if not c.is_file():
        raise C.StudyError('no event pack or chart for %s in %s: run the study first (docs/study.md)' % (scene, C.OUT))
    return labels_from_chart(json.loads(c.read_text())) + ('chart cues',)


def songs(scenes=None, log=print):
    """Yield (scene, mel, step_t, phase, labels, bpm, source) for each scene, decoding its music from the game file
    to the temporary folder and deleting it straight after."""
    from gunkata.hear import salience
    from .songs import decoder
    index = C.OUT / 'songs' / 'INDEX.json'
    if not index.is_file():
        raise C.StudyError('run `python3 -m gunkata study songs --game-file ...` first: it finds each scene\'s music')
    mapping = json.loads(index.read_text())['scene_wem']
    todo = [s for s in (scenes or C.LEVELS) if s in mapping]
    missing = [s for s in (scenes or C.LEVELS) if s not in mapping]
    if missing:
        log('no music found for: %s' % ', '.join(missing))
    vgm = decoder()
    tmp = Path(tempfile.mkdtemp(prefix='gunkata-salience-'))
    log('music is decoded to %s one recording at a time and deleted; only spectrograms in memory are used' % tmp)
    mels = {}
    try:
        with zipfile.ZipFile(C.OBB) as z:
            for scene in todo:
                wem = mapping[scene]
                if wem not in mels:
                    src = z.extract(WEM % wem, tmp)
                    wav = tmp / ('%s.wav' % wem)
                    subprocess.run([vgm, '-o', str(wav), src], check=True, stdout=subprocess.DEVNULL)
                    os.remove(src)
                    y, _ = salience.decode(wav)
                    wav.unlink()
                    mels = {wem: salience.log_mel(y)}           # one recording held at a time
                step_t, phase, lab, bpm, source = scene_labels(scene)
                yield scene, mels[wem], step_t, phase, lab, bpm, source
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def torch_works():
    """True when this Python imports PyTorch and it can hand arrays to numpy (a torch built for another numpy
    imports but cannot)."""
    try:
        import torch
        torch.zeros(1).numpy()
        return True
    except Exception:
        return False


def torch_python(given=None):
    """A Python with PyTorch: the given one, $GUNKATA_TORCH_PYTHON, or this one if it has a working torch."""
    for p in (given, os.environ.get('GUNKATA_TORCH_PYTHON')):
        if p:
            return p
    if torch_works():
        return sys.executable
    raise C.StudyError('training the salience model needs PyTorch, which Gunkata does not install. The shipped '
                       'weights make retraining unnecessary. To retrain, make a venv with torch (pip install torch '
                       'numpy scipy) and give its python with --torch-python (or $GUNKATA_TORCH_PYTHON).')


def run(game_file, out=None, scenes=None, grid_free=False, epochs=8, torch_py=None, output=None, log=print):
    C.configure(out, game_file)
    if C.OBB is None or not Path(C.OBB).is_file():
        raise C.StudyError('train-salience reads the music from your own game file: --game-file PATH')
    py = torch_python(torch_py)
    cmd = [py, '-m', 'gunkata.study.salience_train', '--out', str(C.OUT), '--game-file', str(C.OBB),
           '--epochs', str(epochs)]
    if scenes:
        cmd += ['--scenes', ','.join(scenes)]
    if grid_free:
        cmd.append('--grid-free')
    if output:
        cmd += ['-o', str(output)]
    if Path(py).resolve() == Path(sys.executable).resolve():
        from . import salience_train
        return salience_train.main(cmd[3:])
    log('training with %s' % py)
    sys.stdout.flush()
    return subprocess.call(cmd, cwd=str(C.REPO))
