"""Original ashfield scenery for a Pistol Whip Remix."""

from math import atan2, ceil, cos, sin, sqrt

from .cinematic import (
    ACTS, BODY_MATERIAL, GLOW_MATERIAL, Mesh, Stage, _placement, _point, _prop, _transform,
)
from .export import WORLD_UNITS_PER_SECOND

COLORS = {
    "Arrival": "5C5775",
    "Pursuit": "AA6953",
    "Blackout": "3B6268",
    "Finale": "C69356",
}


def _panel(mesh, corners):
    a, b, c, _ = corners
    u = [q - p for p, q in zip(a, b)]
    v = [q - p for p, q in zip(a, c)]
    normal = (u[1] * v[2] - u[2] * v[1],
              u[2] * v[0] - u[0] * v[2],
              u[0] * v[1] - u[1] * v[0])
    length = sqrt(sum(axis * axis for axis in normal))
    mesh.face(corners, tuple(axis / length for axis in normal))


def _hull(mesh, sections, *, center_x=0):
    """Make a tapered profile from (z, half width, belly, roof) sections."""
    rings = [((center_x - width, belly, z), (center_x + width, belly, z),
              (center_x + width, roof, z), (center_x - width, roof, z))
             for z, width, belly, roof in sections]
    _panel(mesh, rings[0][::-1])
    for back, front in zip(rings, rings[1:]):
        for i in range(4):
            j = (i + 1) % 4
            _panel(mesh, (back[i], back[j], front[j], front[i]))
    _panel(mesh, rings[-1])


def _dropship():
    hull, light = Mesh(), Mesh()
    _hull(hull, ((-6.4, 1.45, 0.25, 2.1), (-3.7, 2.2, 0.2, 2.8),
                 (2.7, 2.05, 0.55, 2.4), (6.4, 0.45, 1.2, 1.85)))
    _hull(hull, ((-2.3, 1.02, 2.4, 3.1), (0.8, 0.84, 2.45, 3.47),
                 (2.35, 0.62, 2.3, 2.7)))
    for side in (-1, 1):
        wingtip = 5.25 * side
        _hull(hull, ((-5.15, 0.43, 0.55, 1.5), (-3.65, 0.68, 0.55, 1.72),
                     (-0.3, 0.35, 0.96, 1.5)), center_x=wingtip)
        hull.box((side * 3.2, 1.16, -2.3), (3.8, 0.36, 3.7))
        light.box((wingtip, 1.24, -5.18), (0.54, 0.34, 0.08))
        light.box((side * 1.67, 2.53, -0.35), (0.12, 0.07, 2.8))
    light.box((0, 2.81, 1.54), (1.12, 0.12, 0.15))
    return _prop("AshfieldDropship", hull.child("Fractured hull", BODY_MATERIAL),
                 light.child("Reserve power", GLOW_MATERIAL))


def _carrier():
    hull, light = Mesh(), Mesh()
    _hull(hull, ((-10.9, 2.75, -1.45, 1.55), (-5, 3.45, -1.6, 1.9),
                 (2.9, 2.2, -0.8, 1.45), (10, 0.42, -0.38, 0.95)))
    for side in (-1, 1):
        x = 4.7 * side
        _hull(hull, ((-9.1, 1.28, -0.8, 1.1), (-5, 1.55, -1.08, 1.4),
                     (0.65, 0.54, -0.55, 0.8)), center_x=x)
        hull.box((side * 3.7, 0.1, -4.2), (2.1, 0.5, 5.6))
        light.box((x, -0.1, -9.13), (1.37, 0.72, 0.06))
        light.box((side * 2.2, -0.7, -1.1), (0.11, 0.07, 4.4))
    return _prop("AshfieldCarrier", hull.child("Carrier", BODY_MATERIAL),
                 light.child("Flight lights", GLOW_MATERIAL))


def _bastion():
    stone, light = Mesh(), Mesh()
    stone.box((0, 0.6, 0), (5.8, 1.2, 5.25))
    stone.box((0, 2.0, -0.4), (4.4, 2.4, 3.7))
    for x in (-1.6, 1.6):
        stone.box((x, 3.9, 0.65), (1.23, 2.15, 2.25))
        stone.box((x, 4.98, 0.65), (1.65, 0.28, 2.65))
        light.box((x, 4.18, -0.5), (0.68, 0.26, 0.05))
    light.box((0, 2.19, -2.28), (1.8, 0.12, 0.05))
    return _prop("AshfieldBastion", stone.child("Revetment", BODY_MATERIAL),
                 light.child("Signal apertures", GLOW_MATERIAL))


