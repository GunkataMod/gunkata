"""Original scrap machinery for the Basilica's road and keep."""

from math import cos, radians, sin

from .cinematic import BODY_MATERIAL, GLOW_MATERIAL, _placement, _point, _prop
from .city import SolidMesh
from .export import WORLD_UNITS_PER_SECOND as SPEED
from .grid_finale import _motion, _path
from .imperium import hazard_lip
from .terrain import ROAD_Y

WALKER_ADVANCE = 64.498
BOARDING_ADVANCE = 245.722
BOARDING_OPEN = 249.947
BOARDING_LIGHT = 252.506
WALKER_Z = 212.8
# Restarts (docs/worlds.md, "Set pieces must survive a restart"): each visible change is its own event at its own
# song time, on its own node, with no wait inside a script. A dodge prop comes down onto its obstacle on one event
# and swings clear as the player passes on another, on a node of its own inside the first; the boarding rig's crawl,
# ramp and lights each go on their own cue. Nothing is put back after a wait: each part ends where it stops.

# The game's own bar or pillar is stone that stands in the lane from far away. Each prop is
# therefore down on its obstacle while that is still thirteen metres off (inside the fog, so it is
# seen arriving) and waits there; it swings clear as the player passes.
TRAVEL, SETTLED = 1.2, 4.2
# obstruction time, source bank, original model key
SWEEPS = (
    (65.671, 1, 'BasilicaWalkerFirstSweep'),
    (71.547, 1, 'BasilicaWalkerSecondSweep'),
    (251.668, -1, 'BasilicaBoardingYoke'),
)
KICKS = (
    (68.863, 1, 'BasilicaWalkerGuardPlate'),
    (249.653, -1, 'BasilicaBoardingGuardPlate'),
)
FAULT = '(DoNotEdit)LiveMat_GlowInvert'


def _length(legs):
    return sum(duration for _, duration in legs)


def _shoes(name, x, first, walk):
    body, weld = SolidMesh(), SolidMesh()
    body.loft(((-1.86, .68, -.46, .62), (-1.43, .96, -.53, 1.18),
               (.54, .93, -.54, 1.49), (1.48, .62, -.48, .93)))
    body.box((.09, 1.72, .09), (1.24, 2.45, 1.48))
    body.column(0, .21, ((2.55, .61), (3.80, .55), (4.87, .69)), 6)
    for notch in (-.58, 0, .58):
        weld.box((notch, .13, -1.75), (.27, .12, .12))
    initial = (x, 0, first)
    legs = (((x, 0, first), walk), ((x, .81, first - .85), .40), ((x, 0, first - 2.16), .47))
    leg = _path('T', name, initial, legs)
    return _motion(name, 'BasilicaSlagWalkerMoves',
                   [body.child('Riveted shoe and knee piston', BODY_MATERIAL),
                    weld.child('Front shoe lamps', GLOW_MATERIAL)], leg, point=initial)


