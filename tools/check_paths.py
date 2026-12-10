"""Enemies whose path runs through solid scenery, and flying bombs that never come at the player.

    python3 tools/check_paths.py "local-scenes/Name.zip"
    python3 tools/check_paths.py "local-scenes/Name.zip" --json

Every enemy that moves is followed from the moment the game spawns it to the end of its movement, along the path its
sequence gives (the level's own .pw_seq, a copy of the game's): a run-in from five metres back, a rider's 40 m
gallop, a drop from four metres up, a bomb's flight. The path is world-fixed: the sequence's local points are turned
by the enemy's facing and placed so that the enemy stands on its grid point at its cue (playerActionLerp x the
sequence's length after it spawns). The body is a few spheres (a standing figure, a rider and its mount, a bomb) and
each sample of it is measured against the level's solid scenery: the ground geometry, every prop and shell (posed
for the moment, moving ones too), and the game's own obstacles in a level without shells. A pack's see-through
materials (glass, additive light) are not solid. Spheres stand clear of the feet, so the ground a runner runs on and
a perch it stands on are not touched.

MUST FIX
  runs through   the body's centre crosses a surface of the part, or sinks DEEP (0.12 m) or more into it, while the
                 player can see some of the body: the enemy is in front of the player, inside the draw depth and the
                 field of view, and a line from the eyes reaches at least one of its body points. Fix: move the enemy
                 (a nearer column, another range), give it a pop-in sequence (`bs`, `bsE`), or open the scenery
                 (a door, a gap, the building set back).
  never reaches  (flying bombs) the bomb's path never comes within REACH (0.75 m) of the player's body: it flies past
                 to the side or overhead and can be ignored. A bomb's path is a straight line along its facing; it
                 does not home in. Write bombs in the lane: `b0`, `b-1`, `b+1` are 0.5 m apart (docs/charting.md).
WARN
  grazes         the body sinks GRAZE (0.05 m) to DEEP into a part while seen: the edge of a building, a crate.
  foliage        it passes through a part named as a plant (a fern, a shrub, kelp): soft, but look at it.
  feet           only a figure's feet and shins are in it (a slope, a drift, a kerb under 0.3 m over the floor):
                 the ground rises over its feet while it runs. Look at it; lower or move the ground there.
  after its beat the clip happens only after the moment the player should have shot it (a pop-in runner keeps
                 running after it appears): seen only when it is missed.
note
  unseen         the path passes through a part only where the player cannot see the enemy (behind the player,
                 out of view, or wholly behind scenery). Not a clip, but a runner that spends its whole run inside a
                 building is never seen arriving: tools/check_sightlines.py judges what the player sees.

Each line names the enemy as tools/check_sightlines.py does (the time it was written on, its token, column, height,
range and sequence), the bar and beat by Chart.bar, the scenery part, how deep and for how much of the path, and
when the player sees it. The exit status is 1 while any MUST FIX line remains.

This is a desktop estimate: the paths come from the sequence data, not from watching the game. Two things are not
modelled: EnemyActionMoveCurve handles (a flying skull's arc; these are drawn as straight lines between their ends:
none of our levels uses one) and root motion in animations (a roll or vault).
"""
import argparse
from collections import defaultdict
from dataclasses import dataclass, field
import json
import math
from pathlib import Path
import zipfile

import numpy as np

if __package__:
    from .check_sightlines import SLICE, GeometryIndex, identity
    from .preview_scene import DRAW_DEPTH, Scene, record
    from .target_pose import WORLD_SPEED, target_position, values
else:
    from check_sightlines import SLICE, GeometryIndex, identity
    from preview_scene import DRAW_DEPTH, Scene, record
    from target_pose import WORLD_SPEED, target_position, values

