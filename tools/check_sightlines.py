"""Estimate target visibility and footing from the actual geometry in a Gunkata ZIP.

    python3 tools/check_sightlines.py "local-scenes/Name.zip" --lean 0.4

Each enemy is looked at twice from where the player's eyes are: at its row's time (the moment a
pop-in appears, or a runner arrives) and half a second later. Four rays go from the two eyes to
the enemy's torso and head. A line is printed for every enemy with a finding, named by the time
it was written on in the chart, its token, kind, column, height, range and sequence.

MUST FIX
  hidden         all four rays are stopped: the upright player cannot see the enemy at all. If a
                 lean would uncover it the line says so, but upright it is still invisible.
  partly hidden  some rays are stopped, and either no lean uncovers it, or the lean is toward
                 the obstacle, or the thing in the way is scenery, which asks for no lean.
  floating       no surface within 0.2 m under the feet (riders and flying bombs are not checked).
  body           under half of the enemy's body is visible when he is due (see BODY below).
WARN
  body           under 70 % of his body visible when due, or under half when he appears.
BODY (every enemy; a visible head is not a visible enemy)
  The rays above go to the torso and head, so a raised man standing back from his ledge's lip, who shows only his
  head over it, passes them. The body share is measured on 15 points (3 across his width x 5 heights, 0.1 m above
  his feet to 0.2 m under the top of his head), each a ray from one upright eye 1.65 m up on the lane's centre line;
  it is the share of rays that reach him. It is measured when a pop-in appears and when each enemy is due (the time
  it was written on). Sizes: the stock models' heights (one-hit 1.9 m; two-hit, four-hit and shield 2.0 m), the
  one-hit henchman's shoulders (0.22 m out) scaled by height for the others; riders 2.1 m x 0.45 m; flying bombs
  0.5 m across. Partly hidden at appearance is normal in the built-in levels, so appearance alone is never MUST FIX.
  A share stopped only by the game's pillars or bars (or their shells) is judged at a 0.4 m lean past them, as the
  torso and head are: an 'acceptable' body line when that lean shows 70 % or more.
  Fix: stand a raised enemy at the front edge of his foothold with no lip in front of him; widen a doorway or move
  the pier that clips a side-stander. gunkata/body/eyes.py reports the same share with the same functions.
ACCEPTABLE (needs --lean; 0.4 is what this project uses)
  partly behind an obstacle, clear with a lean
                 a pillar or bar (or its shell) stops some rays and the lean away from it
                 uncovers the enemy completely. This is the enemy on the open side of a pillar
                 (docs/charting.md): the lean the pillar asks for is the lean that shows it.
  behind the pillar the player is leaning to pass
                 all four upright rays are stopped by a pillar, but at that moment the
                 simulator's player is already leaning away from it and that lean shows the enemy.
SEE-THROUGH
  a pack's glass and additive materials (docs/packs.md) do not stop a ray: an enemy behind a pane of
  them counts as seen. tools/check_world.py still counts them as cover over an obstacle.
RUN-IN (look at each one)
  a runner starts where scenery hides it from the upright eyes (inside a building beside a
  narrow street, say), so it seems to appear on arrival. A default runner spawns five metres
  back along its facing: out to the side unless the chart has side_entry=False, so column 2
  starts at x = 11 m. Fix it unless the scenery is a door or a breach staged for that entrance.

The exit status is 1 when any scene has a MUST FIX line, and 0 otherwise.
"""
import argparse
from collections import Counter, defaultdict
from copy import copy
from dataclasses import dataclass
from functools import lru_cache
import json
from math import ceil, floor
from pathlib import Path

import numpy as np

if __package__:
    from .preview_scene import Scene, see_through, transformed
    from .target_pose import BAND_DEPTH, STEP_X, STEP_Y, WORLD_SPEED, pose, sequence_moves, target_position, values
else:
    from preview_scene import Scene, see_through, transformed
    from target_pose import BAND_DEPTH, STEP_X, STEP_Y, WORLD_SPEED, pose, sequence_moves, target_position, values
SLICE = 16
IPD = .064
BODY_POINTS = {"torso": 1.04, "head": 1.64}
ZERO_ROTATION = (0, 1, 0, 0)
MUST_FIX, ACCEPTABLE, WARN = "MUST FIX", "acceptable", "WARN"
# The letters and short names chartkit's phrase notation uses (a test keeps these equal to chartkit's).
KIND_LETTERS = {"Normal": "n", "Tough": "t", "ChuckNorris": "c", "Shield": "s", "FlyingBomb": "b",
                "Mounted Enemy": "m", "Normal Turret": "u", "Minigun Turret": "g"}
