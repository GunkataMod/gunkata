"""Where enemies stand and where they come from, measured against the first-party levels.

    python3 tools/check_staging.py "local-scenes/Name.zip"
    python3 tools/check_staging.py "local-scenes/Name.zip" --json
    python3 tools/check_staging.py "local-scenes/Name.zip" --barren-seconds 10 --strict

The level's solid scenery (its ground mesh and every prop, moving ones posed at the moment that matters; the
obstacle shells left out, as the first-party measurements have no obstacles either; see-through materials are not
solid) is laid on a 0.5 m grid round the lane, and every enemy is measured on it. docs/layout.md explains the
vocabulary and the numbers.

WARN
  perch     a raised enemy stands on a bare pad: what is under its feet is a small body of its own (under 6 m2 in plan
            or under 3 m across) more than a metre from any other structure, on a pole to the ground or floating.
            The first-party levels stand a median 12 % of their raised enemies on such a thing, and almost never on
            a pole (1 %). Fix: stand it on architecture that belongs to the place: a ledge or balcony on a wall that
            rises past it, a roof or wall top, a bridge or catwalk over the lane (docs/layout.md, "Raised enemies").
  nothing   an enemy appears in the player's view, within 18 m, not dropping from above, with nothing at least 1 m tall
            within 2 m of where it appears: it comes "out of nothing". Fix: a door, an alley mouth, a parapet, crates,
            a column or a wall end to come out of or from behind (docs/layout.md, "How enemies enter").
  barren    a stretch of lane longer than --barren-seconds (10 s) whose sides, within 9 m, have less built on them
            than the first-party 10th percentile, with no roof over the lane; the line says how many enemies are in it.
  lonely    a stretch longer than --barren-seconds where, in every 13 s, three or more enemies act and three
            quarters of them or more have nothing 1 m tall within 4 m of where they stand (a bare pad and a thin post
            do not count): the enemies stand about in empty space. The first-party levels have a median 11 % of
            such 13 s spans; the line says how many enemies are in the stretch.
note
  signature the level's layout numbers beside the 10th percentile, median and 90th percentile of the 43 first-party
            Hard levels (tools/official_study/layout_reference.json; aggregates only).

Exit status 0, or with --strict 1 when the share of raised enemies on bare pads or of enemies out of nothing is above
the first-party 90th percentile. A desktop estimate from the level's data: the paths are the sequences' straight
moves, the grid is 0.5 m, and what reads as belonging to a place is for the person in the headset to say.
"""
import argparse
from collections import Counter
from dataclasses import dataclass, field
import json
import math
from pathlib import Path
import sys
import zipfile

import numpy as np
from scipy import ndimage

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

CELL = 0.5
X0, Y0, Z0 = -16.0, -6.0, -16.0
NX, NY = 64, 64
DEPTH = {'Near': 4.0, 'Middle': 12.0, 'Far': 24.0}
SPEED = 3.0
EYE = 1.6
WINDOW = 10.0               # metres of travel per layout window
NEAR = 18.0                 # an appearance nearer than this is in clear view (the fog closes in beyond ~15-17 m)
BESIDE = 2.0                # "nothing within 2 m"
PAD_PLAN = 6.0              # m2: a support smaller than this in plan ...
PAD_SPAN = 3.0              # ... or narrower than this is a pad of its own
PAD_GAP = 1.0               # ... unless it stands within this of a bigger structure
REFERENCE = HERE / 'official_study' / 'layout_reference.json'
FLYERS = {'FlyingBomb'}


# -- the grid ------------------------------------------------------------------------------------------------------

def tri_samples(tris, step=0.2):
    """Points on triangles (n, 3, 3) no further apart than about `step`."""
    tris = np.asarray(tris, float)
    if not len(tris):
        return np.zeros((0, 3))
    a, b, c = tris[:, 0], tris[:, 1], tris[:, 2]
    longest = np.max(np.stack([np.linalg.norm(b - a, axis=1), np.linalg.norm(c - b, axis=1),
                               np.linalg.norm(a - c, axis=1)]), axis=0)
    k = np.clip(np.ceil(longest / step).astype(int), 1, 300)
    out = []
    for n in np.unique(k):
        sel = k == n
        i, j = np.meshgrid(np.arange(n + 1), np.arange(n + 1), indexing='ij')
        keep = (i + j) <= n
        u, v = (i[keep] / n)[None, :, None], (j[keep] / n)[None, :, None]
        A, B, C = a[sel][:, None], b[sel][:, None], c[sel][:, None]
        out.append((A + (B - A) * u + (C - A) * v).reshape(-1, 3))
    return np.concatenate(out)


