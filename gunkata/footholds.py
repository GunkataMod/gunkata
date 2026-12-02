"""Footholds and carving: the builder makes the architecture a chart's enemies stand on and come out of.

The game's own level tool builds the world round each chart when a level is baked: a support slab under every
enemy and the scenery cut away round it. A custom level gets neither (docs/layout.md). This module does the same
job at build time, for any level that names a foothold style in its `Level` (`footholds='masonry'`):

Footholds (ledge building). Every raised spot of the chart (`chart.perches`) gets something architectural to
stand on, in this order of preference:

  a. existing   a structure of the level already carries it (an upward surface under its feet): no perch;
  b. ledge      a wall of the level stands within reach beside or behind it: a ledge on brackets from that wall,
                its lane edge half a metre in front of the figure, open in front of the feet;
  c. bridge     spots over the lane, or facing each other across it at one height: one deck across the lane on
                piers outside it;
  d. support    otherwise a structure of the style grows from the ground: a terrace whose wall rises beside the
                figures with a doorway behind each one (a building with a balcony, a rock shelf, a crate stack), or
                failing that a tower under the spot;
  e. pad        only as the last resort, a small pad of the style, reported.

Neighbouring spots on one side at one height become one structure (a gallery, a terrace). Every generated part is
tested before it is kept: it must not hide any enemy (two eyes, torso and head, at the enemy's row time, half a
second later and at its beat), must not touch any enemy's body along its path from spawn to rest (the path model
of tools/check_paths.py: the stock sequence's moves), must keep out of the lane below 3.5 m and away from the
obstacles and the level's moving set pieces, must not sit inside the level's own props, and the whole lot must
stay within a triangle budget. A structure whose ground floor is crossed by a runner gets a passage there, so the
runner comes out of a door. Everything is static (replay-safe) and deterministic.

Carving (doorway cutting). Every enemy path that passes through the level's own static scenery while the enemy is
in front of the player is opened: an instance of a repeated prop (a wall segment, a crate, a rock, a lamp) that is
in the way is swapped for the opening variant the level names, else shifted along the lane or away from it, else
removed and, where the style allows, replaced by a doorway frame. Never carved, and reported instead in
tools/check_paths.py's words: an obstacle's shell, a prop the level places only once (a hand-modelled set piece),
anything moving, anything that carries a raised enemy or a ledge, anything matching `no_carve`, and the level's
ground mesh (`.pw_geo`: in a custom level it is one triangle mesh per 16 m slice, not voxels, so there are no
cells to cut).

Entrances. An enemy that appears in view within 18 m with nothing 1 m tall within 2 m of where it appears gets an
entrance of the style behind its spawn point, subject to the same tests: a doorway it runs out of, a wall with a
dark door behind one that pops in, a gate over the lane for a shield guard.

    settings = Footholds('masonry')                 # or the name alone in Level(footholds='masonry')
    art, report = apply(chart, art, geometry, settings, modkit=True)

Styles: masonry, scaffold, timber, rock, crates, neon. A style only draws: the shared code decides where every
volume goes, and a style fills the volume it is given (docs/layout.md, "Writing a foothold style").
"""
from dataclasses import dataclass, field
from fnmatch import fnmatchcase
from math import floor, hypot
from pathlib import Path
from random import Random
import json
import sys

import numpy as np

from .modelkit import BODY, GLOW, PAINT_BLACK, PAINT_GUNMETAL, Node, prop

SPEED = 3.0
EYE = 1.65
IPD = .064
BODY_POINTS = (1.04, 1.64)         # torso and head above the feet, as tools/check_sightlines.py looks at them
LANE = 2.3                          # |x| inside which nothing is built below CLEAR_Y: the player leans to 0.9 m
CLEAR_Y = 3.5
DECK = .35                          # deck thickness
EDGE = .55                          # a deck's lane edge stands this far in front of the figure: open, no rail
RISE = 2.8                          # a wall rises this far above a deck beside the figures
DOOR_W, DOOR_H = 1.7, 2.7           # a passage through a structure's ground floor where a runner crosses it
GRAZE = .05                         # m a body may sink into a generated part (check_paths ignores grazes under this)
DRAW = 47.0                         # m: nothing deeper is drawn
NEAR = 18.0                         # an appearance nearer than this is in clear view (tools/check_staging.py)
BESIDE = 2.0


# ============================================================================================ settings
@dataclass(frozen=True)
class Footholds:
    """A level's foothold and carving settings: `Level(footholds=Footholds('rock', ...))`, or just the style name.

    style      a name in STYLES or a Style instance (your own subclass)
    carve      open enemy paths through the level's repeated scenery
    entrances  give enemies that appear in the open something to come out of
    no_carve   fnmatch patterns of prop keys never moved or removed (reported instead)
    openings   (prop key, opening variant key) pairs: the variant (a doorway, an arch) replaces an instance in a
               runner's way; both models must be in the level's propsDictionary
    keep_clear (seconds from, seconds to) spans of the ride where nothing is generated (a set piece's sweep)
    budget     triangles the generated parts may add in all
    materials  (role, material) pairs that override the style's palette: roles mass, deck, trim, dark, metal
    """
    style: object = 'masonry'
    carve: bool = True
    entrances: bool = True
    no_carve: tuple = ()
    openings: tuple = ()
    keep_clear: tuple = ()
    budget: int = 60000
    materials: tuple = ()


def settings_of(value):
    """A Footholds for a Level's `footholds` value (a style name, a Style or a Footholds)."""
    if isinstance(value, Footholds):
        settings = value
    elif isinstance(value, (str, Style)):
        settings = Footholds(value)
    else:
        raise ValueError('footholds must be a style name (' + ', '.join(STYLES) + '), a footholds.Style or a '
                         'footholds.Footholds.')
    style_of(settings.style)
    if isinstance(settings.no_carve, str) or isinstance(settings.keep_clear, str):
        raise ValueError('Footholds: no_carve and keep_clear are tuples.')
    for item in settings.openings:
        if not (isinstance(item, tuple) and len(item) == 2 and all(isinstance(v, str) for v in item)):
            raise ValueError('Footholds.openings is a tuple of (prop key, opening variant key) pairs.')
    return settings


def style_of(value):
    if isinstance(value, Style):
        return value
    if value not in STYLES:
        raise ValueError(f'Unknown foothold style {value!r}: choose one of {", ".join(STYLES)}, or pass a '
                         'footholds.Style of your own.')
    return STYLES[value]()


# ============================================================================================ the tools' models
def _tools():
    """tools/check_paths.py, check_sightlines.py, preview_scene.py and target_pose.py: the checks' own models."""
    here = str(Path(__file__).resolve().parent.parent / 'tools')
    if here not in sys.path:
        sys.path.insert(0, here)
    import check_paths
    import check_sightlines
    import preview_scene
    import target_pose
    return check_paths, check_sightlines, preview_scene, target_pose


def enemies(chart, records=None):
    """Every enemy of the chart as tools/check_paths.Enemy, on the path its stock sequence gives it."""
    check_paths, check_sightlines, _, target_pose = _tools()
    if records is None:
        from .sequences import load
        records = load()
    paths = check_paths.sequence_paths(records)
    out = []
    for seconds, row in sorted(chart.rows.items()):
        for index, target in enumerate(row['targets']):
            name = target['enemySequence']
            path = paths.get(name) or check_paths.SequencePath(name)
            foot, facing = target_pose.target_position(target, seconds)
            who = check_sightlines.identity(target, seconds, chart.bpm)
            out.append(check_paths.Enemy(target, seconds, foot, facing, path, {**who, 'index': index}))
    return out


def _moving(enemy):
    return enemy.path.length >= .3


class Bodies:
    """Every enemy's body along its path, as spheres, and the sight lines from the player's eyes to it."""

    def __init__(self, foes):
        check_paths = _tools()[0]
        self.foes = foes
        centres, radii, owner, ahead, part = [], [], [], [], []
        for i, enemy in enumerate(foes):
            times = enemy.times()
            positions = np.array([enemy.position(t) for t in times])
            spheres, radius = check_paths.body(enemy, positions)
            n = spheres.shape[1]
            centres.append(spheres.reshape(-1, 3))
            radii.append(np.full(len(times) * n, radius))
            owner.append(np.full(len(times) * n, i))
            gap = positions[:, 2] - np.asarray(times) * SPEED
            ahead.append(np.repeat(gap, n))
            part.append(np.tile(np.arange(n), len(times)))
        self.centres = np.concatenate(centres) if centres else np.zeros((0, 3))
        self.radii = np.concatenate(radii) if radii else np.zeros(0)
        self.owner = np.concatenate(owner) if owner else np.zeros(0, int)
        self.ahead = np.concatenate(ahead) if ahead else np.zeros(0)
        self.part = np.concatenate(part) if part else np.zeros(0, int)     # 0: the lowest sphere (the legs)
        a, b, who = [], [], []
        for i, enemy in enumerate(foes):
            for t in sorted({enemy.cue, enemy.cue + .5, enemy.shot}):
                if t < enemy.spawn - 1e-6:
                    continue
                foot = enemy.position(t)
                if foot[2] - t * SPEED < 1.0:
                    continue
                for ex in (-IPD / 2, IPD / 2):
                    for h in BODY_POINTS:
                        a.append((ex, EYE, t * SPEED))
                        b.append((foot[0], foot[1] + h, foot[2]))
                        who.append(i)
        self.ray_a = np.array(a, float).reshape(-1, 3)
        self.ray_b = np.array(b, float).reshape(-1, 3)
        self.ray_owner = np.array(who, int)

    def hidden_by(self, tris):
        """Indices of the enemies some sight line to which crosses one of the triangles (m, 3, 3): the exact test,
        as tools/check_sightlines.py makes it on the built level."""
        tris = np.asarray(tris, float).reshape(-1, 3, 3)
        if not len(tris) or not len(self.ray_a):
            return set()
        zlo, zhi = tris[:, :, 2].min(), tris[:, :, 2].max()
        za, zb = np.minimum(self.ray_a[:, 2], self.ray_b[:, 2]), np.maximum(self.ray_a[:, 2], self.ray_b[:, 2])
        near = np.nonzero((za < zhi) & (zb > zlo))[0]
        found = set()
        v0, e1, e2 = tris[:, 0], tris[:, 1] - tris[:, 0], tris[:, 2] - tris[:, 0]
        for start in range(0, len(near), 128):
            rows = near[start:start + 128]
            a = self.ray_a[rows]
            d = self.ray_b[rows] - a
            pv = np.cross(d[:, None], e2[None])
            det = (e1[None] * pv).sum(2)
            ok = np.abs(det) > 1e-12
            inv = np.where(ok, 1.0 / np.where(ok, det, 1.0), 0.0)
            tv = a[:, None] - v0[None]
            u = (tv * pv).sum(2) * inv
            qv = np.cross(tv, e1[None])
            v = (d[:, None] * qv).sum(2) * inv
            w = (e2[None] * qv).sum(2) * inv
            hit = ok & (u >= -1e-6) & (v >= -1e-6) & (u + v <= 1 + 1e-6) & (w > .02) & (w < .97)
            found.update(self.ray_owner[rows][hit.any(1)].tolist())
        return found

    def touched(self, lo, hi, tolerance=GRAZE, seen_only=False):
        """Indices of the enemies whose body sinks more than `tolerance` into one of the boxes along its path."""
        if not len(lo) or not len(self.centres):
            return set()
        c = self.centres
        keep = (c[:, 2] > lo[:, 2].min() - .5) & (c[:, 2] < hi[:, 2].max() + .5)
        if seen_only:
            keep &= (self.ahead > .5) & (self.ahead < DRAW)
        if not keep.any():
            return set()
        c, r = c[keep], self.radii[keep]
        d = np.maximum(np.maximum(lo[None] - c[:, None], 0), c[:, None] - hi[None])
        dist = np.sqrt((d * d).sum(2))
        inside = ((c[:, None] > lo[None]) & (c[:, None] < hi[None])).all(2)
        sink = (r[:, None] - dist > tolerance) | inside
        return set(self.owner[keep][sink.any(1)].tolist())


