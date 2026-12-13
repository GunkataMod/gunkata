"""Fates take 12: the props that carry a lean other than a plain pillar, and the turrets' footing.

The game has one lean collider, a 0.75 m post (docs/format.md). Take 11 dressed every one as a pillar standing in the
lane from far off: "Dodge City". Here a lean row whose prop column reads 'rise:<vehicle>' is written as a RISING post
(fates_rework.add_vehicle_moves: underground until its last 0.4 s on the Rocks / Hidden sets) and this module builds
the thing that arrives first and hides it:

  slide   a shutter leaf runs in from the side wall to the lane's centre line (reactor gates, blast door, furnace)
  drop    a load comes down on its cable and lands in the lane (cargo pods, sea pods, barge cargo)
  swing   a weight hanging from a boom swings in from the side and hangs in the lane (cranes, booms)
  rise    a column pushes up out of the floor (ring columns, sea-floor lifts, slag out of the lava)

Take 13: each is in place 1.5 s before contact (5 m ahead: tools/check_obstacle_warning.py asks 1.3 s for the first of
a group, 1.0 s for the rest) and is seen moving for 0.7-1.0 s before that; the four differ in outline and motion, not only
colour (the reviewer could not tell a rising column from a plain post): the slide a wide flat leaf out of a jamb, the
drop a strapped crate lowered from a gantry seen ahead, the swing a ball on a chain swinging down from a boom, the rise a
narrow piston on a wide stepped foot. Take 12: each landed 1.1 s before contact (3.8 m ahead) and kept the collider's 0.75 m width on the lane side; what it adds
reaches outward (to the wall), above 4 m, or below the floor. Every placement is its own model with its own event
(one receiver per firing: docs/worlds.md). Each script restores its rest pose 2 s after contact, behind the player.
"""
from ..modelkit import Node, euler
from .fates_palette import SPEED

ARRIVE = 1.5            # s before contact when the prop is in place (take 12: 1.1)
MOVE = {'slide': .6, 'drop': .9, 'swing': 1.0, 'rise': .7}
REACTOR = ('threshold', 'gates', 'shaft', 'lift', 'rings', 'tiers', 'door')
SEA = ('glass', 'domes', 'hunt', 'terraces')
W = .75                 # the collider


def _paint(p, place):
    if place in REACTOR:
        return p.steel, p.blue, p.black
    if place in SEA:
        return p.gold, p.blue, p.navy
    return p.black, p.ember, p.steel


def _edges(lamp, s, height=4.0, y0=0.0):
    """Lit edges on the lane-side face and the leading edge, so the thing reads as a shape as it moves."""
    face = -W / 2 - .014
    lamp.box((-s * (W / 2 - .03), y0 + height / 2, face), (.06, height - .04, .02))
    lamp.box((0, y0 + height - .03, face), (W, .05, .02))
    lamp.box((0, y0 + .05, face), (W, .05, .02))


def _slide(root, p, place, s, signal, rest_out=1.5):
    """A shutter leaf 1.2 m wide runs out of a jamb housing beside the lane and closes the lane's half to the centre
    line; red chevrons on it point the way out (the other side)."""
    body, lamp, dark = _paint(p, place)
    root.shape(dark).box((s * 1.9, 2.3, 0), (.9, 4.6, 1.1))                # the jamb housing, outside the lane half
    root.shape(lamp).box((s * 1.43, 2.3, -.56), (.04, 4.5, .02))
    leaf = root.child(root.name + 'Leaf', at=(s * rest_out, 0, 0))
    leaf.shape(dark).box((s * .225, 2.0, 0), (1.2, 4.0, W * .9))          # within 0.45 m of the post's outer face
    lamp_ = leaf.shape(p.laser)
    face = -W * .45 - .012
    lamp_.box((-s * .35, 2.0, face), (.06, 3.96, .02))                     # the leading edge
    for y in (.8, 1.6, 2.4, 3.2):                                          # chevrons pointing away from the leaf
        lamp_.box((s * .3, y, face), (.7, .07, .02), rot=None)
    return leaf, [('T', (s * rest_out, 0, 0), (0, 0, 0), MOVE['slide'])]


