"""Halo Theme - Ring Assault (level key `halo`).

John B's drum and bass version of the theme, 174 BPM. A journey through six places, one to a section of the song:
the beach where the lifeboats came down, under the ring; the canyon the invaders are landing in; a gate in the
cliff and the builders' vault behind it; a bridge of light across a shaft; a hall of wall bays and a control room
with a hologram of the ring; and out into a snow canyon, under a four-legged walker and away.

    python3 -m gunkata pack build halo
    python3 -m gunkata cinematic "local-scenes/Halo Theme - Ring Assault.zip" --track halo --audio "song.mp3" \
        --accents local-scenes/halo.accents.json

The chart is in `halo_chart.py`; the places in `halo_places.py`; what moves in `halo_stage.py`; the models in
`halo_allies.py`, `halo_raiders.py` and `halo_relics.py`; the enemies in `halo_enemies.py` (the pack in
`halo/packs/ringassault.raiders/`). Units are metres and seconds; the player is at z = 3 t.
"""
# Source recording: https://www.youtube.com/watch?v=wDAy4VsvEWM
# Backup link: https://www.youtube.com/watch?v=PtCj1GlyQVY
# (the audio file this was charted to is 238.3 s and starts with the music; no start offset is assumed)
import os

from ..cinematic import Stage
from ..lighting import Family, Look, family_phases, stage_colours
from ..modelkit import Node
from . import Level
from . import halo_crowd as K, halo_entrances as E, halo_finale as F, halo_places as L, halo_stage as S
from .halo_cues import REPLAY_END
from .halo_chart import BARS, BPM, OFFSET, SPEED, halo_chart, places
from .halo_enemies import PACK_ID, SET
from .halo_palette import Palette

KEY = 'halo'
_time = lambda bar, beat=1.0: OFFSET + ((bar - 1) * 4 + beat - 1) * 60.0 / BPM
HOLD = _time(BARS['end'] - 1) + .4                       # the dropship holds ahead of the player until the last kick's guards are past
LANDS, BOARDED = F.evac_times(HOLD)                      # it is down on the road; the player's eye is in its bay
# tools/listen.py with separated drums: kick lands 5.2 ms after the grid (middle half within 21.6 ms),
# by quarter +0.9, -2.5, +9.7, -5.3 ms. Bar lines fall on beat 0: every entry starts a row.

# The base look of each place: (start seconds, Look(main, fog, glow)). The invaders' hulls and the bare rock take
# the main colour; everything painted keeps its own.
FAMILY = Family(
    acts=((0.0, Look('35626B', '5E9198', 'FFE2B0')),          # the beach before dawn: teal haze, firelight
          (27.66, Look('5E2F8C', '8A3F92', 'F29CFF')),        # the landing zone: the invaders' purple, plasma pink
          (71.80, Look('4C5E78', '27364F', 'DDF2FF')),        # the vault: steel blue, white light
          (117.32, Look('3F6A68', '21403F', 'C4FFEC')),       # the hall of sentinels: colder, green in the light
          (138.01, Look('5C4B2C', '3A2F1B', 'FFC850')),       # the control room: the hologram's gold
          (149.04, Look('6B3F92', 'B8643C', 'FFB866')),       # the snow canyon at dusk: violet rock, orange sky
          (198.69, Look('7C3A5E', 'D2562C', 'FFE08A')),       # the escape: everything is burning
          (round(BOARDED - .5, 2), Look('000000', '000000', '000000'))),     # aboard the dropship: to black
    accent=Look('9DBFE8', 'CFE2FF', 'FFFFFF'),                # one bar of white-out, on the drop
    enemy='000000', peak=93.87, hits=(27.66, 157.32, 182.15))