# ============================================================================================ the level's scenery
def _samples(tris, step=.25):
    """Points on triangles (n, 3, 3) no further apart than about `step` (as tools/check_staging.py samples)."""
    tris = np.asarray(tris, float)
    if not len(tris):
        return np.zeros((0, 3)), np.zeros(0, int)
    a, b, c = tris[:, 0], tris[:, 1], tris[:, 2]
    longest = np.max(np.stack([np.linalg.norm(b - a, axis=1), np.linalg.norm(c - b, axis=1),
                               np.linalg.norm(a - c, axis=1)]), axis=0)
    k = np.clip(np.ceil(longest / step).astype(int), 1, 200)
    out, index = [], []
    for n in np.unique(k):
        sel = np.nonzero(k == n)[0]
        i, j = np.meshgrid(np.arange(n + 1), np.arange(n + 1), indexing='ij')
        keep = (i + j) <= n
        u, v = (i[keep] / n)[None, :, None], (j[keep] / n)[None, :, None]
        A, B, C = a[sel][:, None], b[sel][:, None], c[sel][:, None]
        pts = (A + (B - A) * u + (C - A) * v)
        out.append(pts.reshape(-1, 3))
        index.append(np.repeat(sel, pts.shape[1]))
    return np.concatenate(out), np.concatenate(index)


@dataclass
class Item:
    """One placed thing of the level's scenery."""
    name: str
    point: str = ''
    scale: str = '1,1,1'
    kind: str = 'static'        # static, moving, ground
    count: int = 1              # how many times the level places this model
    lo: np.ndarray = None
    hi: np.ndarray = None
    parts: list = field(default_factory=list)      # (lo, hi) of each mesh part, world
    anchor: bool = False        # carries a raised enemy or a generated ledge: never carved
    state: str = ''             # '', moved, removed, swapped


class Scenery:
    """The level's own scenery as surface points with owners, read from its art and ground mesh."""

    def __init__(self, art, geometry=None):
        _, _, ps, _ = _tools()
        self.models = {m['key']: m for m in art.get('propsDictionary', ())}
        self.items, points, owners, normals = [], [], [], []
        counts, seen = {}, {}
        for mode in ('static', 'dynamic'):
            for member in self._members(art, mode):
                identity = (member['name'], member['point'], member.get('scale', '1,1,1'))
                if identity not in seen:
                    seen[identity] = mode
                    counts[member['name']] = counts.get(member['name'], 0) + 1
        local = {}
        for (name, point, scale), mode in seen.items():
            entry = self.models.get(name)
            if entry is None:
                continue
            if name not in local:
                node = ps.parse_node(entry['object'])
                parts = [(tri, m) for tri, m in ps.transformed(node, np.eye(4), {}) if not ps.see_through(m)]
                moving = any(True for _ in ps.all_signals(node))
                local[name] = (parts, moving)
            parts, moving = local[name]
            p, s = ps.values(point), ps.values(scale)
            m = ps.matrix(p[:3], p[3:7], s)
            kind = 'moving' if (mode == 'dynamic' or moving) else 'static'
            item = Item(name, point, scale, kind, counts[name])
            world = [tri @ m[:3, :3].T + m[:3, 3] for tri, _ in parts]
            if not world:
                continue
            allt = np.concatenate(world)
            item.lo, item.hi = allt.reshape(-1, 3).min(0), allt.reshape(-1, 3).max(0)
            item.parts = [(w.reshape(-1, 3).min(0), w.reshape(-1, 3).max(0)) for w in world]
            self.items.append(item)
            if kind == 'static' and not name.startswith('Shell'):
                self._add(allt, len(self.items) - 1, points, owners, normals)
        if geometry:
            slices = [s for s in geometry.get('chunkSlices', ()) if s.get('verts')]
            for chunk in slices:
                verts = np.asarray([ps.values(v) for v in chunk['verts']]) + (0, 0, 16 * int(chunk['id']))
                tris = verts[np.asarray(chunk['tris'], int).reshape(-1, 3)]
                self.items.append(Item(f'World {chunk["id"]}', kind='ground'))
                self._add(tris, len(self.items) - 1, points, owners, normals)
        self.points = np.concatenate(points) if points else np.zeros((0, 3))
        self.owner = np.concatenate(owners) if owners else np.zeros(0, int)
        self.up = np.concatenate(normals) if normals else np.zeros(0, bool)
        self.alive = np.ones(len(self.points), bool)
        from scipy.spatial import cKDTree
        self.tree = cKDTree(self.points) if len(self.points) else None

    @staticmethod
    def _members(art, mode):
        yield from art.get(mode + 'Props', ())
        for group in art.get(mode + 'CullingRanges', ()):
            yield from group['members']

    @staticmethod
    def _add(tris, owner, points, owners, normals):
        tris = np.asarray(tris, float)
        keep = (tris[:, :, 0].min(1) < 20) & (tris[:, :, 0].max(1) > -20) & (tris[:, :, 1].max(1) > -1) & \
            (tris[:, :, 1].min(1) < 30)
        tris = tris[keep]
        if not len(tris):
            return
        n = np.cross(tris[:, 1] - tris[:, 0], tris[:, 2] - tris[:, 0])
        length = np.linalg.norm(n, axis=1)
        up = n[:, 1] > .7 * np.maximum(length, 1e-9)
        pts, index = _samples(tris)
        points.append(pts)
        owners.append(np.full(len(pts), owner))
        normals.append(up[index])

    def near(self, centre, radius):
        if self.tree is None:
            return np.zeros(0, int)
        found = np.asarray(self.tree.query_ball_point(centre, radius), int)
        return found[self.alive[found]] if len(found) else found

    def support(self, x, y, z):
        """The item whose upward surface is under the feet (within 0.25 m below to 0.05 above), or None."""
        idx = self.near((x, y - .1, z), .45)
        for i in idx:
            p = self.points[i]
            if self.up[i] and hypot(p[0] - x, p[2] - z) < .35 and y - .25 <= p[1] <= y + .05:
                item = self.items[self.owner[i]]
                if item.kind == 'static':
                    return self.owner[i]
        return None

    def wall(self, x, y, z, side):
        """|x| of the face of a static wall beside a spot (outward on `side`) that rises past the figure, or None."""
        idx = self.near((x + side * 2.4, y + 1.0, z), 3.6)
        if not len(idx):
            return None
        pts = self.points[idx]
        own = self.owner[idx]
        ok = np.array([self.items[o].kind == 'static' for o in own], bool)
        rel = side * (pts[:, 0] - x)
        sel = ok & (rel > .3) & (rel < 4.0) & (np.abs(pts[:, 2] - z) < 1.0) & (pts[:, 1] > y - .3) & (pts[:, 1] < y + 2.3)
        if not sel.any():
            return None
        pts, own, rel = pts[sel], own[sel], rel[sel]
        for start in np.arange(.3, 4.0, .25):
            band = (rel >= start) & (rel < start + .5)
            if band.sum() < 6:
                continue
            ys = set(np.floor((pts[band, 1] - (y - .3)) / .5).astype(int).tolist())
            zs = set(np.floor((pts[band, 2] - (z - 1.0)) / .5).astype(int).tolist())
            if len(ys & {0, 1, 2, 3, 4}) >= 4 and len(zs & {0, 1, 2, 3}) >= 3:
                face = x + side * float(rel[band].min())
                return abs(face), set(own[band].tolist())
        return None

    def inside(self, lo, hi, shrink=.15):
        """The static props (not the ground) with a surface inside a box: their item indices."""
        if self.tree is None:
            return set()
        lo, hi = np.asarray(lo) + shrink, np.asarray(hi) - shrink
        if (hi <= lo).any():
            return set()
        idx = self.near((lo + hi) / 2, float(np.linalg.norm(hi - lo)) / 2 + .01)
        if not len(idx):
            return set()
        p = self.points[idx]
        inside = ((p > lo) & (p < hi)).all(1) & (p[:, 1] > .2)
        return {int(o) for o in self.owner[idx][inside] if self.items[o].kind == 'static'}

    def something_near(self, foot, radius=BESIDE):
        """Whether something at least 1 m tall above the feet stands within `radius` (tools/check_staging.py)."""
        idx = self.near((foot[0], foot[1] + 2.0, foot[2]), radius + 1.2)
        if not len(idx):
            return False
        p = self.points[idx]
        return bool((np.hypot(p[:, 0] - foot[0], p[:, 2] - foot[2]) <= radius).any() and
                    ((p[:, 1] > foot[1] + 1.0) & (p[:, 1] < foot[1] + 3.0) &
                     (np.hypot(p[:, 0] - foot[0], p[:, 2] - foot[2]) <= radius)).any())


