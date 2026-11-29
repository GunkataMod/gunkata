"""Choreograph Derezzed against measured note attacks and player reach."""
from .blocking import DEPTH, SPEED
from .export import _sequence as ranged_sequence, stationary_fire_delay
from .melee import CONTACT_AFTER, CONTACT_BEFORE, STEP, close_sequence
from .terrain import ROAD_Y

# Following each ship, the guard charges up the same side the player just used.
VIADUCT_FOLLOWUPS = ((59.176, "counter", -1), (63.171, "counter", 1))
ESCAPE_DODGES = (
    (72.170, "sidestep", -1), (74.170, "sidestep", 1), (76.170, "sidestep", -1),
)

# Seconds refer to intended player input, not target placement. The stutter
# alternates .25 and .125 seconds. Using every other .375-second group gives
# the hands .75 seconds between hits and 1.5 seconds before reusing a hand.
FIGHTS = (
    ("Launch counter", (7.02, 7.48), ((7.164, "counter", -1),)),
    ("Arena exchange", (42.70, 47.70), (
        (43.672, "shoot", -1), (44.670, "cross", 1),
        (45.170, "shoot", -1), (45.672, "cross", 1),
    )),
    ("Stutter", (48.15, 53.74), (
        (48.669, "shoot", -1),
        (49.189, "cross", 1), (49.940, "cross", -1), (50.692, "cross", 1),
        (51.174, "shoot", -1), (51.673, "rush", 1),
        (52.170, "shoot", -1), (52.670, "rush", 1),
        (53.174, "shoot", -1), (53.673, "rush", 1),
    )),
    ("Ship counter", (54.88, 63.92), VIADUCT_FOLLOWUPS),
    ("Viaduct stutter", (66.30, 68.36), (
        (66.429, "cross", -1), (67.182, "cross", 1), (67.936, "cross", -1),
    )),
    ("Escape lane exchange", (71.80, 78.05), (
        (73.174, "counter", -1), (75.174, "counter", 1), (77.180, "counter", -1),
    )),
)

# The viaduct uses the louder musical statement for a sustained slalom:
# side shifts follow the whole-beat pulse while the longer turns cue a duck.
VIADUCT_MOVES = (
    (55.170, "sidestep", -1), (56.170, "sidestep", 1), (57.170, "sidestep", -1),
    (58.170, "duck", 0), (60.170, "sidestep", -1),
    (61.170, "sidestep", 1), (62.170, "duck", 0),
)
VIADUCT_SHOTS = (
    (55.673, -1), (57.679, -1), (61.570, 1),
)

# Full-body contacts follow phrases. The long drum break and both passes stay open.
MOVES = (
    (6.670, "sidestep", -1), (8.170, "sidestep", 1), (10.170, "duck", 0),
    (22.170, "sidestep", -1), (26.170, "sidestep", 1), (28.170, "duck", 0),
    (41.170, "sidestep", 1), (42.670, "duck", 0),
    *VIADUCT_MOVES,
    (65.172, "sidestep", -1), *ESCAPE_DODGES,
    (78.170, "duck", 0),
    (95.670, "sidestep", -1), (97.170, "sidestep", 1),
    (100.170, "sidestep", 1), (102.670, "duck", 0),
)
DEBRIS_DODGE = 100.170

# These sentries answer the player's shot beat while the next body move is
# still ahead. Their encoded fire time is on an attack in the recording.
RETURN_FIRE = {
    (4.17, "right"): 4.67, (20.17, "right"): 20.67, (24.17, "center"): 24.67,
    (39.67, "left"): 40.17, (54.67, "right"): 55.17,
    (94.17, "left"): 94.67, (95.17, "center"): 95.67,
}
REVEAL_LEADS = ((9.420, 1), (18.670, -1), (76.676, -1), (77.670, -1))

