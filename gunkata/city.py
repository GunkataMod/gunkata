"""Original city districts and off-course vehicles for the two private charts."""

from math import cos, floor, pi, sin, sqrt

from .cinematic import BODY_MATERIAL, GLOW_MATERIAL, Mesh, Stage, _placement, _point, _prop, _transform
from .export import WORLD_UNITS_PER_SECOND

COLORS = {
    "derezzed": {
        "Arrival": "315984",
        "Pursuit": "5364A0",
        "Blackout": "315F68",
        "Finale": "78537C",
    },
    "genesis": {
        "Arrival": "574D76",
        "Pursuit": "996444",
        "Blackout": "466172",
        "Finale": "AE7F4F",
    },
}
LIGHTING = {
    # Separate skyline density and luminous accents from the building color.
    "derezzed": {
        "Arrival": ("52759F", "D4EDFF"),
        "Pursuit": ("5D75AF", "A9E9FF"),
        "Blackout": ("3D7982", "C1FFEE"),
        "Finale": ("916894", "FFC3EA"),
    },
    "genesis": {
        "Arrival": ("6F7298", "D7CFFF"),
        "Pursuit": ("B58161", "FFE7BB"),
        "Blackout": ("63828E", "CCF5FF"),
        "Finale": ("C7905F", "FFF2D3"),
    },
}
# Props with distinctive silhouettes need to enter the view earlier than low lane lights.
SIGHTLINE_SLICES = {
    "CityTerminal": 3, "CitySpire": 4, "CityPowerPlant": 3, "CitySkybridge": 5,
    "CityObelisk": 4, "CityArcade": 3, "CityCrownGate": 6, "CitySolarEngine": 6,
    "CityPulseExchange": 7, "CityAureoleHall": 8,
}


def _subtract(a, b):
    return tuple(x - y for x, y in zip(a, b))


def _dot(a, b):
    return sum(x * y for x, y in zip(a, b))


def _normal(a, b, c):
    u, v = _subtract(b, a), _subtract(c, a)
    n = (u[1] * v[2] - u[2] * v[1],
         u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0])
    length = sqrt(_dot(n, n))
    return tuple(axis / length for axis in n)


class SolidMesh(Mesh):
    """One outward winding per face, with matching flat normals."""

    def face(self, corners, normal=None):
        corners = tuple(corners)
        normal = normal or _normal(*corners[:3])
        start = len(self.verts)
        self.verts.extend(_point(corner) for corner in corners)
        self.normals.extend([_point(normal)] * len(corners))
        for i in range(1, len(corners) - 1):
            self.tris.extend((start, start + i, start + i + 1))

    def loft(self, sections):
        """Build a bevelled shell from (z, half width, belly, roof) rings."""
        rings = [
            ((-width, bottom, z), (width, bottom, z), (width, top, z), (-width, top, z))
            for z, width, bottom, top in sections
        ]
        self.face(rings[0][::-1])
        for back, front in zip(rings, rings[1:]):
            for i, a in enumerate(back):
                j = (i + 1) % len(back)
                self.face((a, back[j], front[j], front[i]))
        self.face(rings[-1])

    def column(self, x, z, levels, sides=8):
        rings = [tuple((x + radius * cos(i * 2 * pi / sides), height,
                        z + radius * sin(i * 2 * pi / sides))
                       for i in range(sides)) for height, radius in levels]
        self.face(rings[0])
        for lower, upper in zip(rings, rings[1:]):
            for i in range(sides):
                j = (i + 1) % sides
                self.face((lower[i], upper[i], upper[j], lower[j]))
        self.face(rings[-1][::-1])

    def tire(self, z, inner, outer, half_width, *, hub_y=0.81):
        """Give a ring front, back, inner wall and outer wall."""
        def rim(x, radius, angle):
            return (x, hub_y + radius * sin(angle), z + radius * cos(angle))

        for index in range(12):
            a, b = (i * pi / 6 for i in (index, index + 1))
            for side in (-1, 1):
                x = half_width * side
                face = (rim(x, inner, a), rim(x, outer, a),
                        rim(x, outer, b), rim(x, inner, b))
                self.face(face if side < 0 else face[::-1])
            for radius, inside in ((outer, False), (inner, True)):
                face = (rim(-half_width, radius, a), rim(half_width, radius, a),
                        rim(half_width, radius, b), rim(-half_width, radius, b))
                self.face(face[::-1] if inside else face)


