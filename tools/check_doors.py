"""Enemies whose body passes through a door, gate leaf or other MOVING scenery that has not yet moved out of the way.

    python3 tools/check_doors.py "local-scenes/Name.zip"

tools/check_paths.py poses moving scenery too, but two things let a runner through a closed gate unseen by it:
its body is a column of spheres on the centre line (0.22 m, a brute's 0.3 m), so the hand's-breadth slit a gate
opens first (Ringfall's gates part 0.25 m a leaf and hold that for seconds) lets the column through untouched while
the drawn man, a metre or more across the shoulders, walks through both leaves; and a contact counts only where the
player sees the body, while a man behind a closed gate is hidden by that very gate until he comes out of it.

Here every moving enemy is followed along its sequence path (check_paths' machinery) with its shoulders as well
(spheres either side at chest height, out to 0.5 m for a one- or two-hit man and 0.75 m for a brute), and measured
against moving scenery only, posed for each moment. Any contact while the enemy is ahead of the player (in the draw
depth) counts, seen or not: the leaf he comes through is what the player is looking at. Each moment is measured
against the scenery as it stands then and as it stood MARGIN (0.5 s) before, so a door must have been out of his
way for half a second when he reaches it (a leaf still sliding as he steps through reads as a clip in the headset).
A contact with a door, gate, bulkhead, hatch or leaf (by part name) is a MUST FIX; with any other moving part (a
set piece, an obstacle's shell) a WARN: tools/check_paths.py judges those with what the player sees.
Fix: start him in front of the door (on the player's side), or open the door at least 0.5 s before he reaches it.
The exit status is 1 while any MUST FIX line remains.
"""
import argparse
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import check_paths as CP          # noqa: E402
from preview_scene import DRAW_DEPTH, Scene      # noqa: E402
from target_pose import WORLD_SPEED              # noqa: E402

MARGIN = .5                        # s a door must have been out of the way before he reaches it
DOORS = ("door", "gate", "bulkhead", "hatch", "leaf")
DEEP = .05                         # m into a moving part: a leaf is thin, any real overlap is a clip
SHOULDERS = {"humanoid": (((-.3, 1.3, 0), (.3, 1.3, 0), (-.25, .7, 0), (.25, .7, 0)), .2),
             "heavy": (((-.45, 1.4, 0), (.45, 1.4, 0), (-.35, .8, 0), (.35, .8, 0)), .3)}


def bodies(enemy, positions):
    """(samples, spheres, 3) centres and radius: the centre column of check_paths plus the shoulders."""
    shape = CP.SHAPE.get(enemy.target["enemyType"], "humanoid")
    offsets, radius = CP.BODIES[shape]
    extra = SHOULDERS.get(shape)
    if extra:
        offsets = tuple(offsets) + extra[0]
        radius = max(radius, extra[1])
    offsets = np.asarray(offsets, dtype=float) @ enemy.facing.T
    return positions[:, None, :] + offsets[None], radius


def sweep(enemy, solids):
    times = enemy.times(CP.STEP)
    if len(times) < 2:
        return []
    positions = np.array([enemy.position(t) for t in times])
    centres, radius = bodies(enemy, positions)
    hits = {}
    for i, at in enumerate(times):
        player_z = at * WORLD_SPEED
        if not (player_z + .5 < positions[i][2] < player_z + DRAW_DEPTH):
            continue
        lo, hi = centres[i].min(axis=0) - radius, centres[i].max(axis=0) + radius
        posed = list(solids.moving_at(at, lo, hi))
        if at - MARGIN > enemy.spawn - MARGIN:
            posed += list(solids.moving_at(at - MARGIN, lo, hi))
        for name, triangles in posed:
            depth = float((radius - CP._distances(centres[i], triangles)).max())
            crossed = False
            if i:
                crossed = bool(CP._crossings(centres[i - 1], centres[i], triangles).any())
            if depth >= DEEP or crossed:
                h = hits.setdefault(name, [at, at, 0.0])
                h[1], h[2] = at, max(h[2], radius if crossed else depth)
    return [(name, a, b, d) for name, (a, b, d) in hits.items()]


def check(package):
    package = Path(package)
    scene = Scene(package, encounters=True)
    paths = CP.read_paths(package)
    tempo = float(scene.level.get("tempo") or 120)
    grid = CP.tempo_grid(package)
    solids = CP.Solids(scene, None, True)
    out = []
    if not solids.moving:
        return out, grid
    for enemy in CP.enemies(scene, paths, tempo):
        for name, a, b, d in sweep(enemy, solids):
            out.append((enemy, name, a, b, d))
    return out, grid


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("package", nargs="+")
    args = parser.parse_args(argv)
    status = 0
    for package in args.package:
        found, grid = check(package)
        must = 0
        for enemy, name, a, b, d in sorted(found, key=lambda f: f[0].who["written"]):
            door = any(word in name.casefold() for word in DOORS)
            must += door
            verdict, kind = ("MUST FIX", "through a closed door") if door else ("WARN", "meets moving scenery")
            print(f"{verdict:<9} {kind:<22} {CP.who(enemy, grid)}: its body meets {name} "
                  f"from {a:.2f}s to {b:.2f}s ({d:.2f} m deep; the part as it stood then or {MARGIN:g} s before)")
        print(f"{must} MUST FIX, {len(found) - must} WARN in {Path(package).name} (moving scenery: doors, gates, set pieces)")
        status |= bool(must)
    return status


if __name__ == "__main__":
    raise SystemExit(main())
