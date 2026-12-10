"""python3 -m gunkata study: read the built-in levels from the player's own game file into local-data/study/.

    .venv/bin/python -m gunkata study --game-file "/path/to/main.2105.com.cloudheadgames.pistolwhip.obb"
    .venv/bin/python -m gunkata study --game-file ... --only charts          # the charts alone (about 2 min)
    python3 -m gunkata study songs --game-file ...                          # the built-in songs' onset and loudness table
    python3 -m gunkata study train-salience --game-file ... --torch-python VENV/bin/python   # retrain hear salience

Steps, in order (each reads what the earlier ones wrote; --only runs a subset, --scenes a few levels):
  charts   every chart (Hard, Normal, Easy) of every scene, the sets, the level index         needs UnityPy (.venv)
  world    baked worlds, props, prefabs with meshes and animation keys, LevelData, set pieces, colours, markers
                                                                                                needs UnityPy (.venv)
  geo      0.5 m occupancy grids of each world, and its triangles (for the eyes)              needs UnityPy (.venv)
  layout   every enemy's staging in those grids, places per 10 m                                 needs scipy (python3)
  pack     one event per enemy and obstacle (the format gunkata/body reads)
  derive   every enemy against the named places, a lane timeline per level, COVERAGE.md        needs scipy

Nothing is written outside the study folder (local-data/study/, or $GUNKATA_STUDY_DIR; never inside the tracked
tree). The game file is opened read-only and checked against the 1.6.0.2 original by sha256; members are copied to the
system temporary folder and deleted afterwards. The music is read only by `study songs`, which keeps the onset and
loudness table and deletes the audio. See docs/study.md.
"""
import argparse
import shutil
import sys
import tempfile
import time
from pathlib import Path

from . import common as C

STEPS = ('charts', 'world', 'geo', 'layout', 'pack', 'derive')
UNITY = ('charts', 'world', 'geo')
DATA = 'assets/bin/Data/data.unity3d'
RESOURCE = 'assets/bin/Data/sharedassets1.resource'


def _check_game_file(path):
    if path is None:
        raise C.StudyError('the study reads your own game file: --game-file "/path/to/main.2105.com.cloudheadgames.'
                           'pistolwhip.obb" (Quest, 1.6.0.2). A Steam folder is not read yet.')
    path = Path(path).expanduser()
    if not path.is_file():
        raise C.StudyError('No such file: %s' % path)
    import zipfile
    if not zipfile.is_zipfile(path):
        raise C.StudyError('%s is not the Quest game file (an OBB, which is a ZIP).' % path.name)
    return path


def _verify(data_path):
    digest = C.sha256(data_path)
    if digest != C.DATA_SHA256:
        raise C.StudyError('This is not the game data of Pistol Whip 1.6.0.2 (sha256 %s...). The study reads the '
                           'original file only: use your saved original, not a file patched by the mod kit.'
                           % digest[:12])


def run(game_file=None, out=None, only=None, scenes=None, log=print):
    steps = [s for s in STEPS if not only or s in only]
    needs_game = any(s in UNITY for s in steps)
    out = C.configure(out, _check_game_file(game_file) if needs_game else game_file)
    scenes = list(scenes) if scenes else None
    t0 = time.time()
    log('study folder: %s' % out)
    # The readers of the game file need UnityPy (the mod kit's .venv); the measuring steps need scipy (python3).
    # Run each group with the interpreter that has its packages.
    if needs_game and not _has('UnityPy'):
        _delegate(_venv_python(), [s for s in steps if s in UNITY], out, scenes, log)
        steps, needs_game = [s for s in steps if s not in UNITY], False
    later = [s for s in steps if s not in UNITY]
    if later and not _has('scipy'):
        if needs_game:
            run(game_file, out, set(s for s in steps if s in UNITY), scenes, log)
        _delegate(shutil.which('python3') or 'python3', later, out, scenes, log)
        return out
    if needs_game:
        log('game file: %s (read only; members copied to %s and deleted after)' % (C.OBB, tempfile.gettempdir()))
        with C.session(DATA, RESOURCE) as kept:
            if kept[DATA] is None:
                raise C.StudyError('%s has no %s: not the Pistol Whip game file.' % (C.OBB.name, DATA))
            _verify(kept[DATA])
            log('data.unity3d is the 1.6.0.2 original')
            if 'charts' in steps:
                _charts(kept[DATA], log)
            if 'world' in steps:
                _world(scenes, log)
            if 'geo' in steps:
                _geo(scenes, log)
    if 'layout' in steps:
        _layout(scenes, log)
    if 'pack' in steps:
        from . import pack
        log('-- pack')
        pack.main(scenes)
    if 'derive' in steps:
        from . import coverage, derive
        log('-- derive')
        derive.main(scenes or C.LEVELS)
        coverage.main(scenes)
    log('done in %.0f s' % (time.time() - t0))
    return out