SEQUENCE_NAMES = {
    "__DefaultEnemySequence": "def", "__DefaultEnemySequence_EarlyFire": "early",
    "__DefaultEnemySequence_NoFire": "nofire", "BeatSpawn_Stationary": "bs", "BeatSpawn_Stationary_Early": "bsE",
    "BeatSpawn_Stationary_NoFire": "bsN", "BeatSpawn_Stationary_AimOnly": "aim", "Stationary_Early": "stE",
    "Stationary_ShootOnce": "once", "Run Forward_Shoot": "rfs", "Run_Shoot_Stop": "rss",
    "Run_BeatShoot_Stop": "rbs", "BeatSpawn_Run_Shoot_Stop": "brss", "Walk_Shoot_Stop": "walk",
    "__Long Run": "long", "Dance_01": "dance", "__DefaultShieldRun": "shield", "__RobotLand": "drop",
    "Gallop_Forward_NoShoot": "bomb", "Gallop_Forward_ShootEarly": "ride",
    "Gallop_Forward_ShootLate": "rideLate", "Gallop_Forward_BeatShoot": "rideBeat",
}
DEFAULT_SEQUENCE = {"s": "shield", "b": "bomb", "m": "ride", "u": "once", "g": "bs"}
POP_IN = ("BeatSpawn", "__RobotLand")       # chartkit writes these a whole number of beats before their beat
RUN_IN_MINIMUM = .5                         # metres along the ground before a run-in is worth checking

# ------------------------------------------------------------------------------------------- the body share
# A visible head is not a visible enemy (docs/lessons/mistakes.md, 18). The share of an enemy's body the upright
# player sees: BODY_COLUMNS x BODY_ROWS points over his width and height, each a ray from ONE upright eye (EYE_Y, on
# the lane's centre line, where the player is at that moment) that must miss every solid of the level (see-through
# materials let it through, as in the rest of this check). gunkata/body/eyes.py uses these same functions.
EYE_Y = 1.65
BODY_COLUMNS, BODY_ROWS = 3, 5
BODY_MUST_FIX, BODY_WARN = .5, .7       # under half when due: MUST FIX; under 70 % when due, or half at appearance: WARN
BODY_LEAN = .4                          # the lean past a pillar or bar the body is also judged at (this project's lean)
# enemyType -> (height m, half width m, centred). Heights are the stock models' (docs/packs.md, "Bases, bones and
# proportions": the one-hit henchman 1.9 m, the two-hit, four-hit and shield bases 2.0 m). The half width is the
# one-hit henchman's shoulder joint, 0.22 m out; the taller bases are scaled by height from it (the repo gives
# their height, not their width). The rider (2.1 m, 0.45 m) is gunkata/body/eyes.py's rider; a flying bomb is drawn
# 0.5 m across, centred on its position. Turrets and anything unknown are measured as the one-hit henchman.
BODY_SIZE = {"Normal": (1.9, .22, False), "Tough": (2.0, .23, False), "ChuckNorris": (2.0, .23, False),
             "Shield": (2.0, .23, False), "Mounted Enemy": (2.1, .45, False), "FlyingBomb": (.5, .25, True)}


def body_points(enemy_type, feet, eye):
    """The BODY_COLUMNS x BODY_ROWS points of an enemy with his feet at `feet`, across the line of sight from `eye`:
    from 0.1 m above the feet to 0.2 m under the top of his head (0.1 to 1.7 m for the one-hit henchman)."""
    height, half, centred = BODY_SIZE.get(enemy_type, BODY_SIZE["Normal"])
    feet = np.asarray(feet, float)
    look = feet[[0, 2]] - np.asarray(eye, float)[[0, 2]]
    norm = float(np.linalg.norm(look))
    side = np.array([look[1], 0, -look[0]]) / norm if norm > 1e-6 else np.array([1.0, 0, 0])
    ups = np.linspace(-.4 * height, .4 * height, BODY_ROWS) if centred else np.linspace(.1, height - .2, BODY_ROWS)
    across = np.linspace(-half, half, BODY_COLUMNS)
    return np.array([feet + side * x + (0, y, 0) for y in ups for x in across])


def body_measure(cast, items, eye_y=EYE_Y):
    """The body share of each enemy in `items` ((enemy_type, feet, seconds) each), from the upright eye at that
    moment. `cast(origins, ends, seconds)` -> per ray the name of the nearest solid thing that stops it, or None:
    the two checks pass their own ray caster (GeometryIndex.blockers here, eyes.World.cast there).

    -> one dict per item: share (0-1, two decimals), hidden_by (the things that stop rays, most first), and lean:
    when every stopped ray is stopped by one of the game's pillars or bars (or its shell) and the share is under
    BODY_WARN, the best share from the eye leaned BODY_LEAN m either way (the lean the obstacle asks for, as the
    'acceptable' class above); else None."""
    def shares(shift, chosen):
        origins, ends, times = [], [], []
        for i in chosen:
            enemy_type, feet, at = items[i]
            eye = np.array([shift, eye_y, at * WORLD_SPEED])
            for point in body_points(enemy_type, feet, eye):
                origins.append(eye)
                ends.append(point)
                times.append(at)
        names = list(cast(np.array(origins), np.array(ends), np.array(times))) if origins else []
        per = BODY_COLUMNS * BODY_ROWS
        return {i: names[k * per:(k + 1) * per] for k, i in enumerate(chosen)}

    upright = shares(0.0, list(range(len(items))))
    out = []
    for i in range(len(items)):
        stopped = Counter(name for name in upright[i] if name)
        share = round(1 - sum(stopped.values()) / (BODY_COLUMNS * BODY_ROWS), 2)
        out.append({"share": share, "hidden_by": [name for name, _ in stopped.most_common(3)], "lean": None})
    leaning = [i for i, row in enumerate(out)
               if row["share"] < BODY_WARN and row["hidden_by"] and all(is_obstacle(n) for n in row["hidden_by"])]
    if leaning:
        sides = [shares(shift, leaning) for shift in (-BODY_LEAN, BODY_LEAN)]
        for i in leaning:
            out[i]["lean"] = max(round(1 - sum(bool(n) for n in side[i]) / (BODY_COLUMNS * BODY_ROWS), 2)
                                 for side in sides)
    return out


