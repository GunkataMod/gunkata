"""Original Iron Siege fortress architecture and cinematic set pieces."""
from math import ceil, cos, exp, floor, pi, sin

from .basilica_architecture import ROSE_NAME, STANDARD_MATERIAL, basilica_architecture
from .basilica_battlefield import basilica_battlefield
from .basilica_relics import basilica_relics
from .basilica_siegefront import MOTION_MODELS, basilica_siegefront
from .basilica_trench import basilica_trench
from .battlefield import _dropship, _hull, _panel, _rubble
from .blocking import DEPTH
from .cinematic import BODY_MATERIAL, Mesh, Stage, _placement, _point, _prop, _transform
from .export import VERSION, WORLD_UNITS_PER_SECOND as SPEED
from .imperium import hazard_lip
from .siege_setpieces import siege_setpieces
from .siege_choreography import (BREACH_OPEN, CARRIER_BREAK, CARRIER_REVEAL, CRUSHER_DUCK,
                                END_BEACON, KEEP_UNLOCK, SCRAP_START, SCRAP_STRIKE,
                                WINCH_DROP, WINCH_START)
from .terrain import DISTRICTS, ROAD_Y, SLICE, _face, _mesh, _tower

GLOW = '(DoNotEdit)LiveMat_Glow'
WINCH_SIGNAL = 'FortressCounterweight'
SCRAP_SIGNAL = 'FortressScrapWake'
CLAMP_START = CRUSHER_DUCK - 5.33      # 1.13 s to come down, then it waits on the bar from 4.2 s before the duck
CLAMP_SIGNAL = 'FortressCrusherClampDrops'
FLEET_SIGNAL = 'AshfieldFleetPass'
CARRIER_SIGNAL = 'FortressCarrierBreak'
BREACH_SIGNAL = 'FortressBreach'
LINTEL_SIGNAL = 'FortressBreachLintelFalls'
KEEP_SIGNAL = 'FortressKeepUnlock'
END_SIGNAL = 'FortressExitBeacon'
BREACH_WATCH_AT = 204.815
BREACH_WATCH_Z = 625.95
LINTEL_DUCK = 208.910
LINTEL_RELEASE = round(LINTEL_DUCK - 4.2 - .903, 3)      # it has landed on the bar 4.2 s before the duck
WINCH_AT, CROWN_AT, DOORS_AT = 91.8, 210.0, 210.2        # where the winch yard, the crown shutter and the doors stand
# Restarts (docs/worlds.md, "Set pieces must survive a restart"): each visible change is its own event at its own
# song time, on its own node, with no wait inside a script; nothing is put back after a wait. A dodge prop comes
# down onto its obstacle on one event and is thrown clear as the player passes on another, on a node inside it.
WINCH_FALL_SIGNAL, WINCH_FALL = 'FortressCounterweightFalls', round(WINCH_DROP - .26, 3)
SCRAP_STRIKE_SIGNAL, SCRAP_BITE = 'FortressScrapBites', round(SCRAP_STRIKE - .19, 3)
CLAMP_LIFT_SIGNAL, CLAMP_LIFT = 'FortressCrusherClampLifts', round(CLAMP_START + 1.13 + 4.6, 3)
LINTEL_CLEAR_SIGNAL, LINTEL_CLEAR = 'FortressBreachLintelClears', round(LINTEL_RELEASE + .903 + 4.4, 3)
# The base look at the start of each phase, as FAMILIES['emperor'] in gunkata/productions.py has it there
# (the colour cues replace these through the song; the first is also the menu colour).
COLORS = dict(zip(('Arrival', 'Pursuit', 'Blackout', 'Finale'),
                  ('5C462E', '524B2A', '2E4B3C', '39335C')))
LIGHTING = {
    'Arrival': ('755034', 'F2A75C'),
    'Pursuit': ('665735', 'E6C467'),
    'Blackout': ('325749', 'C3D9AD'),
    'Finale': ('3D3D70', 'FFDB94'),
}

# Only the large battlefield wrecks anchor acts. Foreground cover varies over the route.
WRECK_LAYOUT = ((9.5, -17, .42, 1.28), (139.0, 17.0, -.42, 1.34),
                (197.0, 21.2, -.46, 1.54))

STREET_MARKS = (
    (4.470, 'Ash road, left shoulder', -2.75, 'Near'),
    (11.474, 'First gate approach', 3.8, 'Far'),
    (23.674, 'Outer works, right shoulder', 3.8, 'Middle'),
    (37.669, 'Second gate approach', -4.1, 'Middle'),
    (43.270, 'Curtain wall road', -2.2, 'Near'),
    (53.683, 'East rampart road', 2.25, 'Far'),
    (55.469, 'West rampart road', -2.25, 'Far'),
    (64.074, 'Third gate approach', 4.1, 'Middle'),
    (64.873, 'Wreck road edge', -3.9, 'Middle'),
    (74.870, 'Inner yard sentinel', 2.1, 'Far'),
    (88.858, 'East yard patrol', 2.25, 'Far'),
    (89.655, 'West yard patrol', -2.25, 'Far'),
    (92.056, 'Nave gate scout', -1.6, 'Middle'),
    (105.660, 'East choir aisle', 3.8, 'Middle'),
    (111.242, 'West stair approach', -3.8, 'Middle'),
    (119.259, 'East landing approach', 3.8, 'Middle'),
    (124.263, 'West aisle guard', -3.8, 'Middle'),
    (131.257, 'Outer wreck crossing', 3.9, 'Middle'),
    (134.845, 'Scrap approach, left turn', -3.8, 'Middle'),
    (137.652, 'Scrap engine sentinel', -4.2, 'Middle'),
    (152.249, 'East foundry entrance', 3.9, 'Middle'),
    (168.845, 'East hangar sentry', 2.25, 'Far'),
    (170.845, 'West hangar sentry', -2.25, 'Far'),
    (173.725, 'Hangar gate approach', -2.0, 'Middle'),
    (175.202, 'Hangar gate turn', 2.4, 'Near'),
    (210.195, 'Breach road threshold', 2.2, 'Near'),
    (215.595, 'East inner rampart', 2.25, 'Far'),
    (217.595, 'West inner rampart', -2.25, 'Far'),
    (221.801, 'Inner gate turn', 2.25, 'Near'),
    (224.006, 'Keep wreck approach', 3.6, 'Middle'),
    (225.607, 'West keep gallery approach', -3.8, 'Middle'),
    (244.025, 'Last gate approach', 4.1, 'Middle'),
)
NATIVE_ROOFS = ((20.87, 34.47, 'rampart'), (101.45, 130.47, 'nave'),
                (148.15, 157.67, 'foundry'), (182.45, 190.45, 'hangar'),
                (211.60, 221.20, 'nave'))

