"""Dress the existing v4 structures and obstacle faces at their authored coordinates."""

from copy import copy

from ..modelkit import Node, euler
from ..obstacle_shells import CENTRES
from . import fates_places as places
from . import fates_reactor as reactor
from .fates_palette import SPEED


# Each entry specifies structural steel, the darker backing, platform top and edge light.
FINISHES = {
    'threshold': ('steel', 'black', 'steel', 'laser'),
    'gates': ('steel', 'black', 'steel', 'laser'),
    'shaft': ('steel', 'steel', 'bone', 'blue'),
    'lift': ('bone', 'steel', 'bone', 'ember'),
    'rings': ('steel', 'black', 'bone', 'pale'),
    'tiers': ('steel', 'steel', 'bone', 'blue'),
    'door': ('steel', 'navy', 'bone', 'laser'),
    'glass': ('bone', 'navy', 'bone', 'gold'),
    'domes': ('navy', 'navy', 'bone', 'blue'),
    'hunt': ('bone', 'navy', 'bone', 'blue'),
    'terraces': ('bone', 'navy', 'bone', 'gold'),
    'causeway': ('steel', 'black', 'black', 'ember'),
    'works': ('steel', 'black', 'steel', 'ember'),
    'barge': ('steel', 'black', 'steel', 'laser'),
    'tower': ('steel', 'black', 'gold', 'ember'),
    'exit': ('steel', 'black', 'steel', 'laser'),
}


def _is_curb(bounds, material, spans):
    x0, x1, y0, y1, z0, z1 = bounds
    if y0 < -.201 or y1 > .681:
        return False
    left, right = sorted((abs(x0), abs(x1)))
    if x0 * x1 < 0:
        return False
    for place, start, stop in spans:
        if not (start - .005 <= z0 < z1 <= stop + .005):
            continue
        if material == 'steel' and y1 <= .101 and place.lane_half <= left + .001 and right <= place.lane_half + .301:
            return True
        if material == 'black' and 1.749 <= left < right <= 2.001 and y0 >= -.051:
            return True
    return False


def _stand_finish(bounds, spans, stands):
    """Find the owning finish even when an encounter's structure crosses a place boundary."""
    x0, x1, y0, y1, z0, z1 = bounds
    for row in stands:
        if (x0 <= row['x'] <= x1 and y0 < row['y'] <= y1 + .012
                and z0 - .013 <= row['world_z'] <= z1):
            return row['place'], True
    middle = (z0 + z1) / 2
    return next((p.key for p, _, stop in spans if middle < stop + 4), 'exit'), False


def _fascia(node, p, bounds, place, base):
    x0, x1, y0, y1, z0, z1 = bounds
    width, height = x1 - x0, y1 - y0
    if width < .46 or height < .17 or z1 - z0 < .25:
        return
    _, _, panel, light = (getattr(p, name) for name in FINISHES[place])
    x, y = (x0 + x1) / 2, y1 - min(.13, height / 3)
    face = z0 - .002
    node.shape(light).box((x, y, face), (width * .88, min(.055, height / 4), .004))
    if height >= .31 and panel != base:
        node.shape(panel).box((x, y0 + height * .27, face), (width * .7, height * .22, .004))


def _walkway_facing(node, p, bounds):
    x0, x1, y0, y1, z0, z1 = bounds
    if y0 > .05 or y1 < 1.7 or z1 - z0 < .80 or min(abs(x0), abs(x1)) < 4.54:
        return
    face = min((x0, x1), key=abs)
    side = -1 if face < 0 else 1
    z = (z0 + z1) / 2
    node.shape(p.gold).box((face - side * .002, y1 - .15, z), (.004, .11, z1 - z0))
    node.shape(p.bone).box((face - side * .002, .45, z), (.004, .24, z1 - z0))
    sections = max(1, round((z1 - z0) / 1.4))
    for section in range(sections):
        at = z0 + (section + .5) * (z1 - z0) / sections
        node.shape(p.blue).box((face - side * .0031, 1.23, at), (.006, 1.09, .07))
        node.shape(p.bone).box((face - side * .0031, 1.58, at), (.006, .14, .20))


def _brace(node, p, length, family):
    body, band = {'reactor': (p.steel, p.blue), 'sea': (p.bone, p.gold), 'lava': (p.steel, p.ember)}[family]
    if family == 'sea':
        node.shape(body).box((0, -.22, 0), (length, .44, .64), taper=(.92, 1))
        node.shape(band).box((0, -.14, -.325), (length - .06, .075, .035))
    else:
        lattice = node.child(node.name + 'Lattice', at=(0, -.52, 0))
        reactor._girder(lattice.shape(body), lattice.shape(band), length, 'x', 0, -1,
                        high=.43, bays=max(2, round(length / 1.4)))
    for x in (-length / 2 + .18, length / 2 - .18):
        # The end shoes reach the deck's underside. The lattice sits below it.
        node.shape(body).box((x, -.025, 0), (.36, .50, .52))