def cz(z, off=0):
    return int(math.floor((z - Z0) / CELL)) - off


def cx(x):
    return int(math.floor((x - X0) / CELL))


def cy(y):
    return int(math.floor((y - Y0) / CELL))


class Grid:
    """Solid cells round the lane: [z, y, x], 0.5 m, x -16..16, y -6..26, z from -16. `names` labels static cells."""

    def __init__(self, length):
        self.nz = int((length + 48 - Z0) / CELL)
        self.solid = np.zeros((self.nz, NY, NX), bool)
        self.pads = None            # cells of the bare pads raised enemies stand on (not structure to come out of)
        self.owner = np.full((self.nz, NY, NX), -1, np.int32)
        self.names = []
        self.poser = None           # f(zlo, zhi, t) -> triangles of moving scenery there at t, with names

    def mark(self, triangles, name=None, grid=None, owner=None, offset=0):
        tri = np.asarray(triangles, float).reshape(-1, 3, 3)
        keep = (tri[:, :, 0].min(1) < 16.5) & (tri[:, :, 0].max(1) > -16.5) & (tri[:, :, 1].max(1) > Y0) & \
            (tri[:, :, 1].min(1) < 26)
        tri = tri[keep]
        if not len(tri):
            return
        p = tri_samples(tri)
        iz = np.floor((p[:, 2] - Z0) / CELL).astype(int) - offset
        iy = np.floor((p[:, 1] - Y0) / CELL).astype(int)
        ix = np.floor((p[:, 0] - X0) / CELL).astype(int)
        grid = self.solid if grid is None else grid
        owner = self.owner if owner is None else owner
        ok = (ix >= 0) & (ix < NX) & (iy >= 0) & (iy < NY) & (iz >= 0) & (iz < grid.shape[0])
        grid[iz[ok], iy[ok], ix[ok]] = True
        if name is not None:
            if name not in self.names:
                self.names.append(name)
            owner[iz[ok], iy[ok], ix[ok]] = self.names.index(name)

    def structure(self, g, a):
        """`g` (a window starting at z index a) without the bare pads: what an enemy could stand by or come out of."""
        if self.pads is None:
            return g
        return g & ~self.pads[a:a + len(g)]

    def window(self, zlo, zhi, t=None):
        """(solid, first z index, owner) for zlo..zhi, with moving scenery posed at t."""
        a = max(0, cz(zlo))
        b = min(self.nz, cz(zhi) + 1)
        if t is None or self.poser is None:
            return self.solid[a:b], a, self.owner[a:b]
        g, own = self.solid[a:b].copy(), self.owner[a:b].copy()
        for name, tri in self.poser(zlo, zhi, t):
            self.mark(tri, name, g, own, a)
        return g, a, own

    def name(self, own, cell):
        o = int(own[cell]) if own is not None else -1
        return self.names[o] if o >= 0 else 'ground'


def scene_grid(scene):
    """The grid of a level loaded by tools/preview_scene.Scene (encounters=True)."""
    import preview_scene as ps
    grid = Grid(scene.duration * SPEED)
    for tri, _, name in scene.world:
        grid.mark(tri, 'ground')
    moving = []
    for name, center, transform, node, scripts, windows in scene.placements:
        if name.startswith('Shell'):
            continue
        if scripts:
            moving.append((name, center, transform, node, scripts, windows))
            continue
        tris = [t for t, m in ps.transformed(node, transform, {}) if not ps.see_through(m)]
        if tris:
            grid.mark(np.concatenate(tris), name)

    def poser(zlo, zhi, t):
        view = math.floor(t * SPEED / 16)
        for name, center, transform, node, scripts, windows in moving:
            if not any(lo <= view <= hi for lo, hi in windows) or abs(center[2] - (zlo + zhi) / 2) > 90:
                continue
            tris = [tt for tt, m in ps.transformed(node, transform, ps.tween_values(scripts, scene.events, t))
                    if not ps.see_through(m)]
            if tris:
                tri = np.concatenate(tris)
                mid = tri[:, :, 2].mean(1)
                tri = tri[(mid > zlo - 2) & (mid < zhi + 2)]
                if len(tri):
                    yield name, tri
    grid.poser = poser if moving else None
    return grid


