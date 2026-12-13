"""Derezzed - Grid Pursuit 4.0.0: the chase, from the launch deck to the arcade, on the corrected grid.

It replaces the 3.x grid level under the same title and slug: `--track derezzed` builds it (gunkata.scenes.resolve_track).
The paper design is derezzed_chase/design/ (revision 4, take 14; the gates read it: `gunkata gates ZIP --design
gunkata/levels/derezzed_chase/design`); the released rows are derezzed_chase_take23.json: the chart realised from the owner's
tapped body score (take 21) with the notes from his headset plays of takes 21 to 23 fixed (derezzed_chase_slice.py).
``GUNKATA_DEREZZED_CHASE=places`` builds the empty world.
``GUNKATA_DEREZZED_TAKE=24`` rehearses the new approaches and the low deck on take 23's clock.
"""
# Source recording: https://www.youtube.com/watch?v=m4lkg-vdsgY
# Backup link: https://www.youtube.com/watch?v=a7Wask21bew
# Backup link: https://www.youtube.com/watch?v=M4dUiBfMQVU
from dataclasses import replace
import json
import os
from math import floor
from pathlib import Path

from ..chartkit import Chart
from ..cinematic import Stage
from ..lighting import Family, Look, family_phases, stage_colours, variant
from ..places import Geo
from ..modelkit import BODY, FLAT_BLUE, PAINT_RED, Node, prop
from . import Level, static_ranges
from ..obstacle_shells import CENTRES, UNDERSIDE
from ..grid_craft import GridPalette
from ..grid_recognizer import recognizer
from .halo_places import World
from .halo_ringfall import ground
from .derezzed_chase_chart import BPM, OFFSET, SPEED, chart_for_design as _chart, time
from .derezzed_chase_dress import dress, place_art
from .derezzed_chase_dress_places import LOOKS, PlacePalette
from .derezzed_chase_entrances import add as add_entrances
from .derezzed_chase_setpieces import stage as set_pieces
from . import derezzed_chase_slice as slice_t

DATA = slice_t.load()     # Take 23 remains the default.
if slice_t.TAKE24:
    from .derezzed_chase_clearance import arrange
    DATA['enemies'] = arrange(DATA['enemies'], SPEED)
PLACES = DATA['places']

# These two close, non-firing guards are intentionally hidden by their duck bars.
DUCK_PUNCH_EXCEPTIONS = tuple(
    (gate, f'{at:.3f}', 'a hidden man is fine when he is close, never fires and is punched: the duck-punch the owner asked for by name')
    for at in (40.075, 95.95) for gate in ('S1', 'S3')
)

FINAL = slice_t.FINAL_BAR      # 51; take 20: 52, the song's last hit (103.2 s), the arcade after it
# Take 20 ends just inside the recording (105.05 s): 1.25 s in the arcade after the white.
END_SECONDS = min(time(FINAL, 2) + .3 + 2, 104.95)

PLACE_TINTS = {
    'launch': 'FF9B38', 'glass': 'FF9B38', 'span': 'FF8B45',
    'ramp': 'FF9B38', 'arena': 'C7FF38', 'club': '45E8FF',
    'city': 'FF9B38', 'viaduct': '45E8FF', 'trench': 'FF9B38', 'bridge': 'FF9B38',
}

# The closing beat (101.2-101.7 s) into the arcade: dark and saturated. It was main and fog D2EAFF with a white glow,
# a near-white band across the whole view (the owner has called out white three times); the white lining that
# closes round the eye there is drawn in the glow material, so it is cyan now too.
CLOSING = Look('2A3550', '384158', '8FE3FF')
ARCADE = Look('242533', '384158', 'BFE6FF')
FAMILY = Family(acts=(
    (0.0, LOOKS['launch']),
    *((time(p['first_bar']), LOOKS[p['key']]) for p in PLACES[1:]),
    (time(FINAL), CLOSING),
    (time(FINAL, 2), ARCADE),
), accent=CLOSING, enemy=PLACE_TINTS['launch'])


def palette_cues():
    # The bridge look waits until the return so bar 45 holds one colour.
    acts = [(92.2 if abs(start - time(46)) < .001 else start, look)
            for start, look in FAMILY.acts]
    tints = [*(PLACE_TINTS[p['key']] for p in PLACES), '944421', 'FFCA84']
    changes = [(start, look, tint) for (start, look), tint in zip(acts, tints)]
    for at in (51.2, 69.2, 92.2):
        _, base, tint = max((c for c in changes if c[0] <= at), key=lambda c: c[0])
        changes.extend(((at, variant(FAMILY, base, 'bright'), tint),
                        (at + .5, base, tint)))
    at = time(29, 3.75)
    _, base, tint = max((c for c in changes if c[0] <= at), key=lambda c: c[0])
    changes.extend(((at, Look('000000', '000000', '8FE3FF'), tint),     # lights out, glow parts stay lit: the brute is readable
                    (time(30), LOOKS['city'], PLACE_TINTS['city'])))
    # Later entries at the same instant replace earlier ones.
    by_time = {start: (look, tint) for start, look, tint in changes}
    starts = sorted(by_time)
    return tuple((start, end, by_time[start][0].main, by_time[start][0].fog,
                  by_time[start][0].glow, 0.0, by_time[start][1])
                 for start, end in zip(starts, [*starts[1:], END_SECONDS]))


