"""Which take of the chase builds, and the world each take's rows need.

Take 23 (the default, the release 4.0.0) is the chart realised from the owner's tapped body score, with the notes
from four headset plays fixed (see the take comments below). Its rows are derezzed_chase_take23.json; take 16's rows
(derezzed_chase_anchors.json) still supply the set pieces' anchors.

GUNKATA_DEREZZED_TAKE=16 to 22 builds an earlier take where its rows are in this folder (takes 18 to 22 are kept out
of the public repository: takes 17 to 19 carried passages transplanted from the game's own levels, which stay on the
player's disk); GUNKATA_DEREZZED_SLICE=T the unfinessed slice test T. Transplanted rows carry section 'slice T', and
the place is made to fit them: decks under the men who run in raised or sunken, the visible ground dropped away and
the road narrowed where a man stands below it, and the side blocks gapped where a man runs through them.
"""
import os
from pathlib import Path

TAKE = 'T' if os.environ.get('GUNKATA_DEREZZED_SLICE') == 'T' else os.environ.get('GUNKATA_DEREZZED_TAKE', '23')
ACTIVE = TAKE != '16'
# Take 16's rows and take 23's (the release, 4.0.0) are in every copy of this folder; takes 18 to 22 only in the
# working copy. The raw slice T and the rejected take 17 are working files outside the repository
# (local-data/derezzed_chase/, git-ignored): their switches work only where those exist.
_HERE = Path(__file__).parent
_LOCAL = _HERE.parent.parent / 'local-data' / 'derezzed_chase'
ANCHORS = {'16': _HERE / 'derezzed_chase_anchors.json', 'T': _LOCAL / 'derezzed_chase_slice_t.json',
           '17': _LOCAL / 'derezzed_chase_take17.json', '18': _HERE / 'derezzed_chase_take18.json',
           '20': _HERE / 'derezzed_chase_take20.json', '21': _HERE / 'derezzed_chase_take21.json',
           '22': _HERE / 'derezzed_chase_take22.json', '23': _HERE / 'derezzed_chase_take23.json',
           '24': _HERE / 'derezzed_chase_take23.json'}.get(TAKE, _HERE / 'derezzed_chase_take19.json')
# Take 20 (GUNKATA_DEREZZED_TAKE=20, working title "Derezzed Chase (take 20)"): bars 1-17 as take 19, bars 18 to the
# end remapped to the music after the owner's first play (local-scenes/chase/take20/compose20.py writes the rows).
# It also carries the two scenery fixes the loading build "DZ candidate" proved in the headset, made in the source:
# every scenery prop's object name equals its unique key, and no event fires more often than it has listeners
# (the glass rim's rez beams each get their own event). tools/check_scenery_ids.py fails a build that breaks either.
# Take 21 (GUNKATA_DEREZZED_TAKE=21, working title "Derezzed take 21"): take 20's world and fixes, the whole chart
# realised from the owner's body score v2 (local-scenes/chase/take21/compose21.py writes the rows). Everything take 20
# does applies to it too.
# Take 22 (GUNKATA_DEREZZED_TAKE=22, working title "Derezzed take 22"): take 21 with the owner's notes from his first
# play of it fixed (local-scenes/chase/take22/compose22.py writes the rows): the riff restaged as a ladder on raised
# galleries, punch targets ending in front of him, no shot target behind a runner, pillar pairs a body can cross,
# more dodges late. Everything take 21 does applies to it too.
# Take 23 (GUNKATA_DEREZZED_TAKE=23, working title "Derezzed take 23"): take 22 with the owner's notes from his four
# plays of it fixed (local-scenes/chase/take23/compose23.py writes the rows): flyers come in low along the lane from
# ahead, the drop gates are down 2.7 s before contact (their bars rise only at the end), the arriving posts move
# earlier, light cycles ride by on every statement of the riff (derezzed_chase_cycles.py), the riff's guards change
# vehicle statement by statement and its rows alternate between the galleries and the deck below the lane.
# The rehearsal uses take 23's backdrop, including the original voids for distant scenery.
TAKE24 = TAKE == '24'
TAKE23 = TAKE24 or TAKE == '23'
TAKE22 = TAKE23 or TAKE == '22'
TAKE21 = TAKE22 or TAKE == '21'
TAKE20 = TAKE21 or TAKE == '20'
# The level's last bar: take 20's climax runs to the song's final hit (bar 52, 103.2 s), the arcade after it.
FINAL_BAR = 52 if TAKE20 else 51
# Take 17: take 16's set pieces that stood in the centre of the view as transplanted men arrived (PistonGate at 45.5 s,
# Interdictors at 53.5 s) or marked take 16 men who are no longer there (decks, rez beams) are left out.
SKIP_PIECES = ('PistonGate', 'Interdictors', 'InterdictorDeck', 'RezBeams') if TAKE == '17' else ()
# GUNKATA_DEREZZED_FALLBACK=1 (default off; take 19 only): tonight's fallback, the release level with take 16's ending.
# Take 19's rows before bar 45 (89.2 s, the door fix and the 75.95 guard included) and take 16's rows from there on;
# with no transplanted rows left the ending's decks, voids and cover are not built, as in take 16.
FALLBACK = TAKE == '19' and os.environ.get('GUNKATA_DEREZZED_FALLBACK') == '1'
ENDING = 89.2
ROAD_NARROW = 1.3        # half-width of the road where a man stands below it, so the player sees down past its edge
# (1.6 until 4.0.0 tonight: with the lower-deck men brought in to 3.5 m the wider road hid their legs)