def body_findings(appear, due):
    """(verdict, text) pairs for an enemy's body share (body_measure's dicts) at appearance and when due (None:
    that moment not measured). Partly hidden at appearance is normal in the built-in levels, so appearance alone is
    never MUST FIX. A share stopped only by the game's obstacles is judged at its best lean, as the 'acceptable'
    class judges the rays to the torso and head."""
    found = []

    def judged(row):
        share = row["share"]
        return max(share, row["lean"]) if row.get("lean") is not None else share

    if due is not None:
        share, best = due["share"], judged(due)
        what = ", ".join(due["hidden_by"]) or "-"
        lean = f"; {best:.0%} with a {BODY_LEAN:g} m lean past the obstacle" if best > share else ""
        if best < BODY_MUST_FIX:
            found.append((MUST_FIX, f"body: {share:.0%} of him visible when due (under {BODY_MUST_FIX:.0%}), "
                                    f"hidden by {what}{lean}"))
        elif best < BODY_WARN:
            found.append((WARN, f"body: {share:.0%} of him visible when due (under {BODY_WARN:.0%}), "
                                f"hidden by {what}{lean}"))
        elif share < BODY_WARN:
            found.append((ACCEPTABLE, f"body: {share:.0%} of him visible when due upright, behind {what}{lean}"))
    if appear is not None and judged(appear) < BODY_MUST_FIX and not (due is not None and judged(due) < BODY_MUST_FIX):
        found.append((WARN, f"body: {appear['share']:.0%} of him visible when he appears (under "
                            f"{BODY_MUST_FIX:.0%}), hidden by {', '.join(appear['hidden_by']) or '-'}"))
    return found


@dataclass
class MeshBatch:
    name: str
    origin: np.ndarray
    edges_u: np.ndarray
    edges_v: np.ndarray
    lows: np.ndarray
    highs: np.ndarray
    lower: np.ndarray
    upper: np.ndarray

    @classmethod
    def from_faces(cls, name, faces):
        origins = faces[:, 0]
        lows, highs = faces.min(axis=1), faces.max(axis=1)
        return cls(name, origins, faces[:, 1] - origins, faces[:, 2] - origins,
                   lows, highs, lows.min(axis=0), highs.max(axis=0))

    def intersect(self, origin, direction, length, ray_min, ray_max, margin):
        """Nearest double-sided triangle hit, using world distance along the ray."""
        if np.any(self.lower > ray_max) or np.any(self.upper < ray_min):
            return None
        candidates = np.all(self.lows <= ray_max, axis=1) & np.all(self.highs >= ray_min, axis=1)
        ids = np.flatnonzero(candidates)
        if not ids.size:
            return None
        u, v = self.edges_u[ids], self.edges_v[ids]
        cross = np.cross(direction, v)
        det = np.einsum("ij,ij->i", u, cross)
        valid = np.abs(det) > 1e-9
        if not valid.any():
            return None
        u, v, cross = u[valid], v[valid], cross[valid]
        diff = origin - self.origin[ids[valid]]
        inverse = 1 / det[valid]
        first = np.einsum("ij,ij->i", diff, cross) * inverse
        q = np.cross(diff, u)
        second = (q @ direction) * inverse
        distances = np.einsum("ij,ij->i", v, q) * inverse
        keep = ((first >= -1e-7) & (second >= -1e-7) & (first + second <= 1 + 1e-7)
                & (distances > margin) & (distances < length - margin))
        return float(distances[keep].min()) if keep.any() else None