def _model(key, solid, light, part, accent):
    return _prop(key, solid.child(part, BODY_MATERIAL), light.child(accent, GLOW_MATERIAL))


def _bike():
    body, glow = SolidMesh(), SolidMesh()
    # Wedge nose, low tail and a broad central shell cover the dark tire hubs.
    body.loft(((-2.23, .19, .66, .95), (-1.44, .39, .63, 1.28),
               (-.73, .61, .51, 1.45), (.46, .58, .43, 1.28),
               (1.32, .45, .63, 1.22), (2.17, .19, .69, .87)))
    body.loft(((-1.36, .24, 1.30, 1.42), (-.98, .34, 1.29, 1.52),
               (-.41, .32, 1.26, 1.49)))
    # Separate angular rider torso and helmet give the vehicle a clear silhouette.
    body.loft(((-.89, .18, 1.35, 1.63), (-.49, .31, 1.40, 1.92),
               (.21, .27, 1.55, 2.03), (.48, .19, 1.66, 1.88)))
    body.loft(((.10, .18, 1.90, 2.18), (.24, .23, 1.87, 2.24),
               (.48, .20, 1.86, 2.19), (.63, .16, 1.95, 2.08)))
    for side in (-1, 1):
        body.box((side * .27, 1.60, .49), (.19, .18, .67))
        body.box((side * .24, 1.24, -.54), (.18, .44, .73))
        glow.box((side * .59, .99, -.13), (.075, .085, 1.18))
        glow.box((side * .34, .94, 1.30), (.065, .075, .62))
    for z in (-1.41, 1.37):
        body.tire(z, .32, .79, .25)
        # Recessed running lights, with positive thickness beyond the tire sidewalls.
        glow.tire(z, .62, .75, .267)
    glow.box((0, 2.015, .62), (.32, .071, .048))
    glow.box((0, .85, 2.17), (.33, .090, .048))
    glow.box((0, .86, -2.21), (.30, .055, .055))
    return _model("CityIonBike", body, glow, "Bike and rider", "Wheel channels and visor")


def _edge():
    body, glow = SolidMesh(), SolidMesh()
    body.box((0, .16, 0), (.77, .32, 8.4))
    for z in (-4.15, 4.15):
        body.box((0, .46, z), (.92, .50, .32))
    glow.box((0, .337, 0), (.36, .035, 7.7))
    return _model("CityGuide", body, glow, "Roadside sill", "Lane markers")


def _terminal():
    body, glow = SolidMesh(), SolidMesh()
    body.box((0, 1.22, 0), (6.2, 2.44, 10.6))
    body.box((.75, 3.72, -1.29), (3.65, 3.1, 7.8))
    body.box((0, 5.45, -1.30), (6.55, .48, 8.4))
    body.box((-2.75, 3.02, .30), (.67, 1.92, 6.7))
    glow.box((0, 5.52, -5.51), (6.2, .12, .065))
    for x in (-3.12, 3.12):
        glow.box((x, 1.80, 0), (.06, .16, 9.64))
    # Street level bays, overhead signal plates and a pair of rooftop vents.
    for sign in (-1, 1):
        for z in (-3.35, -.55, 2.36):
            x = sign * 3.13
            body.box((x, 1.25, z), (.18, 1.95, 2.25))
            glow.box((x + sign * .10, 1.77, z), (.075, .64, 1.75))
            body.box((x + sign * .14, 2.18, z), (.38, .19, 2.45))
        body.box((sign * 2.55, 2.45, -5.45), (.35, .31, .39))
        glow.box((sign * 2.55, 2.56, -5.68), (.31, .09, .06))
    for x, z, height in ((-1.53, -3.05, .65), (1.76, .53, .52)):
        body.box((x, 5.75, z), (.90, height, .78))
        body.box((x, 6.01, z), (1.07, .14, .92))
    glow.box((.7, 3.82, -5.21), (2.24, .35, .08))
    return _model("CityTerminal", body, glow, "Terminal", "Concourse lights")