def zbar(bar):
    return time(bar) * SPEED


def chart_for_design(duration):
    return _chart(duration, DATA)


def _crossings(side, at_x):
    """World z where each runner's run-in crosses |x| = at_x on this side (gaps are cut only inside the trench)."""
    for e in DATA['enemies']:
        if e['arrival'] != 'run':           # any runner, the viaduct's last one included, gets his gap
            continue
        sx, sz = e['start']
        # A run carries on a little past the stand (Run Forward_Shoot moves 5.1 m): gap the reach of that overrun too.
        x, z = e['x'] + (e['x'] - sx) * .2, e['z'] + (e['z'] - sz) * .2
        if (sx - side * at_x) * (x - side * at_x) <= 0 and abs(x - sx) > .01:     # a stand on the rim counts
            f = (side * at_x - sx) / (x - sx)
            yield sz + (z - sz) * f


def _gapped(za, zb, centres, half=.9):
    """Split [za, zb] round each gap centre."""
    cuts = sorted((c - half, c + half) for c in centres)
    for a, b in cuts:
        if b <= za or a >= zb:
            continue
        if a > za + .05:
            yield za, a
        za = max(za, b)
    if zb > za + .05:
        yield za, zb


def _balcony_span():
    """z extent of the club's 4 m balcony ring, from the raised men who run along it."""
    zs = [z for e in DATA['enemies'] if e['place'] == 'club' and e['y'] >= 3 and e.get('section') != 'slice T'
          for z in (e['z'], e['start'][1])]
    return (min(zs) - 1.2, max(zs) + 1.2) if zs else None


GALLERY_Y, GALLERY_IN, GALLERY_OUT = 3.5, 2.6, 6.5


def _riff_galleries(g, enemies):
    """Take 22: one raised gallery each side along the riff (the owner: "move the guys that I have to shoot ... above"),
    3.5 m up from |x| 2.6 to 6.5, posts on the outer edge only; the riff guards run out from under it. Its men stand
    on its inner lip (rows marked `gallery` in derezzed_chase_take22.json)."""
    men = [e for e in enemies if e.get('gallery')]
    if not men:
        return
    z0 = min(e['z'] for e in men) - 5.0
    z1 = max(e['z'] for e in men) + 3.0
    z = z0
    while z < z1 - 1e-6:
        zb = min(z + 6.0, z1)
        key = next(p['key'] for p in reversed(PLACES) if (z + zb) / 2 >= zbar(p['first_bar']))
        for side in (-1, 1):
            g.panel(f'road_{key}', (side * GALLERY_IN, side * GALLERY_OUT, GALLERY_Y - .2, GALLERY_Y, z, zb))
            g.panel(f'light_{key}', (side * GALLERY_IN, side * (GALLERY_IN + .12), GALLERY_Y - .26, GALLERY_Y + .03, z, zb))
            g.panel(f'road_{key}', (side * (GALLERY_OUT - .35), side * GALLERY_OUT, -3.0, GALLERY_Y - .2, z + 2.85, z + 3.15))
            g.panel(f'light_{key}', (side * (GALLERY_OUT - .36), side * (GALLERY_OUT - .3), .1, GALLERY_Y - .3, z + 2.95, z + 3.05))
        z = zb


