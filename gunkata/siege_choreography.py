"""Iron Siege choreography timed to the locally supplied For The Emperor recording."""
import math

from .blocking import DEPTH, SPEED
from .export import _sequence as ranged_sequence, stationary_fire_delay
from .melee import SEQUENCE, STEP, WINDUP, close_sequence
from .terrain import ROAD_Y
from .track_choreography import Chart, KINDS, PHASES, Track, duck, shot, step

TRACK = Track(150, 0.070, 259.738, 13.674, 189.250, 200.035)
WINCH_START = 81.659
WINCH_DROP = 84.867
SCRAP_START = 143.050
SCRAP_STRIKE = 149.445
FINALE_GRID = 201.595
CARRIER_REVEAL = 197.486
CARRIER_BREAK = 202.405
BREACH_OPEN = 205.613
KEEP_UNLOCK = 247.542
END_BEACON = 253.090
CRUSHER_DUCK = 147.250
KEEP_WEAVE = 249.653
KEEP_DUCK = 251.668

# These are player-action times measured against the supplied recording.
EXCHANGES = (
    ('Trench', (29.7, 36.0), (
        (30.481, 'shot', -1), (32.870, 'whip', 0), (33.663, 'whip', 1),
        (34.472, 'whip', -1), (35.275, 'shot', 1),
    )),
    ('Walker', (65.95, 72.52), (
        (66.449, 'counter', 1), (67.666, 'shot', 1),
        (69.672, 'counter', -1), (70.465, 'shot', -1), (72.470, 'counter', -1),
    )),
    ('Nave', (95.8, 101.4), (
        (96.451, 'shot', 1), (98.461, 'charge', -1), (99.269, 'whip', 0),
        (99.663, 'shot', -1), (100.073, 'charge', 1), (101.260, 'shot', -1),
    )),
    ('Crusher', (147.3, 151.8), (
        (148.842, 'shot', 1), (SCRAP_STRIKE, 'charge', -1), (150.448, 'whip', 0),
        (151.245, 'charge', 1),
    )),
    ('Carrier approach', (189.25, 196.0), (
        (190.956, 'shot', -1), (191.450, 'shot', 1), (192.103, 'shot', 1),
        (193.460, 'shot', -1), (193.750, 'shot', 0), (194.259, 'shot', 1),
        (195.421, 'shot', -1),
    )),
    ('Keep', (247.0, 253.3), (
        (KEEP_UNLOCK, 'shot', -1), (248.849, 'shot', 1), (250.446, 'counter', 1),
        (253.055, 'counter', 0),
    )),
)
# Additional infantry land as platoons answer separate parts of the arrangement.
# The optional third value identifies a foreground armored guard.
REINFORCEMENTS = (
    ('Ash field volley', ((13.859, 1), (14.143, 0), (14.871, -1), (15.470, 1),
                         (17.071, 1), (17.879, 0), (18.673, -1), (19.890, 0))),
    ('Curtain wall volley', ((36.258, -1), (37.265, 1), (38.652, 0), (39.700, 1),
                             (40.867, -1), (42.668, -1), (44.514, 0), (45.671, 1))),
    ('Counterweight return', ((89.472, 0), (90.280, 1), (90.649, -1), (91.667, 0, True),
                              (92.450, 1), (93.113, -1))),
    ('Foundry answer', ((156.634, -1), (157.652, 1), (158.909, -1),
                        (160.056, 0), (161.428, -1), (162.640, 1), (164.210, -1))),
    ('Hangar skirmish', ((169.535, -1), (171.251, 1), (174.449, -1),
                        (174.967, 0), (175.621, 1), (177.427, 1), (180.036, 1))),
    ('Breach infantry', ((206.820, -1), (207.603, 0), (207.803, 1), (208.227, -1),
                         (209.604, 1), (211.609, 0, True), (213.794, 1), (215.206, -1),
                         (216.004, 0), (217.057, 1), (218.199, -1), (219.815, 1))),
)
LANES = {-1: 'left', 0: 'center', 1: 'right'}
SHOT_LEAD = .56
CHARGE_LEAD = 2.18
CHARGE_X = 2.30
COUNTER_LEAD = 1.89
COUNTER_X = 2.05
RANGED_LEADS = {'Near': .36, 'Middle': .49, 'Far': .60}
PROTECTED = ((30, 35.6), (64.8, 73.12), (81.659, 88.858), (96.20, 101.5),
             (141.99, 151.65), (194.1, 204.815), (246.8, 253.6))


