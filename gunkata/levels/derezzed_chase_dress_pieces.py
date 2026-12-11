"""Position-and-time builders for the chase's timed scenery.

Positions are world-space (x, y, z) in metres. Times are seconds on the
corrected chart grid. The sequence pass can hand each builder its stand-in's
position and cue. Builders return model, placement and event triples.
"""
import re
from math import pi

from .. import grid_arrivals as arrivals, grid_chase as grid, grid_craft as craft
from .. import grid_finale, grid_life, grid_portal, grid_recognizer, grid_setpieces
from ..grid_places import _place
from ..modelkit import Node, euler, prop
from .derezzed_chase_dress_places import paint_structure
from . import derezzed_chase_portal as chase_portal

TINY, ONE = grid_portal.TINY, grid_portal.ONE


def _piece(model, position, events=(), scale=ONE, yaw=0):
    x, y, z = position
    return model, _place(model['key'], x, z, y, yaw, scale), tuple(events)


# These inherited builders serialize their tweens directly. Keep the original
# motions, but shorten selected passes and give one-shot parts an off-camera
# reset cue on a parent node that can address the moving part.
_STEP = re.compile(r'([TRS])([^;]+);([^;]+);([^;]+);([0-9.e+-]+);')


def _nodes(node):
    yield node
    for child in node.get('children', ()):
        yield from _nodes(child)


def _shorten(node, limit):
    for part in node.get('components', ()):
        if part['type'] != 'ScriptedTween':
            continue
        script = part['Script']
        length = sum(float(step[5]) for step in _STEP.finditer(script))
        if length > limit:
            part['Script'] = _STEP.sub(
                lambda m: m[0][:m.start(5) - m.start()] + f'{max(.01, float(m[5]) * limit / length):.4g};',
                script)
    for child in node.get('children', ()):
        _shorten(child, limit)


def _reset(piece):
    """Restore reused one-shot motions on their own receiver. Each node
    keeps one tween, including the short return to its authored transform.
    """
    model, member, cues = piece
    for node in _nodes(model['object']):
        parts = {part['type']: part for part in node['components']}
        if 'ScriptedTween' not in parts:
            continue
        tween = parts['ScriptedTween']
        rest = parts['Transform']['values'].split(',')
        start_values, end_values, length = {}, {}, 0
        for op, name, start, end, seconds in _STEP.findall(tween['Script']):
            start_values.setdefault(op, start)
            end_values[op] = end
            length += float(seconds)
        start_values['T'] = ','.join(rest[:3])
        start_values['S'] = ','.join(rest[7:])
        if all(float(v) == 0 for v in rest[3:6]):
            start_values['R'] = '0,0,0'
        finish = ''
        for op, end in end_values.items():
            home = start_values[op]
            if tuple(map(float, home.split(','))) != tuple(map(float, end.split(','))):
                finish += f'{op}{node["name"]};{end};{home};0.04;'
        if finish:
            pause = max(.01, min(.85, 2.24 - length))
            tween['Script'] += f'W{pause:.4g};' + finish
    return model, member, cues


def _relocate(result, position):
    """Use an existing single-prop builder with the authored world placement."""
    (model,), _, events = result
    return _piece(model, position, events)


def _animated(root, position, events, scale=ONE):
    return _piece(prop(root.name, root), position, events, scale=scale)


def _flight(name, position, seconds, build, approach, depart, length=1.6, yaw=0):
    """An off-camera rest pose, then a visible crossing and a clean exit."""
    root = Node(name)
    signal = 'Gunkata' + name
    away = (65, 40, approach[2])
    flight = root.child(name + 'Flight', at=away, rot=euler(y=yaw))
    build(flight)
    flight.tween(signal, [('T', away, approach, .01), ('T', approach, depart, length),
                          ('T', depart, away, .01)])
    return _animated(root, position, ((seconds, signal),))


def start_arch(position, seconds, p):
    return _piece(paint_structure(grid._start_arch(), p), position, scale=(.16, .32, .16))


def launch_stalls(position, seconds, p):
    x, y, z = position
    side = -1 if x < 0 else 1
    return _piece(paint_structure(grid._stall(), p), (x + side * 3.2, y, z), yaw=pi if side < 0 else 0,
                  scale=(.38, .56, .20))


def drones(position, seconds, p, name='ChaseDrones', side=1):
    def model(node):
        body, light = node.shape(p.plate), node.shape(p.line)
        for x, z in ((0, 0), (-1.6, 1.4), (1.6, 1.4), (-3.2, 2.8), (3.2, 2.8)):
            craft._drone(body, light, (x, .13 * abs(x), z))
    return _flight(name, position, seconds, model, (side * 5, 0, -3), (-side * 6.5, 1, 6), .75 if name == 'ChaseDrones' else 1.5)


