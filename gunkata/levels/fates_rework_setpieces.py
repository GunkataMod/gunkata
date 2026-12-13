"""Timed stand-ins for the set-piece inventory."""
import csv
import re
from dataclasses import dataclass

from ..modelkit import Node, euler
from .fates_palette import AWAY
from .fates_rework import DESIGN


@dataclass(frozen=True)
class StandIn:
    outline: str
    material: str
    size: tuple
    position: tuple                # x, height, metres ahead of the cue
    motion: str


# Silhouettes face the lane camera. The openings, platforms and machinery sit
# above the play space, including during the widest swings of the two gantries.
STAND_INS = {
    'Red laser gates': StandIn('arch', 'laser', (2.8, 1.6), (0, 5, 13), 'open'),
    'Generator shaft and catwalk tiers': StandIn('stairs', 'steel', (2.7, 1.7), (-4.6, 5.8, 14), 'rise'),
    'Kick-pulsed light columns': StandIn('columns', 'pale', (1.8, 2.2), (3.7, 5.7, 13), 'pulse'),
    'Deep patrols': StandIn('columns', 'blue', (1.9, .7), (-4.5, 5, 12), 'sweep'),
    'Cargo lifts': StandIn('deck', 'gold', (2, 1.4), (None, 5.5, 11), 'rise'),
    'Rolling destroyers': StandIn('ring', 'ember', (1.7, 1.7), (None, 5.5, 11), 'roll'),
    'Blast door and round pit': StandIn('ring', 'red', (2.7, 2.7), (0, 6.6, 15), 'open'),
    'Sea gallery': StandIn('arch', 'blue', (3, 1.7), (-2.5, 5.8, 16), 'rise'),
    'Sea-floor lifts': StandIn('deck', 'navy', (1.8, 1.1), (None, 5.4, 10), 'rise'),
    'Bubbles': StandIn('bubbles', 'pale', (1.8, 1.7), (1.9, 5.2, 14), 'rise'),
    'Fish schools': StandIn('shoal', 'blue', (2, 1.2), (-3.6, 5.7, 12), 'sweep'),
    'Submersibles': StandIn('hull', 'gold', (2.7, .85), (3.7, 5.7, 14), 'sweep'),
    'The hunt: great fish and monster': StandIn('fish', 'blue', (3.2, 1.65), (-3.6, 4, 13), 'sweep'),
    'City terraces': StandIn('stairs', 'bone', (2.3, 1.4), (-4.5, 6.1, 13), 'open'),
    'Beat-timed shoals': StandIn('shoal', 'pale', (1.5, 1.3), (3.4, 5.7, 12), 'sweep'),
    'Dock hatch': StandIn('hatch', 'navy', (2, 1.6), (-4.4, 6.1, 14), 'open'),
    'Lava causeway and works': StandIn('arch', 'ember', (3.4, 1.6), (0, 6.3, 14.5), 'rise'),
    'First gantry fall': StandIn('beam', 'red', (3.6, 1.5), (-5.0, 5.9, 13.5), 'fall'),
    'Lava river flow': StandIn('wave', 'lava', (2.5, .65), (4.8, 3.8, 13), 'sweep'),
    'Lava fountains': StandIn('jet', 'ember', (1.5, 1.7), (4.8, 6.2, 14), 'rise'),
    'White-out accent': StandIn('flash', 'pale', (1.1, 1.05), (1.8, 4.4, 12), 'pulse'),
    'Cranes lowering machines': StandIn('beam', 'gold', (2.3, 1.55), (None, 6.4, 13), 'lower'),
    'Volcano eruptions': StandIn('cone', 'ember', (2.4, 1.7), (-4.9, 5.6, 13.5), 'pulse'),
    'Shield platforms': StandIn('deck', 'gold', (2.3, .8), (None, 5.4, 12), 'rise'),
    'Dipping booms': StandIn('beam', 'gold', (2.5, 1.1), (4.1, 5.9, 12), 'open'),
    'Cargo rafts': StandIn('deck', 'red', (1.9, .8), (None, 5.2, 12.5), 'sweep'),
    'Breakaway barge': StandIn('hull', 'ember', (2.7, .85), (None, 5.6, 13), 'fall'),
    'Lava skimmers': StandIn('wave', 'ember', (1.7, .75), (None, 7.6, 12.5), 'sweep'),
    'Control tower and folding rank': StandIn('tower', 'steel', (1.7, 4.4), (5.3, 6.7, 14), 'fall'),
    'Ash sky flashes': StandIn('flash', 'pale', (2.2, 1.3), (-3.4, 6, 14), 'pulse'),
    'Second gantry fall': StandIn('beam', 'gold', (3.1, 1.5), (3.6, 6, 12.5), 'fall'),
    'Ember storm': StandIn('shoal', 'ember', (2.25, 1.8), (-4.4, 6.3, 14.5), 'sweep'),
    'Facility blocks and landmarks': StandIn('stairs', 'steel', (2.55, 1.9), (-4.7, 5.8, 13.5), 'open'),
    'Helmet seal and black ending': StandIn('hatch', 'laser', (1.4, .9), (0, 3.7, 10), 'pulse'),
}

