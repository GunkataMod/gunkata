"""The ship's deck as architecture: what the crews stand on and come out of (called from pirates_deck.places).

A ship of the line's waist, heroic in its heights (everything a figure stands on is at 4.0 m):
- the gangways (gangboards) along both sides, x 5.1 to 7.25, on stanchions stepped on the bulwark's cap rail, the
  rolled hammocks stowed in their netting along the outboard edge; broken off with splintered ends where the beast
  needs the room, where a mast stands through them, and where the falling mainmast smashes through;
- the skids: heavy beams across the waist from gangway to gangway, planked over where a crew stands on them, spare
  spars stowed on the rest; one across the whole waist where somebody stands at the middle;
- the breaks: a deck across the ship with a screen bulkhead under its after edge, a great double door standing
  open over the lane and cabin doors either side: the guards charge out of it; ladders up its face;
- deck furniture beside the lane where somebody comes up from below: companion hoods with their doors open, the
  chain pumps, casks of shot.

Every position comes from the chart (world.chart): the breaks are built round the guards' starts, the skids under the
raised crews the gangways do not carry, the hoods where runners start. Each raised floor is World.seat-ed.
"""
from math import cos, pi, sin

from . import pirates_places as L
from .pirates_palette import SPEED

TOP = 4.0                       # every floor a figure stands on
INNER, OUTER = 5.1, 7.25        # the gangways, across
UNIT = 2.0                      # gangway units, along
DOOR = 2.4                      # the breaks' great door: half its width
DOOR_HIGH = 3.55


# ---------------------------------------------------------------- models
def _gangway(node, p, side, posts=True):
    """Two metres of gangway on one side: plank deck, its carline, the hammock netting along the outboard edge on
    iron cranes, and (with `posts`) a stanchion stepped on the bulwark with a knee to the deck."""
    wood, black, bone, iron = (node.shape(m) for m in (p.wood, p.black, p.bone, p.iron))
    mid = side * (INNER + OUTER) / 2
    wood.box((mid, TOP - .09, 0), (OUTER - INNER, .18, UNIT))
    for k in range(1, 5):
        black.box((side * (INNER + k * .43), TOP + .002, 0), (.025, .01, UNIT))       # seams between the planks
    wood.box((side * (INNER + .15), TOP - .3, 0), (.3, .26, UNIT))                    # the carline under the inner edge
    bone.box((side * (OUTER - .17), TOP + .6, 0), (.34, 1.1, UNIT))                   # hammocks rolled in the netting
    bone.dome((side * (OUTER - .17), TOP + 1.15, 0), (.17, .12, UNIT / 2), sides=5, bands=2, sweep=180, rot=None)
    for y in (TOP + .3, TOP + .65, TOP + 1.0):
        black.box((side * (OUTER - .35), y, 0), (.02, .03, UNIT))                     # the netting's lines
    for z in (-UNIT / 2 + .1, UNIT / 2 - .1):
        iron.tube((side * (OUTER - .36), TOP - .05, z), (side * (OUTER - .36), TOP + 1.3, z), .03, sides=4)   # cranes
    if posts:
        wood.box((side * 6.55, (1.52 + TOP - .18) / 2, 0), (.22, TOP - .18 - 1.52, .22))   # stanchion on the cap rail
        wood.tube((side * 6.45, 2.85, 0), (side * 5.45, TOP - .2, 0), .07, sides=4)          # its knee to the carline


def _gangway_end(node, p, side, way):
    """The splintered end of a gangway where a bay is broken away: planks of uneven length running out toward `way`
    (+1: +z), the carline snapped, the netting torn and hanging, splinters sprung up."""
    wood, bone, black = node.shape(p.wood), node.shape(p.bone), node.shape(p.black)
    for k, length in enumerate((.9, .45, .75, .3, .6)):
        x = side * (INNER + .22 + k * .43)
        wood.box((x, TOP - .09, way * length / 2), (.41, .18, length))
        wood.tube((x, TOP - .02, way * length), (x + side * .05, TOP + .25 + .1 * (k % 2), way * (length + .25)), .05, .02, sides=3)
    wood.box((side * (INNER + .15), TOP - .3, way * .3), (.3, .26, .6))
    wood.tube((side * (INNER + .15), TOP - .3, way * .6), (side * (INNER + .25), TOP - 1.1, way * 1.0), .12, .05, sides=4)
    bone.box((side * (OUTER - .17), TOP + .45, way * .25), (.34, .8, .5))
    bone.tube((side * (OUTER - .17), TOP + .2, way * .5), (side * (OUTER - .1), TOP - 1.2, way * .8), .14, .08, sides=5)
    black.tube((side * (OUTER - .35), TOP + 1.0, way * .5), (side * (OUTER - .3), TOP - .6, way * .9), .02, sides=3)