SHELL_PITS = ((10.8, 11.1), (-11.2, 42.1), (10.2, 73.7),
              (-10.9, 88.5), (-11.7, 139.2), (10.5, 196.6), (-11, 228))

def _model(key, body, glow, body_name, glow_name):
    return _prop(key, body.child(body_name, BODY_MATERIAL), glow.child(glow_name, GLOW))


def fortress_marks(arrangement):
    """Return authored spawn points along the native road surface."""
    marks = [(cue, name, x, ROAD_Y, round(cue * SPEED + DEPTH[distance], 3), distance)
             for cue, name, x, distance in STREET_MARKS]
    for side, name in ((-1, 'West breach lookout'), (1, 'East breach lookout')):
        marks.append((BREACH_WATCH_AT, name, side * 3.4, ROAD_Y, BREACH_WATCH_Z, 'Near'))
    return tuple(sorted(mark for mark in marks if mark[0] < arrangement['duration']))


def _jaw_tusk(mesh, points):
    rings = []
    for x, y, z, radius in points:
        rings.append([(x + radius * cos(i * pi / 3), y, z + radius * sin(i * pi / 3))
                      for i in range(6)])
    for previous, next_ring in zip(rings, rings[1:]):
        for i in range(6):
            j = (i + 1) % 6
            _panel(mesh, (previous[i], next_ring[i], next_ring[j], previous[j]))
    # Small tip caps close the visible profile without a vanishing normal.
    tip = rings[-1]
    first = len(mesh.verts)
    mesh.verts.extend(_point(vertex) for vertex in tip)
    mesh.normals.extend([_point((0, 1 if points[-1][1] > points[-2][1] else -1, 0))] * 6)
    for i in range(1, 5):
        mesh.tris.extend(first + index for index in (0, i, i + 1, 0, i + 1, i))


