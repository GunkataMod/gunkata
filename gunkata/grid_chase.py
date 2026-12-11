"""Original digital racing city for the private Derezzed chart."""

from math import cos, floor, pi, sin

from .blocking import DEPTH
from .cinematic import BODY_MATERIAL, GLOW_MATERIAL, Stage, _placement, _point, _prop, _transform
from .city import SolidMesh
from .export import WORLD_UNITS_PER_SECOND
from .grid_finale import finale_hazards
from .grid_rhythm import DEBRIS_DODGE, ESCAPE_DODGES, VIADUCT_MOVES
from .grid_riders import LEAD, ONCOMING_CUES, add_riders
from .terrain import ROAD_Y

ACCENT_MATERIAL = "(DoNotEdit)LiveMat_GlowInvert"

# Foot soldiers use the native raceway, including the road in front of the decks.
_MARKS = (
    (2.17, "Launch lane scout", 0, "Far"),
    (6.17, "West stall exit", -2.50, "Near"),
    (6.17, "East stall exit", 2.50, "Near"),
    (12.17, "West concourse", -2.8, "Middle"),
    (16.17, "East timing gate", 3.1, "Near"),
    (23.17, "Marshal entry", 0, "Middle"),
    (30.17, "West marshal deck approach", -3.0, "Middle"),
    (30.17, "East marshal deck approach", 3.0, "Middle"),
    (40.17, "West gallery approach", -3.8, "Middle"),
    (40.17, "East gallery approach", 3.8, "Middle"),
    (42.17, "Arena floor charge", 0, "Near"),
    (49.17, "West arena exit", -2.9, "Near"),
    (55.17, "East service watch", 3.0, "Middle"),
    (62.17, "West viaduct watch", -3.6, "Middle"),
    (64.17, "Lower viaduct response", 2.8, "Near"),
    (72.17, "Escape lane", -2.65, "Near"),
    (72.17, "Ramp approach", 3.2, "Middle"),
    (76.17, "Beyond the fracture", 2.5, "Middle"),
    (87.17, "Dark interval scout", -2.4, "Far"),
    (92.17, "West core marshal", -3.4, "Middle"),
    (92.17, "East core marshal", 3.4, "Middle"),
    (98.17, "Crown cutoff", -3.2, "Middle"),
    (98.17, "Core platform approach", 3.2, "Middle"),
    (101.17, "Core lane keeper", 0, "Near"),
)
_DECKS = (
    (40.17, -5.9, 2), (40.17, 5.9, 2),
    (55.17, 5.3, 1), (62.17, -5.7, 2), (72.17, 5.4, 1),
    (92.17, -5.6, 1), (92.17, 5.6, 1), (98.17, 5.4, 1),
)
COLORS = {
    "Arrival": "234A59", "Pursuit": "234A59",
    "Blackout": "1C2742", "Finale": "493152",
}
# Take 12: the arrival as bright as the arena (nothing in the first 11 s darker than the drop), and the relay
# break's dark look a step lighter (ten seconds of near-black slabs at the desk).
LIGHTING = {
    "Arrival": ("347789", "C7FFF9"), "Pursuit": ("347789", "C7FFF9"),
    "Blackout": ("3A4866", "A4C6EE"), "Finale": ("795773", "FFE3F0"),
}
CARRIER_ENTRY = "GunkataGridCarrierEntry"
CARRIER_BREAK = "GunkataGridCarrierBreak"
LAUNCH_OPEN = "GunkataGridLaunchOpen"
RELAY_TRIP = "GunkataGridRelayTrip"
LANE_GATES = (
    (54.671, 55.175, "GunkataGridViaductFirstGate", -1),
    (71.188, ESCAPE_DODGES[0][0], "GunkataGridEscapeFirstGate", -1),
    (73.174, ESCAPE_DODGES[1][0], "GunkataGridEscapeSecondGate", 1),
    (75.174, ESCAPE_DODGES[2][0], "GunkataGridEscapeThirdGate", -1),
)
FLYOVERS = (
    (53.170, 58.170, "GunkataGridPortInterdictor", -1),
    (57.170, 62.170, "GunkataGridStarboardInterdictor", 1),
)
# The short-limbo bar is 0.75 units thick and centered a half unit past the cue plane.
LIMBO_CENTER_AHEAD = .50
# Take 12 (derezzed): each interdictor lands beside the lane on the side it comes in over, its hull SHIP_ASIDE m out
# (the first, Port, on the left; the second on the right) with one wing over the lane as the duck; its crew stand on its deck: (top in metres, depth
# from the ship's centre).
SHIP_ASIDE = 5.3
SHIP_DECK = (2.35, 0.0)


def grid_marks(arrangement):
    """Return the physical staging marks for the chart and its authored scenery."""
    duration = arrangement["duration"]
    return tuple((at, name, x, ROAD_Y, at*WORLD_UNITS_PER_SECOND + DEPTH[proximity], proximity)
                 for at, name, x, proximity in _MARKS if at < duration - 1.4)


def _extrude(mesh, points, near, far):
    """Solid prism across Z with outward normals and planar triangles."""
    twice_area = sum(x1*y2 - x2*y1 for (x1, y1), (x2, y2) in
                     zip(points, points[1:] + points[:1]))
    if twice_area < 0:
        points = points[::-1]
    a = tuple((x, y, near) for x, y in points)
    b = tuple((x, y, far) for x, y in points)
    mesh.face(a[::-1])
    mesh.face(b)
    for i in range(len(points)):
        j = (i + 1) % len(points)
        mesh.face((a[i], a[j], b[j], b[i]))


def _piece(name, shell, light, accent=None):
    parts = [shell.child("Enclosure", BODY_MATERIAL), light.child("Signal strips", GLOW_MATERIAL)]
    if accent:
        parts.append(accent.child("Secondary signal", ACCENT_MATERIAL))
    return _prop(name, *parts)


def _tween(action, part, start, end, duration):
    return f"{action}{part};{_point(start)};{_point(end)};{duration:g};"