def _cycle_tracks(g):
    """Take 23: what the riff's light cycles ride on (derezzed_chase_cycles.py): a lit side track each side outside the
    galleries, a lower track inside each void under the narrowed road, and a bridge over the lane for each crossing."""
    from .derezzed_chase_cycles import BELOW_Y, BRIDGE_Y, TRACK_X, rides
    z0, z1 = zbar(6) - 8, zbar(17) + 30
    for side in (-1, 1):
        for za in range(int(z0), int(z1), 12):
            key = next(p['key'] for p in reversed(PLACES) if za + 6 >= zbar(p['first_bar']))
            zb = min(za + 12, z1)
            g.panel(f'road_{key}', (side * TRACK_X[0], side * TRACK_X[1], -.12, 0, za, zb))
            g.panel(f'light_{key}', (side * TRACK_X[0], side * (TRACK_X[0] + .1), 0, .06, za, zb))
            g.panel(f'light_{key}', (side * (TRACK_X[1] - .1), side * TRACK_X[1], 0, .06, za, zb))
    for a, b in slice_t.ground_voids(DATA['enemies']):
        if b < z0 or a > z1:
            continue
        key = next(p['key'] for p in reversed(PLACES) if (a + b) / 2 >= zbar(p['first_bar']))
        for side in (-1, 1):
            g.panel(f'road_{key}', (side * 5.1, side * 6.1, BELOW_Y - .2, BELOW_Y, a, b))
            g.panel(f'light_{key}', (side * 5.1, side * 5.2, BELOW_Y, BELOW_Y + .06, a, b))
    for at, kind, side, bar in rides():
        if kind != 'bridge':
            continue
        z = at * SPEED + 22.0
        key = next(p['key'] for p in reversed(PLACES) if z >= zbar(p['first_bar']))
        g.panel(f'road_{key}', (-16, 16, BRIDGE_Y - .25, BRIDGE_Y, z - .9, z + .9))
        for edge in (-.9, .8):
            g.panel(f'light_{key}', (-16, 16, BRIDGE_Y - .32, BRIDGE_Y - .22, z + edge, z + edge + .1))