class GeometryIndex:
    def __init__(self, scene, glass_solid=False):
        self.static = defaultdict(list)
        self.glass_solid = glass_solid
        self.animated_scene = copy(scene)
        self.animated_scene.world = []
        self.animated_scene.placements = [item for item in scene.placements if item[4]]
        for faces, _, name in scene.world:
            self.store(MeshBatch.from_faces(name, faces))
        for name, center, transform, node, scripts, windows in scene.placements:
            if scripts:
                continue
            # A see-through material (a pack's glass or additive light) hides nothing: the eye passes through it.
            geometry = [faces for faces, material in transformed(node, transform, {})
                        if faces.size and (glass_solid or not see_through(material))]
            if geometry:
                self.store(MeshBatch.from_faces(name, np.concatenate(geometry)), center[2], windows)
        # A scene with no shells shows the game's own pillars and bars (Castle stone, say). They
        # hide enemies as well as any wall does, so they stand here at collider size.
        if not any(name.startswith('Shell') for name, *_ in scene.placements):
            for row in getattr(scene, 'beat_data', ()):
                z = float(row['time']) * WORLD_SPEED + .5
                for obstacle in (*row.get('obstacles', ()), *row.get('dynamicObstacles', ())):
                    faces = np.concatenate([np.asarray(Scene._box(lo, hi))
                                            for lo, hi in Scene.collider_boxes(obstacle, z)])
                    self.store(MeshBatch.from_faces('Obstacle' + obstacle['type'], faces))

    def store(self, batch, prop_z=None, windows=None):
        for cell in range(floor(batch.lower[2] / SLICE), floor(batch.upper[2] / SLICE) + 1):
            self.static[cell].append((batch, prop_z, windows))

    @lru_cache(maxsize=32)
    def moving(self, at, reference_z):
        grouped = defaultdict(list)
        for faces, material, name in self.animated_scene.geometry(at, reference_z):
            if faces.size and (self.glass_solid or not see_through(material)):
                grouped[name].append(faces)
        return tuple(MeshBatch.from_faces(name, np.concatenate(faces))
                     for name, faces in grouped.items())

    def between(self, origin, goal, at, view_z, *, margin=.02):
        delta = goal - origin
        length = float(np.linalg.norm(delta))
        if length <= margin * 2:
            return None
        direction = delta / length
        ray_min, ray_max = np.minimum(origin, goal) - 1e-6, np.maximum(origin, goal) + 1e-6
        view_slice = floor(view_z / SLICE)
        checked = set()
        nearest = None

        def inspect(batch):
            nonlocal nearest
            if id(batch) in checked:
                return
            checked.add(id(batch))
            distance = batch.intersect(origin, direction, length, ray_min, ray_max, margin)
            if distance is not None and (nearest is None or distance < nearest[0]):
                nearest = (distance, batch.name, (float(batch.lower[0]) + float(batch.upper[0])) / 2)

        for cell in range(floor(ray_min[2] / SLICE), floor(ray_max[2] / SLICE) + 1):
            for batch, prop_z, windows in self.static.get(cell, ()):
                if prop_z is None or (abs(prop_z - view_z) <= 225 and
                                     any(lo <= view_slice <= hi for lo, hi in windows)):
                    inspect(batch)
        for batch in self.moving(at, view_z):
            inspect(batch)
        if nearest is None:
            return None
        distance, name, middle = nearest
        intersection = origin + direction * distance
        # `middle` is the sideways centre of the thing hit: which half of the lane a pillar stands on.
        return {"object": name, "distance": round(distance, 3),
                "point": np.round(intersection, 3).tolist(), "middle": round(middle, 3)}

    def blockers(self, origins, ends, times):
        """Per ray origins[i] -> ends[i] at times[i], seen from origins[i]: the name of the nearest solid thing that
        stops it, or None (the caster body_measure takes)."""
        hits = (self.between(o, e, float(t), float(o[2])) for o, e, t in zip(origins, ends, times))
        return [hit["object"] if hit else None for hit in hits]


def _landmark_names(group):
    labels = [label for label in group.get("label", "").split(" / ") if label]
    if not labels:
        return {}
    exact, center = [], []
    for i, target in enumerate(group["targets"]):
        if tuple(values(target["placement"])) != (0, 0):
            continue
        position = values(target["enemyOffset"])
        # Gunkata's default facing quaternion is a half-turn around Y. If an
        # authored mark happens to serialize exactly that default, it is the
        # best remaining center-grid candidate.
        floor_y = min(abs(position[1]), abs(position[1] + .55))
        customary_facing = (np.allclose(position[3:], ZERO_ROTATION, atol=1e-6) or
                            np.allclose(position[3:], -np.array(ZERO_ROTATION), atol=1e-6))
        if abs(position[0]) + floor_y + abs(position[2]) > 1e-6 or not customary_facing:
            exact.append(i)
        else:
            center.append(i)
    candidates = sorted((exact + center)[:len(labels)])
    if len(candidates) != len(labels):
        raise ValueError(f'{group["time"]}s has landmark labels without matching center-grid targets.')
    return dict(zip(candidates, labels))


def _visibility(geometry, feet, at, view_z, eye_y, lean):
    views = {}
    for name, eye_x in (("left", lean - IPD/2), ("right", lean + IPD/2)):
        eye = np.array([eye_x, eye_y, view_z])
        views[name] = {
            key: geometry.between(eye, feet + (0, height, 0), at, view_z)
            for key, height in BODY_POINTS.items()
        }
    return views


def _severity(eyes):
    hits = [hit for eye in eyes.values() for hit in eye.values()]
    return "blocked" if all(hits) else "partial" if any(hits) else "clear"


def is_obstacle(name):
    """Whether a blocker is one of the game's pillars or bars: its shell, or its collider in a scene with none."""
    return name.startswith(("Shell", "Obstacle"))