def _tower():
    body, glow = SolidMesh(), SolidMesh()
    body.box((0, 1.7, 0), (7.2, 3.4, 8.2))
    body.box((0, 7.32, 0), (5.74, 9.7, 6.4))
    body.box((.8, 13.05, .65), (3.52, 3.15, 4.6))
    body.box((.8, 15.25, .71), (1.0, 1.55, 1.25))
    for side in (-1, 1):
        glow.box((side * 2.9, 8.45, -.86), (.052, 7.01, .14))
        glow.box((0, 10.55, side * 3.22), (4.58, .16, .05))
    for height, width in ((5.2, 4.4), (7.1, 3.55), (8.8, 4.0)):
        for z in (-3.25, 3.25):
            glow.box((-.12, height, z), (width, .13, .075))
    body.box((1.58, 14.96, 1.31), (.35, 1.65, .39))
    glow.box((1.58, 15.78, 1.31), (.44, .13, .48))
    glow.box((.8, 15.72, .71), (.14, .15, 1.4))
    return _model("CitySpire", body, glow, "Stepped tower", "Beacon lights")


def _plant():
    body, glow = SolidMesh(), SolidMesh()
    body.box((0, 2.5, 0), (8.2, 5.0, 12.8))
    body.box((.7, 5.65, .5), (7.8, 1.3, 8.5))
    body.box((1.35, 7.1, -.5), (2.2, 2.2, 5.5))
    for z in (-4.0, 0.0, 3.5):
        body.box((-4.38, 2.18, z), (.62, 3.25, 1.05))
        body.box((4.38, 2.18, z), (.62, 3.25, 1.05))
        glow.box((-4.70, 2.80, z), (.07, 1.40, .17))
        glow.box((4.70, 2.80, z), (.07, 1.40, .17))
    # Ceramic stacks, access shutter seams and an exposed feeder route.
    for x, z in ((-2.32, -1.9), (3.13, 2.88)):
        body.column(x, z, ((5.0, .53), (6.15, .53), (8.38, .41), (8.63, .57)), 6)
        glow.column(x, z, ((8.21, .46), (8.35, .46)), 6)
    for height in (1.25, 1.95, 2.65, 3.35):
        body.box((.46, height, -6.43), (4.58, .098, .10))
    glow.box((0, 5.4, -6.43), (4.9, .15, .07))
    return _model("CityPowerPlant", body, glow, "Power plant", "Switchboard lights")


def _span():
    body, glow = SolidMesh(), SolidMesh()
    # Underside is at 7.6 world units, leaving the playable corridor clear.
    for x in (-9, 9):
        body.box((x, 4.1, 0), (3.1, 8.2, 4.9))
        body.box((x, .65, 0), (4.45, 1.3, 6.25))
        glow.box((x, 4.95, -2.48), (.55, 5.0, .07))
    body.box((0, 8.63, 0), (18.8, 2.06, 4.9))
    body.box((0, 9.89, .3), (16.4, .63, 3.6))
    # Alternating vent panels sit above the beams and a narrow locator stripe.
    for x in (-6.1, -3.05, 0, 3.05, 6.1):
        body.box((x, 9.45, -2.47), (2.25, .54, .18))
        glow.box((x, 9.44, -2.57), (1.60, .10, .055))
    glow.box((0, 8.94, -2.48), (15.31, .18, .065))
    return _model("CitySkybridge", body, glow, "Skybridge", "Signal bar")


