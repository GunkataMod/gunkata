"""Pair real, shootable enemies with original oncoming vehicle props."""

from dataclasses import replace
from math import atan2, cos, floor, sin

from .cinematic import _placement, _point, _prop, _transform
from .city import SolidMesh, _model
from .export import WORLD_UNITS_PER_SECOND
from .terrain import ROAD_Y

ONCOMING_CUES = ((37.17, 1, 1.0), (69.17, -1, 1.0))
BIKE_SCALE = 1.3
SEAT_HEIGHT = .98
LEAD = 30
TRAVEL_SPEED = 10
TRAVEL_DURATION = 3.2


def _bike_shell():
    """An original machine. The target renderer supplies the only rider."""
    body, lights = SolidMesh(), SolidMesh()
    body.loft(((-2.28, .18, .65, .91), (-1.58, .46, .56, 1.18),
               (-.48, .62, .48, .96), (.12, .64, .48, .96),
               (.80, .62, .49, 1.35), (1.48, .43, .62, 1.50),
               (2.36, .22, .69, 1.09)))
    body.box((0, .91, -.09), (.80, .14, 1.11))
    # Frame the rider's legs with a cockpit well. Keep the torso clear of the fairing.
    for x in (-.46, .46):
        body.box((x, 1.08, -.13), (.17, .38, .90))
        body.box((x, .72, -.63), (.17, .23, .87))
        lights.box((x * 1.38, .79, .11), (.09, .11, 1.35))
        lights.box((x * .79, 1.46, .98), (.12, .06, .48))
    for z in (-1.46, 1.45):
        body.tire(z, .30, .78, .31)
        lights.tire(z, .66, .77, .325)
    lights.box((0, .98, 2.36), (.41, .13, .07))
    lights.box((0, .83, -2.28), (.35, .11, .065))
    return _model("GunkataCameraBike", body, lights, "Wheel fairing and cockpit", "Running lights")


def _local_translation(yaw, seconds):
    # Project a pure world-space approach into the common actor/bike yaw frame.
    forward = TRAVEL_SPEED * seconds
    return (forward * sin(yaw), 0, -forward * cos(yaw))


def _string(value):
    return str(round(value, 7))


def _sequence(name, yaw, fire_after):
    first = (0, 0, 0)
    fire = _local_translation(yaw, fire_after)
    finish = _local_translation(yaw, TRAVEL_DURATION)

    def action(kind, at, start, stop, *, duration=0, **fields):
        return {"enemyAction": f"EnemyAction{kind}", "properties": {
            "Duration": _string(duration), "SequenceStartTime": _string(at),
            "LocalStartingPoint": _point(start), "LocalEndingPoint": _point(stop),
            "LocalStartingRotation": "0,0,0,1", "LocalEndingRotation": "0,0,0,1", **fields,
        }}

    def move(at, start, stop, duration):
        # Speed 5 and a 10-unit/second authored path appear in published approaches.
        # Freeze the locomotion blend so the normal robot is carried by the bike.
        return action("Move", at, start, stop, duration=duration,
                      destinationPoint=_point(stop), destionationRotation="", speed="5",
                      facing="Forward", isOverrideAnimationSpeed="True",
                      animationSpeedOverride="0")

    actions = [
        move(0, first, fire, fire_after),
        action("AimWithoutFacing", fire_after, fire, fire),
        action("Fire", fire_after, fire, fire),
        move(fire_after, fire, finish, TRAVEL_DURATION - fire_after),
        # Stay behind the player long enough to avoid relying on immediate despawn.
        action("Wait", TRAVEL_DURATION, finish, finish, duration=2.6, waitTime="2.6"),
    ]
    return {"name": name, "playerActionLerp": 0, "enemySequence": actions}


def _moving_prop(model, name, signal, yaw, fire_after):
    first = (0, 0, 0)
    fire = tuple(v / BIKE_SCALE for v in _local_translation(yaw, fire_after))
    finish = tuple(v / BIKE_SCALE for v in _local_translation(yaw, TRAVEL_DURATION))
    script = (f"TVehicle;{_point(first)};{_point(fire)};{_string(fire_after)};"
              f"TVehicle;{_point(fire)};{_point(finish)};{_string(TRAVEL_DURATION-fire_after)};")
    vehicle = {"name": "Vehicle", "children": model["object"]["children"], "components": [
        _transform(),
        {"type": "ScriptedTween", "Name": name, "Script": script},
        {"type": "LevelEventReceiver", "EventId": signal, "ActionType": "ScriptedTweenTrigger"},
    ]}
    return _prop(name, vehicle)


def add_riders(draft, stage, *, cues=ONCOMING_CUES):
    """Add synchronized arena and viaduct riders to a Derezzed draft and stage."""
    models = list(stage.art["propsDictionary"])
    dynamic = list(stage.art.get("dynamicCullingRanges", []))
    signals = list(stage.events)
    events = list(draft["events"])
    sequences = list(draft.get("target_sequences", []))
    shell = _bike_shell()
    for index, (at, side, fire_after) in enumerate(cues, 1):
        if side not in (-1, 1) or not 0 < fire_after < TRAVEL_DURATION:
            raise ValueError("A bike cue requires a side and fire timing during the pass.")
        if not 0 <= at < draft["duration"] - TRAVEL_DURATION:
            raise ValueError("A bike cue needs room to finish before the scene ends.")
        x = side * 9.7
        z = at * WORLD_UNITS_PER_SECOND + LEAD
        yaw = atan2(-x, -LEAD)
        name, signal = f"GridOncomingCycle{index}", f"GunkataGridOncoming{index}"
        sequence = f"GunkataBikeRide{index}"
        landmark = "Arena oncoming rider" if side > 0 else "Viaduct oncoming rider"
        models.append(_moving_prop(shell, name, signal, yaw, fire_after))
        sequences.append(_sequence(sequence, yaw, fire_after))
        near_slice = floor(at * WORLD_UNITS_PER_SECOND / 16)
        far_slice = floor((at + TRAVEL_DURATION) * WORLD_UNITS_PER_SECOND / 16)
        dynamic.append({"range": f"{near_slice - 1},{far_slice + 1}",
                        "members": [_placement(name, x, ROAD_Y, z, yaw, BIKE_SCALE)]})
        signals.append((at, signal))
        events.append({
            "time": at, "beat": round((at-draft["offset"]) * draft["bpm"] / 60, 3),
            "kind": "target", "lane": "right" if side > 0 else "left",
            "enemy_type": "Normal", "target_distance": "Far",
            "landmark": landmark,
            "target_position": (x, ROAD_Y + SEAT_HEIGHT * BIKE_SCALE, z),
            "target_sequence": sequence, "target_no_ground": True, "target_no_carve": True,
        })
    events.sort(key=lambda row: row["time"])
    updated = {**draft, "events": events, "target_sequences": sequences,
               "counts": {kind: sum(row["kind"] == kind for row in events)
                          for kind in draft["counts"]}}
    art = {**stage.art, "propsDictionary": models, "dynamicCullingRanges": dynamic}
    return updated, replace(stage, art=art, events=tuple(sorted(signals)))