def identity(target, at, tempo):
    """Who an enemy is in the chart's own terms, as far as the ZIP says.

    `written` is the time the token was written on: chartkit moves a pop-in a whole number of beats
    early (never less than half a second), so its row is before its beat. The ZIP carries neither
    section names nor the grid's offset, so there is no bar number and no section.
    """
    column, row = (int(v) for v in values(target["placement"]))
    offset = values(target["enemyOffset"])
    kind, sequence = target["enemyType"], target["enemySequence"]
    letter = KIND_LETTERS.get(kind, "?")
    written = at
    if sequence.startswith(POP_IN):
        beat = 60 / tempo
        written = at + max(1, ceil(.5 / beat - .05)) * beat
    short = SEQUENCE_NAMES.get(sequence, sequence)
    if letter == "s":
        token = {0: "s0", -.5: "s-", .5: "s+", -.8: "s--", .8: "s++"}.get(round(float(offset[0]), 2), "s?")
    elif letter == "m":
        token = "m-" if offset[0] < 0 else "m+"
    elif letter == "b":
        # chartkit writes a bomb in column 0 and puts its lane (half a metre each) in the offset.
        # A bomb in another grid column is the token's old meaning (3 m out): named by its column.
        lane = (STEP_X * column + float(offset[0])) / .5
        token = (f"b{column:+d} (grid column, x={STEP_X * column + float(offset[0]):g})" if column
                 else f"b{round(lane):+d}".replace("+0", "0") if abs(lane - round(lane)) < 1e-6
                 else f"b (x={float(offset[0]):g})")
    else:
        token = (letter + {"Near": "N", "Far": "F"}.get(target["distance"], "")
                 + f"{column:+d}".replace("+0", "0") + ("^" * row if row > 0 else "v" * -row))
        expected = "bs" if row and letter in "ntc" else DEFAULT_SEQUENCE.get(letter, "def")
        # A raised enemy with a vertical offset or a floor enemy moved off its grid point came from Chart.foe.
        if any(abs(v) > 1e-6 for v in offset[:3]):
            token += " (" + ", ".join(f"d{axis}={round(float(v), 2):g}" for axis, v in zip("xyz", offset[:3]) if abs(v) > 1e-6) + ")"
        if short != expected:
            token = token.replace(" (", f":{short} (", 1) if " (" in token else f"{token}:{short}"
    if letter in "sbm" and short != DEFAULT_SEQUENCE[letter]:
        token += f":{short}"
    return {"written": round(written, 5), "token": token, "column": column, "row": row,
            "x": round(STEP_X * column + float(offset[0]), 3), "height": round(STEP_Y * row + float(offset[1]), 3),
            "sequence": sequence}


def _run_in(scene, geometry, target, at, foot, facing, eye_y):
    """A runner that starts where the player cannot see it, or None.

    A run-in sequence spawns the enemy `lead` seconds before its row's time, back along its own
    facing: five metres for the default sequence, out to the side unless the chart was built
    with side_entry=False. In a street narrower than that the start is inside a building, and
    the enemy seems to appear on arrival. The start is flagged when scenery (not one of the
    game's obstacles) stops all four rays from the upright eyes at the moment it spawns.
    """
    if target["enemyType"] in ("Mounted Enemy", "FlyingBomb"):
        return None
    name = target["enemySequence"]
    lead = getattr(scene, "target_leads", {}).get(name, 0.0)
    moves = getattr(scene, "target_moves", {}).get(name, ())
    if not lead or not moves:
        return None
    start = foot + facing @ (pose(moves, 0) - pose(moves, lead))
    if np.hypot(start[0] - foot[0], start[2] - foot[2]) < RUN_IN_MINIMUM:
        return None
    spawned = max(0.0, at - lead)
    eyes = _visibility(geometry, start, spawned, spawned * WORLD_SPEED, eye_y, 0)
    blockers = Counter(hit["object"] for eye in eyes.values() for hit in eye.values() if hit)
    if _severity(eyes) != "blocked" or all(is_obstacle(name) for name in blockers):
        return None
    return {"start": np.round(start, 3).tolist(), "spawned": round(spawned, 5), "lead": round(lead, 3),
            "objects": sorted(name for name in blockers if not is_obstacle(name))}


def _dodge_allowances():
    """Due times (s, 2 decimals) of a level's designed dodge allowances: shots placed near a lean or a duck to be seen
    from the dodging pose. Read from the JSON list named by GUNKATA_DODGE_ALLOW (rows with a 't'); empty without it."""
    import os
    path = os.environ.get("GUNKATA_DODGE_ALLOW")
    if not path:
        return set()
    return {round(float(row["t"]), 2) for row in json.loads(Path(path).read_text())}


