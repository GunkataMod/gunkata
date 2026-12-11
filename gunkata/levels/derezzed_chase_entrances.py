from pathlib import Path
"""Build the ground-level sources, approaches and stands of the v3 figures."""
import json
from math import atan2, degrees, hypot

from ..places.check import _intersects
from . import derezzed_chase_slice as slice_t


def approaches(enemies):
    """Reserve the paper run-ins, follow-through and the motorcycle lanes."""
    for enemy in enemies:
        x, z = enemy['x'], enemy['z']
        if enemy['arrival'] == 'rider':
            # The motorcycle can continue down its lane if the player misses.
            yield (x, z + 11), (x, z - 34), .62
        elif enemy['arrival'] in ('run', 'guard'):
            sx, sz = enemy['start']
            end_x = x + (x - sx) * .8
            end_z = z + (z - sz) * .8
            yield (sx, sz), (end_x, end_z), .36
        yield (x, z), (x, z), .38


def clearance(box, paths):
    """Keep jambs, counters and pilasters out of the reserved floor space."""
    x0, x1, _, _, z0, z1 = box
    return all(not _intersects((sx, 0, sz), (ex, 0, ez),
                               (x0 - pad, x1 + pad, -1, 1, z0 - pad, z1 + pad))
               for (sx, sz), (ex, ez), pad in paths)


def _solid(geo, box, material, light='light', trim='entrance_trim'):
    x0, x1, y0, y1, z0, z1 = box
    geo.solid(box, material)
    geo.panel(light, (x0 + .035, x0 + .105, y0 + .08, y1 - .05, z0 - .018, z0))
    geo.panel(trim, (x1 - .10, x1 - .035, y0 + .18, y1 - .08, z0 - .024, z0))


def _door(geo, enemy, x, z, width, height, paths, clear_sight, drops):
    if any(abs(x - dx) < width / 2 + .6 and abs(z - dz) < .85 for dx, dz in drops):
        return False
    thickness, depth = .24, .25
    base = enemy.get('y', 0) if enemy.get('arrival') == 'run' else 0      # a raised runner's door stands on his deck
    jambs = [(x + side * width / 2 - (thickness if side < 0 else 0),
              x + side * width / 2 + (thickness if side > 0 else 0),
              base, base + height, z - depth, z + depth) for side in (-1, 1)]
    available = [box for box in jambs if clearance(box, paths) and clear_sight(box) and not (box[0] < .9 and box[1] > -.9)]
    if len(available) < 2 and any(box[0] < .9 and box[1] > -.9 for box in jambs):
        return False                    # a jamb in the player's lane (|x| < 0.9) is never built
    if not available:
        return False
    place = enemy['place']
    material, light = f'road_{place}', f'light_{place}'
    for box in available:
        _solid(geo, box, material, light, light)
    # One safe pier can carry a cantilever where two paths cross the same mouth.
    left, right = x - width / 2 - thickness, x + width / 2 + thickness
    lintel = (left, right, base + height, base + height + .24, z - depth, z + depth)
    if slice_t.ACTIVE and not clear_sight(lintel):
        return True                     # slice T: no lintel across a transplanted man's sight line
    geo.solid((left, right, base + height, base + height + .24, z - depth, z + depth), material)
    geo.panel(light, (left, right, base + height + .055, base + height + .175, z - depth - .024, z - depth))
    if len(available) == 2:
        geo.openings.append((enemy['anchor'], 'door', width, height, x, z))
    return True


def _mark(geo, start, end, *, width=.06, light='light'):
    sx, sz = start
    ex, ez = end
    length = hypot(ex - sx, ez - sz)
    if length < .1:
        return
    yaw = degrees(atan2(ex - sx, ez - sz))
    geo.shape(light, ((sx + ex) / 2, .009, (sz + ez) / 2), (width, .018, length), yaw=yaw)


def _near_stand(geo, enemy):
    """Seat the near figure in the road surface of its place."""
    x, z, place = enemy['x'], enemy['z'], enemy['place']
    side = -1 if x < 0 else 1
    material, light = f'plate_{place}', f'light_{place}'
    if place == 'glass':
        # A ground-level landing extends the platform's inner lip to the rez beam.
        geo.panel(material, (side * 4.15, side * 8, -.15, .006, z - 1.2, z + 1.7))
        _mark(geo, (side * 4.16, z - 1.2), (side * 4.16, z + 1.7), width=.095, light=light)
    elif place == 'trench':
        # The target stands on the shelf behind the continuous coolant rim.
        geo.panel(material, (side * 3.97, side * 5.12, -.14, .006, z - 1, z + 1.2))
        geo.panel('stand_trench', (side * 3.98, side * 5.10, .006, .014, z - .70, z + .75))
        _mark(geo, (x - .55, z + .58), (x + .55, z + .58), width=.19, light=light)
    elif place not in ('launch', 'span'):
        # Flush gate thresholds and deck insets carry the movement through the stand.
        half_width = .73 if place in ('arena', 'ramp', 'viaduct') else .62
        geo.panel(material, (x - half_width, x + half_width, -.13, .006, z - .85, z + .85))
        if place in ('city', 'viaduct'):
            geo.panel(f'stand_{place}', (x - half_width + .06, x + half_width - .06,
                                        .006, .014, z - .62, z + .62))
        _mark(geo, (x - half_width, z - .85), (x + half_width, z - .85), width=.15, light=light)


