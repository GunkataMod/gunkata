"""Check a built level's world for faults that were only found in the headset.

    python3 tools/check_world.py "local-scenes/Name.zip"
    python3 tools/check_world.py "local-scenes/Name.zip" --only depth rides --track halo

Every line names the object, the time and the number it failed on. The checks, and what each measures:

  depth     The game draws nothing deeper than DRAW_DEPTH (about 47 m) along the line of sight. A part that rides
            with the player must lie wholly inside it; a moving part must come inside it while it moves; a
            static prop must come inside it at some time while it exists.
  rides     A part that keeps pace with the player (a tween that moves it along the lane at the player's speed
            for RIDE_MIN_SECONDS or more) sits at one distance, and every piece of static scenery the player
            passes moves through that distance. Each piece of scenery that passes through it is a crossing.
  detached  (notes) A model's still parts that touch nothing else of the same rigid body (within TOUCH metres): a
            dish that floats beside the mast it was meant to stand on.
  menu      (a report, not a check) How much of the game's menu panel scenery hides when the player dies
            against each obstacle. The panel's place and size are estimates: MENU_* below. A pack's see-through
            materials (glass, additive) hide none of it.
  ending    Seconds from the last thing that happens (a chart row, an event, a tween step, a colour cue) to
            the end of the level.
  replay    A desk model: a second run of the level that starts from the state the first run left its props
            in. A headset probe (docs/worlds.md, "Set pieces must survive a restart") saw props in their culling
            range put back at rest on every kind of restart, so this is not what happens to them; it is the shape
            the unexplained fates curtain fault would take if a prop already culled out at an in-level restart is
            not reset (a hypothesis, untested). `replay` MUST FIX: a part whose transform at the end of the run
            differs from its authored one, in view before its tween's first step comes round again; WARN: a tween
            still running when the level ends (in the headset no script carried into the next run).
  restart   A desk model of a mechanism the headset probe refuted: a restart part-way through with the first run's
            tweens STILL RUNNING on their old clock (no script carried over, and waits were exact, in the probe).
            At every RESTART_STEP seconds of the first run, each step of a script still to come lands on the
            second run RESTART_GAP seconds later than it would have; MUST FIX where such a stale step sets a part,
            in view, to anything other than what the clean run shows at that moment. WARN: a script (waits
            included) longer than SCRIPT_LIMIT seconds. Read its lines as prompts for a restart test.
  cover     (mod-kit builds only: their obstacles are invisible) Rays straight down the lane at a grid on each
            collider's near face, below COVER_TOP: the share that meets scenery within COVER_FRONT in front of the
            face or inside the collider, with the scene posed for the moment of contact and COVER_LEAD seconds
            before. Writes `bare` (not covered at contact), `late` (covered at contact, not 1 s before) and
            `oversize` (scenery more than OVERSIZE outside the collider on the side the player passes). A pane of a
            pack's see-through material counts as cover: the player sees it, and it marks the obstacle.

The exit status is 1 while any MUST FIX line remains. A level's code can allow a finding on purpose, with a
reason: `checks_allow` in its Level (gunkata/levels/__init__.py), or WORLD_ALLOW in gunkata/scenes.py for the
example levels. Allowed findings are printed as `allowed` with the reason.
"""
import argparse
from collections import defaultdict
from dataclasses import dataclass, field
from fnmatch import fnmatch
import json
import math
from pathlib import Path
import sys

import numpy as np

if __package__:
    from .preview_scene import DRAW_DEPTH, Scene, euler_rotation, matrix, tween_values, values
    from .target_pose import WORLD_SPEED
else:
    from preview_scene import DRAW_DEPTH, Scene, euler_rotation, matrix, tween_values, values
    from target_pose import WORLD_SPEED

MUST_FIX, WARN, NOTE, ALLOWED = "MUST FIX", "WARN", "note", "allowed"
CHECKS = ("depth", "rides", "detached", "menu", "ending", "cover", "replay", "restart")
COVER_FINDINGS = ("bare", "late", "oversize")    # the lines the `cover` check writes
ORDER = CHECKS + COVER_FINDINGS
EYE_Y = 1.65

# -- riding ------------------------------------------------------------------------------------------------
RIDE_MIN_SECONDS = 2.0          # a tween step this long or longer, at the player's pace, is a ride
RIDE_TOLERANCE = .5             # m/s: how far its velocity may differ from the player's (0, 0, 3) and still ride
RIDE_CONTACT = .05              # m: overlaps thinner than this are touching, not crossing (a hull on the road)
RIDE_SAMPLES = 5                # poses of the rider over its ride, merged

# -- detached parts ------------------------------------------------------------------------------------------
TOUCH = .03                     # m: parts nearer than this to the rest of their body touch it
VISIBLE_GAP = .10               # m: a gap this wide or wider is a part floating (the dish that floated stood 0.35 m
                                # off its beam); a narrower one is a note
GROUND = .05                    # m: a part whose foot is this low in the model's frame stands on the ground

# -- the game's menu ---------------------------------------------------------------------------------------------
# Not known yet (another job is finding out): where the menu appears and how big it is. These are estimates.
MENU_AHEAD = 3.0                # m ahead of the eye
MENU_WIDTH, MENU_HEIGHT = 2.0, 1.2      # m; centred on the eye's height
MENU_GRID = (9, 5)              # rays across and up the panel
COLLIDER_HALF_DEPTH = .375      # the game's obstacles are 0.75 m deep: the eye meets the near face

# -- the ending --------------------------------------------------------------------------------------------------
DEAD_AIR = 12.0                 # R190: median tail 7.008 s, 90th percentile 12.321 s; 2–8 s is normal.

# -- what stands over each obstacle ----------------------------------------------------------------------------------
# In a mod-kit build (obstacle set "Hidden") the game's pillars and bars are invisible: the scenery over them is all the
# player sees. Three levels shipped an obstacle with nothing over it at contact (a prop that had not arrived yet, or
# stood beside the collider). Rules of thumb, from the shells (gunkata/obstacle_shells.py) and the pirates level's own
# test (tests/test_level_pirates.py), not measured in a headset.
MODKIT_OBSTACLE_SET = "Hidden"
COVER_SHARE = .85               # this share of the rays at a collider's near face must meet scenery
COVER_TOP = 2.2                 # m: the part of a collider the player can hit (a pillar's top is out of reach)
COVER_FRONT = .15               # m in front of the near face a surface may stand and still count as over it
COVER_INSIDE = .75              # m behind the near face: a surface anywhere inside the collider counts
COVER_STEP = .15                # m between rays across the near face
COVER_INSET = .04               # m: the outermost rays this far inside the face's edges (a shell is exactly its size)
COVER_LEAD = (1.0, .5)          # seconds before contact also looked at; the first decides `late` (two beats at 120)
OVERSIZE = .12                  # m: scenery further than this outside the collider on the side the player passes
                                # (round limbs that circumscribe a square collider stay inside it)
OVERSIZE_HEAD = 1.8             # m: only below head height
OVERSIZE_FRONT = .45            # m in front of the near face looked at (worlds.md: within 0.8 m of the centre)
OVERSIZE_REACH = .6             # m beside a pillar looked at: further out is the room, not the prop


@dataclass
class Finding:
    check: str
    verdict: str
    at: float                   # seconds, or None
    subject: str                # what is at fault: a model, a node, a placement
    text: str
    other: str = ""             # the second object of a pair (rides)
    data: dict = field(default_factory=dict)


# ================================================================================================ the model trees
def local_matrix(node, overrides):
    properties = node.transform
    place = overrides.get(("T", node.name), properties[:3])
    scale = overrides.get(("S", node.name), properties[7:])
    local = matrix(place, properties[3:7], scale)
    if (angles := overrides.get(("R", node.name))) is not None:
        local[:3, :3] = euler_rotation(angles) * scale
    return local


def frames(node, parent, overrides, chain=()):
    """(node, world matrix, names of the node and its ancestors) for a node and everything under it."""
    world = parent @ local_matrix(node, overrides)
    chain = chain + (node.name,)
    yield node, world, chain
    for child in node.children:
        yield from frames(child, world, overrides, chain)


def node_triangles(node, world):
    meshes = [triangles for triangles, _ in node.meshes if len(triangles)]
    if not meshes:
        return np.zeros((0, 3, 3))
    triangles = np.concatenate(meshes)
    return triangles @ world[:3, :3].T + world[:3, 3]


def moved_nodes(root):
    """Names of the nodes of a model that a tween moves, turns or scales."""
    moved = set()
    for node, _, _ in frames(root, np.eye(4), {}):
        for _, script in node.signals:
            for op, name, *_ in parse_steps(script):
                if op in ("T", "R", "S"):
                    moved.add(name)
    return moved


def subtree(root, parent, overrides, name, moved=frozenset()):
    """Triangles of the node called `name` and the nodes under it that move with it (not those in `moved`, which a
    tween of their own moves: they are looked at on their own), posed by `overrides`."""
    found = []
    for node, world, chain in frames(root, parent, overrides):
        if name not in chain:
            continue
        below = chain[chain.index(name) + 1:]
        if any(item in moved for item in below):
            continue
        triangles = node_triangles(node, world)
        if len(triangles):
            found.append(triangles)
    return np.concatenate(found) if found else np.zeros((0, 3, 3))