def _drop(root, p, place, s, signal, rest_up=3.6):
    """A cargo pod lowered on its cable from a gantry across its side of the lane (static, 8 m up, seen from far
    ahead): a narrow foot where the body passes, a wide load above head height. Take 13: it falls 3.6 m in 0.9 s, ending
    1.5 s before contact, so it is seen falling ahead, never from overhead."""
    body, lamp, dark = _paint(p, place)
    root.shape(dark).box((s * 2.6, 8.15, 0), (6.6, .4, .5))                 # the gantry beam
    root.shape(dark).box((s * 5.6, 4.1, 0), (.45, 8.3, .45))                # its mast, well outside the runs in
    root.shape(lamp).box((s * 2.6, 7.93, -.26), (6.4, .05, .02))
    root.shape(dark).tube((s * .35, 4.4, 0), (s * .35, 7.95, 0), .05, sides=5)   # the cable (inside the load when up)
    root.shape(dark).box((s * .35, 7.75, 0), (.5, .35, .5))                 # the winch block
    load = root.child(root.name + 'Load', at=(0, rest_up, 0))
    load.shape(p.gold).box((0, 1.1, 0), (W, 2.2, W))                     # a cargo crate (take 12 round 9: gold, so a
    for y in (.35, 1.1, 1.85):                                            # drop never reads as a dark pillar)
        load.shape(dark).box((0, y, 0), (W + .02, .12, W + .02))
    load.shape(p.gold).box((s * .35, 3.15, 0), (1.45, 1.9, 1.1))            # the load: above 2.2 m and outward
    load.shape(dark).box((s * .35, 3.15, -.56), (1.2, .12, .02))
    _edges(load.shape(lamp), s, height=2.2)
    load.shape(dark).box((-s * .2, 3.15, 0), (.3, 1.9, 1.12))           # the load's dark end facing the lane
    return load, [('T', (0, rest_up, 0), (0, 0, 0), MOVE['drop'])]


def _swing(root, p, place, s, signal, top=7.5):
    """A wrecking weight on a chain swings down from a boom on its side and hangs in the lane: a hooped drum with a
    round top, off the floor (take 13: it swings through 70 degrees in a second, settling 1.5 s before contact, and its
    chain, hoops and round top never read as a post standing in the lane)."""
    body, lamp, dark = _paint(p, place)
    root.shape(dark).box((s * 2.6, top + .15, 0), (5.6, .3, .4))
    root.shape(dark).box((s * 5.3, (top + .3) / 2, 0), (.4, top + .3, .4))
    pivot = root.child(root.name + 'Pivot', at=(0, top, 0), rot=euler(z=s * 70))
    pivot.shape(dark).tube((0, 0, 0), (0, -(top - 2.6), 0), .07, sides=5)                  # the chain
    for y in range(3):
        pivot.shape(dark).box((0, -top + 2.9 + y * 1.3, 0), (.24, .3, .12))                 # its links
    pivot.shape(p.red).tube((s * .075, -top + .15, 0), (s * .075, -top + 2.3, 0), .5, sides=8)       # the drum
    pivot.shape(p.red).dome((s * .075, -top + 2.3, 0), (.5, .35, .5), sides=8, bands=3, sweep=90)     # its round top
    pivot.shape(dark).box((s * .075, -top + 2.75, 0), (.3, .3, .3))                         # its shackle
    lamp_ = pivot.shape(lamp)
    for y in (.5, 1.25, 2.0):
        lamp_.box((s * .075, -top + y, -.5), (.62, .07, .02))                              # lit hoops round it
    return pivot, [('R', (0, 0, s * 70), (0, 0, 0), MOVE['swing'])]


