"""Scenery for the Fates rework, built around its existing stands and approaches."""

from dataclasses import replace

from ..lighting import Look, family_phases, stage_colours
from ..modelkit import Node, euler, quaternion
from . import fates_crowd as crowd
from . import fates_lava as lava
from . import fates_reactor as reactor
from . import fates_sea as sea
from .fates_palette import SPEED
from .fates_rework_dress_architecture import depth, foundry_rooms, gallery_rooms, reactor_rooms
from .fates_rework_dress_stands import dress_shells, dress_stands
from .fates_rework_setpieces import cue_time, linked_actions, read_cues


def _time(chart, bar, beat=1):
    return chart.time(chart.bar(bar, beat))


# New cues between the registered family's act changes keep the journey's
# hues, with room for the warm/cool alternation inside each act.
# Take 6: every glow saturated and no brighter than 0.78 (pale glows read white in the headset).
PLACE_LOOKS = (
    (1, Look('4C3440', '40212C', 'C74D32')),
    (9, Look('60323B', '51222B', 'C74332')),
    (17, Look('3C5E75', '223D5A', '32C793')),
    (26, Look('316A73', '234950', '32C7AA')),
    (29, Look('426853', '244B3B', '8BC732')),
    (34, Look('536584', '34466B', '3282C7')),
    (42, Look('5D4057', '4C294D', 'C75632')),
    (49, Look('347C86', '226879', '32BAC7')),
    # take 14: the sea city is teal and blue water throughout, with its brass (no green hunt, no indigo terraces)
    (58, Look('2E6E8A', '1C4C66', '32A6C7')),
    (65, Look('2E6480', '1C445E', '3296C7')),
    (73, Look('2F7A88', '1E5664', '32BAC7')),
    (85, Look('8C2A1E', '6E1A12', 'C74A32')),   # take 7: the causeway, lava red
    # take 14: the lava world lit red and orange from below throughout (take 7-13: violet works, ash-blue barge)
    (93, Look('9A3A1C', '6E2410', 'C76432')),
    (101, Look('8E3220', '641E12', 'C75532')),
    (109, Look('A0602A', '7A4018', 'C77A32')),  # take 7: the tower, burning orange
    (117, Look('3A161C', '831E1D', 'C74232')),  # the seal
)


def fit_family(family, song, *, accent_grid=False):
    acts = tuple((0 if bar == 1 else song.t(bar), look) for bar, look in PLACE_LOOKS)
    acts = (*acts, family.acts[-1])
    if accent_grid:
        # The accent map selects its base looks on a millisecond grid.
        acts = tuple((round(at, 3), look) for at, look in acts)
    # Place changes and musical hits have the lighting budget. Automatic
    # quarter-bar pulses can hold the exit's red look over the seal.
    return replace(family, acts=acts, accent=Look('CC7347', 'B64020', family.accent.glow), pulses=False)


def lighting(family, song, duration):
    family = fit_family(family, song)
    phases = family_phases(family, duration)
    colours, lights = stage_colours(family, phases)
    return phases, colours, lights


def _offset_stage(world, dx=0, dy=0, dz=0, scale=1, yaw=None):
    """Re-site the last builder's animated assembly while keeping its own motion and events."""
    member, _, _ = world.active[-1]
    point = member['point'].split(',')
    point[0] = f'{float(point[0]) + dx:.5g}'
    point[1] = f'{float(point[1]) + dy:.5g}'
    point[2] = f'{float(point[2]) + dz:.6g}'
    if yaw is not None:
        point[3:] = map(str, quaternion(euler(y=yaw)))
    member['point'] = ','.join(point)
    scales = (scale,) * 3 if isinstance(scale, (int, float)) else scale
    member['scale'] = ','.join(map(str, scales))


def _wide_gate(node, p):
    reactor.gate(node.child(node.name + 'Wide', scale=(1.7, 1, 1)), p)