def parse_steps(script):
    """[(op, node name, start, end, begins, seconds)] of one tween script; op W has no node or values."""
    fields = script.rstrip(";").split(";")
    out, clock, index = [], 0.0, 0
    while index < len(fields):
        step = fields[index]
        if step[:1] == "W":
            seconds = float(step[1:])
            out.append(("W", None, None, None, clock, seconds))
            clock += seconds
            index += 1
        elif index + 3 < len(fields):
            seconds = float(fields[index + 3])
            out.append((step[0], step[1:].split("/")[-1], values(fields[index + 1]), values(fields[index + 2]),
                        clock, seconds))
            clock += seconds
            index += 4
        else:
            break
    return out


def firings(times, gap=.05):
    """The distinct seconds an event is fired on: the exporter writes one firing per listener on consecutive samples."""
    out = []
    for at in sorted(times):
        if not out or at - out[-1][0] > gap:
            out.append([at, 1])
        else:
            out[-1][1] += 1
    return [(at, count) for at, count in out]


def present(windows, at):
    """Whether a placement with these culling windows exists while the player is at `at` seconds."""
    cell = math.floor(at * WORLD_SPEED / 16)
    return any(lo <= cell <= hi for lo, hi in windows)


def pose(scene, placement, at):
    """Overrides for a placement at a time, from every event that has fired."""
    return tween_values(placement[4], scene.events, at)


def static_items(scene):
    """[(name, triangles in the world, culling windows)] for everything that never moves: props and the ground."""
    items = []
    for name, center, transform, node, scripts, windows in scene.placements:
        if scripts:
            continue
        triangles = [node_triangles(item, world) for item, world, _ in frames(node, transform, {})]
        triangles = [item for item in triangles if len(item)]
        if triangles:
            items.append((name, np.concatenate(triangles), windows, center))
    for triangles, _, name in scene.world:
        items.append((name, triangles, [(-math.inf, math.inf)], None))
    return items


def window_z(windows, duration):
    """The stretch of the player's path (z, in metres) over which a placement exists."""
    end = duration * WORLD_SPEED
    lo = min(max(0.0, w[0] * 16.0) if w[0] != -math.inf else 0.0 for w in windows)
    hi = max(min(end, (w[1] + 1) * 16.0) if w[1] != math.inf else end for w in windows)
    return lo, max(lo, hi)


def pair_distance(points, triangles):
    """Distance from each point to the triangle beside it. points (n, 3), triangles (n, 3, 3) -> (n,)."""
    a, b, c = triangles[:, 0], triangles[:, 1], triangles[:, 2]
    ab, ac, p = b - a, c - a, points
    d1, d2 = (ab * (p - a)).sum(-1), (ac * (p - a)).sum(-1)
    d3, d4 = (ab * (p - b)).sum(-1), (ac * (p - b)).sum(-1)
    d5, d6 = (ab * (p - c)).sum(-1), (ac * (p - c)).sum(-1)
    va, vb, vc = d3 * d6 - d5 * d4, d5 * d2 - d1 * d6, d1 * d4 - d3 * d2
    denom = va + vb + vc
    ok = np.abs(denom) > 1e-12
    safe = np.where(ok, denom, 1)
    face = a + ab * (vb / safe)[:, None] + ac * (vc / safe)[:, None]
    squared = np.where(ok & (va >= 0) & (vb >= 0) & (vc >= 0), ((p - face) ** 2).sum(-1), np.inf)
    for start, end in ((a, b), (b, c), (c, a)):
        seg = end - start
        t = np.clip(((p - start) * seg).sum(-1) / np.maximum((seg * seg).sum(-1), 1e-12), 0, 1)
        squared = np.minimum(squared, ((p - (start + seg * t[:, None])) ** 2).sum(-1))
    return np.sqrt(squared)


def eye_distance(triangles, z_lo, z_hi):
    """Each triangle's least distance from the eye while the eye runs from z_lo to z_hi along the lane, upright in
    the middle of it. The eye is tried level with each corner and with the middle of the triangle."""
    best = np.full(len(triangles), np.inf)
    for z in (*np.moveaxis(triangles[..., 2], 1, 0), triangles[..., 2].mean(axis=1)):
        eye = np.stack([np.zeros_like(z), np.full_like(z, EYE_Y), np.clip(z, z_lo, z_hi)], axis=1)
        best = np.minimum(best, pair_distance(eye, triangles))
    return best


def area(triangles):
    if not len(triangles):
        return 0.0
    return float(np.linalg.norm(np.cross(triangles[:, 1] - triangles[:, 0], triangles[:, 2] - triangles[:, 0]), axis=1).sum() / 2)


# ================================================================================================ rides
@dataclass
class Ride:
    placement: tuple
    node: str
    start: float
    end: float
    signal: str
    fired: float


def rides(scene):
    """Every stretch on which a part keeps pace with the player, found from the tween data alone."""
    found = []
    for placement in scene.placements:
        name, _, transform, root, scripts, windows = placement
        if not scripts:
            continue
        parents = {}
        for node, world, chain in frames(root, transform, {}):
            for child in node.children:
                parents[child.name] = world
        parents.setdefault(root.name, transform)
        for signal, script in set(scripts):
            for fired, _ in firings(scene.events.get(signal, ())):
                for op, node, start, end, begins, seconds in parse_steps(script):
                    if op != "T" or seconds < RIDE_MIN_SECONDS or node not in parents:
                        continue
                    velocity = parents[node][:3, :3] @ (end - start) / seconds
                    if np.linalg.norm(velocity - (0, 0, WORLD_SPEED)) <= RIDE_TOLERANCE:
                        ride = Ride(placement, node, fired + begins, fired + begins + seconds, signal, fired)
                        same = [r for r in found if r.placement is placement and r.node == node
                                and abs(r.end - ride.start) < .1]
                        if same:
                            same[0].end = ride.end
                        else:
                            found.append(ride)
    return found


def rider_geometry(scene, ride):
    """The rider's triangles in its own frame (the world moved back with the player), merged over its ride."""
    name, _, transform, root, scripts, windows = ride.placement
    span = ride.end - ride.start
    shapes = []
    moved = moved_nodes(root)
    for fraction in np.linspace(.05, .95, RIDE_SAMPLES):
        at = ride.start + span * fraction
        triangles = subtree(root, transform, pose(scene, ride.placement, at), ride.node, moved)
        if len(triangles):
            # Parts scaled to nothing are not there.
            keep = np.linalg.norm(np.cross(triangles[:, 1] - triangles[:, 0], triangles[:, 2] - triangles[:, 0]), axis=1) > 1e-6
            shapes.append(triangles[keep] - (0, 0, WORLD_SPEED * at))
    return np.concatenate(shapes) if shapes else np.zeros((0, 3, 3))


def _overlap_2d(a, b, margin):
    """Whether pairs of triangles projected on the x-y plane overlap by more than `margin`. a, b: (n, 3, 2)."""
    axes = []
    for tri in (a, b):
        for i in range(3):
            edge = tri[:, (i + 1) % 3] - tri[:, i]
            axes.append(edge)
            axes.append(np.stack([-edge[:, 1], edge[:, 0]], axis=1))
    separated = np.zeros(len(a), dtype=bool)
    for axis in axes:
        length = np.linalg.norm(axis, axis=1)
        good = length > 1e-9
        unit = np.where(good[:, None], axis / np.where(good, length, 1)[:, None], 0)
        pa = np.einsum("nij,nj->ni", a, unit)
        pb = np.einsum("nij,nj->ni", b, unit)
        gap = np.minimum(pa.max(1), pb.max(1)) - np.maximum(pa.min(1), pb.min(1))
        separated |= good & (gap <= margin)
    return ~separated


