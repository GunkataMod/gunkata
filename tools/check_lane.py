"""Check that the player never passes through solid scenery.

    python3 tools/check_lane.py "local-scenes/Name.zip"
    python3 tools/check_lane.py "local-scenes/Name.zip" --half-width 0.45 --y-low 0.15 --y-high 1.9

The player moves along +z at WORLD_SPEED (3 m/s) at x = 0. Their body is swept along the whole route as a box:
|x| <= --half-width (0.45), y from --y-low (0.15) to --y-high (1.9), and --depth (0.2 m) either side of the player
in z. Every triangle of static scenery (the world chunks and placed props), and of props with tweens posed at each
moment (every 0.1 s while a tween runs, once per constant stretch otherwise), is tested against it.

  MUST FIX lane   solid scenery enters the body box: the player passes through it.
  WARN lane       the same, but a moving part met for 1.5 s or more (it keeps pace with the player: a vehicle,
                  a platform), or only a see-through part (glass, additive), or only in the wider "brushes" band
                  (|x| <= --brush-width, 0.8 m: an elbow or a hand would meet it).

Left out on purpose: the game's own obstacles and the shells built round them (props whose name or whose model's
root starts with "Shell", and any triangle lying wholly inside an obstacle's collider box grown by 0.5 m at its charted
beat: a dressed obstacle's prop is named like any other prop, so this is how it is told apart), anything whose top is below --y-low (floors, roads,
carpets), anything above --y-high (ceilings, lintels). The game's obstacles are invisible colliders in the file and
are not scenery here.

What it cannot see: each triangle is tested exactly against the box, but a prop's collision in the game is its own
(unknown) collider, and a concave mesh is only as solid as its drawn triangles (a thin pane with a gap is open
there). It does not model the player's leans or squats, props that appear by a mechanism other than a tween, enemy
bodies, or a shell that is not named Shell. A prop outside its culling window is not counted.

The exit status is 1 while a MUST FIX remains.
"""
import argparse
from collections import defaultdict
import math
from pathlib import Path
import sys

import numpy as np

if __package__:
    from .preview_scene import Scene, euler_rotation, matrix, script_span, tween_values
    from .target_pose import WORLD_SPEED
else:
    from preview_scene import Scene, euler_rotation, matrix, script_span, tween_values
    from target_pose import WORLD_SPEED

MUST_FIX, WARN = "MUST FIX", "WARN"
SEE_THROUGH = ("livemat_glass_", "livemat_additive_")
STEP = .1                       # s between poses while a tween runs
START_GRACE = .5                # s: hits that end before this are the launch prop the player starts in
RIDE_SECONDS = 1.5              # a moving part met for this long travels with the player (a vehicle, a platform): WARN
MERGE_GAP = .6                  # s: hits on one node closer together than this are one line


def is_shell(name):
    return name.startswith("Shell")


def walk(node, parent, overrides, path):
    """Like preview_scene.transformed, but yields (node path, triangles, material, name of the root-most Shell or '')."""
    properties = node.transform
    place = overrides.get(("T", node.name), properties[:3])
    scale = overrides.get(("S", node.name), properties[7:])
    local = matrix(place, properties[3:7], scale)
    if (angles := overrides.get(("R", node.name))) is not None:
        local[:3, :3] = euler_rotation(angles) * scale
    world = parent @ local
    here = path + "/" + node.name if path else node.name
    for triangles, material in node.meshes:
        yield here, triangles @ world[:3, :3].T + world[:3, 3], material
    for child in node.children:
        yield from walk(child, world, overrides, here)


def box_hits(tris, lo, hi):
    """Boolean mask of the triangles (n, 3, 3) that intersect the axis-aligned box lo..hi: AABB test, then SAT."""
    mn, mx = tris.min(axis=1), tris.max(axis=1)
    mask = (mn <= hi).all(axis=1) & (mx >= lo).all(axis=1)
    for i in np.flatnonzero(mask):
        if not _sat(tris[i], lo, hi):
            mask[i] = False
    return mask


