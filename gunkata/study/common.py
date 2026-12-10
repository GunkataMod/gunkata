"""Paths and helpers shared by the study readers (gunkata/study).

The readers read the player's own Pistol Whip 1.6.0.2 game file (Quest OBB), opened read-only. Members a reader needs
(data.unity3d, one GeoSet bundle at a time) are copied to a temporary folder and deleted afterwards. Everything they
write goes under the study folder (`local-data/study/` in the repository, or $GUNKATA_STUDY_DIR), which git ignores.
They use only serialized data: UnityPy's typetree reads, Unity's built-in types, byte layouts worked out from the data
and the public MS-NRBF format. No game code is decompiled.
"""
import contextlib, hashlib, json, math, os, shutil, struct, tempfile, zipfile
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[2]
OUT = None        # the study folder; set by configure()
CHARTS = None     # OUT / 'charts'
PACK = None       # OUT / 'pack'
OBB = None        # the game file; set by configure()
_KEPT = {}
DATA_SHA256 = 'cd7e73c5c5b589901db9df601db424b25e8d2ccf4211ba17ed4152efed549f07'   # data.unity3d of 1.6.0.2
U = struct.unpack_from

LEVELS = ['Akuma', 'AnotherDay', 'Arbiter', 'BlackMagic_Edit', 'DarkSkies', 'Death', 'DestinyIsCalling',
          'DownloadTheFuture', 'DownloadTheFutureREMIX', 'Embers', 'EverBurningFlame', 'FistFight', 'FullThrottle',
          'GoodNews', 'HalloweenParty', 'KickingUpDirt', 'LettingGo', 'Lilith', 'Majesty', 'MyMind', 'NobodyWantsYou',
          'NotDeadYet', 'PrettyWaste', 'RUAfraid', 'Religion', 'Replicants', 'Requiem', 'Revelations', 'SayMas',
          'ShortChangeHero', 'Shred', 'Soulbound', 'StrangeCreatures', 'SwordOfTruth', 'TheFall', 'TheGrave',
          'TheHeatSeeker', 'TheHighPriestess', 'TheOtherSonOfOdin', 'TheWayHome', 'Uprising', 'WellWasted', 'Work']

SPEED = 3.0      # m/s; the player is at z = 3 t (the frame of the study's place.py and the pack charts)
HALF = 0.5       # LevelData integer positions (sections, colour shifts, volumes) are 0.5 m voxels


class StudyError(RuntimeError):
    """The study cannot run as asked (no game file, a folder inside the tracked tree, ...)."""


def default_dir():
    """$GUNKATA_STUDY_DIR, else local-data/study in the repository."""
    env = os.environ.get('GUNKATA_STUDY_DIR')
    return Path(env).expanduser() if env else REPO / 'local-data' / 'study'


def check_out(path):
    """Refuse a study folder inside the repository's tracked tree: only local-data/ (git-ignored) or outside it."""
    path = Path(path).expanduser().resolve()
    repo = REPO.resolve()
    if path == repo or repo in path.parents:
        local = repo / 'local-data'
        if not (path == local or local in path.parents):
            raise StudyError('the study writes the game\'s data: put it under local-data/ or outside the repository, '
                             'not in %s' % path)
    return path


def configure(out=None, game_file=None):
    """Point the readers at a study folder (created) and, for the readers that need it, the game file."""
    global OUT, CHARTS, PACK, OBB
    OUT = check_out(out or default_dir())
    OUT.mkdir(parents=True, exist_ok=True)
    CHARTS = OUT / 'charts'
    PACK = OUT / 'pack'
    if game_file is not None:
        OBB = Path(game_file).expanduser()
    return OUT


def level_dir(scene):
    d = OUT / 'levels' / scene
    d.mkdir(parents=True, exist_ok=True)
    return d