# -- enemies -------------------------------------------------------------------------------------------------------

def quaternion_matrix(q):
    x, y, z, w = q
    n = math.sqrt(x * x + y * y + z * z + w * w) or 1.0
    x, y, z, w = x / n, y / n, z / n, w / n
    return np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
                     [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                     [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])


def sequence_table(data):
    """{name: (moves, lead)} from a parsed .pw_seq: moves are (start, duration, first, last) local points."""
    table = {}
    for seq in data['sequences']:
        moves, ends = [], []
        for action in seq.get('enemySequence', ()):
            p = action['properties']
            start, length = float(p.get('SequenceStartTime', 0)), float(p.get('Duration', 0))
            ends.append(start + length)
            if action['enemyAction'] == 'EnemyActionMove':
                first = np.array([float(v) for v in p.get('LocalStartingPoint', '0,0,0').split(',')])
                last = np.array([float(v) for v in (p.get('LocalEndingPoint') or p.get('destinationPoint', '0,0,0')).split(',')])
                moves.append((start, length, first, last))
        moves.sort(key=lambda m: m[0])
        table[seq['name']] = (moves, float(seq.get('playerActionLerp', 0) or 0) * max(ends, default=0))
    return table


def _pose(moves, t):
    off = np.zeros(3)
    for start, length, first, last in moves:
        if start > t:
            break
        f = min(1.0, (t - start) / length) if length > 0 else 1.0
        off = first + (last - first) * f
        if f < 1:
            break
    return off


@dataclass
class Enemy:
    cue: float
    kind: str
    column: float
    row: float
    distance: str
    sequence: str
    action: np.ndarray                  # feet at the cue
    facing: np.ndarray
    moves: list
    lead: float
    spawn: np.ndarray = None            # feet when it appears
    facts: dict = field(default_factory=dict)

    def at(self, t):
        rel = min(max(t - (self.cue - self.lead), 0.0), self.lead) if self.lead else 0.0
        return self.action + self.facing @ (_pose(self.moves, rel) - _pose(self.moves, self.lead))

    @property
    def raised(self):
        return self.action[1] >= 1.0

    def label(self):
        return (f'{self.cue:.2f}s {self.kind} column {self.column:+g} row {self.row:g} {self.distance} {self.sequence}')


def make_enemy(cue, kind, column, row, distance, offset, sequence, table):
    moves, lead = table.get(sequence, ([], 0.0))
    offset = list(offset) + [0.0] * (7 - len(offset))
    facing = quaternion_matrix(offset[3:7]) if any(offset[3:7]) else np.eye(3)
    action = np.array([3.0 * column, 4.0 * row, cue * SPEED + DEPTH.get(distance, 12.0)]) + np.asarray(offset[:3], float)
    enemy = Enemy(cue, kind, column, row, distance, sequence, action, facing, moves, lead)
    enemy.spawn = enemy.at(cue - lead)
    return enemy


def level_enemies(scene, table):
    out = []
    for row in scene.beat_data:
        cue = float(row['time'])
        for t in row['targets']:
            column, height = (float(v) for v in str(t['placement']).split(','))
            offset = [float(v) for v in str(t.get('enemyOffset', '0,0,0,0,0,0,1')).split(',')]
            out.append(make_enemy(cue, t['enemyType'], column, height, t['distance'], offset, t['enemySequence'], table))
    return out


# -- measurements --------------------------------------------------------------------------------------------------

def occluded(g, off, eye, target, skip_start=.5, skip_end=.6):
    d = target - eye
    n = float(np.linalg.norm(d))
    steps = np.arange(skip_start, n - skip_end, .2)
    if not len(steps):
        return False
    pts = eye + np.outer(steps / n, d)
    iz = np.floor((pts[:, 2] - Z0) / CELL).astype(int) - off
    iy = np.floor((pts[:, 1] - Y0) / CELL).astype(int)
    ix = np.floor((pts[:, 0] - X0) / CELL).astype(int)
    ok = (iz >= 0) & (iz < g.shape[0]) & (iy >= 0) & (iy < g.shape[1]) & (ix >= 0) & (ix < g.shape[2])
    return bool(g[iz[ok], iy[ok], ix[ok]].any())