def plan(chart):
    """When and where the set pieces are, from the chart's own times. One function, so the tests can ask it too."""
    t = lambda bar, beat=1.0: chart.time(chart.bar(bar, beat))
    where = places(chart)
    path = S.walker_path(chart, BARS)
    return {
        'where': where,
        # The ring is in the sky outdoors: from the start until the player is a metre inside the gate in the cliff,
        # and from the moment the gate out of the control room parts to the end. (from, to)
        'ring': ((.35, (where['door'] + 1.0) / SPEED), (t(BARS['roll'] - 1, 3), chart.duration)),
        # Each gate parts a bar before the player is at it; whoever is written beyond it comes through as it opens.
        'gates': (('RingVaultGate', where['door'], t(BARS['fill'] - 1)), ('RingFarGate', where['far_door'], t(BARS['stop'] - (3 if E.ON else 1))),
                  ('RingControlGate', where['control'][0], t(96)), ('RingExitGate', where['exit'], t(BARS['roll'] - 3) if E.ON else t(BARS['roll'] - 2, 3))),
        # GUNKATA_HALO_ENTRANCES (gen2): the far gate and the exit gate part a little earlier, so the men written to come
        # through them on the bars before (the first drop's last bars, the hush's last bars) are not behind them.
        'lifeboats': tuple(t(bar, beat) for bar, beat in ((3, 1), (7, 1), (10, 3))),
        'cruiser': (t(9), t(18)),
        'dropship': {'touch': t(16), 'leave': t(19, 3), 'x': -7.0, 'z': 76.0},
        'turret': (t(27) * SPEED + 6.0, 1, (t(26, 1), t(26, 3), t(27, 4), t(28, 4), t(29, 1))),
        'tanks': ((t(41) * SPEED + 2.0, 1, (t(36, 2.5), *(t(bar, beat) for bar in (38, 39, 40, 41) for beat in (2, 4)))),
                  (t(49) * SPEED, -1, tuple(t(bar, beat) for bar in (46, 47, 48, 49) for beat in (2, 4))[1:])),
        'runners': (t(29) - 1.25, t(29, 4) - 1.25, -9.6, t(29, 2) * SPEED + 12.0),      # the third carrier: when, and where it hovers
        'car': (t(44), t(45) - .25, t(154)),                                            # alongside; the jump's cue; alongside again
        'rampages': ((t(44), -1), (t(154), 1)),                                         # the passes on which its gunner mows down a crowd
        'guide': (t(BARS['fill'], 3), t(BARS['bridge'])),
        'pulses': (t(54), t(56), t(58), t(60)),
        'bridge': t(BARS['bridge']) - .9,
        'patrols': ((t(62), -1), (t(65), 1), (t(79), -1)),
        # Sentinels that keep pace and fire on the kicks: (from, to, side, shots).
        'escorts': ((t(69), t(77), -1, tuple(t(bar) for bar in range(70, 77))), (t(69, 3), t(77), 1, tuple(t(bar, 3.5) for bar in range(70, 77))),
                    (t(77), t(83, 2), 1, tuple(t(bar) for bar in range(78, 84)))),
        'wakes': (t(69), t(69) + .4, t(69) + .8, t(73), t(77), t(81)),
        # GUNKATA_HALO_ENTRANCES (the c4 trial, off by default): the crossing as an event. The escorts fly lower and
        # nearer, in the player's view, and a third closes in on the left for the second half; two flyers pass through
        # the shaft; a span ahead shears away on the drop.
        'crossing': {'escorts': ((t(69), t(77), -1, tuple(t(bar) for bar in range(70, 77))), (t(69, 3), t(77), 1, tuple(t(bar, 3.5) for bar in range(70, 77))),
                                 (t(77), t(83, 2), 1, tuple(t(bar) for bar in range(78, 84))), (t(77, 3), t(83, 2), -1, tuple(t(bar, 3.5) for bar in range(78, 83)))),
                     'flyers': ((t(68), 1), (t(84), -1)), 'shear': t(69), 'dives': ((t(72, 2), -1), (t(75, 2), 1))},
        'hologram': (t(BARS['hush']), t(BARS['swell'])),
        'walker': path,
        'walker_fires': ((t(BARS['hit']), 1.2, (-30.0, 1.0, 2.0)), (t(BARS['out']), 1.0, (0.0, -1.5, 44.0))),
        'strafes': ((t(34), 1, False), (t(40), -1, False), (t(48), 1, False), (t(119), -1, False), (t(125), 1, False), (t(129), -1, False), (t(141), -1, False), (t(147), -1, True)),
        # The finale: the capital ship over the escape, its beam and the ring's breaks on the section's big moments
        # (the escape's first bar, the heavier kick from 149, the wall on 153's way out, the last Brute).
        'ship': (t(BARS['escape'] - 2), chart.duration),
        'sweeps': (t(BARS['escape']), t(149), t(153), t(161)),
        # The dropship: comes at the lift, holds ahead until after the last kick, lands, the player boards.
        'evac': (t(BARS['lift']), HOLD, chart.duration),
    }