# ============================================================================================ styles
class Style:
    """How generated architecture looks. The shared code decides every volume; a style fills them.

    Each method gets a Structure `s` and boxes in world coordinates (x across, y up, z along the lane; `s.box`
    and `s.shape(role).<primitive>(..., at=s.origin)` place them). Keep every shape within the box you are
    given, plus at most 0.15 m of trim: the tests that keep the part clear of sight lines and paths use the box.
    Roles of `palette`: mass (walls, towers), deck (what is stood on), trim (lit edges), dark (door openings),
    metal (fittings).
    """
    name = 'plain'
    describe = 'plain blocks'

    def palette(self, modkit):
        return {'mass': BODY, 'deck': BODY, 'trim': GLOW, 'dark': PAINT_BLACK if modkit else BODY,
                'metal': PAINT_GUNMETAL if modkit else BODY}

    def mass(self, s, lo, hi, role, face):
        """A solid volume. role: terrace, tower, pier, jamb, lintel, back. face: (axis, sign) toward the lane."""
        s.box('mass', lo, hi)

    def deck(self, s, lo, hi):
        """A slab someone stands on: its top is hi[1]."""
        s.box('deck', lo, hi)

    def bracket(self, s, face_x, x_edge, top, z):
        """A support under a deck, against the wall at face_x, below the deck from face_x toward x_edge."""
        side = 1 if face_x > x_edge else -1
        reach = min(1.2, abs(face_x - x_edge))
        s.box('mass', (face_x - side * reach, top - DECK - 1.0, z - .18), (face_x, top - DECK, z + .18))

    def door(self, s, face, centre, width, height, passage=False):
        """A doorway on a face: face (axis, coordinate, sign the face looks toward); centre (along, bottom y).
        `passage` is an opening that goes through: frame it, never close it; otherwise draw a dark door in the face."""
        if passage:
            _frame(s, 'mass', face, centre, width, height)
        else:
            _panel(s, 'dark', face, centre, width, height, .05)

    def lip(self, s, lo, hi):
        """The lit strip under a deck's open edge (a thin box below the feet)."""
        s.box('trim', lo, hi)

    def pad(self, s, x, top, z, size=1.0, post='back'):
        """The last resort: a small slab of the style for one enemy, 1.6 x 1.2 m at size 1, on a post behind it
        (post='back') or out to its side on an arm (post='out')."""
        s.box('deck', (x - .8 * size, top - .25, z - .6 * size), (x + .8 * size, top, z + .6 * size))
        if post == 'back':
            s.box('mass', (x - .08, 0, z + .6 * size - .15), (x + .08, top - .25, z + .6 * size))
            return
        side = 1 if x >= 0 else -1
        px = x + side * (.8 * size + .35)
        s.box('mass', (px - .08, 0, z - .08), (px + .08, top - .1, z + .08))
        s.box('mass', (min(px, x), top - .4, z - .06), (max(px, x), top - .25, z + .06))


def _panel(s, role, face, centre, width, height, depth, inset=0.0, shape='rect'):
    """A thin panel on a face. face: (axis 'x' or 'z', coordinate, sign the face looks toward)."""
    axis, coord, sign = face
    along, bottom = centre
    c = coord + sign * (depth / 2 - inset)
    if shape == 'arch':
        top = bottom + height
        half = width / 2
        outline = [(-half, 0), (half, 0), (half, height - half * .8), (half * .55, height - half * .2), (0, height),
                   (-half * .55, height - half * .2), (-half, height - half * .8)]
        if axis == 'x':
            s.shape(role).profile([(along + u - s.zc, bottom + v) for u, v in outline], c - depth / 2, c + depth / 2,
                                  axis='x')
        else:
            s.shape(role).profile([(along + u, bottom + v) for u, v in outline], c - depth / 2 - s.zc,
                                  c + depth / 2 - s.zc, axis='z')
        return
    if axis == 'x':
        s.box(role, (c - depth / 2, bottom, along - width / 2), (c + depth / 2, bottom + height, along + width / 2))
    else:
        s.box(role, (along - width / 2, bottom, c - depth / 2), (along + width / 2, bottom + height, c + depth / 2))


def _frame(s, role, face, centre, width, height, bar=.22, depth=.3):
    """Jambs and a head round an opening on a face."""
    axis, coord, sign = face
    along, bottom = centre
    for u in (-width / 2 - bar / 2, width / 2 + bar / 2):
        _panel(s, role, face, (along + u, bottom), bar, height + bar, depth)
    _panel(s, role, face, (along, bottom + height), width + 2 * bar, bar, depth)


def _faces(lo, hi, face):
    axis, sign = face
    if axis == 'x':
        return ('x', hi[0] if sign > 0 else lo[0], sign), (lo[2], hi[2])
    return ('z', hi[2] if sign > 0 else lo[2], sign), (lo[0], hi[0])


class Masonry(Style):
    name, describe = 'masonry', 'dressed stone: plinths, string courses, battlements, arched doors, stepped corbels'

    def mass(self, s, lo, hi, role, face):
        (x0, y0, z0), (x1, y1, z1) = lo, hi
        height = y1 - y0
        crenel = role in ('terrace', 'tower', 'pier') and height > 3.5
        body_top = y1 - (.75 if crenel else 0)
        s.box('mass', (x0, y0, z0), (x1, body_top, z1))
        if role in ('terrace', 'tower', 'pier', 'back') and height > 2:
            s.box('mass', (x0 - .1, y0, z0 - .1), (x1 + .1, y0 + .55, z1 + .1))          # plinth
            y = y0 + 3.3
            while y < body_top - 1.0:
                s.box('mass', (x0 - .07, y, z0 - .07), (x1 + .07, y + .2, z1 + .07))    # string course
                y += 3.6
        if crenel:
            s.box('mass', (x0 - .08, body_top - .02, z0 - .08), (x1 + .08, body_top + .16, z1 + .08))   # coping
            for a0, a1, b0, b1, along_x in ((x0, x1, z0, z0 + .5, True), (x0, x1, z1 - .5, z1, True),
                                            (x0, x0 + .5, z0, z1, False), (x1 - .5, x1, z0, z1, False)):
                length = (a1 - a0) if along_x else (b1 - b0)
                count = max(1, int(length / 1.1))
                pitch = length / count
                for i in range(count):
                    if along_x:
                        m0 = a0 + i * pitch + pitch * .2
                        s.box('mass', (m0, body_top + .16, b0), (m0 + pitch * .6, y1, b1))
                    else:
                        m0 = b0 + i * pitch + pitch * .2
                        s.box('mass', (a0, body_top + .16, m0), (a1, y1, m0 + pitch * .6))
        elif role == 'lintel':
            s.box('mass', (x0 - .06, y1 - .2, z0 - .06), (x1 + .06, y1, z1 + .06))

    def deck(self, s, lo, hi):
        (x0, y0, z0), (x1, y1, z1) = lo, hi
        s.box('deck', lo, hi)
        s.box('mass', (x0 - .05, y1 - .12, z0 - .05), (x1 + .05, y1 - .02, z1 + .05))    # a moulded edge

    def bracket(self, s, face_x, x_edge, top, z):
        side = 1 if face_x > x_edge else -1
        reach = min(1.5, abs(face_x - x_edge) - .1)
        for i, f in enumerate((.35, .65, 1.0)):
            r = reach * f
            y = top - DECK - .3 - (2 - i) * .38
            s.box('mass', (face_x - side * r if side > 0 else face_x, y, z - .22),
                  (face_x if side > 0 else face_x - side * r, y + .38, z + .22))

    def door(self, s, face, centre, width, height, passage=False):
        if passage:
            _frame(s, 'mass', face, centre, width, height, bar=.25, depth=.35)
            return
        _panel(s, 'mass', face, centre, width + .4, height + .3, .1, shape='arch')
        _panel(s, 'dark', face, centre, width, height, .14, shape='arch')


class Scaffold(Style):
    name, describe = 'scaffold', 'steel scaffold: stanchions, cross-bracing, grated decks, clad backs, ladders'

    def palette(self, modkit):
        p = super().palette(modkit)
        p['mass'] = PAINT_GUNMETAL if modkit else BODY
        p['deck'] = PAINT_GUNMETAL if modkit else BODY
        return p

    def mass(self, s, lo, hi, role, face):
        (x0, y0, z0), (x1, y1, z1) = lo, hi
        t = .24
        if role in ('lintel',):
            s.box('mass', lo, hi)
            s.box('trim', (x0 - .02, y0 + .05, z0 - .02), (x1 + .02, y0 + .12, z1 + .02))
            return
        xs = [x0 + t / 2, x1 - t / 2]
        zs = [z0 + t / 2]
        n = max(1, int((z1 - z0) / 2.2))
        zs += [z0 + (z1 - z0) * i / n for i in range(1, n)] + [z1 - t / 2]
        for x in xs:
            for z in zs:
                s.box('mass', (x - t / 2, y0, z - t / 2), (x + t / 2, y1, z + t / 2))
        y = y0 + 2.0
        while y < y1 - .3:
            s.box('mass', (x0, y, z0), (x1, y + .14, z0 + .14))
            s.box('mass', (x0, y, z1 - .14), (x1, y + .14, z1))
            s.box('mass', (x0, y, z0), (x0 + .14, y + .14, z1))
            s.box('mass', (x1 - .14, y, z0), (x1, y + .14, z1))
            y += 2.0
        axis, sign = face
        # Cross-bracing on the lane face and cladding on the far face: the wall that rises behind the figures.
        fx = (x0 if sign < 0 else x1) if axis == 'x' else None
        if fx is not None:
            far = x1 if sign < 0 else x0
            s.box('mass', (min(far, far - sign * .12), y0 + .3, z0 + .1), (max(far, far - sign * .12), y1, z1 - .1))
            for a, b in zip(zs, zs[1:]):
                y = y0
                while y < y1 - 1.0:
                    top = min(y + 2.0, y1)
                    s.shape('mass').tube((fx, y + .1, a - s.zc), (fx, top - .1, b - s.zc), .06, sides=4)
                    s.shape('mass').tube((fx, y + .1, b - s.zc), (fx, top - .1, a - s.zc), .06, sides=4)
                    y += 2.0
            # A ladder up the lane face at the near end.
            lz = zs[0] + .7
            for dz in (-.22, .22):
                s.box('metal', (fx - .04, y0, lz + dz - .03), (fx + .04, y1, lz + dz + .03))
            y = y0 + .35
            while y < y1:
                s.box('metal', (fx - .03, y, lz - .22), (fx + .03, y + .04, lz + .22))
                y += .35
        else:
            s.box('mass', (x0 + .1, y0 + .3, (z1 if sign < 0 else z0) - .06), (x1 - .1, y1, (z1 if sign < 0 else z0) + .06))
        s.box('mass', (x0, y1 - .12, z0), (x1, y1, z1))
        s.box('trim', (x0 - .02, y1 - .3, z0 - .02), (x1 + .02, y1 - .2, z1 + .02))

    def deck(self, s, lo, hi):
        (x0, y0, z0), (x1, y1, z1) = lo, hi
        s.box('deck', (x0, y1 - .1, z0), (x1, y1, z1))
        for z in (z0, z1 - .14):
            s.box('mass', (x0, y0, z), (x1, y1 - .1, z + .14))
        for x in (x0, x1 - .14):
            s.box('mass', (x, y0, z0), (x + .14, y1 - .1, z1))

    def bracket(self, s, face_x, x_edge, top, z):
        side = 1 if face_x > x_edge else -1
        reach = min(1.6, abs(face_x - x_edge) - .1)
        s.shape('mass').tube((face_x, top - DECK - 1.4, z - s.zc), (face_x - side * reach, top - DECK, z - s.zc), .07, sides=4)

    def door(self, s, face, centre, width, height, passage=False):
        if passage:
            _frame(s, 'metal', face, centre, width, height, bar=.18, depth=.25)
            _panel(s, 'trim', face, (centre[0], centre[1] + height + .2), width + .3, .1, .03)
            return
        _panel(s, 'metal', face, centre, width + .3, height + .15, .08)
        _panel(s, 'dark', face, centre, width, height, .12)
        _panel(s, 'trim', face, (centre[0], centre[1] + height + .25), .5, .12, .14)


