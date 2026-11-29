"""Model where serialized Pistol Mix targets stand during desktop QA."""
import json
import zipfile

import numpy as np

# The game's own grid: columns 3 m apart, rows 4 m, ranges measured ahead of the player at the cue.
BAND_DEPTH = {"Near": 4.0, "Middle": 12.0, "Far": 24.0}
STEP_X, STEP_Y = 3.0, 4.0
WORLD_SPEED = 3.0


def values(text):
    return np.fromstring(text, sep=',') if isinstance(text, str) else np.asarray(text, dtype=float)


def rotation(quat):
    """Return the rotation matrix for a Pistol Mix x,y,z,w quaternion."""
    norm = np.linalg.norm(quat)
    if norm < 1e-10:
        return np.eye(3)
    x, y, z, w = quat / norm
    return np.array([
        [1 - 2 * (y*y + z*z), 2 * (x*y - z*w), 2 * (x*z + y*w)],
        [2 * (x*y + z*w), 1 - 2 * (x*x + z*z), 2 * (y*z - x*w)],
        [2 * (x*z - y*w), 2 * (y*z + x*w), 1 - 2 * (x*x + y*y)],
    ])


def sequence_moves(package, sequence_name):
    if not sequence_name:
        return {}
    with zipfile.ZipFile(package) as archive:
        member = archive.getinfo(sequence_name)
        if member.file_size > 64 * 1024 * 1024:
            raise ValueError(f"{sequence_name} exceeds the 64 MiB JSON limit.")
        data = json.loads(archive.read(member))
    by_name = {}
    for sequence in data["sequences"]:
        moves = []
        for action in sequence["enemySequence"]:
            if action["enemyAction"] != "EnemyActionMove":
                continue
            prop = action["properties"]
            start = float(prop.get("SequenceStartTime", 0))
            duration = float(prop.get("Duration", 0))
            first = values(prop.get("LocalStartingPoint", "0,0,0"))
            last = values(prop["LocalEndingPoint"] if "LocalEndingPoint" in prop else
                          prop.get("destinationPoint", "0,0,0"))
            moves.append((start, duration, first, last))
        by_name[sequence["name"]] = sorted(moves, key=lambda move: move[0])
    return by_name


def pose(moves, seconds):
    offset = np.zeros(3)
    for start, duration, first, last in moves:
        if start > seconds:
            break
        fraction = min(1, (seconds-start)/duration) if duration > 0 else 1
        offset = first + (last-first)*fraction
        if fraction < 1:
            break
    return offset


def target_position(target, at, depth=BAND_DEPTH):
    column, height = values(target["placement"])
    offset = values(target["enemyOffset"])
    origin = np.array([STEP_X * column, STEP_Y * height,
                       at * WORLD_SPEED + depth[target["distance"]]])
    return origin + offset[:3], rotation(offset[3:7])
