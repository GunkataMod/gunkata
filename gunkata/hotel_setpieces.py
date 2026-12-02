"""Set pieces for Hotel After Hours: a limousine through the wall, a falling
chandelier and a service-corridor blast. Each is cued a moment before the beat
it belongs to, and the two that block the lane are built round an obstacle
that rises inside them."""
from math import asin, atan2, cos, degrees, pi, sin

from .modelkit import BODY, GLOW, INVERT, Node, euler, prop

SPEED = 3.0
LIMO_SIGNAL, CHANDELIER_SIGNAL, BLAST_SIGNAL = 'HotelLimoCrash', 'HotelChandelierFalls', 'HotelServiceBlast'


def _placement(name, x, y, z):
    return {'name': name, 'point': f'{x:.4g},{y:.4g},{z:.6g},0,0,0,1', 'scale': '1,1,1'}


def _limo():
    """A stretch limousine, nose toward -z, that slides in sideways and spins out."""
    root = Node('HotelLimo')
    slide = root.child('LimoSlide', at=(-25, 0, 0))
    spin = slide.child('LimoSpin', rot=euler(y=-90))
    body, lamp, tail = spin.shape(BODY), spin.shape(GLOW), spin.shape(INVERT)
    # Long low body with a raised cabin, drawn as a side profile (z, y).
    body.profile(((-3.9, .35), (-3.9, .78), (-3.4, .95), (-2.2, 1.0), (-1.6, 1.42), (2.3, 1.42),
                  (2.9, 1.02), (3.8, .98), (3.9, .7), (3.9, .35)), -.95, .95, bevel=.12)
    for z in (-2.7, 2.7):
        for side in (-1, 1):
            body.tube((side * .78, .36, z), (side * 1.0, .36, z), .36, sides=8)
    for side in (-1, 1):
        lamp.box((side * .62, .72, -3.93), (.42, .16, .06))
        tail.box((side * .62, .8, 3.93), (.5, .12, .06))
        for z in (-.9, .2, 1.3):
            lamp.box((side * .96, 1.17, z), (.04, .3, .85))
    lamp.box((0, 1.18, -1.92), (1.5, .3, .05))
    burst = .9
    slide.tween(LIMO_SIGNAL, [('T', (-25, 0, 0), (-5, 0, .8), burst), ('T', (-5, 0, .8), (5.5, 0, 2.0), .9),
                              ('T', (5.5, 0, 2.0), (8.6, 0, 2.6), .8)])
    spin.tween(LIMO_SIGNAL, [('R', (0, -90, 0), (0, -82, 0), burst), ('R', (0, -82, 0), (0, -40, 3), .9),
                             ('R', (0, -40, 3), (0, 8, 0), .8)])
    # Wall panels and a door thrown across the floor ahead of the car.
    throws = (((-13.5, 1.6, -1.6), (-6, .3, -3.5), (70, 40, 20)), ((-13.5, 2.8, .4), (-3.5, .2, 3.2), (-60, 25, 80)),
              ((-13.5, 1.0, 1.8), (-8.5, .15, 4.5), (85, -50, 10)), ((-13.5, 3.6, -.4), (1.5, .25, 5.5), (40, 90, -70)))
    for index, (start, end, tumble) in enumerate(throws):
        panel = root.child(f'LimoDebris{index}', at=start)
        piece = panel.child(f'LimoDebris{index}Spin')
        piece.shape(BODY).box((0, 0, 0), (.18, 1.7, 1.3))
        piece.shape(GLOW).box((.1, 0, 0), (.02, 1.2, .1))
        mid = tuple((a + b) / 2 + (0, 1.2, 0)[i] for i, (a, b) in enumerate(zip(start, end)))
        panel.tween(LIMO_SIGNAL, [('W', .55), ('T', start, mid, .45), ('T', mid, end, .5)])
        half = tuple(v / 2 for v in tumble)
        piece.tween(LIMO_SIGNAL, [('W', .55), ('R', (0, 0, 0), half, .45), ('R', half, tumble, .5)])
    return prop('HotelLimo', root)


COLLIDER = .75      # the width of the game's pillar