def hidden_share(g, off, eye, foot):
    """Share of three sight lines (knee, chest, head) that scenery blocks."""
    return sum(occluded(g, off, eye, foot + np.array([0, h, 0])) for h in (.6, 1.2, 1.7)) / 3


def support(g, off, foot):
    """The highest solid cell within 1.25 m below to 0.3 m above the feet, in the 3 x 3 columns round them."""
    z, x = cz(foot[2], off), cx(foot[0])
    hi, lo = cy(foot[1] + .3), max(0, cy(foot[1] - 1.25))
    best = None
    for dz in (-1, 0, 1):
        for dx in (-1, 0, 1):
            zz, xx = z + dz, x + dx
            if not (0 <= zz < g.shape[0] and 0 <= xx < g.shape[2]) or hi < lo:
                continue
            hits = np.nonzero(g[zz, lo:hi + 1, xx])[0]
            if len(hits) and (best is None or lo + hits[-1] > best[1]):
                best = (zz, lo + hits[-1], xx)
    return best


def rising_near(g, off, foot, radius, lo=.4, hi=3.0):
    """Horizontal distance to the nearest thing that rises at least 1 m above the feet (a wall, column, crate,
    parapet; not a floor), between foot+lo and foot+hi, within `radius`; None if there is none."""
    z, x = cz(foot[2], off), cx(foot[0])
    r = int(math.ceil(radius / CELL))
    ya, yb = max(0, cy(foot[1] + lo)), min(g.shape[1], cy(foot[1] + hi) + 1)
    za, zb = max(0, z - r), min(g.shape[0], z + r + 1)
    xa, xb = max(0, x - r), min(g.shape[2], x + r + 1)
    if za >= zb or xa >= xb or ya >= yb:
        return None
    block = g[za:zb, ya:yb, xa:xb]
    tall = g[za:zb, max(ya, cy(foot[1] + 1.0)):yb, xa:xb].any(1)
    hz, hx = np.nonzero(bodies((block.sum(1) >= 2) & tall))
    if not len(hz):
        return None
    d = np.hypot((hz + za - z) * CELL, (hx + xa - x) * CELL)
    d = d[d <= radius]
    return float(d.min()) if len(d) else None


def bodies(plan, cells=4):
    """A plan mask without the parts smaller than `cells` cells (1 m2): poles, lamp posts, a single thin post."""
    labels, n = ndimage.label(plan, structure=np.ones((3, 3)))
    if not n:
        return plan
    sizes = np.bincount(labels.ravel())
    keep = sizes >= cells
    keep[0] = False
    return keep[labels]


def standing_body(g, off, cell, half=8.0):
    """The connected solid above 0.5 m that holds the support cell: plan area, extent, whether it reaches the ground,
    whether it rises past the feet, and (for a small one) the gap to the nearest other structure."""
    zz, yy, xx = cell
    r = int(half / CELL)
    za, zb = max(0, zz - r), min(g.shape[0], zz + r + 1)
    xa, xb = max(0, xx - r), min(g.shape[2], xx + r + 1)
    ya, yb = cy(.5) + 1, min(g.shape[1], yy + 16)
    if yy < ya:
        return None
    block = g[za:zb, ya:yb, xa:xb]
    labels, _ = ndimage.label(block, structure=np.ones((3, 3, 3)))
    me = labels[zz - za, yy - ya, xx - xa]
    if not me:
        return None
    comp = labels == me
    pz, py, px = np.nonzero(comp)
    plan = float(comp.any(1).sum()) * CELL * CELL
    gap = None
    if plan < PAD_PLAN or max(np.ptp(px), np.ptp(pz)) * CELL + CELL < PAD_SPAN:
        other = block & ~comp
        if other.any():
            gap = float((ndimage.distance_transform_edt(~other) * CELL)[comp].min())
    return {'plan': round(plan, 2), 'span': round(float(max(np.ptp(px), np.ptp(pz)) + 1) * CELL, 1),
            'grounded': bool(py.min() == 0), 'rises': bool(py.max() + ya > yy + 2), 'gap': gap,
            'cells': (pz + za + off, py + ya, px + xa)}