def _walker():
    shell, light, vents = SolidMesh(), SolidMesh(), SolidMesh()
    shell.loft(((-2.80, 1.58, 4.63, 7.26), (-1.62, 3.15, 3.83, 8.09),
                (1.18, 3.39, 3.68, 8.64), (2.40, 2.33, 4.25, 7.53)))
    shell.loft(((-4.31, .77, 5.81, 6.97), (-3.80, 1.23, 5.34, 7.19),
                (-2.62, 1.37, 5.32, 8.20), (-1.58, 1.11, 6.05, 8.33)))
    # An articulated furnace lip and asymmetrical bolt-on shoulders give the walker a face.
    shell.loft(((-4.76, .72, 5.15, 5.49), (-4.39, 1.41, 4.92, 5.54),
                (-3.38, 1.49, 4.86, 5.73), (-2.65, 1.16, 4.95, 5.61)))
    for x, height in ((-.99, .76), (-.52, .31), (0, .37), (.53, .28), (1.02, .62)):
        shell.box((x, 5.37 + height / 2, -4.32), (.26, height, .40))
    light.box((-.49, 6.45, -4.10), (.48, .23, .40))
    vents.box((.48, 6.51, -4.13), (.31, .15, .30))
    shell.box((.18, 6.83, -4.08), (1.49, .32, .44))
    for x, height, width in ((-3.39, 6.26, 2.45), (3.58, 6.82, 2.88)):
        shell.box((x, height, -.84), (width, 2.09, 3.32))
        for y in (height - .43, height + .17):
            vents.box((x, y, -2.53), (width * .50, .16, .054))
    for x, height in ((1.58, 9.09), (2.58, 9.67)):
        shell.column(x, 1.0, ((7.79, .41), (height - .19, .38), (height, .54)), 6)
        light.column(x, 1.0, ((height, .34), (height + .08, .34)), 6)
    for x in (-.98, 0, .98):
        light.box((x, 4.59, -2.86), (.25, .21, .14))

    brace, brace_light = SolidMesh(), SolidMesh()
    brace.box((-4.65, 5.36, -.53), (1.10, 3.45, 1.34))
    brace.box((-4.67, 3.83, -1.22), (1.67, .88, 2.63))
    brace_light.box((-4.66, 3.83, -2.56), (.73, .21, .07))
    signal = 'BasilicaSlagWalkerMoves'
    legs = (((-.45, .74, -.42), .76), ((-.82, -.36, -1.26), .413),
            ((-.28, .30, 1.28), 2.63), ((-.63, -.12, -.24), 3.42))
    brace_shift = _path('T', 'RamBrace', (0, 0, 0), legs)
    limb = _motion('RamBrace', signal, [brace.child('Low wrecking yoke', BODY_MATERIAL),
                                         brace_light.child('Yoke lamp', FAULT)], brace_shift)
    legs = (((-.21, .25, -.58), .54), ((-.36, 0, -1.41), .633),
            ((-.08, .12, -1.82), 2.23), ((-.31, 0, -1.69), 3.65))
    advance = _path('T', 'WalkerChassis', (0, 0, 0), legs)
    # Ground the mass on a plate bed that breaks into the trench bank.
    bed, seam = SolidMesh(), SolidMesh()
    bed.box((0, -.66, 1.4), (6.5, 1.32, 12.6))
    for x in (-2.68, 2.68):
        seam.box((x, .024, 1.37), (.18, .06, 11.26))
    return _prop('BasilicaSlagWalker', bed.child('Ferrous walker pad', BODY_MATERIAL),
                 seam.child('Crane pad rails', GLOW_MATERIAL),
                 _motion('WalkerChassis', signal, [shell.child('Asymmetrical furnace chassis', BODY_MATERIAL),
                          light.child('Furnace eyes and stack mouths', GLOW_MATERIAL),
                          vents.child('Welded shoulder slats', FAULT), limb], advance),
                 _shoes('LeftWalkerShoe', -1.48, -.79, .05),
                 _shoes('RightWalkerShoe', 1.62, .48, .46))


def _guard_plate(name, signal, bank, lead, hold, modkit=False, contact=None):
    metal, rivets = SolidMesh(), SolidMesh()
    metal.loft(((-.49, .36, .32, 2.52), (-.35, .43, .03, 3.10),
                (.24, .39, .07, 3.05), (.40, .27, .23, 2.71)))
    for y in (.49, 1.11, 1.73, 2.34):
        rivets.box((0, y, -.479), (.47, .14, .055))
    initial = (bank * 4.72, 1.96, 6.84)
    front = (0, 0, 0)
    # On its cue it swings in and settles on its pillar (one motion of `lead` s); as the player passes (`contact`,
    # its own event, signal + 'Away') a node inside it throws it clear, where it stays.
    travel = _path('T', 'PlateTravel', initial, (((bank * 2.16, .89, 3.01), lead * .51), (front, lead * .49)))
    turn = -bank * 27
    pivot = _path('R', 'PlateBank', (0, 0, turn), ((front, lead),))
    marks = hazard_lip(-.36, .36, 1.30, 1.62, -.49) if modkit else []
    away = signal + 'Away'
    swing = _motion('PlateSwing', away, [metal.child('Discarded gate tooth', BODY_MATERIAL),
                                         rivets.child('Charge marks', FAULT), *marks],
                    _path('R', 'PlateSwing', front, (((0, 0, -bank * 42), .54),)))
    shape = _motion('PlateBank', signal, [swing], pivot, roll=turn)
    out = _motion('PlateOut', away, [shape], _path('T', 'PlateOut', front, (((bank * 3.45, .61, -2.8), .54),)))
    return _prop(name, _motion('PlateTravel', signal, [out], travel, point=initial)), [(contact, away)]