def _slim_chandelier(brass, light):
    """The mod-kit chandelier. The pillar inside it is invisible, so nothing has to be hidden.

    What stands from the floor to head height is a square crystal lantern exactly as wide as the
    collider. The wide tiers and their crystals hang above head height, where nobody has to lean round them, and
    carry the eye up to 4 m: it still reads as a thing that fills the lane from floor to ceiling.
    """
    # A four-sided lathe this far out to its corners is a square exactly as wide as the collider.
    reach = COLLIDER / 2 / cos(pi / 4)
    brass.lathe((0, -.14, 0), (0, .12, 0), ((0, reach), (1, reach)), sides=4)                # foot, down to the floor once landed
    light.lathe((0, .12, 0), (0, 2.05, 0), ((0, reach), (1, reach)), sides=4)                # lit crystal lantern
    for y in (.12, .76, 1.4, 2.05):
        brass.lathe((0, y - .04, 0), (0, y + .04, 0), ((0, reach + .012), (1, reach + .012)), sides=4)   # brass bands
    for corner in range(4):
        angle = pi / 4 + corner * pi / 2
        x, z = (reach + .005) * cos(angle), (reach + .005) * sin(angle)
        brass.tube((x, .12, z), (x, 2.05, z), .012, sides=4)                                 # corner rods
    brass.lathe((0, 2.09, 0), (0, 2.32, 0), ((0, reach), (1, .08)), sides=4)                 # shoulder up to the stem
    brass.tube((0, 2.3, 0), (0, 4.1, 0), .05, sides=6)                                       # thin stem
    brass.tube((0, 4.1, 0), (0, 8.4, 0), .025, sides=4)                                      # chain back up to the ceiling
    # Three lit tiers, widest lowest, all above head height.
    for y, radius in ((2.55, 1.05), (3.15, .8), (3.7, .55)):
        brass.lathe((0, y, 0), (0, y + .08, 0), ((0, radius), (1, radius * .96)), sides=12)
        light.lathe((0, y + .08, 0), (0, y + .2, 0), ((0, radius * .94), (1, radius * .8)), sides=12)
        for index in range(8):
            angle = index * pi / 4
            x, z = radius * cos(angle), radius * sin(angle)
            if index % 2 == 0:
                brass.tube((0, y + .3, 0), (x * .95, y + .04, z * .95), .025, sides=4)       # arms out from the stem
            light.tube((x * .97, y, z * .97), (x * .97, y - .3, z * .97), .05, .012, sides=4)    # hanging crystals
    light.dome((0, 4.05, 0), (.14, .14, .14), sides=6, bands=3, sweep=180)


def _chandelier(modkit=False):
    """A tiered chandelier slim enough to hide the pillar that rises inside it."""
    root = Node('HotelFallingChandelier')
    drop = root.child('ChandelierDrop', at=(0, 4.6, 0))
    brass, light = drop.shape(BODY), drop.shape(GLOW)
    fall = [('T', (0, 4.6, 0), (0, .18, 0), .42), ('T', (0, .18, 0), (0, .5, 0), .1),
            ('T', (0, .5, 0), (0, .12, 0), .12)]
    if modkit:
        _slim_chandelier(brass, light)
        drop.tween(CHANDELIER_SIGNAL, fall)
        return prop('HotelFallingChandelier', root)
    brass.tube((0, 0, 0), (0, 3.9, 0), .09, sides=6)
    # A fluted core wide and tall enough to swallow the 0.84 m by 4 m pillar that rises inside it.
    brass.lathe((0, -.1, 0), (0, 4.15, 0), ((0, .6), (1, .6)), sides=8)
    # Tiers barely wider than the core: what looks solid must be no wider than what collides.
    for y, radius in ((.25, .78), (1.05, .74), (1.85, .7), (2.6, .66)):
        brass.lathe((0, y, 0), (0, y + .16, 0), ((0, radius), (1, radius * .9)), sides=8)
        light.lathe((0, y + .16, 0), (0, y + .42, 0), ((0, radius * .82), (1, radius * .55)), sides=8)
    light.dome((0, .05, 0), (.3, .3, .3), sides=6, bands=3, sweep=180)
    drop.tween(CHANDELIER_SIGNAL, fall)
    return prop('HotelFallingChandelier', root)