def _shaft_end(node, p):
    """The wall the far gate is set in, above and below it: the shaft is far taller than the gate."""
    node.shape(p.steel).box((0, L.GATE_TOP + 14.0, .4), (34.0, 28.0, 2.0))
    node.shape(p.steel).box((0, -20.3, .4), (34.0, 40.0, 2.0))
    for side in (-1, 1):
        node.shape(p.pale).box((side * 6.0, L.GATE_TOP + 3.0, -.62), (.2, 5.0, .04))
        node.shape(p.blue).box((side * 9.0, -6.0, -.62), (.14, 10.0, .04))
    node.shape(p.white).box((0, -.6, -1.4), (L.BRIDGE_HALF * 2 + 3.0, 1.2, 2.4), taper=(.8, 1))        # the sill the bridge lands on


def world_of(chart, modkit=False):
    """The whole world for a chart: a halo_places.World holding every model, placement, animated prop and event."""
    p = Palette(modkit)
    what = plan(chart)
    where = what['where']
    t = lambda bar, beat=1.0: chart.time(chart.bar(bar, beat))
    world = L.World(p, chart)
    path = what['walker']

    # Keep the dressing clear of what lands and what walks.
    for at in what['lifeboats']:
        world.spots += [(x, at * SPEED + 12.0 + dz) for x in (-6.5, -8.5, -10.5) for dz in (-3, 0, 3)]
    land = what['dropship']
    world.spots += [(land['x'] + dx, land['z'] + dz) for dx in (-3, 0, 3) for dz in (-6, -3, 0, 3, 6)]
    at = path[0][0]
    while at < path[-1][0]:
        world.spots += [(x, z) for x, z in S.walker_feet(path, at)]
        at += .25
    astride = S.walker_at(path, t(BARS['last']))[1]
    open_right, stomp = (where['exit'], astride - 14.0), (astride - 16.0, astride + 22.0)

    # What the raised stand on: the builders' bridges, ledges and towers, built before anything else is dressed.
    gaps = [(z, side, 5.0) for z, side, _ in what['tanks']] + [(what['turret'][0], what['turret'][1], 3.0)]

    def walls(side, z):
        if z < where['landing'][1]:
            return None if any(side == s and abs(z + 4 - g) < room + 4 for g, s, room in gaps) else L.WALL
        if side > 0 and open_right[0] < z < open_right[1]:
            return None
        return 15.0 if stomp[0] < z < stomp[1] else L.WALL + .4
    L.footings(world, where, walls, keep_clear=[stomp])         # the carriers hover above the bridges (CARRIER_Y)
    L.gatehouses(world, where, walls)                            # runners come out of the builders' doorways
    if E.ON:                                                     # GUNKATA_HALO_ENTRANCES: a stump beside each pop-in
        E.cover_stumps(world, where, L)
    # The crowds the scout car's gunner mows down, one at each of its passes: their spots are kept clear of dressing.
    crowds = {}
    for when, side in what['rampages']:
        crowds[when] = K.crowd_spots(world, when, side)
        world.spots += [(x, z) for x, z, _, _ in crowds[when]]

    if E.ON:                                    # GUNKATA_HALO_ENTRANCES: dressing keeps clear of every energy barricade
        world.spots += [(x + (1.7 if x > 0 else -1.7) + dx, z + .7) for _, x, z in chart.covers for dx in (-.8, 0, .8)]

    # The places.
    L.beach(world, where)
    L.landing(world, where, tanks=[(z, side) for z, side, _ in what['tanks']], turrets=[what['turret'][:2]])
    L.vault(world, where)
    L.shaft(world, where)
    L.hall(world, where)
    L.control(world, where)
    L.canyon(world, where, open_right=open_right, stomp=stomp)
    world.put(world.model('RingShaftEnd', _shaft_end), 0, where['far_door'])
    L.shells(world, where, modkit)
    L.pads(world, where)
    for name, z, opens in what['gates']:
        world.stage(L.gate(p, name, name + 'Parts'), name + 'Parts', opens, 0, z, wake=9.0)

    # The sky.
    first, last = what['ring']
    F.ring(world, 'RingArc', *first)
    F.ring(world, 'RingArcLast', *last, breaks=what['sweeps'])

    # 1. The crash site.
    for index, at in enumerate(what['lifeboats']):
        S.lifeboat_fall(world, index, at, -1)
        S.campfire(world, f'RingLifeboatFire{index}', at + .1, -9.8, at * SPEED + 12.4, size=.9, seconds=8.0)
    S.campfire(world, 'RingFirstFire', .4, -9.4, 3.4, size=1.1, seconds=6.0)
    S.cruiser_pass(world, *what['cruiser'])
    S.dropship_landing(world, land['touch'], land['leave'], land['x'], land['z'])

    # 2. The landing zone.
    for number, passengers in sorted(chart.bays.items()):
        S.carrier_drop(world, number, passengers)
    first, last, x, z = what['runners']
    S.carrier_drop(world, 3, (), x=x, z=z, first=first, last=last)
    for index, (appears, x, z) in enumerate(chart.covers):
        S.barricade(world, index, appears, x, z)
    S.turret_nest(world, 0, *what['turret'])
    for index, (z, side, lands) in enumerate(what['tanks']):
        S.tank_salvo(world, index, z, side, lands)
    level, jump, again = what['car']
    S.car_pass(world, 'RingCar', level, -1, crowd=crowds[level], hits=K.drum_hits(chart, level - 1.4, level + .7))
    S.car_jump(world, 'RingCarJump', jump, -1)

    # 3 and 4. The vault, the bridge, the shaft.
    S.guide(world, *what['guide'], where['door'], where['ledge'])
    for index, at in enumerate(what['pulses']):
        S.glyph_pulse(world, f'RingPulse{index}', at, L.VAULT_HALF, L.VAULT_TOP, L.VAULT_LEAN)
    S.bridge_lights(world, where, what['bridge'])
    for index, (at, side) in enumerate(what['patrols']):
        S.sentinel_patrol(world, f'RingPatrol{index}', at, side)
    if E.ON:                                    # GUNKATA_HALO_ENTRANCES: the crossing as an event (c4 trial)
        crossing = what['crossing']
        for index, (start, end, side, shots) in enumerate(crossing['escorts']):
            # gen2: out past the galleries and up, its beam on their outer kerb, clear of the men standing on them
            S.sentinel_escort(world, f'RingEscort{index}', start, end, side, shots, out=8.2, high=6.2, edge=L.WING_OUT - .1)
        # gen6 (owner: "two large ships are flying indoors"): no flyer inside the shaft; ships stay outside
        S.span_shear(world, 'RingSpanShear', crossing['shear'])
        S.far_beacon(world, 'RingFarBeacon', t(BARS['bridge']), where['far_door'])      # gen3: the destination, lit from bar 61
    else:
        for index, (start, end, side, shots) in enumerate(what['escorts']):
            S.sentinel_escort(world, f'RingEscort{index}', start, end, side, shots)
    for index, at in enumerate(what['wakes']):
        S.shaft_wake(world, f'RingWake{index}', at)
    S.pillar_flare(world, t(BARS['drop']), -4.6, where['island'])
    for index, (appears, side, z) in enumerate(chart.alcoves):
        S.alcove(world, index, appears, side, z)
    bays = max(1, round((where['hall'][1] - where['hall'][0]) / 8.0))
    step = (where['hall'][1] - where['hall'][0]) / bays
    for at in chart.volleys:
        S.hall_volley(world, at, at * SPEED + .5, [where['hall'][0] + (index + .5) * step for index in range(bays)], L.HALL_HALF)
    drop = chart.time(chart.bar(95) - chart.pop_lead)
    S.roof_hatch(world, 'RingRoofHatch', drop, drop * SPEED + 12.0)

    # 5. The control room.
    wakes, swell = what['hologram']
    S.hologram(world, wakes, swell, where['hologram'], t(BARS['roll']) + 2)

    # 6. The snow canyon: the walker, the flyers, the escape.
    S.walker(world, chart, path, fire=what['walker_fires'], hatch=min(at for at, _, _ in chart.belly) - .4, charge=t(BARS['out']) - 1.45)
    S.footfalls(world, path, t(BARS['roll']), t(BARS['out']), chart.unit, p.white)
    S.rockfall(world, 'RingRockfall', t(BARS['hit']) + .25, -1, ahead=17.0)
    S.rockfall(world, 'RingRockfallLast', t(142), 1, ahead=14.0)      # the wall its cannon has opened comes down
    for index, (at, side) in enumerate(chart.lances):
        x, z, _ = S.walker_at(path, at - S.BEAM_LEAD)
        S.beam_lance(world, index, at, side, (x, S.C.WALKER_CANNON[1], z + S.C.WALKER_CANNON[2]))
    for index, at in enumerate(chart.beams):
        x, z, _ = S.walker_at(path, at)
        S.beam_bar(world, index, at, (x, S.C.WALKER_DECK_GUN[1], z + S.C.WALKER_DECK_GUN[2]))
    for index, (at, side, crash) in enumerate(what['strafes']):
        S.strafe(world, f'RingFlyer{index}', at, side, crash)
    S.blasts(world, 'RingBreach', t(BARS['out'], 3), ((0.0, -8.6, 15.0, 3.0), (.35, 8.8, 17.0, 3.2)), p.white, debris=2)
    for bar in range(BARS['escape'], BARS['end'], 2):         # a prop to every two bars: a blast on each kick, side to side
        beat = chart.unit
        S.blasts(world, f'RingBlast{bar}', t(bar), ((0.0, -8.4, 11.0, 2.3), (2.5 * beat, 8.6, 12.5 + 7.5 * beat, 2.5),
                                                      (4 * beat, 8.4, 11.0 + 12 * beat, 2.3), (6.5 * beat, -8.6, 12.5 + 19.5 * beat, 2.5)), p.white)   # clear of the riders at 4.5 m
    S.car_pass(world, 'RingCarLast', again, 1, snow=True, crowd=crowds[again], hits=K.drum_hits(chart, again - 1.4, again + .7))
    F.glassing(world, 'RingCapital', *what['ship'], what['sweeps'])
    F.evacuation(world, *what['evac'])
    return world