def _ledge(geo, enemy, clear_sight):
    """Take 15: the front-edge balcony a dropping man steps off (the drop starts 4 m above his stand)."""
    x, z, place = enemy['x'], enemy['z'], enemy['place']
    side = -1 if x < 0 else 1
    material, light = f'road_{place}', f'light_{place}'
    lip, back = x + side * .4, x + side * 3.6
    slab = (min(lip, back), max(lip, back), 3.78, 4.0, z - 1.1, z + 1.1)
    if not clear_sight(slab):
        return False
    geo.solid(slab, material)
    geo.panel(light, (min(lip, lip + side * .12), max(lip, lip + side * .12), 3.7, 4.04, z - 1.1, z + 1.1))
    post = back - side * .3
    geo.solid((post - .15, post + .15, 0, 3.78, z - .15, z + .15), material)
    return True


def _stall(geo, enemy, paths, clear_sight):
    """Take 15: a roofed launch stall round a runner's spawn, open to the lane."""
    sx, sz = enemy['start']
    side = -1 if sx < 0 else 1
    material, light = 'road_launch', 'light_launch'
    back = (min(sx + side * .95, sx + side * 1.2), max(sx + side * .95, sx + side * 1.2), 0, 2.6, sz - 1.1, sz + 1.1)
    far = (min(sx - side * .6, sx + side * 1.2), max(sx - side * .6, sx + side * 1.2), 0, 2.6, sz + 1.1, sz + 1.35)
    roof = (min(sx - side * .9, sx + side * 1.2), max(sx - side * .9, sx + side * 1.2), 2.6, 2.82, sz - 1.1, sz + 1.35)
    built = False
    for box in (back, far):
        if clearance(box, paths) and clear_sight(box):
            _solid(geo, box, material, light, light)
            built = True
    if built and clear_sight(roof):
        geo.solid(roof, material)
        geo.panel(light, (roof[0], roof[1], 2.64, 2.76, sz - 1.124, sz - 1.1))
    return built