def _rows(enemies):
    # slice T's transplanted rows, and take 20's men on a lower deck or a gantry (rows marked `deck`)
    return [e for e in enemies if e.get('section') == 'slice T' or e.get('deck')]


def _span(e, pad):
    zs = (e['z'], e['start'][1])
    return min(zs) - pad, max(zs) + pad


def sunken_spans(enemies):
    """World z spans where a transplanted man stands below the road, from where the player first looks down at him."""
    return [(min(e['z'], e['start'][1]) - 12, max(e['z'], e['start'][1]) + 2) for e in _rows(enemies) if e['y'] < -.5]


def ground_voids(enemies):
    """Drop the visible ground away under the sunken decks (it would hide the men standing on them)."""
    spans = sorted(sunken_spans(enemies))
    merged = []
    for a, b in spans:
        if merged and a <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(merged[-1][1], b))
        else:
            merged.append((a, b))
    return merged


_CACHE = {}


def load():
    """The rows the level builds: the take's file, or for the fallback take 19 before the ending and take 16 after."""
    import json
    data = json.loads(Path(ANCHORS).read_text())
    if not FALLBACK:
        return data
    take16 = json.loads((_HERE / 'derezzed_chase_anchors.json').read_text())
    enemies = [e for e in data['enemies'] if e['t'] < ENDING] + [e for e in take16['enemies'] if e['t'] >= ENDING]
    # the places are the same in both takes but for their anchor lists: keep the anchors the merged rows stand on
    places = [{**p, 'anchors': list(dict.fromkeys(e['anchor'] for e in enemies if e['place'] == p['key']))}
              for p in data['places']]
    return {'places': places,
            'enemies': enemies,
            'obstacles': [o for o in data['obstacles'] if o['t'] < ENDING] + [o for o in take16['obstacles'] if o['t'] >= ENDING],
            'allowed_crowding': [t for t in data.get('allowed_crowding', ()) if t < ENDING]}


def voids():
    """ground_voids() of the slice T anchors, for the dressing (which is built without the enemy rows)."""
    if not ACTIVE:
        return []
    if 'v' not in _CACHE:
        _CACHE['v'] = ground_voids(load()['enemies'])
    return _CACHE['v']


def dress_clear(side, z0, z1):
    """For the dressing: False where a side piece would stand between the player and a wide transplanted man."""
    if not ACTIVE:
        return True
    if 'e' not in _CACHE:
        _CACHE['e'] = load()['enemies']
    return side_block_clear(_CACHE['e'], side, z0, z1)


def crossing_clear(side, a, b, z0, z1):
    """For the dressing (take 17): False where a transplanted runner crosses or stands in a <= |x| <= b on this side
    between z0 and z1 (a wall there would be run through)."""
    if TAKE != '17':
        return True
    if 'e' not in _CACHE:
        _CACHE['e'] = load()['enemies']
    return not any(z0 - 1 <= z <= z1 + 1 for z in gaps(_CACHE['e'], side, a, b))


def in_void(za, zb):
    return any(a < zb and za < b for a, b in voids())


def side_block_clear(enemies, side, z0, z1):
    """A side block (club walls, city towers) must not stand between the player and a wide transplanted man."""
    return not any(side * e['x'] >= 6 and z0 <= e['z'] + 1 and z1 >= e['z'] - 14 for e in _rows(enemies))


def road(z0, z1, half, enemies):
    """Road panels (x0, x1, za, zb) for a place: narrowed to ROAD_NARROW where a man stands below it."""
    cuts = sorted((max(a, z0), min(b, z1)) for a, b in ground_voids(enemies) if b > z0 and a < z1)
    pieces, z = [], z0
    for a, b in cuts:
        if a > z:
            pieces.append((-half, half, z, a))
        pieces.append((-ROAD_NARROW, ROAD_NARROW, a, b))
        z = max(z, b)
    if z < z1:
        pieces.append((-half, half, z, z1))
    return pieces