def _judge(result, lean):
    """Sort one sample into findings: (verdict, text) pairs. Nothing for an enemy in plain view."""
    found = []
    pose = result.get("pose")
    if pose and result["visibility"] != "clear" and pose["visibility"] == "clear":
        found.append((ACCEPTABLE, f"designed dodge allowance: seen from the dodging pose (lean {pose['lean']:+.2f} m, "
                                  f"eye {pose['height']:.2f} m)"))
        if "support" in result and not result["support"]:
            found.append((MUST_FIX, "floating: no surface at feet"))
        return found
    if result["visibility"] != "clear":
        hits = [hit for eye in result["eyes"].values() for hit in eye.values() if hit]
        counts = Counter(hit["object"] for hit in hits)
        via = ", ".join(f"{name} [{count}/4 rays]" for name, count in counts.items())
        middle = sum(hit["middle"] for hit in hits) / len(hits)
        clear = [side for side, view in (result.get("lean") or {}).items() if view["visibility"] == "clear"]
        # The lean a pillar asks for is the one away from it. A bar or a centre pillar allows either.
        away = [side for side in clear if (middle > -.1 if side == "left" else middle < .1)]
        obstacle = all(is_obstacle(name) for name in counts)
        # The simulator's player (preview_scene.Scene.player) is already leaning this way past a pillar.
        leaning = result.get("player_lean", 0)
        mid_lean = [side for side in away if (leaning <= -.1 if side == "left" else leaning >= .1)]
        if result["visibility"] == "blocked" and obstacle and mid_lean:
            found.append((ACCEPTABLE, f"behind the pillar the player is leaning {mid_lean[0]} to pass, "
                                      f"and that lean shows it: {via}"))
        elif result["visibility"] == "blocked":
            note = (f"; a {' or '.join(clear)} lean uncovers it, but upright the player sees none of it"
                    if clear else "")
            found.append((MUST_FIX, f"hidden by {via}{note}"))
        elif away and obstacle:
            found.append((ACCEPTABLE, f"partly behind an obstacle, clear with a {' or '.join(away)} lean: {via}"))
        # R020: partially hidden pop-ins may emerge at appearance, but must be visible when due.
        elif result.get("moment") == "appears" and not obstacle:
            found.append(("emerges", f"partly hidden by scenery: {via}"))
        elif clear:
            why = "that lean is toward the obstacle" if obstacle else "it is scenery, which asks for no lean"
            found.append((MUST_FIX, f"partly hidden by {via}; a {' or '.join(clear)} lean uncovers it, but {why}"))
        elif lean:
            found.append((MUST_FIX, f"partly hidden by {via}; no lean of {lean:g} m uncovers it"))
        else:
            found.append((MUST_FIX, f"partly hidden by {via}; rerun with --lean 0.4 to see whether a lean uncovers it"))
    if "support" in result and not result["support"]:
        found.append((MUST_FIX, "floating: no surface at feet"))
    return found


def check(package, *, marked_only=False, eye_y=1.65, later=.5, lean=0, depth=None,
          geometry=None, difficulty=None):
    package = Path(package)
    scene = Scene(package, encounters=True, difficulty=difficulty)
    geometry = geometry or GeometryIndex(scene)
    depth = depth or BAND_DEPTH
    tempo = float(scene.level.get("tempo") or 120)
    targets = []
    allowed = _dodge_allowances()
    for group in scene.beat_data:
        at = float(group["time"])
        landmark_names = _landmark_names(group)
        for index, target in enumerate(group["targets"]):
            landmark = landmark_names.get(index)
            if marked_only and not landmark:
                continue
            initial, orientation = target_position(target, at, depth)
            posed = bool(allowed) and round(identity(target, at, tempo)["written"], 2) in allowed
            tests = []
            delays = [0, later]
            if posed and "NoFire" in target["enemySequence"] and not target["enemySequence"].startswith(POP_IN):
                delays = [0]    # a designed dodge allowance who never fires: seen when due; there is no fire moment
            if target["enemySequence"].startswith(POP_IN):
                beat = 60 / tempo
                due = max(1, ceil(.5 / beat - .05)) * beat
                if due > later + 1e-6:
                    delays.append(due)
            for delay in delays:
                now = min(scene.duration, at + delay)
                view_z = now * WORLD_SPEED
                # The cue is the moment the enemy reaches its action point, so it stands there from then on.
                foot = initial
                eyes = _visibility(geometry, foot, now, view_z, eye_y, 0)
                result = {
                    "moment": "appears" if delay == 0 and target["enemySequence"].startswith(POP_IN) else "due",
                    "at": round(now, 5), "feet": np.round(foot, 3).tolist(), "visibility": _severity(eyes),
                    "eyes": eyes,
                }
                if lean:
                    result["lean"] = {}
                    for side, x in (("left", -lean), ("right", lean)):
                        extra = _visibility(geometry, foot, now, view_z, eye_y, x)
                        result["lean"][side] = {"visibility": _severity(extra), "eyes": extra}
                # Riders and flying bombs are meant to be off the ground.
                if target["enemyType"] not in ("Mounted Enemy", "FlyingBomb"):
                    result["support"] = geometry.between(foot + (0, .16, 0), foot - (0, .20, 0),
                                                         now, view_z, margin=.001)
                result["player_lean"] = round(float(scene.player(now, eye_y)[0]), 3)
                if posed:
                    pose_lean, pose_height = scene.player(now, eye_y)
                    result["pose"] = {"lean": float(pose_lean), "height": float(pose_height), "visibility": _severity(
                        _visibility(geometry, foot, now, view_z, pose_height, pose_lean))}
                result["findings"] = [list(item) for item in _judge(result, lean)]
                tests.append(result)
            run_in = _run_in(scene, geometry, target, at, initial, orientation, eye_y)
            verdicts = {verdict for test in tests for verdict, _ in test["findings"]}
            who = identity(target, at, tempo)
            # The body share (body_measure): at a pop-in's appearance and when due (the time it was written on).
            # Anything else stands at its spot from its row's time, which is when it is due.
            due_at = min(scene.duration, who["written"])
            moments = ([("appears", at)] if target["enemySequence"].startswith(POP_IN) and due_at - at > 1e-6
                       else []) + [("due", due_at)]
            measured = dict(zip((key for key, _ in moments),
                                body_measure(geometry.blockers, [(target["enemyType"], initial, t) for _, t in moments],
                                             eye_y)))
            if posed:
                # a designed dodge allowance: the body share from the dodging pose (squat height) when due, if better
                ducked = body_measure(geometry.blockers, [(target["enemyType"], initial, due_at)],
                                      float(scene.player(due_at, eye_y)[1]))[0]
                if ducked["share"] > measured["due"]["share"]:
                    measured["due"] = ducked
            body = {"appear": measured.get("appears", {}).get("share"), "due": measured["due"]["share"],
                    "at": round(due_at, 5), "measured": measured,
                    "findings": [list(item) for item in body_findings(measured.get("appears"), measured["due"])]}
            body_verdicts = {verdict for verdict, _ in body["findings"]}
            body["verdict"] = (MUST_FIX if MUST_FIX in body_verdicts else WARN if WARN in body_verdicts
                               else ACCEPTABLE if body_verdicts else "clear")
            targets.append({
                "time": at, "index": index, "landmark": landmark, "enemy": target["enemyType"],
                "distance": target["distance"], **who, "tests": tests,
                "run_in": run_in, "body": body,
                "verdict": MUST_FIX if MUST_FIX in verdicts else ACCEPTABLE if verdicts else "clear",
            })

    totals = Counter(test["visibility"] for row in targets for test in row["tests"])
    verdicts = Counter(row["verdict"] for row in targets)
    body_verdicts = Counter(row["body"]["verdict"] for row in targets)
    return {
        "scene": scene.level["sceneDisplayName"], "archive": str(package),
        "desktop_estimate": {"speed": WORLD_SPEED, "eye_height": eye_y, "ipd": IPD,
                             "distance_bands": depth, "unmarked_steps": [STEP_X, STEP_Y],
                             "later": later, "lean": lean},
        "target_count": len(targets), "landmarks": sum(bool(r["landmark"]) for r in targets),
        "view_counts": dict(sorted(totals.items())),
        "must_fix": verdicts[MUST_FIX], "acceptable": verdicts[ACCEPTABLE],
        "body_must_fix": body_verdicts[MUST_FIX], "body_warn": body_verdicts[WARN],
        "run_ins": sum(bool(row["run_in"]) for row in targets), "targets": targets,
    }