def add(geo, enemies):
    paths = tuple(approaches(enemies))
    drops = [(e['x'], e['z']) for e in enemies if e['arrival'] == 'drop']
    looks = []
    for e in enemies:
        due = e['t']
        x, z = e['x'], e['z']
        chest = 1.04 + (e['y'] if e.get('section') == 'slice T' else 0)     # slice T: a raised or sunken man's own chest
        for at in (due - .5, due, due + .5):
            looks.append(((0, 1.65, at * geo.speed), (x, chest, z)))
        if e['arrival'] in ('run', 'guard', 'rider'):
            sx, sz = e['start']
            for fraction in (.0, .35, .75):
                at = max(0, e['appear'] + (due - e['appear']) * fraction)
                looks.append(((0, 1.65, at * geo.speed),
                              (sx + (x - sx) * fraction, 1.04, sz + (z - sz) * fraction)))

    def clear_sight(box):
        x0, x1, y0, y1, z0, z1 = box
        padded = (x0 - .22, x1 + .22, y0, y1, z0 - .08, z1 + .08)
        return not any(z0 - .08 <= last[2] and z1 + .08 >= eye[2] and _intersects(eye, last, padded)
                       for eye, last in looks)

    portals = []
    feeder_edges = []
    for e in enemies:
        place, arrival = e['place'], e['arrival']
        x, z = e['x'], e['z']
        side = -1 if x < 0 else 1
        light = f'light_{place}'
        if e.get('y', 0) < -.5:
            pass                        # slice T: a man below the road stands on his own sunken deck
        elif (e['ahead'] <= 8.25 and arrival in ('run', 'pop')
                or place in ('city', 'viaduct', 'trench') and arrival in ('pop', 'drop')
                and not (arrival == 'drop' and abs(x) < 1.2)):      # a drop in the player's own path gets no stand
            _near_stand(geo, e)
        if arrival != 'guard':
            for offset in (-.55, .55):
                _mark(geo, (x + offset, z - .85), (x + offset, z + .32),
                      width=.13, light='light')
            _mark(geo, (x - .55, z - .85), (x + .55, z - .85),
                  width=.13, light='light')
        if arrival in ('run', 'guard'):
            sx, sz = e['start']
            if arrival == 'run' and place not in ('launch', 'span'):
                # A low jamb or deck parapet lines the feeder on the side away
                # from the rail. It stays beside shorter and longer run-ins.
                feeder_edges.append((e, sx, sz))
            if place == 'launch':
                # Sweeps run on the four lanes of the launch deck.
                _mark(geo, (sx - .46, sz), (x - .46, z))
                _mark(geo, (sx + .46, sz), (x + .46, z))
            elif place == 'span':
                # A flush illuminated crosswalk on the same level as the span.
                for ds in (-.38, .38):
                    _mark(geo, (sx, sz + ds), (x, z + ds), width=.115)
            elif place == 'viaduct' and arrival == 'run':
                # The decks are inset wearing courses with a low outer edge.
                _mark(geo, (sx + side * .64, sz + 1), (x + side * .64, z - .8), width=.095)
            else:
                _mark(geo, (sx, sz + .3), (x, z), width=.07)
        else:
            sx, sz = (x, z + 7.5) if arrival == 'rider' else (x, z)

        if arrival == 'drop':
            if abs(x) >= 1.2:
                _ledge(geo, e, clear_sight)
            continue                    # a drop has no door; a drop into the player's own path has nothing in the lane
        if slice_t.TAKE22 and 10.5 <= e['t'] <= 34.5 and arrival in ('guard', 'pop'):
            continue                    # take 22: the riff's men come from under the gallery, not out of door frames
        if place == 'launch' and arrival == 'run' and e['anchor'].startswith('launch stall'):
            _stall(geo, e, paths, clear_sight)
        if place == 'trench' and 'added' not in e['anchor']:
            continue
        if 'bar counter' in e['anchor']:
            bx = x + side * 1.12
            height = .57 if e['anchor'] == 'bar counter left' else 1.02
            counter = (bx - .36, bx + .36, 0, height, z - .7, z + .85)
            if clearance(counter, paths) and clear_sight(counter):
                _solid(geo, counter, 'gallery_wall')
                continue
        if place == 'glass':
            _mark(geo, (x, z - 1.25), (x, z + .75), width=.16)
        if arrival == 'rider':
            for dx in (-.56, .56):
                _mark(geo, (x + dx, sz + 3.5), (x + dx, z - 4), width=.13, light=light)
        # Launch mouths share two broad lintels, one across the opening and
        # one where the lanes pass into the skyline. Other nearby mouths share a frame.
        if any(hypot(sx - px, sz - pz) < 1.75 for px, pz in portals):
            continue
        if place in ('launch', 'span') and arrival == 'run':
            continue
        width = 2.5 if arrival == 'rider' else 1.5
        height = 3.2 if arrival == 'rider' else 2.65
        for dx, dz in ((0, 0), (0, .65), (0, -.65), (side * .45, 0), (0, 1.25),
                       (side * .6, 1.0), (side * .9, 1.25), (side * 1.15, 0)):
            if _door(geo, e, sx + dx, sz + dz, width, height, paths, clear_sight, drops):
                portals.append((sx + dx, sz + dz))
                break

    for z in (20.5, 31.4):
        _door(geo, {'place': 'launch', 'anchor': 'forked start arch'}, 0, z, 12.8, 4.8, paths, clear_sight, drops)


    for e, sx, sz in feeder_edges:
        x, z = e['x'], e['z']
        side = -1 if x < 0 else 1
        for fraction in (.32, .45, .64):
            bx = x + (sx - x) * fraction
            bz = z + (sz - z) * fraction
            for dx in (side * 1.15, side * 1.5, -side * 1.2):
                px = bx + dx
                if abs(px) < 1.2:
                    continue            # never a feeder edge in the player's lane (take 15: one stood at x 0.15)
                if any(abs(px - ax) < .65 and abs(bz - az) < .9 for ax, az in portals):
                    continue
                height = 2.0 if e['place'] == 'city' else 1.14
                if e['anchor'] == 'left stand, bay 5':
                    # Keep the low feeder silhouette below the view of the gallery's opening rez.
                    height = .85
                edge = (px - .17, px + .17, 0, height, bz - .41, bz + .41)
                if clearance(edge, paths) and clear_sight(edge):
                    material = 'gallery_wall' if e['place'] == 'club' else 'road'
                    _solid(geo, edge, material)
                    portals.append((px, bz))
                    break
            else:
                continue
            break

    # Door leaves and counter ends that hide each runner's spawn from the player's eye (generated from the built chart's
    # paths: each screen stands 0.8-2.1 m in front of a spawn point, off the lane and off every runner's path).
    screens = Path(__file__).with_name('derezzed_chase_screens.json')
    if screens.is_file():
        for s in json.loads(screens.read_text())['screens']:
            box = (s['x0'], s['x1'], 0, s['h'], s['z0'], s['z1'])
            if not (clearance(box, paths) and clear_sight(box)):      # the same tests every other solid here passes
                continue
            _solid(geo, box, 'gallery_wall' if s['place'] == 'club' else f"road_{s['place']}", f"light_{s['place']}")