OUTLINES = {
    'arch': [(-.5, -.5), (-.5, .32), (-.33, .5), (.33, .5), (.5, .32), (.5, -.5),
             (.32, -.5), (.32, .23), (-.32, .23), (-.32, -.5)],
    'stairs': [(-.5, -.5), (.5, -.5), (.5, -.16), (.17, -.16), (.17, .17), (-.16, .17),
               (-.16, .5), (-.5, .5)],
    'deck': [(-.5, .18), (.5, .18), (.29, -.15), (.1, -.15), (.1, -.5), (-.1, -.5),
             (-.1, -.15), (-.29, -.15)],
    'hull': [(-.5, 0), (-.32, .29), (-.14, .29), (-.10, .5), (.13, .5), (.2, .29), (.37, .29),
             (.5, -.02), (.33, -.38), (-.36, -.38)],
    'fish': [(-.5, .44), (-.5, -.44), (-.24, -.14), (.06, -.37), (.34, -.25), (.5, 0),
             (.31, .28), (.06, .38), (-.24, .14)],
    'hatch': [(-.5, -.33), (-.26, -.5), (.26, -.5), (.5, -.33), (.5, .33), (.26, .5),
              (-.26, .5), (-.5, .33), (-.5, .12), (.13, 0), (-.5, -.1)],
    'beam': [(-.5, .5), (.5, .5), (.5, .2), (-.15, .2), (-.15, -.5), (-.34, -.5), (-.34, .2), (-.5, .2)],
    'wave': [(-.5, -.5), (-.19, .08), (.05, -.04), (.3, .5), (.5, .44), (.27, -.26), (.04, -.18), (-.18, -.5)],
    'jet': [(-.5, -.5), (-.22, .06), (-.33, .34), (-.13, .24), (0, .5), (.12, .17),
            (.34, .32), (.24, .01), (.5, -.5)],
    'flash': [(-.5, 0), (-.12, .12), (0, .5), (.12, .12), (.5, 0), (.12, -.12), (0, -.5), (-.12, -.12)],
    'cone': [(-.5, -.5), (-.2, .48), (.2, .48), (.5, -.5), (.23, -.33), (0, -.5), (-.23, -.33)],
    'tower': [(-.37, -.5), (-.25, .2), (-.5, .2), (-.5, .34), (-.1, .34), (0, .5), (.1, .34),
              (.5, .34), (.5, .2), (.25, .2), (.37, -.5)],
}

REFERENCE = re.compile(r'(\d+)\.([\d.]+)(?:-(\d+))? (.+)')
# V4 moved these shots after the inventory was written. Keep the unrelated
# scenery cues on their original beats and link them to the new shot rows.
V4_LINKS = {
    'Blast door and round pit': '48.1 brute shot',
    'Fish schools': '53.1.5 elite shot',
    'Submersibles': '53.1.5 elite shot',
    'Dock hatch': '84.3 grunt shot',
    'First gantry fall': '85.1 jackal punch; 85.3.5 grunt shot',
    'White-out accent': '85.1 jackal punch; 85.3.5 grunt shot',
    'Ember storm': '113.4 pillar dodge; 117.1 shot; 117.2 shot; 117.3.25 shot; 117.4.25 shot',
    'Facility blocks and landmarks': '117.1-2 elite shots; 117.3.25 elite shot; 117.4.25 elite shot',
}