def _scrap_engine(*, animated=False):
    body, light, jaw = Mesh(), Mesh(), Mesh()
    _hull(body, ((-6.8, 4.9, .85, 3.15), (-3.6, 6.0, .7, 3.85),
                 (3.45, 5.2, .5, 6.8), (6.3, 3.6, 1.7, 5.3)))
    _hull(body, ((-6.25, 3.6, 4.95, 5.65), (-4.5, 4.5, 4.3, 6.5),
                 (-1.7, 4.2, 3.5, 7.15), (2.55, 3.5, 3.4, 6.7)))
    for side in (-1, 1):
        x = side * 5.65
        _hull(body, ((-6.2, .7, .3, 2.0), (-4.5, 1.31, .28, 2.63),
                     (4.7, 1.28, .27, 2.4), (6.1, .44, .45, 1.52)), center_x=x)
        for z in (-4.3, -2.2, -.1, 2, 4.1):
            body.box((x + side * 1.34, 1.35, z), (.2, 1.28, 1.05))
        body.box((side * 3.95, 6.8, .75), (.78, 5.0 + side * .5, .82))
        body.box((side * 3.95, 9.3 + side * .25, .75), (1.52, .47, 1.51))
        body.box((side * 1.2, 7.1, 1.1 + side), (1.75, 2.5 + side * .75, 4.3))
        light.box((side * 2.6, 5.85, -5.97), (1.16, .46, .09))
        _jaw_tusk(body, ((side * 4.8, 2.55, -5.42, 1.02),
                         (side * 5.41, 4.8, -6.31, .78),
                         (side * 5.28, 6.97 + side * .37, -6.89, .44),
                         (side * 4.61, 8.8 + side * .61, -7.15, .06)))
    teeth = jaw if animated else body
    for index, x in enumerate((-3.2, -2.0, -.68, .65, 1.9, 3.14)):
        top = 4.14 + .28 * (index % 3)
        _jaw_tusk(teeth, ((x, 2.56, -6.58, .52), (x + .21, top, -6.94, .06)))
    for x in (-2.85, -1.4, 0, 1.4, 2.85):
        _jaw_tusk(body, ((x, 5.05, -6.43, .48), (x - .19, 3.8, -6.77, .055)))
    light.box((0, 3.56, -5.67), (6.8, .37, .11))
    light.box((.39, 7.5, -1.11), (.37, 1.38, 2.7))
    body_name, light_name = 'Riveted jaws, curved tusks and track hull', 'Furnace coils and optics'
    if not animated:
        return _model('FortressScrapEngine', body, light, body_name, light_name)

    jaw.box((0, 2.25, -6.38), (7.6, .65, 1.45))
    pivot = (0, 2.25, -4.75)
    jaw.verts[:] = [_point(tuple(a - b for a, b in zip(map(float, vertex.split(',')), pivot)))
                    for vertex in jaw.verts]
    wait = SCRAP_STRIKE - SCRAP_START - .78 - .19
    # Two events: the jaw opens wide on SCRAP_SIGNAL and creeps wider (one slow motion), and snaps shut on the
    # strike (SCRAP_STRIKE_SIGNAL, 0.19 s before SCRAP_STRIKE) on a joint inside it: turns about x add.
    bite = _animated('ScrapBite', [jaw.child('Hinged lower crusher', BODY_MATERIAL)], SCRAP_STRIKE_SIGNAL,
                     'RScrapBite;0,0,0;38,0,0;0.19;RScrapBite;38,0,0;30,0,0;0.56;')
    motion = _animated('ScrapMandible', [bite], SCRAP_SIGNAL,
                       'RScrapMandible;0,0,0;-22,0,0;0.78;'
                       f'RScrapMandible;-22,0,0;-30,0,0;{wait:.6g};', _pose(pivot))
    bloom = Mesh()
    bloom.box((0, 0, 0), (6.3, .44, .33))
    for i in range(-3, 4):
        height, depth = .25 + abs(i) * .15, -2.9 + .23 * abs(i)
        _panel(bloom, ((.73 * i - .13, 0, 0), (.73 * i + .13, 0, 0),
                       (1.4 * i + .03, height, depth), (1.4 * i - .03, height, depth)))
    # The furnace glows up with the jaw and flares on the strike: the flare a node inside (scales multiply).
    flare = _animated('ScrapFlare', [bloom.child('Furnace sparks', GLOW)], SCRAP_STRIKE_SIGNAL,
                      f'SScrapFlare;1,1,1;{1.15 / .52:.6g},{1.15 / .52:.6g},{1.15 / .52:.6g};0.19;'
                      f'SScrapFlare;{1.15 / .52:.6g},{1.15 / .52:.6g},{1.15 / .52:.6g};'
                      f'{.015 / .52:.6g},{.015 / .52:.6g},{.015 / .52:.6g};0.56;')
    flash = _animated('ScrapFurnace', [flare], SCRAP_SIGNAL,
                      'SScrapFurnace;0.015,0.015,0.015;0.30,0.30,0.30;0.78;'
                      f'SScrapFurnace;0.30,0.30,0.30;0.52,0.52,0.52;{wait:.6g};',
                      _pose((0, 3.65, -6.55), scale=(.015, .015, .015)))
    return _prop('FortressScrapCrusher', body.child(body_name, BODY_MATERIAL),
                 light.child(light_name, GLOW), motion, flash)


def _pose(point=(0, 0, 0), *, yaw=0, scale=(1, 1, 1)):
    return {'type': 'Transform', 'values': _point((*point, 0, sin(yaw / 2), 0, cos(yaw / 2), *scale))}


def _animated(name, children, signal, script, transform=None):
    return {'name': name, 'children': children, 'components': [
        transform or _transform(),
        {'type': 'ScriptedTween', 'Name': f'{signal}{name}', 'Script': script},
        {'type': 'LevelEventReceiver', 'EventId': signal, 'ActionType': 'ScriptedTweenTrigger'},
    ]}


def _crusher_clamp(modkit=False):
    frame, iron, heat = Mesh(), Mesh(), Mesh()
    for side in (-1, 1):
        x = side * 4.6
        frame.box((x, .37, .45), (1.92, .74, 2.30))
        frame.box((x, 3.35, .78), (.65, 6.7, 1.42))
        frame.box((x, 6.39, .65), (1.55, .88, 2.23))
        iron.box((side * 1.66, 1.07, 0), (.75, 2.11, 1.03))
        heat.box((side * 1.67, 1.08, -.53), (.20, 1.68, .058))
    frame.box((0, 6.63, .8), (9.35, .67, 1.66))
    iron.box((0, 1.825, 0), (4.24, .90, 1.04))
    iron.box((0, 2.37, .28), (2.15, .21, 1.41))
    for x in (-1.05, -.39, .39, 1.05):
        heat.box((x, 1.81, -.55), (.32, .18, .058))
    initial, mid, low = (-3.15, 4.15, 7.90), (-.7, 1.26, 2.75), (0, 0, 0)
    # Settle over the native short-limbo bar before the collision plane passes.
    # Down while the bar is still thirteen metres off (one motion on CLAMP_SIGNAL); it rises clear on its own
    # event as the player passes under it (CLAMP_LIFT, on a node inside), and stays up.
    phase = f'TRam;{_point(initial)};{_point(mid)};.72;'
    phase += f'TRam;{_point(mid)};{_point(low)};.41;'
    marks = hazard_lip(-1.5, 1.5, 1.39, 1.57, -.52) if modkit else []      # mod kit: the lip to get under
    lift = _animated('RamLift', [iron.child('Scrap press jaw', BODY_MATERIAL),
                                 heat.child('Heated teeth', GLOW), *marks],
                     CLAMP_LIFT_SIGNAL, f'TRamLift;0,0,0;{_point((3.2, 4.9, -2.7))};.96;')
    clamp = _animated('Ram', [lift], CLAMP_SIGNAL, phase, transform=_pose(initial))
    return _prop('FortressCrusherClamp', frame.child('Gantry rail', BODY_MATERIAL), clamp)


