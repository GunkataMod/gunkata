"""Place encounters at authored set pieces while keeping the recording's musical cues."""
from itertools import groupby
import math

# The three depth bands are authoring estimates from Beatmap Studio's Pistol Whip
# preview. Ranges in game also depend on the selected enemy sequence.
DEPTH = {"Near": 12.0, "Middle": 20.0, "Far": 30.0}
SPEED = 3.0
# Stock dodge obstacles and the player's route use the world-zero baseline.
ROAD_Y = 0.0


def stage_targets(draft, marks):
    """Bind existing target beats to named positions in a scene's architecture.

    A mark carries its intended cue in seconds, landmark name, world-space feet,
    and distance band. Simultaneous marks form a single cross-stage entrance.
    """
    events = [event.copy() for event in draft["events"]]
    targets = [e for e in events if e["kind"] == "target"]
    # Only an authored platform or ledge should carry an elevated target. Other
    # enemies occupy the floor between set pieces, retaining the song's phrasing.
    for target in targets:
        target.pop("target_height", None)
        target["floor_y"] = ROAD_Y
    groups = {}
    for target in targets:
        groups.setdefault(target["time"], []).append(target)
    groups_used = set()
    for preferred, marks_at_time in groupby(sorted(marks, key=lambda mark: mark[0]), key=lambda mark: mark[0]):
        marks_at_time = list(marks_at_time)
        candidates = [t for t in groups if t not in groups_used and abs(t - preferred) <= 3.5]
        if not candidates:
            raise ValueError(f"No nearby target beat for {marks_at_time[0][1]} at {preferred:g}s.")
        chosen = min(candidates, key=lambda t: (abs(t - preferred), -len(groups[t]), t))
        groups_used.add(chosen)
        available = list(groups[chosen])
        for _, label, x, y, z, distance in marks_at_time:
            if distance not in DEPTH or not all(math.isfinite(n) for n in (x, y, z)):
                raise ValueError(f"Invalid target position at {label}.")
            lane = "left" if x < -.5 else "right" if x > .5 else "center"
            if available:
                target = min(available, key=lambda e: e["lane"] != lane)
                available.remove(target)
            else:
                target = {"kind": "target", "time": chosen, "beat": groups[chosen][0]["beat"]}
                events.append(target)
            target.pop("target_column", None)
            target.pop("target_motion", None)
            target.update(lane=lane, target_distance=distance, landmark=label,
                          target_position=(x, y, z))
        # Avoid adding a second enemy from the same entrance on that beat.
        assigned_lanes = {e["lane"] for e in events
                          if e["time"] == chosen and e.get("landmark")}
        for target in available:
            if target["lane"] in assigned_lanes:
                free = next((lane for lane in ("center", "left", "right")
                             if lane not in assigned_lanes), None)
                if free is None:
                    events.remove(target)
                    continue
                target["lane"] = free
                target.pop("target_column", None)
            assigned_lanes.add(target["lane"])
    events.sort(key=lambda e: (e["time"], not bool(e.get("landmark"))))
    return {**draft, "events": events,
            "counts": {kind: sum(e["kind"] == kind for e in events) for kind in draft["counts"]}}


def mark_offset(position, time, distance):
    """Convert a world-space mark to a center-grid Pistol Mix translation and yaw."""
    x, y, z = position
    lead = z - SPEED * time
    if lead <= 0:
        raise ValueError("A scene mark must be in front of the player at its cue.")
    half_yaw = math.atan2(-x, -lead) / 2
    return (x, y, lead - DEPTH[distance], 0, math.sin(half_yaw), 0, math.cos(half_yaw))