# Take 5: the chart is v5 + the take-5 revision. Set pieces keep their musical beats; only the links a builder reads
# stay (the hunt's strike on the R4 guards, the second gantry's contact). Every other cue is scenery on its beat.
TAKE5_LINKS = {
    'The hunt: great fish and monster': '65.1 jackal punch',
    'Second gantry fall': '113.4 pillar dodge',
    'Ember storm': '113.4 pillar dodge',
}


def read_cues():
    with (DESIGN / 'SETPIECES.csv').open(encoding='utf-8', newline='') as inventory:
        cues = list(csv.DictReader(inventory))
    for cue in cues:
        name = cue['name']
        cue['affects_chart'] = TAKE5_LINKS.get(name, 'none')
        if name == 'Dock hatch':
            cue.update(bar_beat='84.3', seconds='136.38')
    return cues


def cue_time(chart, cue):
    bar, beat = map(int, cue['bar_beat'].split('.'))
    return chart.time(chart.bar(bar, beat))


def linked_actions(cue, rows):
    """Resolve every beat and action promised by the inventory against the chart source."""
    matches = []
    if cue['affects_chart'] == 'none':
        return matches
    for reference in cue['affects_chart'].split('; '):
        bar, lo, hi, action = REFERENCE.fullmatch(reference).groups()
        for beat in range(int(lo), int(hi) + 1) if hi else (float(lo),):
            candidates = [row for row in rows if row['bar'] == int(bar) and row['beat'] == beat]
            expected = action.split()
            matched = [row for row in candidates if
                       (row['kind'] == 'obstacle' and row['what'] in expected and 'dodge' in expected)
                       or (row['kind'] == 'enemy'
                           and ('runner' not in expected or row['arrival'] == 'run')
                           and ('punch' not in expected or row['role'] == 'punch')
                           and (not {'shot', 'shots'}.intersection(expected) or row['role'] == 'shoot')
                           and all(word == row['what'] for word in expected if word in ('grunt', 'elite', 'jackal', 'brute'))
                           and ('ledge' not in expected or row['y'] > 0))]
            if not matched:
                raise ValueError(f"{cue['name']}: expected a chart action for {bar}:{beat} {action}")
            matches.extend(matched[:1])
    return matches


def draw_stand_in(node, palette, spec):
    shape = node.shape(getattr(palette, spec.material))
    w, h = spec.size
    if spec.outline == 'ring':
        for i in range(8):
            shape.box((0, .39 * h, 0), (.38 * w, .13 * h, .22),
                      rot=euler(z=45 * i))
    elif spec.outline == 'columns':
        for i, height in enumerate((.64, 1, .81)):
            shape.box(((i - 1) * .35 * w, (height - 1) * h / 2, 0), (.23 * w, height * h, .26))
    elif spec.outline in ('bubbles', 'shoal'):
        for x, y, scale in ((-.34, -.24, .48), (0, .33, .62), (.35, -.02, .35)):
            shape.dome((x * w, y * h, 0), (w * scale * .25, h * scale * .42, .16), sides=6, bands=3)
    else:
        shape.profile([(x * w, y * h) for x, y in OUTLINES[spec.outline]], -.12, .12, axis='z')


def stage_stand_in(world, name, signal, at, spec, source=None, motion_seconds=None):
    x, y, ahead = spec.position
    if x is None:
        x = 3.65 if source is None or source['start_x'] >= source['x'] else -3.65
    root = Node(name, at=AWAY)
    draw_stand_in(root, world.p, spec)
    home = (0, 0, 0)
    start = {'rise': (0, -.6, 0), 'lower': (0, .9, 0), 'sweep': (-.95, 0, 0)}.get(spec.motion, home)
    end = {'sweep': (.95, 0, 0), 'lower': (0, -.35, 0)}.get(spec.motion, home)
    script = [('T', AWAY, start, .01)]
    if spec.motion in ('fall', 'open', 'roll'):
        angle = {'fall': -68 if x > 0 else 68, 'open': 70, 'roll': -130}[spec.motion]
        rotation = (0, angle, 0) if spec.motion == 'open' else (0, 0, angle)
        script.append(('R', home, rotation, motion_seconds or .65))
    elif spec.motion == 'pulse':
        full = (1, 1, 1)
        script.extend([('S', full, (1.28, 1.28, 1), .22), ('S', (1.28, 1.28, 1), full, .3)])
    else:
        script.append(('T', start, end, .65))
    script.extend([('W', .24), ('T', end, AWAY, .01)])
    if spec.motion in ('fall', 'open', 'roll'):
        script.append(('R', rotation, home, .01))
    root.tween(signal, script)
    world.stage(root, signal, at, x, at * 3 + ahead, y=y, wake=1, until=at + 2.5)