def _back(script, wait, rest=None):
    """`script` with a wait of `wait` seconds and a 0.01 s jump of every property it moved back to rest
    appended, so the prop ends the run as it began (a replay starts from the state the last run left:
    docs/worlds.md, "Set pieces must survive a replay"). Rest is each property's first start value
    unless `rest` ({'T'|'R'|'S': values}) says otherwise (a node whose authored pose is not its first step)."""
    import re

    first, last = {}, {}
    for kind, part, start, end in re.findall(r"([TRS])([^;]+);([^;]+);([^;]+);[^;]+;", script):
        first.setdefault((kind, part), start)
        last[(kind, part)] = end
    jumps = ""
    for (kind, part), end in last.items():
        home = _point(rest[kind]) if rest and kind in rest else first[(kind, part)]
        if [round(float(v), 4) for v in end.split(",")] != [round(float(v), 4) for v in home.split(",")]:
            jumps += f"{kind}{part};{end};{home};0.01;"
    return script + (f"W{max(.01, wait):.4g};" + jumps if jumps else "")


def _animated(name, children, signal, script):
    return {"name": name, "children": children, "components": [
        _transform(),
        {"type": "ScriptedTween", "Name": f"{signal}{name}", "Script": script},
        {"type": "LevelEventReceiver", "EventId": signal, "ActionType": "ScriptedTweenTrigger"},
    ]}


LEG = 1.0      # s: the longest leg of a motion cut into legs (docs/worlds.md, "Set pieces must survive a restart")


def _legs(name, signal, op, segments, children, cue, longest=LEG):
    """A motion cut into legs of at most `longest` seconds, each a node of its own fired by its own event, the
    first outermost: no script runs on after a restart and none waits. `segments` are [(delta, seconds)] in the
    frame of the chain's parent ('T' moves, or 'R' turns about one axis, which add); each node rests at no
    offset. The first leg's event is `signal` itself, the others `signal` + 'Leg1', 'Leg2'... (two chains may
    share them). -> (the outermost node holding `children` at the bottom of the chain, [(seconds, event id)])."""
    from math import ceil

    pieces = []
    for delta, seconds in segments:
        count = max(1, ceil(seconds / longest - 1e-9))
        pieces += [(tuple(v / count for v in delta), seconds / count)] * count
    names = [signal if index == 0 else f"{signal}Leg{index}" for index in range(len(pieces))]
    events, at = [], cue
    for event, (delta, seconds) in zip(names, pieces):
        events.append((round(at, 4), event))
        at += seconds
    node = None
    for index in reversed(range(len(pieces))):
        delta, seconds = pieces[index]
        part = f"{name}Leg{index}"
        node = _animated(part, [node] if node else list(children), names[index],
                         _tween(op, part, (0, 0, 0), delta, seconds))
    return node, events


def _stall():
    body, glow, accent = SolidMesh(), SolidMesh(), SolidMesh()
    body.box((0, .48, 0), (7, .96, 12.9))
    body.box((0, 5.14, 0), (7, .58, 12.45))
    body.box((2.76, 2.8, .25), (1.42, 4.35, 10.1))
    for z in (-5.05, .2, 5.25):
        body.box((-2.62, 2.87, z), (.71, 4.44, .72))
        body.box((-2.62, 4.78, z), (1.10, .29, 1.13))
        glow.box((-3.01, 2.55, z), (.06, 1.86, .31))
    _extrude(body, ((-3.05, 5.30), (3.5, 5.30), (2.9, 6.28), (-1.77, 6.65)), -2.22, 2.22)
    glow.box((-2.27, 5.36, 0), (.16, .055, 10.49))
    glow.box((1.3, 5.43, -6.27), (3.9, .14, .095))
    for z in (-3.13, 1.81):
        body.box((-.75, 1.21, z), (1.18, .88, .82))
        accent.box((-1.36, 1.52, z), (.058, .17, .67))
    return _piece("GridLaunchStall", body, glow, accent)


def _start_arch():
    body, glow = SolidMesh(), SolidMesh()
    # Steep inward shoulders and a high top opening make it look like a gate
    # without creating a chest-height crossbar.
    for sign in (-1, 1):
        body.box((sign * 12.50, 4.4, 0), (4.6, 8.8, 5.32))
        _extrude(body, [(sign*x,y) for x,y in ((10.2, 8.8), (14.8, 8.8), (14.8, 10.4),
                     (8.7, 13.6), (8.1, 11.1))], -2.66, 2.66)
        glow.box((sign * 10.20, 5.74, -2.71), (.36, 6.9, .10))
    body.box((0, 12.34, 0), (17.9, 2.35, 5.25))
    body.box((0, 13.72, 0), (10.5, .36, 3.01))
    for x in (-5.9, 0, 5.9):
        glow.box((x, 12.39, -2.68), (2.54, .43, .08))
    return _piece("GridStartArch", body, glow)


def _stand():
    body, glow, accent = SolidMesh(), SolidMesh(), SolidMesh()
    # Stadium steps face the road at negative local X. Understructure shows
    # open bays with deep, numerically readable silhouettes.
    for tier in range(4):
        x, y = -.8 + .96*tier, .38 + 1.12*tier
        body.box((x, y, 0), (3.31, .88, 19.15))
        glow.box((x-1.67, y+.21, 0), (.07, .11, 18.80))
    for z in (-8.7, -4.2, .2, 4.5, 8.85):
        body.box((1.18, 2.26, z), (.87, 4.65, .80))
        body.box((3.38, 3.17, z), (.69, 6.38, .74))
        glow.box((3.77, 5.94, z), (.08, .55, .43))
    body.box((4, 6.28, 0), (1.48, .72, 20.25))
    accent.box((3.24, 6.57, 0), (.09, .19, 19.7))
    for z in (-6.46, 0, 6.42):
        body.box((3.72, 7.06, z), (1.34, .97, 3.66))
        glow.box((3.05, 7.07, z), (.055, .47, 3.11))
    return _piece("GridArenaStand", body, glow, accent)