def _counterweight():
    frame, light, weight, glow = Mesh(), Mesh(), Mesh(), Mesh()
    frame.box((0, .38, 0), (10.2, .76, 5.9))
    for side in (-1, 1):
        frame.box((side * 4.15, 5.78, .18), (1.45, 10.8, 4.55))
        frame.box((side * 3.05, 7.70, .52), (.78, 9.2, 1.45))
        light.box((side * 3.05, 6.56, -.23), (.24, 6.4, .08))
        frame.box((side * 4.17, 1.0, -.55), (2.1, 1.93, 5.55))
    _hull(frame, ((-2.4, 4.9, 10.1, 11.35), (-.1, 5.22, 10.1, 12.72),
                  (1.86, 3.8, 10.4, 12.0)))
    frame.box((0, 10.44, -2.44), (4.6, .56, .44))
    light.box((0, 10.44, -2.68), (4.46, .12, .08))
    _hull(weight, ((-1.96, 2.39, -.43, 2.24), (-.98, 2.74, -.9, 2.54),
                   (1.84, 2.23, -.6, 2.30)))
    for x in (-1.62, 0, 1.62):
        weight.box((x, .12, -2.02), (.60, 1.55, .13))
        glow.box((x, .91, -2.08), (.73, .15, .16))
    hold = WINCH_DROP - WINCH_START - .26
    # Two events: the weight is hauled up on WINCH_SIGNAL (one slow motion), and drops on its own event
    # (WINCH_FALL_SIGNAL, 0.26 s before WINCH_DROP) on a node inside; it stays down.
    drop = _animated('CounterweightDrop', [weight.child('Winch weight', BODY_MATERIAL),
                                           glow.child('Weight lamps', GLOW)], WINCH_FALL_SIGNAL,
                     'TCounterweightDrop;0,0,0;0,-6.47,0;0.26;TCounterweightDrop;0,-6.47,0;0,-6.53,0;0.35;')
    falling = _animated('Counterweight', [drop], WINCH_SIGNAL, f'TCounterweight;0,6.9,0;0,8.2,0;{hold:.6g};',
                        _pose((0, 6.9, 0)))
    wake = Mesh()
    for index in range(7):
        lateral = index - 3
        _panel(wake, ((.21*lateral - .16, 0, 0), (.21*lateral + .16, 0, 0),
                      (1.1*lateral + .04, 1.15 - .12*abs(lateral), -.74),
                      (1.1*lateral - .04, 1.15 - .12*abs(lateral), -.74)))
    sparks = _animated('WinchSparks', [wake.child('Weight impact', GLOW)], WINCH_FALL_SIGNAL,
                       'SWinchSparks;0.01,0.01,0.01;1.25,1.25,1.25;0.26;'
                       'SWinchSparks;1.25,1.25,1.25;0.01,0.01,0.01;0.44;',
                       _pose((0, .84, -2), scale=(.01, .01, .01)))
    return _prop('FortressYardWinch', frame.child('Riveted winch gantry', BODY_MATERIAL),
                 light.child('Track guides', GLOW), falling, sparks)


def _carrier_belfry(mesh, x, z, bottom, width, height):
    shoulder = bottom + height * .68
    roof = bottom + height
    mesh.box((x, bottom + .16, z), (width * 1.22, .55, width * 1.2))
    mesh.box((x, (bottom + shoulder) / 2, z), (width, shoulder - bottom, width))
    for lateral in (-1, 1):
        mesh.box((x + lateral * width * .54, shoulder - height * .23, z),
                 (.23, height * .51, width * 1.25))
    _hull(mesh, ((z - width * .49, width * .54, shoulder - .1, shoulder + .13),
                 (z, .07, shoulder - .1, roof),
                 (z + width * .49, width * .54, shoulder - .1, shoulder + .13)),
          center_x=x)
    mesh.box((x, roof + .15, z), (.13, .61, .13))


def _carrier_forms():
    aft, aft_light, prow, prow_light = Mesh(), Mesh(), Mesh(), Mesh()
    _hull(aft, ((-11.5, 2.45, -1.34, 1.38), (-8.8, 3.15, -1.55, 1.8),
                (-3.0, 2.9, -1.44, 1.89), (.22, 2.5, -1.20, 1.78)))
    _hull(aft, ((-8.75, 1.10, 1.55, 3.45), (-6.05, 1.45, 1.8, 4.72),
                (-3.2, .68, 1.8, 3.56)))
    _carrier_belfry(aft, 0, -6.15, 4.32, 1.89, 3.14)
    for side in (-1, 1):
        aft.box((side * 1.6, -.23, -10.9), (1.25, 1.31, 1.05))
        aft_light.box((side * 1.6, -.23, -11.43), (.85, .73, .05))
        _carrier_belfry(aft, side * 1.55, -7.85, 2.06, 1.37, 2.83)
        for z in (-9.0, -7.2, -5.4):
            aft.box((side * 2.69, .27, z), (.48, 2.34, .28))
            aft_light.box((side * 3.0, .48, z), (.08, .44, .22))
    _hull(prow, ((.19, 2.5, -1.2, 1.78), (4.7, 2.57, -1.02, 1.77),
                 (9.65, 1.63, -.66, 1.04), (13.4, .31, -.20, .36)))
    _hull(prow, ((2.65, 1.14, 1.46, 2.31), (5.55, .95, 1.44, 2.65),
                 (7.14, .58, 1.2, 1.9)))
    _carrier_belfry(prow, 0, 5.85, 2.31, 1.32, 2.18)
    for x in (-.84, .84):
        for z in (4.8, 6.2, 7.6):
            prow.box((x, -.57, z), (.61, .41, .73))
    prow_light.box((0, 1.38, 9.66), (.87, .37, .06))
    # Keep each fragment's pivot within its own hull. The linked form is
    # unchanged before release, and the large parts roll around their centers.
    for mesh, center in ((aft, -5.8), (aft_light, -5.8), (prow, 5.75), (prow_light, 5.75)):
        mesh.verts[:] = [_point((x, y, z - center))
                         for x, y, z in (map(float, vertex.split(',')) for vertex in mesh.verts)]
    yield ('AftKeel', (0, 0, -5.8), aft, aft_light, (4.2, -1.40, -10.7), (-14, -20, 29))
    yield ('UpperProw', (0, 0, 5.75), prow, prow_light, (6.6, -1.15, 12.6), (11, 32, -31))
    for side, label in ((-1, 'PortEngine'), (1, 'StarboardEngine')):
        pod, pod_light = Mesh(), Mesh()
        _hull(pod, ((-8.1, 1.42, -.56, .82), (-6.55, 1.92, -.76, 1.27),
                   (-.62, 1.51, -.61, 1.31), (2.75, .63, -.15, .94)))
        pod.box((-side * 1.55, .12, -2.25), (2.12, .39, 5.9))
        pod.box((side * 1.1, .39, -5.53), (1.02, .37, 4.05))
        for z in (-6.55, -4.72, -2.89, -1.06):
            pod.box((side * 1.52, .21, z), (.72, 1.85, .49))
        pod_light.box((0, .02, -8.13), (1.65, .68, .068))
        yield (label, (side * 4.44, -.26, 0), pod, pod_light,
               (side * 14.8, -.85 + side * .21, 3.85), (8, side * 39, side * 41))