def add_setpieces(world, chart, design):
    for index, cue in enumerate(read_cues(), 1):
        name = cue['name']
        signal = f'FatesReworkCue{index:02d}'
        at = cue_time(chart, cue)
        actions = linked_actions(cue, design.rows)
        spec = STAND_INS[name]
        duration = None
        if name == 'Second gantry fall':
            contact = actions[0]
            duration = chart.time(chart.bar(contact['bar'], contact['beat'])) - at
        stage_stand_in(world, name, signal, at, spec, actions[0] if actions else None, duration)
        if name == 'The hunt: great fish and monster':
            guard = actions[0]
            attack = chart.time(chart.bar(guard['bar'], guard['beat']))
            stage_stand_in(world, name + ' (strike)', signal + 'Strike', attack,
                           StandIn('fish', 'red', (3.5, 1.8), (None, 5.3, 13), 'sweep'), guard)


def helmet_on_player(world, seal, start, z_eye):
    """Take 13: the ending shuts ON the player.

    The helmet of the registered ending (fates_finale.crown and mask_half, used unchanged) comes down from `start` and
    settles astride the causeway with its open mouth facing the player: its brow and lenses overhead, the two halves of
    the jaw swung wide either side of the lane (inner edges 3.7 m out). The player runs in under the brow; on the last
    cry (`seal`) the jaws swing shut and meet 1.0 m in front of his eyes, filling the view from knee to above the eye,
    and a black lining closes round him. Nothing crosses the lane before the seal (the open jaws are 3.7 m out; at 0.4 s
    before the seal their inner tips are 1.2 m out and 0.8 m ahead of him). At rest (if no event fires) the helmet is away,
    out of sight, as in the registered ending; every part returns to rest 0.12 s after the seal, inside the black lining and before he reaches the shut jaws. Node and
    event names are the registered ending's (its check allowances and the tests read them).
    `z_eye`: the player's eye at the seal (the stage's origin)."""
    from .fates_finale import R, crown, mask_half
    from .fates_palette import FULL, TINY
    p = world.p
    root = Node('FatesHelmet')
    centre_y = R * 1.23 + .05
    z_centre = R * 1.0 + 1.04                     # the jaws (at the face, R in front of the centre) meet 1.0 m ahead
    rest = (0, centre_y + 15.0, z_centre)
    home = (0, centre_y, z_centre)
    body = root.child('FatesHelmetBody', at=AWAY)
    crown(body, p)
    settle = 3.6
    hidden = seal + .12 - start                   # back to rest under the black, before he reaches the shut jaws
    comes = [('T', AWAY, rest, .01), ('T', rest, (0, centre_y + 1.2, z_centre), settle),
             ('T', (0, centre_y + 1.2, z_centre), home, 1.0)]
    body.tween('FatesHelmetComes', comes, restore=hidden - sum(step[-1] for step in comes))
    # Cover the gap from the front of each neck guard to the closed cheek, down to the ground.
    from .fates_finale import _ring_point
    fill = body.shape(p.black)
    for side in (-1, 1):
        g_top, g_low = _ring_point(side * 50, R, 0), _ring_point(side * 50, R * 1.5, -R * 1.15)
        ground = -centre_y
        cheek_hi, cheek_lo = (side * R * .75, -R * .48, -R * .75), (side * R * .75, -R * .98, -R * .75)
        fill.plate([g_top, g_low, cheek_lo, cheek_hi], .2)
        fill.plate([g_low, (g_low[0], ground, g_low[2]), (cheek_lo[0], ground, cheek_lo[2]), cheek_lo], .2)
    for side in (-1, 1):
        hinge = body.child(f'FatesHelmetMask{"L" if side < 0 else "R"}', at=(side * R * .78, 0, -R * .7),
                           rot=euler(y=-side * 75))
        mask_half(hinge, p, side)
        swing = seal - start - .01
        # Start two seconds out. The last 0.6 s close the remaining gap on the final accent.
        shuts = [('W', swing - 2.0), ('R', (0, -side * 75, 0), (0, -side * 30, 0), 1.4),
                 ('R', (0, -side * 30, 0), (0, 0, 0), .6)]
        hinge.tween('FatesHelmetComes', shuts, restore=hidden - sum(step[-1] for step in shuts))
    flare = body.child('FatesHelmetFlare', at=(0, -R * .22, -R * 1.14), scale=.001)
    for side in (-1, 1):
        flare.shape(p.laser).box((side * R * .38, 0, 0), (R * .4, R * .18, .04))
    flares = [('W', seal - start - 1.6), ('S', TINY, FULL, .4), ('S', FULL, (1, 1.6, 1), 1.2)]
    flare.tween('FatesHelmetComes', flares, restore=hidden - sum(step[-1] for step in flares))
    world.stage(root, 'FatesHelmetComes', start, 0, z_eye, wake=2.0, until=seal + 4)
    # The lining: a black box round the eye from just behind it to past the shut jaws; it closes as they meet.
    dark = Node('FatesHelmetDark')
    lining = dark.child('FatesHelmetDarkLining', at=(0, 0, 0), scale=TINY)
    shade = lining.shape(p.black)
    w, lo, hi, z0, z1 = 2.6, -.4, 4.4, -1.2, 9.0
    for corners in (((-w, lo, z0), (w, lo, z0), (w, lo, z1), (-w, lo, z1)), ((-w, hi, z0), (w, hi, z0), (w, hi, z1), (-w, hi, z1)),
                    ((-w, lo, z0), (-w, hi, z0), (-w, hi, z1), (-w, lo, z1)), ((w, lo, z0), (w, hi, z0), (w, hi, z1), (w, lo, z1)),
                    ((-w, lo, z0), (w, lo, z0), (w, hi, z0), (-w, hi, z0)), ((-w, lo, z1), (w, lo, z1), (w, hi, z1), (-w, hi, z1))):
        shade.plate(corners, .06)
    lining.tween('FatesHelmetDarkCloses', [('S', TINY, FULL, .1)])
    world.stage(dark, 'FatesHelmetDarkCloses', seal, 0, z_eye, wake=4.0, until=seal + 4)