def _blast():
    """A fireball out of the right-hand wall and a ceiling beam that drops across the lane."""
    root = Node('HotelServiceBlast')
    ball = root.child('BlastFire', at=(8.5, 2.2, -1.5), scale=.01)
    ball.shape(INVERT).dome((0, 0, 0), (4.2, 3.4, 4.2), sides=8, bands=4, sweep=180)
    ball.shape(GLOW).dome((0, 0, 0), (2.4, 2.0, 2.4), sides=6, bands=3, sweep=180)
    tiny = (.01, .01, .01)
    ball.tween(BLAST_SIGNAL, [('S', tiny, (1, 1, 1), .14), ('S', (1, 1, 1), (1.5, 1.3, 1.5), .3),
                              ('S', (1.5, 1.3, 1.5), tiny, .45)])
    beam = root.child('BlastBeam', at=(1.5, 5.4, 0), rot=euler(z=0))
    truss, strip = beam.shape(BODY), beam.shape(GLOW)
    # The beam's underside sits at the duck bar's height once it has landed.
    truss.box((0, .36, 0), (9.5, .72, .8))
    for x in (-3.6, -1.2, 1.2, 3.6):
        truss.box((x, .95, 0), (.3, .5, .9))
    strip.box((0, .02, -.41), (8.6, .1, .04))
    rest = (.4, 1.4, 0)
    beam.tween(BLAST_SIGNAL, [('W', .12), ('T', (1.5, 5.4, 0), (.9, 1.55, 0), .5), ('T', (.9, 1.55, 0), rest, .12)])
    return prop('HotelServiceBlast', root)


def _lift(name, signal, side):
    """A lift in the side wall. Its doors part on the cue and the lit car is what the eye catches."""
    root = Node(name)
    shell, light = root.shape(BODY), root.shape(GLOW)
    face = side * .9                      # the door plane, measured from where the enemy stands
    shell.box((side * 2.2, 1.5, 0), (.2, 3.0, 2.9))                    # back of the car
    for z in (-1.35, 1.35):
        shell.box((side * 1.5, 1.5, z), (1.5, 3.0, .2))
    shell.box((side * 1.5, 2.85, 0), (1.6, .3, 2.9))
    light.box((side * 2.08, 1.4, 0), (.04, 2.5, 2.3))                  # lit interior
    light.box((face - side * .06, 2.82, 0), (.04, .14, .7))            # floor indicator
    for index, way in enumerate((-1, 1)):
        door = root.child(f'{name}Door{index}', at=(face, 0, way * .58))
        door.shape(BODY).box((0, 1.3, 0), (.08, 2.6, 1.14))
        door.shape(GLOW).box((-side * .05, 1.3, -way * .54), (.02, 2.4, .04))
        door.tween(signal, [('T', (face, 0, way * .58), (face, 0, way * 1.7), .45)])
    return prop(name, root)


def _skylight(name, signal):
    """A glazed roof light over the lane. It bursts and its panes come down ahead of whoever drops through."""
    root = Node(name)
    frame = root.shape(BODY)
    for x in (-1.9, 1.9):
        frame.box((x, 0, 0), (.14, .14, 3.0))
    for z in (-1.5, 1.5):
        frame.box((0, 0, z), (3.9, .14, .14))
    # A shaft up through the ceiling void, so whoever drops in comes out of an opening and not thin air.
    for x in (-1.9, 1.9):
        frame.box((x, .9, 0), (.1, 1.8, 3.0))
    for z in (-1.5, 1.5):
        frame.box((0, .9, z), (3.9, 1.8, .1))
    spots = [(x, z) for x in (-1.25, 0, 1.25) for z in (-.75, .75)]
    for index, (x, z) in enumerate(spots):
        pane = root.child(f'{name}Pane{index}', at=(x, 0, z))
        pane.shape(GLOW).box((0, 0, 0), (1.15, .03, 1.35))
        fall = (x * 1.5, -4.4, z * 1.4 - .6)
        # They land flat and broken on the floor, not standing on edge where the guards run in (check_paths).
        spin = (6 - 4 * (index % 3), 35 * index - 80, 5 * (index % 2) - 3)
        turn = root_spin = pane.child(f'{name}Turn{index}')
        pane.shapes, turn.shapes = {}, pane.shapes
        pane.tween(signal, [('T', (x, 0, z), fall, .5 + .05 * index)])
        turn.tween(signal, [('R', (0, 0, 0), spin, .5 + .05 * index)])
    # Two ropes come down with them, one beside each column they land in.
    for index, x in enumerate((-2.45, 2.45)):
        rope = root.child(f'{name}Rope{index}', at=(x, 4.3, .5))
        rope.shape(BODY).box((0, -2.15, 0), (.05, 4.3, .05))
        rope.shape(GLOW).box((0, -4.2, 0), (.09, .16, .09))
        rope.tween(signal, [('W', .1), ('T', (x, 4.3, .5), (x, .1, .5), .3)])
    return prop(name, root)