def _gate_release(world, at, z):
    """Open the overhead shutters on the first kick, above the runner's lane."""
    root = Node('FatesGateRelease')
    _wide_gate(root, world.p)
    for side, suffix in ((-1, 'L'), (1, 'R')):
        home = (side * 2.05, reactor.TOP - 1.12, -.46)
        shutter = root.child('FatesGateRelease' + suffix, at=home)
        shutter.shape(world.p.steel).box((0, 0, 0), (4.03, .52, .55))
        shutter.shape(world.p.laser).box((0, -.1, -.28), (3.9, .16, .03))
        opened = (side * 5.2, home[1], home[2])
        shutter.tween('FatesRedLaserGates',
                      [('T', home, opened, .32), ('W', .62), ('T', opened, home, .37)])
    world.stage(root, 'FatesRedLaserGates', at, 0, z, wake=7, until=at + 6)


def _reactor(world, chart, cues):
    shaft, sea_start = (depth(chart, bar) for bar in (17, 48))
    gate_at = cues['Red laser gates']
    _gate_release(world, gate_at, gate_at * SPEED + 12)
    column = world.model('FatesLightColumn', reactor._light_column)
    for index, z in enumerate(range(round(shaft + 12), round(sea_start - 6), 15)):
        x = -12 if index % 2 == 0 else 12
        world.put(column, x, z)
        beats = [
            _time(chart, bar, beat)
            for bar in range(17, 48) for beat in (1, 3)
            if 10 < z - depth(chart, bar, beat) < 25
        ]
        if beats:
            reactor.column_pulses(world, f'FatesPulse{index}', x, z, beats)
    for index, (at, side) in enumerate(((cues['Deep patrols'], 1), (_time(chart, 27), -1), (_time(chart, 42), 1))):
        z = at * SPEED + 21
        reactor.deep_patrol(world, f'FatesPatrol{index}', at, z, y=.2, seconds=5, count=4, side=side)
        _offset_stage(world, dx=side * 11, yaw=-side * 90)
        walk = world.model('FatesPatrolWalk', reactor._deep_crossing, 32)
        world.put(walk, side * 11, z, y=7.3, yaw=90)
    for index, (at, side) in enumerate(((cues['Cargo lifts'], 1), (_time(chart, 26), -1), (_time(chart, 36), 1))):
        reactor.cargo_lift(world, f'FatesCargo{index}', at - 2.6, side, at * SPEED + 21, figures=3)
        _offset_stage(world, dx=side * 2.4)
    at = cues['Rolling destroyers']
    reactor.roll_in(world, 0, at + 1.8, -7.5, at * SPEED + 22)
    _offset_stage(world, dx=-3.2, dz=3.2, scale=1.12)
    at = cues['Blast door and round pit']
    reactor.blast_door(world, 'FatesBlastDoor', at * SPEED + 19, at)
    # Fit the original opening leaves inside a round service portal off the route.
    portal = world.models['FatesBlastDoor']
    portal.shapes.clear()
    reactor._ring_frame(portal, world.p, radius=6.6)
    _offset_stage(world, dx=13.5, scale=.62)
    world.put(world.model('FatesRoundPit', reactor._round_pit, 5), 13.5, at * SPEED + 8, y=-.04)


def _rename(node, old, new):
    node.name = node.name.replace(old, new)
    for component in node.components:
        for key, value in component.items():
            if isinstance(value, str):
                component[key] = value.replace(old, new)
    for child in node.children:
        _rename(child, old, new)


def _cue_bubbles(world, start, end):
    """Take 11 (loading safety): the Bubbles cue's own column under its own names. It shared FatesBubbles0 with the
    gallery's columns (sea.gallery), so that event fired 20 times for 10 listeners, a feature only the frozen
    Derezzed builds had among the loading set."""
    stage = world.stage

    def renamed(root, signal, *args, **kwargs):
        _rename(root, 'FatesBubbles', 'FatesCueBubbles')
        return stage(root, signal.replace('FatesBubbles', 'FatesCueBubbles'), *args, **kwargs)
    world.stage = renamed
    try:
        sea.bubbles(world, start, end)
    finally:
        del world.stage