def _flash():
    bloom = Mesh()
    for x, z, width, height in ((-1.42, -.61, 1.55, 2.04), (.12, 0, 2.0, 2.32),
                                (1.42, .55, 1.12, 1.17)):
        _hull(bloom, ((z - 1.05, width * .45, -.61, height * .42),
                      (z - .42, width, -height * .48, height * .91),
                      (z + .76, width * .68, -.84, height),
                      (z + 1.4, width * .31, -.33, height * .58)), center_x=x)
    return _animated('CarrierFlare', [bloom.child('Fracture fireball', GLOW)],
                     CARRIER_SIGNAL, 'SCarrierFlare;0.004,0.004,0.004;1.35,1.35,1.35;0.13;'
                     'SCarrierFlare;1.35,1.35,1.35;0.004,0.004,0.004;0.62;',
                     _pose(scale=(.004, .004, .004)))


def _carrier_debris():
    fragments = (((-5.1, 2.4, -2.6), .74), ((3.9, 4.1, -1.5), .53),
                 ((-2.1, .6, 3.47), .83), ((4.75, 1.58, 2.51), .76), ((1.5, 3.8, 4.65), .44))
    for index, (drift, scale) in enumerate(fragments):
        slug = f'Fallout{index}'
        ash = Mesh()
        _hull(ash, ((-.86, .22, -.50, .12), (-.21, .63, -.61, .73),
                    (.48, .78, -.41, .56), (1, .28, -.32, .18)))
        piece = _animated(slug + 'Armor', [ash.child('Detached armor', BODY_MATERIAL)], CARRIER_SIGNAL,
                          f'S{slug}Armor;0.004,0.004,0.004;{_point((scale,) * 3)};0.64;'
                          f'S{slug}Armor;{_point((scale,) * 3)};0.004,0.004,0.004;1.73;',
                          _pose(yaw=1.23 * index, scale=(.004,) * 3))
        yield _animated(slug, [piece], CARRIER_SIGNAL,
                        f'T{slug};0,0,0;{_point(drift)};0.82;'
                        f'T{slug};{_point(drift)};{_point((drift[0] * 1.86, -.84, drift[2] * 1.9))};1.55;')


def _fracture_carrier():
    pieces = []
    for name, point, hull, lights, drift, angle in _carrier_forms():
        turn = name + 'Roll'
        children = [hull.child('Armored shell', BODY_MATERIAL), lights.child('Engine light', GLOW)]
        roll = _animated(turn, children, CARRIER_SIGNAL, f'R{turn};0,0,0;{_point(angle)};2.65;')
        end = tuple(value + delta for value, delta in zip(point, drift))
        move = f'T{name};{_point(point)};{_point(end)};2.65;'
        pieces.append(_animated(name, [roll], CARRIER_SIGNAL, move, _pose(point)))
    mount = {'name': 'Broadside', 'components': [_pose(yaw=1.49)],
             'children': pieces + [_flash(), *_carrier_debris()]}
    approach = CARRIER_BREAK - CARRIER_REVEAL
    deck = _animated('CarrierMotion', [mount], FLEET_SIGNAL,
                     f'TCarrierMotion;0,0,0;8.773,-1.545,-.455;{approach:.6g};'
                     'TCarrierMotion;8.773,-1.545,-.455;10.1,-1.72,-.83;3.2;')
    return _prop('FortressFractureCarrier', deck)


def _carrier_wreck():
    name, _, mesh, glow, _, _ = next(_carrier_forms())
    return _prop('FortressKeelWreck', mesh.child(name, BODY_MATERIAL), glow.child('Banked engines', GLOW))


def _crown_shutter():
    body, light = Mesh(), Mesh()
    _hull(body, ((-1.48, 4.9, 6.18, 9.41), (-.13, 5.1, 6.18, 9.80),
                 (1.28, 3.87, 6.55, 9.65)))
    for side in (-1, 1):
        body.box((side * 4.67, 7.4, -.72), (.72, 2.3, 1.53))
        body.box((side * 2.40, 8.14, -1.68), (2.47, .50, .39))
        light.box((side * 2.34, 8.11, -1.9), (2.32, .14, .04))
    light.box((0, 7.16, -1.63), (.49, 1.56, .093))
    return _prop('FortressCrownShutter', _animated('Crown', [body.child('Drop shutter', BODY_MATERIAL),
                 light.child('Gate release strips', GLOW)], BREACH_SIGNAL,
                 'TCrown;0,0,0;0,5.9,0;1.12;'))           # up on the breach, and up for good