def deck_spans_lane(g, off, cell, radius=6.0):
    zz, yy, xx = cell
    r = int(radius / CELL)
    za, zb = max(0, zz - r), min(g.shape[0], zz + r + 1)
    xa, xb = max(0, xx - r), min(g.shape[2], xx + r + 1)
    band = g[za:zb, max(0, yy - 1):yy + 2, xa:xb].any(1)
    labels, _ = ndimage.label(band)
    me = labels[zz - za, xx - xa]
    if not me:
        return False
    xs = (np.nonzero(labels == me)[1] + xa) * CELL + X0 + CELL / 2
    return bool(xs.min() < -1.0 and xs.max() > 1.0)


def stand_kind(g, off, enemy):
    """What a raised enemy stands on: ledge (a wall rises past it), top (roof, wall or tower top), bridge (over the
    lane), slab (small, against a bigger structure), pole-pad, floating-pad, or none."""
    cell = support(g, off, enemy.action)
    if cell is None:
        return 'none', None, None
    body = standing_body(g, off, cell)
    if body is None:
        return 'low', cell, None
    small = body['plan'] < PAD_PLAN or body['span'] < PAD_SPAN
    if small:
        if body['gap'] is not None and body['gap'] <= PAD_GAP:
            return 'slab', cell, body
        return ('pole-pad' if body['grounded'] else 'floating-pad'), cell, body
    if deck_spans_lane(g, off, cell) and abs(enemy.action[0]) < 5:
        return 'bridge', cell, body
    return ('ledge' if body['rises'] else 'top'), cell, body


def _span(enemy):
    t0 = enemy.cue - enemy.lead
    return t0, min(t0 * SPEED, enemy.spawn[2], enemy.action[2]) - 8, max(enemy.spawn[2], enemy.action[2]) + 8


def stand(grid, enemy):
    """What a raised enemy stands on (enemy.facts['stand']); a bare pad's cells go into grid.pads."""
    if not enemy.raised:
        return
    t0, zlo, zhi = _span(enemy)
    g, off, own = grid.window(zlo, zhi, enemy.cue)
    kind, cell, body = stand_kind(g, off, enemy)
    f = enemy.facts
    f['stand'] = kind
    f['stand_on'] = grid.name(own, cell) if cell is not None else None
    if f['stand_on'] and f['stand_on'].startswith('Perch') and kind not in ('pole-pad', 'floating-pad'):
        # A perch from gunkata/perches.py is a pad whatever stands near it: a wall beside it does not make it a ledge.
        kind = f['stand'] = 'pole-pad' if f['stand_on'] and body and body.get('grounded') else 'floating-pad'
    if body is not None and kind in ('pole-pad', 'floating-pad'):
        if grid.pads is None:
            grid.pads = np.zeros(grid.solid.shape, bool)
        z, y, x = body['cells']
        ok = (z >= 0) & (z < grid.nz)
        grid.pads[z[ok], y[ok], x[ok]] = True
    if body is not None:
        body = {k: v for k, v in body.items() if k != 'cells'}
    f['body'] = body


def measure(grid, enemy):
    """Fill enemy.facts: what is round it when it appears and where it acts, whether it is hidden when it appears.
    Call stand() for every enemy first, so that the bare pads are known."""
    A, S = enemy.action, enemy.spawn
    t0, zlo, zhi = _span(enemy)
    eye = np.array([0.0, EYE, t0 * SPEED])
    f = enemy.facts
    if enemy.raised and 'stand' not in f:
        stand(grid, enemy)
    g, off, own = grid.window(zlo, zhi, enemy.cue)
    f['near_action'] = rising_near(grid.structure(g, off), off, A, 4.0)
    gs, offs, _ = grid.window(zlo, zhi, t0)
    f['hidden'] = hidden_share(gs, offs, eye, S)
    f['near_spawn'] = rising_near(grid.structure(gs, offs), offs, S, 4.0)
    f['ahead'] = float(S[2] - t0 * SPEED)
    f['drop'] = float(S[1] - A[1])
    f['run'] = float(np.hypot(*(A - S)[[0, 2]]))
    f['nothing'] = (enemy.kind not in FLYERS and f['hidden'] < .67 and
                    (f['near_spawn'] is None or f['near_spawn'] > BESIDE) and f['ahead'] < NEAR and f['drop'] < 1.5)
    f['bare_pad'] = enemy.raised and f.get('stand') in ('pole-pad', 'floating-pad')
    return f