def setpieces(limo_at, chandelier_at, blast_at, lifts=(), skylights=(), modkit=False, stunts=None):
    """Times are the beats the pieces belong to. Returns models, (placement, first cue) pairs, events.

    `modkit` builds for the mod kit's invisible obstacles: nothing has to hide a boulder.

    `lifts` are (seconds the enemy appears, side, z of the enemy); `skylights` are (seconds, z).
    """
    cues = {LIMO_SIGNAL: limo_at - .35, CHANDELIER_SIGNAL: chandelier_at - 2.1, BLAST_SIGNAL: blast_at - 1.9}
    models = [_limo(), _chandelier(modkit), _blast()]
    active = [
        (_placement('HotelLimo', 0, 0, limo_at * SPEED + 14), cues[LIMO_SIGNAL]),
        (_placement('HotelFallingChandelier', 0, 0, chandelier_at * SPEED + .5), cues[CHANDELIER_SIGNAL] - 4),
        (_placement('HotelServiceBlast', 0, 0, blast_at * SPEED + .5), cues[BLAST_SIGNAL]),
    ]
    for index, (at, side, z) in enumerate(lifts, 1):
        name, signal = f'HotelLift{index}', f'GunkataHotelLift{index}'
        models.append(_lift(name, signal, side))
        cues[signal] = at - .35
        active.append((_placement(name, side * 6.0, 0, z), cues[signal] - 3))
    for index, (at, z) in enumerate(skylights, 1):
        name, signal = f'HotelSkylight{index}', f'GunkataHotelSkylight{index}'
        models.append(_skylight(name, signal))
        cues[signal] = at - .3
        active.append((_placement(name, 0, 4.45, z), cues[signal] - 3))
    events = [(time, name) for name, time in cues.items()]
    if stunts:
        from .hotel_stunts import stunt_pieces

        more_models, more_active, more_events = stunt_pieces(stunts, modkit)
        models += more_models
        active += more_active
        events += more_events
    return models, active, on_cue(models, events)


# ------------------------------------------------------------------------------------------------ restarts
# A restart part-way through the level leaves the last run's scripts ticking, and a step that comes after a wait inside
# a script lands at the wrong time even on a fresh load (docs/worlds.md, "Set pieces must survive a restart"). So every
# visible change of the hotel's set pieces is its own level event at its own song time: `on_cue` turns a script's
# leading wait into an event of its own (the signal plus the wait in milliseconds, fired that much later), and a short
# pause between two steps of one motion into a hold (a step from a value to the same value). Nothing is put back after
# a wait: the morning's delayed put-backs were long scripts of exactly the kind that breaks.

def turn_between(a, b):
    """Euler degrees (Unity's order, as `euler` takes them) of the turn that takes a node turned `a` to `b`: what a
    child node turns so that, under a parent left at `a`, the two together are turned `b`. A motion split across a
    parent and a child this way blends along the same arc as one node turning from `a` to `b`."""
    ma, mb = euler(*a), euler(*b)
    m = tuple(tuple(sum(ma[k][i] * mb[k][j] for k in range(3)) for j in range(3)) for i in range(3))     # ma^T mb
    return (round(degrees(asin(max(-1.0, min(1.0, -m[1][2])))), 4), round(degrees(atan2(m[0][2], m[2][2])), 4),
            round(degrees(atan2(m[1][0], m[1][1])), 4))


def _numbers(text):
    return tuple(float(value) for value in str(text).split(','))


def _steps(script):
    """[(kind, node, start, end, seconds)] of a ScriptedTween script; a wait is ('W', None, None, None, seconds)."""
    parts, steps, index = script.split(';'), [], 0
    while index < len(parts):
        token = parts[index]
        if not token:
            index += 1
            continue
        if token[0] == 'W':
            try:
                steps.append(('W', None, None, None, float(token[1:])))
                index += 1
                continue
            except ValueError:
                pass
        steps.append((token[0], token[1:], parts[index + 1], parts[index + 2], float(parts[index + 3])))
        index += 4
    return steps


def _tweens(node, found):
    """[(node, ScriptedTween, LevelEventReceiver)] of a prop's JSON tree."""
    components = node.get('components', ())
    for index, component in enumerate(components):
        if component.get('type') == 'ScriptedTween':
            receiver = next((c for c in components[index + 1:] if c.get('type') == 'LevelEventReceiver'), None)
            if receiver is not None:
                found.append((node, component, receiver))
    for child in node.get('children', ()):
        _tweens(child, found)
    return found


def cue_signal(signal, wait):
    """The event that fires `wait` seconds after `signal`, for a step that came after that wait."""
    return f'{signal}At{round(wait * 1000)}'