def _breach_lintel(modkit=False):
    stone, crest = Mesh(), Mesh()
    _hull(stone, ((-.68, 2.13, 1.49, 2.30), (-.49, 2.58, 1.375, 2.75),
                  (.37, 2.34, 1.375, 2.50), (.63, 1.97, 1.57, 2.39)))
    for x, top in ((-2.05, 2.95), (-1.49, 2.81), (1.63, 2.91), (2.16, 2.78)):
        stone.box((x, (top + 1.64) / 2, -.39), (.34, top - 1.64, .67))
    _hull(crest, ((-.87, .41, 1.77, 2.55), (-.65, .62, 1.62, 2.81),
                  (-.44, .56, 1.65, 2.71)))
    for x, top in ((-1.92, 4.32), (1.97, 3.66)):
        for index in range(4):
            height = 2.79 + (top - 2.79) * index / 4
            stone.box((x + .15 * index, height, .13), (.23, .28, .28))
    start = (-1.86, 3.48, 3.46)
    lean = (-.86, 1.48, 1.88)
    # It falls onto the bar on LINTEL_SIGNAL (one motion) and lies there; as the player passes under it, it is
    # thrown clear on its own event (LINTEL_CLEAR_SIGNAL, on a node inside), and stays clear.
    script = (f'TLintel;{_point(start)};{_point(lean)};0.54;'
              f'TLintel;{_point(lean)};0,0,0;0.363;')
    marks = hazard_lip(-1.8, 1.8, 1.50, 1.64, -.68) if modkit else []
    clear = _animated('LintelClear', [stone.child('Falling stone crossbeam', BODY_MATERIAL),
                                      crest.child('Iron heraldic plate', STANDARD_MATERIAL), *marks],
                      LINTEL_CLEAR_SIGNAL, 'TLintelClear;0,0,0;-6.85,-1.32,-1.69;0.61;')
    node = _animated('Lintel', [clear], LINTEL_SIGNAL, script, _pose(start))
    return _prop('BasilicaBreachLintel', node)


def _keep_lock(side):
    body, light = Mesh(), Mesh()
    for height, width, depth in ((1.15, 3.3, 2.9), (3.65, 4.15, 2.4), (6.05, 3.35, 2.0)):
        body.box((side * -.28, height, 0), (width, 2.10, depth))
        body.box((side * .45, height + .30, -.85), (1.2, 1.09, 1.58))
        for x in (-1.42, -.73, .71, 1.37):
            body.box((x, height + .65, -depth / 2), (.20, .21, .29))
        light.box((side * -.9, height + .28, -depth / 2 - .045), (.36, .23, .075))
    _hull(body, ((-.94, 1.25, 6.60, 7.90), (.24, 1.14, 6.52, 8.57),
                 (1.18, .42, 6.7, 9.40)), center_x=side*.16)
    moving = _animated('KeepLock', [body.child('Iron locking plates', BODY_MATERIAL),
                                    light.child('Gate lock guides', GLOW)], KEEP_SIGNAL,
                       f'TKeepLock;0,0,0;{side * 3.6},.9,.3;0.87;'
                       f'TKeepLock;{side * 3.6},.9,.3;{side * 4.65},1.14,.5;1.06;')        # open for good
    return _prop(f'FortressKeepLock{side:+d}', moving)


def _breach_door(side, signal):
    body, light = Mesh(), Mesh()
    body.box((0, 3.08, 0), (4.85, 6.16, 1.68))
    body.box((side * 2.05, 3.10, -.96), (.40, 6.18, .42))
    body.box((0, 1.23, -.99), (4.70, .41, .32))
    body.box((0, 3.77, -1.02), (4.72, .48, .32))
    for x in (-1.49, -.75, 0, .75, 1.49):
        body.box((x, 2.37, -.99), (.24, 1.87, .27))
        for y in (1.23, 3.77, 5.41):
            body.box((x, y, -1.18), (.18, .19, .15))
    light.box((-side * 1.92, 3.75, -1.21), (.22, .29, .07))
    panel = {'name': 'Panel', 'children': [body.child('Hatch and rails', BODY_MATERIAL),
                                          light.child('Latch pilot', GLOW)],
             'components': [_transform(),
                            {'type': 'ScriptedTween', 'Name': signal,
                             'Script': f'TPanel;0,0,0;{side * 4.4},0,0;1.05;'},          # open for good
                            {'type': 'LevelEventReceiver', 'EventId': signal,
                             'ActionType': 'ScriptedTweenTrigger'}]}
    return _prop(f'FortressDoor{side:+d}', panel)