def _arena_tower():
    body, glow, accent = SolidMesh(), SolidMesh(), SolidMesh()
    body.column(0, 0, ((0, 3.8), (.9, 3.8), (2.5, 2.55), (7.84, 2.55), (9.15, 3.02)), 8)
    body.column(0, 0, ((9.15, 2.0), (10.45, 2.0), (11.7, 1.05)), 8)
    for y in (3.40, 6.7, 8.0):
        glow.column(0, 0, ((y, 2.59), (y + .15, 2.59)), 8)
    body.box((0, 11.96, 0), (.56, 1.1, .58))
    glow.box((0, 12.60, 0), (.7, .18, .74))
    for side in (-1, 1):
        accent.box((side * 1.77, 5.72, -1.81), (.49, 3.19, .14))
    return _piece("GridRelayMast", body, glow, accent)


def _deck(name, level):
    body, glow, accent = SolidMesh(), SolidMesh(), SolidMesh()
    top = 1.35*level - ROAD_Y
    body.box((0, top - .225, 0), (3.15, .45, 6.4))
    body.box((0, .25, 0), (2.82, .50, 5.81))
    for z in (-2.42, 2.42):
        body.box((0, top*.50, z), (1.90, top, .57))
    body.box((1.32, top + .14, 0), (.35, .28, 6.36))
    glow.box((0, top-.11, -3.23), (2.91, .088, .06))
    glow.box((-1.63, top-.10, 0), (.10, .095, 6.29))
    accent.box((0, top-.67, -2.71), (1.04, .21, .06))
    return _piece(name, body, glow, accent)


def _viaduct():
    body, glow, accent = SolidMesh(), SolidMesh(), SolidMesh()
    # Each deck ends at a staggered fracture. Open trusses preserve the view
    # between supports, and the chapter never closes over the center lane.
    body.box((0, 3.3, -3.7), (4.5, 6.6, 2.95))
    body.box((0, 3.3, 4.8), (4.65, 6.6, 3.15))
    _extrude(body, ((-3.60, 6.10), (3.60, 6.10), (3.08, 7.78),
                    (-3.6, 7.48)), -8.5, 5.24)
    _extrude(body, ((-3.6, 6.10), (1.9, 6.10), (2.31, 7.42),
                    (-3.6, 7.48)), 5.24, 8.48)
    _extrude(body, ((-3.6, 6.09), (-.83, 6.09), (-.21, 7.10),
                    (-3.6, 7.48)), 8.48, 10.5)
    for z in (-7.6, -3.55, .72, 4.85, 7.6):
        body.box((-3.42, 8.28, z), (.34, 1.68, .43))
        glow.box((-3.44, 9.16, z), (.41, .17, .55))
    glow.box((-3.64, 7.35, .45), (.08, .21, 17.85))
    glow.box((0, 7.37, -8.54), (6.59, .115, .08))
    accent.box((1.55, 6.85, 8.52), (1.21, .16, .17))
    return _piece("GridFractureDeck", body, glow, accent)


def _ramp():
    body, glow = SolidMesh(), SolidMesh()
    body.loft(((-7.8, 1.72, .31, .55), (-4.12, 1.72, .31, 1.3),
               (.1, 1.56, .37, 2.60), (5.3, 1.56, .41, 3.65),
               (8.0, 1.5, 2.6, 3.65)))
    for z, y in ((-6.4,.72), (-3.7,1.45), (.2,2.67), (3.55,3.36), (6.1,3.65)):
        glow.box((0, y, z), (2.84, .07, .14))
    return _piece("GridServiceRamp", body, glow)


def _core_crown():
    body, glow, accent = SolidMesh(), SolidMesh(), SolidMesh()
    sides = 10

    def band(mesh, inner, outer, z1, z2, ay, start=0, end=pi):
        def polar(r, n):
            return (r*cos(n), ay+r*sin(n))
        for i in range(sides):
            a, b = (start + j*(end-start)/sides for j in (i,i+1))
            _extrude(mesh, (polar(inner,a), polar(outer,a), polar(outer,b), polar(inner,b)), z1, z2)

    # The region inside the crown is genuine empty space, with a safe
    # overhead opening and no center object near player level.
    band(body, 12.6, 16.7, -4.4, 4.4, 8.5)
    band(glow, 13.21, 14.0, -4.49, -4.38, 8.5)
    band(accent, 15.79, 16.15, -4.54, -4.42, 8.5)
    for x in (-14.52, 14.52):
        body.box((x, 3.8, 0), (4.7, 7.6, 7))
        body.box((x, 8.06, .0), (5.15,1.23,8))
        glow.box((x, 4.16, -3.55), (.51, 6.56, .15))
        accent.box((x, 1.27, -3.57), (3.88, .39, .20))
    # A second luminous bar in the vault produces a strong reveal from below.
    body.box((0, 21.5, .9), (6.9, 4.35, 7.7))
    glow.box((0, 22.16, -4.39), (4.75, 1.11, .09))
    return _piece("GridCoreCrown", body, glow, accent)


def _core_fan():
    body, glow, accent = SolidMesh(), SolidMesh(), SolidMesh()
    body.column(0, 0, ((0, 3.0), (.7, 3.0), (1.8, 1.64), (8.0, 1.64), (8.69, 2.62)), 8)
    glow.column(0, 0, ((8.60, 2.60), (8.96, 2.67)), 8)
    for x in (-.91, .91):
        body.box((x, 9.42, .47), (.87, 4.02, 1.22))
        glow.box((x, 10.07, -.18), (.32, 2.88, .15))
    accent.column(0, 0, ((3.44,1.70),(3.63,1.73)), 8)
    return _piece("GridCoreCapacitor", body, glow, accent)


