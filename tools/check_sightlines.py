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
MUST_FIX, ACCEPTABLE = "MUST FIX", "acceptable"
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
    def __init__(self, scene):
        self.static = defaultdict(list)
        self.animated_scene = copy(scene)
        self.animated_scene.world = []
        self.animated_scene.placements = [item for item in scene.placements if item[4]]
        for faces, _, name in scene.world:
            self.store(MeshBatch.from_faces(name, faces))
        for name, center, transform, node, scripts, windows in scene.placements:
            if scripts:
                continue
            # A see-through material (a pack's glass or additive light) hides nothing: the eye passes through it.
            geometry = [faces for faces, material in transformed(node, transform, {}) if faces.size and not see_through(material)]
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
            if faces.size and not see_through(material):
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


def _judge(result, lean):
    """Sort one sample into findings: (verdict, text) pairs. Nothing for an enemy in plain view."""
    found = []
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
    for group in scene.beat_data:
        at = float(group["time"])
        landmark_names = _landmark_names(group)
        for index, target in enumerate(group["targets"]):
            landmark = landmark_names.get(index)
            if marked_only and not landmark:
                continue
            initial, orientation = target_position(target, at, depth)
            tests = []
            for delay in (0, later):
                now = min(scene.duration, at + delay)
                view_z = now * WORLD_SPEED
                # The cue is the moment the enemy reaches its action point, so it stands there from then on.
                foot = initial
                eyes = _visibility(geometry, foot, now, view_z, eye_y, 0)
                result = {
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
                result["findings"] = [list(item) for item in _judge(result, lean)]
                tests.append(result)
            run_in = _run_in(scene, geometry, target, at, initial, orientation, eye_y)
            verdicts = {verdict for test in tests for verdict, _ in test["findings"]}
            targets.append({
                "time": at, "index": index, "landmark": landmark, "enemy": target["enemyType"],
                "distance": target["distance"], **identity(target, at, tempo), "tests": tests,
                "run_in": run_in,
                "verdict": MUST_FIX if MUST_FIX in verdicts else ACCEPTABLE if verdicts else "clear",
            })

    totals = Counter(test["visibility"] for row in targets for test in row["tests"])
    verdicts = Counter(row["verdict"] for row in targets)
    return {
        "scene": scene.level["sceneDisplayName"], "archive": str(package),
        "desktop_estimate": {"speed": WORLD_SPEED, "eye_height": eye_y, "ipd": IPD,
                             "distance_bands": depth, "unmarked_steps": [STEP_X, STEP_Y],
                             "later": later, "lean": lean},
        "target_count": len(targets), "landmarks": sum(bool(r["landmark"]) for r in targets),
        "view_counts": dict(sorted(totals.items())),
        "must_fix": verdicts[MUST_FIX], "acceptable": verdicts[ACCEPTABLE],
        "run_ins": sum(bool(row["run_in"]) for row in targets), "targets": targets,
    }


LEGEND = """\
Each enemy is checked at its row's time (a pop-in appears, a runner arrives) and half a second later.
  MUST FIX    hidden: the upright player sees none of it, even where a lean would uncover it.
              partly hidden: something is in the way that no lean, or no lean the lane asks for, clears.
              floating: no surface at feet (riders and flying bombs are not checked).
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
        if target["verdict"] == "clear" and not target["run_in"]:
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
                lines.append(f'{verdict:<10} {who} seen at {result["at"]:.2f}s: {text}')
        if target["run_in"]:
            run = target["run_in"]
            lines.append(f'{"RUN-IN":<10} {who} starts at x {run["start"][0]:+.1f} m, {run["lead"]:g} s before it arrives, '
                         f'hidden by {", ".join(run["objects"])}')
    views = ", ".join(f"{value} {key}" for key, value in report["view_counts"].items())
    head = (f'{report["scene"]} | {report["target_count"]} enemies ({report["landmarks"]} named) | '
            f'{report["must_fix"]} must fix, {report["acceptable"]} acceptable, '
            f'{report["target_count"] - report["must_fix"] - report["acceptable"]} clear; '
            f'{report["run_ins"]} run-ins to check | '
            f'samples (two an enemy, upright): {views}')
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
    args = parser.parse_args()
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
            print("No --lean given: nothing can be judged acceptable, and every partly hidden enemy is listed as MUST FIX.")
        for report in reports:
            print()
            print("\n".join(describe(report)))
    return 1 if any(report["must_fix"] for report in reports) else 0


if __name__ == "__main__":
    raise SystemExit(main())
