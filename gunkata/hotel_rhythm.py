"""Stage the hotel exchanges around measured player-action cues."""

from .blocking import DEPTH, SPEED
from .export import stationary_fire_delay
from .melee import SEQUENCE, STEP, WINDUP, _close_sequence, close_sequence
from .terrain import ROAD_Y


EXCHANGES = (
    ("Lobby entrance", (6.45, 7.04), (
        (7.034, "shot", 1),
    )),
    ("Lobby brass pickup", (33.03, 36.3), (
        (33.644, "shot", 0), (35.839, "shot", -1), (36.228, "shot", 1),
    )),
    # Two bars apart, the same bass-led figure calls for a mirror of the first sweep.
    ("Dance floor call", (47.87, 50.14), (
        (48.809, "shot", -1), (49.083, "shot", 0), (49.847, "diagonal", 1),
    )),
    ("Dance floor answer", (51.90, 54.05), (
        (52.910, "shot", 1), (53.189, "shot", 0), (53.952, "diagonal", -1),
    )),
    ("Ballroom exchange", (89.90, 94.25), (
        (90.883, "shot", -1), (92.020, "diagonal", 1),
        (93.178, "shot", 1), (94.202, "diagonal", -1),
    )),
    ("Gallery entrance pickup", (134.60, 135.25), (
        (135.233, "shot", 1),
    )),
    # The eight-second musical loop keeps the same attack intervals as the lean reverses.
    ("Gallery first round", (137.45, 144.60), (
        (138.186, "shot", -1), (142.152, "shot", 0), (143.314, "shot", -1),
        (144.207, "diagonal", 1),
    )),
    ("Gallery second round", (145.00, 152.80), (
        (146.391, "shot", 1), (150.358, "shot", 0), (151.521, "shot", 1),
        (152.414, "diagonal", -1),
    )),
    ("Gallery third round", (153.35, 160.90), (
        (154.599, "shot", -1), (158.565, "shot", 0), (159.597, "shot", -1),
        (159.981, "shot", 0), (160.620, "diagonal", 1),
    )),
    ("Service lift exit", (190.60, 191.28), (
        (191.275, "shot", -1),
    )),
    ("Kitchen exchange", (200.10, 205.06), (
        (202.372, "straight", 0), (202.889, "shot", 1),
        (203.396, "shot", -1), (204.945, "straight", 1),
    )),
    ("Canopy drum fill", (230.56, 231.65), (
        (231.160, "shot", 0), (231.639, "shot", 1),
    )),
)
GALLERY_WINDOW = (137.45, 164.40)
SLALOM_MOVEMENT = (
    (116.641, "duck", 0), (118.102, "sidestep", -1),
    (120.237, "sidestep", 1), (122.242, "duck", 0),
)
GALLERY_MOVEMENT = (
    (139.209, "sidestep", 1), (141.262, "duck", 0),
    (147.414, "sidestep", -1), (149.467, "duck", 0),
    (155.621, "sidestep", 1), (157.671, "duck", 0),
)
LANES = {-1: "left", 0: "center", 1: "right"}
SHOT_LEAD = .58
DIAGONAL_LEAD = 1.95
DIAGONAL_START = 2.24


def add_hotel_rhythm(draft):
    """Trade shots and whips, repeat the gallery exercise, and leave room to recover."""
    events = []
    fire_delay = stationary_fire_delay(draft["bpm"])
    slalom_times = tuple(at for at, _, _ in SLALOM_MOVEMENT)
    for event in draft["events"]:
        at = event["time"]
        if GALLERY_WINDOW[0] <= at <= GALLERY_WINDOW[1]:
            continue
        if event["kind"] == "duck" and abs(at - slalom_times[0]) < .001:
            continue
        if event["kind"] == "target":
            if any(first <= at <= last for _, (first, last), _ in EXCHANGES) or any(
                abs(at - motion) <= .32 for motion in slalom_times
            ):
                continue
            clear_exchange = any(
                actions[0][0] - .9 <= at + fire_delay <= actions[-1][0] + .9
                for _, _, actions in EXCHANGES
            )
            clear_slalom = any(abs(at + fire_delay - motion) <= .32 for motion in slalom_times)
            if not event.get("target_sequence") and (clear_exchange or clear_slalom):
                event = {**event, "target_sequence": "Release"}
                event.pop("target_motion", None)
        events.append(event)

    beat_scale = draft["bpm"] / 60
    for at, kind, side in (*SLALOM_MOVEMENT, *GALLERY_MOVEMENT):
        events.append({"kind": kind, "time": at, "beat": (at - draft["offset"]) * beat_scale,
                       "lane": LANES[side]})

    sequences = {seq["name"]: seq for seq in draft.get("target_sequences", ())}
    if SEQUENCE not in sequences:
        sequences[SEQUENCE] = _close_sequence()
    for room, _, actions in EXCHANGES:
        for number, (hit, motion, side) in enumerate(actions, 1):
            if motion == "shot":
                lead, x, sequence, distance = SHOT_LEAD, 3.05, "Release", "Middle"
            elif side == 0:
                lead, x, sequence, distance = WINDUP, 0, SEQUENCE, "Near"
            else:
                lead, x = (DIAGONAL_LEAD, DIAGONAL_START) if motion == "diagonal" else (WINDUP, STEP)
                sequence = f"GunkataHotel{motion.title()}{LANES[side].title()}"
                sequences[sequence] = close_sequence(sequence, lead, side * x, side * STEP)
                distance = "Near"
            spawn = round(hit - lead, 6)
            events.append({
                "kind": "target", "time": spawn, "beat": (spawn - draft["offset"]) * beat_scale,
                "lane": LANES[side], "target_distance": distance,
                "target_position": (side * x, ROAD_Y, spawn * SPEED + DEPTH[distance]),
                "enemy_type": "Normal" if motion == "shot" else "Shield",
                "landmark": f"{room} {'shot' if motion == 'shot' else 'whip'} {number}",
                "target_sequence": sequence, "intended_hit": hit,
            })
    events.sort(key=lambda event: event["time"])
    counts = {kind: sum(event["kind"] == kind for event in events) for kind in draft["counts"]}
    return {**draft, "events": events, "counts": counts, "target_sequences": list(sequences.values())}