def _terminal_core():
    body, glow, accent = SolidMesh(), SolidMesh(), SolidMesh()
    body.box((0, 1.25, 1.4), (17.8, 2.5, 7.8))
    for side in (-1, 1):
        x = side * 6.76
        body.box((x, 6.5, 2.20), (3.30, 11.0, 6.3))
        body.box((x, 13.2, 2.45), (2.54, 3.8, 4.2))
        glow.box((x, 6.02, -1.01), (.35, 8.34, .11))
        accent.box((x, 13.65, .29), (1.38, .40, .13))
    center_y, segments = 12.5, 12
    for layer, inner, outer, near, far in (
        (body, 4.82, 6.20, -2.8, 2.4),
        (glow, 4.97, 5.41, -2.92, -2.78),
        (accent, 5.88, 6.08, -2.93, -2.82),
    ):
        for slot in range(segments):
            a, b = (k * 2 * pi / segments for k in (slot, slot + 1))
            profile = [(radius * cos(theta), center_y + radius * sin(theta))
                       for radius, theta in ((inner,a), (outer,a), (outer,b), (inner,b))]
            _extrude(layer, profile, near, far)
    body.column(0, 3.4, ((2.5,3.7),(4.5,3.0),(13.1,3.0),(20.6,1.85),(22.0,1.2)), 8)
    glow.box((0, 12.50, -2.75), (.34, 7.56, .15))
    glow.box((0, 12.5, -2.75), (7.56, .34, .15))
    return _piece("GridTerminalCore", body, glow, accent)


def _marker():
    body, glow = SolidMesh(), SolidMesh()
    body.box((0, .22, 0), (1.21, .44, 4.8))
    body.box((0, .53, 1.84), (1.41, .64, .68))
    glow.box((0, .475, -.35), (.40, .078, 3.61))
    return _piece("GridEdgeSignal", body, glow)


def _road_timing_marks():
    body, glow = SolidMesh(), SolidMesh()
    # Two low ribs frame the playing lane. Raised markers would clip target feet.
    for side in (-1, 1):
        body.box((side*4.41, .025, 0), (.74, .05, 12.7))
        for z in (-5.6, -3.34, -.97, 1.41, 3.76, 6.04):
            glow.box((side*4.41, .057, z), (.16, .025, 1.13))
    return _piece("GridRoadTimingMarks", body, glow)


def _cycle_gate(name, signal):
    """A riders' service gate (the first chart's dressing): its shutters open on the cue and stay open (no put-back
    after a wait: docs/worlds.md, "Set pieces must survive a restart")."""
    body, glow, accent = SolidMesh(), SolidMesh(), SolidMesh()
    # Thick portal cheeks, folded cap and recessed piston housings.
    for side in (-1, 1):
        body.box((side*2.94, 1.78, .12), (1.30, 3.56, 2.6))
        _extrude(body, [(side*x, y) for x, y in
                        ((2.28, 3.51), (3.59, 3.51), (2.56, 5.03), (1.17, 5.03))], -1.30, 1.42)
        glow.box((side*2.32, 1.73, -1.21), (.12, 2.85, .13))
        accent.box((side*3.34, 3.15, -1.24), (.29, .18, .13))
    body.box((0, 4.75, 0), (4.73, .62, 2.56))
    glow.box((0, 4.77, -1.31), (3.69, .32, .10))
    root = _piece(name, body, glow, accent)
    for side, leaf in ((-1, "PortShutter"), (1, "StarboardShutter")):
        panel, seams = SolidMesh(), SolidMesh()
        panel.box((side*1.06, 1.74, -.23), (2.10, 3.45, .66))
        for y in (.75, 1.42, 2.10, 2.78):
            seams.box((side*1.04, y, -.58), (1.79, .10, .052))
        script = _tween("T", leaf, (0, 0, 0), (side*2.26, .15, 0), .75)
        root["object"]["children"].append(_animated(
            leaf, [panel.child("Piston shutter", BODY_MATERIAL),
                   seams.child("Piston strips", ACCENT_MATERIAL)], signal, script,
        ))
    return root


def _carrier_flash(signal):
    light = SolidMesh()
    for i in range(10):
        a, b = (i + .18) * 2*pi/10, (i + .67) * 2*pi/10
        points = [(r*cos(theta), r*sin(theta))
                  for r, theta in ((3.4,a), (5.1,a+.07), (6.4,b), (4.65,b-.09))]
        _extrude(light, points, -.12, .12)
    for i in range(7):
        angle = i*2*pi/7
        x, y = cos(angle), sin(angle)
        _extrude(light, ((1.4*x+.31*y, 1.4*y-.31*x), (4.55*x, 4.55*y),
                        (.64*x-.37*y, .64*y+.37*x)), -.17, .17)
    small = (.002, .002, .002)
    part = "CarrierSparkFront"
    scale = _tween("S", part, small, (1, 1, 1), .135)
    scale += _tween("S", part, (1, 1, 1), (1.27, 1.27, 1), .14)
    scale += _tween("S", part, (1.27, 1.27, 1), (1.61, .005, .005), .22)
    flash = _animated(part, [light.child("Fracture arc", GLOW_MATERIAL)], signal, scale)
    flash["components"][0]["values"] = _point((0, 0, 0, 0, sin(pi/4), 0, cos(pi/4), *small))
    return flash