def add_emperor_rhythm(draft):
    """Stage shots and close exchanges after binding the fortress landmarks."""
    events = []
    fire_delay = stationary_fire_delay(draft['bpm'])
    extra_attacks = {at for _, wave in REINFORCEMENTS for at, *_ in wave}
    for event in draft['events']:
        at = event['time']
        if event['kind'] == 'target':
            if at in extra_attacks or any(first <= at <= last for _, (first, last), _ in EXCHANGES):
                continue
            # Readable targets appear before their note. The paired breach sentries
            # reveal together after the carrier, at their scripted story entrance.
            lead = 0 if at == 204.815 else RANGED_LEADS[event.get('target_distance', 'Middle')]
            spawn = round(at - lead, 6)
            event = {**event, 'time': spawn, 'intended_hit': at,
                     'beat': (spawn - draft['offset']) * draft['bpm'] / 60}
            if any(first <= spawn + fire_delay <= last for first, last in PROTECTED):
                event = {**event, 'target_sequence': 'Release'}
                event.pop('target_motion', None)
        events.append(event)

    charges = {side: close_sequence(f'GunkataSiegeCharge{LANES[side].title()}', CHARGE_LEAD,
                                    side * CHARGE_X, side * STEP) for side in (-1, 1)}
    whips = {side: close_sequence(SEQUENCE if not side else f'{SEQUENCE}{lane.title()}', WINDUP,
                                  side * STEP, side * STEP) for side, lane in LANES.items()}
    counters = {
        side: close_sequence(f'GunkataSiegeCounter{lane.title()}', COUNTER_LEAD, side * COUNTER_X, side * STEP,
                             before=.23, after=.32)
        for side, lane in LANES.items()
    }
    volley_fire = round(3 * (60 / draft['bpm']), 6)
    volley = {**ranged_sequence(draft['bpm'], fire_after=volley_fire), 'name': 'GunkataSiegeVolley'}
    sequences = [*draft.get('target_sequences', ()), *whips.values(), *charges.values(),
                 *counters.values(), volley]

    for room, attacks in REINFORCEMENTS:
        for index, (at, side, *armored) in enumerate(attacks, 1):
            distance = 'Near' if armored else 'Far' if index % 4 == 1 else 'Middle'
            lead = RANGED_LEADS[distance]
            spawn = round(at - lead, 6)
            replies = (index % 3 == 1 and
                       not any(first <= spawn + volley_fire <= last for first, last in PROTECTED))
            events.append({
                'kind': 'target', 'time': spawn, 'beat': (spawn - draft['offset']) * draft['bpm'] / 60,
                'lane': LANES[side], 'target_distance': distance, 'floor_y': ROAD_Y,
                'target_position': (side * 2.45, ROAD_Y, spawn * SPEED + DEPTH[distance]),
                'enemy_type': 'Tough' if armored else 'Normal',
                'target_sequence': volley['name'] if replies else 'Release',
                'landmark': f'{room} {index}', 'intended_hit': at,
            })
    for room, _, actions in EXCHANGES:
        for n, (strike, kind, side) in enumerate(actions, 1):
            if kind == 'shot':
                lead, x, name, distance = SHOT_LEAD, 3.05, 'Release', 'Middle'
            elif kind == 'charge':
                lead, x, name, distance = CHARGE_LEAD, CHARGE_X, charges[side]['name'], 'Near'
            elif kind == 'counter':
                lead, x, name, distance = COUNTER_LEAD, COUNTER_X, counters[side]['name'], 'Near'
            else:
                lead, x, name, distance = WINDUP, STEP, whips[side]['name'], 'Near'
            spawn = round(strike - lead, 6)
            events.append({
                'kind': 'target', 'time': spawn, 'beat': (spawn - draft['offset']) * draft['bpm'] / 60,
                'lane': LANES[side], 'target_distance': distance,
                'target_position': (side * x, ROAD_Y, spawn * SPEED + DEPTH[distance]),
                'enemy_type': 'Shield' if kind in ('charge', 'counter') else 'Normal',
                'landmark': f'{room} {"shot" if kind == "shot" else "whip"} {n}',
                'target_sequence': name, 'intended_hit': strike,
            })
    events.sort(key=lambda event: event['time'])
    counts = {kind: sum(event['kind'] == kind for event in events) for kind in draft['counts']}
    return {**draft, 'events': events, 'counts': counts, 'target_sequences': sequences}