@contextlib.contextmanager
def extracted(*members):
    """Copy members of the game file to a temporary folder (a read-only open of the file); yield their paths.

    Members already copied by the running `study` session (see `session`) are reused, not copied again."""
    if OBB is None:
        raise RuntimeError('no game file configured: python3 -m gunkata study --game-file PATH')
    tmp = tempfile.mkdtemp(prefix='gunkata-study-')
    try:
        with zipfile.ZipFile(OBB) as z:
            names = {n.lower(): n for n in z.namelist()}
            out = []
            for m in members:
                if m.lower() in _KEPT:
                    out.append(_KEPT[m.lower()])
                    continue
                real = names.get(m.lower())
                out.append(z.extract(real, tmp) if real else None)
        yield out
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


@contextlib.contextmanager
def session(*members):
    """Keep the named members copied out for the whole run (data.unity3d is read by three readers); delete after."""
    tmp = tempfile.mkdtemp(prefix='gunkata-study-')
    try:
        with zipfile.ZipFile(OBB) as z:
            names = {n.lower(): n for n in z.namelist()}
            for m in members:
                real = names.get(m.lower())
                if real:
                    _KEPT[m.lower()] = z.extract(real, tmp)
        yield {m: _KEPT.get(m.lower()) for m in members}
    finally:
        for m in members:
            _KEPT.pop(m.lower(), None)
        shutil.rmtree(tmp, ignore_errors=True)


def sha256(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()


def files_of(env):
    files, pending = {}, list(env.files.values())
    while pending:
        f = pending.pop()
        if hasattr(f, 'objects') and hasattr(f, 'externals'):
            files[f.name] = f
        elif isinstance(getattr(f, 'files', None), dict):
            pending.extend(f.files.values())
    return files


def quat_m(q):
    x, y, z, w = q
    n = math.sqrt(x * x + y * y + z * z + w * w) or 1.0
    x, y, z, w = x / n, y / n, z / n, w / n
    return np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
                     [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                     [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])


def trs(pos, rot, scale):
    m = np.eye(4)
    m[:3, :3] = quat_m(rot) * np.asarray(scale, float)[None, :]
    m[:3, 3] = pos
    return m


def euler_to_quat(e):
    """Unity Euler angles in degrees (applied Z, then X, then Y) to a quaternion (x, y, z, w)."""
    ex, ey, ez = (math.radians(a) / 2 for a in e)
    cx, sx, cy, sy, cz, sz = math.cos(ex), math.sin(ex), math.cos(ey), math.sin(ey), math.cos(ez), math.sin(ez)
    # q = qy * qx * qz
    w = cy * cx * cz + sy * sx * sz
    x = cy * sx * cz + sy * cx * sz
    y = sy * cx * cz - cy * sx * sz
    z = cy * cx * sz - sy * sx * cz
    return (x, y, z, w)


def hsv_rgb(h, s, v):
    h = (h % 1.0) * 6.0
    i = int(math.floor(h)) % 6
    f = h - math.floor(h)
    p, q, t = v * (1 - s), v * (1 - s * f), v * (1 - s * (1 - f))
    return [(v, t, p), (q, v, p), (p, v, t), (p, q, v), (t, p, v), (v, p, q)][i]


def rgb_hsv(r, g, b):
    mx, mn = max(r, g, b), min(r, g, b)
    d = mx - mn
    if d == 0:
        h = 0.0
    elif mx == r:
        h = ((g - b) / d) % 6
    elif mx == g:
        h = (b - r) / d + 2
    else:
        h = (r - g) / d + 4
    return h / 6.0, (0.0 if mx == 0 else d / mx), mx


def rnd(x, n=4):
    if isinstance(x, (list, tuple)):
        return [rnd(v, n) for v in x]
    if isinstance(x, (float, np.floating)):
        return round(float(x), n)
    return x


def dump(obj, path):
    with open(path, 'w') as f:
        json.dump(obj, f, separators=(',', ':'), default=lambda o: o.tolist() if hasattr(o, 'tolist') else str(o))