MUST_FIX, WARN, NOTE = "MUST FIX", "WARN", "note"
STEP = .15                      # m of path between samples
DEEP = .12                      # m a body sphere sinks into a part before it is a clip (a quarter of a shoulder width)
GRAZE = .05                     # m: shallower contacts are ignored (a coat brushing a wall)
REACH = .75                     # m: a bomb that passes further than this from the player's body never threatens it
VIEW_HALF_ANGLE = 55.0          # degrees either side of straight ahead that the headset shows
NEAREST = .5                    # m: nearer than this ahead of the eyes is not in view
BODY_Y = (.3, 1.75)             # m: the player's body, feet to the top of the head, on the rail (x = 0)
RAYS_PER_CONTACT = 10           # visibility samples per enemy and part
# Bodies as spheres in the enemy's own frame (x right, y up, z forward along its facing), with their radius.
BODIES = {
    "humanoid": ((((0, .35, 0), (0, .95, 0), (0, 1.5, 0)), .22)),
    "heavy": ((((0, .4, 0), (0, 1.05, 0), (0, 1.65, 0)), .3)),
    "bomb": ((((0, 0, 0),), .25)),
    # A rider on its mount: the beast's body fore and aft, the rider above. Packs scale these a little.
    "rider": ((((0, .75, -.9), (0, .75, 0), (0, .75, .9), (0, 1.45, -.3), (0, 1.95, -.1)), .38)),
}
# Parts that a body brushing through reads as plants, not as a wall: named after foliage. A WARN, not a MUST FIX.
SOFT = ("fern", "shrub", "bush", "grass", "kelp", "weed", "reed", "leaf", "leaves", "moss", "vine", "hedge", "foliage")
SHAPE = {"ChuckNorris": "heavy", "FlyingBomb": "bomb", "Mounted Enemy": "rider"}


# ============================================================================================ sequences
@dataclass
class SequencePath:
    """A sequence's movement in its own frame: straight segments (start, end, from, to) on its own clock."""
    name: str
    segments: list = field(default_factory=list)
    total: float = 0.0          # seconds: the sum of its actions' durations
    lead: float = 0.0           # seconds from spawn to the cue (playerActionLerp x total)
    despawn: float = None       # seconds: when it removes itself, if it does
    curved: bool = False        # it has EnemyActionMoveCurve steps, drawn straight here

    def at(self, seconds):
        here = self.segments[0][2] if self.segments else np.zeros(3)
        for start, end, first, last in self.segments:
            if seconds < start:
                break
            here = last if seconds >= end or end <= start else first + (last - first) * (seconds - start) / (end - start)
        return here

    @property
    def motion_end(self):
        return max((end for _, end, first, last in self.segments if np.linalg.norm(last - first) > 1e-6), default=0.0)

    @property
    def length(self):
        return sum(float(np.linalg.norm(last - first)) for _, _, first, last in self.segments)


def sequence_paths(records):
    """{name: SequencePath} from .pw_seq sequence records.

    Actions run one after another: each starts when the one before it has run its Duration (a curve step's
    SequenceStartTime is written as 0, so the running sum is what times it). A move goes from LocalStartingPoint to
    LocalEndingPoint (destinationPoint in older records)."""
    paths = {}
    for sequence in records:
        path = SequencePath(sequence["name"])
        clock = 0.0
        for action in sequence.get("enemySequence", ()):
            kind, prop = action["enemyAction"], action.get("properties", {})
            duration = float(prop.get("Duration", 0) or 0)
            if kind in ("EnemyActionMove", "EnemyActionMoveCurve"):
                first = values(prop.get("LocalStartingPoint", "0,0,0"))
                last = values(prop.get("LocalEndingPoint") or prop.get("destinationPoint") or "0,0,0")
                path.segments.append((clock, clock + duration, first, last))
                path.curved |= kind == "EnemyActionMoveCurve"
            elif kind == "EnemyActionDespawn" and path.despawn is None:
                path.despawn = clock
            clock += duration
        path.total = clock
        path.lead = float(sequence.get("playerActionLerp", 0) or 0) * clock
        paths[path.name] = path
    return paths


def read_paths(package):
    with zipfile.ZipFile(package) as archive:
        level = record(archive, "level.pw")
        return sequence_paths(record(archive, level["sequenceDictionary"])["sequences"])