def _roof(mesh, z):
    for start, end, kind in NATIVE_ROOFS:
        world_start, world_end = start * SPEED, end * SPEED
        near, far = max(z, world_start), min(z + SLICE, world_end)
        if far <= near:
            continue
        half = ((0, 16.2), (3.0, 13.79), (5.66, 11.53), (8.0, 8.95),
                (9.9, 6.24), (11.1, 3.35), (11.8, -.88))
        if kind != 'nave':
            half = tuple((x, .78 * y) for x, y in half)
        arch = tuple((-x, y) for x, y in reversed(half[1:])) + half
        outer = tuple((x * 1.085, y if y < 0 else y + .86) for x, y in arch)
        origin = (0, 0, z)
        # Bare ribs survive between missing roof sections. Irregular remnants
        # cover only the reaches nearest the supporting masonry.
        for bay in range(floor(near / 9), ceil(far / 9)):
            segments = ((0, 1, 2, 9, 10, 11), (0, 1, 10, 11), (), (0, 1, 2, 3, 11),
                        (0, 1, 8, 9, 10, 11), (0, 10, 11), (0, 1, 9, 10, 11))[bay % 7]
            intact = len(arch) - 1
            ribs_intact = (range(0, 4) if bay % 7 == 3 else range(8, intact) if bay % 7 == 4
                           else range(intact))
            rib_end = bay * 9 + (1.15, 1.78, 1.4, 1.39, 1.68)[bay % 5]
            ribs = ((bay * 9, rib_end, ribs_intact, (), segments),
                    (rib_end, bay * 9 + 5.4, segments, ribs_intact, ()))
            for begin, end, segments, previous, following in ribs:
                first, last = max(near, begin), min(far, end)
                if last <= first:
                    continue
                for i in segments:
                    a, b = arch[i:i + 2]
                    c, d = outer[i:i + 2]
                    _face(mesh, ((*a, first), (*b, first), (*b, last), (*a, last)), origin)
                    _face(mesh, ((*c, first), (*c, last), (*d, last), (*d, first)), origin)
                    if first == world_start or (first == begin and i not in previous):
                        _face(mesh, ((*a, first), (*c, first), (*d, first), (*b, first)), origin)
                    if last == world_end or (last == end and i not in following):
                        _face(mesh, ((*a, last), (*b, last), (*d, last), (*c, last)), origin)
                    if i - 1 not in segments:
                        _face(mesh, ((*a, first), (*a, last), (*c, last), (*c, first)), origin)
                    if i + 1 not in segments:
                        _face(mesh, ((*b, last), (*b, first), (*d, first), (*d, last)), origin)


def _war_field(z, district):
    _, bank, _ = district
    contour = []
    for side in (-1, 1):
        heave = sin(z * .078 + side) * .21 + sin(z * .177 + side * 2) * .33
        berm = max(.28, bank * .64 + heave)
        half = [(0, ROAD_Y), (6.18, ROAD_Y), (6.8, .12 + heave * .22),
                (7.75, berm), (8.67, berm * .90), (10.48, .04 + heave),
                (12.28, -.46 + .53 * heave), (15.79, -.83 - heave),
                (21, -1.19 + heave), (31, -1.89 - heave), (48, -3.16)]
        points = []
        for x, height in half:
            if x > 8.67:
                sink = sum(exp(-((side * x - cx) / 2.5)**2 - ((z - at * SPEED) / 4.5)**2)
                           for cx, at in SHELL_PITS if abs(z - at * SPEED) < 12)
                height -= 1.05 * sink
            points.append((side * x, height))
        contour.extend(reversed(points) if side == -1 else points[1:])
    return contour


def _ruined_horizon(mesh, z, index, district):
    _, _, skyline = district
    for side in (-1, 1):
        pattern = (index * 13 + side * 3) % 7
        x = side * (31 + (index * 3 + side) % 12)
        near, far = z + 1.6, z + 14.8
        roof = min(21, max(7, .91 * skyline) + (index * 4 + side) % 8)
        if pattern in (0, 1, 4):
            for offset, height in ((-3.1, roof * .63), (2.8, roof)):
                _tower(mesh, z, x + offset - 1.36, x + offset + 1.36, -3, height,
                       near, far - 1.3, .31)
                _tower(mesh, z, x + offset - 1.04, x + offset + 1.04, height, height + 4.1,
                       near + .5, far - 1.5, .86, .23 * side)
            _tower(mesh, z, x - 2.2, x + 1.79, -3, roof * .38,
                   near + 2.3, far - 1.3, .34)
        elif pattern in (2, 3):
            for i in range(4):
                left = x - 4.2 + 1.98 * i
                top = roof * (.81 - .12 * i) + ((i + index) % 2)
                _tower(mesh, z, left, left + 2.04, -3.25, top,
                       near + .64 * i, far - .33 * i, .20, .29 * side)


def _terrain(plan):
    cuts = [phase['start'] for phase in plan['phases']][1:]
    districts = DISTRICTS['emperor']

    def district(index):
        return districts[sum(start <= index * SLICE / SPEED for start in cuts)]

    chunks, slices = [], []
    last = ceil((plan['duration'] * SPEED + 45) / SLICE)
    for index in range(-1, last + 1):
        z = index * SLICE
        mesh = _mesh(index)
        contours = [_war_field(z + step, district((z + step) / SLICE))
                    for step in range(0, SLICE + 1, 4)]
        for step, (near, far) in enumerate(zip(contours, contours[1:])):
            first, last = z + step * 4, z + (step + 1) * 4
            for row in range(len(near) - 1):
                _face(mesh, ((*near[row], first), (*far[row], last),
                             (*far[row + 1], last), (*near[row + 1], first)), (0, 0, z))
        _ruined_horizon(mesh, z, index, district(index))
        _roof(mesh, z)
        slices.append(mesh)
        for y in range(-3, 3):
            for x in range(-3, 3):
                chunk = _mesh(f'{x},{y},{index}')
                if y == floor(ROAD_Y / SLICE) and x in (-1, 0):
                    start, stop = (-6, 0) if x == -1 else (0, 6)
                    _face(chunk, ((start, ROAD_Y, z), (start, ROAD_Y, z + SLICE),
                                  (stop, ROAD_Y, z + SLICE), (stop, ROAD_Y, z)),
                          (x * SLICE, y * SLICE, z))
                chunks.append(chunk)
    return {'version': VERSION, 'chunkData': chunks, 'chunkSlices': slices}