def _carrier():
    """A heavy relay ship with a separate bow, spine and two drive pods."""
    body, glow = SolidMesh(), SolidMesh()
    body.loft(((-9.8, 3.0, -.95, 1.43), (-5.2, 5.4, -1.68, 1.99),
               (1.8, 5.4, -1.79, 2.09), (5.6, 3.68, -1.21, 1.52)))
    body.box((0, .0, 2.95), (17.8, .92, 4.14))
    for side in (-1, 1):
        glow.box((side*4.15, -1.62, -1.02), (.42, .14, 8.85))
        glow.box((side*6.4, -.42, 1.17), (4.8, .18, .31))
    keel = _piece("Keel", body, glow)["object"]["children"]

    fore, trim = SolidMesh(), SolidMesh()
    fore.loft(((5.60, 3.68, -1.21, 1.52), (9.9, 3.18, -1.1, 1.50),
               (14.7, 1.56, -.32, .67), (15.8, .52, -.03, .36)))
    trim.box((0, -.38, 12.38), (2.01, .13, 3.95))
    bow = _piece("Bow", fore, trim)["object"]["children"]

    deck, fins = SolidMesh(), SolidMesh()
    deck.loft(((-8, 1.9, 1.98, 3.1), (-3.3, 2.9, 1.98, 4.8),
               (1.8, 2.9, 1.98, 4.8), (4.6, 1.9, 1.97, 2.96)))
    deck.box((0, 3.78, -5.6), (.46, 4.36, .56))
    fins.box((0, 6.04, -5.6), (.66, .31, .73))
    fins.box((0, 4.26, 1.86), (5.7, .44, .12))
    spine = _piece("Spine", deck, fins)["object"]["children"]

    pieces = []
    release = [
        ("Bow", bow, (2.5, -.5, 4.7), (9, -7.1, 13.6), (12, -8, -13)),
        ("Spine", spine, (-1.4, 2.7, -1.1), (-5, 6.5, -4.25), (-21, 8, 28)),
    ]
    for side, part in ((-1, "PortDrive"), (1, "StarboardDrive")):
        pod, lamps, exhaust = SolidMesh(), SolidMesh(), SolidMesh()
        axis = side*8.12
        pod.box((axis, 0, 0), (3.58, 2.44, 12.0))
        pod.box((axis, .64, 6.16), (2.51, 1.26, .85))
        pod.box((axis, .06, -6.18), (2.92, 1.62, .48))
        lamps.box((axis, -.93, .25), (1.1, .25, 10.8))
        for x in (axis-1.13, axis+1.13):
            exhaust.box((x, .17, -6.44), (.44, 1.22, .12))
        pod_parts = _piece(part, pod, lamps, exhaust)["object"]["children"]
        release.append((part, pod_parts, (side*4.7, side*1.3, -.6),
                        (side*11.4, side*2.5-3.4, -4.8), (18, side*24, side*24)))

    zero = (0, 0, 0)
    for part, meshes, recoil, drift, tilt in release:
        script = _tween("T", part, zero, recoil, .37) + _tween("T", part, recoil, drift, 3.15)
        rolled = tuple(angle*.4 for angle in tilt)
        roll = part + "Roll"
        rotate = _tween("R", roll, zero, rolled, .37) + _tween("R", roll, rolled, tilt, 3.15)
        pieces.append(_animated(part, [_animated(roll, meshes, CARRIER_BREAK, rotate)], CARRIER_BREAK, script))

    # These charged splinters sit inside the hull before the rupture. A short,
    # fast first leg sends them out past the much heavier animated sections.
    for index, (x, y, z) in enumerate(((-4,-1,-3),(-2,3,1),(0,4,4),(2,-2,4),(4,1,-1),(6,-2,-4))):
        part = f"ArcShard{index}"
        arc = SolidMesh()
        arc.loft(((-.82, .03, -.02, .09), (0, .36, -.12, .17), (.76, .13, .02, .12)))
        burst = (x*1.28, y*.85, z*1.12)
        tail = (x*2.28, y*1.51-3.8, z*2.08)
        script = _tween("T", part, zero, burst, .22) + _tween("T", part, burst, tail, 2.4)
        pieces.append(_animated(part, [arc.child("Luminous fragment", GLOW_MATERIAL)], CARRIER_BREAK, script))

    # Drift toward the arena on the drum return. The bank and breakup are
    # separate timelines so every detached piece inherits the carrier motion.
    traverse = _tween("T", "Carrier", zero, (-5.0, -2.2, 35.5), 7.0)
    traverse += _tween("T", "Carrier", (-5.0, -2.2, 35.5), (-6.3, -3.8, 42.2), 4.65)
    bank = _tween("R", "CarrierBank", (0, 0, 0), (5, 8, -9), 5.25)
    bank += _tween("R", "CarrierBank", (5, 8, -9), (-12, 18, -23), 5.82)
    banked = _animated("CarrierBank", keel + pieces + [_carrier_flash(CARRIER_BREAK)], CARRIER_ENTRY, bank)
    return _prop("GridRelayCarrier", _animated("Carrier", [banked], CARRIER_ENTRY, traverse))


def _falling_panel():
    """The deck plate that comes down off the carrier's hull as it cracks, in front of the lean round it: on the
    break (one motion of about a second) it falls from beside the hull onto the road beside the lane and lies there.
    Nothing is put back after a wait (docs/worlds.md, "Set pieces must survive a restart")."""
    body, lights = SolidMesh(), SolidMesh()
    _extrude(body, ((-.89, .15), (.68, .07), (.87, 1.01), (.24, 2.08), (-.54, 1.92)),
             -1.18, 1.47)
    body.box((-.23, .47, .23), (1.25, .49, 2.77))
    lights.box((.34, .74, -1.191), (.39, .18, .023))
    for z in (-.77, .0, .69):
        lights.box((.65, .28, z), (.18, .08, .32))
    path = ((-6.4, 6.3, 12.6), (-2.0, 1.82, 5.45), (0, 0, 0))
    parts = [body.child("Detached deck plate", BODY_MATERIAL),
             lights.child("Fault lights", ACCENT_MATERIAL)]
    spin = _animated("PanelRoll", parts, CARRIER_BREAK, _tween("R", "PanelRoll", (-32, 38, -45), (0, 13, -8), .98))
    script = _tween("T", "Panel", path[0], path[1], .62) + _tween("T", "Panel", path[1], path[2], .40)
    panel = _animated("Panel", [spin], CARRIER_BREAK, script)
    panel["components"][0]["values"] = _point((*path[0], 0, 0, 0, 1, 1, 1, 1))
    return _prop("GridFallingPanel", panel)


