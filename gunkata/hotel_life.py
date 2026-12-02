"""Life in the middle distance of Hotel After Hours, and one more way in for its staff.

A club room seen through a wide doorway in the ballroom wall: a lit floor, a mirror ball, three
beams that swing on the beat and people dancing. Traffic on the street outside the open sides of
the garage. A steel service door that is flung open as somebody steps out of it.

All of it stands outside the wall line or beyond the parked cars, never in the lane or in a
column an enemy uses. The frosted glass with party guests behind it is a wall bay and lives in
gunkata.hotel_dressing ('HotelSalonParty').
"""
from .hotel_dressing import NARROW, WALL, car_body
from .modelkit import BODY, GLOW, INVERT, Node, euler, prop

SPEED = 3.0
DANCE_LEAD, DANCE_SECONDS = 8.5, 12.0         # the lights start this long before the player is level with the door
TRAFFIC_X = 12.4                               # the street beyond the parked cars
SERVICE_DOOR_WIDE, SERVICE_DOOR_HIGH = 1.0, 2.15
SERVICE_DOOR_LEAD = .35


def _dancer(node, p, arms):
    """Somebody dancing, about 1.75 m tall, feet at the node's origin. `arms` are degrees from hanging, per arm."""
    dark = node.shape(p.black)
    for side in (-1, 1):
        dark.box((0, .44, side * .11), (.16, .88, .15))
        dark.box((0, -.28, 0), (.09, .56, .09), rot=euler(x=side * arms[side > 0]), at=(0, 1.42, side * .26))
    dark.box((0, 1.16, 0), (.2, .58, .4), taper=(1, 1.15))
    dark.box((0, 1.62, 0), (.2, .25, .2), taper=(.8, .8))


def dance_room(signal, unit, p):
    """Eight metres of ballroom wall with a wide doorway onto a club room. Built on the right wall.

    The beams swing a step every two beats and two of the dancers rock on the beat, for
    DANCE_SECONDS from the cue.
    """
    name = 'HotelDanceRoom'
    root = Node(name)
    wall, trim = root.shape(BODY), root.shape(p.gold)
    for z in (-3.3, 3.3):
        wall.box((WALL + .15, 3.5, z), (.3, 7.0, 1.4))
        trim.box((WALL - .02, 1.75, z - (.7 if z > 0 else -.7)), (.08, 3.5, .1))
    wall.box((WALL + .15, 5.25, 0), (.3, 3.5, 5.2))
    trim.box((WALL - .02, 3.5, 0), (.08, .1, 5.3))
    root.shape(GLOW).box((WALL - .04, 3.95, 0), (.04, .34, 2.2))                 # the sign over the door
    # The room: dark walls, three lit strips on the back wall, a floor of lit squares.
    wall.box((WALL + 6.4, 2.6, 0), (.2, 5.2, 8.0))
    for z in (-3.9, 3.9):
        wall.box((WALL + 3.3, 2.6, z), (6.2, 5.2, .2))
    wall.box((WALL + 3.3, 5.1, 0), (6.4, .2, 8.0))
    for z, paint in ((-2.4, p.fred), (0, p.fblue), (2.4, p.fgold)):
        root.shape(paint).box((WALL + 6.28, 2.3, z), (.04, 3.4, .5))
    tiles = (p.fred, p.fblue, p.fgold)
    for row in range(4):
        for column in range(5):
            if (row + column) % 2 == 0:
                root.shape(tiles[(row + 2 * column) % 3]).box(
                    (WALL + 1.1 + row * 1.3, .03, -2.6 + column * 1.3), (1.2, .04, 1.2))
    root.shape(GLOW).dome((WALL + 3.0, 4.35, 0), (.36, .36, .36), sides=6, bands=3, sweep=180)
    root.shape(p.gunmetal).tube((WALL + 3.0, 4.7, 0), (WALL + 3.0, 5.0, 0), .03, sides=4)
    # Beams from the ceiling, each on its own pivot. Every swing and every rock is its own event (dance_events) on its
    # own node: a chain of nodes, each turning its parent's pose on to the next one in one script of a beat or two,
    # so a restart part-way leaves no loop running on the old clock (docs/worlds.md, "Set pieces must survive a restart").
    swings, beats = dance_beats(unit)
    for index, (z, paint) in enumerate(((-1.7, p.fred), (0, p.fblue), (1.7, p.fgold))):
        a = (26, -22, 18)[index]
        poses = [(a, 0, -a * .6) if turn % 2 == 0 else (-a, 0, a * .6) for turn in range(swings + 1)]
        beam = root.child(f'{name}Beam{index}', at=(WALL + 3.0, 4.9, z), rot=euler(*poses[0]))
        tip = _chain(beam, f'{name}Beam{index}Swing', signal, poses, 2 * unit, 2)
        tip.shape(paint).lathe((0, 0, 0), (0, -4.8, 0), ((0, .05), (1, .42)), sides=5)
    spots = ((1.6, -1.5, (150, 40)), (2.9, .9, (30, 160)), (4.2, -.6, (150, 150)), (1.9, 2.1, (20, 60)),
             (4.6, 1.9, (160, 30)))
    for index, (x, z, arms) in enumerate(spots):
        yaw, lean = 40 * index, 9
        rocks = index < 2
        poses = [(0, yaw, lean if beat % 2 == 0 else -lean) for beat in range(beats + 1)] if rocks else [(0, yaw, 0)]
        dancer = root.child(f'{name}Dancer{index}', at=(WALL + x, .05, z), rot=euler(*poses[0]))
        if rocks:
            dancer = _chain(dancer, f'{name}Dancer{index}Rock', signal, poses, unit, 1)
        _dancer(dancer, p, arms)
    return prop(name, root)