APPROACHES = {
    # Time to contact and starting lateral position in world units.
    "cross": (1.85, 1.62),
    "rush": (2.05, .90),
    "counter": (1.73, 2.12),
}
COUNTER_WINDOW = (.23, .32)
SHOT_LEAD = .27
RANGED_LEADS = {"Near": .34, "Middle": .42, "Far": .54}
LANES = {-1: "left", 0: "center", 1: "right"}
PROTECTED = ((6.0, 8.18), (36.38, 39.55), (43.53, 46.08), (48.51, 54.10),
             (54.88, 64.10), (66.15, 71.55), (71.75, 78.53), (98.70, 100.36))


def add_grid_rhythm(draft):
    """Stage the hits and movements, and clear return fire through the big moments."""
    events = []
    sequences = {seq["name"]: seq for seq in draft.get("target_sequences", ())}
    fire_delay = stationary_fire_delay(draft["bpm"])
    for event in draft["events"]:
        if event["kind"] != "target":
            continue
        at = event["time"]
        mounted = event.get("target_no_ground")
        if mounted:
            events.append(event)
            continue
        if any(first <= at <= last for _, (first, last), _ in FIGHTS):
            continue
        if not event.get("landmark") and any(abs(at - move) < .30 for move, _, _ in MOVES):
            continue
        if at == 10.17:
            at = 10.67
        lead = RANGED_LEADS[event.get("target_distance", "Middle")]
        spawn = round(at - lead, 6)
        event = {**event, "time": spawn, "intended_hit": at}
        event["beat"] = (spawn - draft["offset"]) * draft["bpm"] / 60
        if not event.get("target_sequence") and any(first <= spawn + fire_delay <= last
                                                    for first, last in PROTECTED):
            event["target_sequence"] = "Release"
            event.pop("target_motion", None)
        reply = RETURN_FIRE.get((at, event["lane"]))
        if reply and not any(first <= reply <= last for first, last in PROTECTED):
            delay = round(reply - spawn, 6)
            name = f"GunkataGridGuard{round(delay * 1000)}"
            if name not in sequences:
                sequences[name] = {**ranged_sequence(draft["bpm"], fire_after=delay), "name": name}
            event["target_sequence"] = name
            event.pop("target_motion", None)
        events.append(event)

    for hit, side in (*REVEAL_LEADS, *VIADUCT_SHOTS):
        spawn = round(hit - SHOT_LEAD, 6)
        events.append({"kind": "target", "time": spawn, "intended_hit": hit,
                       "beat": (spawn - draft["offset"]) * draft["bpm"] / 60,
                       "lane": LANES[side], "floor_y": ROAD_Y, "target_distance": "Near",
                       "target_sequence": "Release"})

    for at, kind, side in MOVES:
        events.append({"kind": kind, "time": at, "lane": LANES[side],
                       "beat": (at - draft["offset"]) * draft["bpm"] / 60})

    for place, _, actions in FIGHTS:
        for number, (hit, motion, side) in enumerate(actions, 1):
            if motion == "shoot":
                lead, x, sequence = SHOT_LEAD, 2.8, "Release"
            else:
                lead, x = APPROACHES[motion]
                sequence = f"GunkataGrid{motion.title()}{LANES[side].title()}"
                if sequence not in sequences:
                    before, after = COUNTER_WINDOW if motion == "counter" else (CONTACT_BEFORE, CONTACT_AFTER)
                    sequences[sequence] = close_sequence(sequence, lead, side * x, side * STEP,
                                                         before=before, after=after)
            spawn = round(hit - lead, 6)
            events.append({
                "kind": "target", "time": spawn, "beat": (spawn - draft["offset"]) * draft["bpm"] / 60,
                "lane": LANES[side], "target_distance": "Near",
                "target_position": (side*x, ROAD_Y, spawn*SPEED + DEPTH["Near"]),
                "enemy_type": "Normal" if motion == "shoot" else "Shield",
                "landmark": f"{place} {'shot' if motion == 'shoot' else 'punch'} {number}",
                "target_sequence": sequence, "intended_hit": hit,
            })
    events.sort(key=lambda event: event["time"])
    counts = {kind: sum(event["kind"] == kind for event in events) for kind in draft["counts"]}
    return {**draft, "events": events, "counts": counts, "target_sequences": list(sequences.values())}