def _rubble():
    wreckage, light = Mesh(), Mesh()
    _hull(wreckage, ((-2.9, 0.95, -0.1, 0.95), (-0.75, 1.3, -0.1, 2.0),
                      (2.35, 0.5, 0.05, 0.85)))
    wreckage.box((1.15, 0.56, 1.72), (0.87, 0.64, 1.62))
    wreckage.box((-1.46, 0.38, -0.9), (1.1, 0.65, 0.98))
    light.box((0.31, 0.55, -2.94), (0.6, 0.11, 0.06))
    return _prop("AshfieldRubble", wreckage.child("Hull debris", BODY_MATERIAL),
                 light.child("Broken conduit", GLOW_MATERIAL))


def _marker():
    metal, light = Mesh(), Mesh()
    metal.box((0, 0.12, 0), (1.05, 0.24, 1.05))
    metal.box((0, 0.48, 0), (0.37, 0.65, 0.43))
    light.box((0, 0.86, 0), (0.53, 0.18, 0.55))
    return _prop("AshfieldRouteLamp", metal.child("Stem", BODY_MATERIAL),
                 light.child("Guide light", GLOW_MATERIAL))


def _tusk(mesh, base, tip, width):
    def ring(center, half_width):
        x, y, z = center
        return [(x + dx * half_width, y, z + dz * half_width)
                for dx, dz in ((-1, -1), (-1, 1), (1, 1), (1, -1))]

    bottom = ring(base, width / 2)
    top = ring(tip, 0.075)
    _panel(mesh, bottom[::-1])
    for i in range(4):
        j = (i + 1) % 4
        _panel(mesh, (bottom[i], bottom[j], top[j], top[i]))
    _panel(mesh, top)


def _warband_outpost():
    scrap, light = Mesh(), Mesh()
    scrap.box((0, 0.64, 0), (10.8, 1.28, 6.8))
    scrap.box((0, 1.61, -2.7), (8.8, 0.80, 1.65))
    scrap.box((-3.75, 3.0, -1.8), (1.75, 4.05, 3.1))
    scrap.box((3.65, 3.6, -1.0), (2.3, 5.10, 4.25))
    scrap.box((0.55, 2.16, 2.25), (7.8, 2.1, 2.15))
    scrap.box((1.17, 3.75, 2.77), (4.9, 0.32, 1.45))
    _tusk(scrap, (-3.7, 2.8, -3.28), (-5.45, 6.3, -3.92), 1.32)
    _tusk(scrap, (3.64, 3.8, -2.9), (5.02, 7.45, -3.10), 1.55)
    for x, y, size in ((-1.75, 1.91, 0.76), (-0.1, 1.91, 0.92), (1.49, 1.91, 0.80)):
        _tusk(scrap, (x, y, -3.25), (x + 0.36, y + 1.18 * size, -3.65), size)
    for x, z, height in ((-4.25, 2.47, 7.4), (3.82, 2.3, 8.65)):
        scrap.box((x, height / 2, z), (0.24, height, 0.22))
        # Uneven plate banners read from a distance, including against gold fog.
        outer = x + (1.05 if x < 0 else -1.05)
        _panel(scrap, ((x, height - 2.55, z), (outer, height - 1.97, z),
                       (outer, height - 0.28, z), (x, height - 0.28, z)))
        light.box(((x + outer) / 2, height - 0.75, z - 0.035), (0.83, 0.15, 0.055))
    for x, z in ((-5.3, 0.8), (-5.6, 1.8), (5.5, 1.3)):
        scrap.box((x, 0.66, z), (0.98, 1.32, 1.29))
        light.box((x, 0.84, z - 0.64), (0.80, 0.10, 0.04))
    light.box((0, 1.66, -3.55), (5.9, 0.25, 0.08))
    light.box((3.65, 4.25, -3.18), (1.46, 0.18, 0.07))
    return _prop("AshfieldWarbandOutpost", scrap.child("Scrap jaw and banners", BODY_MATERIAL),
                 light.child("Furnace and signal lights", GLOW_MATERIAL))