def _sat(tri, lo, hi):
    centre, half = (lo + hi) / 2, (hi - lo) / 2
    v = tri - centre
    edges = (v[1] - v[0], v[2] - v[1], v[0] - v[2])
    axes = [np.cross(e, a) for e in edges for a in np.eye(3)]
    axes.append(np.cross(edges[0], edges[1]))
    for axis in axes:
        if not axis.any():
            continue
        p = v @ axis
        r = (half * np.abs(axis)).sum()
        if p.min() > r or p.max() < -r:
            return False
    return True


class Hit:
    __slots__ = ("lo", "hi", "t0", "t1", "moving")

    def __init__(self, tris, speed, depth, moving=False):
        self.moving = moving
        pts = tris.reshape(-1, 3)
        self.lo, self.hi = pts.min(axis=0), pts.max(axis=0)
        self.t0, self.t1 = (self.lo[2] - depth) / speed, (self.hi[2] + depth) / speed

    def merge(self, other):
        self.lo, self.hi = np.minimum(self.lo, other.lo), np.maximum(self.hi, other.hi)
        self.t0, self.t1 = min(self.t0, other.t0), max(self.t1, other.t1)
        self.moving = self.moving or other.moving


def segments(scripts, events, duration):
    """(t_from, t_to, pose_time, moving): constant stretches posed once, running tweens every STEP."""
    marks = {0.0, duration}
    active = []
    for signal, script in scripts:
        span = script_span(script)
        for start in events.get(signal, ()):
            if start < duration:
                marks.update((start, start + span))
                active.append((start, start + span))
    marks = sorted(m for m in marks if 0 <= m <= duration)
    out = []
    for a, b in zip(marks, marks[1:]):
        if b - a < 1e-6:
            continue
        mid = (a + b) / 2
        if any(s < mid < e for s, e in active):
            t = a
            while t < b:
                out.append((t, min(b, t + STEP), t + STEP / 2, True))
                t += STEP
        else:
            out.append((a, b, mid, False))
    return out


def obstacle_zones(scene, speed, margin):
    """The game's obstacles at their charted beats as (lo, hi) boxes, grown by `margin`: scenery here is their shell."""
    zones = []
    for row in scene.beat_data:
        z = float(row["time"]) * speed + .5
        for o in (*row.get("obstacles", ()), *row.get("dynamicObstacles", ())):
            for lo, hi in Scene.collider_boxes(o, z):
                zones.append((np.array(lo) - margin, np.array(hi) + margin))
    return zones


def band(scene, half, y_low, y_high, depth, speed, margin=.5):
    """Hits of the box |x| <= half, y_low..y_high, swept along the route: {(node path, material, is_glass): [Hit]}."""
    found = defaultdict(list)
    zones = obstacle_zones(scene, speed, margin)
    duration = scene.duration
    z_end = duration * speed + depth

    def note(key, tris, moving):
        hit = Hit(tris, speed, depth, moving)
        runs = found[key]
        if runs and hit.t0 <= runs[-1].t1 + MERGE_GAP and hit.t1 >= runs[-1].t0 - MERGE_GAP:
            runs[-1].merge(hit)
        else:
            runs.append(hit)

    def test(label, root_name, parts, t_from, t_to, window=None, moving=False):
        if is_shell(label) or is_shell(root_name):
            return
        z0, z1 = t_from * speed - depth, t_to * speed + depth
        lo = np.array((-half, y_low, z0))
        hi = np.array((half, y_high, z1))
        for path, tris, material in parts:
            if not len(tris) or is_shell(path.split("/")[0]):
                continue
            ok = box_hits(tris, lo, hi)
            if not ok.any():
                continue
            hit = tris[ok]
            if zones:           # triangles inside an obstacle's grown box belong to its shell (meant to be dodged)
                mn, mx = hit.min(axis=1), hit.max(axis=1)
                keep = np.ones(len(hit), bool)
                for zlo, zhi in zones:
                    keep &= ~((mn >= zlo).all(axis=1) & (mx <= zhi).all(axis=1))
                hit = hit[keep]
                if not len(hit):
                    continue
            if window:     # culling window in 16 m slices of the player's z: the prop is drawn only there
                slices = np.arange(math.floor(z0 / 16), math.floor(z1 / 16) + 1)
                if not any(a <= s <= b for s in slices for a, b in window):
                    continue
            glass = any(k in material.casefold() for k in SEE_THROUGH)
            note((label, path, material, glass), hit, moving)

    # The world chunks: static.
    for tris, material, name in scene.world:
        test(name, name, [(name, tris, material)], 0.0, duration)
    for name, _, transform, node, scripts, windows in scene.placements:
        if not scripts:
            test(name, node.name, [(p, t, m) for p, t, m in walk(node, transform, {}, "")], 0.0, duration, windows)
            continue
        for a, b, pose, moving in segments(scripts, scene.events, duration):
            changes = tween_values(scripts, scene.events, pose)
            test(name, node.name, list(walk(node, transform, changes, "")), a, b, windows, moving)
    return found