def crossings(scene, ride, scenery, rider=None):
    """[(seconds, scenery index, x, y)] where static scenery passes through a rider during its ride."""
    rider = rider_geometry(scene, ride) if rider is None else rider
    if not len(rider):
        return []
    r_lo, r_hi = rider.min(axis=1), rider.max(axis=1)
    box_lo, box_hi = r_lo.min(0), r_hi.max(0)
    t0, t1 = ride.start, ride.end
    out = {}
    for index, (name, triangles, windows, _) in enumerate(scenery):
        s_lo, s_hi = triangles.min(axis=1), triangles.max(axis=1)
        # In the rider's frame the scenery slides back from z to z - 3 (t1 - t0) over the ride.
        z_lo, z_hi = s_lo[:, 2] - WORLD_SPEED * t1, s_hi[:, 2] - WORLD_SPEED * t0
        near = ((s_lo[:, 0] < box_hi[0] - RIDE_CONTACT) & (s_hi[:, 0] > box_lo[0] + RIDE_CONTACT)
                & (s_lo[:, 1] < box_hi[1] - RIDE_CONTACT) & (s_hi[:, 1] > box_lo[1] + RIDE_CONTACT)
                & (z_lo < box_hi[2]) & (z_hi > box_lo[2]))
        ids = np.flatnonzero(near)
        if not ids.size:
            continue
        for chunk in range(0, len(rider), max(1, 400000 // max(1, ids.size))):
            rs = slice(chunk, chunk + max(1, 400000 // max(1, ids.size)))
            a_lo, a_hi = r_lo[rs][:, None], r_hi[rs][:, None]
            b_lo, b_hi = s_lo[ids][None], s_hi[ids][None]
            pairs = ((a_lo[..., 0] < b_hi[..., 0] - RIDE_CONTACT) & (a_hi[..., 0] > b_lo[..., 0] + RIDE_CONTACT)
                     & (a_lo[..., 1] < b_hi[..., 1] - RIDE_CONTACT) & (a_hi[..., 1] > b_lo[..., 1] + RIDE_CONTACT)
                     & (a_lo[..., 2] < z_hi[ids][None]) & (a_hi[..., 2] > z_lo[ids][None]))
            ri, si = np.nonzero(pairs)
            if not ri.size:
                continue
            ri = ri + chunk
            sj = ids[si]
            hit = _overlap_2d(rider[ri][:, :, :2], triangles[sj][:, :, :2], RIDE_CONTACT)
            for r, s in zip(ri[hit], sj[hit]):
                # When the scenery is level with the rider: its z, less the rider's, at the player's speed.
                at = (float(triangles[s][:, 2].mean()) - float(rider[r][:, 2].mean())) / WORLD_SPEED
                if not t0 <= at <= t1 or not present(windows, at):
                    continue
                key = index
                if key not in out or at < out[key][0]:
                    middle = rider[r].mean(axis=0)
                    out[key] = (at, index, float(middle[0]), float(middle[1]))
    return sorted(out.values())


# ================================================================================================ detached parts
def _components(triangles):
    """Label each triangle with the connected piece of mesh it belongs to (pieces share vertex positions)."""
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components

    keys = np.round(triangles.reshape(-1, 3) / 1e-4).astype(np.int64)
    _, inverse = np.unique(keys, axis=0, return_inverse=True)
    inverse = inverse.reshape(-1, 3)
    count = int(inverse.max()) + 1
    rows = np.concatenate([inverse[:, 0], inverse[:, 1]])
    cols = np.concatenate([inverse[:, 1], inverse[:, 2]])
    graph = coo_matrix((np.ones(len(rows)), (rows, cols)), shape=(count, count))
    _, labels = connected_components(graph, directed=False)
    return labels[inverse[:, 0]]


def _point_triangle_distance(points, triangles):
    """Least distance from each point to any of the triangles. points (p, 3), triangles (t, 3, 3) -> (p,)."""
    best = np.full(len(points), np.inf)
    if not len(points) or not len(triangles):
        return best
    step = max(1, 300000 // len(triangles))
    a, b, c = triangles[:, 0], triangles[:, 1], triangles[:, 2]
    ab, ac = b - a, c - a
    for start in range(0, len(points), step):
        p = points[start:start + step][:, None, :]
        ap = p - a
        d1, d2 = (ab * ap).sum(-1), (ac * ap).sum(-1)
        bp = p - b
        d3, d4 = (ab * bp).sum(-1), (ac * bp).sum(-1)
        cp = p - c
        d5, d6 = (ab * cp).sum(-1), (ac * cp).sum(-1)
        va = d3 * d6 - d5 * d4
        vb = d5 * d2 - d1 * d6
        vc = d1 * d4 - d3 * d2
        denom = va + vb + vc
        safe = np.where(np.abs(denom) > 1e-12, denom, 1)
        v = vb / safe
        w = vc / safe
        face = a + ab * v[..., None] + ac * w[..., None]
        inside = (va >= 0) & (vb >= 0) & (vc >= 0) & (np.abs(denom) > 1e-12)
        squared = np.where(inside, ((p - face) ** 2).sum(-1), np.inf)
        # Outside the face the nearest point is on an edge or a corner.
        for start_, end_ in ((a, b), (b, c), (c, a)):
            seg = end_ - start_
            t = np.clip(((p - start_) * seg).sum(-1) / np.maximum((seg * seg).sum(-1), 1e-12), 0, 1)
            squared = np.minimum(squared, ((p - (start_ + seg * t[..., None])) ** 2).sum(-1))
        distance = np.sqrt(squared).min(axis=1)
        best[start:start + step] = np.minimum(best[start:start + step], distance)
    return best


def _segments_cross(segments, triangles):
    """Whether any of the segments (s, 2, 3) passes through any of the triangles (t, 3, 3)."""
    if not len(segments) or not len(triangles):
        return False
    step = max(1, 300000 // len(triangles))
    v0, e1, e2 = triangles[:, 0], triangles[:, 1] - triangles[:, 0], triangles[:, 2] - triangles[:, 0]
    for start in range(0, len(segments), step):
        s = segments[start:start + step]
        origin, direction = s[:, 0][:, None], (s[:, 1] - s[:, 0])[:, None]
        h = np.cross(direction, e2)
        det = (e1 * h).sum(-1)
        ok = np.abs(det) > 1e-12
        inv = np.where(ok, 1 / np.where(ok, det, 1), 0)
        tvec = origin - v0
        u = (tvec * h).sum(-1) * inv
        q = np.cross(tvec, e1)
        v = (direction * q).sum(-1) * inv
        t = (e2 * q).sum(-1) * inv
        if np.any(ok & (u >= 0) & (v >= 0) & (u + v <= 1) & (t >= 0) & (t <= 1)):
            return True
    return False


def _inside(point, triangles):
    """Whether a point is inside a closed mesh: a ray along +x crosses it an odd number of times."""
    ray = np.array([[point, point + (1e4, 1.234e-3, 2.345e-3)]])
    v0, e1, e2 = triangles[:, 0], triangles[:, 1] - triangles[:, 0], triangles[:, 2] - triangles[:, 0]
    direction = ray[0, 1] - ray[0, 0]
    h = np.cross(direction, e2)
    det = (e1 * h).sum(-1)
    ok = np.abs(det) > 1e-12
    inv = np.where(ok, 1 / np.where(ok, det, 1), 0)
    tvec = point - v0
    u = (tvec * h).sum(-1) * inv
    q = np.cross(tvec, e1)
    v = (direction * q).sum(-1) * inv
    t = (e2 * q).sum(-1) * inv
    return int(np.count_nonzero(ok & (u >= 0) & (v >= 0) & (u + v <= 1) & (t > 0))) % 2 == 1


def _samples(triangles):
    """Points on a mesh: its corners, the middles of its edges, its face centres."""
    corners = triangles.reshape(-1, 3)
    middles = ((triangles + np.roll(triangles, -1, axis=1)) / 2).reshape(-1, 3)
    return np.unique(np.round(np.concatenate([corners, middles, triangles.mean(axis=1)]), 5), axis=0)


def gap(a, b, tolerance=TOUCH):
    """About how far apart two meshes are: 0 when they touch, cross or one is inside the other."""
    a_lo, a_hi = a.reshape(-1, 3).min(0), a.reshape(-1, 3).max(0)
    b_lo, b_hi = b.reshape(-1, 3).min(0), b.reshape(-1, 3).max(0)
    box = float(np.linalg.norm(np.maximum(0, np.maximum(a_lo - b_hi, b_lo - a_hi))))
    if box > tolerance:
        return box
    # Only the parts of each near the other matter.
    near_a = a[np.all(a.max(1) >= b_lo - tolerance, axis=1) & np.all(a.min(1) <= b_hi + tolerance, axis=1)]
    near_b = b[np.all(b.max(1) >= a_lo - tolerance, axis=1) & np.all(b.min(1) <= a_hi + tolerance, axis=1)]
    if len(near_a) and len(near_b):
        edges = lambda tris: np.stack([tris, np.roll(tris, -1, axis=1)], axis=2).reshape(-1, 2, 3)
        if _segments_cross(edges(near_a), near_b) or _segments_cross(edges(near_b), near_a):
            return 0.0
    small, large = (a, b) if np.prod(a_hi - a_lo + 1e-3) <= np.prod(b_hi - b_lo + 1e-3) else (b, a)
    s_lo, s_hi = small.reshape(-1, 3).min(0), small.reshape(-1, 3).max(0)
    l_lo, l_hi = large.reshape(-1, 3).min(0), large.reshape(-1, 3).max(0)
    if np.all(s_lo >= l_lo) and np.all(s_hi <= l_hi) and _inside(small.reshape(-1, 3).mean(0), large):
        return 0.0
    candidates = (near_a if len(near_a) else a, near_b if len(near_b) else b)
    best = min(float(_point_triangle_distance(_samples(candidates[0]), candidates[1]).min()),
               float(_point_triangle_distance(_samples(candidates[1]), candidates[0]).min()))
    return max(box, best)


def rigid_groups(root):
    """{group name: triangles in the model's frame} for the parts of a model that never move apart: a node and the
    nodes under it that no tween moves. A moved node starts a group of its own, so does the root."""
    moved = moved_nodes(root)
    groups, animated = defaultdict(list), set()

    def walk(node, parent, group, moving):
        world = parent @ local_matrix(node, {})
        if node.name in moved:
            group, moving = node.name, True
        if moving:
            animated.add(group)
        triangles = node_triangles(node, world)
        if len(triangles):
            groups[group].append(triangles)
        for child in node.children:
            walk(child, world, group, moving)

    walk(root, np.eye(4), root.name, root.name in moved)
    return {name: np.concatenate(parts) for name, parts in groups.items()}, animated


def detached_parts(triangles, tolerance=TOUCH):
    """[(gap in metres, centre, triangle count, lowest y)] for each part of a rigid body that touches nothing of the rest."""
    keep = np.linalg.norm(np.cross(triangles[:, 1] - triangles[:, 0], triangles[:, 2] - triangles[:, 0]), axis=1) > 1e-10
    triangles = triangles[keep]
    if len(triangles) < 2:
        return []
    labels = _components(triangles)
    pieces = [triangles[labels == label] for label in np.unique(labels)]
    if len(pieces) < 2:
        return []
    lows = np.array([piece.reshape(-1, 3).min(0) for piece in pieces])
    highs = np.array([piece.reshape(-1, 3).max(0) for piece in pieces])
    parent = list(range(len(pieces)))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    # Pairs whose boxes come within the tolerance, then a closer look.
    box_gap = np.linalg.norm(np.maximum(0, np.maximum(lows[:, None] - highs[None], lows[None] - highs[:, None])), axis=2)
    for i, j in zip(*np.nonzero(np.triu(box_gap <= tolerance, 1))):
        if find(i) != find(j) and gap(pieces[i], pieces[j], tolerance) <= tolerance:
            parent[find(i)] = find(j)
    groups = defaultdict(list)
    for index in range(len(pieces)):
        groups[find(index)].append(index)
    if len(groups) < 2:
        return []
    sizes = {root: sum(area(pieces[i]) for i in members) for root, members in groups.items()}
    main = max(sizes, key=sizes.get)
    out = []
    for root, members in groups.items():
        if root == main:
            continue
        mine = np.concatenate([pieces[i] for i in members])
        others = [i for i in range(len(pieces)) if find(i) != root]
        # The nearest few pieces of the rest of the body, by box.
        nearest = sorted(others, key=lambda i: min(box_gap[m, i] for m in members))[:6]
        distance = min(gap(mine, pieces[i], tolerance) for i in nearest)
        out.append((distance, mine.reshape(-1, 3).mean(0), len(mine), float(mine[..., 1].min())))
    return sorted(out, key=lambda item: -item[0])


# ================================================================================================ cover
def obstacle_label(obstacle):
    """How a line names an obstacle's place: a pillar's placement or x; a bar spans the lane."""
    if obstacle["type"] != "Sidestep":
        return ""
    if "placement" in obstacle:
        return obstacle["placement"]
    return f"x {float(obstacle['localOffset'].split(',')[0]):+.2f}"


def face_rays(boxes, top=COVER_TOP, step=COVER_STEP, inset=COVER_INSET):
    """(n, 2): x and y of the rays at the near faces of a collider's boxes, below `top`, `inset` inside their edges."""
    rects = [(lo[0] + inset, hi[0] - inset, lo[1] + inset, min(hi[1], top) - inset) for lo, hi in boxes]
    rects = [r for r in rects if r[1] > r[0] and r[3] > r[2]]
    x0, x1 = min(r[0] for r in rects), max(r[1] for r in rects)
    y0, y1 = min(r[2] for r in rects), max(r[3] for r in rects)
    xs = np.linspace(x0, x1, max(2, math.ceil((x1 - x0) / step) + 1))
    ys = np.linspace(y0, y1, max(2, math.ceil((y1 - y0) / step) + 1))
    grid = np.stack(np.meshgrid(xs, ys), axis=-1).reshape(-1, 2)
    keep = np.zeros(len(grid), dtype=bool)
    for a, b, c, d in rects:
        keep |= (grid[:, 0] >= a - 1e-9) & (grid[:, 0] <= b + 1e-9) & (grid[:, 1] >= c - 1e-9) & (grid[:, 1] <= d + 1e-9)
    return grid[keep]


def ray_hits(rays, z0, z1, triangles):
    """For rays along +z through the points (x, y) of `rays`: the index of the nearest triangle each meets between z0
    and z1, or -1."""
    out = np.full(len(rays), -1)
    if not len(triangles) or not len(rays):
        return out
    best = np.full(len(rays), np.inf)
    step = max(1, 400000 // len(rays))
    for start in range(0, len(triangles), step):
        tri = triangles[start:start + step]
        a, e1, e2 = tri[:, 0], tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0]
        den = e1[:, 0] * e2[:, 1] - e1[:, 1] * e2[:, 0]
        ok = np.abs(den) > 1e-12                    # a face edge-on to the rays is not met
        safe = np.where(ok, den, 1)
        px, py = rays[:, None, 0] - a[None, :, 0], rays[:, None, 1] - a[None, :, 1]
        u = (px * e2[None, :, 1] - py * e2[None, :, 0]) / safe
        v = (e1[None, :, 0] * py - e1[None, :, 1] * px) / safe
        z = a[None, :, 2] + u * e1[None, :, 2] + v * e2[None, :, 2]
        met = ok[None] & (u >= -1e-9) & (v >= -1e-9) & (u + v <= 1 + 1e-9) & (z >= z0) & (z <= z1)
        z = np.where(met, z, np.inf)
        nearest, where = z.min(axis=1), z.argmin(axis=1)
        better = nearest < best
        best[better], out[better] = nearest[better], where[better] + start
    return out


# ================================================================================================ replay
# A level is played again without the game being relaunched (restart after a death, or after the end). In the headset
# (round 3, 2026-12-01) the fates laser panes and curtains were sometimes wrong after an in-level restart and right after
# a reload. That was first read as the game not putting props back, and the second run is simulated from the state the
# first left every prop in: a tween's part keeps its last values until its step comes. A later headset probe refuted
# that for props in their culling range (all were put back on every kind of restart); a prop already culled out at an
# in-level restart was not tested, and this is the fault such a prop would show if it is not reset (docs/worlds.md,
# "Set pieces must survive a restart").
REPLAY_TOLERANCE = .01          # position (m), scale or rotation-matrix entries closer than this are the same
REPLAY_SAMPLE = .5              # seconds between the moments of the second run looked at
REPLAY_RUNNING = .05            # seconds a tween may run past the end of the level before it is reported


def _tweened_nodes(root):
    return {node.name: node for node, _, _ in frames(root, np.eye(4), {})}


def _replay_differs(op, rest_node, value):
    """Whether a tween's value for one property differs from the node's authored (rest) transform."""
    properties = rest_node.transform
    if op == "T":
        return bool(np.abs(np.asarray(value) - properties[:3]).max() > REPLAY_TOLERANCE)
    if op == "S":
        return bool(np.abs(np.asarray(value) - properties[7:]).max() > REPLAY_TOLERANCE)
    rest = matrix((0, 0, 0), properties[3:7], (1, 1, 1))[:3, :3]
    return bool(np.abs(euler_rotation(value) - rest).max() > REPLAY_TOLERANCE)


def replay_plan(scene, placement, end):
    """For one placed prop: [(op, node, rest value, value the first run leaves, first moment the second run sets it)]
    for every property a tween drives whose value at the end of the first run differs from its authored one, and
    [(signal, node, fired, finishes)] for every tween still running at `end`."""
    _, _, _, root, scripts, _ = placement
    nodes = _tweened_nodes(root)
    left = tween_values(scripts, scene.events, end)
    first, running = {}, []
    for signal, script in set(scripts):
        steps = parse_steps(script)
        if not steps:
            continue
        finishes = steps[-1][4] + steps[-1][5]
        for fired, _ in firings(scene.events.get(signal, ())):
            if fired > end:
                continue
            for op, name, _, _, begins, _ in steps:
                if op != "W":
                    key = (op, name)
                    first[key] = min(first.get(key, math.inf), fired + begins)
            if fired + finishes > end + REPLAY_RUNNING:
                node = next((step[1] for step in steps if step[0] != "W"), "?")
                running.append((signal, node, fired, fired + finishes))
    differs = []
    for (op, name), value in left.items():
        node = nodes.get(name)
        if node is None or (op, name) not in first:
            continue
        if _replay_differs(op, node, value):
            rest = {"T": node.transform[:3], "S": node.transform[7:]}.get(op)
            differs.append((op, name, rest, np.asarray(value), first[(op, name)]))
    return differs, running


def _hidden(value):
    """Whether a scale collapses a part to nothing (flat along any axis)."""
    return value is not None and float(np.min(np.abs(value))) < .05


def _fmt3(value):
    return "(" + ", ".join(f"{v:.3g}" for v in value) + ")"


# ================================================================================================ restart
# The headset recording of round 3 (2026-12-01, Duel of the Fates) was first read as waits landing at the wrong time
# after a restart, and this simulates the worst that fits: the first run's scripts keep running on their own clock
# through the restart. A later headset probe refuted it for props in their culling range: no script carried over a
# restart, and waits of 0.5-4 s landed within about 0.1 s on every kind of run (docs/worlds.md, "Set pieces must
# survive a restart"). The check is kept as a prompt for a restart test, not as a model of the game.
RESTART_STEP = 1.0              # s between the moments of the first run a restart is tried at
RESTART_GAP = 1.0               # s from the restart to the second run's song time 0 (the recording shows 1.5-4 s)
RESTART_SAMPLES = 4             # moments looked at in each stretch a stale step writes
SCRIPT_LIMIT = 2.5              # s: a script longer than this (waits included) is a WARN


def script_seconds(script):
    """Total length of a serialized tween script, waits included."""
    return sum(step[5] for step in parse_steps(script))


def stale_writes(steps, fired, restart, gap=RESTART_GAP):
    """For one firing of a script at `fired` in a run restarted at `restart`: [(op, node, t0, t1, value at t)] for every
    step that, still running on the old clock, writes during the second run's seconds t0..t1 (>= 0)."""
    if fired > restart:
        return []
    progress = restart - fired + gap            # where the old script is when the second run's song time is 0
    out = []
    for op, name, start, end, begins, seconds in steps:
        if op == "W":
            continue
        t0, t1 = begins - progress, begins + seconds - progress
        if t1 < 0:
            continue
        span = max(seconds, 1e-9)
        value = (lambda t, start=start, end=end, begins=begins, span=span:
                 start + min(1.0, max(0.0, (t + progress - begins) / span)) * (end - start))
        out.append((op, name, max(0.0, t0), t1, value))
    return out


# ================================================================================================ the checks
class WorldCheck:
    def __init__(self, package, *, difficulty=None, allow=(), animated_detached=False):
        self.package = Path(package)
        self.scene = Scene(self.package, difficulty=difficulty)
        self.allow = tuple(allow)
        self.animated_detached = animated_detached
        self.findings = []
        self._static = None

    @property
    def static(self):
        if self._static is None:
            self._static = static_items(self.scene)
        return self._static

    def add(self, check, verdict, at, subject, text, other="", **data):
        if verdict in (MUST_FIX, WARN):
            for rule, pattern, reason in self.allow:
                if (rule == check or (rule == "cover" and check in COVER_FINDINGS)) and (fnmatch(subject, pattern) or (other and fnmatch(other, pattern))):
                    verdict, text = ALLOWED, f"{text} (allowed: {reason})"
                    break
        self.findings.append(Finding(check, verdict, at, subject, text, other, data))

    # -------------------------------------------------------------------------------- depth
    def depth(self):
        scene = self.scene
        limit = DRAW_DEPTH
        riding = rides(scene)
        for ride in riding:
            triangles = rider_geometry(scene, ride)
            if not len(triangles):
                continue
            far = np.linalg.norm(triangles - (0, EYE_Y, 0), axis=2).max(axis=1)
            beyond = far > limit
            if beyond.any():
                self.add("depth", MUST_FIX, ride.start, f"{ride.placement[0]}/{ride.node}",
                         f"rides with the player {ride.start:.1f}-{ride.end:.1f}s and reaches {far.max():.1f} m from the eye: "
                         f"{beyond.mean() * 100:.0f}% of its triangles reach past the draw depth ({limit:g} m) and are cut "
                         f"where the player looks at them. Bring it inside about {limit - 15:g} m")
        ridden = {(id(r.placement), r.node) for r in riding}
        # Moving parts: each node a tween moves, over the time it is on stage.
        for placement in scene.placements:
            name, _, transform, root, scripts, windows = placement
            if not scripts:
                continue
            moved = moved_nodes(root)
            for node_name, spans in self._on_stage(placement):
                if (id(placement), node_name) in ridden:
                    continue
                nearest, samples, beyond = math.inf, 0, 0
                for start, end in spans:
                    for at in np.arange(start, end + 1e-6, .25):
                        if not present(windows, at):
                            continue
                        triangles = subtree(root, transform, pose(scene, placement, at), node_name, moved)
                        if not len(triangles) or np.ptp(triangles.reshape(-1, 3), axis=0).max() < .02:
                            continue
                        distance = float(np.linalg.norm(triangles.reshape(-1, 3) - (0, EYE_Y, WORLD_SPEED * at), axis=1).min())
                        nearest = min(nearest, distance)
                        samples += 1
                        beyond += distance > limit
                if samples and nearest > limit:
                    # A note: the limit is an estimate and such a part is deep in the fog anyway.
                    self.add("depth", NOTE, spans[0][0], f"{name}/{node_name}",
                             f"moves {spans[0][0]:.1f}-{spans[-1][1]:.1f}s but is never nearer than {nearest:.1f} m: "
                             f"nothing of it is drawn (the draw depth is {limit:g} m)")
        # Still props: each must come inside the draw depth while it exists.
        duration = scene.duration
        end = duration * WORLD_SPEED
        ground = []
        for name, triangles, windows, center in self.static:
            if triangles[..., 2].min() > end + 1:
                continue                            # wholly past the end of the run: nobody gets there
            z_lo, z_hi = window_z(windows, duration)
            distance = eye_distance(triangles, z_lo, z_hi)           # each triangle's least distance from the eye
            never = distance > limit                                  # no point of the triangle is ever drawn
            where = f" at z {center[2]:.0f}" if center is not None else ""
            if never.all() and name.startswith("World "):
                # The ground of a .pw_geo is often dropped away or runs on past the run on purpose: one note for all.
                ground.append((name, float(distance.min())))
            elif never.all():
                self.add("depth", NOTE, z_lo / WORLD_SPEED, name,
                         f"stands{where} and is never nearer than {distance.min():.1f} m to the eye while it exists "
                         f"(z {z_lo:.0f}-{z_hi:.0f} m of the path): it is never drawn")
            elif never.any():
                share = area(triangles[never]) / max(area(triangles), 1e-9)
                if share >= .1:
                    self.add("depth", NOTE, z_lo / WORLD_SPEED, name,
                             f"stands{where}: {share * 100:.0f}% of its surface is never within {limit:g} m of the eye "
                             f"(up to {distance.max():.1f} m): that part is never drawn")
        if ground:
            self.add("depth", NOTE, None, "the ground (.pw_geo)",
                     f"{len(ground)} of its pieces are never within {limit:g} m of the eye ({ground[0][0]}, "
                     f"{min(d for _, d in ground):.1f} m at the nearest): they are never drawn")

    def _on_stage(self, placement):
        """[(node name, [(start, end)])]: when each moved node is meant to be seen. A jump of 0.05 s or less at the
        start brings a part on and one at the end sends it away; waits before the first move do not count."""
        out = defaultdict(list)
        for signal, script in set(placement[4]):
            steps = parse_steps(script)
            moving = [step for step in steps if step[0] != "W"]
            if not moving:
                continue
            node = moving[0][1]
            first, last = moving[0], moving[-1]
            begins = first[4] + (first[5] if first[5] <= .05 else 0)
            ends = last[4] if (last[5] <= .05 and len(moving) > 1) else last[4] + last[5]
            for fired, _ in firings(self.scene.events.get(signal, ())):
                if ends > begins:
                    out[node].append((fired + begins, fired + ends))
        return [(node, sorted(spans)) for node, spans in out.items()]

    # -------------------------------------------------------------------------------- rides
    def rides(self):
        riding = rides(self.scene)
        for ride in riding:
            rider = rider_geometry(self.scene, ride)
            found = crossings(self.scene, ride, self.static, rider)
            subject = f"{ride.placement[0]}/{ride.node}"
            if not found:
                self.add("rides", NOTE, ride.start, subject,
                         f"rides with the player {ride.start:.1f}-{ride.end:.1f}s; no scenery passes through it")
                continue
            for at, index, x, y in found:
                other = self.static[index][0]
                self.add("rides", WARN, at, subject,
                         f"rides with the player ({ride.start:.1f}-{ride.end:.1f}s) and {other} passes through it "
                         f"at x {x:+.1f} m, {y:.1f} m up", other=other)

    # -------------------------------------------------------------------------------- detached
    def detached(self):
        for key, root in self.scene.models.items():
            groups, animated = rigid_groups(root)
            for group, triangles in groups.items():
                if group in animated and not self.animated_detached:
                    continue
                for distance, centre, count, low in detached_parts(triangles):
                    kind = "moving" if group in animated else "still"
                    if kind == "still" and group == root.name and low <= GROUND:
                        continue                    # it stands on the ground beside the rest: a separate thing
                    # Notes only: a part may be held by another model (a wall over a gate) or float on purpose
                    # (a capstone). A still part VISIBLE_GAP or more off is called floating.
                    serious = kind == "still" and distance >= VISIBLE_GAP
                    self.add("detached", NOTE, None, f"{key}/{group}",
                             ("FLOATING " if serious else "") + f"a {kind} part of {count} triangles at ({centre[0]:.2f}, {centre[1]:.2f}, {centre[2]:.2f}) "
                             f"in the model touches nothing else of it: {distance:.2f} m from the nearest part",
                             gap=round(distance, 3))

    # -------------------------------------------------------------------------------- menu
    def menu(self):
        if __package__:
            from .check_sightlines import GeometryIndex
        else:
            from check_sightlines import GeometryIndex
        geometry = GeometryIndex(self.scene)
        columns, rows = MENU_GRID
        report = []
        for row in self.scene.beat_data:
            cue = float(row["time"])
            for obstacle in (*row.get("obstacles", ()), *row.get("dynamicObstacles", ())):
                centre = cue * WORLD_SPEED + .5
                z = centre - COLLIDER_HALF_DEPTH            # the eye meets the obstacle's near face
                at = z / WORLD_SPEED
                # Into a pillar the head runs where the pillar is; under a bar it is upright in the middle.
                x = 0.0
                if obstacle["type"] == "Sidestep":
                    x = (Scene.PILLAR_X[obstacle["placement"]] if "placement" in obstacle
                         else float(obstacle["localOffset"].split(",")[0]))
                eye = np.array([x, EYE_Y, z])
                hidden = beyond = 0
                blockers = defaultdict(int)
                for i in range(columns):
                    for j in range(rows):
                        point = eye + ((i / (columns - 1) - .5) * MENU_WIDTH, (j / (rows - 1) - .5) * MENU_HEIGHT, MENU_AHEAD)
                        hit = geometry.between(eye, point, at, z)
                        if not hit:
                            continue
                        hidden += 1
                        blockers[hit["object"]] += 1
                        # And besides the obstacle's own shell (anything named Shell within 2 m of its centre)?
                        start, direction = eye, (point - eye) / np.linalg.norm(point - eye)
                        for _ in range(8):
                            if not (hit and hit["object"].startswith("Shell") and abs(hit["point"][2] - centre) <= 2.0):
                                break
                            start = np.asarray(hit["point"]) + direction * .01
                            hit = geometry.between(start, point, at, z)
                        beyond += bool(hit)
                share, other = hidden / (columns * rows), beyond / (columns * rows)
                report.append((share, other))
                if share:
                    who = ", ".join(f"{name} ({count})" for name, count in sorted(blockers.items(), key=lambda item: -item[1])[:3])
                    self.add("menu", NOTE, cue, f"{obstacle['type']}" + (f" {obstacle.get('placement', '')}".rstrip()),
                             f"dying here, {share * 100:.0f}% of the menu panel is behind scenery ({who}); "
                             f"{other * 100:.0f}% is behind something besides the obstacle's own shell", hidden=share, beyond=other)
        self.menu_shares = report

    # -------------------------------------------------------------------------------- ending
    def ending(self):
        scene = self.scene
        end = float(scene.level["songLength"])
        last = []
        rows = [float(row["time"]) for row in scene.beat_data if row.get("targets") or row.get("obstacles")
                or row.get("dynamicObstacles")]
        if rows:
            last.append((max(rows), "the last chart row"))
        events = [(at, name) for name, times in scene.events.items() for at in times]
        if events:
            at, name = max(events)
            last.append((at, f"the event {name}"))
        steps = []
        # A part that rides with the player (the sky) is scenery that keeps pace, not something happening.
        riders = {(id(ride.placement), ride.node) for ride in rides(scene)}
        for placement in scene.placements:
            for signal, script in set(placement[4]):
                for fired, _ in firings(scene.events.get(signal, ())):
                    for op, node, start, stop, begins, seconds in parse_steps(script):
                        if (id(placement), node) in riders:
                            continue
                        if op != "W" and not np.allclose(start, stop):
                            steps.append((fired + begins, f"a tween of {placement[0]}/{node}"))
        if steps:
            last.append(max(steps))
        # A colour cue counts from its start: the last one's fade often runs to the end of the level.
        # A cue that starts in the last half second is the lighting's own end, not an event.
        cues = [(float(colour.get("secondsStart", 0)), "the last colour change")
                for colour in scene.colors if float(colour.get("secondsStart", 0)) < end - .5]
        if cues:
            last.append(max(cues))
        if not last:
            return
        at, what = max(last)
        air = end - at
        listing = "; ".join(f"{label} {seconds:.2f}s" for seconds, label in sorted(last))
        if air > DEAD_AIR:
            self.add("ending", WARN, at, "the ending",
                     f"{air:.1f} s pass between {what} ({at:.2f}s) and the end of the level ({end:.2f}s) with nothing "
                     f"happening. Set `ends` on the Level about 2 s after it (docs/worlds.md, \"Ending the level\"). [{listing}]",
                     dead_air=round(air, 2))
        else:
            self.add("ending", NOTE, at, "the ending",
                     f"the level ends {air:.1f} s after {what} ({at:.2f}s). [{listing}]", dead_air=round(air, 2))

    # -------------------------------------------------------------------------------- cover
    def _scenery(self, at, lo, hi):
        """(triangles, the name of each) of everything there at `at` seconds, posed for that time, inside the box lo-hi."""
        if not hasattr(self, "_static_bounds"):
            self._static_bounds = [(name, triangles, windows, triangles.reshape(-1, 3).min(0), triangles.reshape(-1, 3).max(0))
                                   for name, triangles, windows, _ in self.static]
            self._rest = {}
        found, names = [], []

        def take(name, triangles):
            keep = np.all(triangles.max(axis=1) >= lo, axis=1) & np.all(triangles.min(axis=1) <= hi, axis=1)
            if keep.any():
                found.append(triangles[keep])
                names.extend([name] * int(keep.sum()))

        for name, triangles, windows, t_lo, t_hi in self._static_bounds:
            if np.all(t_hi >= lo) and np.all(t_lo <= hi) and present(windows, at):
                take(name, triangles)
        for index, placement in enumerate(self.scene.placements):
            name, _, transform, root, scripts, windows = placement
            if not scripts or not present(windows, at):
                continue
            overrides = pose(self.scene, placement, at)
            if not overrides and index in self._rest:
                triangles = self._rest[index]
            else:
                parts = [node_triangles(node, world) for node, world, _ in frames(root, transform, overrides)]
                parts = [part for part in parts if len(part)]
                triangles = np.concatenate(parts) if parts else np.zeros((0, 3, 3))
                if not overrides:
                    self._rest[index] = triangles
            if len(triangles):
                take(name, triangles)
        if not found:
            return np.zeros((0, 3, 3)), np.array([], dtype=object)
        return np.concatenate(found), np.array(names, dtype=object)

    def cover(self):
        scene = self.scene
        obstacle_set = scene.level.get("obstacleSet")
        if obstacle_set != MODKIT_OBSTACLE_SET:
            self.add("cover", NOTE, None, "the obstacles",
                     f"not checked: a stock-game build (obstacle set {obstacle_set or 'default'!r}), where the game draws "
                     f"its own obstacles")
            return
        entries = []
        for row in scene.beat_data:
            cue = float(row["time"])
            z = cue * WORLD_SPEED + .5
            for obstacle in (*row.get("obstacles", ()), *row.get("dynamicObstacles", ())):
                entries.append((cue, z, obstacle, Scene.collider_boxes(obstacle, z)))
        late = bare = 0
        for cue, z, obstacle, boxes in entries:
            subject = f"{obstacle['type']} {obstacle_label(obstacle)}".replace("  ", " ").strip() + f" at {cue:.2f}s"
            rays = face_rays(boxes)
            near = z - COLLIDER_HALF_DEPTH
            z0, z1 = near - COVER_FRONT, near + COVER_INSIDE
            lo = np.array([rays[:, 0].min() - .01, rays[:, 1].min() - .01, z0])
            hi = np.array([rays[:, 0].max() + .01, rays[:, 1].max() + .01, z1])
            shares, over = {}, defaultdict(int)
            for lead in (0.0, *COVER_LEAD):
                triangles, names = self._scenery(cue - lead, lo, hi)
                hit = ray_hits(rays, z0, z1, triangles)
                shares[lead] = float((hit >= 0).mean())
                if lead == 0.0:
                    for name in names[hit[hit >= 0]]:
                        over[name] += 1
            who = ", ".join(f"{name} ({count * 100 / len(rays):.0f}%)"
                            for name, count in sorted(over.items(), key=lambda item: -item[1])[:3])
            top = max(over, key=over.get) if over else ""
            before = ", ".join(f"{shares[lead] * 100:.0f}% {lead:g} s before" for lead in COVER_LEAD)
            if shares[0.0] < COVER_SHARE:
                bare += 1
                self.add("bare", MUST_FIX, cue, subject,
                         f"{shares[0.0] * 100:.0f}% of its near face below {COVER_TOP:g} m has scenery over it at contact "
                         f"({before}); " + (f"over it: {who}" if who else "nothing stands over it") +
                         ". The collider is invisible in a mod-kit build: put the prop over it", other=top,
                         covered=round(shares[0.0], 3))
            elif shares[COVER_LEAD[0]] < COVER_SHARE:
                late += 1
                self.add("late", WARN, cue, subject,
                         f"covered {shares[0.0] * 100:.0f}% at contact but {before}: the player cannot see it coming. "
                         f"Over it at contact: {who}. Have the prop over it two beats before", other=top,
                         covered=round(shares[0.0], 3), before=round(shares[COVER_LEAD[0]], 3))
            self._oversize(cue, z, obstacle, boxes, entries, subject)
        self.add("cover", NOTE, None, "the obstacles",
                 f"{len(entries)} obstacles: {len(entries) - bare - late} covered at contact and {COVER_LEAD[0]:g} s "
                 f"before, {late} covered late, {bare} bare")

    def _oversize(self, cue, z, obstacle, boxes, entries, subject):
        """A note when scenery stands more than OVERSIZE outside the collider on the side the player passes."""
        near, far = z - COLLIDER_HALF_DEPTH, z + COLLIDER_HALF_DEPTH
        regions = []                    # (lo, hi, how far a point is outside the collider)
        if obstacle["type"] == "Sidestep":
            (x0, _, _), (x1, _, _) = boxes[0]
            centre = (x0 + x1) / 2
            if centre <= 1e-6:          # the player passes on the right
                regions.append(((x1 + OVERSIZE, .05, near - OVERSIZE_FRONT), (x1 + OVERSIZE_REACH, OVERSIZE_HEAD, far),
                                lambda p, x1=x1: p[:, 0] - x1))
            if centre >= -1e-6:
                regions.append(((x0 - OVERSIZE_REACH, .05, near - OVERSIZE_FRONT), (x0 - OVERSIZE, OVERSIZE_HEAD, far),
                                lambda p, x0=x0: x0 - p[:, 0]))
        else:
            low = boxes[0][0][1]
            inner = min(b[1][0] for b in boxes if b[0][0] > 0)          # the right post's inner face
            regions.append(((-inner + OVERSIZE, .05, near - OVERSIZE_FRONT),
                            (inner - OVERSIZE, min(low - OVERSIZE, OVERSIZE_HEAD), far),
                            lambda p, inner=inner, low=low: np.minimum(np.minimum(p[:, 0] + inner, inner - p[:, 0]),
                                                                       low - p[:, 1])))
        others = [box for c, zz, o, bs in entries if abs(zz - z) < 3.0 for box in bs]
        worst = {}
        for lo, hi, outside in regions:
            lo, hi = np.array(lo, float), np.array(hi, float)
            if np.any(hi <= lo):
                continue
            triangles, names = self._scenery(cue, lo, hi)
            if not len(triangles):
                continue
            middles = (triangles + np.roll(triangles, -1, axis=1)) / 2
            points = np.concatenate([triangles, middles, triangles.mean(axis=1, keepdims=True)], axis=1)   # (t, 7, 3)
            owner = np.repeat(names, 7)
            points = points.reshape(-1, 3)
            inside = np.all(points >= lo, axis=1) & np.all(points <= hi, axis=1)
            for b_lo, b_hi in others:           # a neighbouring obstacle's own prop is not this one's
                inside &= ~(np.all(points >= np.array(b_lo) - OVERSIZE, axis=1) & np.all(points <= np.array(b_hi) + OVERSIZE, axis=1))
            if not inside.any():
                continue
            amounts = outside(points[inside])
            for name, amount in zip(owner[inside], amounts):
                worst[name] = max(worst.get(name, 0.0), float(amount))
        if worst:
            listing = ", ".join(f"{name} ({amount * 100:.0f} cm)" for name, amount in sorted(worst.items(), key=lambda i: -i[1])[:3])
            self.add("oversize", NOTE, cue, subject,
                     f"scenery stands up to {max(worst.values()) * 100:.0f} cm outside the collider below {OVERSIZE_HEAD:g} m "
                     f"where the player passes: {listing}. The player dodges further than the collider asks",
                     other=max(worst, key=worst.get), outside=round(max(worst.values()), 3))

    # -------------------------------------------------------------------------------- replay
    def replay(self):
        """A second run starting from the state the first left: every part whose look differs, at any moment it is
        on stage, from the first run's (MUST FIX), and every tween still running when the level ends (WARN)."""
        scene = self.scene
        end = float(scene.level["songLength"])
        for placement in scene.placements:
            name, _, transform, root, scripts, windows = placement
            if not scripts:
                continue
            differs, running = replay_plan(scene, placement, end)
            moved = moved_nodes(root)
            found = []
            for op, node, rest, left, until in differs:
                # The moments before the second run's first step on it, while the prop exists, where either look is
                # drawn (some triangle within the draw depth of the eye) and the two looks differ.
                seen = []
                for at in np.arange(0.0, max(0.0, until), REPLAY_SAMPLE):
                    if not present(windows, at):
                        continue
                    eye = (0, EYE_Y, WORLD_SPEED * at)
                    looks = [subtree(root, transform, overrides, node, moved) for overrides in ({}, {(op, node): left})]
                    near = [len(t) and np.ptp(t.reshape(-1, 3), axis=0).max() > .02 and
                            float(np.linalg.norm(t.reshape(-1, 3) - eye, axis=1).min()) < DRAW_DEPTH for t in looks]
                    if any(near):
                        seen.append(at)
                if op == "R":
                    change = f"turned {_fmt3(left)} (Euler) instead of its authored rotation"
                else:
                    change = f"{'at' if op == 'T' else 'scale'} {_fmt3(left)} instead of its authored {_fmt3(rest)}"
                if op == "S" and _hidden(left) != _hidden(rest):
                    change += (" (hidden on a replay where the first run shows it)" if _hidden(left)
                               else " (shown on a replay where the first run hides it)")
                found.append((seen, node, change, until))
            shown = [item for item in found if item[0]]
            if shown:
                seen, node, change, until = min(shown, key=lambda item: item[0][0])
                others = sorted({item[1] for item in shown} - {node})
                more = f" (and {len(others)} more of its parts: {', '.join(others[:4])}{'...' if len(others) > 4 else ''})" if others else ""
                self.add("replay", MUST_FIX, seen[0], f"{name}/{node}",
                         f"ends the run {change}{more}; on a replay it stands so from the start until its tween's first "
                         f"step at {until:.2f}s, in view {seen[0]:.1f}-{seen[-1] + REPLAY_SAMPLE:.1f}s, if the game does not put it "
                         f"back. In the headset props in their culling range were put back on every restart; one "
                         f"culled out at an in-level restart is untested. Rest it in the state that is true if its "
                         f"event never comes; a step back to rest silences this (docs/worlds.md, \"Set pieces must "
                         f"survive a replay\")", parts=[item[1] for item in shown], until=round(until, 2))
            for seen, node, change, until in found:
                if not seen:
                    self.add("replay", NOTE, None, f"{name}/{node}",
                             f"ends the run {change}, but is nowhere in view before its first step ({until:.2f}s)")
            for signal, node, fired, finishes in running:
                self.add("replay", WARN, end, f"{name}/{node}",
                         f"a tween fired by {signal} at {fired:.2f}s runs to {finishes:.2f}s, {finishes - end:.1f} s past "
                         f"the end of the level ({end:.2f}s): its last step never plays (in the headset no script carried "
                         f"into the next run). Shorten it to end inside the level if the end should show it finished", finishes=round(finishes, 2))

    # -------------------------------------------------------------------------------- restart
    def restart(self):
        """A restart at every RESTART_STEP seconds with the first run's scripts still running (MUST FIX where a stale
        step shows a part, in view, otherwise than the clean run), and every script longer than SCRIPT_LIMIT (WARN)."""
        scene = self.scene
        end = float(scene.level["songLength"])
        long = []
        for placement in scene.placements:
            name, _, transform, root, scripts, windows = placement
            if not scripts:
                continue
            nodes = _tweened_nodes(root)
            moved = moved_nodes(root)
            parsed = [(signal, parse_steps(script)) for signal, script in sorted(set(scripts))]
            for signal, steps in parsed:
                seconds = sum(step[5] for step in steps)
                if seconds > SCRIPT_LIMIT and scene.events.get(signal):
                    node = next((step[1] for step in steps if step[0] != "W"), "?")
                    long.append((seconds, f"{name}/{node}", signal, min(scene.events[signal])))
            worst = {}
            for restart in np.arange(RESTART_STEP, end, RESTART_STEP):
                for signal, steps in parsed:
                    for fired, _ in firings(scene.events.get(signal, ())):
                        for op, node, t0, t1, value in stale_writes(steps, fired, restart):
                            rest = nodes.get(node)
                            if rest is None:
                                continue
                            for t in np.linspace(t0, t1, RESTART_SAMPLES):
                                if not present(windows, t):
                                    continue
                                clean = tween_values(scripts, scene.events, t)
                                stale = value(t)
                                now = clean.get((op, node))
                                if now is not None:
                                    same = (np.abs(np.asarray(stale) - np.asarray(now)).max() <= REPLAY_TOLERANCE if op != "R"
                                            else np.abs(euler_rotation(stale) - euler_rotation(now)).max() <= REPLAY_TOLERANCE)
                                else:
                                    same = not _replay_differs(op, rest, stale)
                                if same:
                                    continue
                                eye = (0, EYE_Y, WORLD_SPEED * t)
                                looks = [subtree(root, transform, overrides, node, moved)
                                         for overrides in (clean, {**clean, (op, node): np.asarray(stale)})]
                                if not any(len(look) and np.ptp(look.reshape(-1, 3), axis=0).max() > .02 and
                                           float(np.linalg.norm(look.reshape(-1, 3) - eye, axis=1).min()) < DRAW_DEPTH
                                           for look in looks):
                                    continue
                                key = node
                                if key not in worst or (t1 - t0) > worst[key][3] - worst[key][2]:
                                    worst[key] = (restart, signal, t, t1, op, stale, now)
                                break
            for node, (restart, signal, t, t1, op, stale, now) in sorted(worst.items(), key=lambda item: item[1][0]):
                what = {"T": "at", "S": "scale", "R": "turned"}[op]
                clean = _fmt3(now) if now is not None else "its authored transform"
                self.add("restart", MUST_FIX, t, f"{name}/{node}",
                         f"restarted at {restart:.1f}s with the first run's script ({signal}) still running, it is {what} "
                         f"{_fmt3(np.atleast_1d(stale))} in view at {t:.2f}s of the second run (until {t1:.2f}s) where a "
                         f"clean run shows {clean}, if scripts carried over a restart. The headset probe saw none carry "
                         f"over (props in their culling range); read this as a prompt for a restart test "
                         f"(docs/worlds.md, \"Set pieces must survive a restart\")", restart=round(float(restart), 1))
        if long:
            long.sort(reverse=True)
            listed = ", ".join(f"{subject} {seconds:.1f} s" for seconds, subject, _, _ in long[:5])
            self.add("restart", WARN, None, f"{len(long)} scripts",
                     f"{len(long)} tween scripts run longer than {SCRIPT_LIMIT:g} s, waits included (the longest: {listed}"
                     f"{', ...' if len(long) > 5 else ''}). The headset probe saw waits land on time and no script carry "
                     f"over a restart, so a long script is not known to be a fault "
                     f"(docs/worlds.md, \"Set pieces must survive a restart\")", count=len(long),
                     longest=[[subject, round(seconds, 2)] for seconds, subject, _, _ in long[:20]])

    def run(self, only=CHECKS):
        for check in CHECKS:
            if check in only:
                getattr(self, check)()
        return self.findings


# ================================================================================================ the level's own allowances
def allowances(scene_name, track=None):
    """The (check, name pattern, reason) allowances of the level a ZIP was built from, from its registration."""
    try:
        root = Path(__file__).resolve().parent.parent
        if str(root) not in sys.path:
            sys.path.insert(0, str(root))
        from gunkata import scenes
    except Exception:           # the builder is not beside this file: no allowances
        return (), None
    if track is None:
        titles = sorted(scenes.SONGS.items(), key=lambda item: -len(item[1][0]))
        track = next((key for key, (title, _) in titles if scene_name.startswith(title)), None)
    # A key that now builds another registration (Derezzed 4.0.0: `derezzed` is the chase) reads that one's allowances.
    track = scenes.resolve_track(track) if track else track
    return tuple(scenes.WORLD_ALLOW.get(track, ())), track


LEGEND = """\
Desktop estimate from the ZIP's own geometry. It has not been checked against a headset.
  MUST FIX  depth     a part that rides with the player reaches past the draw depth (about 47 m).
            replay    a tweened part ends the run away from its authored transform and is in view before its
                      first step on the next run: if the game did not put it back, it would show the first run's
                      end state. In the headset props in range were put back; culled-out ones are untested.
            restart   if scripts ran on through a restart (refuted in the headset for props in range), a stale
                      step would show a part, in view, otherwise than a clean run would. A prompt, not a fault.
            bare      (mod-kit builds: their obstacles are invisible) under 85% of an obstacle's near face below
                      2.2 m has scenery over it at the moment of contact: the player meets a bare collider.
  WARN      rides     scenery passes through a part that keeps pace with the player: the player sees it cut through.
            ending    more than 3 s between the last thing that happens and the end of the level: set `ends`.
            replay    a tween still runs when the level ends: its last steps never play.
            restart   how many scripts run longer than 2.5 s, waits included (in the headset waits were exact and
                      no script carried over a restart).
            late      an obstacle covered at contact but under 85% covered 1 s before: it is not seen coming.
  note      depth     a moving part never inside the draw depth while it moves, a still prop (or part of one, or of
                      the ground) never inside it while it exists: probably never drawn.
            rides     a part rides with the player and nothing passes through it.
            detached  a part of a model touches nothing else of it (gap in metres); FLOATING when 0.1 m or more
                      and still. Some float on purpose or are held by another model: look at each.
            menu      how much of the menu panel (2 x 1.2 m, 3 m ahead at eye height: estimates) is behind scenery
                      when the player dies against each obstacle. A report: whether the game draws its menu over
                      scenery is not known yet.
            ending    how long the level runs on after the last thing that happens.
            oversize  scenery stands more than 12 cm outside an obstacle's collider below head height on the side
                      the player passes: the player dodges further than the collider asks.
            cover     how many obstacles were looked at; a stock-game build is not (the game draws its obstacles).
  allowed   a finding the level's code allows on purpose (checks_allow in its Level), with its reason.
A level passes when it has no MUST FIX line and every WARN has been looked at."""


def describe(package, findings, track, menu_shares=None):
    counts = defaultdict(int)
    for item in findings:
        counts[item.verdict] += 1
    lines = [f"{package} | level {track or '(not registered here: no allowances)'} | "
             f"{counts[MUST_FIX]} must fix, {counts[WARN]} warn, {counts[NOTE]} notes, {counts[ALLOWED]} allowed"]
    order = {MUST_FIX: 0, WARN: 1, ALLOWED: 2, NOTE: 3}
    shown = defaultdict(int)
    for item in sorted(findings, key=lambda f: (order[f.verdict], ORDER.index(f.check),
                                                 f.at if f.at is not None else -1, f.subject)):
        if item.check == "menu":
            continue
        key = (item.verdict, item.check, item.subject)
        shown[key] += 1
        if shown[key] > 6 and item.verdict != MUST_FIX:
            continue
        when = f"{item.at:7.2f}s" if item.at is not None else "        "
        lines.append(f"{item.verdict:<9} {item.check:<9}{when} {item.subject}: {item.text}")
    if menu_shares:
        shares, others = np.asarray(menu_shares).T
        menu = [item for item in findings if item.check == "menu"]
        lines.append(f"{NOTE:<9} {'menu':<9}         {len(shares)} obstacles: the panel is wholly behind scenery at "
                     f"{int((shares >= .999).sum())}, partly at {int(((shares > 0) & (shares < .999)).sum())}, clear at "
                     f"{int((shares == 0).sum())}; median {np.median(shares) * 100:.0f}% hidden. Not counting the obstacle's "
                     f"own shell: median {np.median(others) * 100:.0f}%, wholly hidden at {int((others >= .999).sum())}")
        for item in sorted(menu, key=lambda f: (-f.data["beyond"], -f.data["hidden"]))[:5]:
            lines.append(f"{NOTE:<9} {'menu':<9}{item.at:7.2f}s {item.subject}: {item.text}")
    return lines


def check(package, *, only=CHECKS, track=None, difficulty=None, animated_detached=False):
    """(findings, track, menu shares) for one ZIP."""
    scene_name = Scene(package, difficulty=difficulty).level["sceneDisplayName"]
    allow, track = allowances(scene_name, track)
    world = WorldCheck(package, difficulty=difficulty, allow=allow, animated_detached=animated_detached)
    findings = world.run(only)
    return findings, track, getattr(world, "menu_shares", None)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("package", nargs="+", type=Path)
    parser.add_argument("--only", nargs="+", choices=CHECKS, default=list(CHECKS), help="Run only these checks.")
    parser.add_argument("--track", help="The level's key, for its allowances (found from the title when left out).")
    parser.add_argument("--difficulty", choices=("Easy", "Normal", "Hard"))
    parser.add_argument("--animated-detached", action="store_true",
                        help="Also look for detached parts inside moving nodes (notes: many are meant to fly apart).")
    parser.add_argument("--json", action="store_true", help="Print the findings as JSON.")
    args = parser.parse_args(argv)
    failed = False
    reports = []
    if not args.json:
        print(LEGEND)
    for package in args.package:
        findings, track, shares = check(package, only=args.only, track=args.track, difficulty=args.difficulty,
                                        animated_detached=args.animated_detached)
        failed |= any(item.verdict == MUST_FIX for item in findings)
        if args.json:
            reports.append({"archive": str(package), "track": track,
                            "findings": [{"check": f.check, "verdict": f.verdict, "at": f.at, "subject": f.subject,
                                          "other": f.other, "text": f.text, **f.data} for f in findings]})
        else:
            print()
            print("\n".join(describe(package, findings, track, shares)))
    if args.json:
        print(json.dumps(reports, indent=2, default=float))
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
