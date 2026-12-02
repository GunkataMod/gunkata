"""The harbour front under the fort for the level `pirates`: built where the chart puts its enemies.

On the left the warehouses of the waterfront stand on the street line, stone below and timber above, with a hoist
beam over each loading door and a great door at the ground; the church's arcaded porch with its terrace below the
belfry; then the fort's curtain wall comes down to the lane with its sally port, and the fort's gate passage leads
on under the rock to the cave. On the right the quay stays open to the bay (the black ship must be seen): timber
stagings on posts over the quay's edge, a footbridge across to the warehouses, the cargo gantry over the road
that the guards charge out from under, the crane's staging. Every deck here is recorded with World.seat.
"""
from ..modelkit import Node
from . import pirates_town as T
from .pirates_town import FRONT, _box

QUAY = 6.6


def ladder(node, p):
    """A timber ladder up the quay's edge from the water (face on +x: against a wall at x 0, on its +x side)."""
    wood = node.shape(p.wood)
    for z in (-.3, .3):
        wood.box((.15, -.5, z), (.08, 3.4, .08))
    for k in range(7):
        wood.box((.15, -1.9 + k * .45, 0), (.06, .06, .6))


def hut(node, p):
    """A harbour watchman's hut on a staging (face on +x): boards, a door, a lit window, a pent roof."""
    wood, black, flame, red = node.shape(p.wood), node.shape(p.black), node.shape(p.flame), node.shape(p.red)
    wood.box((-1.0, 1.15, 0), (2.0, 2.3, 2.6))
    black.box((.02, .95, -.5), (.05, 1.9, .8))
    flame.box((.02, 1.4, .7), (.05, .6, .6))
    red.box((-.9, 2.45, 0), (2.6, .15, 3.0), rot=None)


def staging(world, kit, s, items, crate, lamp, outer=QUAY + 1.0):
    """Timber stagings on the right of the quay: a deck at 4 m from out over the lane's edge to beyond the quay's
    edge, on posts at the back (nothing near the lane), a stair down at its far end, cargo on it."""
    p = world.p
    for za, zb, edge in T.spans_for(kit, s, items, at=outer, least=edge_cap(outer)):
        zb = max(zb, za + 3.2)
        root = Node(kit.name('Staging'))
        zc = (za + zb) / 2
        a, b = za - zc, zb - zc
        wood, bone = root.shape(p.wood), root.shape(p.bone)
        T.deck(world, kit, s, [(za, zb, edge)], at=outer)                          # its deck, clear of sight lines
        for x in (4.6, outer - .3):                                                     # posts, and beams across them
            for zz in (a + .2, b - .2):
                box = (min(s * (x - .15), s * (x + .15)), max(s * (x - .15), s * (x + .15)), 0, 3.8, zc + zz - .15, zc + zz + .15)
                if x > 6 or kit.ok(box):
                    _box(wood, s, x - .13, x + .13, -2.0, 3.82, zz - .13, zz + .13)
            _box(wood, s, x - .1, x + .1, 3.55, 3.82, a, b)
        for zz in (a + .2, b - .2):                                                     # braces out to the deck's edge
            box = (min(s * (edge + .3), s * 4.6), max(s * (edge + .3), s * 4.6), 2.7, 3.6, zc + zz - .1, zc + zz + .1)
            if kit.ok(box):
                wood.tube((s * 4.6, 2.75, zz), (s * (edge + .3), 3.55, zz), .08, sides=4)
        # A stair down along the quay's edge at the far end, outboard of everybody.
        stair_z = b + 2.3
        box = (min(s * 5.2, s * 6.4), max(s * 5.2, s * 6.4), 0, 4.0, zc + b, zc + b + 4.6)
        if kit.ok(box, lane=False):
            for k in range(10):
                y = 4.0 * (10 - k) / 10
                _box(wood, s, 5.2, 6.4, y - .12, y, b + k * .45, b + (k + 1) * .45)
            _box(wood, s, 6.3, 6.4, 0, 4.9, b, b + 4.5)
        world.models[root.name] = root
        world.put(root.name, 0.0, zc)
        # No hut on it: the black ship out in the bay must be seen over the stagings and between their posts.
        for x, y, z in items:
            if za <= z <= zb and abs(x) < 4.6:
                T.cover(world, kit, x, y, z, crate)


def edge_cap(outer):
    return outer - 1.4