def windows(grid, length):
    """Per WINDOW metres of travel: side fill within 6, 9 and 12 m, the nearest wall at body height, roof over the lane."""
    out = []
    xs = (np.arange(NX) + .5) * CELL + X0
    ys = (np.arange(NY) + .5) * CELL + Y0
    body = (ys > .75) & (ys < 15)
    ax = np.abs(xs)
    for z in np.arange(0, length, WINDOW):
        a, b = cz(z), cz(z + WINDOW)
        block = grid.structure(grid.solid[a:b], a)
        if not len(block):
            break
        fill = bodies(block[:, body, :].any(1))
        w = {'z': float(z), 't': round(float(z) / SPEED, 2)}
        for n in (6, 9, 12):
            w[f'fill{n}'] = round(float(fill[:, (ax > 1.5) & (ax <= n)].mean()), 3)
        band = block[:, (ys > .75) & (ys < 3), :].any(1)
        near = []
        for row in band:
            hit = ax[row & (ax > 1.0)]
            near.append(hit.min() if len(hit) else 16.0)
        w['clear'] = round(float(np.median(near)), 2)
        w['roof'] = round(float(block[:, (ys > 2.6) & (ys < 15), :][:, :, ax < 1.5].any((1, 2)).mean()), 2)
        out.append(w)
    return out


def obstacle_gates(grid, rows):
    """Share of obstacles with structure within 3 m on both sides at 0.5-2.2 m (in a gate)."""
    xs = (np.arange(NX) + .5) * CELL + X0
    ys = (np.arange(NY) + .5) * CELL + Y0
    gates = total = 0
    for row in rows:
        t = float(row['time'])
        for _ in list(row.get('obstacles', ())) + list(row.get('dynamicObstacles', ())):
            z = t * SPEED + .5
            g, off, _o = grid.window(z - 3, z + 3, t)
            iz = cz(z, off)
            if not 0 <= iz < g.shape[0]:
                continue
            seen = g[max(0, iz - 2):iz + 3][:, (ys > .5) & (ys < 2.2), :].any((0, 1))
            left, right = xs[(xs < -1.2) & seen], xs[(xs > 1.2) & seen]
            total += 1
            gates += bool(len(left) and -left.max() <= 3 and len(right) and right.min() <= 3)
    return gates / total if total else None


def lonely_spans(wins, enemies, span=4, least=3, share=.75):
    """For each run of `span` windows (13 s) where at least `least` enemies act: whether `share` of them or more have
    nothing within 4 m of where they act. [(start, end, enemies, lonely, flagged)]"""
    real = [e for e in enemies if e.kind not in FLYERS]
    out = []
    for i in range(max(0, len(wins) - span + 1)):
        z0, z1 = wins[i]['z'], wins[i + span - 1]['z'] + WINDOW
        inside = [e for e in real if z0 <= e.action[2] < z1]
        if len(inside) < least:
            continue
        alone = sum(e.facts['near_action'] is None for e in inside)
        out.append((wins[i]['t'], wins[i + span - 1]['t'] + WINDOW / SPEED, len(inside), alone, alone / len(inside) >= share))
    return out


def lonely(wins, enemies, seconds):
    """Stretches longer than `seconds` made of flagged lonely spans: (start, end, enemies in it, lonely ones)."""
    flagged = [s for s in lonely_spans(wins, enemies) if s[4]]
    merged = []
    for start, end, *_ in flagged:
        if merged and start <= merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], end)
        else:
            merged.append([start, end])
    real = [e for e in enemies if e.kind not in FLYERS]
    out = []
    for start, end in merged:
        if end - start > seconds:
            inside = [e for e in real if start * SPEED <= e.action[2] < end * SPEED]
            out.append((start, end, len(inside), sum(e.facts['near_action'] is None for e in inside)))
    return out