def _skid(node, p, x0, x1, depth, span=None, slung=False, boat=0):
    """A bay of the skids from the gangway inboard (x0 to x1): a heavy beam under each edge, planked over, iron
    knees to the gangway's carline, a spare spar stowed along its outboard part, its inner edge open."""
    wood, iron, black = node.shape(p.wood), node.shape(p.iron), node.shape(p.black)
    a, b = span or (x0, x1)
    if slung:                                                                         # a light stage: planks on two battens
        wood.box(((x0 + x1) / 2, TOP - .05, 0), (x1 - x0, .1, depth))
        for z in (-depth / 2 + .1, depth / 2 - .1):
            wood.box(((x0 + x1) / 2, TOP - .14, z), (x1 - x0, .08, .14))
        for k in range(int((x1 - x0) / .45)):
            black.box((x0 + .45 * (k + 1), TOP + .002, 0), (.025, .01, depth))
    else:
        for z in (-depth / 2 + .15, depth / 2 - .15):
            wood.box(((a + b) / 2, TOP - .27, z), (b - a, .2, .3))                     # the skid beams (slim: the sight
            iron.box(((a + b) / 2, TOP - .38, z), (b - a, .03, .32))                 # lines to the crews pass under)
        wood.box(((x0 + x1) / 2, TOP - .09, 0), (x1 - x0, .18, depth))                # planked over
        for k in range(int((x1 - x0) / .45)):
            black.box((x0 + .45 * (k + 1), TOP + .002, 0), (.025, .01, depth))
    if boat:                                                                          # a ship's boat stowed on the skids,
        _boat(node, p, boat * (INNER - .75), depth)                                   # bottom up, at the gangway's edge
    if slung:                                                                         # a stage slung from the yard on
        # four falls (no plank across to the gangway: it hid the crew standing on the gangway beyond)
        bone = node.shape(p.bone)
        for x in (x0 + .1, x1 - .1):
            for z in (-depth / 2 + .1, depth / 2 - .1):
                bone.tube((x, TOP + .02, z), (x * .9, 11.4, z * .4), .025, sides=3)
        return
    for end in (x0, x1):
        if abs(abs(end) - INNER) < .01:                                               # knees down to the carline
            side = 1 if end > 0 else -1
            for z in (-depth / 2 + .15, depth / 2 - .15):
                iron.tube((end - side * .3, TOP - .35, z), (end + side * .6, TOP - 1.0, z), .05, sides=4)
    if x1 - x0 < INNER * 1.5:                                                         # a spare spar along the outboard part
        x = (x0 + .5) if x0 < 0 and abs(x0 + INNER) < .01 else (x1 - .5)
        wood.tube((x, TOP + .1, -depth / 2 - .3), (x, TOP + .1, depth / 2 + .3), .13, .1, sides=6)
        black.box((x, TOP + .12, 0), (.32, .1, .12))


def _boat(node, p, x, depth):
    """A ship's boat lying bottom up on the skids (along the lane, `depth` + 3 m long), lashed down."""
    wood, black, bone = node.shape(p.wood), node.shape(p.black), node.shape(p.bone)
    length = depth + 3.0
    wood.dome((x, TOP + .1, 0), (.75, .85, length / 2), sides=10, bands=3, sweep=180)
    wood.box((x, TOP + .93, 0), (.12, .1, length * .9))                              # her keel
    black.box((x, TOP + .05, 0), (1.5, .1, length - .6))                              # her gunwale on the skids
    for z in (-length / 4, length / 4):
        bone.tube((x - .8, TOP, z), (x, TOP + 1.05, z), .03, sides=3)
        bone.tube((x, TOP + 1.05, z), (x + .8, TOP, z), .03, sides=3)


