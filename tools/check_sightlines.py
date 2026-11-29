"""Estimate target visibility and footing from the actual geometry in a Gunkata ZIP."""
import argparse
from collections import Counter, defaultdict
from copy import copy
from dataclasses import dataclass
from functools import lru_cache
import json
from math import floor
from pathlib import Path

import numpy as np

if __package__:
    from .preview_scene import Scene, transformed
    from .target_pose import BAND_DEPTH, STEP_X, STEP_Y, WORLD_SPEED, pose, sequence_moves, target_position, values
else:
    from preview_scene import Scene, transformed
    from target_pose import BAND_DEPTH, STEP_X, STEP_Y, WORLD_SPEED, pose, sequence_moves, target_position, values
SLICE = 16
IPD = .064
BODY_POINTS = {"torso": 1.04, "head": 1.64}
ZERO_ROTATION = (0, 1, 0, 0)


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
            geometry = [faces for faces, _ in transformed(node, transform, {}) if faces.size]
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
        for faces, _, name in self.animated_scene.geometry(at, reference_z):
            if faces.size:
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
                nearest = (distance, batch.name)

        for cell in range(floor(ray_min[2] / SLICE), floor(ray_max[2] / SLICE) + 1):
            for batch, prop_z, windows in self.static.get(cell, ()):
                if prop_z is None or (abs(prop_z - view_z) <= 225 and
                                     any(lo <= view_slice <= hi for lo, hi in windows)):
                    inspect(batch)
        for batch in self.moving(at, view_z):
            inspect(batch)
        if nearest is None:
            return None
        distance, name = nearest
        intersection = origin + direction * distance
        return {"object": name, "distance": round(distance, 3),
                "point": np.round(intersection, 3).tolist()}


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


def check(package, *, marked_only=False, eye_y=1.65, later=.5, lean=0, depth=None,
          geometry=None, difficulty=None):
    package = Path(package)
    scene = Scene(package, difficulty=difficulty)
    geometry = geometry or GeometryIndex(scene)
    depth = depth or BAND_DEPTH
    moves = sequence_moves(package, scene.level.get("sequenceDictionary"))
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
                result["support"] = geometry.between(foot + (0, .16, 0), foot - (0, .20, 0),
                                                     now, view_z, margin=.001)
                tests.append(result)
            targets.append({
                "time": at, "index": index, "landmark": landmark, "enemy": target["enemyType"],
                "distance": target["distance"], "tests": tests,
            })

    totals = Counter(test["visibility"] for row in targets for test in row["tests"])
    return {
        "scene": scene.level["sceneDisplayName"], "archive": str(package),
        "desktop_estimate": {"speed": WORLD_SPEED, "eye_height": eye_y, "ipd": IPD,
                             "distance_bands": depth, "unmarked_steps": [STEP_X, STEP_Y],
                             "later": later, "lean": lean},
        "target_count": len(targets), "landmarks": sum(bool(r["landmark"]) for r in targets),
        "view_counts": dict(sorted(totals.items())), "targets": targets,
    }


def _describe(report):
    summary = " · ".join(f"{key} {value}" for key, value in report["view_counts"].items())
    print(f'{report["scene"]} | {report["target_count"]} targets ({report["landmarks"]} named) | {summary}')
    for target in report["targets"]:
        label = target["landmark"] or f'target {target["index"] + 1}'
        for result in target["tests"]:
            reason = []
            if result["visibility"] != "clear":
                ray_hits = Counter(hit["object"] for eye in result["eyes"].values()
                                   for hit in eye.values() if hit)
                reason.append(result["visibility"] + " via " +
                              ", ".join(f"{obj} [{count}/4]" for obj, count in ray_hits.items()))
            if "support" in result and not result["support"]:
                reason.append("no surface at feet")
            if not reason:
                continue
            if result.get("lean"):
                ways = [side for side, view in result["lean"].items() if view["visibility"] == "clear"]
                if ways and result["visibility"] != "clear":
                    reason.append("visible with " + " or ".join(ways) + " lean")
            print(f'{target["time"]:7.2f}s {label} at {result["at"]:.2f}s: ' + "; ".join(reason))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("package", nargs="+", type=Path)
    parser.add_argument("--marked-only", action="store_true", help="Check authored landmark cues only.")
    parser.add_argument("--eye-height", type=float, default=1.65)
    parser.add_argument("--later", type=float, default=.5, help="Second sample in seconds after spawn.")
    parser.add_argument("--lean", type=float, default=0, help="Also try this lateral shift in both directions.")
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
        print("Desktop sightline estimate. Distance bands, enemy rig and Quest playback need calibration.")
        for report in reports:
            _describe(report)


if __name__ == "__main__":
    main()