def upper_jaw(world, t_duck, z_face):
    """The upper jaw carries the last duck at 195.94 s. Its plate can obscure the face on approach.

    The plate extends from the low bar to the mask. It settles 1.5 s before the duck.
    Two uprights cover the posts on either side of the lane.
    """
    from .fates_palette import SPEED
    p = world.p
    arrive, move, drop = 1.5, .7, 6.0
    z_duck = t_duck * SPEED + .5
    back = max(.8, z_face - z_duck)                               # from the jaw back to the mask's face
    root = Node('FatesHelmetUpperJaw')
    jaw = root.child('FatesHelmetUpperJawLip', at=(0, drop, 0))
    dark, steel = jaw.shape(p.black), jaw.shape(p.steel)
    dark.box((0, 1.9125, 0), (4.1, 1.075, .8))                   # the jaw over the beam (underside 1.375 m)
    dark.box((0, 2.84, .1), (4.3, .78, .9))                       # and up to the top plate (above the body's reach)
    dark.box((0, 2.95, back / 2), (4.6, .5, back + .8))           # its top, back to the mask's upper face
    for side in (-1, 1):
        dark.box((side * 1.625, 1.225, 0), (.8, 2.45, .8))        # a fang to the floor round each post
        steel.box((side * 2.05, 2.95, back / 2), (.12, .52, back + .8))      # the jaw line, as the mask's cheekbones
    for k in range(-7, 8):
        steel.box((k * .26, 1.5, -.41), (.07, .24, .04))          # grille teeth, the mask's own slats
    steel.box((0, 2.1, -.41), (3.6, .06, .03))
    # Restore after the player passes the mask and before the black hold ends.
    # The former four-second delay ran past the end, leaving it shut on replay.
    jaw.tween('FatesHelmetJawDrops', [('T', (0, drop, 0), (0, 0, 0), move)], restore=1.7 + arrive)
    world.stage(root, 'FatesHelmetJawDrops', t_duck - arrive - move, 0, z_duck, wake=4.0, until=t_duck + 4.0)


