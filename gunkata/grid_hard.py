"""Add measured ranged pressure to the complete Derezzed scene."""

from .blocking import DEPTH, ROAD_Y, SPEED
from .export import _sequence
from .grid_rhythm import LANES, RANGED_LEADS


# Intended shots are recording times. Offbeats answer the percussion or synth
# from the same side, with a separate depth or angle to keep the targets readable.
FILLS = (
    ("Launch reinforcement", (
        (2.664, 3.15, "Middle"), (3.667, -3.40, "Near"),
        (5.163, 3.35, "Middle"), (9.663, 4.10, "Near"),
    )),
    ("Arena entrance", (
        (34.432, .78, "Near"), (35.175, 3.40, "Near"), (35.420, 4.30, "Middle"),
    )),
    ("Arena reinforcement", (
        (41.670, 3.25, "Middle"), (42.174, 3.50, "Near"), (43.172, -3.20, "Middle"),
        (46.170, 3.35, "Near"), (46.669, 3.90, "Middle"),
        (47.173, -3.20, "Near"), (47.672, -3.80, "Middle"), (48.176, -3.60, "Near"),
        (50.321, -3.40, "Middle"),
    )),
    ("Viaduct exit guard", ((64.668, -3.30, "Near"),)),
    ("Core reinforcement", (
        (92.425, 4.15, "Near"), (93.423, .85, "Near"), (94.969, 3.40, "Near"),
        (96.670, -3.50, "Middle"), (97.942, 3.80, "Near"),
    )),
    ("Last checkpoint guard", ((102.173, 2.65, "Near"), (103.171, -2.70, "Near"))),
)

# These guards answer on a later measured drum hit if the player leaves them alive.
# The other fills leave the return-fire schedule of the original choreography alone.
REPLIES = {5.163: 5.662, 41.670: 42.174, 92.425: 93.173}
ARMOR = frozenset(("East timing gate", "East gallery approach", "West core marshal"))


def hard_grid(draft):
    """Build a Hard chart from the staged Grid Pursuit draft and reuse its world."""
    if draft.get("difficulty") == "Hard":
        return draft

    events = [{**event, "enemy_type": "Tough"} if event.get("landmark") in ARMOR else event
              for event in draft["events"]]
    sequences = {seq["name"]: seq for seq in draft.get("target_sequences", ())}
    for label, cues in FILLS:
        for index, (hit, x, distance) in enumerate(cues, 1):
            spawn = round(hit - RANGED_LEADS[distance], 6)
            sequence = "Release"
            if hit in REPLIES:
                delay = round(REPLIES[hit] - spawn, 6)
                sequence = f"GunkataHardGuard{round(delay * 1000)}"
                sequences[sequence] = {**_sequence(draft["bpm"], fire_after=delay), "name": sequence}
            side = -1 if x < -1 else 1 if x > 1 else 0
            events.append({
                "kind": "target", "time": spawn, "intended_hit": hit,
                "beat": (spawn - draft["offset"]) * draft["bpm"] / 60,
                "lane": LANES[side], "target_distance": distance,
                "target_position": (x, ROAD_Y, spawn * SPEED + DEPTH[distance]),
                "target_sequence": sequence, "landmark": f"{label} {index}",
            })

    events.sort(key=lambda event: event["time"])
    counts = {**draft["counts"], "target": sum(event["kind"] == "target" for event in events)}
    return {**draft, "difficulty": "Hard", "events": events, "counts": counts,
            "target_sequences": list(sequences.values())}