def geometry():
    """Build the road, the place silhouettes, and the enemy entrances."""
    g = Geo(SPEED)
    for p in PLACES:
        key = p['key']
        z0, z1 = zbar(p['first_bar']), zbar(p['last_bar'] + 1)
        half = p['lane_half']
        road, light = f'road_{key}', f'light_{key}'
        if slice_t.ACTIVE:
            road_pieces = slice_t.road_one_sided if slice_t.TAKE23 else slice_t.road
            for xa, xb, za, zb in road_pieces(z0, z1, half, DATA['enemies']):
                g.panel(road, (xa, xb, -.12, 0, za, zb))
        else:
            g.panel(road, (-half, half, -.12, 0, z0, z1))
        for side in (-1, 1):
            if key in ('glass', 'club', 'bridge'):
                g.panel(light, (side * (half - .16), side * half, .01, .07, z0, z1))
        if key == 'arena':
            for side in (-1, 1):
                for tier in range(3):
                    near = half + 1 + tier * 1.8
                    g.side_solid(side, near, near + 1.4, -.1, .6 + tier * .7, z0 + 1, z1 - 1, road)
                    g.panel(light, (side * near, side * (near + 1.4), .6 + tier * .7, .70 + tier * .7, z0 + 1, z1 - 1))
        elif key == 'trench':
            for side in (-1, 1):
                # The southbound rider and the preceding diagonal runner pass the old inner edge.
                near, far = half + 2, half + 2.5
                # Each zipper runner comes through a 1.75 m gap in the outer wall and, if he stands inside the
                # channel, through a gap in the low inner rim (take 15: they ran over both before).
                for za, zb in _gapped(z0, z1, _crossings(side, (near + far) / 2)):
                    g.side_solid(side, near, far, -.1, .55, za, zb, road)
                    g.panel(light, (side * near, side * far, .55, .61, za, zb))
                # The four targets rez just beyond this low rim.
                # Leave a lead-in from the viaduct and an open mouth at the bridge.
                for za, zb in _gapped(z0 + 12, z1 + 2, _crossings(side, 3.8)):
                    g.side_solid(side, 3.66, 3.94, 0, .36, za, zb, road)
                    g.panel(light, (side * 3.64, side * 3.96, .36, .40, za, zb))
                for z in range(int(z0 + 8), int(z1 + 1), 4):
                    g.panel('entrance_trim', (side * 3.62, side * 3.66, .22, .30, z, z + .6))
        elif key in ('city', 'club'):
            for side in (-1, 1):
                for i, z in enumerate(range(int(z0 + (9 if key == 'club' else 3)), int(z1), 8)):
                    h = (6 + (i % 3) * 2) if key == 'city' else 4
                    face = 8.6 if key == 'club' else 10.4
                    if slice_t.ACTIVE:
                        # Slice T: no block between the player and a wide transplanted man; the rest are gapped
                        # where a transplanted man runs through them.
                        if not slice_t.side_block_clear(DATA['enemies'], side, z, min(z + 4, z1)):
                            continue
                        for za, zb in _gapped(z, min(z + 4, z1), slice_t.gaps(DATA['enemies'], side, face, face + 2), 1.2):
                            g.side_solid(side, face, face + 2, 0, h, za, zb, road)
                        g.panel(light, (side * (face - .05), side * face, .2, h, z, z + .12))
                        continue
                    g.side_solid(side, face, face + 2, 0, h, z, min(z + 4, z1),
                                 road)
                    g.panel(light, (side * (face - .05), side * face, .2, h, z, z + .12))
        if key == 'glass':
            # Linked, low platforms extend the rim; stems ground their silhouettes.
            for side in (-1, 1):
                for z in range(int(z0 + 3), int(z1), 6):
                    g.side_solid(side, 9.5, 10.2, -1.5, .6, z, z + 1, road)
                    g.panel(light, (side * 9, side * 12, .6, .68, z - 1, z + 2))
        if key == 'span':
            # The outer edge supports the crosswalk as it reaches the ramp.
            for side in (-1, 1):
                g.panel('plate_span', (side * 5.85, side * half, -.15, 0, z0, z1))
            for side in (-1, 1):
                g.side_solid(side, 5.76, 5.9, 0, .18, z0, z1, 'plate_span')
                g.panel(light, (side * 5.76, side * 5.9, .18, .24, z0, z1))
        if key == 'arena':
            for side in (-1, 1):
                g.side_solid(side, 13, 15, 0, 4.5, z0 + 2, z1 - 2, road)
                g.panel(light, (side * 12.95, side * 13, 2, 2.1, z0 + 2, z1 - 2))
        if key == 'club':
            for side in (-1, 1):
                g.side_solid(side, 7.2, 10, 3, 3.2, z0 + 4, z1 - 3, road)
                g.panel(light, (side * 7.15, side * 7.2, 3, 3.1, z0 + 4, z1 - 3))
                g.panel(road, (side * 8.9, side * 9.3, 3.17, 5.3, z0 + 5, z1 - 5))
                deck = _balcony_span()
                for z in range(int(z0 + 6), int(z1 - 5), 6):
                    if deck and z + 2.4 > deck[0] - 1 and z < deck[1] + 1:
                        continue        # the 4 m balcony ring replaces this overhead slab
                    g.panel(road, (side * 2.8, side * 9.3, 5, 5.3, z, z + 2.4))
                    g.panel(light, (side * 2.84, side * 9.5, 4.97, 5, z, z + .14))
                if deck:
                    # Take 15: a balcony ring 4 m up; a man runs along each side from a door at its outer end.
                    g.panel(road, (side * 2.2, side * 8.9, 3.75, 4.0, deck[0], deck[1]))
                    g.panel(light, (side * 2.2, side * 8.9, 3.68, 3.75, deck[0], deck[0] + .12))
                    g.panel(light, (side * 2.2, side * 2.3, 4.0, 4.06, deck[0], deck[1]))
        if key == 'bridge':
            # A descending craft silhouette stands over the approach to the arcade.
            z = z1 - 7
            for side in (-1, 1):
                g.side_solid(side, 7, 8, 0, 7, z, z + 1.5, road)
                g.panel(light, (side * 6.95, side * 7, 1, 7, z, z + 1.5))
            g.panel(road, (-8, 8, 7, 8, z, z + 2))
            g.panel(light, (-5, 5, 6.9, 7, z, z + .1))
        if key == 'ramp':
            for z in range(int(z0 + 4), int(z1 - 2), 18):
                for side in (-1, 1):
                    g.side_solid(side, half + .4, half + .75, 0, 5, z, z + .35, road)
                    g.panel(light, (side * (half + .35), side * (half + .4), .2, 5, z, z + .35))
                    g.panel(road, (side * (half - .9), side * (half + 3), 5, 5.35, z, z + 3.5))
                    g.panel(light, (side * (half - .9), side * (half + 3), 4.89, 5, z, z + .16))
    # The overtaking light cycles ride their own lit lane just outside the road, wheels on its surface (they floated
    # before: they rode at y 3.25 over nothing).
    for bar in (18, 35):
        key = next(p['key'] for p in reversed(PLACES) if bar >= p['first_bar'])
        za = zbar(bar) - 2
        for side in (-1, 1):
            g.panel(f'road_{key}', (side * 10.1, side * 12.0, -.12, 0, za, za + 90))
            g.panel(f'light_{key}', (side * 10.1, side * 10.2, .0, .06, za, za + 90))
            g.panel(f'light_{key}', (side * 11.9, side * 12.0, .0, .06, za, za + 90))
    add_entrances(g, DATA['enemies'])
    if slice_t.ACTIVE:
        slice_t.decks(g, DATA['enemies'])
    if slice_t.TAKE22:
        _riff_galleries(g, DATA['enemies'])
    if slice_t.TAKE23:
        _cycle_tracks(g)
    if slice_t.TAKE == '19':
        from .derezzed_chase_cover import add as add_cover
        g.notes.append(('take 19 cover', add_cover(g, DATA['enemies'])))
    if slice_t.TAKE20:
        # take 20: a doorway and a cover block for every new runner from the bass entrance to the climax (not the
        # last two seconds, whose blocks would stand in the arcade's aisle)
        from .derezzed_chase_cover import add as add_cover
        g.notes.append(('take 20 cover', add_cover(g, DATA['enemies'], (35.2, 100.0), 't21' if slice_t.TAKE21 else 't20')))
    return g