def on_cue(models, events):
    """Rewrite every tween of `models` (props as JSON) so that no step waits inside its script: a leading wait becomes
    an event of its own (`cue_signal`), fired that long after the node's signal, and a pause later in the script a hold;
    an event none of whose nodes still listens to it is dropped.
    Each node keeps one ScriptedTween and one receiver and moves only itself. `events` are (seconds, signal); returns
    them with the new ones added (each signal fires once)."""
    fired = {}
    for time, signal in events:
        fired.setdefault(signal, []).append(time)
    for signal, times in fired.items():
        if len(times) > 1:
            raise ValueError(f'{signal} fires {len(times)} times; each set piece event fires once')
    added, before, after = {}, set(), set()
    for model in models:
        found = _tweens(model['object'], [])
        carriers = [id(node) for node, _, _ in found]
        if len(carriers) != len(set(carriers)):
            raise ValueError(f'{model["key"]}: a node carries more than one tween')
        for node, component, receiver in found:
            steps = _steps(component['Script'])
            for kind, name, _, _, _ in steps:
                if kind != 'W' and name != node['name']:
                    raise ValueError(f'{model["key"]}: a script on {node["name"]} moves {name}')
            lead = 0.0
            while steps and steps[0][0] == 'W':
                lead += steps.pop(0)[4]
            out, last = [], None
            for step in steps:
                if step[0] == 'W':
                    kind, name, _, end, _ = last
                    step = (kind, name, end, end, step[4])          # a pause inside one motion: hold where it is
                out.append(step)
                last = step
            component['Script'] = ''.join(f'{kind}{name};{start};{end};{seconds:.4g};'
                                          for kind, name, start, end, seconds in out)
            signal = receiver['EventId']
            before.add(signal)
            if lead > 1e-6 and signal in fired:
                later = cue_signal(signal, lead)
                added[later] = round(fired[signal][0] + lead, 4)
                receiver['EventId'] = later
                if component.get('Name', '').startswith(signal):
                    component['Name'] = later + component['Name'][len(signal):]
            after.add(receiver['EventId'])
    # An event every one of whose steps waited now fires nothing itself: it is left out.
    return [*((time, signal) for time, signal in events if signal not in before - after),
            *((time, signal) for signal, time in added.items())]


# tools/check_world.py `replay` reads a replay as a run that starts from the props as the last run left them. The
# headset recording of round 3 did not support that reading (each run fades in looking the same whatever the last run
# did), and the put-back it asks for is a wait inside a script, which the recording showed breaking. So the hotel's
# one-shot set pieces end in their final pose and these findings are allowed (scenes.WORLD_ALLOW['genesis']).
_ONE_SHOT = ('a one-shot set piece that ends in its final pose (open, thrown, fallen, driven off): nothing is put back '
             'after a wait, the kind of step a restart breaks (docs/worlds.md, "Set pieces must survive a restart"); '
             'were a replay to keep it so, it would stand so before its cue, as scenery outside the lane')
REPLAY_ALLOW = (
    ('replay', 'HotelFallingChandelier/*', 'it lands over its own pillar; were a replay to keep it so, it would stand '
     'there before its fall, over the obstacle the player meets there anyway (nothing is put back after a wait: '
     'docs/worlds.md, "Set pieces must survive a restart")'),
    ('replay', 'HotelServiceBlast/*', 'the beam lands over its own duck bar; were a replay to keep it so, it would lie '
     'there before the blast, over the obstacle the player meets there anyway (nothing is put back after a wait)'),
    ('replay', 'HotelDanceRoom/*', 'the club room\'s beams and dancers are chains of one-beat turns, each on its own '
     'event; the chain ends with each beam and dancer in its rest pose, though no single link does'),
    *(('replay', pattern, _ONE_SHOT) for pattern in (
        'HotelBikeJump/*', 'HotelMezzanine/*', 'HotelTrolleyShove/*', 'HotelLimo/*', 'HotelLift*/*',
        'HotelChandelierLeft/*', 'HotelChandelierRight/*', 'HotelVan/*', 'HotelCorridorDoors/*', 'HotelRoomDoor*/*',
        'HotelBreachWall/*', 'HotelSideBlast/*', 'HotelSkylight*/*', 'HotelBarCollapse/*', 'HotelAquarium/*',
        'HotelMirrorball*/*', 'HotelStrafeGlass*/*', 'HotelHeliCrash/*', 'HotelLeftLiftDoor/*', 'HotelRightLiftDoor/*',
        'HotelServiceDoor*/*', 'HotelCartCrash/*', 'HotelGarageCar/*', 'HotelGetawaySedan/*', 'HotelBreachInner*/*',
        'HotelBreachOuter*/*', 'HotelBreachUpper*/*', 'HotelGateLeft/*', 'HotelGateRight/*')),
)