def gunship(position, seconds, p, name='ChaseGunship', side=1):
    def model(node):
        craft._gunship(node.child(name + 'Bank', rot=euler(z=side * 16)), p)
    return _flight(name, position, seconds, model, (side * 2, 1, -5), (-side * 3, .4, 13), 2)


def barge(position, seconds, p, name='ChaseFreight', side=1):
    return _flight(name, position, seconds, lambda node: craft._barge(node, p),
                   (0, 0, -4), (side * 2, .6, 9), 2.2, yaw=180)


def sentinel(position, seconds, p, name='ChaseSentinel'):
    model, events = craft._sentinel(name, 'Gunkata' + name, 1 if position[0] > 0 else -1, p, cue=seconds)
    return _reset(_piece(model, position, events, scale=(.78, .78, .78)))


def district_switch(position, seconds, p, outage=False):
    name = 'ChaseRelayDisconnect' if outage else 'ChaseLaunchLocks'
    model, events = grid._district_switch(name, 'Gunkata' + name, seconds, outage=outage)
    return _reset(_piece(model, position, events, scale=(1.66, .76, .88)))


def ribbon(position, seconds, p):
    # The old cutter carried a duck bar. Keep the sweep overhead and use the
    # sequence's open rib for the actual lean.
    return _flight('ChaseRibbonCutter', position, seconds, lambda node: _skimmer(node, p),
                   (-8, 0, 0), (9, .4, 1.2), 1.25, yaw=-90)


def _skimmer(node, p):
    craft._gunship(node, p)
    trail = node.shape(p.hot)
    trail.box((0, -.24, 5.8), (.09, .54, 9), taper=(.8, .5))
    node.shape(p.line).box((0, -.53, 5.8), (.06, .05, 9))


def derez_wall(position, seconds, p):
    name, signal = 'ChaseDerezWall', 'GunkataChaseDerezWall'
    model, events = craft._derez_wall(name, signal, p, cue=seconds)

    def shorten_fall(node):
        for part in node.get('components', ()):
            if part['type'] == 'ScriptedTween' and part['Script'].startswith('T'):
                part['Script'] = part['Script'].replace(',-2.4,', ',-.55,')
                part['Script'] += grid._tween('S', node['name'], ONE, TINY, .05)
        for child in node.get('children', ()):
            shorten_fall(child)

    # The solid tiles hang above the rider sightlines and clear on the kick.
    for node in _nodes(model['object']):
        if node['name'].startswith(name + 'Fall'):
            shorten_fall(node)
    return _reset(_piece(model, position, events, scale=(1.16, .64, 1)))


def service_gate(position, seconds, p, name='ChaseServiceGate', lift=0):
    signal = 'Gunkata' + name
    model = paint_structure(grid._cycle_gate(name, signal), p)
    for node in model['object']['children']:
        if node['name'].endswith('Shutter'):
            tween = next(part for part in node['components'] if part['type'] == 'ScriptedTween')
            side = -1 if node['name'].startswith('Port') else 1
            node['components'][0]['values'] = '0,3,0,0,0,0,1,1,0.30,1'
            tween['Script'] = grid._tween('T', node['name'], (0, 3, 0), (side * 2.26, 3.3, 0), .32)
            tween['Script'] += grid._tween('T', node['name'], (side * 2.26, 3.3, 0), (0, 3, 0), .01)
    x, y, z = position
    return _piece(model, (x, y + lift, z), ((seconds, signal),), scale=(.48, .95, .31))


def cycles(position, seconds, p, name='ChaseCycleOvertake'):
    pieces = []
    for side, label in ((-1, 'Port'), (1, 'Starboard')):
        key = name + label
        signal = 'Gunkata' + key
        # Give the trail room outside the rider columns all the way through
        # the overtake. Its first visible metre is already ahead of the eye.
        model = grid_setpieces._cycle(key, signal, side * 1.25, side > 0, p.modkit)
        _shorten(model['object'], 2.35)
        pieces.append(_piece(model, (position[0] + side * 9.8, 0.0, position[2]),       # wheels on the lane, not at the accent's y 3.25
                             ((seconds, signal),), scale=(1, .85, .40)))
    return pieces


