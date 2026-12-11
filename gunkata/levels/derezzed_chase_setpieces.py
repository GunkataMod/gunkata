"""Timed, replaceable silhouettes for the chase's paper set pieces."""
from ..modelkit import Node
from .derezzed_chase_chart import SPEED, time

HIDDEN = (.001,) * 3
FULL = (1,) * 3
ORIGIN = (0, 0, 0)


def _stage(world, root, at, position, events, *, until=None):
    x, y, z = position
    world.stage(root, None, at, x, z, y=y, until=until if until is not None else at + 2)
    for seconds, name in events:
        world.chart.event_at(seconds, name)


SKIP = ()            # names (or name prefixes) left out of this take: set by stage()


def _skipped(name):
    return any(name.startswith(s) for s in SKIP)


def _pulse(world, name, at, position, boxes, *, travel=None, hold=.65):
    """Show a silhouette briefly. All of its geometry rests collapsed."""
    if _skipped(name):
        return
    root = Node(name)
    visible = root.child(name + 'Visible', scale=HIDDEN)
    visible.tween(name, [('S', HIDDEN, FULL, .01), ('S', FULL, FULL, hold), ('S', FULL, HIDDEN, .01)])
    body = visible
    events = [(at, name)]
    if travel:
        body = visible.child(name + 'Motion', at=travel[0])
        body.tween(name + 'Move', [('T', *travel, hold), ('T', travel[1], travel[0], .01)])
        events.append((at, name + 'Move'))
    for material, centre, size in boxes:
        body.shape(material).box(centre, size)
    _stage(world, root, at, position, events)


def _frame_boxes(p, half, height, width=.25, depth=.35):
    return [(p.hull, (side * (half + width / 2), height / 2, 0), (width, height, depth))
            for side in (-1, 1)] + [(p.glow, (0, height + .12, 0), (2 * (half + width), .24, depth))]


def _craft_boxes(p, profile):
    if profile == 'barge':
        return [(p.plate, (0, 0, 0), (3.8, .62, 2.6)),
                (p.hot, (0, .36, -.35), (2.9, .15, 1.6))]
    if profile == 'dart':
        return [(p.ally, (0, 0, 0), (.65, .36, 2.5)),
                (p.glow, (0, 0, .37), (1.8, .14, .72))]
    return [(p.plate, (0, 0, 0), (1.45, .64, 3.2)),
            (p.line, (0, .06, .5), (4.3, .26, 1.35)),
            (p.hot, (0, -.33, -.45), (.8, .12, 1.25))]


# The six NEW entries each own a builder and take a cue and a world position.
def road_escort(world, at, position, name='RoadEscort'):
    _pulse(world, name, at, position, _craft_boxes(world.p, 'dart'),
           travel=((-1.8, 1, -2), (1.8, 0, 3)))


def open_launch(world, at, position):
    p = world.p
    _pulse(world, 'OpenLaunch', at, position,
           [(p.plate, (side * 7, .52, 0), (1.8, 1.04, 2.3))
            for side in (-1, 1)], hold=.85)


def rib_signals(world, at, position):
    # Echo the first rib's light farther down the road, inside the forward view.
    _pulse(world, 'TransparentRibs', at, position,
           [(world.p.glow, (side * 1.25, 3.5, 0), (.16, .85, .12)) for side in (-1, 1)])


def suspended_rails(world, at, position):
    p = world.p
    _pulse(world, 'SuspendedRails', at, position,
           [(p.ally, (side * 4.8, 0, 0), (.2, 1.65, 2.8)) for side in (-1, 1)]
           + [(p.glow, (side * 4.8, .85, 0), (.26, .12, 3.2)) for side in (-1, 1)])


def piston_gate(world, at, position):
    _split_gate(world, 'PistonGate', at, position, half=1.65, height=3.1)


def channel_rims(world, at, position):
    _pulse(world, 'ChannelRims', at, position,
           [(world.p.glow, (side * 7.1, .64, 0), (.5, .12, 4))
            for side in (-1, 1)], hold=.95)