def _break(node, p, door=DOOR, depth=2.4):
    """A break across the ship: a deck at 4 m from rail to rail, `depth` along the lane before its after face at
    local z 0; under that face a screen bulkhead with a great double door open over the lane (the leaves folded back
    against it), a cabin door either side, lanterns; rails and netting at its outboard ends only (the front edge is
    open: crews stand on it)."""
    wood, black, gold, flame, iron, bone = (node.shape(m) for m in (p.wood, p.black, p.gold, p.flame, p.iron, p.bone))
    wood.box((0, TOP - .125, -depth / 2), (OUTER * 2, .25, depth))                    # the deck
    for k in range(-15, 16):
        black.box((k * .46, TOP + .002, -depth / 2), (.025, .01, depth))
    wood.box((0, TOP - .32, -depth + .15), (OUTER * 2, .14, .3))                       # the beam along its front edge
    gold.box((0, TOP - .3, -depth - .005), (OUTER * 2 - .6, .06, .02))               # a gilt moulding along it
    for side in (-1, 1):
        a, b = side * door, side * OUTER
        wood.box(((a + b) / 2, (TOP - .25) / 2, 0), (abs(b - a), TOP - .25, .22))     # the screen bulkhead
        wood.box((side * (door + .17), (TOP - .25) / 2, -.2), (.34, TOP - .25, .2))   # the door's jamb, a pilaster
        for x in [side * u for u in (max(4.3, door + 1.4), 6.2) if u <= 6.2 and (u == 6.2 or u < 5.4)]:                                            # cabin doors in the screen
            black.box((x, 1.0, -.12), (.85, 2.0, .04))
            wood.box((x, 2.08, -.15), (1.05, .16, .08))
            gold.box((x + side * .28, 1.0, -.15), (.06, .06, .04))
        black.box((side * max(5.25, door + 1.0), 2.7, -.12), (.5, .4, .04))                # a window
        wood.box((side * (door + .62), DOOR_HIGH / 2, -.55), (1.1, DOOR_HIGH - .1, .07))   # the door's leaf, folded back
        iron.box((side * (door + .62), .6, -.6), (1.0, .06, .02))
        iron.box((side * (door + .62), 2.5, -.6), (1.0, .06, .02))
        flame.box((side * (door + .25), 2.7, -.42), (.16, .26, .16))                  # lanterns either side of it
        iron.box((side * (door + .25), 2.88, -.42), (.22, .04, .22))
        wood.box((side * (OUTER - .05), TOP + .55, -depth / 2), (.12, 1.1, depth))    # its outboard rail
        bone.box((side * (OUTER - .25), TOP + .45, -depth / 2), (.3, .9, depth))     # hammocks in the netting
    wood.box((0, (DOOR_HIGH + TOP - .25) / 2, 0), (door * 2 + .6, TOP - .25 - DOOR_HIGH, .3))   # the lintel over the door
    gold.box((0, DOOR_HIGH + .1, -.16), (1.4, .16, .03))                              # a carved name board
    black.box((0, DOOR_HIGH + .1, -.175), (1.1, .06, .01))


def _ladder(node, p):
    """A ladder up the face of a break (its top at local z 0, its foot 1.3 m toward -z)."""
    wood = node.shape(p.wood)
    for x in (-.3, .3):
        wood.tube((x, 0, -1.3), (x, TOP + .9, .05), .05, sides=4)
    for k in range(1, 11):
        f = k / 11
        wood.box((0, f * TOP, -1.3 + 1.35 * f * TOP / (TOP + .9)), (.66, .05, .14))


def _hood(node, p):
    """A companion hood (front on -z): a small deckhouse over a ladder from below, its door open and dark."""
    wood, black, flame, iron = node.shape(p.wood), node.shape(p.black), node.shape(p.flame), node.shape(p.iron)
    wood.box((0, .9, 0), (1.8, 1.8, 1.5))
    wood.box((0, 1.95, 0), (2.0, .3, 1.7), taper=(.8, 1))
    black.box((0, .85, -.76), (.85, 1.6, .04))                                       # the open door
    wood.box((0, 1.72, -.8), (1.05, .14, .1))
    wood.box((.55, .82, -1.05), (.08, 1.55, .6), rot=None)                            # the leaf, swung open
    flame.box((-.7, 1.45, -.8), (.14, .22, .14))
    iron.box((-.7, 1.6, -.8), (.2, .04, .2))