def _district_switch(name, signal, cue, *, outage=False):
    """Show a large power change from the center lane during the drum break.

    Each armoured panel moves in legs of at most LEG seconds, each its own event from `cue` (`_legs`), and stays
    where it ends: nothing is put back after a wait. It rests shut, outside the lane. -> (model, events)."""
    frame, edge = SolidMesh(), SolidMesh()
    for side in (-1, 1):
        x = side * 8.6
        frame.box((x, .54, 0), (5.2, 1.08, 5.9))
        frame.box((x, 5.25, 1.3), (2.18, 10.4, 2.31))
        frame.box((x, 9.43, .95), (3.3, 1.54, 3.92))
        edge.box((x, 5.6, .12), (1.55, 6.72, .08))
    frame.box((0, 10.2, 1.3), (17.3, 1.35, 2.29))
    edge.box((0, 10.19, .12), (16.8, .23, .08))
    scenery = _piece(name, frame, edge)["object"]["children"]
    events = []
    for side, label in ((-1, "West"), (1, "East")):
        armored, strips, fault = SolidMesh(), SolidMesh(), SolidMesh()
        x = side * 5.90
        armored.box((x, 2.68, 0), (2.80, 5.12, 2.18))
        armored.box((x, 4.97, .30), (3.02, .64, 2.79))
        for y in (1.28, 2.49, 3.71):
            strips.box((x, y, -1.116), (2.18, .27, .09))
        fault.box((x, 4.57, -1.112), (1.15, .30, .076))
        panels = _piece(label, armored, strips, fault)["object"]["children"]
        if outage:
            translated = ((0, 0, 0), (side * 2.6, -.16, .3), (side * 4.3, -.22, .45))
            times = (1.12, 2.15)
        else:
            translated = ((0, 0, 0), (side * .53, 4.33, 0), (side * 1.4, 5.36, 0))
            times = (1.43, .83)
        segments = [(tuple(b - a for a, b in zip(translated[k], translated[k + 1])), times[k]) for k in range(2)]
        chain, moves = _legs(label, signal, "T", segments, panels, cue)        # both panels on the same events
        scenery.append({"name": label, "children": [chain], "components": [_transform()]})
        events = moves
    return _prop(name, *scenery), events


def _viaduct_inset(name, side):
    frame, signal = SolidMesh(), SolidMesh()
    x = side * 1.27
    frame.box((x, .009, 0), (1.13, .018, .72))
    for offset in (-.22, .22):
        if side:
            points = ((x-side*.24, .023, offset-.075), (x+side*.29, .023, offset),
                      (x-side*.24, .023, offset+.075), (x-side*.14, .023, offset))
            signal.face(points if side < 0 else points[::-1])
        else:
            signal.box((0, .022, offset), (.66, .018, .105))
    return _piece(name, frame, signal)


def _lane_gate(name, signal, direction, lead, *, wide=False):
    """A heavy off-route assembly that starts moving before the stock obstacle."""
    frame, edge = SolidMesh(), SolidMesh()
    axis = 11.1 if wide else 5.67
    for side in (-1, 1):
        x = side * axis
        frame.box((x, .36, .4), (2.0 if wide else 2.83, .72, 2.31))
        frame.box((x, 2.27, .67), (1.09, 4.33, 1.75))
        frame.box((x, 5.22, .58), (1.7, 1.57, 2.12))
        edge.box((x, 3.05, -.24), (.29, 2.03, .07))
        edge.box((x, .31, -.77), (1.62, .16, .05))
    frame.box((0, 5.77, .7), (axis * 2 - .99, .78, 1.54))
    block_side = -direction
    if wide:
        frame.box((block_side * 4.72, 4.68, .31), (.46, 1.68, .90))
    scenery = _piece(name, frame, edge)["object"]["children"]
    arm, warning = SolidMesh(), SolidMesh()
    x = block_side * 4.72
    arm.box((x, 3.73, 0), (2.42, .45, 1.26))
    arm.box((x + block_side*.89, 3.12, .16), (.53, 1.25, 1.22))
    warning.box((x, 3.79, -.646), (1.99, .19, .07))
    shift = (block_side * -.44, -.23, 0)
    parts = _piece("Gantry", arm, warning)["object"]["children"]
    zero = (0, 0, 0)
    script = _tween("T", "Gantry", zero, shift, lead - .08)
    script += _tween("T", "Gantry", shift, zero, .87)
    scenery.append(_animated("Gantry", parts, signal, script))
    return _prop(name, *scenery)