def _obstacle_shell(key, kind, palette, modkit):
    """Wrap the collider with a dark casing and an illuminated approach edge."""
    root = Node(f'ShellChase{key.title()}{kind}')
    body, collar, strip = (root.shape(m) for m in (palette.hull, palette.ally, palette.trim))
    # A small depth margin keeps the collider surface behind the shell in the desk render.
    # The stock version also needs clearance for the visible Rocks mesh.
    depth = .79 if modkit else 1.0
    front = -depth / 2
    if kind == 'Sidestep':
        width = .77 if modkit else .86
        height = 4.02 if modkit else 4.14
        if slice_t.TAKE21 and modkit:
            # take 21: a 2.3 m post (still over the head, still covering all the collider a player can touch, below
            # 2.2 m), so men raised behind it stay in view through the weaves
            height = 2.3
        body.box((0, height / 2, 0), (width, height, depth))
        if slice_t.TAKE21 and modkit:
            # the 2.3 m post's collars and strip follow its height (takes 21 and later only)
            for y in (.24, height - .24):
                collar.box((0, y, front - .01), (width - .10, .19, .022))
            strip.box((0, height / 2, front - .023), (.065, height - .82, .024))
        else:
            # the released takes' fixed collars and strip (tests/fixtures/build_hashes.json)
            for y in (.24, 3.78):
                collar.box((0, y, front - .01), (width - .10, .19, .022))
            strip.box((0, 2.0, front - .023), (.065, 3.2, .024))
    else:
        underside = UNDERSIDE[kind] - .018
        width, post = (4.02, .77) if modkit else (4.5, 1.14)
        top = UNDERSIDE[kind] + .77 if modkit else max(2.46, UNDERSIDE[kind] + .77)
        body.box((0, (underside + top) / 2, 0), (width, top - underside, depth))
        for side in (-1, 1):
            x = side * (width - post) / 2
            body.box((x, underside / 2, 0), (post, underside, depth))
            collar.box((x, .20, front - .01), (post - .10, .18, .022))
            strip.box((x, underside / 2, front - .023), (.065, underside - .30, .024))
        strip.box((0, underside + .09, front - .023), (width - .20, .075, .024))
        # The collider must remain covered before the craft arrives. Outline
        # the fixed landing frame in the same light as the approaching craft.
        if kind.startswith('Limbo'):
            for side in (-1, 1):
                strip.box((side * (width / 2 - .09), underside / 2, front - .04),
                          (.12, underside, .035))
            strip.box((0, top - .10, front - .04), (width, .12, .035))
            # A segmented landing-frame face echoes the recognizer's visor and
            # panel lights, while the casing still covers the hidden collider.
            for side in (-1, 1):
                collar.box((side * width * .32, (underside + top) / 2, front - .035),
                           (width * .24, (top - underside) * .56, .03))
                strip.box((side * width * .32, (underside + top) / 2, front - .055),
                          (width * .16, .07, .025))
            strip.box((0, (underside + top) / 2, front - .055), (.13, .25, .025))
    return prop(root.name, root)


def _arriving_times(kind='Sidestep'):
    if not slice_t.TAKE22:
        return []
    gate = kind != 'Sidestep'
    return [o['t'] for o in DATA['obstacles'] if o.get('arrive') and (o['arrive'] == 'dropgate') == gate]


def _lean_arrivals(world, chart, modkit):
    """Take 22 (the owner: barriers "less just obvious blocks"): a lean post that arrives. The collider is the chart's
    static post; this moving shell covers it from half a second before contact. 'slide': it runs in along the floor
    from its own side; 'drop': it falls from 6 m; 'dropgate': a duck bar's gate that hovers 6 m over its spot and
    drops in the last 0.8 s, so the shots before it are seen under nothing. Like the flyers each rests off the lane if
    its event never comes."""
    for index, o in enumerate((o for o in DATA['obstacles'] if o.get('arrive')), 1):
        contact = o['t']
        if o['arrive'] == 'dropgate':
            _gate_arrival(world, chart, modkit, index, o)
            continue
        x = CENTRES['Left' if o['where'] == 'L' else 'Right']
        side = -1 if x < 0 else 1
        name = f'LeanArrive{index}'
        place_key = next(p['key'] for p in reversed(PLACES) if contact * SPEED >= zbar(p['first_bar']))
        pal = PlacePalette(place_key, modkit)
        dock = (x, 0, 0)
        rest = (side * 4.6, 0, 0) if o['arrive'] == 'slide' else (x, 4.0 if slice_t.TAKE23 else 6.0, 0)
        root = Node(name)
        moving = root.child(name + 'Post', at=rest)
        width, height, depth = .77, 2.3, .79
        front = -depth / 2
        moving.shape(pal.hull).box((0, height / 2, 0), (width, height, depth))
        collar, strip = moving.shape(pal.ally), moving.shape(pal.trim)
        for y in (.24, height - .24):
            collar.box((0, y, front - .01), (width - .10, .19, .022))
        strip.box((0, height / 2, front - .023), (.065, height - .82, .024))
        # a light-cycle ribbon on its trailing side, so it reads as something thrown into the lane, not a block
        strip.box((side * (width / 2 + .03), height * .45, 0), (.05, height * .9, depth * .9))
        travel = .8 if o['arrive'] == 'slide' else .45
        start = round(contact - .5 - travel, 5)
        hold = 1.2
        if slice_t.TAKE23:
            # take 23 (the owner: "half a second earlier. So I can see them moving"): it starts 0.9 s earlier or more
            # and is in place 1.0 s before contact (1.3 s for the first of a run), its move inside the forward view;
            # a dropping post falls from 4 m, not 6 (it fell from above the view)
            lead = 1.3 if o.get('first') else 1.0
            travel = 1.2 if o['arrive'] == 'slide' else .9
            start = round(contact - lead - travel, 5)
            hold = lead + .5
        # docked until the player has passed it, then back to rest (the state if its event never comes: a replay)
        moving.tween(name, [('T', rest, dock, travel), ('T', dock, dock, hold), ('T', dock, rest, .3)])
        world.stage(root, None, start, 0, contact * SPEED + .5, wake=3, until=contact + 4)
        chart.event_at(start, name)
        world.events.append((start, name))