def _stand_braces(world, stands, spans):
    # Connect raised cantilevers from the back of their footprint. A different
    # deck can sit below or behind one, so reserve both shoulder and foot rays.
    sights = reactor._sights(world.chart)
    homes = {p.key: (p.act, out) for (p, _, _), out in zip(
        spans, (6.4, 6.4, 12, 7.6, 8.9, 8.5, 9, 8.2, 8.9, 8.9, 8.2, 8.5, 9.3, 6, 8.0, 8.3))}
    braces = set()
    for r in stands:
        place, x, y, z = r['place'], r['x'], r['y'], r['world_z']
        if (y < 1.2 or abs(x) < .9 or place == 'lift' or
                place == 'barge' and r['anchor'].startswith('barge deck')):
            continue
        family, outer = homes[place]
        sign = -1 if x < 0 else 1
        inner = max(.5, abs(x) - .35)
        if outer - inner < .8:
            continue
        length = round(outer - inner, 2)
        mid = sign * (inner + length / 2)
        for back in (1.05, 1.45, 1.95):
            rear = z + back
            anchor = (round(mid, 1), round(y, 1), round(rear, 1))
            if anchor in braces:
                break
            x0, x1 = sorted((sign * inner, sign * outer))
            box = reactor._box(x0, x1, y - 1.2, y - .32, rear - .34, rear + .34)
            if reactor._hides((box,), sights):
                continue
            name = world.model(f'Fates{family.title()}Brace{length:.2f}', _brace, length, family)
            world.put(name, mid, rear, y=y - .55)
            braces.add(anchor)
            break