def _flyover(carrier):
    signal = "AshfieldFleetPass"
    key = "AshfieldFlyover"
    children = carrier["object"]["children"]
    yaw = atan2(52, 15)
    for child in children:
        child["components"][0]["values"] = _point((0, 0, 0, 0, sin(yaw / 2), 0,
                                                    cos(yaw / 2), 1, 1, 1))
    path = (((0, 0, 0), (27, -0.8, 7.8), 2.2), ((27, -0.8, 7.8), (60, 5.5, 17.3), 2.7))
    script = "".join(f"TVehicle;{_point(start)};{_point(end)};{duration};"
                     for start, end, duration in path)
    vehicle = {"name": "Vehicle", "children": children, "components": [
        _transform(), {"type": "ScriptedTween", "Name": signal, "Script": script},
        {"type": "LevelEventReceiver", "EventId": signal, "ActionType": "ScriptedTweenTrigger"},
    ]}
    return _prop(key, vehicle), signal


def battlefield(phase_plan, *, siege=False):
    """Frame a clear route with ground wrecks and distant high silhouettes."""
    phase_starts = {}
    for phase in phase_plan["phases"]:
        phase_starts.setdefault(phase["name"], phase["start"])
    cut_times = [phase_starts[act[0]] for act in ACTS] + [phase_plan["duration"]]
    placements = []
    models = [_marker(), _rubble(), _dropship(), _bastion(), _carrier()]

    def map_position(z):
        # Keep each set piece in the same part of its act when the soundtrack changes.
        original_time = z / WORLD_UNITS_PER_SECOND
        for i, (_, start, end, _) in enumerate(ACTS):
            if original_time < end or i == len(ACTS) - 1:
                fraction = (original_time - start) / (end - start)
                return (cut_times[i] + fraction * (cut_times[i + 1] - cut_times[i])) * WORLD_UNITS_PER_SECOND

    def place(name, x, y, z, yaw=0, scale=1):
        placements.append(_placement(name, x, y, map_position(z), yaw, scale))

    marker_positions = [map_position(z) for z in
                        (9, 26, 42, 62, 80, 98, 116, 136, 154, 171, 191, 207, 224, 242, 259, 276)]
    markers = marker_positions[:1]
    for left, right in zip(marker_positions, marker_positions[1:]):
        count = max(1, ceil((right - left) / 33))
        markers.extend(left + (right - left) * i / count for i in range(1, count + 1))
    for z in markers:
        for x in (-6.7, 6.7):
            placements.append(_placement("AshfieldRouteLamp", x, -0.5, z))

    for i, z in enumerate((17, 32, 49, 69, 86, 101, 120, 130, 149, 175, 185,
                            199, 214, 228, 248, 270)):
        side = -1 if i % 2 else 1
        place("AshfieldRubble", side * (10.5 + i % 3), -0.55, z,
              yaw=side * (0.28 + 0.15 * (i % 4)), scale=0.85 + 0.13 * (i % 3))

    for x, z, yaw, scale in ((-19, 33, 0.34, 1.14), (21, 89, -0.65, 1.34),
                             (-22, 132, 0.62, 1.18), (-22, 211, -0.5, 1.38),
                             (21, 250, 0.44, 1.42)):
        place("AshfieldDropship", x, -0.68, z, yaw, scale)

    for x, z, yaw, scale in ((16, 50, -0.14, 1.13), (-17, 76, 0.2, 1.38),
                             (18, 112, 0.16, 1.2), (-18, 152, -0.3, 1),
                             (16, 182, 0.24, 1.17), (18, 220, -0.3, 1.4),
                             (-18, 252, 0.14, 1.4), (19, 278, -0.24, 1.5)):
        if siege and z in (50, 112, 220, 278):
            side = -1 if x < 0 else 1
            place("AshfieldWarbandOutpost", side * (abs(x) + 3.6), -0.6, z, yaw, scale)
        else:
            place("AshfieldBastion", x, -0.6, z, yaw, scale)

    for x, y, z, yaw, scale in ((36, 13, 76, -0.2, 1.15), (-39, 18, 130, 0.35, 1.5),
                                (35, 15, 217, -0.5, 1.48), (-39, 19, 244, 0.28, 1.52),
                                (38, 18, 279, -0.35, 1.45)):
        place("AshfieldCarrier", x, y, z, yaw, scale)

    art = {"staticProps": placements, "staticCullingRanges": [], "propsDictionary": models}
    events = ()
    if siege:
        time = phase_starts["Finale"]
        models.append(_warband_outpost())
        flyover, signal = _flyover(_carrier())
        models.append(flyover)
        art["dynamicProps"] = [_placement("AshfieldFlyover", -27, 12.4,
                                          time * WORLD_UNITS_PER_SECOND + 45, scale=1.6)]
        art["dynamicCullingRanges"] = []
        events = ((time, signal),)

    return Stage(dict(COLORS), art, events, "Fantasy")