def _sea(world, chart, cues, bite):
    at = cues['Sea-floor lifts']
    sea.lift(world, 0, at + .45, 10.5, at * SPEED + 16)
    bubbles = cues['Bubbles'] * SPEED
    _cue_bubbles(world, bubbles + 13, bubbles + 31)
    schools = ((cues['Fish schools'], 1), (_time(chart, 58), -1), (_time(chart, 70), 1), (_time(chart, 78), -1))
    for index, (at, side) in enumerate(schools):
        sea.school(world, f'FatesSchool{index}', at, 7.5, side)
    for index, (at, side) in enumerate(((cues['Submersibles'], 1), (_time(chart, 76), -1))):
        sea.submersible(world, f'FatesSub{index}', at, side)
        _offset_stage(world, dx=side * 2)
    sea.hunt(world, cues['The hunt: great fish and monster'], bite)
    _offset_stage(world, dz=10, dy=2, scale=(.79, .82, .84))
    for index, (at, side) in enumerate(((cues['Beat-timed shoals'], -1), (_time(chart, 77), 1))):
        sea.shoal(world, f'FatesShoal{index}', at, [at, at + chart.unit * 2, at + chart.unit * 4], side, y=8)
    at = cues['Dock hatch']
    # The last v4 shot uses the functional timed leaf on its actual stand.
    # A separate dock-scale round hatch off the player route opens in the water.
    sea.dock_hatch(world, 'FatesDockHatch', at * SPEED + 5, at)
    _offset_stage(world, dx=10.8, dz=-5, scale=.38)


def _lava(world, chart, cues):
    works, tower = (depth(chart, bar) for bar in (93, 109))
    for cue, name in (('First gantry fall', 'FatesGantryFalls'), ('Second gantry fall', 'FatesGantryFallsAgain')):
        at = cues[cue]
        lava.collapse(world, name, at, 1, at * SPEED + 23, high=12)
        _offset_stage(world, dx=2)
    river = (cues['Lava river flow'], *(_time(chart, bar) for bar in range(92, 116, 7)))
    for index, at in enumerate(river):
        for side, letter in ((-1, 'L'), (1, 'R')):
            lava.flow(world, f'FatesFlow{index}{letter}', at, side, at * SPEED, seconds=10, stop=world.ends)
    fountains = ((cues['Lava fountains'], -1), (_time(chart, 87, 3), 1), (_time(chart, 93), 1),
                 (_time(chart, 95, 3), -1), (_time(chart, 109), 1), (_time(chart, 111, 3), -1),
                 (_time(chart, 115), 1))
    for index, (at, side) in enumerate(fountains):
        lava.fountain(world, f'FatesFountain{index}', at, side, at * SPEED + 20)
        _offset_stage(world, dx=side * 7.5)
    at = cues['Cranes lowering machines']
    lava.crane(world, 0, at + 1.25, 10, at * SPEED + 20)
    _offset_stage(world, dx=3)
    for index, (at, side) in enumerate(((cues['Volcano eruptions'], -1), (_time(chart, 100), 1))):
        x, z = side * 27, at * SPEED + 27
        world.put(world.model('FatesVolcano', lava._cone, 19), x, z)
        lava.eruption(world, f'FatesEruption{index}', x, z, 19, [at])
    world.side(world.model('FatesShieldPlatform', lava._shield_platform), 1, 8.4, works + 13)
    for index, (at, side) in enumerate(((cues['Dipping booms'], 1), (_time(chart, 103), -1))):
        lava.dipping_boom(world, f'FatesDip{index}', at, side, at * SPEED + 16, [at, at + 1.9])
        _offset_stage(world, dx=side * 2.4)
    rafts = ((cues['Cargo rafts'], -1, 2), (_time(chart, 103), 1, 0), (_time(chart, 105), -1, 1))
    for index, (at, side, cargo) in enumerate(rafts):
        lava.raft(world, f'FatesRaft{index}', at, side, seconds=5, ahead=16, cargo=cargo)
        _offset_stage(world, dx=side * 3.0)
    lip_z, lip = lava.breakaway(world, 'FatesBreakaway', cues['Breakaway barge'], _time(chart, 108), 1,
                              level_at=cues['Lava skimmers'], ahead=20, x=10.8)
    _offset_stage(world, dz=4.2)
    world.models[lip.name] = lip
    world.put(lip.name, 3.5, lip_z + 4.2)
    lava.skimmer(world, 'FatesSkimmer0', cues['Lava skimmers'], -1, seconds=4)
    _offset_stage(world, dx=-2.5)
    at = cues['Control tower and folding rank']
    lava.tower_falls(world, 'FatesTowerFalls', at, -1, tower + 25, high=13)
    _offset_stage(world, dx=-2)
    spots = [(-10 - .9 * (index % 2), tower + 8 + index * 1.4) for index in range(10)]
    name = world.model('FatesRankPier', lambda node, p: node.shape(p.black).box((0, -.18, 0), (2.8, .36, 16)))
    world.put(name, -10.4, tower + 14)
    crowd.rank(world, 'FatesRank', at, spots, [at] + crowd.drum_beats(chart, at, at + 5))
    lava.ash_sky(world, 'FatesAsh', _time(chart, 85) - .65, _time(chart, 117),
                 [_time(chart, bar, 2) for bar in (86, 90, 94, 102, 109, 111, 113, 115)])
    # The builder lights its first column 16 metres before the given start.
    storm = cues['Ember storm'] * SPEED + 16
    lava.embers(world, storm, world.ends * SPEED, every=8, prefix='FatesStorm',
                out=11, both=True, stop=world.ends)