class Timber(Style):
    name, describe = 'timber', 'timber framing: posts, knee braces, plank walls and decks, board doors'

    def mass(self, s, lo, hi, role, face):
        (x0, y0, z0), (x1, y1, z1) = lo, hi
        t = .3
        if role == 'lintel':
            s.box('mass', lo, hi)
            return
        n = max(1, int((z1 - z0) / 1.6))
        for x in (x0 + t / 2, x1 - t / 2):
            for i in range(n + 1):
                z = z0 + t / 2 + (z1 - z0 - t) * i / n
                s.box('mass', (x - t / 2, y0, z - t / 2), (x + t / 2, y1, z + t / 2))
        # Plank walls, boards with gaps, set just inside the posts on every face.
        y = y0 + .1
        while y < y1 - .1:
            top = min(y + .26, y1)
            s.box('deck', (x0 + .08, y, z0 + .08), (x1 - .08, top, z1 - .08))
            y += .32
        s.box('mass', (x0 - .05, y1 - .2, z0 - .05), (x1 + .05, y1, z1 + .05))
        axis, sign = face
        if axis == 'x' and y1 - y0 > 2.5:
            fx = x0 if sign < 0 else x1
            for i in range(n):
                a = z0 + t / 2 + (z1 - z0 - t) * i / n
                b = z0 + t / 2 + (z1 - z0 - t) * (i + 1) / n
                s.shape('mass').tube((fx + sign * .05, y0 + .3, a - s.zc), (fx + sign * .05, min(y1, y0 + 3.0), b - s.zc),
                                     .08, sides=4)

    def deck(self, s, lo, hi):
        (x0, y0, z0), (x1, y1, z1) = lo, hi
        s.box('deck', (x0, y1 - .1, z0), (x1, y1, z1))          # the boards: one surface, no gaps to fall through
        x = x0 + .3
        while x < x1 - .1:
            s.box('mass', (x - .02, y1 - .12, z0 - .02), (x + .02, y1 - .09, z1 + .02))    # a seam's shadow under the edge
            x += .3
        for z in (z0 + .1, (z0 + z1) / 2, z1 - .3):
            s.box('mass', (x0, y0, z), (x1, y1 - .1, z + .2))

    def bracket(self, s, face_x, x_edge, top, z):
        side = 1 if face_x > x_edge else -1
        reach = min(1.4, abs(face_x - x_edge) - .1)
        s.shape('mass').tube((face_x, top - DECK - 1.3, z - s.zc), (face_x - side * reach, top - DECK - .05, z - s.zc), .1, sides=4)

    def door(self, s, face, centre, width, height, passage=False):
        _frame(s, 'mass', face, centre, width, height, bar=.24, depth=.3 if passage else .18)
        if not passage:
            _panel(s, 'dark', face, centre, width, height, .1)