def _gate_arrival(world, chart, modkit, index, o):
    contact = o['t']
    name = f'LeanArrive{index}'
    place_key = next(p['key'] for p in reversed(PLACES) if contact * SPEED >= zbar(p['first_bar']))
    pal = PlacePalette(place_key, modkit)
    rest, dock = (0, 9.0 if slice_t.TAKE23 else 6.0, 0), (0, 0, 0)     # take 23: hangs higher, over the gantry men's sight
    root = Node(name)
    moving = root.child(name + 'Post', at=rest)
    under = UNDERSIDE['LimboShort'] - .018
    width, post, depth = 4.02, .77, .79
    top = UNDERSIDE['LimboShort'] + .77
    front = -depth / 2
    body, collar, strip = moving.shape(pal.hull), moving.shape(pal.ally), moving.shape(pal.trim)
    body.box((0, (under + top) / 2, 0), (width, top - under, depth))
    for side in (-1, 1):
        px = side * (width - post) / 2
        body.box((px, under / 2, 0), (post, under, depth))
        collar.box((px, .20, front - .01), (post - .10, .18, .022))
        strip.box((px, under / 2, front - .023), (.065, under - .30, .024))
    strip.box((0, under + .09, front - .023), (width - .20, .075, .024))
    strip.box((0, top - .10, front - .04), (width, .12, .035))
    travel = .45
    start = round(contact - .35 - travel, 5)
    hold = 1.2
    if slice_t.TAKE23:
        # take 23 (the owner: "they just drop straight down ... You can't see them coming"): it hangs over its spot far
        # ahead and is down 2.7 s before contact (8 m ahead), so it is seen standing for the whole approach; the bar
        # inside it rises only at the end (the row is a rising obstacle), so nothing stops a shot before it is there
        travel = .9
        start = round(contact - 2.7 - travel, 5)
        hold = 2.7 + .5
    moving.tween(name, [('T', rest, dock, travel), ('T', dock, dock, hold), ('T', dock, rest, .3)])
    world.stage(root, None, start, 0, contact * SPEED + .5, wake=3, until=contact + 4)
    chart.event_at(start, name)
    world.events.append((start, name))


def obstacle_shells(beat_data, palettes, modkit):
    models, placements = {}, []
    for row in beat_data:
        z = float(row['time']) * SPEED + .5
        key = next(p['key'] for p in reversed(PLACES) if z >= zbar(p['first_bar']))
        rising = []
        if slice_t.TAKE23:
            # take 23: the rows' rising ducks and posts keep their static shells; the flyers and arriving props are theirs
            skip = [*DATA['flyers'], *_arriving_times('LimboShort'), *_arriving_times()]
            if not any(abs(float(row['time']) - t) < .03 for t in skip):
                rising = [{'type': o['type'], 'placement': 'Center' if o['type'] != 'Sidestep' else
                           ('Left' if float(o['localOffset'].split(',')[0]) < 0 else 'Right')}
                          for o in row.get('dynamicObstacles', ())]
        for obstacle in (*row['obstacles'], *rising):
            kind = obstacle['type']
            if any(abs(float(row['time']) - t) < .03 for t in _arriving_times(kind)):
                continue        # take 22: this post arrives as a prop (_lean_arrivals), which is its shell
            if (key, kind) not in models:
                models[key, kind] = _obstacle_shell(key, kind, palettes[key], modkit)
            x = CENTRES[obstacle['placement']] if kind == 'Sidestep' else 0.0
            placements.append({'name': models[key, kind]['key'], 'point': f'{x},0,{z:.6g},0,0,0,1',
                               'scale': '1,1,1'})
    return list(models.values()), placements