def dance_beats(unit):
    """(swings of the beams, rocks of the dancers) in DANCE_SECONDS: a swing every two beats, a rock every beat."""
    return max(2, round(DANCE_SECONDS / (2 * unit))), round(DANCE_SECONDS / unit)


def dance_events(signal, cue, unit):
    """[(seconds, event)]: the club room's beats after its cue (the cue itself is `signal`)."""
    swings, beats = dance_beats(unit)
    used = sorted({2 * swing for swing in range(1, swings)} | set(range(1, beats)))
    return [(round(cue + beat * unit, 4), f'{signal}Beat{beat}') for beat in used]


def _chain(node, name, signal, poses, seconds, every):
    """Turn `node` (resting at poses[0]) through `poses`, one step of `seconds` each, every `every` beats: the first
    step on `node` itself on `signal`, each later one on a child of the last, which turns its parent's pose on to the
    next on its own beat's event. Returns the innermost node, which carries the shapes."""
    from .hotel_setpieces import turn_between

    node.tween(signal, [('R', poses[0], poses[1], seconds)])
    for step in range(1, len(poses) - 1):
        node = node.child(f'{name}{step}')
        node.tween(f'{signal}Beat{step * every}', [('R', (0, 0, 0), turn_between(poses[step], poses[step + 1]), seconds)])
    return node


def _night_bus(node, p, paint, side):
    """A single-decker bus, nose toward -z: tall enough to be seen over the parked cars, its windows lit."""
    node.shape(paint).box((0, 1.75, 0), (2.3, 2.9, 8.4))
    node.shape(p.black).box((0, .3, 0), (2.2, .3, 8.0))
    for face in (-1, 1):
        node.shape(GLOW).box((face * 1.16, 2.25, .2), (.03, .9, 6.6))               # the lit saloon
        for z in (-2.6, -.9, .8, 2.5):
            node.shape(paint).box((face * 1.17, 2.25, z + .2), (.04, .9, .12))       # window pillars
        for z in (-2.7, 2.6):
            node.shape(p.black).tube((face * .8, .45, z), (face * 1.16, .45, z), .45, sides=6)
    node.shape(GLOW).box((0, 2.95, -4.21), (1.5, .26, .03))                          # destination blind
    for face in (-1, 1):
        node.shape(GLOW).box((face * .8, .8, -4.21), (.3, .16, .03))
        node.shape(INVERT).box((face * .8, .9, 4.21), (.3, .14, .03))


