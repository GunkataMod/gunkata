"""Moving louver panels for the relay city's closing sidesteps."""

from math import cos, radians, sin

from .cinematic import BODY_MATERIAL, GLOW_MATERIAL, _placement, _point, _prop, _transform
from .city import SolidMesh
from .export import WORLD_UNITS_PER_SECOND
from .terrain import ROAD_Y

HAZARDS = (
    (94.170, 95.670, 1, "GridStarboardFin"),
    (95.670, 97.170, -1, "GridPortFin"),
)
FAULT_MATERIAL = "(DoNotEdit)LiveMat_GlowInvert"


def _path(opcode, name, initial, legs):
    script = []
    for end, duration in legs:
        script.append(f"{opcode}{name};{_point(initial)};{_point(end)};{duration:g};")
        initial = end
    return "".join(script)


def _motion(name, signal, children, script, *, point=(0, 0, 0), roll=0, scale=1):
    pose = _transform()
    angle = radians(roll) / 2
    pose["values"] = _point((*point, 0, 0, sin(angle), cos(angle), scale, scale, scale))
    return {"name": name, "children": children, "components": [
        pose,
        {"type": "ScriptedTween", "Name": f"{signal}{name}", "Script": script},
        {"type": "LevelEventReceiver", "EventId": signal, "ActionType": "ScriptedTweenTrigger"},
    ]}


def _track(side):
    """Expose the rail once its louver has been torn loose."""
    chassis, position = SolidMesh(), SolidMesh()
    x, z = 5.05 * side, 8.4
    chassis.box((x, 2.7, z + .12), (.46, 5.4, 1.3))
    for height in (2.97, 4.56):
        chassis.box((x - side * .55, height, z + .22), (1.25, .34, 1.26))
        position.box((x - side * .83, height + .01, z - .418), (.63, .17, .035))
    chassis.box((x, .22, z + .12), (1.25, .44, 2.21))
    position.box((x, 2.57, z - .544), (.14, .68, .033))
    return (chassis.child("Relay louver track", BODY_MATERIAL),
            position.child("Exposed rail indicators", GLOW_MATERIAL))


def _fin(side):
    body, band, status = SolidMesh(), SolidMesh(), SolidMesh()
    body.loft(((-.49, .29, .23, 2.47), (-.39, .44, .055, 2.83),
               (.17, .44, .08, 2.65), (.39, .27, .33, 2.24)))
    # Vertical emitters and fault lamps give a silhouette from both eyes.
    for x in (-.30, .30):
        band.box((x, 1.36, -.475), (.087, 2.15, .11))
    for height in (.57, 1.18, 1.79, 2.40):
        status.box((side * .05, height, -.508), (.33, .13, .052))
    body.box((side * .18, 2.53, .23), (.46, .40, .38))
    return (body.child("Flying relay louver", BODY_MATERIAL),
            band.child("Fractured conductor rails", GLOW_MATERIAL),
            status.child("Louver fault lamps", FAULT_MATERIAL))


def _spark(side, signal):
    """The fault arcs on the louver's rail: collapsed to nothing at rest, a flash on its own event as the louver
    reaches the player (no wait in a script)."""
    mesh = SolidMesh()
    for x, y, z, width, height in ((.32, .18, -.12, .30, .065),
                                    (.47, .39, -.22, .48, .084),
                                    (.55, .72, -.31, .62, .078),
                                    (.27, .87, -.37, .27, .056)):
        mesh.box((x * side, y, z), (width, height, .043))
    tiny = (.003, .003, .003)
    script = _path("S", "FaultFlash", tiny, (
        ((1, 1, 1), .12), ((1.45, .82, .72), .15), (tiny, .25),
    ))
    return _motion("FaultFlash", signal, [mesh.child("Rail fault arcs", FAULT_MATERIAL)], script,
                   point=(side * .08, .04, -.12), scale=tiny[0])


def _hazard(name, signal, side, lead):
    """A louver torn off its rail that swings in round the stock sidestep and away again, in three events
    (docs/worlds.md, "Set pieces must survive a restart"): on `signal` it swings in and settles over `lead`
    seconds (one motion), its rail flashes on its own event as it settles, and .14 s after that it swings away on
    nodes of its own inside the first, and stays away, beside the road behind the player. -> (model, events
    after the cue as (seconds after it, event id))."""
    initial = (side * 3.95, 2.22, 7.60)
    settled = (0, 0, 0)
    travel = _path("T", "Louver", initial, (
        ((side * 1.81, .98, 3.67), lead * .55),
        (settled, lead * .45),
    ))
    initial_roll = -side * 18
    bank = _path("R", "LouverBank", (0, 0, initial_roll), (
        ((0, 0, -side * 9), lead * .55),
        (settled, lead * .45),
    ))
    away, flash = signal + "Away", signal + "Flash"
    swing = _motion("LouverSwing", away, list(_fin(side)),
                    _path("R", "LouverSwing", settled, (((0, 0, -side * 36), .67),)))
    panel = _motion("LouverBank", signal, [swing], bank, roll=initial_roll)
    out = _motion("LouverOut", away, [panel], _path("T", "LouverOut", settled, (((side * 3.52, 1.18, -2.6), .67),)))
    return (_prop(name, *_track(side), _motion("Louver", signal, [out], travel, point=initial), _spark(side, flash)),
            [(round(lead - .06, 4), flash), (round(lead + .14, 4), away)])


def finale_hazards():
    """Return prop models, contact-plane placements, and animation cues."""
    models, placements, events = [], [], []
    for start, contact, blocked_side, name in HAZARDS:
        signal = "Gunkata" + name + "Drops"
        lead = round(contact - start, 6)
        model, later = _hazard(name, signal, blocked_side, lead)
        models.append(model)
        events.extend((round(start + t, 4), event) for t, event in later)
        # The stock sidestep stays responsible for contact and damage.
        z = contact * WORLD_UNITS_PER_SECOND + .50
        placements.append(_placement(name, blocked_side * .85, ROAD_Y, z))
        events.append((start, signal))
    return tuple(models), tuple(placements), tuple(events)