def _monolith():
    body, glow = SolidMesh(), SolidMesh()
    body.box((0, .53, 0), (6.7, 1.06, 7.15))
    body.box((0, 1.54, 0), (5.7, 1.16, 6.15))
    body.box((0, 6.52, 0), (4.5, 9.45, 4.9))
    body.box((0, 12.14, 0), (3.33, 2.0, 3.56))
    body.box((-.32, 13.75, 0), (2.06, 1.65, 2.30))
    for x in (-1.25, 1.25):
        glow.box((x, 6.73, -2.48), (.24, 6.5, .065))
    for y in (4.2, 5.45, 6.72, 7.95):
        body.box((0, y, -2.43), (2.17, .28, .30))
        glow.box((0, y, -2.59), (1.75, .10, .06))
    glow.box((0, 10.25, -2.49), (3.32, .19, .08))
    glow.box((-.32, 13.75, -1.18), (.56, .3, .12))
    return _model("CityObelisk", body, glow, "Terraced monolith", "Cut inscriptions")


def _arcade():
    body, glow = SolidMesh(), SolidMesh()
    body.box((0, .75, 0), (7.9, 1.5, 14.3))
    for z in (-5.05, 0, 5.05):
        for x in (-3.4, 3.4):
            body.box((x, 4.2, z), (.92, 5.4, 1.0))
            glow.box((x, 4.57, z - .52), (.27, 2.8, .06))
    body.box((0, 7.23, 0), (7.85, 1.02, 13.0))
    body.box((0, 8.06, 0), (6.5, .7, 11.6))
    for x in (-3.93, 3.93):
        glow.box((x, 7.32, 0), (.065, .13, 12.1))
    return _model("CityArcade", body, glow, "Columned gallery", "Gallery lights")


def _solar_engine():
    body, glow = SolidMesh(), SolidMesh()
    body.column(0, 0, ((0, 4.2), (1.2, 4.2), (1.8, 3.0), (6.7, 3.0), (8.2, 3.85)))
    glow.column(0, 0, ((7.82, 3.87), (8.02, 3.99)))
    for sign in (-1, 1):
        body.box((sign * 2.45, 8.62, 0), (1.08, 4.3, 1.75))
        glow.box((sign * 2.45, 9.39, -0.92), (.18, 2.93, .10))
    body.column(0, 0, ((8.6, 1.46), (9.75, 2.47), (12.6, 2.08), (13.4, 1.15)))
    glow.column(0, 0, ((9.67, 2.49), (9.84, 2.53)))
    glow.column(0, 0, ((11.57, 2.27), (11.73, 2.32)))
    return _model("CitySolarEngine", body, glow, "Solar engine", "Concentric reactor bands")


def _gate():
    body, glow = SolidMesh(), SolidMesh()
    for side in (-1, 1):
        x = side * 12
        body.box((x, 1.0, 0), (6.2, 2.0, 8.2))
        body.box((x, 7.2, 0), (4.65, 11.6, 6.3))
        body.box((x, 13.6, .30), (3.3, 2.7, 4.45))
        glow.box((x, 7.05, -3.19), (.74, 8.4, .09))
    body.box((0, 13.7, -.12), (22.9, 2.10, 5.05))
    body.box((0, 16.45, .23), (12.8, 3.64, 4.3))
    body.box((0, 18.77, .39), (6.3, 1.56, 3.55))
    glow.box((0, 16.9, -1.96), (1.03, 3.05, .085))
    glow.box((0, 14.44, -2.70), (19.3, .17, .08))
    return _model("CityCrownGate", body, glow, "Crown gate", "Ceremonial lighting")


def _oculus(mesh, center_y, z, inner, outer, depth, sides, start=0):
    """Build an extruded annulus in the plane that faces the approach."""
    def point(radius, angle, dz):
        return (radius * cos(angle), center_y + radius * sin(angle), z + dz)

    front, back = -depth / 2, depth / 2
    for index in range(sides):
        a, b = (start + i * 2 * pi / sides for i in (index, index + 1))
        mesh.face((point(inner, a, front), point(inner, b, front),
                   point(outer, b, front), point(outer, a, front)))
        mesh.face((point(inner, a, back), point(outer, a, back),
                   point(outer, b, back), point(inner, b, back)))
        mesh.face((point(outer, a, front), point(outer, b, front),
                   point(outer, b, back), point(outer, a, back)))
        mesh.face((point(inner, a, front), point(inner, a, back),
                   point(inner, b, back), point(inner, b, front)))