def _sweep_arm(name, signal, bank, lead, hold, modkit=False, contact=None):
    beam, light = SolidMesh(), SolidMesh()
    # The lip meets the underside of the stock short-limbo bar. The side yoke
    # rises past the beam and is never part of the game's collision surface.
    beam.loft(((-.52, 1.45, 1.41, 1.99), (-.39, 2.05, 1.375, 2.14),
               (.34, 2.05, 1.375, 2.15), (.60, 1.47, 1.49, 2.06)))
    for x, height in ((2.42, 2.39), (3.42, 2.76), (4.43, 3.23)):
        beam.box((bank * x, height, .41 + x * .095), (1.36, .76, 1.33))
        light.box((bank * x, height + .11, -.257 + x * .095), (.49, .14, .06))
    beam.column(bank * 4.82, .91, ((2.93, .66), (3.67, .69), (3.89, .43)), 6)
    for x in (-1.47, -.72, 0, .72, 1.47):
        light.box((x, 1.65, -.465), (.28, .19, .09))
    offset = (bank * 5.35, 2.78, 6.50)
    rest = (0, 0, 0)
    # On its cue it comes down onto its bar (one motion of `lead` s); as the player passes under it (`contact`, its
    # own event, signal + 'Away') a node inside it lifts it clear, where it stays.
    script = _path('T', 'SweepTravel', offset, (((bank * 2.87, 1.27, 2.84), lead * .57), (rest, lead * .43)))
    # In a mod-kit build the bar inside is invisible, so the lip to get under is striped.
    marks = hazard_lip(-1.45, 1.45, 1.41, 1.55, -.52) if modkit else []
    away = signal + 'Away'
    lift = _motion('SweepOut', away, [beam.child('Forged traveling yoke', BODY_MATERIAL),
                                      light.child('Yoke ember slots', GLOW_MATERIAL), *marks],
                   _path('T', 'SweepOut', rest, (((bank * .94, 1.70, -.38), .16), ((bank * 5.65, 3.68, -2.35), .53))))
    return _prop(name, _motion('SweepTravel', signal, [lift], script, point=offset)), [(contact, away)]