def _pump(node, p):
    """A chain pump: its case, the winch across it with two handles, the spout."""
    wood, iron, black = node.shape(p.wood), node.shape(p.iron), node.shape(p.black)
    wood.box((0, .65, 0), (1.2, 1.3, 1.0))
    iron.tube((-.9, 1.1, 0), (.9, 1.1, 0), .06, sides=5)
    for x in (-.9, .9):
        iron.tube((x, 1.1, 0), (x, 1.5, .25), .04, sides=4)
        wood.tube((x, 1.5, .25), (x * 1.25, 1.5, .25), .05, sides=4)
    wood.box((0, .9, -.65), (.25, .2, .4))
    black.box((0, .9, -.86), (.18, .14, .02))


def _shot_casks(node, p):
    """Casks of shot and powder lashed together beside a hatch."""
    wood, iron, black = node.shape(p.wood), node.shape(p.iron), node.shape(p.black)
    for x, z, h in ((-.35, -.3, 1.2), (.35, -.25, 1.0), (0, .4, 1.3)):
        wood.lathe((x, 0, z), (x, h, z), ((0, .3), (.5, .36), (1, .3)), sides=7)
        iron.lathe((x, h * .2, z), (x, h * .2 + .05, z), ((0, .34), (1, .34)), sides=7)
    for k in range(4):
        black.dome((-.1 + k * .15, 1.3, .35), (.1, .1, .1), sides=5, bands=2, sweep=180)


FURNITURE = (('PiratesPump', _pump, .65), ('PiratesShotCasks', _shot_casks, .75), ('PiratesHood', _hood, .95))   # name, fill, half width


# ---------------------------------------------------------------- where
def _beast_room(chart):
    """(side, z0, z1): stretches of the gangways the beast and the masts need (a limb comes up through them, a mast
    stands through them, the falling mast smashes through)."""
    try:
        from . import pirates as P
        what = P.plan(chart)
    except Exception:                                     # the plan is the lead's: build without it rather than fail
        return []
    room = []
    for at, side, *_ in what.get('lifts', ()):
        z = at * SPEED + 12.0
        room.append((side, z - 2.5, z + 2.5))
    for at, side in what.get('gratings', ()):
        z = at * SPEED + 14.0
        room.append((side, z - 2.0, z + 2.0))
    if 'mast_wrap' in what:
        at, snaps, side = what['mast_wrap']
        z = snaps * SPEED + 11.0
        room.append((side, z - 2.0, z + 2.0))
    if 'mast' in what:
        z = what['mast'][1] * SPEED + .5
        room.append((1, z - 1.0, z + 1.0))
    return room


def _grip_z(chart):
    try:
        from . import pirates as P
        return [(side, at * SPEED + 13.0) for at, side in P.plan(chart).get('grips', ())]
    except Exception:
        return []


def _clear(world, x, z, radius, skip=()):
    """No floor enemy stands, appears or runs within `radius` of (x, z)."""
    chart = world.chart
    for fx, _, fz in L.floor_spots(chart):
        if (fx, fz) not in skip and abs(fx - x) < radius and abs(fz - z) < radius:
            return False
    for _, x0, z0, x1, z1, _ in L.runners(chart):
        if (x0, z0) in skip:
            continue
        if abs(x0 - x) < radius and min(z0, z1) - radius < z < max(z0, z1) + radius:
            return False
    return True