def build(duration, modkit=False):
    """(chart, phases, stage) for song_scene."""
    # Version 4.0.0: the level is Ringfall (halo_ringfall), built place-first from its written design; it replaces
    # Ring Assault 3.x outright. GUNKATA_HALO_RINGFALL=places still builds Ringfall's places empty. The 3.x chart and
    # world (`ring_assault_3`) are no longer registered; Ringfall reuses this module's timings (HOLD, BOARDED) and the
    # shared halo_* models and set pieces. The 3.x level itself lives in git history and the library's history.
    from .halo_ringfall import build as ringfall
    return ringfall(duration, modkit)


def ring_assault_3(duration, modkit=False):
    """The 3.x build (Ring Assault, before Ringfall). Not registered; kept for reference and the shared parts."""
    chart = halo_chart(duration)
    phases = family_phases(FAMILY, duration)
    colors, lighting = stage_colours(FAMILY, phases)
    world = world_of(chart, modkit)
    # The obstacle set is the mod kit's invisible one (it collides and rises; the shells are what is seen), or the
    # stock game's Rocks, whose boulders the shells are built to hide.
    stage = Stage(colors=colors, art=world.art(), events=tuple(sorted(world.events)), lighting=lighting, enemy_color=FAMILY.enemy,
                  geometry=L.ground(duration, places(chart)), obstacle_set='Hidden' if modkit else 'Rocks')
    return chart, phases, stage