def signature(enemies, wins, gate_share, duration):
    """The level's layout numbers, named as in layout_reference.json."""
    real = [e for e in enemies if e.kind not in FLYERS]
    raised = [e for e in real if e.raised]
    n = max(1, len(real))
    kinds = Counter(e.facts.get('stand') for e in raised)
    s = {
        'raised share': len(raised) / n,
        'raised on bare pad share': (kinds['pole-pad'] + kinds['floating-pad']) / max(1, len(raised)),
        'raised on a pole share': kinds['pole-pad'] / max(1, len(raised)),
        'raised on architecture share': (kinds['ledge'] + kinds['top'] + kinds['bridge'] + kinds['slab']) / max(1, len(raised)),
        'out of nothing share': sum(e.facts['nothing'] for e in real) / n,
        'hidden when appearing share': sum(e.facts['hidden'] >= .67 for e in real) / n,
        'structure within 2 m of appearance share': sum(e.facts['near_spawn'] is not None and e.facts['near_spawn'] <= 2
                                                        for e in real) / n,
        'nothing within 4 m of action point share': sum(e.facts['near_action'] is None for e in real) / n,
        'side fill within 9 m median': float(np.median([w['fill9'] for w in wins])) if wins else 0.0,
        'nearest wall median m': float(np.median([w['clear'] for w in wins])) if wins else 16.0,
        'narrow share': float(np.mean([w['clear'] <= 3.5 for w in wins])) if wins else 0.0,
        'roofed share': float(np.mean([w['roof'] >= .5 for w in wins])) if wins else 0.0,
    }
    if gate_share is not None:
        s['obstacles in a gate share'] = gate_share
    spans = lonely_spans(wins, enemies)
    s['lonely stretch share'] = sum(x[4] for x in spans) / len(spans) if spans else 0.0
    return s