def build(world, where, lo, hi, beast_from):
    """The gangways, skids, breaks and furniture of the deck between z `lo` and `hi`. Returns what it built."""
    chart = world.chart
    built = {'breaks': [], 'skids': [], 'gaps': [], 'furniture': []}
    raised = sorted({(round(x, 2), round(y, 2), round(z, 2)) for x, y, z in getattr(chart, 'raised', ())
                     if lo <= z <= hi and abs(y - TOP) < .3}, key=lambda r: r[2])
    guards = sorted((r for r in L.runners(chart) if r[5] == 'Shield' and lo <= r[2] <= hi), key=lambda r: r[2])
    mast_z = None
    try:
        from . import pirates as P
        mast_z = P.plan(chart)['mast'][1] * SPEED + .5
    except Exception:
        pass

    # The breaks, round the guards' starts: a deck 2.4 m deep across the ship with the great door under its after
    # edge. Its front edge is where the raised crew near the guards stand (they must stand at the edge to be seen
    # from below), else 2.4 m before the door's plane, which lies 0.7 m beyond the first guard's start. Guards that
    # start beyond the door charge out through it; the door is wide enough for every runner that crosses its plane.
    # One break to a stretch: another within 25 m would hide the crews beyond it.
    groups = []
    for guard in guards:
        if groups and guard[2] - groups[-1][-1][2] < 6.0:
            groups[-1].append(guard)
        else:
            groups.append([guard])
    # Two breaks: the quarterdeck's at the first guards, the forecastle's at the last. Guards between them come up
    # beside hoods and pumps (a break in the middle of the waist hid the crews standing beyond it).
    firsts = [g[0] for g in (groups[:1] + groups[-1:] if len(groups) > 1 else groups)]
    breaks = []
    for _, x0, z0, *_ in firsts:
        plane = z0 + .7
        near = [z for x, y, z in raised if abs(x) < INNER - .35 and plane - 1.6 <= z <= plane + 4.5]
        front = max(near) - .45 if near else plane - 2.4
        rear = front + 2.4
        crossing = [abs(r[1]) for r in L.runners(chart) if min(r[2], r[4]) - .3 < rear < max(r[2], r[4]) + .3]
        door = round(max([DOOR] + [x + .75 for x in crossing]) * 4) / 4
        breaks.append((front, rear, door))
    for front, rear, door in breaks:
        world.put(world.model(f'PiratesBreak{door:g}', _break, door), 0, rear)
        world.seat(-OUTER, OUTER, front, rear, TOP)
        built['breaks'].append((round(front, 1), round(rear, 1), door))
        for side in (-1, 1):                                                      # ladders up its face, if clear
            if _clear(world, side * 4.4, front - .7, 1.0):
                world.put(world.model('PiratesBreakLadder', _ladder), side * 4.4, front)

    def in_break(z, pad=.35):
        return any(f - pad <= z <= r + pad for f, r, _ in breaks)

    # The skids, under the raised crews the gangways and breaks do not carry: on each side a planked bay from the
    # gangway to just past the crew's feet (its inner edge at their feet, so the deck hides nobody beyond it), across
    # the whole waist only for somebody standing at the middle.
    wanted = []
    for x, y, z in raised:
        if abs(x) >= INNER - .35 or in_break(z):
            continue
        if mast_z is not None and abs(z - mast_z) < 1.5 and (z - mast_z < .75 or abs(x) < 2.0):
            continue                                                              # the mast falls through here
        wanted.append((x, z))
    for part in ('middle', -1, 1):
        mine = [(x, z) for x, z in wanted if (abs(x) <= .9) == (part == 'middle') and (part == 'middle' or x * part > 0)]
        groups = []
        for x, z in mine:
            if groups and z - groups[-1][0][1] < 2.6:
                groups[-1].append((x, z))
            else:
                groups.append([(x, z)])
        for group in groups:
            z0 = min(z for _, z in group) - .45
            if mast_z is not None and mast_z - 1.0 < z0 < mast_z + .5:
                z0 = mast_z + .5                                          # clear of the falling mast's spar
            z1 = max(z + .6 for _, z in group)
            z1 = max(z1, z0 + 1.2)
            span = None
            if part == 'middle':
                a, b, span = -1.4, 1.4, (-INNER, INNER)
            elif part < 0:
                a, b = -INNER, round(-(min(abs(x) for x, _ in group) - .3) * 4) / 4
            else:
                a, b = round((min(abs(x) for x, _ in group) - .3) * 4) / 4, INNER
            depth = round((z1 - z0) * 4) / 4
            slung = part != 'middle' and any(x * part > 0 and abs(x) >= INNER - .35 and z0 + depth < z < z0 + depth + 10.0
                                             for x, _, z in raised)
            if slung:                                   # a crew on the gangway beyond: keep the outboard part open
                far = max(abs(x) for x, _ in group) + .35
                a, b = (-far, b) if part < 0 else (a, far)
                a, b = round(a * 4) / 4, round(b * 4) / 4
            boat = 0
            if part != 'middle' and not slung and abs(b - a) >= 2.6:
                boat = part                                     # room for the boat between the crew and the gangway
            name = world.model(f'PiratesSkid{a:g}_{b:g}_{depth:g}{"S" if slung else ""}{"B" if boat else ""}', _skid, a, b,
                               depth, span, slung, boat)
            world.put(name, 0, z0 + depth / 2)
            world.seat(a, b, z0, z0 + depth, TOP)
            built['skids'].append((round(z0, 1), round(z0 + depth, 1), a, b))

    room = _beast_room(chart)
    # The gangways, unit by unit, broken where the beast or a mast needs the room.
    grips = _grip_z(chart)
    for side in (-1, 1):
        full = {s: world.model(f'PiratesGangway{"L" if side < 0 else "R"}{int(s)}', _gangway, side, s) for s in (True, False)}
        ends = {w: world.model(f'PiratesGangwayEnd{"L" if side < 0 else "R"}{"F" if w > 0 else "A"}', _gangway_end, side, w)
                for w in (-1, 1)}
        cells = []
        z = lo + UNIT / 2
        while z < hi:
            if in_break(z, -.2):
                cells.append(None)                                                # the break's own deck
            elif any(s == side and z0 - UNIT / 2 < z < z1 + UNIT / 2 for s, z0, z1 in room):
                cells.append(False)                                               # broken away
            else:
                cells.append(True)
            z += UNIT
        for k, state in enumerate(cells):
            z = lo + UNIT / 2 + k * UNIT
            if state:
                posts = all(not (s == side and abs(z - g) < 1.6) for s, g in grips)
                world.put(full[posts], 0, z)
                world.seat(min(side * INNER, side * OUTER), max(side * INNER, side * OUTER), z - UNIT / 2, z + UNIT / 2, TOP)
            elif state is False:
                if k and cells[k - 1]:
                    world.put(ends[1], 0, z - UNIT / 2)
                if k + 1 < len(cells) and cells[k + 1]:
                    world.put(ends[-1], 0, z + UNIT / 2)
                if not (k and cells[k - 1] is False):
                    built['gaps'].append((side, round(z - UNIT / 2, 1)))

    # Somewhere to come up from below: a companion hood where each runner starts, deck furniture beside the guards
    # that start outside a break's door.
    taken = []
    for appears, x0, z0, x1, z1, kind in L.runners(chart):
        if not lo <= z0 <= hi or kind == 'Shield':
            continue
        side = 1 if x0 > 0 else -1
        x = side * max(3.25, abs(x0) + .2)
        if abs(x0) < 1.5 or abs(x) > INNER - 1.0:
            continue
        if _clear(world, x, z0 + 1.1, 1.0, skip={(x0, z0), (x1, z1)}):
            world.put(world.model('PiratesHood', _hood), x, z0 + 1.15)
            taken.append((x, z0 + 1.15))
            built['furniture'].append(('hood', round(x, 1), round(z0 + 1.15, 1)))
    k = 0
    for appears, x0, z0, *_ in guards:
        if any(f - 1.0 <= z0 <= r + 1.0 for f, r, _ in breaks):
            continue
        sides = (1, -1) if x0 > .2 else (-1, 1) if x0 < -.2 else ((1, -1) if k % 2 else (-1, 1))
        for side in sides:
            name, fill, half = FURNITURE[k % len(FURNITURE)]
            x, z = side * (2.32 + half), z0 + .2                         # its inner face just outside the lane
            if any(abs(z - tz) < 2.4 and abs(x - tx) < 1.5 for tx, tz in taken) or not _clear(world, x, z, 1.1):
                continue
            world.put(world.model(name, fill), x, z)
            taken.append((x, z))
            built['furniture'].append((name, round(x, 1), round(z, 1)))
            k += 1
            break
    return built