def fortress(arrangement, modkit=False):
    """Place terrain, ramparts, moving scenery, and an open playable route.

    `modkit` stripes the dodge props in the patched game's paints; everything else is the same.
    """
    crusher = _scrap_engine(animated=True)
    winch = _counterweight()
    clamp = _crusher_clamp(modkit)
    models = [_rubble(), _dropship(), _scrap_engine(), crusher, winch, clamp]
    static, dynamic = {}, {}

    def place(key, x, at, *, y=ROAD_Y, yaw=0, scale=1, motion=False, sightline=4):
        z = at * SPEED
        index = floor(z / SLICE)
        window = (max(-1, index - sightline), index + (6 if motion else 3))
        group = dynamic if motion else static
        group.setdefault(window, []).append(_placement(key, x, y, z, yaw, scale))

    for at, x, yaw, size in WRECK_LAYOUT:
        place('AshfieldDropship', x, at, y=-.72, yaw=yaw, scale=size, sightline=6)
        place('AshfieldRubble', x * -.69, at + 4, y=-.24, yaw=-yaw, scale=size * .8)
    for make, sightline in ((basilica_battlefield, 6), (basilica_relics, 6), (basilica_trench, 3)):
        details, placements = make()
        models.extend(details)
        for key, x, at, y, yaw, scale in placements:
            place(key, x, at, y=y, yaw=yaw, scale=scale, sightline=sightline)
    siegefront, placements, siege_events = basilica_siegefront()
    models.extend(siegefront)
    for key, x, at, y, yaw, scale in placements:
        motion = key in MOTION_MODELS
        place(key, x, at, y=y, yaw=yaw, scale=scale, motion=motion, sightline=8 if motion else 6)
    architecture, placements, _ = basilica_architecture()
    models.extend(architecture)
    for member in placements:
        name = member['name']
        cell = floor(float(member['point'].split(',')[2]) / SLICE)
        if name == ROSE_NAME:
            dynamic.setdefault((cell - 8, cell + 3), []).append(member)
        else:
            lookahead = 5 if name == 'BasilicaBrokenChantry' else 8
            static.setdefault((max(-1, cell - lookahead), cell + 3), []).append(member)
    place(crusher['key'], -18.4, 157.0, y=-.68, yaw=-.55, scale=1.44, motion=True, sightline=8)
    place(clamp['key'], 0, CRUSHER_DUCK + .50 / SPEED, motion=True)
    place(winch['key'], -15.6, WINCH_AT, y=-.40, yaw=-.18, scale=1.21, motion=True, sightline=7)
    place('FortressScrapEngine', 21.2, 158.6, y=-.8, yaw=.30, scale=1.23, sightline=7)
    place('FortressScrapEngine', 22.4, 238.8, y=-.67, yaw=.32, scale=1.40, sightline=7)

    carrier, wreck, crown, lintel = _fracture_carrier(), _carrier_wreck(), _crown_shutter(), _breach_lintel(modkit)
    models.extend((carrier, wreck, crown, lintel))
    place(carrier['key'], -8, 618.4 / SPEED, y=8, scale=1.10, motion=True, sightline=8)
    place(wreck['key'], 21.8, 192.8, y=.3, yaw=-.34, scale=1.40, sightline=6)
    place(crown['key'], 0, CROWN_AT, scale=1.12, motion=True, sightline=7)
    place(lintel['key'], 0, LINTEL_DUCK, motion=True)
    for side in (-1, 1):
        door = _breach_door(side, BREACH_SIGNAL)
        keep_lock = _keep_lock(side)
        models.extend((door, keep_lock))
        place(door['key'], side * 4.92, DOORS_AT, scale=1.08, motion=True, sightline=6)
        place(keep_lock['key'], side * 5.25, 251.72, scale=1.08, motion=True, sightline=7)

    def groups(placements):
        return [{'range': f'{start},{end}', 'members': placements[(start, end)]}
                for start, end in sorted(placements)]

    machines, placements, machine_events = siege_setpieces(modkit)
    models.extend(machines)
    for member in placements:
        cell = floor(float(member['point'].split(',')[2]) / SLICE)
        dynamic.setdefault((cell - 6, cell + 4), []).append(member)
    art = {'staticProps': [], 'staticCullingRanges': groups(static), 'propsDictionary': models,
           'dynamicProps': [], 'dynamicCullingRanges': groups(dynamic)}
    events = tuple(sorted(((WINCH_START, WINCH_SIGNAL), (SCRAP_START, SCRAP_SIGNAL),
                           (WINCH_FALL, WINCH_FALL_SIGNAL), (SCRAP_BITE, SCRAP_STRIKE_SIGNAL),
                           (CLAMP_LIFT, CLAMP_LIFT_SIGNAL), (LINTEL_CLEAR, LINTEL_CLEAR_SIGNAL),
                           (CLAMP_START, CLAMP_SIGNAL), (CARRIER_REVEAL, FLEET_SIGNAL),
                           (CARRIER_BREAK, CARRIER_SIGNAL), (BREACH_OPEN, BREACH_SIGNAL),
                           (LINTEL_RELEASE, LINTEL_SIGNAL),
                           (KEEP_UNLOCK, KEEP_SIGNAL), (END_BEACON, END_SIGNAL), *machine_events, *siege_events)))
    return Stage(dict(COLORS), art, events, 'Fantasy',
                 lighting=dict(LIGHTING), geometry=_terrain(arrangement),
                 material_set='Castle', obstacle_set='Castle', enemy_color='76505A')