def searchlight(position, seconds, p):
    model, _, events = grid_life.searchlights([(seconds + 9, -1 if position[0] < 0 else 1)], p)
    lamp = model[0]
    beam = next(child for child in _nodes(lamp['object']) if child['name'].endswith('Beam'))
    for part in beam['components']:
        if part['type'] == 'ScriptedTween':
            part['Script'] = ';'.join(part['Script'].split(';')[:8]) + ';'
    _shorten(lamp['object'], 2.25)
    return _piece(lamp, position, events)


def causeway(position, seconds, p):
    deck = _piece(grid_life._causeway(p), position, scale=(.72, .35, .64))
    key = 'ChaseCrossTraffic'
    model = grid_life._traffic(key, 'Gunkata' + key, p, 1, True)
    _shorten(model['object'], 2.25)
    traffic = _piece(model, position, ((seconds, 'Gunkata' + key),
                                       (seconds + .32, 'Gunkata' + key + 'Far')),
                     scale=(.57, .35, .64))
    return deck, _reset(traffic)


def darts(position, seconds, p, name='ChaseDartFlight'):
    def model(node):
        for wing in (0, -1, 1):
            grid_life._dart(node.shape(p.plate), node.shape(p.hot), (-abs(wing) * 2, 0, wing * 2.3), 1)
    return _flight(name, position, seconds, model, (-6.5, 1, -1), (7.5, -.15, 4), 1.65)


def piston_gate(position, seconds, p):
    root = Node('ChasePistonGate')
    signal = 'GunkataChasePistonGate'
    hull, light, red = root.shape(p.ally), root.shape(p.glow), root.shape(p.line)
    hull.box((0, 6.55, 0), (18.0, .75, 1.4), taper=(.92, .85))
    light.box((0, 6.29, -.74), (17.5, .09, .08))
    red.box((0, 6.66, -.69), (16.9, .11, .10))
    for side in (-1, 1):
        x = side * 9.1
        hull.box((x, 3.45, 0), (1.2, 6.9, 1.7))
        hull.box((x, 4.7, -.91), (.84, 2.3, .18))
        light.box((x, 3.9, -1.01), (.13, 3.2, .07))
        red.box((x + side * .29, 3.9, -1.01), (.13, 2.8, .07))
        start, end = (side * 4.55, 4.85, 0), (side * 8, 4.85, 0)
        leaf = root.child(f'ChasePistonLeaf{side:+d}', at=start)
        leaf.shape(p.ally).box((0, 0, 0), (6.5, 1.3, .52), taper=(.75, .9))
        for notch in range(3):
            leaf.shape(p.glow).box((side * (.25 + notch * .83), .03, -.3), (.6, .14, .08))
        leaf.tween(signal, [('T', start, end, .65)])
    return _animated(root, position, ((seconds, signal),), scale=(.49, 1, .58))


def interdictor(position, seconds, p, side, name):
    signal = 'Gunkata' + name
    model, _ = grid._interdictor(name, signal, side, 2.7, p.modkit, aside=side * 3.5)
    if p.modkit:
        craft.recolour([model], (name,))
    # Settle the ships in view, beyond the shot lanes. The lean stays on the rib below.
    approach = (side * 16, 4, 2)
    dock = (side * 3.5, 0, 7)
    bank = (0, side * 22, -side * 12)
    for node in _nodes(model['object']):
        part = node['name']
        if part in ('Leave', 'LeaveRoll'):
            node['components'] = node['components'][:1]
        if part not in ('Ship', 'Roll'):
            continue
        node['name'] = name + part
        if part == 'Ship':
            node['components'][0]['values'] = Node(node['name'], at=approach).transform_values()
            motion = grid._tween('T', node['name'], approach, dock, .8)
            motion += 'W0.8;' + grid._tween('T', node['name'], dock, approach, .55)
        else:
            node['components'][0]['values'] = Node(node['name'], rot=euler(*bank)).transform_values()
            motion = grid._tween('R', node['name'], bank, (0, 0, 0), .8)
            motion += 'W0.8;' + grid._tween('R', node['name'], (0, 0, 0), bank, .55)
        node['components'][1]['Script'] = motion
    return _piece(model, position, ((seconds, signal),), scale=(.77, .78, .82))


def pod(position, seconds, p):
    model, after = arrivals._pod('ChaseLightPod', 'GunkataChaseLightPod', p, 2.9, (.12, .10), .63)
    events = [(seconds, 'GunkataChaseLightPod'), *((seconds + dt, cue) for dt, cue in after)]
    return _reset(_piece(model, position, events))