def _split_gate(world, name, at, position, half, height, lead=.5):
    """An open passage even if the shutter cue is missed. Shutters sweep out above the opening."""
    if _skipped(name):
        return
    p = world.p
    root = Node(name)
    assembly = root.child(name + 'Assembly', scale=HIDDEN)
    preview = name + 'Ready'
    assembly.tween(preview, [('S', HIDDEN, FULL, .01), ('S', FULL, FULL, lead + .35),
                             ('S', FULL, HIDDEN, .01)])
    for material, centre, size in _frame_boxes(p, half, height):
        assembly.shape(material).box(centre, size)
    panel_height = height - .30
    events = [(at - lead, preview), (at, name), (at, name + 'Right')]
    for side, suffix, signal in ((-1, 'Left', name), (1, 'Right', name + 'Right')):
        panel = assembly.child(name + suffix, at=(side * .55, panel_height, 0))
        panel.shape(p.hot).box(ORIGIN, (1.05, .26, .28))
        opened = (side * (half + .38), panel_height + .32, 0)
        panel.tween(signal, [('T', panel.at, opened, .32), ('T', opened, opened, .06),
                             ('T', opened, panel.at, .01)])
    _stage(world, root, at - lead, position, events)


def _derez_wall(world, at, position):
    """The wall hangs above the road. Its centre drops before the side panels."""
    p = world.p
    name = 'DerezWall'
    root = Node(name)
    display = root.child('DerezWallReady', scale=HIDDEN)
    display.tween('DerezWallReady', [('S', HIDDEN, FULL, .01), ('S', FULL, FULL, .92),
                                    ('S', FULL, HIDDEN, .15)])
    events = [(at - .65, 'DerezWallReady')]
    for index in range(-2, 3):
        panel = display.child(f'DerezPanel{index + 3}', at=(index * .8, 0, 0))
        signal = name if index == 0 else f'{name}Panel{index + 3}'
        panel.shape(p.glow if index % 2 else p.ally).box(ORIGIN, (.72, 1.28, .17))
        panel.tween(signal, [('S', FULL, HIDDEN, .23), ('S', HIDDEN, HIDDEN, .25),
                             ('S', HIDDEN, FULL, .01)])
        events.append((at + abs(index) * .07, signal))
    _stage(world, root, at - .65, position, events)


def _carrier(world, at, position):
    p = world.p
    name = 'RelayCarrier'
    root = Node(name)
    display = root.child(name + 'Visible', scale=HIDDEN)
    display.tween(name, [('S', HIDDEN, FULL, .01)])
    hull = display.child(name + 'Hull', at=(-6, .8, -6))
    hull.tween(name + 'Enter', [('T', hull.at, ORIGIN, .85)])
    breakup = hull.child(name + 'Breakup')
    for material, centre, size in _craft_boxes(p, 'gunship'):
        breakup.shape(material).box(centre, tuple(n * 2.1 for n in size))
    breakup.tween('RelayCarrierBreak', [('S', FULL, HIDDEN, .19)])
    _stage(world, root, at, position,
           [(at, name), (at, name + 'Enter'), (time(50), 'RelayCarrierBreak')], until=time(50, 2))
    _pulse(world, 'CarrierFragments', time(50), position,
           [(p.hot, (side * (1 + index), index * .6, -index), (.66, .5, .72))
            for side in (-1, 1) for index in range(3)],
           travel=((0, 0, 0), (0, 1.8, -2.0)), hold=.46)