def emperor_draft(duration):
    """Build the Iron Siege draft for the measured 4:19.74 recording."""
    if not math.isfinite(duration) or abs(duration - TRACK.duration) > 0.35:
        raise ValueError(f'Iron Siege expects the {TRACK.duration:.2f}-second For The Emperor recording.')
    chart = Chart(TRACK, duration)

    # In the ash fields, each entrance introduces one direction before the
    # march at 13.674. The first trench alternates short salvos and single moves.
    chart.timed((
        shot(2.125, 'C', distance='Far'), shot(4.470, 'L', distance='Near'),
        shot(6.465, 'R'), shot(9.289, 'C'), step(10.082, 'R'),
        shot(11.474, 'R', distance='Far'),
        shot(13.674, 'L'), shot(14.482, 'C'), shot(15.275, 'R'),
        step(16.527, 'L'), shot(17.680, 'L'), shot(18.478, 'R'),
        duck(20.868), shot(22.459, 'L'), shot(23.674, 'R'),
        step(24.868, 'R'), shot(25.667, 'L'), duck(27.702),
        # Trench guards take the kicks at 32.870, 33.663, and 34.472.
        shot(36.871, 'C'), shot(37.669, 'L'), shot(38.468, 'R'),
        shot(39.056, 'C', armored=True),
    ))

    # Across the curtain wall, quick pairs answer the percussion. Leave an
    # upright aiming lane around the exposed slit frames and their side guards.
    chart.timed((
        shot(40.059, 'R'), step(41.665, 'L'), shot(43.270, 'L'),
        shot(44.070, 'C'), shot(44.873, 'R'),
        duck(46.474), shot(47.273, 'L'), shot(48.076, 'C'),
        shot(48.874, 'R'), shot(49.672, 'C', armored=True),
        step(51.273, 'R'), shot(52.072, 'R'),
        shot(53.683, 'R', distance='Far'), shot(53.883, 'L'),
        shot(55.469, 'L', distance='Far'), shot(56.063, 'C'),
        duck(57.070), shot(58.677, 'L'), shot(60.078, 'C'),
        shot(60.283, 'R', distance='Near'), shot(61.670, 'L'),
        # Mirror the trench weave, then answer with a second duck.
        step(62.468, 'R'), shot(64.074, 'R'), shot(64.873, 'L'),
        duck(65.671), shot(67.267, 'L'), step(68.863, 'L'),
        shot(69.667, 'L'), shot(70.465, 'C'), duck(71.547),
        shot(72.869, 'C'), shot(74.870, 'R', distance='Far'),
        step(76.860, 'R'), shot(77.659, 'L'), shot(78.467, 'C'),
        duck(80.866),
        # The yard winch falls during the uncovered road before the guard pair.
        shot(88.858, 'R', distance='Far'), shot(89.655, 'L', distance='Far'),
        shot(90.464, 'C'), shot(91.078, 'R'), shot(92.056, 'L'),
        step(93.862, 'L'),
        # The nave melee has the lane from the 96.361 windup to the last strike.
    ))

    # In the nave, the rails call out lateral changes, then four drum answers
    # arrive from the opposing aisle. A single low obstacle closes that burst.
    chart.timed((
        shot(101.868, 'R'), shot(102.467, 'C'), shot(103.455, 'L'),
        duck(104.862), shot(105.660, 'R'), shot(106.648, 'C'),
        shot(108.254, 'L'), shot(109.840, 'C', armored=True),
        shot(111.242, 'L'), shot(112.050, 'C'), shot(112.863, 'R'),
        # Stretch the same weave to five movements under the nave arches.
        step(114.480, 'L'), shot(115.273, 'L'), shot(116.849, 'R'),
        duck(117.663), shot(118.456, 'L'),
        shot(119.259, 'R'), step(120.062, 'R'),
        shot(120.875, 'R'), shot(121.668, 'L'), duck(122.467),
        shot(123.267, 'R'), shot(124.263, 'L'), step(125.669, 'L'),
        shot(126.463, 'L'), shot(127.256, 'C'), shot(128.054, 'R'),
        duck(129.655), shot(131.257, 'R'), shot(132.060, 'L'),
        shot(132.683, 'C'), shot(134.845, 'L'),
        shot(136.056, 'C'), shot(137.652, 'L', distance='Far'),
        shot(138.051, 'R'), step(139.852, 'R'),
        # Let the engine wake, then duck the chain before the three close guards.
        duck(CRUSHER_DUCK),
        shot(152.249, 'R'), shot(152.653, 'C'), shot(153.651, 'L'),
        shot(154.249, 'C'), duck(155.911), shot(156.350, 'L'),
        step(157.258, 'R'), step(158.445, 'L'), duck(159.363),
        step(160.834, 'L'), step(162.037, 'R'), step(163.269, 'L'),
        duck(164.835), shot(165.639, 'L'),
    ))

    # The outer gate uses a far right-left answer before the clear hangar
    # crossing. Four staggered flank shots lead into the carrier flyover.
    chart.timed((
        shot(168.043, 'R'), shot(168.845, 'R', distance='Far'),
        shot(170.845, 'L', distance='Far'), shot(171.655, 'C'),
        duck(172.847), shot(173.725, 'L'), shot(175.202, 'R'),
        step(176.444, 'R'), shot(177.656, 'L'), shot(178.245, 'C'),
        duck(179.228), shot(180.834, 'L'),
        step(182.435, 'L'), shot(183.827, 'C'), shot(184.231, 'R'),
        shot(186.232, 'L'), shot(188.058, 'C'),
        # Give the 197.486 flyover and 202.405 fracture a clean view. The
        # next kick introduces a paired ground entrance as the gate opens.
        shot(204.815, 'L', distance='Near'), shot(204.815, 'R', distance='Near'),
        shot(206.406, 'C', distance='Far', armored=True, approach=True),
        shot(207.209, 'R'), shot(208.007, 'L'), duck(208.910),
        shot(210.195, 'R'), shot(211.210, 'L'), shot(212.008, 'C'),
        step(212.806, 'R'), shot(214.398, 'L'),
    ))

    # Short upright volleys near the keep leave room for a last duck and
    # sidestep before the last guard and the beacon.
    chart.timed((
        shot(215.595, 'R', distance='Far'), shot(216.428, 'C'),
        shot(217.595, 'L', distance='Far'), shot(218.399, 'C'),
        shot(219.197, 'R'), duck(220.803), shot(221.801, 'R'),
        shot(222.405, 'C'), shot(223.402, 'L'),
        shot(224.006, 'R'), shot(225.607, 'L'),
        # Reverse the nave steps and add a final duck before the keep exchange.
        step(227.189, 'R'), shot(227.997, 'R'), shot(228.815, 'C'),
        shot(229.623, 'L'), duck(230.421),
        shot(231.424, 'R'), shot(232.841, 'L'), step(233.629, 'L'),
        shot(234.432, 'R'), shot(235.240, 'L'),
        shot(236.044, 'C'), duck(236.847),
        shot(237.859, 'R'), shot(238.698, 'L'), step(239.496, 'R'),
        shot(241.207, 'L'), duck(242.414), shot(243.277, 'C'),
        shot(244.025, 'R', armored=True), shot(244.754, 'C'),
        step(246.061, 'L'), shot(247.542, 'L'), shot(248.849, 'R'),
        step(KEEP_WEAVE, 'R'), shot(250.446, 'R'), duck(KEEP_DUCK),
        shot(253.055, 'C', distance='Far', armored=True),
    ))

    events = chart.finish()
    sections = (0, TRACK.pursuit, TRACK.blackout, TRACK.finale, duration)
    return {
        'bpm': TRACK.bpm, 'duration': duration, 'offset': TRACK.offset,
        'seed': 0, 'profile': 'cinematic', 'density': 1,
        'tempo_sections': [{'start': start, 'bpm': TRACK.bpm}
                           for start in (TRACK.offset, FINALE_GRID)],
        'phases': [{'name': phase, 'start': start, 'end': end}
                   for phase, start, end in zip(PHASES, sections, sections[1:])],
        'counts': {kind: sum(event['kind'] == kind for event in events) for kind in KINDS},
        'events': events,
    }