def build(duration, modkit=False):
    from ..places import places_only

    only = places_only() or os.environ.get('GUNKATA_DEREZZED_CHASE') == 'places'
    chart = Chart(BPM, OFFSET, duration) if only else chart_for_design(duration)
    palette = GridPalette(modkit)
    palettes = {p['key']: PlacePalette(p['key'], modkit) for p in PLACES}
    w = World(palette, chart)
    g = geometry()
    materials = {'road': palette.ally, 'light': palette.glow, 'entrance_trim': palette.line,
                 'gallery_wall': PAINT_RED if modkit else BODY}
    for key, finish in palettes.items():
        materials.update({f'road_{key}': finish.ally, f'light_{key}': finish.trim,
                          f'plate_{key}': finish.plate})
    materials.update(stand_city=FLAT_BLUE if modkit else palette.glow,
                     stand_viaduct=FLAT_BLUE if modkit else palette.glow,
                     stand_trench=FLAT_BLUE if modkit else palette.glow)
    g.models(w, materials, 'DC', 8.0)
    # Takes 17 and T keep take 16's set pieces where take 16 put them (placed from take 16's rows); take 17 leaves out
    # the ones that covered the view or marked men who are gone (slice_t.SKIP_PIECES).
    pieces_from = json.loads(Path(__file__).with_name('derezzed_chase_anchors.json').read_text())['enemies'] \
        if slice_t.ACTIVE else DATA['enemies']
    arcade = [] if only else set_pieces(w, duration, pieces_from, slice_t.SKIP_PIECES)
    if slice_t.TAKE24 and not only:
        from .derezzed_chase_clearance import reveal
        reveal(w)
    phases = family_phases(FAMILY, duration)
    colors, lighting = stage_colours(FAMILY, phases)
    art = w.art()
    art['propsDictionary'].extend(arcade)
    kits = place_art(art, palettes, PLACES, zbar)
    if not only:
        models, placements = obstacle_shells(chart.beat_data(), palettes, modkit)
        art['propsDictionary'].extend(models)
        art['staticCullingRanges'].extend(static_ranges(placements))
    stage = Stage(colors=colors, art=art, events=tuple(sorted(w.events)), lighting=lighting,
                  geometry=ground(duration, [(zbar(10), zbar(14)), *(slice_t.ground_voids(DATA['enemies']) if slice_t.ACTIVE else ())],
                                  # take 20: the collider floor is cut out over the lower decks, as Halo's over its pit,
                                  # so the men below the road can be shot (tools/check_line_of_fire.py)
                                  **({'cut': slice_t.ground_voids(DATA['enemies'])} if slice_t.TAKE20 else {})),
                  obstacle_set='Hidden' if modkit else 'Rocks', enemy_color=FAMILY.enemy,
                  palette_cues=palette_cues())
    if not only:
        stage = dress(stage, palette, chart, duration, PLACES, kits)
        # Each craft rests in the sky if its event is missed. Its approach
        # reaches the road 0.3 seconds before the duck.
        flyers = World(palette, chart)
        # take 21: the flyers land on the score's ducks (the design's `flyers`, in seconds)
        landings = DATA['flyers'] if slice_t.TAKE21 else [time(bar) for bar in (20, 33, 34, 48)]
        for index, landing in enumerate(landings, 1):
            bar = next(b for b in range(FINAL, 0, -1) if time(b) <= landing + 1e-6)
            # take 23: down 1.35 s before contact when it opens a run of obstacles, 1.05 s otherwise
            prior = max((o['t'] for o in DATA['obstacles'] if o['t'] < landing - .05), default=-9.0)
            lead23 = 1.35 if landing - prior > 1.5 else 1.05
            start = landing - (lead23 + 2.01 if slice_t.TAKE23 else 2.2)
            if slice_t.TAKE21:
                start = round(start, 5)     # the chart rounds its event times: one time, one event (not two)
            name = f'FlyerLanding{index}'
            root = Node(name)
            place_key = next(p['key'] for p in reversed(PLACES) if bar >= p['first_bar'])
            craft_palette = PlacePalette(place_key, modkit)
            craft_palette.line, craft_palette.hot = craft_palette.trim, craft_palette.signal
            sky = (0, 40, 30) if slice_t.TAKE23 else (4.5, 5, 12)     # take 23: out of sight above until it comes
            moving = root.child(name + 'Approach', at=sky)       # rests high overhead: landed only when its event comes
            # take 23: the ship rides 2 m higher over its gate frame, so the men beyond are seen under it
            hull = moving.child(name + 'ScaledHull', at=(0, 2.0, 0) if slice_t.TAKE23 else (0, 0, 0), scale=(.25, .53, .25))
            hull.add(recognizer(craft_palette, name + 'Hull'))
            # The lower sill is part of the moving craft, over the hidden collider.
            moving.shape(craft_palette.hull).box((0, 1.76, 0), (4.02, .77, .75))
            for side in (-1, 1):
                moving.shape(craft_palette.hull).box((side * 1.625, .69, 0), (.77, 1.38, .75))
            light = moving.shape(craft_palette.line)
            light.box((0, 1.48, -.40), (3.85, .12, .04))
            light.box((0, 2.06, -.40), (3.85, .12, .04))
            for side in (-1, 1):
                light.box((side * 1.82, .72, -.40), (.12, 1.36, .04))
            # Touch down 0.3 s before the duck and remain there as the player passes.
            if slice_t.TAKE23:
                # take 23 (the owner: "they just drop straight down ... right above you"): it comes in from far down
                # the lane, flying at him over the road, and is down 1.05-1.35 s before contact, the bar rising in it
                # it flies over the men standing beyond its spot (legs 3.5 m up until the last half second)
                far, near = (0, 7.0, 30.0), (0, 3.5, 7.0)
                moving.tween(name, [('T', sky, far, .01), ('T', far, near, 1.5), ('T', near, (0, 0, 0), .5),
                                    ('T', (0, 0, 0), (0, 0, 0), lead23 + .5), ('T', (0, 0, 0), (0, 5, 0), .5), ('T', (0, 5, 0), sky, .9)])
            else:
                moving.tween(name, [('T', sky, (0, 0, 0), 1.9), ('T', (0, 0, 0), (0, 0, 0), 1.9), ('T', (0, 0, 0), (0, 5, 0), .5), ('T', (0, 5, 0), sky, .9)])
            flyers.stage(root, None, start, 0, landing * SPEED + .5, wake=3, until=landing + 5)
            chart.event_at(start, name)
            flyers.events.append((start, name))
            if slice_t.TAKE23:
                # take 23: as its gate frame touches down the ship climbs away to the left, so the men beyond the frame are seen
                # (its rest, if this never comes, is on the frame; it is back on the frame after the frame has gone)
                lift = name + 'Climb'
                at = round(start + 1.81, 5)
                hull.tween(lift, [('T', (0, 2.0, 0), (-14.0, 9.0, 6.0), .9), ('T', (-14.0, 9.0, 6.0), (-40.0, 40.0, 30.0), .9),
                                  ('T', (-40.0, 40.0, 30.0), (0, 2.0, 0), .01)])
                chart.event_at(at, lift)
                flyers.events.append((at, lift))
        if slice_t.TAKE22:
            _lean_arrivals(flyers, chart, modkit)
        if slice_t.TAKE23:
            from .derezzed_chase_cycles import stage as ride_cycles
            riff = {}
            for e in sorted(DATA['enemies'], key=lambda e: e['t']):
                if e.get('run_tag', '').startswith('riff') and e['bar'] not in riff:
                    riff[e['bar']] = (*e['start'], e['appear'])
            ride_cycles(flyers, modkit, slice_t.ground_voids(DATA['enemies']), riff)
        extra = flyers.art()
        art = dict(stage.art)
        for key in ('propsDictionary', 'dynamicCullingRanges'):
            art[key] = [*art[key], *extra[key]]
        stage = replace(stage, art=art, events=tuple(sorted((*stage.events, *flyers.events))))
        # The whiteout covers the transition into the arcade's culling slice.
        # Retire the road scenery before its last door frames can reach the aisle.
        last = floor(time(FINAL, 2) * SPEED / 16) - (0 if slice_t.TAKE20 else 1)
        road = []
        for group in stage.art['staticCullingRanges']:
            first, end = map(int, group['range'].split(','))
            if first <= last:
                road.append({**group, 'range': f'{first},{min(end, last)}'})
        stage = replace(stage, art={**stage.art, 'staticCullingRanges': road})
    return chart, phases, stage


LEVEL = Level(
    key='derezzed_chase',
    title='Derezzed - Grid Pursuit',            # the library's title: the slug stays derezzed-grid-pursuit
    version='4.0.0',                            # 4.0.0: the chase replaces the 3.x grid level
    artist='Daft Punk',
    builder=build,
    enemy_set='Robots',
    modkit_enemy_set='Programs',
    ends=END_SECONDS,
    briefing=(33, 'A ground-level grid chase from the launch deck to the arcade.'),
    packs=('gunkata.programs',),
    palette_cues=palette_cues(),
    checks_allow=(
        ('replay', 'GridArcade/GridArcadeHall', 'The hall rests collapsed on the bridge approach and stays '
         'open from the whiteout through the final image.'),
    ),
)