def road_one_sided(z0, z1, half, enemies):
    """Take 23: road panels narrowed to ROAD_NARROW only on the side a man stands below it (the riff's guards run in
    on the other side's road)."""
    cuts = []
    for e in _rows(enemies):
        if e['y'] < -.5:
            a, b = min(e['z'], e['start'][1]) - 12, max(e['z'], e['start'][1]) + 2
            if b > z0 and a < z1:
                cuts.append((max(a, z0), min(b, z1), -1 if e['x'] < 0 else 1))
    marks = sorted({z0, z1, *(c[0] for c in cuts), *(c[1] for c in cuts)})
    pieces = []
    for za, zb in zip(marks, marks[1:]):
        if zb - za < 1e-6:
            continue
        sides = {s for a, b, s in cuts if a < zb and za < b}
        left = -ROAD_NARROW if -1 in sides else -half
        right = ROAD_NARROW if 1 in sides else half
        pieces.append((left, right, za, zb))
    return pieces


def gaps(enemies, side, a, b):
    """World z centres where a transplanted runner crosses, or stands inside, the band a <= |x| <= b on one side."""
    out = []
    for e in _rows(enemies):
        if abs(e['y']) > .5:
            continue
        x, z = e['x'], e['z']
        sx, sz = e['start']
        if side * x >= a - .6 and side * x <= b + .6:
            out.append(z)
        for at in (a, b):
            if (sx - side * at) * (x - side * at) < 0:
                f = (side * at - sx) / (x - sx)
                out.append(sz + (z - sz) * f)
    return out


def decks(g, enemies):
    """A deck under each raised or sunken transplanted man, along his run, lit on its lane edge."""
    spans = ground_voids(enemies)
    for e in _rows(enemies):
        y = e['y']
        if abs(y) <= .5:
            # a man at road level over the dropped ground gets a floor plate along his run (the source's floor)
            x, z = e['x'], e['z']
            sx, sz = e['start']
            za, zb = min(z, sz) - 1, max(z, sz) + 1
            if abs(x) > ROAD_NARROW - .2 and any(a < zb and za < b for a, b in spans):
                place = e['place']
                # a landing pad where he stops (a full-length deck would hide the sunken men's sight lines)
                x0, x1 = x - .45, x + .45
                za, zb = z - .5, z + .5
                g.panel(f'road_{place}', (x0, x1, -.12, 0, za, zb))
                g.panel(f'light_{place}', (x0, x1, 0, .02, za, za + .1))
            continue
        place = e['place']
        material, light = f'road_{place}', f'light_{place}'
        x, z = e['x'], e['z']
        sx, sz = e['start']
        side = -1 if x < 0 else (1 if x > 0 else 0)
        za, zb = min(z, sz) - 1.2, max(z, sz) + 1.2
        if y > 0:
            za = z - .35                # no lip in front of him: his whole body shows over the deck's edge
            if TAKE in ('17', '18', '19'):
                # takes 17 to 19: the deck ends just behind his run, so it never reaches in front of the next man along
                # the gantry (body 60 % at 83.7 and 84.7 behind the deck of the pair before)
                zb = max(z, sz) + .3
        if y < 0:
            # A sunken landing beside the narrowed road: from 0.3 m outside the road edge outward.
            inner = max(ROAD_NARROW + .3, abs(x) - 1.4)
            x0, x1 = side * inner, side * (abs(x) + 2.2)
            g.panel(material, (x0, x1, y - .2, y, za, zb))
            g.panel(light, (x0, x0 + side * .12, y, y + .06, za, zb))
            # its retaining wall under the road edge, so the deck reads as a lower level, not a floating slab
            g.panel(material, (side * (ROAD_NARROW + .02), side * (ROAD_NARROW + .25), y, -.12, za, zb))
            continue
        # A raised deck (a gantry over the lane when he runs along the centre); posts stand outside the lane.
        x0, x1 = min(x, sx) - .8, max(x, sx) + .8
        posts = [(-1 if px < 0 or (px == 0 and i == 0) else 1) * max(abs(px), 1.5) for i, px in enumerate((x0, x1))]
        x0, x1 = min(x0, *posts), max(x1, *posts)
        g.panel(material, (x0, x1, y - .22, y, za, zb))
        g.panel(light, (x0, x1, y - .3, y - .22, za, za + .14))
        # no posts: any post stood in another man's sight line (a gantry hung from the skyline, like the glass rim's)