class Rock(Style):
    name, describe = 'rock', 'rock: stacked, leaning outcrops of uneven courses, broken tops, cave-mouth doors, slab shelves'

    def mass(self, s, lo, hi, role, face):
        (x0, y0, z0), (x1, y1, z1) = lo, hi
        rng = s.rng
        w, d = x1 - x0, z1 - z0
        crown = min(.6, (y1 - y0) * .15) if role in ('terrace', 'tower', 'pier', 'back') else 0.0
        top = y1 - crown
        # Uneven courses, each a little inset and leaning, so the outline is a crag, not a stepped tower.
        cuts = sorted(rng.uniform(.25, .8) for _ in range(max(0, min(3, int((top - y0) / 2.5)) - 1)))
        edges = [y0] + [y0 + (top - y0) * c for c in cuts] + [top]
        for i, (a, b) in enumerate(zip(edges, edges[1:])):
            inset = .1 * i + .05 * rng.random()
            ww, dd = max(.3, w - 2 * inset), max(.3, d - 2 * inset)
            taper = (rng.uniform(.78, .95), rng.uniform(.8, .96))
            room = ((ww * (1 - taper[0])) / 2, (dd * (1 - taper[1])) / 2)
            shift = (rng.uniform(-1, 1) * room[0], rng.uniform(-1, 1) * room[1])
            s.shape('mass').box(((x0 + x1) / 2, (a + b) / 2, (z0 + z1) / 2 - s.zc), (ww, b - a + .04, dd),
                                taper=taper, top_shift=shift)
        # A broken crown: a few angular blocks of different sizes inside the top.
        if crown:
            for i in range(2 + int(rng.random() * 2)):
                bw, bd = w * rng.uniform(.25, .45), d * rng.uniform(.2, .4)
                cx = rng.uniform(x0 + bw / 2 + .1, x1 - bw / 2 - .1)
                cz = rng.uniform(z0 + bd / 2 + .1, z1 - bd / 2 - .1)
                h = crown * rng.uniform(.5, 1.0)
                s.shape('mass').box((cx, top + h / 2, cz - s.zc), (bw, h, bd), taper=(rng.uniform(.4, .7), rng.uniform(.4, .7)))

    def deck(self, s, lo, hi):
        (x0, y0, z0), (x1, y1, z1) = lo, hi
        s.shape('deck').box(((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2 - s.zc), (x1 - x0, y1 - y0, z1 - z0),
                            taper=(1.0, 1.0))
        s.shape('mass').box(((x0 + x1) / 2, y0 - .25, (z0 + z1) / 2 - s.zc), ((x1 - x0) * .9, .5, (z1 - z0) * .9),
                            taper=(1.1, 1.1))

    def bracket(self, s, face_x, x_edge, top, z):
        side = 1 if face_x > x_edge else -1
        reach = min(1.3, abs(face_x - x_edge) - .1)
        s.shape('mass').box((face_x - side * reach / 2, top - DECK - .7, z - s.zc), (reach, 1.4, .8), taper=(1.6, 1.2))

    def door(self, s, face, centre, width, height, passage=False):
        if not passage:                         # a passage through rock is the gap itself
            _panel(s, 'dark', face, centre, width, height, .12, shape='arch')


class Crates(Style):
    name, describe = 'crates', 'cargo: stacked crates with strapped edges, pallet decks, gaps between stacks'

    def mass(self, s, lo, hi, role, face):
        (x0, y0, z0), (x1, y1, z1) = lo, hi
        rng = s.rng
        nx, ny, nz = max(1, round((x1 - x0) / 1.4)), max(1, round((y1 - y0) / 1.3)), max(1, round((z1 - z0) / 1.5))
        sx, sy, sz = (x1 - x0) / nx, (y1 - y0) / ny, (z1 - z0) / nz
        count = 0
        # Stacks of uneven height: the top row is missing here and there, so the outline steps.
        heights = {(i, k): ny - (1 if ny > 2 and rng.random() < .35 else 0) for i in range(nx) for k in range(nz)}
        for j in range(ny):
            for i in range(nx):
                for k in range(nz):
                    if j >= heights[(i, k)]:
                        continue
                    shrink = .04 + .06 * rng.random()
                    a = (x0 + i * sx + shrink, y0 + j * sy, z0 + k * sz + shrink)
                    b = (x0 + (i + 1) * sx - shrink, y0 + (j + 1) * sy - .02, z0 + (k + 1) * sz - shrink)
                    s.box('mass', a, b)
                    count += 1
                    if count < 120 and (i in (0, nx - 1) or k in (0, nz - 1)):
                        # A strap round the crate.
                        cy = (a[1] + b[1]) / 2
                        s.box('metal', (a[0] - .03, cy - .06, a[2] - .03), (b[0] + .03, cy + .06, b[2] + .03))

    def deck(self, s, lo, hi):
        (x0, y0, z0), (x1, y1, z1) = lo, hi
        s.box('deck', (x0, y1 - .08, z0), (x1, y1, z1))          # the pallet's top boards, one surface
        x = x0 + .3
        while x < x1 - .1:
            s.box('metal', (x - .03, y1 - .1, z0 - .02), (x + .03, y1 - .07, z1 + .02))
            x += .6
        for z in (z0, (z0 + z1) / 2 - .07, z1 - .14):
            s.box('mass', (x0, y0, z), (x1, y1 - .08, z + .14))

    def bracket(self, s, face_x, x_edge, top, z):
        side = 1 if face_x > x_edge else -1
        reach = min(1.2, abs(face_x - x_edge) - .1)
        s.shape('metal').tube((face_x, top - DECK - 1.0, z - s.zc), (face_x - side * reach, top - DECK, z - s.zc), .06, sides=4)

    def door(self, s, face, centre, width, height, passage=False):
        if not passage:
            _panel(s, 'dark', face, centre, width, height, .1)
        _panel(s, 'metal', face, (centre[0], centre[1] + height), width + .4, .16, .2)


class Neon(Style):
    name, describe = 'neon', 'abstract data-space: dark monoliths outlined in light, lit deck edges, lit door frames'

    def palette(self, modkit):
        p = super().palette(modkit)
        p['mass'] = PAINT_BLACK if modkit else BODY
        return p

    def mass(self, s, lo, hi, role, face):
        (x0, y0, z0), (x1, y1, z1) = lo, hi
        s.box('mass', lo, hi)
        e = .07
        for x in (x0 - .02, x1 - e + .02):
            for z in (z0 - .02, z1 - e + .02):
                s.box('trim', (x, y0, z), (x + e, y1, z + e))
        for a, b in (((x0 - .02, y1 - e, z0 - .02), (x1 + .02, y1 + .02, z0 + e)),
                     ((x0 - .02, y1 - e, z1 - e), (x1 + .02, y1 + .02, z1 + .02)),
                     ((x0 - .02, y1 - e, z0), (x0 + e, y1 + .02, z1)),
                     ((x1 - e, y1 - e, z0), (x1 + .02, y1 + .02, z1))):
            s.box('trim', a, b)
        axis, sign = face
        if axis == 'x' and y1 - y0 > 3:
            fx = x0 if sign < 0 else x1
            y = y0 + 2.0
            while y < y1 - .6:
                s.box('trim', (fx - .03, y, z0), (fx + .03, y + .05, z1))
                y += 2.0

    def deck(self, s, lo, hi):
        (x0, y0, z0), (x1, y1, z1) = lo, hi
        s.box('mass', lo, hi)
        s.box('trim', (x0 - .02, y1 - .05, z0 - .02), (x1 + .02, y1 + .005, z0 + .05))
        s.box('trim', (x0 - .02, y1 - .05, z1 - .05), (x1 + .02, y1 + .005, z1 + .02))

    def bracket(self, s, face_x, x_edge, top, z):
        pass                                    # data-space decks float off their walls

    def door(self, s, face, centre, width, height, passage=False):
        if not passage:
            _panel(s, 'dark', face, centre, width, height, .08)
        _frame(s, 'trim', face, centre, width, height, bar=.08, depth=.12)


STYLES = {cls.name: cls for cls in (Masonry, Scaffold, Timber, Rock, Crates, Neon)}


# ============================================================================================ one structure
class Structure:
    """A node about (0, 0, zc) with the boxes it occupies, the decks it offers and the spots it carries."""

    def __init__(self, name, zc, style, palette, kind, seed=0):
        self.root, self.zc, self.style, self.palette, self.kind = Node(name), zc, style, palette, kind
        self.origin = (0, 0, -zc)
        self.rng = Random(seed)
        self.boxes, self.decks, self.carries = [], [], []

    @property
    def name(self):
        return self.root.name

    def shape(self, role):
        return self.root.shape(self.palette[role])

    def box(self, role, lo, hi, **kw):
        lo, hi = [min(a, b) for a, b in zip(lo, hi)], [max(a, b) for a, b in zip(lo, hi)]
        if min(b - a for a, b in zip(lo, hi)) <= 1e-4:
            return
        self.shape(role).box(((lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, (lo[2] + hi[2]) / 2 - self.zc),
                             (hi[0] - lo[0], hi[1] - lo[1], hi[2] - lo[2]), **kw)

    def occupy(self, lo, hi):
        self.boxes.append((tuple(min(a, b) for a, b in zip(lo, hi)), tuple(max(a, b) for a, b in zip(lo, hi))))

    def mass(self, lo, hi, role, face, passages=()):
        """A solid volume, with passages (along, width) cut through its ground floor along the face's normal."""
        axis = face[0]
        k = 2 if axis == 'x' else 0         # passages run across the face: they cut the face's own length
        cuts = sorted(passages)
        pieces, start = [], lo[k]
        for along, width in cuts:
            a, b = along - width / 2, along + width / 2
            if a > start + .3:
                pieces.append((start, a))
            start = max(start, b)
        if hi[k] > start + .3:
            pieces.append((start, hi[k]))
        for a, b in pieces:
            l, h = list(lo), list(hi)
            l[k], h[k] = a, b
            self.style.mass(self, tuple(l), tuple(h), role, face)
            self.occupy(l, h)
        for along, width in cuts:
            l, h = list(lo), list(hi)
            l[k], h[k] = along - width / 2, along + width / 2
            l[1] = lo[1] + DOOR_H
            if h[1] - l[1] > .3:
                self.style.mass(self, tuple(l), tuple(h), 'lintel', face)
                self.occupy(l, h)
            facing, _ = _faces(lo, hi, (face[0], face[1]))
            self.style.door(self, facing, (along, lo[1]), width, DOOR_H, passage=True)

    def slab(self, lo, hi):
        self.style.deck(self, lo, hi)
        self.occupy(lo, hi)
        self.decks.append((lo[0], hi[0], hi[1], lo[2], hi[2]))

    def triangles(self):
        return self.root.triangle_count()

    def world(self):
        """Every triangle in world coordinates, (m, 3, 3)."""
        tris = [tri for _, tri in self.root.world_triangles()]
        out = np.array(tris, float).reshape(-1, 3, 3)
        out[:, :, 2] += self.zc
        return out

    def arrays(self):
        lo = np.array([b[0] for b in self.boxes], float).reshape(-1, 3)
        hi = np.array([b[1] for b in self.boxes], float).reshape(-1, 3)
        return lo, hi


# ============================================================================================ planning
@dataclass
class Spot:
    x: float
    y: float
    z: float
    enemy: object = None
    foot: tuple = ()            # (x0, x1, z0, z1): what the enemy covers from spawn to rest, feet included

    @property
    def key(self):
        return (self.x, self.y, self.z)

    @property
    def side(self):
        return 0 if abs(self.x) < 2.4 else (1 if self.x > 0 else -1)


class Plan:
    def __init__(self, chart, art, geometry, settings, *, modkit=False, records=None, track=''):
        self.chart, self.settings, self.modkit, self.track = chart, settings, modkit, track
        self.style = style_of(settings.style)
        self.palette = {**self.style.palette(modkit), **dict(settings.materials)}
        self.scenery = Scenery(art, geometry)
        self.foes = enemies(chart, records)
        self.bodies = Bodies(self.foes)
        self.built = []
        self.counts = {'existing': 0, 'ledge': 0, 'bridge': 0, 'support': 0, 'pad': 0}
        self.lines = []
        self.opened, self.left, self.entrances = 0, [], 0
        self.carved = {'moved': 0, 'removed': 0, 'swapped': 0}
        self.triangles = 0
        self.obstacles = self._obstacles()
        self.avoid = [(it.lo - 1.0, it.hi + 1.0) for it in self.scenery.items if it.kind == 'moving']
        self.avoid += [((-40, -5, a * SPEED - 2), (40, 40, b * SPEED + 2)) for a, b in settings.keep_clear]
        self.serial = 0
        self.changes = {}             # (name, point, scale) of the level's props -> new member, or None: removed
        self.cleared = 0
        self.unhidden = 0
        self.why = []                 # why each attempt for the current spot failed, for the pad report

    # -- the tests every generated part passes ---------------------------------------------------------------------
    def _obstacles(self):
        out = []
        for seconds, row in self.chart.rows.items():
            if row['obstacles'] or row.get('dynamic'):
                # Clear of the shell and the room to dodge it; over a pillar, nothing below its top.
                z = seconds * SPEED + .5
                out.append(((-3.0, -1, z - 1.5), (3.0, CLEAR_Y, z + 1.5)))
                out.append(((-1.2, -1, z - 1.5), (1.2, 4.6, z + 1.5)))
        return out

    def problem(self, s, carried=()):
        """Why a structure cannot be kept, or None."""
        if not s.boxes:
            return 'nothing built'
        lo, hi = s.arrays()
        if ((lo[:, 0] < LANE) & (hi[:, 0] > -LANE) & (lo[:, 1] < CLEAR_Y)).any():
            return 'in the lane'
        for a, b in self.obstacles + self.avoid:
            a, b = np.asarray(a, float), np.asarray(b, float)
            if ((lo < b) & (hi > a)).all(1).any():
                return 'by an obstacle or a set piece'
        for other in self.built:
            olo, ohi = other.arrays()
            if not len(olo):
                continue
            overlap = np.minimum(hi[:, None], ohi[None]) - np.maximum(lo[:, None], olo[None])
            if (overlap > .05).all(2).any():
                return f'inside {other.name}'
        s.clears = set()
        for a, b in s.boxes:
            for owner in self.scenery.inside(a, b):
                why = self.carvable(self.scenery.items[owner])
                if why:
                    return f"inside the level's own {self.scenery.items[owner].name} ({why})"
                s.clears.add(owner)
        hidden = self.bodies.hidden_by(s.world())
        if hidden:
            e = self.foes[min(hidden)]
            return f'would hide {_who(e)}'
        touched = self.bodies.touched(lo, hi) or self._touched_by(s.world())
        if touched:
            e = self.foes[min(touched)]
            return f'stands in the path of {_who(e)}'
        if self.triangles + s.triangles() > self.settings.budget:
            return 'over the triangle budget'
        return None

    def keep(self, s):
        self.built.append(s)
        self.triangles += s.triangles()
        for owner in sorted(getattr(s, 'clears', ())):
            # A repeated prop of the level inside the new structure (a lamp, a crate) makes way for it.
            item = self.scenery.items[owner]
            if not item.state:
                self.changes[(item.name, item.point, item.scale)] = None
                item.state = 'removed'
                self.cleared += 1
                self._kill(owner)

    def carvable(self, item):
        """Why the level's own item may not be moved or removed, or None."""
        if item.kind == 'ground':
            return "the level's ground mesh (.pw_geo), which is not cut"
        if item.name.startswith('Shell'):
            return "an obstacle's shell"
        if item.kind == 'moving':
            return 'a moving set piece'
        if any(fnmatchcase(item.name, pattern) for pattern in self.settings.no_carve):
            return 'marked no_carve'
        if item.anchor:
            return 'it carries a raised enemy or a ledge'
        if item.count < 2:
            return 'placed once: a set piece'
        return None

    def new(self, kind, zc, seed=None):
        self.serial += 1
        name = f'Foothold{self.style.name.title()}{kind.title()}{self.serial:03d}'
        return Structure(name, round(zc, 2), self.style, self.palette, kind, self.serial if seed is None else seed)

    # -- spots -----------------------------------------------------------------------------------------------------
    def spots(self):
        out, seen = [], set()
        for x, y, z in self.chart.perches:
            key = (round(x, 2), round(y, 2), round(z, 2))
            if key in seen:
                continue
            seen.add(key)
            enemy = next((e for e in self.foes if np.allclose(e.foot, (x, y, z), atol=.06)), None)
            xs, zs = [x], [z]
            if enemy is not None and _moving(enemy):
                for t in enemy.times(.3):
                    p = enemy.position(t)
                    xs.append(float(p[0]))
                    zs.append(float(p[2]))
            out.append(Spot(x, y, z, enemy, (min(xs), max(xs), min(zs) - EDGE, max(zs) + 1.0)))
        return out

    def passages(self, lo, hi, axis):
        """Where runners cross a ground-floor volume: [(along, width)], or None if one runs along it."""
        lo, hi = np.asarray(lo, float), np.asarray(hi, float)
        b = self.bodies
        c = b.centres
        sel = ((c[:, 0] > lo[0] - .4) & (c[:, 0] < hi[0] + .4) & (c[:, 2] > lo[2] - .4) & (c[:, 2] < hi[2] + .4)
               & (c[:, 1] < lo[1] + DOOR_H - .4))
        if not sel.any():
            return []
        k = 2 if axis == 'x' else 0
        out = []
        for i in sorted(set(b.owner[sel].tolist())):
            mine = sel & (b.owner == i)
            values = c[mine, k]
            if values.max() - values.min() > DOOR_W - .6:
                return None
            out.append(((values.max() + values.min()) / 2, DOOR_W))
        merged = []
        for along, width in sorted(out):
            if merged and along - width / 2 < merged[-1][0] + merged[-1][1] / 2 + .4:
                a = merged[-1][0] - merged[-1][1] / 2
                b2 = along + width / 2
                merged[-1] = ((a + b2) / 2, b2 - a)
            else:
                merged.append((along, width))
        return merged

    # -- footholds -------------------------------------------------------------------------------------------------
    def footholds(self):
        spots = self.spots()
        open_ = []
        for spot in spots:
            owner = self.scenery.support(spot.x, spot.y, spot.z)
            if owner is not None:
                self.scenery.items[owner].anchor = True
                self._claim([spot], 'existing')
            else:
                open_.append(spot)
        groups = _groups(open_)
        done = set()
        # Bridges first: groups over the lane, or facing each other across it, at one height and near in z: all of
        # them on one deck if that passes, else the group with each partner in turn, else the lane group alone.
        for i, g in enumerate(groups):
            if i in done or g[0].y < 3.9 or max(abs(p.x) for p in g) > 3.6:
                continue
            partners = [j for j, h in enumerate(groups) if j not in done and j != i and abs(h[0].y - g[0].y) < .3
                        and h[0].side != g[0].side and _overlap(g, h, 4.0) and max(abs(p.x) for p in h) <= 3.6]
            options = ([partners] if len(partners) > 1 else []) + [[j] for j in partners]
            if g[0].side == 0:
                options.append([])
            for option in options:
                if self._bridge(g + [p for j in option for p in groups[j]]):
                    done.add(i)
                    done.update(option)
                    break
        for i, g in enumerate(groups):
            if i in done:
                continue
            if g[0].side == 0:
                if not self._cantilever(g):
                    for spot in g:
                        if not self._cantilever([spot]):
                            self._pad(spot)
                continue
            if self._ledge(g) or self._terrace(g):
                continue
            for spot in g:
                if (self._ledge([spot]) or self._terrace([spot]) or self._tower(spot)
                        or (abs(spot.x) <= 3.6 and spot.y >= 3.9 and (self._bridge([spot]) or self._cantilever([spot])))):
                    continue
                self._pad(spot)

    def _claim(self, spots, kind):
        keys = {(round(p.x, 3), round(p.y, 3), round(p.z, 3)) for p in spots}
        kept = []
        for spot in self.chart.perches:
            if tuple(round(v, 3) for v in spot) in keys:
                self.chart.on_scenery.append(spot)
            else:
                kept.append(spot)
        self.chart.perches[:] = kept
        self.counts[kind] += len(spots)

    def _attempt(self, s, spots, kind):
        why = self.problem(s, spots)
        if why:
            self.why.append(f'{s.kind} {why}')
            return why
        self.keep(s)
        s.carries = [p.key for p in spots]
        self._claim(spots, kind)
        return None

    def _tongues(self, s, spots, side, face_abs, top, layout='wall', piers=True):
        """The deck. 'wall': a tongue from the wall face to half a metre in front of each figure, on brackets.
        'spine': a walk along the back of the group from the wall, and a tongue forward from it under each figure
        only as wide as the figure, on a pier, so a nearer figure's deck does not hide a further one."""
        if layout == 'wall':
            for p in spots:
                x0, x1, z0, z1 = p.foot
                inner = min(abs(x0), abs(x1)) - EDGE
                a, b = sorted((side * inner, side * face_abs))
                s.slab((a, top - DECK, z0), (b, top, z1))
                s.style.lip(s, (side * inner - .03, top - DECK - .06, z0 + .1), (side * inner + .03, top - DECK, z1 - .1))
                for z in (z0 + .3, z1 - .3):
                    s.style.bracket(s, side * face_abs, side * inner, top, z)
            return
        back = max(p.foot[3] for p in spots)
        spine = back - 1.5
        inner = min(min(abs(p.foot[0]), abs(p.foot[1])) for p in spots) - EDGE
        a, b = sorted((side * inner, side * face_abs))
        s.slab((a, top - DECK, spine), (b, top, back))
        s.style.lip(s, (a, top - DECK - .06, spine - .03), (b, top - DECK, spine + .03))
        for z in (spine + .3, back - .3):
            s.style.bracket(s, side * face_abs, side * inner, top, z)
        for p in spots:
            x0, x1, z0, z1 = p.foot
            if z0 >= spine - .05:
                continue
            near, far = min(abs(x0), abs(x1)) - EDGE, max(abs(x0), abs(x1)) + EDGE
            a, b = sorted((side * near, side * far))
            s.slab((a, top - DECK, z0), (b, top, spine))
            s.style.lip(s, (a, top - DECK - .06, z0 - .03), (b, top - DECK, z0 + .03))
            if piers and spine - z0 > 1.6 and top - DECK > 1.0:
                c = side * (near + far) / 2
                lo, hi = (c - .45, 0, z0 + .1), (c + .45, top - DECK, z0 + 1.0)
                s.style.mass(s, lo, hi, 'pier', ('x', -side))
                s.occupy(lo, hi)

    def _ledge(self, spots):
        """(b) A ledge on a wall of the level's own that rises beside the spots."""
        side, top = spots[0].side, spots[0].y
        faces = [self.scenery.wall(p.x, p.y, p.z, side) for p in spots]
        if any(f is None or f[0] is None for f in faces):
            return False
        face = min(f[0] for f in faces)
        if face - max(abs(p.x) for p in spots) > 3.5:
            return False
        for layout, piers in (('wall', False), ('spine', True), ('spine', False)):
            s = self.new('ledge', sum(p.z for p in spots) / len(spots))
            self._tongues(s, spots, side, face + .1, top, layout, piers)
            if not self._attempt(s, spots, 'ledge'):
                for f in faces:
                    for owner in f[1]:
                        self.scenery.items[owner].anchor = True
                return True
        return False

    def _terrace(self, spots):
        """(d) A building of the style beside the spots: its wall rises past them, a doorway behind each."""
        side, top = spots[0].side, spots[0].y
        outer = max(max(abs(p.foot[0]), abs(p.foot[1])) for p in spots)
        z0 = min(p.foot[2] for p in spots) - .5
        z1 = max(p.foot[3] for p in spots) + .5
        if z1 - z0 < 3.4:
            mid = (z0 + z1) / 2
            z0, z1 = mid - 1.7, mid + 1.7
        layouts = (('wall', False),) + ((('spine', True), ('spine', False)) if len(spots) > 1 else ())
        for layout, piers in layouts:
            for gap in (.6, 1.2, 2.2):
                for rise in (RISE, 1.2, 0.0):
                    face_abs = outer + gap
                    s = self.new('support', (z0 + z1) / 2)
                    lo, hi = (side * face_abs, 0, z0), (side * (face_abs + 2.6), top + rise, z1)
                    lo, hi = tuple(min(a, b) for a, b in zip(lo, hi)), tuple(max(a, b) for a, b in zip(lo, hi))
                    passages = self.passages(lo, hi, 'x')
                    if passages is None:
                        break
                    s.mass(lo, hi, 'terrace', ('x', -side), passages)
                    self._tongues(s, spots, side, face_abs, top, layout, piers)
                    if rise >= 2.4:
                        for p in spots:
                            s.style.door(s, ('x', side * face_abs, -side), (p.z, top), 1.2, 2.2)
                    if not self._attempt(s, spots, 'support'):
                        return True
        return False

    def _tower(self, spot):
        """(d) A tower of the style under one spot, set outward so the floor columns run free beside it."""
        side, top = spot.side, spot.y
        x0, x1, z0, z1 = spot.foot
        for inner in sorted({max(LANE + .1, abs(spot.x) - .6), max(LANE + .1, abs(spot.x) - .2)}):
            for rise in (1.4, 0.0):
                s = self.new('support', spot.z)
                lo = (side * inner, 0, min(z0, spot.z - 1.0))
                hi = (side * (inner + 2.6), top, max(z1, spot.z + 2.2))
                lo, hi = tuple(min(a, b) for a, b in zip(lo, hi)), tuple(max(a, b) for a, b in zip(lo, hi))
                passages = self.passages(lo, hi, 'x')
                if passages is None:
                    return False
                s.mass(lo, (hi[0], hi[1] - DECK, hi[2]), 'tower', ('x', -side), passages)
                s.slab((lo[0], top - DECK, lo[2]), (hi[0], top, hi[2]))
                if rise:
                    back = (lo[0], top, hi[2] - .6), (hi[0], top + rise, hi[2])
                    s.style.mass(s, back[0], back[1], 'back', ('z', -1))
                    s.occupy(*back)
                    s.style.door(s, ('z', hi[2] - .6, -1), (spot.x, top), 1.1, rise - .1)
                if not self._attempt(s, [spot], 'support'):
                    return True
        return False

    def _bridge(self, spots):
        """(c) One deck across the lane on piers outside it, stepped so each figure's feet show."""
        top = spots[0].y
        width = max(4.6, max(max(abs(p.foot[0]), abs(p.foot[1])) for p in spots) + 1.3)
        z1 = max(p.foot[3] for p in spots)
        for spine_depth, rise, screen in ((2.0, RISE, True), (2.0, RISE, False), (2.0, 0, True), (2.0, 0, False),
                                          (1.2, RISE, False), (1.2, 0, False)):
            if True:
                s = self.new('bridge', sum(p.z for p in spots) / len(spots))
                spine = z1 - spine_depth
                s.slab((-width, top - DECK, spine), (width, top, z1))
                if screen:
                    # A screen wall along the back of the deck: something to stand against and come out of.
                    lo, hi = (-width, top, z1 - .45), (width, top + 1.3, z1)
                    s.style.mass(s, lo, hi, 'back', ('z', -1))
                    s.occupy(lo, hi)
                    for p in spots:
                        s.style.door(s, ('z', z1 - .45, -1), (p.x, top), 1.1, 1.25)
                for p in spots:
                    x0, x1, a, b = p.foot
                    if a < spine:
                        s.slab((x0 - 1.0, top - DECK, a), (x1 + 1.0, top, spine))
                        s.style.lip(s, (x0 - 1.0, top - DECK - .06, a - .03), (x1 + 1.0, top - DECK, a + .03))
                s.style.lip(s, (-width, top - DECK - .06, spine - .03), (width, top - DECK, spine + .03))
                ok = True
                for side in (-1, 1):
                    lo = (side * width, 0, spine - .2)
                    hi = (side * (width + 1.6), top + rise, z1 + .2)
                    lo, hi = tuple(min(a, b) for a, b in zip(lo, hi)), tuple(max(a, b) for a, b in zip(lo, hi))
                    passages = self.passages(lo, hi, 'x')
                    if passages is None:
                        ok = False
                        break
                    s.mass(lo, hi, 'pier', ('x', -side), passages)
                if ok and not self._attempt(s, spots, 'bridge'):
                    return True
        return False

    def _cantilever(self, spots):
        """(c) A deck reaching over the lane from a building on one side."""
        top = spots[0].y
        if top < 3.9:
            return False
        z0 = min(p.foot[2] for p in spots) - .3
        z1 = max(p.foot[3] for p in spots) + .3
        for side in (1, -1) if sum(p.x for p in spots) >= 0 else (-1, 1):
            for face_abs in (4.6, 6.0):
                s = self.new('bridge', (z0 + z1) / 2)
                lo, hi = (side * face_abs, 0, z0), (side * (face_abs + 2.6), top + RISE, z1)
                lo, hi = tuple(min(a, b) for a, b in zip(lo, hi)), tuple(max(a, b) for a, b in zip(lo, hi))
                passages = self.passages(lo, hi, 'x')
                if passages is None:
                    continue
                s.mass(lo, hi, 'terrace', ('x', -side), passages)
                for p in spots:
                    x0, x1, a, b = p.foot
                    inner = (x0 - EDGE) if side > 0 else (x1 + EDGE)
                    s.slab((min(inner, side * face_abs), top - DECK, a), (max(inner, side * face_abs), top, b))
                    s.style.lip(s, (inner - .03, top - DECK - .06, a), (inner + .03, top - DECK, b))
                    s.style.door(s, ('x', side * face_abs, -side), (p.z, top), 1.2, 2.2)
                    for z in (a + .3, b - .3):
                        s.style.bracket(s, side * face_abs, inner, top, z)
                if not self._attempt(s, spots, 'bridge'):
                    return True
        return False

    def _pad(self, spot):
        """(e) The last resort: a pad, named as a perch so tools/check_staging.py counts it as one."""
        # The smallest change that hides nobody: a full pad, a smaller one, then one reaching forward (a ray to a
        # figure further on passes under the part in front of this one and over the part behind it).
        for size, shift, post in ((1.0, 0, 'back'), (.7, 0, 'back'), (.7, -.35, 'back'), (1.0, 0, 'out'),
                                  (.7, -.35, 'out'), (.5, -.45, 'out'), (.5, 0, 'back')):
            s = self.new('pad', spot.z)
            s.root.name = f'PerchFoothold{self.style.name.title()}{self.serial:03d}'
            z = spot.z + shift
            s.style.pad(s, spot.x, spot.y, z, size, post)
            s.occupy((spot.x - .8 * size, spot.y - .25, z - .6 * size), (spot.x + .8 * size, spot.y, z + .6 * size))
            if not self.bodies.hidden_by(s.world()):
                break
        self.built.append(s)
        self.triangles += s.triangles()
        s.carries = [spot.key]
        self._claim([spot], 'pad')
        tried = '; '.join(dict.fromkeys(self.why[-4:])) or 'nothing else fitted'
        self.lines.append(f'    bare pad: {_who(spot.enemy) if spot.enemy else ""} at x {spot.x:+g}, {spot.y:g} m up, '
                          f'z {spot.z:.1f} ({tried}). Build architecture there (docs/layout.md).')

    # -- carving ---------------------------------------------------------------------------------------------------
    def carve(self, art):
        """Open paths through the level's repeated scenery. Returns the art with the changes."""
        sc, b = self.scenery, self.bodies
        if sc.tree is None or not len(b.centres):
            return art
        moving = np.array([_moving(e) for e in b.foes], bool)
        sel = moving[b.owner] & (b.ahead > .5) & (b.ahead < DRAW)
        hits = {}                     # item -> enemies
        for c, r, o, k in zip(b.centres[sel], b.radii[sel], b.owner[sel], b.part[sel]):
            idx = sc.near(c, r - GRAZE)
            for i in idx:
                if k == 0 and sc.points[i][1] < c[1] + .25:
                    continue        # the ground or a kerb under its feet: check_paths calls that `feet`, not a clip
                hits.setdefault(int(sc.owner[i]), set()).add(int(o))
        changes = self.changes
        extra = []                    # generated openings
        openings = dict(self.settings.openings)
        blocked = {}
        for owner in sorted(hits):
            item = sc.items[owner]
            if item.state:
                continue                # already made way for a structure
            why = self.carvable(item)
            done = None
            if why is None:
                done = self._open(owner, item, hits[owner], openings, changes, extra)
            if done is None:
                for enemy in sorted(hits[owner]):
                    blocked.setdefault(enemy, []).append((item.name, why or 'no move, swap or gap cleared it'))
        opened = {e for es in hits.values() for e in es} - set(blocked)
        self.opened = len(opened)
        # Sight lines: a repeated prop that hides an enemy at its row time, half a second later or at its beat is
        # moved or taken away too (the game's tool carves round an enemy; tools/check_sightlines.py's MUST FIX).
        for owner, item in enumerate(sc.items):
            if item.kind != 'static' or item.state or item.lo is None or self.carvable(item):
                continue
            if item.lo[0] > 16 or item.hi[0] < -16:
                continue
            hidden = self.bodies.hidden_by(self._triangles(item.name, item.point, item.scale))
            if hidden:
                self._open(owner, item, hidden, {}, changes, [], unhide=True)
                self.unhidden += len(hidden)
        for enemy, parts in sorted(blocked.items()):
            e = b.foes[enemy]
            for name, why in parts:
                self.left.append(f'    left for the author: MUST FIX runs through  {_who(e)}: it runs through {name} '
                                 f'({why}). Move the enemy, give it a pop-in sequence, or open the scenery.')
        for s in extra:
            self.keep(s)
        return art

    def _open(self, owner, item, foes, openings, changes, extra, unhide=False):
        sc, b = self.scenery, self.bodies
        identity = (item.name, item.point, item.scale)
        _, _, ps, _ = _tools()
        p = ps.values(item.point)
        member = {'name': item.name, 'point': item.point, 'scale': item.scale}

        def clears(name, point):
            tris = self._triangles(name, point, item.scale)
            if tris is None:
                return False
            pts, _ = _samples(tris)
            if not len(pts):
                return True
            for i, near in enumerate(self._centre_tree().query_ball_point(pts, .45)):
                for j in near:
                    if np.linalg.norm(b.centres[j] - pts[i]) < b.radii[j] - GRAZE and pts[i][1] >= .35:
                        return False
            lo = np.array([pt.min(0) for pt in self._parts(name, point, item.scale)])
            hi = np.array([pt.max(0) for pt in self._parts(name, point, item.scale)])
            if ((lo[:, 0] < LANE) & (hi[:, 0] > -LANE) & (lo[:, 1] < CLEAR_Y) & (hi[:, 1] > .2)).any():
                return False
            for other in self.built:
                olo, ohi = other.arrays()
                if len(olo) and ((np.minimum(hi[:, None], ohi[None]) - np.maximum(lo[:, None], olo[None])) > .05).all(2).any():
                    return False
            if unhide:
                return not self.bodies.hidden_by(tris)
            before = self.bodies.hidden_by(self._triangles(item.name, item.point, item.scale))
            return not (self.bodies.hidden_by(tris) - before)

        variant = openings.get(item.name)
        if variant and variant in sc.models and clears(variant, item.point):
            changes[identity] = {**member, 'name': variant}
            item.state = 'swapped'
            self.carved['swapped'] += 1
            self._kill(owner)
            return True
        side = 1 if p[0] >= 0 else -1
        for dx, dz in ((0, .8), (0, -.8), (side * .8, 0), (0, 1.6), (0, -1.6), (side * 1.6, 0), (side * .8, .8),
                       (side * .8, -.8), (0, 2.4), (0, -2.4), (side * 2.4, 0)):
            q = p.copy()
            q[0] += dx
            q[2] += dz
            point = ','.join(f'{v:.5g}' for v in q)
            if clears(item.name, point):
                changes[identity] = {**member, 'point': point}
                item.state = 'moved'
                self.carved['moved'] += 1
                self._kill(owner)
                return True
        changes[identity] = None
        item.state = 'removed'
        self.carved['removed'] += 1
        self._kill(owner)
        # A doorway frame where the instance stood, so the gap reads as an opening.
        lo, hi = item.lo, item.hi
        if not unhide and hi[1] - lo[1] >= 2.4 and (hi[0] - lo[0]) < 1.2 <= (hi[2] - lo[2]):
            s = self.new('opening', (lo[2] + hi[2]) / 2)
            x = (lo[0] + hi[0]) / 2
            t = max(.3, hi[0] - lo[0])
            h = min(hi[1], 4.0)
            zc = (lo[2] + hi[2]) / 2
            for a, c in ((lo[2], zc - DOOR_W / 2), (zc + DOOR_W / 2, hi[2])):
                if c - a > .25:
                    s.style.mass(s, (x - t / 2, 0, a), (x + t / 2, h, c), 'jamb', ('x', -side))
                    s.occupy((x - t / 2, 0, a), (x + t / 2, h, c))
            if h - DOOR_H > .25:
                s.style.mass(s, (x - t / 2, DOOR_H, zc - DOOR_W / 2), (x + t / 2, h, zc + DOOR_W / 2), 'lintel', ('x', -side))
                s.occupy((x - t / 2, DOOR_H, zc - DOOR_W / 2), (x + t / 2, h, zc + DOOR_W / 2))
            if not self.problem(s):
                extra.append(s)
        return True

    def _touched_by(self, tris):
        """The enemies whose body sinks into the drawn triangles (the exact test: a style may draw past its boxes)."""
        pts, _ = _samples(tris)
        b = self.bodies
        if not len(pts) or not len(b.centres):
            return set()
        found = set()
        for i, near in enumerate(self._centre_tree().query_ball_point(pts, .45)):
            for j in near:
                if np.linalg.norm(b.centres[j] - pts[i]) < b.radii[j] - GRAZE:
                    if b.part[j] == 0 and pts[i][1] < b.centres[j][1] - .1:
                        continue        # what it stands or runs on
                    found.add(int(b.owner[j]))
        return found

    def _centre_tree(self):
        if getattr(self, '_tree', None) is None:
            from scipy.spatial import cKDTree
            self._tree = cKDTree(self.bodies.centres)
        return self._tree

    def _kill(self, owner):
        self.scenery.alive &= self.scenery.owner != owner

    def _parts(self, name, point, scale):
        _, _, ps, _ = _tools()
        node = ps.parse_node(self.scenery.models[name]['object'])
        p, s = ps.values(point), ps.values(scale)
        m = ps.matrix(p[:3], p[3:7], s)
        return [(tri @ m[:3, :3].T + m[:3, 3]).reshape(-1, 3) for tri, mat in ps.transformed(node, np.eye(4), {})
                if not ps.see_through(mat)]

    def _triangles(self, name, point, scale):
        if name not in self.scenery.models:
            return None
        parts = self._parts(name, point, scale)
        return np.concatenate([pt.reshape(-1, 3, 3) for pt in parts]) if parts else np.zeros((0, 3, 3))

    # -- entrances -------------------------------------------------------------------------------------------------
    def entrances_(self):
        for e in self.foes:
            kind = e.target['enemyType']
            if kind in ('FlyingBomb', 'Mounted Enemy'):
                continue
            spawn = e.position(e.spawn)
            if spawn[1] > .5:
                continue                        # raised: their foothold has its doorway
            ahead = spawn[2] - e.spawn * SPEED
            if not .5 < ahead < NEAR or (spawn[1] - e.foot[1]) > 1.5:
                continue
            if self.scenery.something_near(spawn) or self._built_near(spawn):
                continue
            if self.triangles > self.settings.budget * .9:
                break
            for s in self._entrance_options(e, spawn, kind):
                if not self.problem(s):
                    self.keep(s)
                    self.entrances += 1
                    break

    def _built_near(self, foot):
        for s in self.built:
            for lo, hi in s.boxes:
                dx = max(lo[0] - foot[0], 0, foot[0] - hi[0])
                dz = max(lo[2] - foot[2], 0, foot[2] - hi[2])
                if hypot(dx, dz) <= BESIDE and hi[1] >= foot[1] + 1.0:
                    return True
        return False

    def _entrance_options(self, e, spawn, kind):
        x, _, z = (float(v) for v in spawn)
        rest = e.position(e.cue)
        run = rest - spawn
        if kind == 'Shield' or abs(x) < LANE + .3:
            # A gate over the lane behind it: it charges out of the gate's mouth.
            for gz in (z + .8, z + 1.6):
                s = self.new('entrance', gz)
                for side in (-1, 1):
                    lo, hi = (side * 2.45, 0, gz - .35), (side * 3.15, 4.4, gz + .35)
                    lo, hi = tuple(min(a, b) for a, b in zip(lo, hi)), tuple(max(a, b) for a, b in zip(lo, hi))
                    s.style.mass(s, lo, hi, 'jamb', ('z', -1))
                    s.occupy(lo, hi)
                s.style.mass(s, (-3.15, 3.7, gz - .35), (3.15, 4.4, gz + .35), 'lintel', ('z', -1))
                s.occupy((-3.15, 3.7, gz - .35), (3.15, 4.4, gz + .35))
                yield s
            return
        if hypot(run[0], run[2]) >= 1.0 and abs(run[0]) > 2 * abs(run[2]):
            # A side runner: a doorway in a wall across its run, with the dark room it comes out of behind.
            d = 1 if run[0] > 0 else -1
            for lead in (.7, 1.2):
                wx = x + d * lead
                s = self.new('entrance', z)
                face = ('x', wx - d * .25, -d)
                lo, hi = (wx - .25, 0, z - DOOR_W / 2 - 1.4), (wx + .25, 3.6, z + DOOR_W / 2 + 1.4)
                s.mass(lo, hi, 'jamb', ('x', d), [(z, DOOR_W)])
                back = (x - d * 1.0 - .15, 0, z - 1.1), (x - d * 1.0 + .15, 3.0, z + 1.1)
                s.style.mass(s, back[0], back[1], 'back', ('x', d))
                s.occupy(*back)
                _panel(s, 'dark', ('x', x - d * 1.0 + d * .15, d), (z, 0), 1.6, 2.6, .04)
                yield s
            return
        # It appears where it stands (or walks a step): a wall behind it with a dark door, framing it.
        side = 1 if x > 0 else -1
        a, b = sorted((side * max(abs(x) - 1.9, LANE + .05), x + side * 1.9))
        for gap in (1.0, 1.8):
            s = self.new('entrance', z + gap)
            lo, hi = (a, 0, z + gap), (b, 3.4, z + gap + .5)
            s.style.mass(s, lo, hi, 'back', ('z', -1))
            s.occupy(lo, hi)
            s.style.door(s, ('z', z + gap, -1), (x, 0), 1.3, 2.5)
            yield s

    # -- output ----------------------------------------------------------------------------------------------------
    def models(self):
        """(models, placements) of everything generated; identical structures share one model."""
        models, placements, keys = [], [], {}
        for s in self.built:
            name = s.root.name
            s.root.name = 'X'
            body = json.dumps(s.root.to_json(), sort_keys=True)
            s.root.name = name
            if body not in keys:
                keys[body] = name
                models.append(prop(name, s.root))
            placements.append({'name': keys[body], 'point': f'0,0,{s.zc:.6g},0,0,0,1', 'scale': '1,1,1'})
        return models, placements

    def report(self):
        c = self.counts
        total = sum(c.values())
        line = (f'  footholds ({self.style.name}): {total} raised spots: {c["existing"]} on existing structure, '
                f'{c["ledge"]} on ledges, {c["bridge"]} on bridges, {c["support"]} on supports, {c["pad"]} on bare '
                f'pads; carving: {self.opened} paths opened ({self.carved["moved"]} parts moved, '
                f'{self.carved["removed"]} removed, {self.carved["swapped"]} swapped), {self.unhidden} sight lines opened, '
                f'{len(self.left)} left for the author, {self.cleared} props cleared for structures; '
                f'{self.entrances} entrances')
        return '\n'.join([line, *self.lines, *self.left])


def _who(enemy):
    if enemy is None:
        return 'an enemy'
    w = enemy.who
    return f'{w["written"]:.2f}s {w["token"]} ({enemy.target["enemyType"]}, x {w["x"]:+g} m)'


def _groups(spots, gap=4.5, longest=14.0):
    """Neighbouring spots on one side at one height, along the lane: one structure each."""
    out = []
    for spot in sorted(spots, key=lambda p: (p.side, round(p.y * 2), p.z, p.x)):
        g = out[-1] if out else None
        if (g and g[-1].side == spot.side and abs(g[-1].y - spot.y) < .3 and spot.z - g[-1].z < gap
                and spot.z - g[0].z < longest):
            g.append(spot)
        else:
            out.append([spot])
    return out


def _overlap(g, h, margin):
    return min(p.z for p in g) - margin < max(p.z for p in h) and min(p.z for p in h) - margin < max(p.z for p in g)


def _rewrite(art, changes):
    if not changes:
        return art
    art = dict(art)

    def member(m):
        identity = (m['name'], m['point'], m.get('scale', '1,1,1'))
        if identity not in changes:
            return m
        return changes[identity]

    for mode in ('static', 'dynamic'):
        key = mode + 'Props'
        if key in art:
            art[key] = [n for n in (member(m) for m in art[key]) if n is not None]
        key = mode + 'CullingRanges'
        if key in art:
            art[key] = [{**g, 'members': [n for n in (member(m) for m in g['members']) if n is not None]}
                        for g in art[key]]
    return art


# ============================================================================================ the entry point
def apply(chart, art, geometry, settings, *, modkit=False, records=None, track=''):
    """Build footholds under the chart's raised spots, carve its paths, add entrances. Returns (art, report).

    Moves every spot it carries from `chart.perches` to `chart.on_scenery`."""
    art, report, _ = build(chart, art, geometry, settings, modkit=modkit, records=records, track=track)
    return art, report


def build(chart, art, geometry, settings, *, modkit=False, records=None, track=''):
    """As apply, and the Plan too (what was built, carved and left), for tests and tools: (art, report, plan)."""
    settings = settings_of(settings)
    plan = Plan(chart, art, geometry, settings, modkit=modkit, records=records, track=track)
    plan.footholds()
    art = dict(art)
    if settings.carve:
        plan.carve(art)
    if settings.entrances:
        plan.entrances_()
    art = _rewrite(art, plan.changes)
    models, placements = plan.models()
    groups = list(art.get('staticCullingRanges', ()))
    for member in placements:
        cell = floor(float(member['point'].split(',')[2]) / 16)
        groups.append({'range': f'{max(-1, cell - 4)},{cell + 2}', 'members': [member]})
    art.update(staticCullingRanges=groups, propsDictionary=[*art.get('propsDictionary', ()), *models])
    art.setdefault('staticProps', [])
    art.setdefault('dynamicProps', [])
    art.setdefault('dynamicCullingRanges', [])
    return art, plan.report(), plan