def check_stands(package, stands, *, eye_y=1.65, lean=.4, glass_solid=True):
    """Stands with no chart (a world built before its enemies): each stand is {label, x, y, z, appear, due}, in
    world metres and seconds; `fires` (seconds, optional) is its first shot. Its chest and head are tested from both
    eyes, upright and leaning `lean` either way, at the moment it appears, half a second before its beat and on its
    beat, against every static and moving part of the level (see-through materials too, with `glass_solid`).
    -> one row per stand: the share of the eight body points seen at each moment, upright and best lean, and what
    hides it."""
    scene = Scene(Path(package), encounters=True)
    geometry = GeometryIndex(scene, glass_solid=glass_solid)
    rows = []
    for stand in stands:
        feet = np.array([stand["x"], stand["y"], stand["z"]], float)
        moments = {"appear": stand["appear"], "due-0.5": stand["due"] - .5, "due": stand["due"]}
        if stand.get("fires") is not None:
            moments["fire-0.5"] = stand["fires"] - .5
        result = {"label": stand.get("label", ""), "feet": feet.tolist(), "moments": {}}
        for key, at in moments.items():
            at = max(0.0, at)
            view_z = at * WORLD_SPEED
            seen = {}
            blockers = Counter()
            for name, shift in (("upright", 0.0), ("left", -lean), ("right", lean)):
                eyes = _visibility(geometry, feet, at, view_z, eye_y, shift)
                hits = [hit for eye in eyes.values() for hit in eye.values()]
                seen[name] = round(1 - sum(1 for hit in hits if hit) / len(hits), 2)
                blockers.update(hit["object"] for hit in hits if hit)
            result["moments"][key] = {"upright": seen["upright"], "best": max(seen.values()),
                                      "hidden_by": [name for name, _ in blockers.most_common(3)]}
        rows.append(result)
    return rows


LEGEND = """\
Each enemy is checked at its row's time and half a second later; pop-ins are also checked when due if later.
  MUST FIX    hidden: the upright player sees none of it, even where a lean would uncover it.
              partly hidden: something is in the way that no lean, or no lean the lane asks for, clears.
              floating: no surface at feet (riders and flying bombs are not checked).
              body: under 50 % of his body visible when due (15 points over his width and height, one
              upright eye 1.65 m up on the lane): a head over a lip or a man clipped by his doorway.
  WARN        body: under 70 % visible when due, or under 50 % when a pop-in appears. Behind a pillar or bar
              the body is judged at a 0.4 m lean past it.
  emerges    partly hidden by scenery at a pop-in's appearance; check it is visible when due.
  acceptable  partly behind a pillar or bar and clear with the lean away from it, or behind the pillar
              the player is leaning past at that moment: the enemy on the open side of a pillar
              (docs/charting.md). Needs --lean; 0.4 is what this project uses.
  RUN-IN      a runner starts where scenery hides it, so it seems to appear on arrival. Fix it unless
              the scenery is a door or a breach staged for that entrance: use a nearer column, move the
              scenery back, or build the chart with side_entry=False (docs/charting.md, lane width).
A level passes when it has no MUST FIX line and every RUN-IN line has been looked at.
The ZIP holds no section names or bar numbers: each line gives the time the enemy was written on in
the chart, its token, kind, column, height, range and sequence."""