def rez_beam(position, seconds, p, name):
    root = Node(name)
    beam = root.child(name + 'Column', scale=TINY[0])
    beam.shape(p.line).lathe((0, .08, 0), (0, 9.5, 0), ((0, .22), (1, .11)), sides=6)
    beam.shape(p.hot).lathe((0, .015, 0), (0, .065, 0), ((0, .53), (1, .48)), sides=8)
    signal = 'Gunkata' + name
    beam.tween(signal, [('S', TINY, ONE, .08), ('S', ONE, (.06, 1, .06), .18),
                        ('S', (.06, 1, .06), TINY, .12)])
    return _animated(root, position, ((seconds, signal),))


def lift_deck(position, seconds, p):
    piece = _relocate(arrivals.lift_deck(seconds + 1.5, position[2], p, name='ChaseLiftDeck'), position)
    model, _, cues = _reset(piece)
    return _piece(model, position, cues, scale=(.30, .47, .84))


def carrier(position, seconds, p, break_at):
    model = grid._carrier()
    if p.modkit:
        craft.recolour([model])
    zero = (0, 0, 0)
    approach = {
        'Carrier': ('T', (-8, 1.1, -2)),
        'CarrierBank': ('R', (4, -18, -10)),
    }
    for node in _nodes(model['object']):
        movement = approach.get(node['name'])
        if movement:
            op, from_pose = movement
            for target in node['components']:
                if target['type'] == 'ScriptedTween':
                    target['Script'] = grid._tween(op, node['name'], from_pose, zero, 2.15)
    _shorten(model['object'], 2.23)
    piece = _reset(_piece(model, position, ((seconds, grid.CARRIER_ENTRY), (break_at, grid.CARRIER_BREAK)),
                          scale=(.73, .73, .56)))
    # The approach ends in station. Only the pieces that break away reset here.
    for node in _nodes(model['object']):
        if node['name'] in approach:
            tween = next(part for part in node['components'] if part['type'] == 'ScriptedTween')
            tween['Script'] = tween['Script'].split('W')[0]
    return piece


def bolt(position, seconds, p, gun, name):
    x, _, z = position
    model, member, cues = _relocate(arrivals.bolts([(seconds, (x, z), gun)], p), position)
    old = model['key']
    for node in _nodes(model['object']):
        node['name'] = node['name'].replace(old, name)
        for part in node['components']:
            for key in ('Name', 'Script', 'EventId'):
                if key in part:
                    part[key] = part[key].replace(old, name)
    model['key'] = member['name'] = name
    return model, member, tuple((at, cue.replace(old, name)) for at, cue in cues)


def fins(position, seconds, p, side):
    name = 'ChaseFinaleFin'
    signal = 'Gunkata' + name
    model, after = grid_finale._hazard(name, signal, side, .6)
    piece = _piece(model, position, [(seconds, signal), *((seconds + dt, cue) for dt, cue in after)])
    return _reset(piece)


def walker(position, seconds, p, break_at):
    name = 'ChaseBridgeWalker'
    signal = 'Gunkata' + name
    root = Node(name)
    land = root.child(name + 'Land')
    disappear = land.child(name + 'Break')
    disappear.add(grid_recognizer.recognizer(p, name + 'Hull'))
    land.tween(signal, [('T', (0, 6.5, 4), (0, 0, 0), .85)])
    disappear.tween(signal + 'Break', [('S', ONE, TINY, .05)])
    original = _reset(_animated(root, position, ((seconds, signal), (break_at, signal + 'Break')),
                                scale=(1.38, 1, 1)))
    # The Chase breaks up closer to the eye than the original bridge.
    fragments = _relocate(chase_portal.shatter({'strike': break_at - grid_portal.SHATTER_DELAY},
                                             p, position[2], block_scale=.26), position)
    return original, fragments


def walker_reform(position, seconds, p):
    root = Node('ChaseWalkerReform')
    hull = root.child('ChaseReturningHull', scale=TINY[0])
    hull.add(grid_recognizer.recognizer(p, 'ChaseReformedRecognizer'))
    signal = 'GunkataChaseWalkerReform'
    hull.tween(signal, [('S', TINY, ONE, .16), ('S', ONE, TINY, .10)])
    return _animated(root, position, ((seconds, signal),), scale=(1.38, 1, 1))


def falling_panel(position, seconds, p):
    model = grid._falling_panel()
    if p.modkit:
        craft.recolour([model])
    for node in _nodes(model['object']):
        for part in node.get('components', ()):
            if part.get('EventId') == grid.CARRIER_BREAK:
                part['EventId'] = 'GunkataChaseFallingPanel'
    x, y, z = position
    return _reset(_piece(model, (x - 5.5, y, z + 6.5), ((seconds, 'GunkataChaseFallingPanel'),),
                         scale=(.52, .52, .52)))