# The second note arrives while the arm is still following through or the head
# is still under a bar. Give it to the room, with no additional target or collider.
# The same two curved vanes return as hot steel above the falling tower.
GALLERY_ECHOES = (
    (85.96, 'strike'), (86.78, 'duck'), (89.24, 'strike'), (90.06, 'duck'), (90.85, 'strike'),
    (179.03, 'strike'), (185.57, 'strike'), (186.35, 'duck'), (187.19, 'strike'), (188.06, 'duck'),
    (188.81, 'rank'),
)


def gallery_echoes(world):
    """Lift and settle a pair of segmented lights around the player's line of sight."""
    from .fates_palette import SPEED

    p = world.p
    for i, (at, action) in enumerate(GALLERY_ECHOES):
        hot = at > 100
        name = f'FatesCrownRib{i:02d}'
        signal = f'FatesRibStroke{i:02d}'
        root = Node(name)
        lamp = root.child(name + 'Inlay')
        metal = p.steel if hot else p.navy
        edge = p.ember if hot else p.blue
        # Two half-arches leave the centre open. The outer end returns into
        # the side wall. A stationary runner in black ties each rib to it.
        for side in (-1, 1):
            for u, y, rise in ((3.94, 4.84, .52), (3.4, 5.3, .36), (2.85, 5.6, .21)):
                x = side * u
                shift = (-side * .55, 0)
                root.shape(p.black).box((x, y, .16), (.26, rise + .07, .32), top_shift=shift)
                root.shape(metal).box((x, y, .00), (.18, rise + .02, .12), top_shift=shift)
                lamp.shape(edge).box((x, y, -.10), (.10, rise - .025, .09), top_shift=shift)
                if hot:
                    lamp.shape(p.lava).box((x + .14 * side, y, -.085), (.04, rise - .025, .06), top_shift=shift)
            root.shape(p.black).box((side * 4.6, 4.57, .13), (1.1, .19, .38))
            if action == 'rank':
                lamp.shape(p.ember).box((side * 2.28, 5.74, -.11), (.57, .065, .09))
        home = (0, 0, 0)
        kick = (0, {'strike': .32, 'duck': -.32, 'rank': .56}[action], 0)
        ease = (0, kick[1] * .34, 0)
        # Start at the tap. Return to the authored position as part of
        # the stroke, well before the next pair reaches the player.
        lamp.tween(signal, [('T', home, kick, .095), ('T', kick, ease, .15), ('T', ease, home, .21)])
        world.stage(root, signal, at, 0, at * SPEED + 8.4, wake=4.0, until=at + 4.6)

    furnace_steps(world)


# The long sidesteps before the return leave alternating offbeats for
# the cargo rafts. Steam valves echo them as the barge comes loose.
FURNACE_STEPS = (165.33, 166.14, 166.96, 167.77, 168.59, 169.41)


def furnace_steps(world):
    from .fates_palette import SPEED

    p = world.p
    for i, at in enumerate(FURNACE_STEPS):
        side = 1 if i % 2 == 0 else -1
        stem = f'FatesVent{i:02d}'
        signal = stem + 'Lift'
        root = Node(stem)
        root.shape(p.black).box((side * .7, 0, 0), (1.95, .25, .71))
        root.shape(p.steel).box((0, .18, 0), (.53, .17, .61))
        jet = root.child(stem + 'Heat')
        for k in (-1, 0, 1):
            jet.shape(p.lava if k else p.ember).box((k * .135, .26, 0), (.087, .20, .29))
        foot = (0, 0, 0)
        top = (0, .48 + .13 * i, 0)
        jet.tween(signal, [('T', foot, top, .14), ('T', top, foot, .38)])
        world.stage(root, signal, at, side * 4.65, at * SPEED + 8.6, y=3.85, wake=3.5, until=at + 4.5)