def _pulse_exchange():
    body, glow = SolidMesh(), SolidMesh()
    body.box((0, .58, 0), (23.8, 1.16, 8.2))
    body.box((0, 5.15, 1.4), (14.0, 8.2, 2.6))
    for side in (-1, 1):
        x = side * 9.0
        body.box((x, 4.45, 0), (5.75, 8.4, 7.8))
        body.box((x, 8.85, 1.3), (3.65, 2.8, 4.2))
        body.box((x - .85 * side, 10.9, 1.8), (2.45, 2.1, 3.5))
        body.box((x, 3.25, -4.0), (4.25, .34, .36))
        glow.box((x, 3.25, -4.23), (3.92, .14, .08))
        glow.box((x + 1.1 * side, 5.35, -3.95), (.19, 4.10, .09))
        glow.box((x - .63 * side, 9.85, -.85), (.24, 1.9, .09))
    body.loft(((-2.6, 5.0, 7.7, 9.45), (-.35, 5.3, 7.5, 11.1),
               (3.2, 5.65, 7.6, 12.3)))
    _oculus(body, 6.0, -2.77, 2.6, 4.20, 1.75, 8, pi / 8)
    _oculus(glow, 6.0, -3.67, 2.93, 3.24, .10, 8, pi / 8)
    glow.box((0, 6.0, -1.91), (2.47, .37, .15))
    glow.box((0, 6.0, -1.88), (.41, 2.27, .14))
    for x in (-6.1, -3.05, 3.05, 6.1):
        glow.box((x, 1.40, -4.15), (1.70, .13, .10))
    return _model("CityPulseExchange", body, glow, "Exchange frontage", "Octagonal core")


def _aureole_hall():
    body, glow = SolidMesh(), SolidMesh()
    body.box((0, .45, 0), (33.7, .90, 11.5))
    body.box((0, 1.05, .4), (30.2, .47, 9.4))
    body.box((0, 6.6, 1.35), (14.4, 10.8, 7.6))
    body.loft(((-2.7, 6.2, 11.1, 12.0), (-.8, 6.8, 10.9, 13.6),
               (3.6, 7.2, 11.1, 15.5)))
    for side in (-1, 1):
        x = side * 11.85
        body.box((x, 4.7, .95), (8.9, 8.1, 7.8))
        body.box((x, 9.1, .20), (7.9, .76, 6.3))
        body.column(x, .4, ((9.45, 2.75), (13.8, 2.75), (14.2, 2.42),
                            (15.6, 2.42), (17.3, .95)), 8)
        glow.box((x, 11.25, -2.41), (.41, 2.68, .10))
        for shift in (-2.25, 0, 2.25):
            column_x = x + shift
            body.column(column_x, -3.31, ((1.15, .53), (1.75, .53), (2.15, .34),
                                          (7.75, .30), (8.25, .51)), 8)
            glow.box((column_x, 4.62, -3.69), (.13, 4.2, .08))
        glow.box((x, 8.25, -3.53), (6.80, .14, .08))
    _oculus(body, 7.72, -2.62, 2.36, 3.75, .98, 16)
    _oculus(glow, 7.72, -3.15, 2.74, 3.00, .13, 16)
    for x, height in ((-1.3, 2.4), (-.66, 3.6), (0, 4.24), (.66, 3.6), (1.3, 2.4)):
        glow.box((x, 7.64, -3.07), (.13, height, .10))
    glow.box((0, 2.33, -2.46), (2.34, 2.68, .13))
    return _model("CityAureoleHall", body, glow, "Gate hall and colonnades", "Oculus and pipe lights")


def _bike_motion(model, name, signal, path):
    moves = "".join(
        f"TVehicle;{_point(start)};{_point(end)};{duration};"
        for start, end, duration in path
    )
    def animated(part, children, script):
        return {"name": part, "children": children, "components": [
            _transform(),
            {"type": "ScriptedTween", "Name": f"{signal}{part}", "Script": script},
            {"type": "LevelEventReceiver", "EventId": signal, "ActionType": "ScriptedTweenTrigger"},
        ]}

    # Independent transform channels let the rider lean during the translation.
    turn = 9 if path[0][1][0] > 0 else -9
    rotation = f"RRider;0,0,0;0,0,{turn};{path[0][2]};RRider;0,0,{turn};0,0,0;{path[1][2]};"
    rider = animated("Rider", model["object"]["children"], rotation)
    return _prop(name, animated("Vehicle", [rider], moves))