def _recognizer(world, at, position):
    p = world.p
    name = 'WalkerLanding'
    root = Node(name)
    display = root.child(name + 'Visible', scale=HIDDEN)
    display.tween(name, [('S', HIDDEN, FULL, .01)])
    legs = display.child(name + 'Legs', at=(0, 3, 0))
    legs.tween(name + 'Descend', [('T', legs.at, ORIGIN, .75)])
    walk = legs.child(name + 'Silhouette')
    boxes = _frame_boxes(p, 6.8, 5.3, width=.7, depth=1.2)
    for material, centre, size in boxes:
        walk.shape(material).box(centre, size)
    walk.tween('WalkerShatter', [('S', FULL, HIDDEN, .22)])
    _stage(world, root, at, position,
           [(at, name), (at, name + 'Descend'), (time(50, 2), 'WalkerShatter')],
           until=time(51))
    _pulse(world, 'WalkerReforms', time(51), (position[0], position[1] + 4, position[2]), boxes, hold=.24)


def _arcade(world, duration):
    from . import derezzed_chase_portal

    from .derezzed_chase_slice import FINAL_BAR
    at = time(FINAL_BAR, 2)
    models, active, events = derezzed_chase_portal.arcade(
        {'white': at - .33, 'hit': at}, world.p, duration, runner_material=world.p.ally)
    for member, wake in active:
        fields = member['point'].split(',')
        fields[2] = str(SPEED * at - 2)
        member['point'] = ','.join(fields)
        world.active.append((member, wake, duration))
    for seconds, name in events:
        world.chart.event_at(seconds, name)
    return models