def _boarding_rig():
    shell, work_light, slots = SolidMesh(), SolidMesh(), SolidMesh()
    shell.loft(((-4.82, 2.46, 1.20, 2.93), (-3.69, 3.24, .79, 4.49),
                (.63, 3.44, .74, 5.17), (3.76, 2.76, .93, 4.41)))
    shell.loft(((-2.02, 2.48, 4.34, 6.61), (-.71, 2.99, 4.41, 7.43),
                (2.72, 2.52, 4.59, 6.69)))
    for side in (-1, 1):
        x = side * 3.43
        shell.box((x, .52, -.10), (1.53, 1.93, 9.16))
        shell.box((x, 1.60, -.22), (1.81, .84, 8.74))
        for z in (-3.89, -2.59, -1.29, .16, 1.65, 3.33):
            shell.box((x, .52, z), (1.67, 1.53, .31))
        shell.box((side * 2.65, 3.92, -3.91), (.91, 2.24, 1.74))
        work_light.box((side * 2.85, 4.16, -4.85), (.59, .69, .09))
    for x, offset in ((-2.23, .0), (-1.50, .24), (-.79, .16), (.79, .09), (1.51, .31), (2.23, .0)):
        shell.box((x, 2.17 + offset, -4.12), (.55, 1.89, 1.13))
        slots.box((x * .91, 5.34, -1.39), (.41, .26, .071))

    ramp, lanes = SolidMesh(), SolidMesh()
    ramp.box((0, -.11, -1.83), (4.17, .22, 3.70))
    for x in (-1.74, 1.74):
        ramp.box((x, .04, -1.85), (.35, .12, 3.70))
        lanes.box((x, .119, -1.78), (.14, .075, 3.43))
    for z in (-3.37, -2.62, -1.87, -1.12, -.37):
        ramp.box((0, .044, z), (2.79, .087, .115))
    # Rotate a folded ramp forward and down away from the mouth of the hull.
    hinge = (0, 1.52, -4.24)
    folded = radians(86) / 2
    ramp_panel = _motion('BoardingRamp', 'BasilicaBoardingRampOpens',
                         [ramp.child('Ribbed boarding ramp', BODY_MATERIAL),
                          lanes.child('Ramp wayfinding strips', GLOW_MATERIAL)],
                         'RBoardingRamp;86,0,0;-24,0,0;1.18;', point=hinge)
    ramp_panel['components'][0]['values'] = _point((*hinge, sin(folded), 0, 0, cos(folded), 1, 1, 1))
    flood = SolidMesh()
    for x in (-1.03, -.32, .41, 1.19):
        flood.box((x, 0, 0), (.37, .75, .13))
    ignite = _path('S', 'FurnaceFlood', (.012, .012, .012), (((1.0, 1.0, 1.0), .22),))
    mouth = _motion('FurnaceFlood', 'BasilicaBoardingFurnaceLights',
                    [flood.child('Furnace floodlights', GLOW_MATERIAL)], ignite,
                    point=(0, 2.16, -4.79), scale=.012)
    # Each on its own cue (siege_setpieces' events): the crawl, the ramp coming down, the furnace lights.
    crawl = _path('T', 'BoardingCrawl', (-.66, 0, 4.15), (((.46, 0, .81), 1.42), ((.68, 0, -.12), .40)))
    parts = [shell.child('Tracked siege chassis and toothed prow', BODY_MATERIAL),
             work_light.child('Turret lamps', GLOW_MATERIAL),
             slots.child('Furnace vents', FAULT), ramp_panel, mouth]
    return _prop('BasilicaBoardingRig', _motion('BoardingCrawl', 'BasilicaBoardingRigMoves', parts, crawl,
                                               point=(-.66, 0, 4.15)))


def siege_setpieces(modkit=False):
    """Return the machines, timed prop overlays, and their animation triggers.

    `modkit` adds warning stripes in the patched game's paints to the props the player dodges.
    """
    models = [_walker(), _boarding_rig()]
    placements = [_placement('BasilicaSlagWalker', 10.88, ROAD_Y, WALKER_Z),
                  _placement('BasilicaBoardingRig', -11.92, ROAD_Y, 784.15)]
    events = [(WALKER_ADVANCE, 'BasilicaSlagWalkerMoves'), (BOARDING_ADVANCE, 'BasilicaBoardingRigMoves'),
              (BOARDING_OPEN, 'BasilicaBoardingRampOpens'), (BOARDING_LIGHT, 'BasilicaBoardingFurnaceLights')]
    # A plate stands centred on its pillar (0.375 m off the centre line), so the pair read as one
    # obstacle no wider than the pillar.
    for placements_by_type, make, x_offset in ((SWEEPS, _sweep_arm, 0), (KICKS, _guard_plate, .375)):
        for contact, bank, name in placements_by_type:
            signal = name + 'Moves'
            model, later = make(name, signal, bank, TRAVEL, SETTLED, modkit, contact=contact)
            models.append(model)
            placements.append(_placement(name, x_offset * bank, ROAD_Y, contact * SPEED + .50))
            events.append((round(contact - SETTLED - TRAVEL, 3), signal))
            events.extend(later)
    return tuple(models), tuple(placements), tuple(sorted(events))