# ============================================================================================ enemies
@dataclass
class Enemy:
    target: dict
    cue: float                  # the row's time: the enemy is on its grid point
    foot: np.ndarray
    facing: np.ndarray
    path: SequencePath
    who: dict

    @property
    def spawn(self):
        return self.cue - self.path.lead

    @property
    def shot(self):
        """When the player should deal with it: the beat it was written on (a pop-in is written ahead of it)."""
        return max(self.cue, self.who["written"])

    def position(self, at):
        local = self.path.at(at - self.spawn) - self.path.at(self.path.lead)
        return self.foot + self.facing @ local

    def times(self, step=STEP):
        """Sample times from spawn to the end of the movement (or despawn), about `step` metres apart."""
        end = self.path.motion_end if self.path.despawn is None else min(self.path.motion_end, self.path.despawn)
        stamps = [0.0]
        for start, stop, first, last in self.path.segments:
            if start >= end:
                break
            if stop <= start:
                continue
            share = (min(stop, end) - start) / (stop - start)
            count = max(1, math.ceil(float(np.linalg.norm(last - first)) * share / step))
            stamps.extend(np.linspace(start, min(stop, end), count + 1)[1:])
        return self.spawn + np.unique(np.round(stamps, 6))


def enemies(scene, paths, tempo):
    for group in scene.beat_data:
        cue = float(group["time"])
        for index, target in enumerate(group["targets"]):
            path = paths.get(target["enemySequence"])
            if path is None or path.length < .3:
                continue                    # it does not move: tools/check_sightlines.py looks at where it stands
            foot, facing = target_position(target, cue)
            yield Enemy(target, cue, foot, facing, path, {**identity(target, cue, tempo), "index": index})


def body(enemy, positions):
    """(samples, spheres, 3) centres and the radius for an enemy at these positions."""
    offsets, radius = BODIES[SHAPE.get(enemy.target["enemyType"], "humanoid")]
    offsets = np.asarray(offsets, dtype=float) @ enemy.facing.T
    return positions[:, None, :] + offsets[None], radius


# ============================================================================================ geometry
def _triangles(batch):
    return np.stack([batch.origin, batch.origin + batch.edges_u, batch.origin + batch.edges_v], axis=1)