def stage(world, duration, anchors, skip=()):
    global SKIP
    SKIP = tuple(skip)
    p = world.p

    def ground(bar, beat=1, *, x=0, y=0, ahead=10):
        return (x, y, time(bar, beat) * SPEED + ahead)

    def point(enemy, y=0, dz=0):
        return (enemy['x'], y, enemy['z'] + dz)

    def targets(bar, beat=1):
        return [e for e in anchors if e['bar'] == bar and e['beat'] == beat]

    def accent(name, bar, beat, position, boxes, **kwargs):
        _pulse(world, name, time(bar, beat), position, boxes, **kwargs)

    def fly(name, bar, beat, x, y, profile, travel, ahead=8):
        accent(name, bar, beat, ground(bar, beat, x=x, y=y, ahead=ahead),
               _craft_boxes(p, profile), travel=travel)

    first = ground(1, ahead=16.9)
    accent('OpeningGates', 1, 1, ground(1, ahead=15), _frame_boxes(p, 7.2, 4.8))
    accent('ForkedArch', 1, 1, first, _frame_boxes(p, 1.85, 3.75)
           + [(p.glow, (side * 1.9, 4.18, 0), (.28, .75, .3)) for side in (-1, 1)])
    road_escort(world, time(1), ground(1, x=-1, y=4.7))
    open_launch(world, time(1), ground(1, ahead=10))
    accent('LaunchStalls', 1, 2, ground(1, 2, x=-5.2, ahead=13),
           [(p.plate, (-3.2, 1.25, .4), (.35, 2.5, 1.6)),
            (p.ally, (-2.35, 2.62, .4), (2.05, .24, 1.6))])
    fly('CrossingDrones', 2, 3, 0, 4.5, 'dart', ((-5, 0, -1), (5, .45, 2)))
    rib_signals(world, time(2, 4), ground(2, 4, ahead=5.0))
    fly('RibbonCutter', 5, 2, -3, 3.3, 'dart', ((-4, 0, -1), (6, 0, 3)))
    _split_gate(world, 'LaunchLocks', time(6), ground(6, ahead=12), 5.4, 4.0)
    accent('SentinelHeads', 8, 1, ground(8, x=-5.9, y=3.0),
           [(p.plate, (0, 0, 0), (1.4, .85, 1.2)), (p.hot, (0, .04, -.63), (1, .16, .14))],
           travel=((-.5, .25, 0), (.55, 0, 0)))
    from .derezzed_chase_slice import TAKE20
    for index, enemy in enumerate(e for e in anchors if e['place'] == 'glass'):
        name = 'RimRezLeft' if enemy['x'] < 0 else 'RimRezRight'
        if TAKE20:
            # one beam, one event: the shared name fired 36 times for 6 listeners (the loading build trimmed it)
            name += f'{index + 1:02d}'
        accent(name, enemy['bar'], enemy['beat'] - 1,
               (-5.5 if enemy['x'] < 0 else 5.5, 0, enemy['z'] + .65),
               [(p.glow, (0, 1.5, 0), (.18, 3, .18))], hold=.5)
    suspended_rails(world, time(10), ground(10, y=3.35))
    fly('FreightBarge', 15, 1, 8.3, 1.25, 'barge', ((1, .1, -1), (2.7, 0, 4)), ahead=13)

    _derez_wall(world, time(17), point(targets(17)[0], y=5.25))
    for index, enemy in enumerate(e for e in anchors if e['arrival'] == 'rider'):
        name = 'RiderServiceGates' if index == 0 else f'RiderServiceGate{index + 1:02d}'
        cue_time = time(17) if index == 0 else enemy['t']
        _split_gate(world, name, cue_time, point(enemy, y=2.9, dz=7.5), 1.25, 4.1, lead=.65)

    for bar, name in ((18, 'CycleOvertakes'), (35, 'CycleOvertakesReturn')):
        boxes = [(p.ally, (side * 5.5, 0, 0), (.75, .46, 2.0)) for side in (-1, 1)]
        boxes += [(p.glow, (side * 6.2, .15, 1.3), (.12, .32, 2.9)) for side in (-1, 1)]
        accent(name, bar, 1, ground(bar, y=3.25, ahead=12), boxes, travel=((0, 0, -3), (0, .2, 4)))
    accent('ArenaSearchlights', 19, 1, point(targets(19)[0], y=4.8),
           [(p.glow, (0, 0, 0), (.24, .15, 4.4))], travel=((4, .5, 0), (0, 0, 0)))
    fly('CausewayTraffic', 21, 1, -2, 4.3, 'dart', ((-4, 0, 1), (5, 0, 2)))
    accent('FlightsOfDarts', 23, 1, ground(23, y=5.2),
           [(p.glow, (i * 1.2, abs(i) * .28, 0), (.42, .22, 1.4)) for i in (-1, 0, 1)],
           travel=((-4, 0, 0), (3, -.35, 2)))
    piston_gate(world, time(23), ground(23, 1.5, y=.45))
    fly('Gunships', 26, 1, 3, 5.5, 'gunship', ((-2, 0, -2), (3, .5, 3)))
    accent('Interdictors', 27, 1, point(targets(27)[0], y=4.5),
           _craft_boxes(p, 'gunship') + [(p.plate, (11.5, 0, 0), (2.8, .52, 2.9))],
           travel=((0, 1.6, -2), (0, 0, 1)))
    for index, enemy in enumerate(targets(28, 1) + targets(28, 2), 1):
        accent(f'InterdictorDeck{index}', 28, 2, point(enemy, y=3.45),
               [(p.plate, ORIGIN, (1.55, .25, 1.45))])
    fly('BlackoutFlyover', 29, 3.75, 0, 5.2, 'gunship',
        ((-5, 0, -1), (5, 0, 2)), ahead=8)
    accent('LightPods', 30, 1, ground(30, x=0.0, y=5.1, ahead=5),
           [(p.ally, ORIGIN, (1.18, .82, 1.25)), (p.glow, (0, 0, -.65), (.72, .26, .14))],
           travel=((0, 1.15, 0), (0, -.45, 0)))
    for index, enemy in enumerate(targets(32) + targets(32, 2.5)):
        accent('RezBeams' if index == 0 else 'RezBeamsPair', 32, 1, point(enemy, y=3.8),
               [(p.glow, (0, .65, 0), (.26, 1.4, .26)), (p.glow, ORIGIN, (1.3, .12, 1.3))])
    accent('SentinelReturn', 38, 1, ground(38, x=4.9, y=3.25),
           [(p.plate, ORIGIN, (1.38, .88, 1.2)), (p.hot, (0, 0, -.64), (.92, .24, .14))],
           travel=((.55, 0, 0), (-.45, 0, 0)))

    # The relay panels visibly switch off while dropping. The route stays open beneath them.
    accent('RelayDisconnect', 40, 1, point(targets(40)[0], y=4.6),
           [(p.ally, (side * 1.1, 0, 0), (1.95, 1.25, .24)) for side in (-1, 1)],
           travel=((0, .5, 0), (0, -1.1, 0)), hold=.42)
    accent('LiftDeck', 40, 2, ground(40, 2, x=-6.7, y=.33, ahead=6.5),
           [(p.plate, ORIGIN, (1.18, .42, 2.4))],
           travel=((0, -.6, 0), (0, .3, 0)))
    channel_rims(world, time(41), ground(41, ahead=11))
    fly('GunshipReturn', 42, 1, -3, 4.7, 'gunship', ((-3, .6, -2), (4, 0, 3)))
    fly('DroneReturn', 44, 1, -3.6, 2.85, 'dart', ((-2.1, 1, -1), (-.5, 0, 4)))
    fly('FreightBargeReturn', 44, 2, 7.5, 1.2, 'barge', ((1.5, .2, -1), (2.5, 0, 5)))

    rider, escort = targets(47, 2)
    carrier = point(rider, y=5.9, dz=23)
    _carrier(world, time(46, 3), carrier)
    road_escort(world, time(46, 3), point(escort, y=4.4), 'BridgeEscort')
    lip = [(p.hot, ORIGIN, (.24, .24, 2.6))]
    for bar, beat, side in ((46, 4, -1), (47, 2, 1)):
        accent('CarrierBolts' if side < 0 else 'CarrierBoltsReturn', bar, beat,
               ground(bar, beat, x=side * 8.4, y=.24, ahead=7), lip,
               travel=((side * 1.4, 2.2, 2), ORIGIN), hold=.38)
    accent('FinaleFins', 47, 2, ground(47, 2, x=6.9, y=3.8),
           [(p.plate, ORIGIN, (1.5, 2.3, .26))], travel=((1.7, .3, 0), (0, 0, 0)))
    from .derezzed_chase_slice import TAKE21
    # take 21: the walker lands further down the bridge (30 m, not 18.2 m), so the climax's men stand in front of it
    _recognizer(world, time(48), ground(48, ahead=30.0 if TAKE21 else 18.2))
    accent('FallingPanel', 49, 4, point(targets(49, 4)[0], y=3.5),
           [(p.hot, (-5.5, 0, 6.5), (1.8, .3, 1.25))], travel=((0, 1.3, 1), (0, -2.9, 0)))

    accent('CarrierCoreBlast', 50, 1, carrier,
           [(p.hot, (side * 1.6, 0, 0), (1.4, .34, .44)) for side in (-1, 1)]
           + [(p.glow, ORIGIN, (1.3, 1.1, 1.3))], hold=.41)
    from .derezzed_chase_slice import FINAL_BAR
    last = FINAL_BAR - 1            # the portal builds in the bar before the final hit (bar 50; take 20: 51)
    at = time(last)
    _pulse(world, 'PortalDais', at, ground(last, y=8.25, ahead=12),
           [(p.ally, (0, -.6, 0), (6.3, .34, 2.45)),
            (p.glow, ORIGIN, (3.65, .45, 1.3)), (p.glow, (0, 1.12, 0), (.66, 2.12, .66))], hold=1.45)
    accent('PortalStreams', last, 3, ground(last, y=8.15, ahead=12),
           [(p.glow, (side * 1.2, 0, 0), (.18, 1.3, .18)) for side in (-1, 1)],
           travel=(ORIGIN, (0, 2.2, 0)), hold=.44)
    accent('PortalFlare', last, 4, ground(last, y=8.3, ahead=12),
           [(p.glow, ORIGIN, (4.8, .3, .54))], hold=.26)
    accent('WhiteClosing', FINAL_BAR, 1, ground(FINAL_BAR, y=4, ahead=3.8), _frame_boxes(p, 2.05, 3.1, width=.5),
           travel=((0, .45, .36), (0, -.6, 0)), hold=.34)
    return _arcade(world, duration)