def _charts(data, log):
    from . import cache, charts, index
    log('-- charts')
    c = cache.build(data)
    charts.main(c, C.CHARTS)
    index.main(C.OUT)


def _world(scenes, log):
    from . import assemble, geosets, leveldata, prefabs
    log('-- world')
    geosets.main(scenes)
    leveldata.main()
    prefabs.main()
    assemble.main(scenes or C.LEVELS)


def _has(module):
    import importlib.util
    return importlib.util.find_spec(module) is not None


def _venv_python():
    for p in (C.REPO / '.venv' / 'bin' / 'python', C.REPO / '.venv' / 'Scripts' / 'python.exe'):
        if p.is_file():
            return str(p)
    raise C.StudyError('reading the game file needs UnityPy: make the mod kit\'s .venv (CLAUDE.md step 1) or run '
                       'this command with a Python that has it')


def _delegate(python, steps, out, scenes, log):
    import subprocess
    cmd = [python, '-m', 'gunkata.study', '--out', str(out), '--only', ','.join(steps)]
    if C.OBB is not None:
        cmd += ['--game-file', str(C.OBB)]
    if scenes:
        cmd += ['--scenes', ','.join(scenes)]
    log('running %s with %s' % (','.join(steps), python))
    if subprocess.call(cmd, cwd=str(C.REPO)) != 0:
        raise C.StudyError('the %s step(s) failed' % ','.join(steps))


def _geo(scenes, log):
    from .layout import decode_geosets, tris
    log('-- geo')
    decode_geosets.run(str(C.OBB), str(C.OUT / 'layout' / 'geo'), scenes or C.LEVELS, ['hard'])
    tris.main(scenes)


def _layout(scenes, log):
    from .layout import analyze, grids
    from .layout import layout_lib as L
    log('-- layout')
    for sc in scenes or C.LEVELS:
        ch = L.load_chart(sc, 'Hard')
        grid = grids.FirstPartyGrid(sc, 'Hard')
        features = C.OUT / 'features' / (sc + '.json')
        analyze.run_one('%s_Hard' % sc, grid, L.enemies_of(ch), L.obstacles_of(ch), ch['meta']['songLength'],
                        str(features))
        log('   %s' % sc)


def main(argv=None):
    ap = argparse.ArgumentParser(prog='python3 -m gunkata study', description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('what', nargs='?', choices=('read', 'songs', 'train-salience'), default='read',
                    help='read (default): charts, worlds, layout, pack, derive; songs: the songs\' onset table; '
                         'train-salience: retrain the hear-salience model (needs PyTorch; the shipped weights make '
                         'it unnecessary)')
    ap.add_argument('--game-file', help='your own Pistol Whip 1.6.0.2 OBB (read only)')
    ap.add_argument('--out', help='study folder (default local-data/study, or $GUNKATA_STUDY_DIR)')
    ap.add_argument('--only', help='comma-separated steps: ' + ','.join(STEPS))
    ap.add_argument('--scenes', help='comma-separated scene names (default: the 43 built-in levels)')
    ap.add_argument('--features', action='store_true',
                    help='songs: also separate stems and write the full features, music and structure tables '
                         '(needs demucs and the study venv; slow)')
    ap.add_argument('--features-python', help='songs --features: the study venv\'s python (song_features.py)')
    ap.add_argument('--jobs', type=int, default=4, help='songs: parallel analyses')
    ap.add_argument('--grid-free', action='store_true', help='train-salience: the variant without the bar phase')
    ap.add_argument('--epochs', type=int, default=8, help='train-salience: epochs (default 8, as shipped)')
    ap.add_argument('--torch-python', help='train-salience: a Python with PyTorch (or $GUNKATA_TORCH_PYTHON)')
    ap.add_argument('-o', dest='output', help='train-salience: where to write the weights (default '
                                              '<study>/salience/salience.npz)')
    a = ap.parse_args(argv)
    try:
        scenes = a.scenes.split(',') if a.scenes else None
        if a.what == 'train-salience':
            from . import salience
            return salience.run(a.game_file, a.out, scenes=scenes, grid_free=a.grid_free, epochs=a.epochs,
                                torch_py=a.torch_python, output=a.output)
        if a.what == 'songs':
            from . import songs
            songs.run(a.game_file, a.out, scenes=scenes, features=a.features, features_python=a.features_python,
                      jobs=a.jobs)
            return 0
        only = set(a.only.split(',')) if a.only else None
        if only and only - set(STEPS):
            ap.error('unknown step: %s' % ', '.join(sorted(only - set(STEPS))))
        run(a.game_file, a.out, only, scenes)
        return 0
    except C.StudyError as e:
        print('study: %s' % e, file=sys.stderr)
        return 2


if __name__ == '__main__':
    sys.exit(main())