def city(arrangement, track, *, motion=True, enemy_set=None):
    """Build scenery against the arrangement's four named musical sections."""
    starts = {phase["name"]: phase["start"] for phase in reversed(arrangement["phases"])}
    arrival, pursuit, blackout, finale = (starts[key] for key in COLORS[track])
    duration = arrangement["duration"]
    props, cues = [], []
    ranges, moving_ranges = {}, {}

    def place(name, x, at, *, yaw=0, scale=1, y=-.55):
        distance = at * WORLD_UNITS_PER_SECOND
        instance = _placement(name, x, y, distance, yaw, scale)
        if name in SIGHTLINE_SLICES:
            current_slice = floor(distance / 16)
            window = (max(-1, current_slice - SIGHTLINE_SLICES[name]), current_slice + 2)
            ranges.setdefault(window, []).append(instance)
        else:
            props.append(instance)

    def landmark_pair(name, at, left, right=None, *, scale=1, stagger=0, yaw=.12):
        place(name, -left, at, yaw=yaw, scale=scale)
        place(name, left if right is None else right, at + stagger, yaw=-yaw, scale=scale)

    def road(start, end, spacing):
        at = start
        while at < end:
            landmark_pair("CityGuide", at, 6.35, yaw=0)
            at += spacing

    def mover(model, name, signal, at, x, ahead, scale, path):
        models.append(_bike_motion(model, name, signal, path))
        player_distance = at * WORLD_UNITS_PER_SECOND
        marker = floor(player_distance / 16)
        window = (max(-1, marker - 2), marker + 5)
        instance = _placement(name, x, -.50, player_distance + ahead, scale=scale)
        moving_ranges.setdefault(window, []).append(instance)
        cues.append((at, signal))

    if track == "derezzed":
        models = [_edge(), _terminal(), _tower(), _plant(), _span(), _pulse_exchange()]
        road(arrival + 2, 16, 6)
        road(pursuit + 4, blackout - 2, 8.5)
        road(finale - .5, duration - .4, 4.7)
        for at in (5, 13, 24):
            landmark_pair("CityTerminal", arrival + at, 14.5, 18, stagger=1.1,
                          scale=1.12 if at == 13 else 1)
        place("CitySkybridge", 0, pursuit - 4)
        for at, side in ((3, -1), (11, 1), (17, -1), (25, 1), (33, -1), (39, 1)):
            if pursuit + at >= blackout - 2:
                continue
            place("CityPowerPlant", side * 15, pursuit + at, yaw=side * .17)
            place("CitySpire", -side * 22, pursuit + at + 1.9,
                  scale=1.30 if at % 3 == 0 else 1.05)
        place("CitySkybridge", 0, blackout + 4, scale=1.08)
        place("CitySpire", -19, blackout + 8, scale=1.48)
        landmark_pair("CityPowerPlant", finale + 1.5, 14.6, 19, stagger=1.5, scale=1.12)
        place("CitySkybridge", 0, finale + 4, scale=1.14)
        place("CityPulseExchange", 0, duration + 28 / WORLD_UNITS_PER_SECOND, scale=1.10)
        if motion:
            bike = _bike()
            for index, (at, side) in enumerate(((arrival + 5.75, -1), (pursuit + 2, 1),
                                                (pursuit + 22, -1), (finale + 5.2, 1))):
                # Approach from just behind and beyond the player's shoulder.
                # Match the lane briefly while pulling ahead, then peel away outside it.
                sweep_in = (-side * .92, .06, 14)
                peel_out = (side * 1.2, .05, 35)
                mover(bike, f"CityOvertake{index + 1}", f"GunkataOvertake{index + 1}",
                      at, side * 9.6, -4.5, 1.50,
                      (((0, 0, 0), sweep_in, 1.48), (sweep_in, peel_out, 2.45)))
        else:
            # Static export has a single parked machine in the off-course concourse.
            models.append(_bike())
            place("CityIonBike", 11.7, arrival + 11.7, yaw=.45, scale=1.26)
    else:
        models = [_edge(), _tower(), _monolith(), _arcade(), _gate(), _solar_engine(), _aureole_hall()]
        # The approach mixes isolated terraced silhouettes with a low gallery.
        road(arrival + 3, pursuit - 1, 8)
        for at, side, size in ((7, -1, 1.04), (14, 1, 1.20), (21, -1, 1.34), (28, 1, 1.20)):
            place("CityObelisk", side * 16, arrival + at, yaw=side * .17, scale=size)
            place("CityArcade", -side * 22, arrival + at + 3.0, yaw=-side * .12)
        place("CityCrownGate", 0, pursuit + 2, scale=1.12)
        # The long groove opens into colonnades, an industrial skyline and large ceremonial frames.
        span = blackout - pursuit
        plan = (
            (.08, "CityArcade", 14.5, 17.6, 1.15),
            (.15, "CityArcade", 15.5, 14.8, 1.23),
            (.24, "CityObelisk", 21.6, 15.9, 1.36),
            (.33, "CitySpire", 20, 23.5, 1.62),
            (.39, "CitySpire", 18, 20.1, 1.31),
            (.46, "CityArcade", 16.8, 15.3, 1.27),
            (.55, "CityObelisk", 15.4, 23.8, 1.50),
            (.62, "CityArcade", 16.5, 17.8, 1.26),
            (.69, "CitySpire", 24, 19.7, 1.66),
            (.77, "CityObelisk", 19.5, 17.7, 1.70),
            (.87, "CityArcade", 20.9, 15.4, 1.16),
            (.94, "CityObelisk", 16.1, 21.8, 1.24),
        )
        for ratio, name, left, right, scale in plan:
            at = pursuit + span * ratio
            landmark_pair(name, at, left, right, scale=scale, stagger=2.8)
            if name == "CityArcade":
                road(at - 2.5, at + 3.5, 5.4)
        place("CitySolarEngine", 22, pursuit + span * .485, scale=1.42)
        place("CityCrownGate", 0, pursuit + span * .51, scale=1.13)
        place("CityCrownGate", 0, pursuit + span * .82)
        # An open interval creates distance from the next portal.
        place("CityObelisk", 22, blackout + 7, scale=1.13)
        place("CitySpire", -27, blackout + 15, scale=1.39)
        place("CityArcade", 20, blackout + 22)
        place("CityCrownGate", 0, finale + 2.7, scale=1.24)
        place("CitySolarEngine", -22.3, finale + 9.3, scale=1.72)
        road(finale - 1.6, duration - .75, 3.8)
        for at, left, right, size in ((7, 15.3, 16.7, 1.37),
                                      (10.8, 19, 14.3, 1.21),
                                      (14, 17.3, 18.4, 1.50)):
            landmark_pair("CityObelisk", finale + at, left, right, scale=size, stagger=1.35)
        place("CityAureoleHall", 0, duration + 30 / WORLD_UNITS_PER_SECOND, scale=1.06)
        # One courier exits ahead of the player after the last gate opens.
        if motion:
            signal = "GunkataGateCourier"
            mover(_bike(), "CityGateCourier", signal, finale + 4.3, 9.1, 4, 1.44, (
                ((0, 0, 0), (-.45, 0, 10), 1.4), ((-.45, 0, 10), (2.2, .05, 31), 2.7),
            ))

    def windows(groups):
        return [{"range": f"{lo},{hi}", "members": groups[(lo, hi)]}
                for lo, hi in sorted(groups)]

    art = {"staticProps": props, "staticCullingRanges": windows(ranges),
           "propsDictionary": models, "dynamicProps": [],
           "dynamicCullingRanges": windows(moving_ranges)}
    return Stage(dict(COLORS[track]), art, tuple(cues),
                 enemy_set or ("Robots" if track == "derezzed" else "Normal"),
                 lighting=dict(LIGHTING[track]))