def describe(report):
    """The printed lines for one scene: a summary, then one line per finding in time order."""
    lines = []
    for target in sorted(report["targets"], key=lambda row: (row["written"], row["time"], row["index"])):
        body = target.get("body") or {"findings": [], "verdict": "clear"}
        if target["verdict"] == "clear" and not target["run_in"] and body["verdict"] == "clear":
            continue
        column = f'{target["column"]:+d}'.replace("+0", "0")
        up = f', {target["height"]:g} m up' if target["height"] > .05 else ""
        who = (f'{target["written"]:7.2f}s {target["token"]} ({target["enemy"]}, column {column}{up}, '
               f'{target["distance"]}, {target["sequence"]}')
        if target["landmark"]:
            who += f', "{target["landmark"]}"'
        if abs(target["written"] - target["time"]) > 1e-6:
            who += f'; appears {target["time"]:.2f}s'
        who += ")"
        seen = set()
        for result in target["tests"]:
            for verdict, text in result["findings"]:
                if (verdict, text) in seen:        # the same finding half a second later adds nothing
                    continue
                seen.add((verdict, text))
                lines.append(f'{verdict:<10} {who} {result["moment"]} at {result["at"]:.2f}s: {text}')
        if body["findings"]:
            shares = (f'appears {body["appear"]:.0%}, ' if body.get("appear") is not None else "") + \
                f'due {body["due"]:.0%} at {body["at"]:.2f}s'
            for verdict, text in body["findings"]:
                lines.append(f'{verdict:<10} {who} {text} [{shares}]')
        if target["run_in"]:
            run = target["run_in"]
            lines.append(f'{"RUN-IN":<10} {who} starts at x {run["start"][0]:+.1f} m, {run["lead"]:g} s before it arrives, '
                         f'hidden by {", ".join(run["objects"])}')
    views = ", ".join(f"{value} {key}" for key, value in report["view_counts"].items())
    head = (f'{report["scene"]} | {report["target_count"]} enemies ({report["landmarks"]} named) | '
            f'{report["must_fix"]} must fix, {report["acceptable"]} acceptable, '
            f'{report["target_count"] - report["must_fix"] - report["acceptable"]} clear; '
            f'{report["run_ins"]} run-ins to check | '
            f'body: {report.get("body_must_fix", 0)} must fix, {report.get("body_warn", 0)} warn | '
            f'samples (upright): {views}')
    return [head, *lines]


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("package", nargs="+", type=Path)
    parser.add_argument("--marked-only", action="store_true", help="Check authored landmark cues only.")
    parser.add_argument("--eye-height", type=float, default=1.65)
    parser.add_argument("--later", type=float, default=.5, help="Second sample in seconds after spawn.")
    parser.add_argument("--lean", type=float, default=0, help="Also try this sideways shift of the head in both directions, in metres (use 0.4).")
    parser.add_argument("--difficulty", choices=("Easy", "Normal", "Hard"), help="Choose the chart to check.")
    parser.add_argument("--depths", nargs=3, type=float, default=list(BAND_DEPTH.values()),
                        metavar=("NEAR", "MIDDLE", "FAR"),
                        help="Range bands in metres (default: the game's 4, 12, 24).")
    parser.add_argument("--json", action="store_true", help="Print detailed JSON to stdout.")
    parser.add_argument("--stands", type=Path, help="Check these stands (a JSON list of {label, x, y, z, appear, due, "
                        "fires}) instead of the chart's enemies: for a world built before its enemies. See-through "
                        "materials count as solid. Prints JSON.")
    args = parser.parse_args()
    if args.stands:
        stands = json.loads(args.stands.read_text())
        print(json.dumps([check_stands(item, stands, eye_y=args.eye_height, lean=args.lean or .4)
                          for item in args.package], indent=1))
        return 0
    if not (0 < args.eye_height < 4 and 0 < args.later <= 5 and 0 <= args.lean <= 3
            and 0 < args.depths[0] < args.depths[1] < args.depths[2] < 200):
        parser.error("Choose a 0–4 unit eye height, a delay up to 5s, a lean up to 3 units, and increasing depths.")
    reports = [check(item, marked_only=args.marked_only, eye_y=args.eye_height, later=args.later,
                     lean=args.lean, depth=dict(zip(BAND_DEPTH, args.depths)),
                     difficulty=args.difficulty) for item in args.package]
    if args.json:
        print(json.dumps(reports, indent=2, allow_nan=False))
    else:
        print("Desktop sightline estimate from the ZIP's own geometry. It has not been checked against a headset.")
        print(LEGEND)
        if not args.lean:
            print("No --lean given: nothing can be judged acceptable, and partly hidden enemies at their due time are listed as MUST FIX.")
        for report in reports:
            print()
            print("\n".join(describe(report)))
    return 1 if any(report["must_fix"] or report["body_must_fix"] for report in reports) else 0


if __name__ == "__main__":
    raise SystemExit(main())