def barren(wins, enemies, threshold, seconds, span=4):
    """Stretches longer than `seconds` whose side fill within 9 m, averaged over `span` windows (13 s), is under
    `threshold`, with no roof: (start, end, enemies). Bare pads and thin posts are not counted as fill."""
    fills = [w['fill9'] for w in wins]
    rolled = [float(np.mean(fills[max(0, i - span // 2):i + span - span // 2])) for i in range(len(fills))]
    out, run = [], []
    for w, r in list(zip(wins, rolled)) + [(None, None)]:
        if w is not None and r < threshold and w['roof'] < .5:
            run.append(w)
            continue
        if run:
            start, end = run[0]['t'], run[-1]['t'] + WINDOW / SPEED
            if end - start > seconds:
                count = sum(1 for e in enemies if run[0]['z'] <= e.action[2] < run[-1]['z'] + WINDOW)
                out.append((start, end, count))
            run = []
    return out


# -- the report ----------------------------------------------------------------------------------------------------

def reference():
    if REFERENCE.exists():
        return json.loads(REFERENCE.read_text())
    return {'spread': {}, 'barren_fill': .018}


def check_scene(scene, table, *, barren_seconds=10.0):
    grid = scene_grid(scene)
    enemies = level_enemies(scene, table)
    for e in enemies:
        stand(grid, e)
    for e in enemies:
        measure(grid, e)
    length = scene.duration * SPEED
    wins = windows(grid, length)
    ref = reference()
    sig = signature(enemies, wins, obstacle_gates(grid, scene.beat_data), scene.duration)
    stretches = barren(wins, enemies, ref.get('barren_fill', .018), barren_seconds)
    kind = getattr(scene, 'level_kind', None) or getattr(scene, 'level', {}).get('level_kind')
    return {'level_kind': kind if kind in ('built', 'mixed', 'open') else None,
            'enemies': enemies, 'windows': wins, 'signature': sig, 'barren': stretches, 'reference': ref,
            'lonely': lonely(wins, enemies, barren_seconds)}


def check(package, *, barren_seconds=10.0, difficulty=None):
    import preview_scene as ps
    scene = ps.Scene(package, encounters=True, difficulty=difficulty)
    with zipfile.ZipFile(package) as archive:
        data = json.loads(archive.read(scene.level['sequenceDictionary']))
    return check_scene(scene, sequence_table(data), barren_seconds=barren_seconds)


def describe(report):
    lines = []
    enemies = report['enemies']
    raised = [e for e in enemies if e.raised and e.kind not in FLYERS]
    pads = [e for e in raised if e.facts['bare_pad']]
    for e in pads:
        b = e.facts['body'] or {}
        how = 'on a pole to the ground' if e.facts['stand'] == 'pole-pad' else 'floating'
        lines.append(f"WARN perch    {e.label()}: stands on a bare pad ({e.facts['stand_on']}, {b.get('plan', '?')} m2, {how})")
    lone = [e for e in enemies if e.facts['nothing']]
    from gunkata.reference import bounds
    kind = report.get('level_kind') or 'mixed'
    # R183: out-of-nothing shares have a pooled median of 23.64%; P1b bounds vary by place.
    limit = bounds('P1b', kind)[1] / 100
    lines.append(f'out of nothing bound: {limit:.0%} ({kind}' + (', assumed' if not report.get('level_kind') else '') + ')')
    over = report['signature']['out of nothing share'] > limit
    for e in lone:
        x, y = e.spawn[0], e.spawn[1]
        lines.append(f"{'WARN' if over else 'note'} nothing  {e.label()}: appears at x {x:+.1f} y {y:.1f}, {e.facts['ahead']:.0f} m ahead, "
                     f"with nothing 1 m tall within {BESIDE:g} m")
    for start, end, count in report['barren']:
        lines.append(f"WARN barren   {start:.1f}-{end:.1f} s: side fill within 9 m under the first-party 10th percentile "
                     f"and no roof for {end - start:.0f} s; {count} enemies there")
    for start, end, count, alone in report.get('lonely', ()):
        lines.append(f"WARN lonely   {start:.1f}-{end:.1f} s: {alone} of the {count} enemies acting here have nothing "
                     f"1 m tall within 4 m of where they stand")
    spread = report['reference'].get('spread', {})
    lines.append('note signature (first-party 10th percentile / median / 90th percentile)')
    for key, value in report['signature'].items():
        ref = spread.get(key)
        tail = f'   ({ref[0]:.2f} / {ref[1]:.2f} / {ref[2]:.2f})' if ref else ''
        flag = '  ?' if ref and not ref[0] <= value <= ref[2] else ''
        lines.append(f'  {key:44s} {value:6.2f}{tail}{flag}')
    lines.append(f'summary: {len(pads)} of {len(raised)} raised enemies on bare pads, {len(lone)} of {len(enemies)} '
                 f'out of nothing, {len(report["barren"])} barren and {len(report.get("lonely", ()))} lonely stretches')
    return '\n'.join(lines)


def too_far(report):
    spread = report['reference'].get('spread', {})
    sig = report['signature']
    from gunkata.reference import bounds
    found = [k for k in ('raised on bare pad share',) if k in spread and sig[k] > spread[k][2]]
    if sig['out of nothing share'] > bounds('P1b', report.get('level_kind') or 'mixed')[1] / 100:
        found.append('out of nothing share')
    return found


def as_json(report):
    return {'level_kind': report.get('level_kind') or 'mixed', 'level_kind_assumed': not bool(report.get('level_kind')),
            'signature': report['signature'], 'barren': report['barren'], 'lonely': report.get('lonely', []),
            'enemies': [{'cue': e.cue, 'kind': e.kind, 'column': e.column, 'row': e.row, 'sequence': e.sequence,
                         'action': [round(v, 2) for v in e.action], 'spawn': [round(v, 2) for v in e.spawn],
                         **{k: v for k, v in e.facts.items() if k != 'body'}} for e in report['enemies']]}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    parser.add_argument('scene')
    parser.add_argument('--json', action='store_true')
    parser.add_argument('--barren-seconds', type=float, default=10.0)
    parser.add_argument('--difficulty')
    parser.add_argument('--strict', action='store_true', help='exit 1 when a share is above the first-party 90th percentile')
    args = parser.parse_args(argv)
    report = check(args.scene, barren_seconds=args.barren_seconds, difficulty=args.difficulty)
    print(json.dumps(as_json(report), indent=1, default=float) if args.json else describe(report))
    if args.strict and too_far(report):
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