def _interdictor(name, signal, side, lead, modkit=False, aside=None):
    """Build a ship that settles around the stock short-limbo silhouette.

    `modkit` is a build with invisible obstacles: the roof only has to cover the bar's
    collider (top at 2.125 m), not a boulder that reaches 2.4 m.
    """
    hull, lamps, exhaust = SolidMesh(), SolidMesh(), SolidMesh()
    _extrude(hull, ((-2.15, 1.37), (2.15, 1.37), (2.29, 1.91),
                    (1.91, 2.15), (.67, 2.26), (-.67, 2.26),
                    (-1.91, 2.15), (-2.29, 1.91)), -.48, .49)
    # The game's own duck bar stands in the lane from far off. The prow reaches out in
    # front of it and the ship lands while the bar is still fifteen metres away, so what
    # the player watches arrive, and ducks, is the ship.
    _extrude(hull, ((-2.35, 1.50), (2.35, 1.50), (2.55, 1.95), (1.95, 2.34), (-1.95, 2.34), (-2.55, 1.95)),
             -1.9, -.48)
    lamps.box((0, 1.47, -1.2), (4.3, .05, 1.3))
    # Take 12: the ship sets down BESIDE the lane (its hull centred SHIP_ASIDE m out on the side opposite its
    # approach) with ONE WING reaching over the lane as the duck. Model x is the hull's; the lane is at `lane`.
    aside = side * SHIP_ASIDE if aside is None else aside
    outward = 1 if aside > 0 else -1
    lane = -aside
    roof = 2.2 if modkit else 2.3
    hull.box((0, roof, .05), (4.7, .3 if modkit else .6, 1.25))    # the deck the crew stand on (SHIP_DECK)
    # The canopy and spine sit on the outer half, so the deck's inner half is clear for the crew.
    hull.box((outward * 1.3, 2.75, -.2), (1.1, .5, 2.2))
    hull.box((outward * 1.3, 2.62, .63), (.34, .37, 1.44))
    lamps.box((outward * 1.3, 2.12, -1.234), (.74, .16, .04))
    lamps.box((outward * 1.3, 2.0, -1.92), (1.7, .26, .04))
    # The wing over the lane: its underside exactly the bar's (1.375 m), no deeper than the bar, from the lane's far
    # side to the hull; two struts stand on the bar's posts, so what he ducks is what is drawn.
    top = 2.2 if modkit else 2.45
    near_edge, far_edge = -outward * 2.2, lane - outward * 2.25
    hull.box(((near_edge + far_edge) / 2, (1.375 + top) / 2, 0), (abs(near_edge - far_edge), top - 1.375, .9))
    lamps.box(((near_edge + far_edge) / 2, 1.40, -.46), (abs(near_edge - far_edge) - .2, .05, .04))
    for post in (-1, 1):
        hull.box((lane + post * 1.64, .98, 0), (.82, 2.0, .8))
    hull.box((far_edge - outward * .25, 2.0, .1), (.5, .7, 2.0))           # an engine pod at the wing's tip
    exhaust.box((far_edge - outward * .25, 2.0, -.92), (.34, .46, .05))
    for leg in (-1, 1):
        hull.box((leg * 1.92, .80, -1.0), (1.25, 1.60, .7))
        lamps.box((leg * 1.92, .9, -1.37), (.12, 1.3, .05))
    for fin in (-1, 1):
        _extrude(hull, [(fin*x, y) for x, y in (
            (1.26, 1.90), (2.45, 1.93), (2.57, 1.55), (2.51, .53),
            (2.21, .06), (1.70, .12), (1.28, .44))], -.635, .64)
        hull.box((fin * 1.89, .81, .56), (1.05, 1.30, 1.72))
        lamps.box((fin * 1.91, 1.77, -.652), (.94, .15, .045))
        lamps.box((fin * 1.42, .96, -.652), (.09, .81, .045))
        lamps.box((fin * .97, 1.49, -.495), (.72, .086, .038))
        exhaust.box((fin * 1.90, 1.17, -.652), (.59, .47, .044))
        exhaust.box((fin * 1.93, .70, 1.427), (.63, .39, .045))
        exhaust.box((fin * 1.93, 1.37, 1.427), (.62, .15, .045))
    parts = _piece("Hull", hull, lamps, exhaust)["object"]["children"]
    # The game's fog hides anything much past fifteen metres, so the ship does not arrive
    # from the distance. It comes over the player's head from behind, turning as it
    # goes, and sets down nine metres ahead with nearly three seconds to spare.
    behind = -(lead * WORLD_UNITS_PER_SECOND) - 6.0
    approach = (aside + side * 3.6, 8.5, behind)
    flare = (aside + side * 1.7, 4.6, -8.0)
    dock = (aside, 0, 0)
    exit_point = (-side * 6.3, 6.9, -5.4)
    # Two events (docs/worlds.md, "Set pieces must survive a restart"): on the cue it comes in and sets down
    # (2.2 s, one motion); half a second after the player is under it (`lead` + .5 s) it lifts off and goes,
    # on a node of its own inside the first, and stays gone, behind the player. Nothing waits in a script.
    translate = (_tween("T", "Ship", approach, flare, 1.3)
                 + _tween("T", "Ship", flare, dock, .9))
    bank = (_tween("R", "Roll", (0, 180, 0), (0, side * 80, -side * 20), 1.3)
            + _tween("R", "Roll", (0, side * 80, -side * 20), (0, 0, 0), .9))
    leave = signal + "Leave"
    climb = _animated("LeaveRoll", parts, leave, _tween("R", "LeaveRoll", (0, 0, 0), (0, -side * 12, -side * 24), .90))
    roll = _animated("Roll", [climb], signal, bank)
    roll["components"][0]["values"] = _point((0, 0, 0, 0, 1, 0, 0, 1, 1, 1))
    out = _animated("Leave", [roll], leave, _tween("T", "Leave", (0, 0, 0), exit_point, .90))
    ship = _animated("Ship", [out], signal, translate)
    # Before its cue the ship waits out of sight, high behind where the player will be.
    ship["components"][0]["values"] = _point((*approach, 0, 0, 0, 1, 1, 1, 1))
    return _prop(name, ship), [(round(lead + .5, 4), leave)]