LEVEL = Level(
    key=KEY,
    title='Halo Theme - Ring Assault',
    version='4.0.0',                                # 4.0.0: Ringfall replaces Ring Assault 3.x (same title and slug)
    artist='John B',
    builder=build,
    enemy_set='Robots',                             # the --stock build: the game's robots
    modkit_enemy_set=SET,                           # the Gunkata build: the set the pack below provides
    # The Raiders pack 1.2.0, the one the library has carried since 3.0: Ringfall uses none of the 1.3.0 glass (packs_e,
    # the GUNKATA_HALO_ENTRANCES trial's panes), so players who have 1.2.0 in their game need no rebuild for 4.0.0.
    packs=(f'{KEY}/packs/{PACK_ID}',),
    downbeat=0,
    ends=round(BOARDED + 2.3, 2),                   # aboard the dropship and black: the recording's long fade-out is not played
    briefing=(92, 'Under the ring: a beach of wrecked lifeboats, a landing zone, a vault and its bridge of light, and a walker in the snow.'),
    family=__import__('gunkata.levels.halo_ringfall', fromlist=['family']).family(),     # Ringfall's fourteen places
    checks_allow=tuple(('replay', pattern, REPLAY_END + why) for pattern, why in (
        ('RingLifeboatFall*', 'a wreck lying beside the lane, 9 m out'),
        ('RingCar*', 'the marines the car mows down, fallen and gone, off the lane'),
        ('RingRockfall*', 'fallen blocks lying beside the lane'),
        ('RingFlyer*', 'a crashed flyer lying beside the lane'),
        ('Ring*Gate/*', 'a gate standing open: no wall where there is no collider'),
        ('RingBridge*', 'the bridge deck lit: it is the floor the player walks on'),
        ('RingAlcove*', 'a bay door standing open'),
        ('RingRoofHatch/*', 'a roof hatch standing open'),
        ('RingVolleyBeam/*', 'a beam lit round its obstacle: the honest state'),
        ('RingBeam*', 'a beam lit round its obstacle: the honest state'),
        ('RingLance*', 'a beam lit round its obstacle: the honest state'),
        ('RingHallWave/*', 'wall lamps dark: dressing'),
        ('RingHologram/*', 'the hologram column dark: dressing'),
    )),
    # No perch_style or shell_style: the level builds what its raised stand on (halo_places.footings) and its own shells.
    # GUNKATA_HALO_ENTRANCES=1 (a trial, off by default): the shared entrance builder and carving in the builders'
    # style (halo_entrances), kept off the bridge of light (61-85) and the walker's stomp (131-140).
    footholds=E.settings(((_time(61), _time(86)), (_time(131), _time(141)))) if E.ON else None,
)