TRENCH_CLEAR = True


def add_dressing(world, chart, design):
    """Replace the scenery stand-ins with models. The caller stages the existing helmet."""
    inventory = read_cues()
    cues = {cue['name']: cue_time(chart, cue) for cue in inventory}
    hunt = next(cue for cue in inventory if cue['name'] == 'The hunt: great fish and monster')
    guard, = linked_actions(hunt, design.rows)
    bite = _time(chart, guard['bar'], guard['beat'])

    dress_stands(world, design)
    dress_shells(world, design)
    reactor_rooms(world, chart)
    gallery_rooms(world, chart, design, cues['The hunt: great fish and monster'], bite)
    foundry_rooms(world, chart, design)
    _reactor(world, chart, cues)
    _sea(world, chart, cues, bite)
    _lava(world, chart, cues)
    # Take 8: a calmer background near the lane through the shaft and the rings (bars 17-33): scenery props that
    # stand within 3.5 m of the lane's centre there go, except the stands, shells and the bare structure.
    calm = (_time(chart, 17) * SPEED, _time(chart, 34) * SPEED)
    keep = ('FatesFit', 'FatesBare', 'ShellFates', 'FatesSecond', 'FatesHelmet')
    def busy(prop):
        x, _, z = (float(v) for v in prop['point'].split(',')[:3])
        return calm[0] <= z < calm[1] and 1.0 <= abs(x) <= 3.5 and not prop['name'].startswith(keep)
    world.static[:] = [prop for prop in world.static if not busy(prop)]
    # Take 14 pass 2 (the trench row at 157-162 s was hard to pick out against dense structure): nothing of the
    # scenery stands over or beside the trench's void within 12 m of the lane, so the men below read against their lit
    # panels and the drop itself.
    from .fates_rework_places import trench_voids
    rows = [r for r in getattr(world, 'extra_rows', ()) if str(r.get('anchor', '')).startswith('row trench (take 13) W')]
    spans = trench_voids(rows)
    keep2 = ('FatesBare', 'ShellFates', 'FatesHelmet', 'FatesVehicle', 'FatesTurret', 'FatesFitStand')   # FatesFitStand: the dressed decks and pads themselves

    def over_trench(prop):
        x, _, z = (float(v) for v in prop['point'].split(',')[:3])
        return any(a - 2 <= z <= b + 2 for a, b in spans) and abs(x) < 12 and not prop['name'].startswith(keep2) and TRENCH_CLEAR
    world.static[:] = [prop for prop in world.static if not over_trench(prop)]
    # and no kerb or guard rail runs along the lane's edge over any trench or sump (it hid the men below)
    every = trench_voids([r for r in getattr(world, 'extra_rows', ()) if str(r.get('anchor', '')).startswith('row trench (take 13)')])

    def rail_over_void(prop):
        z = float(prop['point'].split(',')[2])
        return prop['name'].startswith(('FatesGalleryGoldEdges', 'FatesFoundryGuardrail', 'FatesGalleryFloor')) and \
            any(a - 4 <= z <= b + 4 for a, b in every)
    world.static[:] = [prop for prop in world.static if not rail_over_void(prop)]
    # The inventory marks the musical hits. The receivers can lead into those hits.
    world.events.extend((round(at, 4), name) for name, at in cues.items() if at < chart.duration)