def harbour(world, kit, z0, z1, keep, crane_z, mouth):
    """The harbour front from z0 (the end of the arcades) to the cave's mouth."""
    from .pirates_port import _quay, _cave_mouth
    p = world.p
    quay = world.model('PiratesQuay', _quay)
    z = z0 - 16.0
    while z < z1:
        world.put(quay, 0, z + 8.0)
        z += 16.0
    crate = [world.model(f'PiratesCrates{v}', T.crates, v) for v in range(2)]
    cask = world.model('PiratesCasks', T.barrels)
    scr = world.model('PiratesScreen', T.screen)
    lamp = world.model('PiratesWallLantern', T.wall_lantern)

    # Over the lane, first: the footbridges for raised enemies over the lane, the gantry the guards charge out from
    # under, and the fort's gate passage on to the cave.
    guards = sorted(zs for _, x0, zs, _, _, kind in kit.runs_in(z0, mouth) if kind == 'Shield')
    centre = sorted(kit.central_in(z0, mouth), key=lambda r: r[2])
    fort0 = None
    for x, y, z in centre:
        if any(g >= z - 4 for g in guards) and z > mouth - 25:
            fort0 = z - .9
    if fort0 is None:
        fort0 = min([g - 1.5 for g in guards if g > mouth - 20] or [mouth - 10])
    gantry = [g for g in guards if g < fort0 - 3]
    built = []
    if gantry:
        a, b = gantry[0] - 1.5, gantry[-1] + .8
        a = min(a, min([z - .9 for x, y, z in kit.raised_in(a - 3, a + .5) if abs(x) < 4.2] or [a]))
        T.bridge(world, kit, a, b, style='timber', walls=False, parapet=False, arch=3.6)
        built.append((a, b))
        _gantry_tackle(world, kit, a, b)
    for x, y, z in centre:
        if z < fort0 - 1 and not any(a <= z <= b for a, b in built):
            a, b = z - .9, z + 1.8
            T.bridge(world, kit, a, b, style='timber', walls=False, parapet=True, arch=3.6)
            built.append((a, b))
    T.bridge(world, kit, fort0, mouth - .2, style='stone', walls=True, parapet=False, arch=3.5)
    _fort_face(world, kit, fort0, mouth)

    # The left: warehouses on the street line, the church's porch in `keep`, the fort's wall from the crane on.
    fort_left = max(z0 + 20, crane_z + 2.0)
    z, k = z0, 0
    church = keep[0] if keep else None
    while z < fort0 - 1:
        if church and z >= church[0] - 1 and z < church[1]:
            T._arcade_side(world, kit, -1, church[0], church[1], crate, scr, lamp, at=7.2, style='house', high=6.8, terrace=True)
            z = church[1]
            continue
        stop = fort0 if z >= fort_left else min(fort_left, church[0] if church and z < church[0] else fort_left)
        width = min((9.0, 7.5, 10.0)[k % 3], stop - z)
        if stop - (z + width) < 3.0:
            width = stop - z
        width = T._fit(kit, -1, z, width, stop)
        if width < .5:
            z = stop
            continue
        style = 'fort' if z >= fort_left - .5 else 'warehouse'
        T._street_front(world, kit, -1, z, z + width, k, crate, cask, scr, lamp, style=style,
                        high=11.0 if style == 'fort' else (8.6, 9.2, 8.2)[k % 3])
        z += width
        k += 1
    # The right: the quay open to the bay; stagings carry whoever stands there.
    items = [r for r in kit.raised_in(z0, fort0, 1) if not T.covered(world, *r)]
    staging(world, kit, 1, items, crate[0], lamp)
    for appears, x, z, kind in kit.pops_in(z0, mouth, 1):
        world.put(world.model('PiratesLadder', ladder), QUAY + .05, z + .8, 0, 180)
        T.cover(world, kit, x, 0.0, z, crate[int(z) % 2])
    for appears, x0, zs, x1, ze, kind in kit.runs_in(z0, mouth):
        if kind != 'Shield' and abs(x0) > 1.5 and not any(a <= zs <= b for a, b in built + [(fort0, mouth)]):
            T.cover(world, kit, x0, 0.0, zs, cask)
    # Bollards and cargo along the quay's edge, where nobody stands and nothing is hidden.
    z = z0 + 2.0
    while z < fort0 - 2:
        box = (5.0, 6.4, 0, 1.5, z - .7, z + .7)
        if kit.ok(box) and not any(world.seated(5.5, 4.0, zz) for zz in (z - 1, z + 1)):
            world.put(crate[int(z) % 2] if int(z / 7) % 2 else cask, 5.7, z, 0, 180)
        z += 7.0
    world.put(world.model('PiratesCaveMouth', _cave_mouth), 0, mouth)
    return fort0


def _gantry_tackle(world, kit, a, b):
    """Over the gantry: a hoist beam across the road on its own frame, a cargo net hanging from it."""
    p = world.p
    root = Node(kit.name('Gantry'))
    zc = (a + b) / 2
    wood, bone = root.shape(p.wood), root.shape(p.bone)
    m = (b - a) / 2 - 1.0
    for s in (-1, 1):
        wood.box((s * 4.2, 6.0, m), (.3, 4.0, .3))
    wood.box((0, 8.0, m), (9.0, .35, .35))
    bone.tube((1.5, 7.8, m), (1.5, 6.0, m), .03, sides=3)
    bone.dome((1.5, 5.4, m), (.8, .9, .8), sides=6, bands=2, sweep=180)
    world.models[root.name] = root
    world.put(root.name, 0.0, zc)


def _fort_face(world, kit, z0, mouth):
    """The fort's outer face across the lane over its gate passage: the wall going up to its battlements, a cordon,
    merlons, the gate's lanterns; and the rock it stands on running on to the cave."""
    p = world.p
    root = Node(kit.name('FortFace'))
    stone, flame, iron, rock = root.shape(p.stone), root.shape(p.flame), root.shape(p.iron), root.shape(p.rock)
    stone.box((0, 8.2, 3.0), (24.0, 8.4, 2.0))                                       # the wall above the gate's walk
    stone.box((0, 6.4, 1.9), (24.0, .3, .3))
    for k in range(-5, 6):
        stone.box((k * 2.2, 13.0, 2.6), (1.1, 1.2, 1.2))
    for s in (-1, 1):
        iron.tube((s * 3.2, 3.0, -.05), (s * 3.2, 3.9, -.6), .03, sides=3)
        flame.box((s * 3.2, 3.75, -.6), (.22, .3, .22))
    rock.box((0, 13.5, (mouth - z0) / 2), (26.0, 7.0, mouth - z0), taper=(.9, 1))       # the rock over the passage
    world.models[root.name] = root
    world.put(root.name, 0.0, z0)