def _distances(points, triangles):
    """Least distance from each point (p, 3) to the triangles (t, 3, 3)."""
    best = np.full(len(points), np.inf)
    if not len(points) or not len(triangles):
        return best
    a, b, c = triangles[:, 0], triangles[:, 1], triangles[:, 2]
    ab, ac, bc = b - a, c - a, c - b
    normal = np.cross(ab, ac)
    area = np.linalg.norm(normal, axis=1)
    unit = normal / np.where(area > 1e-12, area, 1)[:, None]
    step = max(1, 200000 // len(triangles))
    for start in range(0, len(points), step):
        p = points[start:start + step][:, None, :]
        plane = ((p - a) * unit).sum(-1)
        foot = p - plane[..., None] * unit
        inside = ((np.cross(ab, foot - a) * unit).sum(-1) >= 0) & ((np.cross(bc, foot - b) * unit).sum(-1) >= 0) \
            & ((np.cross(a - c, foot - c) * unit).sum(-1) >= 0) & (area > 1e-12)
        squared = np.where(inside, plane ** 2, np.inf)
        for origin, edge in ((a, ab), (b, bc), (c, a - c)):
            t = np.clip(((p - origin) * edge).sum(-1) / np.maximum((edge * edge).sum(-1), 1e-12), 0, 1)
            squared = np.minimum(squared, ((p - (origin + edge * t[..., None])) ** 2).sum(-1))
        best[start:start + step] = np.sqrt(squared.min(axis=1))
    return best


def _crossings(starts, ends, triangles):
    """For each segment (starts[i] to ends[i]), whether it passes through any of the triangles."""
    found = np.zeros(len(starts), dtype=bool)
    if not len(starts) or not len(triangles):
        return found
    v0, e1, e2 = triangles[:, 0], triangles[:, 1] - triangles[:, 0], triangles[:, 2] - triangles[:, 0]
    step = max(1, 200000 // len(triangles))
    for start in range(0, len(starts), step):
        origin = starts[start:start + step][:, None, :]
        direction = (ends[start:start + step] - starts[start:start + step])[:, None, :]
        h = np.cross(direction, e2)
        det = (e1 * h).sum(-1)
        ok = np.abs(det) > 1e-12
        inv = np.where(ok, 1 / np.where(ok, det, 1), 0)
        tvec = origin - v0
        u = (tvec * h).sum(-1) * inv
        q = np.cross(tvec, e1)
        v = (direction * q).sum(-1) * inv
        t = (e2 * q).sum(-1) * inv
        found[start:start + step] = np.any(ok & (u >= 0) & (v >= 0) & (u + v <= 1) & (t >= 0) & (t <= 1), axis=1)
    return found


class Solids:
    """The level's solid scenery, by 16 m slice, for one enemy's sweep at a time."""

    def __init__(self, scene, geometry=None, moving=True):
        self.scene = scene
        self.geometry = geometry or GeometryIndex(scene)
        self.moving = moving and bool(self.geometry.animated_scene.placements)

    def static_near(self, lower, upper):
        """(name, triangles, prop_z, windows) of still scenery whose box meets lower..upper."""
        seen = set()
        for cell in range(math.floor(lower[2] / SLICE), math.floor(upper[2] / SLICE) + 1):
            for batch, prop_z, windows in self.geometry.static.get(cell, ()):
                if id(batch) in seen or np.any(batch.lower > upper) or np.any(batch.upper < lower):
                    continue
                seen.add(id(batch))
                keep = np.all(batch.lows <= upper, axis=1) & np.all(batch.highs >= lower, axis=1)
                if keep.any():
                    yield batch.name, _triangles(batch)[keep], prop_z, windows

    def moving_at(self, at, lower, upper):
        """(name, triangles) of moving scenery, posed at a time (a tenth of a second grid), meeting lower..upper."""
        if not self.moving:
            return
        stamp = round(at * 10) / 10
        for batch in self.geometry.moving(stamp, stamp * WORLD_SPEED):
            if np.any(batch.lower > upper) or np.any(batch.upper < lower):
                continue
            keep = np.all(batch.lows <= upper, axis=1) & np.all(batch.highs >= lower, axis=1)
            if keep.any():
                yield batch.name, _triangles(batch)[keep]


def _active(prop_z, windows, at):
    if prop_z is None:
        return True
    view_z = at * WORLD_SPEED
    view_slice = math.floor(view_z / SLICE)
    return abs(prop_z - view_z) <= 225 and any(lo <= view_slice <= hi for lo, hi in windows)


# ============================================================================================ what the player sees
def eye_at(scene, at, eye_y):
    lean, height = scene.player(at, eye_y) if hasattr(scene, "player") else (0.0, eye_y)
    return np.array([lean, height, at * WORLD_SPEED])


def in_view(eye, point):
    ahead = point[2] - eye[2]
    if not NEAREST < ahead < DRAW_DEPTH:
        return False
    return math.degrees(math.atan2(abs(point[0] - eye[0]), ahead)) <= VIEW_HALF_ANGLE


def seen(geometry, eye, centres, at):
    """Whether a line from the eye reaches any of the body's centres unblocked."""
    for point in centres:
        if in_view(eye, point) and geometry.between(eye, point, at, eye[2]) is None:
            return True
    return False


# ============================================================================================ the checks
@dataclass
class Finding:
    verdict: str
    kind: str                   # runs through, grazes, after its beat, unseen, never reaches
    enemy: Enemy
    part: str = ""
    depth: float = 0.0          # m into the part (a crossing of the centre counts as the full radius)
    through: bool = False       # a body centre crosses a surface of the part
    span: tuple = ()            # seconds: first and last contact
    metres: float = 0.0         # of path in contact
    seen_at: float = None       # a time the player sees the clip
    text: str = ""


def sweep(enemy, solids, scene, eye_y=1.65, step=STEP):
    """Contacts of one enemy's body with each solid part along its path: findings, worst first."""
    times = enemy.times(step)
    if len(times) < 2:
        return []
    positions = np.array([enemy.position(t) for t in times])
    centres, radius = body(enemy, positions)
    flat = centres.reshape(-1, 3)
    lower, upper = flat.min(axis=0) - radius, flat.max(axis=0) + radius
    spheres = centres.shape[1]
    per_part = defaultdict(lambda: {"depth": np.zeros((len(times), spheres)), "through": np.zeros(len(times), dtype=bool)})

    def measure(name, triangles, mask):
        index = np.flatnonzero(mask)
        if not len(index):
            return
        points = centres[index].reshape(-1, 3)
        depth = (radius - _distances(points, triangles)).reshape(len(index), -1)
        entry = per_part[name]
        entry["depth"][index] = np.maximum(entry["depth"][index], depth)
        pairs = index[index > 0]
        if len(pairs):
            starts, ends = centres[pairs - 1].reshape(-1, 3), centres[pairs].reshape(-1, 3)
            crossed = _crossings(starts, ends, triangles).reshape(len(pairs), -1).any(axis=1)
            entry["through"][pairs] |= crossed

    for name, triangles, prop_z, windows in solids.static_near(lower, upper):
        mask = np.array([_active(prop_z, windows, t) for t in times])
        measure(name, triangles, mask)
    if solids.moving:
        for i, at in enumerate(times):
            box_lo, box_hi = centres[i].min(axis=0) - radius, centres[i].max(axis=0) + radius
            for name, triangles in solids.moving_at(at, box_lo, box_hi):
                mask = np.zeros(len(times), dtype=bool)
                mask[i] = True
                if i:
                    mask[i - 1] = True
                measure(name, triangles, mask)

    steps = np.r_[0, np.linalg.norm(np.diff(positions, axis=0), axis=1)]
    found = []
    humanoid = SHAPE.get(enemy.target["enemyType"], "humanoid") in ("humanoid", "heavy")
    for name, entry in per_part.items():
        upper = entry["depth"][:, 1:].max(axis=1) if spheres > 1 else entry["depth"][:, 0]
        # Only the lowest sphere of a figure touching, and not deep: the ground rises over its feet (a slope, a drift).
        feet = humanoid and not entry["through"].any() and upper.max() < GRAZE and entry["depth"][:, 0].max() < .3
        contact = (entry["depth"].max(axis=1) >= GRAZE) | entry["through"]
        if not contact.any():
            continue
        index = np.flatnonzero(contact)
        # Is the clip seen? Look at a spread of the contact samples, earliest first.
        picks = index[np.unique(np.linspace(0, len(index) - 1, min(len(index), RAYS_PER_CONTACT)).round().astype(int))]
        seen_at, seen_late = None, None
        for i in picks:
            at = float(times[i])
            if seen(solids.geometry, eye_at(scene, at, eye_y), centres[i], at):
                if at <= enemy.shot + .3 or enemy.target["enemyType"] in ("FlyingBomb", "Mounted Enemy"):
                    seen_at = at
                    break
                seen_late = seen_late if seen_late is not None else at
        through = bool(entry["through"][index].any())
        depth = radius if through else float(entry["depth"][index].max())
        if seen_at is not None and feet:
            verdict, kind = WARN, "feet"
        elif seen_at is not None and any(word in name.casefold() for word in SOFT):
            verdict, kind = WARN, "foliage"
        elif seen_at is not None:
            deep_seen = through or depth >= DEEP
            verdict, kind = (MUST_FIX, "runs through") if deep_seen else (WARN, "grazes")
        elif seen_late is not None:
            verdict, kind, seen_at = WARN, "after its beat", seen_late
        else:
            verdict, kind = NOTE, "unseen"
        found.append(Finding(verdict, kind, enemy, name, round(depth, 2), through,
                             (round(float(times[index[0]]), 2), round(float(times[index[-1]]), 2)),
                             round(float(steps[index].sum()), 1), None if seen_at is None else round(seen_at, 2)))
    order = {MUST_FIX: 0, WARN: 1, NOTE: 2, "allowed": 3}
    return sorted(found, key=lambda f: (order[f.verdict], -f.through, -f.depth))


def bomb_reach(enemy, scene=None, step=STEP):
    """How near a flying bomb's path comes to the player's body (x 0, BODY_Y), and where it is then."""
    times = enemy.times(step)
    end = enemy.spawn + (enemy.path.despawn if enemy.path.despawn is not None else enemy.path.total)
    times = times[times <= end + 1e-6]
    best, where = math.inf, None
    for at in times:
        point = enemy.position(at)
        player = np.array([0.0, np.clip(point[1], *BODY_Y), at * WORLD_SPEED])
        distance = float(np.linalg.norm(point - player))
        if distance < best:
            best, where = distance, (round(float(at), 2), np.round(point - player, 2).tolist())
    return best, where


def bombs(enemies_):
    found = []
    for enemy in enemies_:
        if enemy.target["enemyType"] != "FlyingBomb":
            continue
        distance, (at, offset) = bomb_reach(enemy)
        if distance > REACH:
            side = ("left" if offset[0] < 0 else "right") if abs(offset[0]) >= abs(offset[1]) else \
                ("overhead" if offset[1] > 0 else "below")
            found.append(Finding(MUST_FIX, "never reaches", enemy, depth=round(distance, 2), seen_at=at,
                                 text=f"its nearest pass is {distance:.2f} m from the player's body ({side}: "
                                      f"{abs(offset[0]):.2f} m sideways, {offset[1]:+.2f} m up) at {at:.2f}s; "
                                      f"it flies straight along its facing and never comes at the player"))
    return found


def bar_of(at, grid):
    """'bar B beat b' by Chart.bar, from the level's tempo grid (offset, seconds a beat)."""
    if not grid:
        return ""
    offset, beat = grid
    count = round((at - offset) / beat * 4) / 4
    return f"bar {int(count // 4) + 1} beat {count % 4 + 1:g}"


def tempo_grid(package):
    with zipfile.ZipFile(package) as archive:
        level = record(archive, "level.pw")
        event = next((name for name in archive.namelist() if name.endswith(".pw_event")), None)
        sections = record(archive, event).get("tempoSections", []) if event else []
        with archive.open(level["songLocation"]) as audio:
            header = audio.read(64)
    at = header.find(b"\x01vorbis") + 12
    rate = int.from_bytes(header[at:at + 4], "little") if at >= 12 else 0
    if not sections or rate <= 0:
        return None
    return float(sections[0]["startSample"]) / rate, float(sections[0]["samplesPerBeat"]) / rate


def check_scene(scene, paths, tempo, *, moving=True, eye_y=1.65, geometry=None):
    """All findings for a scene-like object (placements, world, beat_data, player())."""
    solids = Solids(scene, geometry, moving)
    found = []
    every = list(enemies(scene, paths, tempo))
    for enemy in every:
        found.extend(sweep(enemy, solids, scene, eye_y))
    found.extend(bombs(every))
    return found, every


def _path_allowances(scene_name):
    try:
        from check_world import allowances
    except ImportError:
        try:
            from .check_world import allowances
        except Exception:
            return ()
    return allowances(scene_name)[0]


def check(package, *, moving=True, eye_y=1.65, difficulty=None):
    package = Path(package)
    scene = Scene(package, encounters=True, difficulty=difficulty)
    paths = read_paths(package)
    tempo = float(scene.level.get("tempo") or 120)
    found, every = check_scene(scene, paths, tempo, moving=moving, eye_y=eye_y)
    # A level's own allowances (checks_allow, rule 'paths'): pattern 'PART*@SECONDS' = this part and the enemy written
    # at that second only, with the level's reason.
    from fnmatch import fnmatch
    allow = _path_allowances(scene.level["sceneDisplayName"])
    for f in found:
        if f.verdict == MUST_FIX and f.kind == "runs through":
            for rule, pattern, reason in allow:
                part, _, at = pattern.partition("@")
                if rule == "paths" and fnmatch(f.part, part) and at and abs(float(at) - f.enemy.who["written"]) < .02:
                    f.verdict, f.text = "allowed", f"{f.text} (allowed: {reason})"
                    break
    return {"scene": scene.level["sceneDisplayName"], "archive": str(package), "grid": tempo_grid(package),
            "moving_enemies": len(every), "findings": found,
            "curved": sorted({e.path.name for e in every if e.path.curved})}


def who(enemy, grid=None):
    w = enemy.who
    column = f'{w["column"]:+d}'.replace("+0", "0")
    up = f', {w["height"]:g} m up' if w["height"] > .05 else ""
    where = bar_of(w["written"], grid)
    return (f'{w["written"]:7.2f}s {w["token"]} ({enemy.target["enemyType"]}, column {column}, x {w["x"]:+g} m{up}, '
            f'{enemy.target["distance"]}, {w["sequence"]}{"; " + where if where else ""}'
            f'{"; spawns %.2fs" % enemy.spawn if abs(enemy.spawn - w["written"]) > .05 else ""})')


def line(finding, grid=None):
    if finding.kind == "never reaches":
        return f'{finding.verdict:<9} bomb      {who(finding.enemy, grid)}: {finding.text}'
    how = "its centre passes through" if finding.through else f"sinks {finding.depth:.2f} m into"
    seen_text = f"; seen at {finding.seen_at:.2f}s" if finding.seen_at is not None else "; never seen while it does"
    return (f'{finding.verdict:<9} {finding.kind:<9} {who(finding.enemy, grid)}: {how} {finding.part} '
            f'from {finding.span[0]:.2f}s to {finding.span[1]:.2f}s ({finding.metres:g} m of its path){seen_text}')


LEGEND = """\
Desktop estimate: enemy paths from the sequence data, scenery from the ZIP. Not checked against a headset.
  MUST FIX  runs through   a body centre crosses a surface of scenery, or sinks 0.12 m or more into it, while the
                           player sees the enemy. Move it, give it a pop-in sequence, or open the scenery.
            never reaches  a flying bomb whose straight flight never comes within 0.75 m of the player's body.
  WARN      grazes         sinks 0.05 to 0.12 m into scenery while seen.
            foliage        it passes through a plant (a part named fern, shrub, kelp...).
            feet           only a figure's feet are in it: the ground rises over them (a slope, a drift).
            after its beat the clip comes after the beat it should be shot on: seen only when it is missed.
  note      unseen         the path is inside scenery only where the player cannot see the enemy."""


def describe(report, notes=False):
    findings = report["findings"]
    counts = defaultdict(int)
    for item in findings:
        counts[item.verdict] += 1
    bombs_ = sum(item.kind == "never reaches" for item in findings)
    lines = [f'{report["scene"]} | {report["moving_enemies"]} moving enemies | {counts[MUST_FIX]} must fix '
             f'({bombs_} bombs that never reach), {counts[WARN]} warn, {counts[NOTE]} notes']
    if report.get("curved"):
        lines.append(f'note      curves    {", ".join(report["curved"])}: curve steps drawn as straight lines')
    order = {MUST_FIX: 0, WARN: 1, NOTE: 2, "allowed": 3}
    for item in sorted(findings, key=lambda f: (order[f.verdict], f.enemy.who["written"], f.part)):
        if item.verdict == NOTE and not notes:
            continue
        lines.append(line(item, report.get("grid")))
    if counts[NOTE] and not notes:
        lines.append(f'({counts[NOTE]} unseen contacts not listed: --notes lists them)')
    return lines


# ============================================================================================ frames to look at
def worst(findings, count=3):
    """The findings most worth a look: MUST FIX clips first (a centre through a surface, deepest, longest), then bombs."""
    clips = [f for f in findings if f.verdict == MUST_FIX and f.kind == "runs through"]
    clips.sort(key=lambda f: (-f.through, -f.metres, -f.depth))
    chosen, seen_enemies = [], set()
    for f in clips:
        if id(f.enemy) not in seen_enemies:
            chosen.append(f)
            seen_enemies.add(id(f.enemy))
    return chosen[:count]


def frames(package, findings, output, *, size=(960, 540), fov=94.0, eye_y=1.65, difficulty=None):
    """A sheet of simulator frames for each finding: the moment the player first sees the clip, a moment before and
    after, each beside a zoom on the enemy (circled). The flagged enemy is drawn for its whole path."""
    from PIL import Image, ImageDraw
    if __package__:
        from .preview_scene import BODY_FONTS, MONO_FONTS, font, render
    else:
        from preview_scene import BODY_FONTS, MONO_FONTS, font, render
    scene = Scene(package, encounters=True, difficulty=difficulty)
    grid = tempo_grid(package)
    width, height = size
    zoom_w, zoom_h = 480, 540
    rows = []
    for finding in findings:
        enemy = finding.enemy
        first, last = finding.span
        moment = finding.seen_at if finding.seen_at is not None else first
        times = sorted({round(max(enemy.spawn, moment - .25), 2), round(moment, 2),
                        round(min(last + .1, moment + .35), 2)})
        original = Scene.visible_targets

        def extra(self, at, _enemy=enemy):
            yield from original(self, at)
            end = _enemy.spawn + _enemy.path.motion_end
            if _enemy.spawn <= at <= end:
                yield _enemy.target, _enemy.position(at), _enemy.facing
        scene.visible_targets = extra.__get__(scene)
        shots = []
        for at in times:
            frame, _ = render(scene, at, size, eye_x=0.0, eye_y=eye_y, speed=WORLD_SPEED, fov=fov)
            lean, eye_height = scene.player(at, eye_y)
            centre = enemy.position(at) + (0, .9 if enemy.target["enemyType"] != "FlyingBomb" else 0, 0)
            camera = centre - np.array([lean, eye_height, at * WORLD_SPEED])
            focal = width / (2 * math.tan(math.radians(fov / 2)))
            draw = ImageDraw.Draw(frame)
            if camera[2] > .2:
                px, py = width / 2 + focal * camera[0] / camera[2], height / 2 - focal * camera[1] / camera[2]
                r = max(14, focal * 1.2 / camera[2])
                draw.ellipse((px - r, py - r, px + r, py + r), outline=(255, 40, 40), width=3)
                half_w, half_h = max(60, r * 2.2), max(68, r * 2.5)
                box = (int(px - half_w), int(py - half_h), int(px + half_w), int(py + half_h))
                zoom = frame.crop(box).resize((zoom_w, zoom_h), Image.NEAREST)
            else:
                zoom = Image.new("RGB", (zoom_w, zoom_h), (30, 30, 30))
            shots.append((at, frame, zoom))
        scene.visible_targets = original.__get__(scene)
        rows.append((finding, shots))
    small, big = font(MONO_FONTS, 15), font(BODY_FONTS, 30)
    banner, caption = 70, 24
    page_h = banner + sum(60 + len(shots) * (height + caption) for _, shots in rows)
    page = Image.new("RGB", (width + zoom_w + 30, page_h), (16, 20, 26))
    draw = ImageDraw.Draw(page)
    draw.text((10, 10), f"{scene.level['sceneDisplayName']}: enemies through scenery (tools/check_paths.py)",
              fill=(225, 234, 246), font=big)
    y = banner
    for finding, shots in rows:
        text = line(finding, grid)
        draw.text((10, y), text[:150], fill=(255, 190, 120), font=small)
        draw.text((10, y + 20), text[150:300], fill=(255, 190, 120), font=small)
        y += 60
        for at, frame, zoom in shots:
            page.paste(frame, (10, y))
            page.paste(zoom, (width + 20, y))
            draw.text((14, y + height + 3), f"{at:.2f}s (red circle: the enemy; right: zoom)", fill=(157, 174, 193),
                      font=small)
            y += height + caption
    page.save(output, "PNG", optimize=True)
    return output


def as_json(report):
    out = []
    for f in report["findings"]:
        w = f.enemy.who
        out.append({"verdict": f.verdict, "kind": f.kind, "written": w["written"], "cue": f.enemy.cue,
                    "spawn": round(f.enemy.spawn, 3), "token": w["token"], "column": w["column"], "x": w["x"],
                    "height": w["height"], "enemy": f.enemy.target["enemyType"], "range": f.enemy.target["distance"],
                    "sequence": w["sequence"], "bar": bar_of(w["written"], report.get("grid")), "part": f.part,
                    "depth": f.depth, "through": f.through, "span": list(f.span), "metres": f.metres,
                    "seen_at": f.seen_at, "text": f.text})
    return {"scene": report["scene"], "archive": report["archive"], "moving_enemies": report["moving_enemies"],
            "findings": out}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("package", nargs="+", type=Path)
    parser.add_argument("--still-only", action="store_true", help="Leave out moving scenery (faster).")
    parser.add_argument("--notes", action="store_true", help="Also list contacts the player never sees.")
    parser.add_argument("--eye-height", type=float, default=1.65)
    parser.add_argument("--difficulty", choices=("Easy", "Normal", "Hard"))
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--frames", type=Path, metavar="PNG",
                        help="Also render simulator frames of the worst clips (one ZIP only).")
    parser.add_argument("--worst", type=int, default=3, help="How many clips --frames draws (default 3).")
    args = parser.parse_args(argv)
    reports = [check(item, moving=not args.still_only, eye_y=args.eye_height, difficulty=args.difficulty)
               for item in args.package]
    if args.frames:
        if len(reports) != 1:
            parser.error("--frames takes one ZIP.")
        chosen = worst(reports[0]["findings"], args.worst)
        if chosen:
            frames(args.package[0], chosen, args.frames, eye_y=args.eye_height, difficulty=args.difficulty)
    if args.json:
        print(json.dumps([as_json(report) for report in reports], indent=2, default=float))
    else:
        print(LEGEND)
        for report in reports:
            print()
            print("\n".join(describe(report, args.notes)))
    return 1 if any(f.verdict == MUST_FIX for report in reports for f in report["findings"]) else 0


if __name__ == "__main__":
    raise SystemExit(main())