def grid_chase(arrangement, modkit=False, legacy=True):
    """Author four distinct districts, with a common clear lane through all.

    `legacy=False` leaves out the dressing of the first, hand-placed chart (the marshal decks and galleries,
    the edge signals, the riders' service gates and ramps): the song scene builds its places round its own
    chart instead (gunkata/grid_places.py)."""
    duration = arrangement["duration"]
    models = [_stall(), _start_arch(), _stand(), _arena_tower(),
              _deck("GridMarshalDeck", 1), _deck("GridUpperGallery", 2),
              _viaduct(), _ramp(), _core_crown(), _core_fan(), _terminal_core(), _marker(),
              _road_timing_marks()]
    sparse, visible, active, signals = [], {}, {}, []
    def range_add(placements, lo, hi, member):
        placements.setdefault((max(-1, lo),hi), []).append(member)

    def put(name, x, at, *, yaw=0, scale=1, ahead=0, lookahead=4):
        z = at * WORLD_UNITS_PER_SECOND + ahead
        obj = _placement(name, x, ROAD_Y, z, yaw, scale)
        center = floor(z/16)
        if lookahead:
            range_add(visible, center-lookahead, center+2, obj)
        else:
            sparse.append(obj)

    # The stalls have roofs, floor, entry housings and local signs. Face the
    # concealed back walls outward so the player sees actual open bays.
    for at in (2.6, 8.1, 13.9):
        put("GridLaunchStall", 14.75, at)
        put("GridLaunchStall", -15.75, at+1.2, yaw=pi)
    put("GridStartArch", 0, 19.17, lookahead=6)
    for at in (4.1, 10.67, 17.17) if legacy else ():
        for side in (-1, 1):
            put("GridEdgeSignal", side*6.3, at, lookahead=0)
    for at in (1.6, 6.4, 11.2, 16.0, 26.8, 31.6, 36.4, 41.2, 46.0, 50.8,
               59.6, 64.4, 69.2, 74.0, 93.4, 98.2, 103.0):
        if at < duration:
            put("GridRoadTimingMarks", 0, at, lookahead=3)

    # Stands and side decks frame the arena while the foot soldiers use the road.
    for at in (24.17, 31.67, 39.17, 45.67):
        put("GridArenaStand", 15.6, at, lookahead=5)
        put("GridArenaStand", -17.05, at+.8, yaw=pi, lookahead=5)
    for x, at, scale in ((24, 23.17, 1.5), (-21, 31.17, 1.2), (24, 44.17, 1.55), (-25, 49.17, 1.2)):
        put("GridRelayMast", x, at, scale=scale, lookahead=6)
    for at, x, level in _DECKS if legacy else ():
        if at < duration - 1.4:
            name = "GridUpperGallery" if level == 2 else "GridMarshalDeck"
            put(name, x, at, yaw=0 if x > 0 else pi, ahead=DEPTH["Middle"], lookahead=3)

    # Pursuit leaves the arena roof entirely. Massive side decks visibly end
    # at different points, above an open path and a low service ramp.
    for x, at, yaw, scale in ((-15.7, 54.17, .12, 1.06), (16.3, 58.17, 2.95, 1.2),
                              (-16.7, 62.17, -.14, 1.2), (16.9, 70.17, 2.87, 1.22)):
        put("GridFractureDeck", x, at, yaw=yaw, scale=scale, lookahead=6)
    if legacy:
        put("GridServiceRamp", 9.9, 67.17, yaw=-.13)
        put("GridServiceRamp", -14.5, 72.17, yaw=.16)
    put("GridRelayMast", -24.3, 74.17, scale=1.38, lookahead=5)
    for x, at in ((-6.7,78.17),(6.7,79.17),(-6.7,86.17),(6.7,89.17)) if legacy else ():
        put("GridEdgeSignal", x, at, lookahead=0)

    # The doors move behind the actor's spawn depth. The in-lane sweep
    # remains empty when the player aims through the side portal.
    for index, (at, side, _) in enumerate(ONCOMING_CUES if legacy else (), 1):
        if at >= duration - 3.2:
            continue
        name, signal = f"GridServiceGate{index}", f"GunkataGridServiceGate{index}"
        gate_z = at*WORLD_UNITS_PER_SECOND + LEAD + 4.3
        models.append(_cycle_gate(name, signal))
        gate = _placement(name, side * 9.7, ROAD_Y, gate_z)
        player_slice = floor(at*WORLD_UNITS_PER_SECOND/16)
        range_add(active, player_slice-4, player_slice+5, gate)
        signals.append((at-.75, signal))

    # One distant silhouette returns between the outage and final gate.
    put("GridCoreCapacitor", 18.6, 88.17, scale=1.20, lookahead=7)
    for x, at, scale in ((-17.5,92.17,1.36),(19.6,96.17,1.62),(-19.1,100.17,1.53)):
        put("GridCoreCapacitor", x, min(at, duration-.8), scale=scale, lookahead=7)
    put("GridCoreCrown", 0, min(101.17, duration-2.7), lookahead=8)
    # A landmark beyond the finish keeps the view alive through the last arch.
    put("GridTerminalCore", 0, duration, ahead=34, lookahead=10)
    put("GridCoreCapacitor", -18.9, duration, ahead=30, scale=1.24, lookahead=9)
    put("GridCoreCapacitor", 19.6, duration, ahead=35, scale=1.38, lookahead=9)
    for at in (91.17, 94.17, 98.17, 101.17) if legacy else ():
        for side in (-1,1):
            put("GridEdgeSignal",side*6.9,at,lookahead=0)

    if duration > 102:
        panel_z = DEBRIS_DODGE*WORLD_UNITS_PER_SECOND + .52
        # Each switch and the plate go back to rest once the player is four metres past them.
        models.extend((_carrier(), _falling_panel()))
        for at, name, signal in ((11.17, "GridLaunchLocks", LAUNCH_OPEN),
                                 (79.17, "GridRelayDisconnect", RELAY_TRIP)):
            model, moves = _district_switch(name, signal, at, outage=at > 20)
            models.append(model)
            distance = at * WORLD_UNITS_PER_SECOND
            cell = floor(distance / 16)
            obj = _placement(name, 0, ROAD_Y, distance + (13.3 if at < 20 else 13.8))
            range_add(active, cell-2, cell+2, obj)
            signals.extend(moves)
        # The lane frames and gates that dressed an earlier chart's dodges are gone: a frame
        # with no obstacle in it reads as one, and it hid the ships that land beyond it.
        for cue, move, signal, side in FLYOVERS:
            name = signal.removeprefix("Gunkata")
            model, later = _interdictor(name, signal, side, move - cue, modkit)
            models.append(model)
            signals.extend((round(cue + t, 4), event) for t, event in later)
            z = move * WORLD_UNITS_PER_SECOND + LIMBO_CENTER_AHEAD
            cell = floor(z / 16)
            ship = _placement(name, 0, ROAD_Y, z)
            range_add(active, cell-6, cell+2, ship)
            signals.append((cue, signal))
        fins, placements, events = finale_hazards()
        models.extend(fins)
        signals.extend(events)
        for edge in placements:
            z = float(edge["point"].split(",")[2])
            cell = floor(z / 16)
            range_add(active, cell-4, cell+2, edge)
        carrier = _placement("GridRelayCarrier", -31, 21.5, 346.0, yaw=1.72)
        range_add(active, 16, floor(duration*WORLD_UNITS_PER_SECOND/16)+3, carrier)
        panel = _placement("GridFallingPanel", -3.25, ROAD_Y, panel_z)
        range_add(active, 17, 21, panel)
        signals.extend(((92.17, CARRIER_ENTRY), (99.17, CARRIER_BREAK)))

    def ordered_windows(placements):
        return [{"range": f"{lo},{hi}", "members": members}
                for (lo,hi),members in sorted(placements.items())]

    return Stage(dict(COLORS), {
        "staticProps": sparse, "staticCullingRanges": ordered_windows(visible),
        "dynamicProps": [], "dynamicCullingRanges": ordered_windows(active),
        "propsDictionary": models,
    }, tuple(signals), "Robots", lighting=dict(LIGHTING))