def _rise(root, p, place, s, signal, rest_down=-4.6, plate=False):
    """A piston pushes up out of a hatch in the floor: a narrow ringed ram on a wide stepped foot that reaches out over
    its own side, under a square cap (take 13: an inverted T, never a plain post; it rises in 0.7 s, settled 1.5 s
    before contact)."""
    body, lamp, dark = _paint(p, place)
    root.shape(dark).box((0, -.03, 0), (1.3, .08, 1.3))                  # the hatch rim on the floor
    root.shape(lamp).box((0, .02, -.66), (1.3, .04, .02))
    col = root.child(root.name + 'Column', at=(0, rest_down, 0))
    # The two shielded turns have a raised answer beyond the outgoing
    # post. Keep its entire near face and stepped base, but use a shallow
    # plate above the base so the back corner clears the leaning eye.
    def section(material, y, height, width):
        depth = .18 if plate else width
        col.shape(material).box((0, y, (depth - width) / 2), (width, height, depth))

    section(dark, 1.9, 3.4, W - .06)
    col.shape(body).box((s * .425, .3, 0), (.85, .6, W - .04))           # the wide foot, from the post's middle outward
    col.shape(body).box((s * .3, .75, 0), (.6, .3, W - .06))             # stepped (inside the obstacle's zone: check_lane)
    col.shape(body).box((0, 3.88, 0), (W + .1, .34, W + .1))            # a cap no wider than the post (take 13 round 6:
    #                                                                     a wide cap hid the raised men beyond it)
    for y in (1.0, 2.0, 3.0):
        section(lamp, y, .08, W - .02)
    col.shape(lamp).box((s * .425, .62, -(W - .04) / 2 - .012), (.82, .05, .02))
    return col, [('T', (0, rest_down, 0), (0, 0, 0), MOVE['rise'])]


BUILD = {'slide': _slide, 'drop': _drop, 'swing': _swing, 'rise': _rise}


def add_vehicles(world, design, rows, x_of):
    """One arriving prop per rising lean row. `x_of(row)`: the post's centre x."""
    spans = [(design.song.t(pl.first_bar), design.song.t(pl.last_bar + 1), pl.key) for pl in design.places]
    for k, r in enumerate(sorted(rows, key=lambda r: r['t'])):
        kind = r['prop'].split(':', 1)[1]
        place = next((key for a, b, key in spans if a - .01 <= r['t'] < b), 'exit')
        x = x_of(r)
        s = 1 if x > 0 else -1                       # the post's side; the prop's extra reaches out that way
        name = f'FatesVehicle{k:02d}{kind.title()}'
        signal = f'FatesVehicleGo{k:02d}'
        root = Node(name)
        if kind == 'rise' and round(r['t'], 2) in (137.98, 157.60):
            part, script = _rise(root, world.p, place, s, signal, plate=True)
        else:
            part, script = BUILD[kind](root, world.p, place, s, signal)
        # At two seconds the post is already 5.5 m behind the eye.
        # Keep the opening slides out of the first 16 m cell on a restart.
        # The culling system adds a full cell of pre-roll before wake, so
        # they are still present for over six seconds before either moves.
        wake = .7 if k < 2 else 4.0
        part.tween(signal, script, restore=2.0 + ARRIVE)
        at = r['t'] - ARRIVE - MOVE[kind]
        world.stage(root, signal, at, x, r['t'] * SPEED + .5, wake=wake, until=r['t'] + 6.5)


def turret_pedestals(world, turrets):
    """A plinth under every turret, down to below the floor (some stand where the floor drops away)."""
    for tur in turrets:
        name = world.model(f'FatesTurretPlinth{round(tur["y"] * 10):02d}', _plinth, tur['y'])
        world.put(name, tur['x'], tur['t'] * SPEED + tur['ahead'])


def _plinth(node, p, height):
    node.shape(p.steel).box((0, (height - 6.0) / 2, 0), (.9, height + 6.0, .9))
    node.shape(p.blue).box((0, height - .04, -.46), (.9, .05, .02))