def traffic_car(name, signal, side, forward, seconds, paint, p):
    """Traffic on the street outside the garage. A `forward` one is a night bus that overtakes; the others are cars coming the other way."""
    root = Node(name)
    x = side * TRAFFIC_X
    start, end = (-24.0, 60.0) if forward else (58.0, -26.0)
    away = (side * 70, 0, start)
    run = root.child(name + 'Run', at=away, rot=euler(y=180) if forward else None)
    if forward:
        _night_bus(run, p, paint, side)
    else:
        car_body(run, p, paint)
    run.tween(signal, [('T', away, (x, 0, start), .01), ('T', (x, 0, start), (x, 0, end), seconds),
                       ('T', (x, 0, end), away, .01)])
    return prop(name, root)


def service_door(name, signal, side, p):
    """A steel door in the service corridor wall, flung open into the corridor by whoever steps out.

    It stands proud of the wall, with the lit room behind it drawn on the wall, so it can be put
    anywhere along the corridor. It hangs on the far jamb: the open leaf is behind whoever steps out.
    """
    root = Node(name)
    half = SERVICE_DOOR_WIDE / 2
    frame = root.shape(p.gunmetal)
    for z in (-half - .05, half + .05):
        frame.box((-side * .05, SERVICE_DOOR_HIGH / 2, z), (.12, SERVICE_DOOR_HIGH, .1))
    frame.box((-side * .05, SERVICE_DOOR_HIGH + .05, 0), (.12, .1, SERVICE_DOOR_WIDE + .2))
    root.shape(GLOW).box((-side * .02, SERVICE_DOOR_HIGH / 2, 0), (.03, SERVICE_DOOR_HIGH, SERVICE_DOOR_WIDE))
    root.shape(GLOW).box((-side * .06, SERVICE_DOOR_HIGH + .3, 0), (.04, .16, .5))          # the exit sign
    leaf = root.child(name + 'Leaf', at=(-side * .08, 0, half))
    leaf.shape(p.gunmetal).box((0, SERVICE_DOOR_HIGH / 2, -half), (.06, SERVICE_DOOR_HIGH, SERVICE_DOOR_WIDE))
    leaf.shape(p.fgold).box((-side * .04, 1.05, -half), (.02, .1, SERVICE_DOOR_WIDE - .1))  # push bar
    leaf.shape(p.fblue).box((-side * .04, 1.6, -half), (.02, .3, .3))                       # wired glass
    leaf.tween(signal, [('R', (0, 0, 0), (0, side * 104, 0), .18), ('R', (0, side * 104, 0), (0, side * 90, 0), .25)])
    return prop(name, root)


def life_pieces(stunts, p, add, models, active, events, placement):
    """Add the pieces named in `stunts` (see gunkata.hotel_stunts.stunt_pieces, which calls this).

    dance: (seconds the player is level with the doorway, z, seconds per beat); traffic:
    [(seconds alongside, side, forward)]; service_doors: [(seconds somebody appears, side, z)].
    """
    if 'dance' in stunts:
        at, z, unit = stunts['dance']
        add(dance_room('GunkataHotelDance', unit, p), 'GunkataHotelDance', at - DANCE_LEAD, 0, z, wake=4.0)
        events.extend(dance_events('GunkataHotelDance', at - DANCE_LEAD, unit))
    paints = (p.black, p.red, p.white, p.blue)
    for index, (at, side, forward) in enumerate(stunts.get('traffic', ()), 1):
        name, signal = f'HotelTraffic{index}', f'GunkataHotelTraffic{index}'
        # A car that overtakes does 9 m/s, as the helicopter does; one coming the other way 8 m/s.
        seconds = 84 / 9 if forward else 84 / 8
        cue = at - (24 / 9 if forward else 58 / 8)
        add(traffic_car(name, signal, side, forward, seconds, paints[index % 4], p), signal, cue, 0, at * SPEED,
            wake=1.0)
    for index, (at, side, z) in enumerate(stunts.get('service_doors', ()), 1):
        name, signal = f'HotelServiceDoor{index}', f'GunkataHotelServiceDoor{index}'
        models.append(service_door(name, signal, side, p))
        active.append((placement(name, side * NARROW, 0, z), at - SERVICE_DOOR_LEAD - 3))
        events.append((at - SERVICE_DOOR_LEAD, signal))