def check(package, half=.45, brush=.8, y_low=.15, y_high=1.9, depth=.2, speed=WORLD_SPEED):
    """Findings: (verdict, t0, t1, label, material, lo, hi), sorted by time."""
    scene = Scene(package)
    core = band(scene, half, y_low, y_high, depth, speed)
    wide = band(scene, brush, y_low, y_high, depth, speed) if brush > half else {}
    out = []
    for (label, path, material, glass), runs in core.items():
        for hit in runs:
            if hit.t1 < START_GRACE:        # the player starts inside the level's launch prop (a boat, a lift)
                continue
            ride = hit.moving and hit.t1 - hit.t0 >= RIDE_SECONDS
            out.append((WARN if glass or ride else MUST_FIX, hit, label, path, material, "ride" if ride else ""))
    for (label, path, material, glass), runs in wide.items():
        for hit in runs:
            if any(h.t0 <= hit.t1 and h.t1 >= hit.t0 for h in core.get((label, path, material, glass), ())):
                continue            # already reported as inside the body
            if hit.t1 >= START_GRACE:
                out.append((WARN, hit, label, path, material, "brush"))
    out.sort(key=lambda row: (row[1].t0, row[2]))
    return out, scene


def format_line(row, brush_note=False):
    verdict, hit, label, path, material, note = row
    kind = "lane" if verdict == MUST_FIX else "lane"
    side = hit.lo[0], hit.hi[0]
    why = "player passes through" if verdict == MUST_FIX else ({"ride": "a moving part that keeps pace with the player (a vehicle or platform?)",
                                                 "brush": "only in the wider band: it would brush an arm"}.get(note, "see-through"))
    name = label if path == label else f"{label} > {path.split('/', 1)[-1]}"
    return (f"{verdict:<8} {kind} {hit.t0:.1f}-{hit.t1:.1f} s: {name} ({material}) box "
            f"x[{side[0]:.2f},{side[1]:.2f}] y[{hit.lo[1]:.2f},{hit.hi[1]:.2f}] z[{hit.lo[2]:.1f},{hit.hi[2]:.1f}]: {why}")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("package", help="a built Gunkata ZIP")
    parser.add_argument("--half-width", type=float, default=.45, help="body half-width in m (0.45)")
    parser.add_argument("--brush-width", type=float, default=.8, help="wider band reported as WARN (0.8); 0 turns it off")
    parser.add_argument("--y-low", type=float, default=.15, help="lowest part of the body (0.15)")
    parser.add_argument("--y-high", type=float, default=1.9, help="highest part of the body (1.9)")
    parser.add_argument("--depth", type=float, default=.2, help="body half-depth along the lane (0.2)")
    parser.add_argument("--speed", type=float, default=WORLD_SPEED)
    args = parser.parse_args(argv)
    rows, scene = check(args.package, args.half_width, args.brush_width, args.y_low, args.y_high, args.depth, args.speed)
    for row in rows:
        print(format_line(row))
    must = sum(1 for r in rows if r[0] == MUST_FIX)
    print(f"{must} MUST FIX, {len(rows) - must} WARN in {Path(args.package).name} "
          f"(body |x|<={args.half_width}, y {args.y_low}-{args.y_high}, {scene.duration:.0f} s)")
    return 1 if must else 0


if __name__ == "__main__":
    sys.exit(main())