def dress_stands(world, design):
    spans = [(p, design.song.t(p.first_bar) * SPEED, design.song.t(p.last_bar + 1) * SPEED) for p in design.places]
    stands = [r for r in design.rows if r['kind'] == 'enemy' and r['role'] == 'shoot']
    geo = copy(world.geo)
    geo.solids = [(bounds, material) for bounds, material in world.geo.solids if not _is_curb(bounds, material, spans)]
    chunks = geo.carved()
    # Replace the bare prop meshes in the dressed export. The carved boxes,
    # original walkable tops and actual .pw_geo member remain as authored.
    bare = {key for key in world.models if key.startswith('FatesBare') and key.removeprefix('FatesBare').lstrip('-').isdigit()}
    world.static[:] = [prop for prop in world.static if prop['name'] not in bare]
    for key in bare:
        del world.models[key]
    p = world.p
    for index, groups in sorted(chunks.items()):
        base = index * 8.28
        node = Node(f'FatesFitStand{index:03d}')
        for kind, items in groups.items():
            if isinstance(kind, tuple):
                label = kind[1]
            else:
                label = kind
            if isinstance(kind, tuple) and kind[0] == 'turned':
                for (x, y, z), size, yaw, taper, tilt in items:
                    node.shape(p.navy).box((0, 0, 0), size, rot=euler(x=tilt[0], y=yaw, z=tilt[1]),
                                           at=(x, y, z - base), taper=taper)
                continue
            for bounds in items:
                place, surface = _stand_finish(bounds, spans, stands)
                frame, backing, top, _ = FINISHES[place]
                finish = getattr(p, top if surface and label not in ('ember', 'lava') else {'steel': frame, 'black': backing, 'pale': top}.get(label, label))
                x0, x1, y0, y1, z0, z1 = bounds
                node.shape(finish).box(((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2 - base),
                                       (x1 - x0, y1 - y0, z1 - z0))
                local = (x0, x1, y0, y1, z0 - base, z1 - base)
                if y1 > .15 and z0 > base + .008:
                    _fascia(node, p, local, place, finish)
                if place == 'hunt' and label == 'black':
                    _walkway_facing(node, p, local)
        world.models[node.name] = node
        world.put(node.name, 0, base)

    _stand_braces(world, stands, spans)
    _dress_lift(world, stands)
    for key in ('FatesBareBlastDoor', 'FatesBareDockHatch', *(f'FatesBareShutter{i}' for i in range(1, 9))):
        if key not in world.models:
            continue
        leaf = world.models[key].children[0]
        height = 3.1 if key.endswith('BlastDoor') else 2.35
        sea = key.endswith('DockHatch')
        leaf.shape(p.gold if sea else p.black).box((0, height / 2, -.041), (1.38, height - .25, .004))
        for y in (.31, height - .31):
            leaf.shape(p.blue if sea else p.laser).box((0, y, -.043), (1.24, .073, .004))


def _dress_lift(world, stands):
    p = world.p
    if 'FatesSecondCargoLift' not in world.models:
        return
    car = world.models['FatesSecondCargoLift'].children[0]
    car.shapes.clear()
    car.shape(p.bone).box((0, -.19, .92), (2.6, .38, 2.18))
    car.shape(p.steel).box((0, -.27, -.172), (2.57, .20, .004))
    car.shape(p.ember).box((0, -.16, -.174), (2.38, .07, .004))
    high, middle, low = [r for r in stands if r['place'] == 'lift']
    z = high['world_z']
    guide = Node('FatesSecondLiftGuide')
    # Attach both rails to the outside housing. The guides face the lane
    # from the side of the car and stay clear of its descending target.
    x = low['x'] + 1.59
    following = middle['world_z'] - z
    for offset in (-.25, 1.23):
        start = (x, high['y'] - .1, offset)
        stop = (x, middle['y'] - .1, following + offset)
        guide.shape(p.steel).tube(start, stop, .085, sides=4)
        guide.shape(p.ember).tube((x - .061, start[1], start[2]), (x - .061, stop[1], stop[2]),
                                  .027, sides=4)
        for y, dz in ((1.0, offset), (1.65, following + offset)):
            guide.shape(p.bone).box((x, y, dz), (.15, 2 * y, .10))
    world.models[guide.name] = guide
    world.put(guide.name, 0, z)


# Exported contacts, including the v4 placement overrides. The body always
# covers the same obstacle; each face and crown says which machine it is.
SHELLS = {
    (12, 1): ('Emitter', 'Steel', 'laser', 'pale', 'rails'),
    (15, 1): ('Shutter', 'Steel', 'laser', 'gold', 'shutter'),
    (18, 1): ('Inductor', 'Steel', 'bone', 'blue', 'cylinder'),
    (24, 2): ('Capacitor', 'Steel', 'steel', 'blue', 'capacitor'),
    (36, 2): ('BusCoupling', 'Steel', 'steel', 'gold', 'girder'),
    (42, 1): ('BlastLock', 'Steel', 'black', 'laser', 'shutter'),
    (54, 1): ('GalleryValve', 'Glass', 'navy', 'blue', 'valve'),
    (59, 3): ('DomeLantern', 'Glass', 'navy', 'pale', 'lantern'),
    (72, 1): ('HuntPressureRail', 'Steel', 'navy', 'blue', 'rails'),
    (78, 1): ('PodManifold', 'Glass', 'navy', 'pale', 'cells'),
    (90, 1): ('WreckCutoff', 'Slag', 'black', 'laser', 'fracture'),
    (96, 1): ('SmelterRam', 'Steel', 'steel', 'ember', 'cylinder'),
    (102, 1): ('BargeCleat', 'Steel', 'black', 'ember', 'valve'),
    (113, 4): ('Actuator', 'Steel', 'black', 'laser', 'girder'),
}


def _pillar(node, p, wide, style, body, light, relief):
    face = -wide / 2 - .013
    if style == 'Laser':
        places._pillar_shell(node, p, style, wide)
    elif style == 'Glass':
        places._pillar_shell(node, p, style, wide)
        face -= .011
    elif style == 'Slag':
        places._pillar_shell(node, p, style, wide)
        face -= .005
    else:
        node.shape(getattr(p, body)).box((0, 2, 0), (wide, 4.0, wide))

    lamp, metal = node.shape(getattr(p, light)), node.shape(p.gold if style == 'Glass' else p.steel)
    # Take 11 pass 2: the place's accent on the shell's edges (both front corners and the top), so a pillar passing
    # close reads as a shape, not a flat slab.
    for x in (-wide / 2 + .025, wide / 2 - .025):
        lamp.box((x, 2.0, face - .006), (.05, 3.92, .02))
    lamp.box((0, 3.96, face - .006), (wide, .05, .02))
    lamp.box((0, .06, face - .006), (wide, .05, .02))
    if relief in ('cylinder', 'lantern', 'valve'):
        height = {'cylinder': .48, 'lantern': .68, 'valve': .34}[relief]
        metal.lathe((0, 4, 0), (0, 4 + height, 0), ((0, wide * .49), (.28, wide * .46), (1, wide * .33)), sides=10)
        lamp.lathe((0, 4 + height * .83, 0), (0, 4 + height, 0),
                   ((0, wide * .37), (1, wide * .34)), sides=10)
    if relief == 'capacitor':
        # Frame the light field within its end emitters. The field stays
        # see-through where the player acquires the high left tier runner.
        for y in (.12, .28, 3.82, 3.96):
            for x in (-.22, .22):
                lamp.box((x * wide, y, face), (.25 * wide, .055, .013))
        metal.box((0, 4.13, 0), (wide * .72, .26, wide * .62))
        lamp.box((0, 4.25, 0), (wide * .55, .05, wide * .5))
    elif relief in ('rails', 'cylinder'):
        for x in (-.32, .32):
            lamp.box((x * wide, 2.03, face), (.061, 2.95, .018))
        if relief == 'cylinder':
            for y in (.53, 1.24, 2.77, 3.39):
                metal.box((0, y, face - .004), (wide * .95, .13, .021))
    elif relief in ('valve', 'lantern'):
        for y in ((.9, 2.0, 3.08) if relief == 'lantern' else (1.32, 2.65)):
            lamp.lathe((0, y, face - .023), (0, y, face - .005),
                       ((0, wide * .27), (1, wide * .27)), sides=8)
            metal.lathe((0, y, face - .029), (0, y, face - .018),
                        ((0, wide * .16), (1, wide * .16)), sides=8)
    elif relief in ('girder', 'fracture'):
        for i in range(5):
            a = (-.32 if i % 2 else .32) * wide
            lamp.tube((a, .49 + .66 * i, face), (-a, 1.15 + .66 * i, face), .038, sides=4)
        metal.box((0, 4.11, 0), (wide * .98, .22, wide * .8))
    else:
        for y in (.55, 1.17, 1.79, 2.41, 3.03, 3.65):
            if relief == 'shutter':
                metal.box((0, y, face), (wide * .91, .125, .018))
                lamp.box((0, y + .11, face - .009), (wide * .67, .043, .018))
            else:
                for x in (-.19, .19):
                    lamp.box((wide * x, y, face - .005), (wide * .27, .22, .028))


# Take 5: the obstacles are v5's (leans and ducks on measured hits), so a shell is chosen by the place it stands in.
# Every lamp is saturated (no pale glow: it turns white in the headset); ducks are solid beams, never see-through.
PLACE_SHELLS = {
    'threshold': ('Emitter', 'Steel', 'steel', 'blue', 'rails'),
    'gates': ('Emitter', 'Steel', 'steel', 'blue', 'rails'),
    'shaft': ('Capacitor', 'Steel', 'steel', 'blue', 'capacitor'),
    'lift': ('Inductor', 'Steel', 'steel', 'blue', 'cylinder'),
    'rings': ('Inductor', 'Steel', 'steel', 'blue', 'cylinder'),
    'tiers': ('BusCoupling', 'Steel', 'steel', 'gold', 'girder'),
    'door': ('BlastLock', 'Steel', 'black', 'laser', 'shutter'),
    # Navy shells with brass trim in the sea city.
    'glass': ('GalleryValve', 'Steel', 'navy', 'gold', 'valve'),
    'domes': ('GalleryValve', 'Steel', 'navy', 'gold', 'valve'),
    'hunt': ('HuntPressureRail', 'Steel', 'navy', 'gold', 'rails'),
    'terraces': ('PodManifold', 'Steel', 'navy', 'gold', 'cells'),
    'causeway': ('WreckCutoff', 'Steel', 'black', 'laser', 'fracture'),
    'works': ('SmelterRam', 'Steel', 'steel', 'ember', 'cylinder'),
    'barge': ('BargeCleat', 'Steel', 'black', 'ember', 'valve'),
    'tower': ('Actuator', 'Steel', 'black', 'laser', 'girder'),
    'exit': ('Actuator', 'Steel', 'black', 'laser', 'girder'),
}
SEA = ('glass', 'domes', 'hunt', 'terraces')
REACTOR = ('threshold', 'gates', 'shaft', 'lift', 'rings', 'tiers', 'door')


def _bar_edged(node, p, style, kind, modkit):
    """Take 11 pass 2: the place's duck bar with its accent along the beam's top and the posts' outer edges, so the
    bar reads as a shape in the frame it fills when he passes under it."""
    from .fates_places import UNDERSIDE, _bar_shell
    _bar_shell(node, p, style, kind, modkit)
    accent = node.shape({'Laser': p.laser, 'Glass': p.blue}.get(style, p.lava))
    low = UNDERSIDE[kind] - (0 if modkit else .03)
    beam, deep, top, posts, post_wide = (4.0, .75, low + .75, 1.625, .75) if modkit else (4.5, 1.0, 2.46, 1.68, 1.14)
    front = -deep / 2 - .02
    accent.box((0, top - .04, front), (beam, .05, .02))
    for end in (-1, 1):
        accent.box((end * (posts + post_wide / 2 - .03), low / 2, front), (.05, low, .02))


def _post_thin(node, p, wide, sea):
    """Take 15b: a bare post at the anchor: exactly the collider (4 m), brass bands and a blue seam in the sea, hot
    metal bands in the foundry."""
    body = node.shape(p.navy if sea else p.black)
    trim = node.shape(p.gold if sea else p.ember)
    lit = node.shape(p.blue if sea else p.lava)
    body.box((0, 2.0, 0), (wide, 4.0, wide))
    for y in (.3, 2.0, 3.7):
        trim.box((0, y, -wide / 2 - .01), (wide, .1, .02))
    lit.box((0, 2.0, -wide / 2 - .012), (.05, 3.6, .02))


def _bar_thin(node, p, style, kind, modkit):
    """Take 15b: a duck bar at the anchor's statements: its beam and its two posts and nothing else, so the men past
    it are seen beside and under it; the place's colour on the beam (brass and blue in the sea, hot metal in the lava)."""
    from .fates_places import UNDERSIDE
    low = UNDERSIDE[kind] - (0 if modkit else .03)
    beam, deep, top, posts, post_wide = (4.0, .75, low + .75, 1.625, .75) if modkit else (4.5, 1.0, 2.46, 1.68, 1.14)
    body = node.shape(p.navy if style == 'Glass' else p.black)
    trim = node.shape(p.gold if style == 'Glass' else p.ember)
    lit = node.shape(p.blue if style == 'Glass' else p.lava)
    body.box((0, (low + top) / 2, 0), (beam, top - low, deep))
    for end in (-1, 1):
        body.box((end * posts, (top + .3) / 2, 0), (post_wide, top + .3, deep))
        trim.box((end * posts, top + .3 - .04, -deep / 2 - .01), (post_wide, .06, .02))
    trim.box((0, top - .04, -deep / 2 - .01), (beam, .06, .02))
    lit.box((0, low + .05, -deep / 2 - .015), (beam - post_wide * 2, .05, .02))     # the lip to get under


def dress_shells(world, design):
    """A shell round every obstacle of the chart, in the style of the place it stands in."""
    from .fates_places import _bar_shell
    wide = .75 if world.p.modkit else .86
    song = design.song
    spans = [(song.t(pl.first_bar), song.t(pl.last_bar + 1), pl.key) for pl in design.places]
    for row in world.chart.beat_data():
        seconds = float(row['time'])
        place = next((key for a, b, key in spans if a - .01 <= seconds < b), 'exit')
        if round(seconds, 5) in getattr(world.chart, 'prop_rows', ()):
            continue          # take 14: a prop-carried lean written as an ordinary post (the prop is its shell)
        for obstacle in row['obstacles']:
            kind = obstacle['type']
            z = seconds * SPEED + .5
            if kind == 'Sidestep' and round(seconds, 5) in getattr(world.chart, 'thin_ducks', ()):
                # take 15b: at the anchor a lean's post is the collider alone, in the place's colours, no relief
                key = world.model('ShellFatesFitThinPost' + ('Sea' if place in SEA else 'Foundry'), _post_thin, wide,
                                  place in SEA)
                world.put(key, CENTRES[obstacle['placement']], z)
                continue
            if kind == 'Sidestep':
                name, style, body, lamp, relief = PLACE_SHELLS[place]
                key = world.model('ShellFatesFit' + name, _pillar, wide, style, body, lamp, relief)
                world.put(key, CENTRES[obstacle['placement']], z)
            else:
                # Take 7: three duck shapes in the places' own styles, all solid (the palette has no gold or see-through):
                # the reactor's laser frame, the sea's pipe between pump housings, the lava's ore girder.
                # Take 12: the cargo lift's bar (42 s) is a girder, not a laser frame: its solid red pane filled the
                # whole view as he passed under it.
                style = 'Glass' if place in SEA else 'Laser' if place in REACTOR and place != 'lift' else 'Slag'
                if round(seconds, 5) in getattr(world.chart, 'thin_ducks', ()):
                    key = world.model(f'ShellFatesFitThin{style}{kind}', _bar_thin, style, kind, world.p.modkit)
                    world.put(key, 0.0, z)
                    continue
                key = world.model(f'ShellFatesFit{style}{kind}', _bar_edged, style, kind, world.p.modkit)
                world.put(key, 0.0, z)