def core_blast(position, seconds, p):
    return _relocate(arrivals.core_blast(seconds, position, p), position)


def portal_dais(position, p):
    models, _, _ = grid_portal.portal({'streams': (), 'flare': 0, 'white': 0}, p)
    model = models[0]
    root, = model['object']['children']
    # The dais and column rise together. The streams and flare have their own placements.
    for node in _nodes(root):
        node['components'] = [part for part in node['components']
                              if part['type'] not in ('ScriptedTween', 'LevelEventReceiver')]
    x, y, z = position
    return _piece(model, (x, y - 3.7, z), scale=(.73, .7, .73))


def portal_streams(position, seconds, p):
    beats = [seconds + .25 * index for index in range(4)]
    models, _, events = grid_portal.portal({'streams': beats, 'flare': 0, 'white': 0}, p)
    model = models[0]
    root, = model['object']['children']
    root['children'] = [node for node in root['children'] if node['name'].startswith('GridPortalStream')]
    x, y, z = position
    return _piece(model, (x, y - 3.6, z), events[2:], scale=(.78, .62, .78))


def portal_flare(position, seconds, p):
    root = Node('ChasePortalFlare')
    glow = root.child('ChasePortalFlareRing', scale=TINY)
    grid_portal._ring(glow.shape(p.glow), 3.2, .35, .23, .8, count=16)
    signal = 'GunkataChasePortalFlare'
    glow.tween(signal, [('S', TINY, ONE, .11), ('S', ONE, (1.55, 1.15, 1.55), .20),
                        ('S', (1.55, 1.15, 1.55), TINY, .10)])
    x, y, z = position
    return _animated(root, (x, y - 2.65, z), ((seconds, signal),))


def white_lining(position, seconds, p, hit):
    x, y, z = position
    piece = _relocate(grid_portal.lining({'white': seconds, 'hit': hit}, p), (x, y, z - 2.6))
    model, _, _ = piece
    for node in _nodes(model['object']):
        if node['name'].endswith(('Close', 'Drain')):
            tween = next(part for part in node['components'] if part['type'] == 'ScriptedTween')
            if node['name'].endswith('Close'):
                tween['Script'] += f'W{hit - seconds:.3g};' + grid._tween('S', node['name'], ONE, TINY, .01)
            else:
                tween['Script'] += 'W0.025;' + grid._tween('S', node['name'], TINY, ONE, .01)
    return piece


def rail_pair(position, p, *, rib=False):
    root = Node('ChaseRibSignals' if rib else 'ChaseHangingRails')
    for side in (-1, 1):
        x, y = (side * 1.25, 3.85) if rib else (side * 4.8, 0)
        frame = root.shape(p.ally)
        height, depth = (.85, .16) if rib else (1.32, 2.65)
        for edge in (-1, 1):
            frame.box((x, y, edge * depth / 2), (.15, height, .09))
            root.shape(p.glow).box((x, y + edge * height / 2, 0), (.16, .08, depth))
    return [_animated(root, position, ())]


def deck_edge(position, p):
    root = Node('ChaseInterdictorDeck')
    root.shape(p.hull).box((0, 0, 0), (1.56, .28, 1.44), taper=(.77, .9))
    root.shape(p.line).box((0, .05, -.65), (1.12, .12, .06))
    root.shape(p.hot).box((0, .17, -.41), (.48, .08, .16))
    return _animated(root, position, ())


def carrier_fragments(position, seconds, p):
    root = Node('ChaseCarrierFragments')
    signal = 'GunkataChaseCarrierFragments'
    for index, (x, y, z) in enumerate(((-3, 1.4, 0), (2, 1.1, .8), (-1, 3, .4), (4, 2, -.7))):
        flying = root.child(f'ChaseCarrierFragment{index}', scale=TINY)
        flying.shape(p.hull).box((0, 0, 0), (.85, .4, 1.4), taper=(.65, .8))
        flying.shape(p.hot).box((0, .23, 0), (.62, .07, 1.1))
        flying.tween(signal, [('S', TINY, ONE, .01), ('T', (0, 0, 0), (x, y, z), .46),
                              ('S', ONE, TINY, .05), ('T', (x, y, z), (0, 0, 0), .01)])
    return _animated(root, position, ((seconds, signal),))
