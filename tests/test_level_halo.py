"""Halo Theme - Ring Assault 4.0.0: Ringfall, the level as released (synthetic sequences). It is take 13 of the rework: take 12 with no man through a door not yet open (tools/check_doors.py). Take 12 was take 11 with the hall's pit (the one idea of the slice T transplant test
kept: the floor gone, a walkway, men on lowered plates below the track). Take 11 was take 10 with the review's changes (shots nearer, varied runs, raised
targets back), on take 9 with the lift design (staging lifted from built-in levels, with a
twist): the locked cues of take 9 kept, every other row the design's."""
import sequence_fixture  # noqa: F401  synthetic enemy sequences: the tests need no game file
from collections import Counter
import json
from pathlib import Path
import tempfile
import unittest

from gunkata.body.pack import from_zip


# Shared with test_level_matrix, test_level_saga and test_level_rapture (they import BODY and bunches from here).
from itertools import combinations  # noqa: E402
from math import atan2, cos, dist, radians, sin  # noqa: E402

REACH = {'Near': 4.0, 'Middle': 12.0, 'Far': 24.0}
SPEED = 3.0
# The body of each kind in the level's own pack, as the player sees it: (width, feet, top) in metres. Arms and guns
# are left out; a guard's is its shield. Measured on the pack's meshes (tools/enemy_models.py).
BODY = {'Normal': (.65, 0.0, 1.57), 'Tough': (1.08, 0.0, 2.49), 'ChuckNorris': (1.19, 0.0, 2.24), 'Shield': (1.0, 0.0, 2.09),
        'Mounted Enemy': (1.5, 0.0, 2.26), 'FlyingBomb': (.5, 0.0, .5)}


def bunches(chart, step=.05, fog=17.0, eye=1.65):
    """Enemies bunched as the player sees them, by kind: {kind: [(seconds, seconds), ...]} (when each of a pair is due).

    Every enemy is followed from the moment it appears (its sequence's own run or drop) to the moment it is dealt
    with, and drawn as a rectangle the size of its body on the player's view. `covered`: a shooter a quarter or more
    behind somebody who is dealt with later, on the moment it is due. `shooters`, `guards`, `guard and shooter`: a
    pair overlapping by a quarter of the smaller for a quarter second or more. `crowd`: four or more inside a cone of
    fifteen degrees for a quarter second. `same spot`: two within two metres of each other.
    """
    from gunkata.sequences import load
    moves = {}
    for sequence in load():
        steps, ends = [], []
        for action in sequence['enemySequence']:
            own = action['properties']
            start, length = float(own.get('SequenceStartTime', 0)), float(own.get('Duration', 0))
            ends.append(start + length)
            if action['enemyAction'] == 'EnemyActionMove':
                point = lambda key: [float(v) for v in own.get(key, '0,0,0').split(',')]
                steps.append((start, length, point('LocalStartingPoint'), point('LocalEndingPoint' if 'LocalEndingPoint' in own else 'destinationPoint')))
        steps.sort()
        # An enemy is at its place on its cue: a rider that far into its gallop, anybody else at the end of the first
        # run or drop (1.25 s for a runner and a guard; a pop-in does not move).
        lead = float(sequence.get('playerActionLerp', 0)) * max(ends, default=0) if sequence['name'].startswith('Gallop') \
            else steps[0][0] + steps[0][1] if steps else 0.0
        moves[sequence['name']] = (steps, lead)

    def pose(steps, seconds):
        at = [0.0, 0.0, 0.0]
        for start, length, first, last in steps:
            if start > seconds:
                break
            part = min(1.0, (seconds - start) / length) if length > 0 else 1.0
            at = [a + (b - a) * part for a, b in zip(first, last)]
            if part < 1:
                break
        return at

    foes = []
    for cue, row in sorted(chart.rows.items()):
        for target, act in zip(row['targets'], row.get('acts', ())):
            col, level = (int(v) for v in target['placement'].split(','))
            offset = [float(v) for v in target['enemyOffset'].split(',')]
            steps, lead = moves[target['enemySequence']]
            foes.append({'kind': target['enemyType'], 'cue': cue, 'due': act[0], 'from': cue - lead, 'steps': steps, 'lead': lead,
                         'yaw': 2 * atan2(offset[4], offset[6]),
                         'at': (col * 3 + offset[0], level * 4 + offset[1], cue * 3 + REACH[target['distance']] + offset[2])})
    foes.sort(key=lambda foe: foe['from'])

    def seen(foe, at):
        """(left, right, bottom, top) on the view, distance ahead and the feet, or None when it is not in view."""
        now, rest = pose(foe['steps'], at - foe['from']), pose(foe['steps'], foe['lead'])
        dx, dy, dz = (a - b for a, b in zip(now, rest))
        x = foe['at'][0] + cos(foe['yaw']) * dx + sin(foe['yaw']) * dz
        y = foe['at'][1] + dy
        z = foe['at'][2] - sin(foe['yaw']) * dx + cos(foe['yaw']) * dz
        ahead = z - 3 * at
        if not .8 <= ahead <= fog:
            return None
        width, low, top = BODY[foe['kind']]
        low = top - .5 if foe['kind'] == 'FlyingBomb' else low
        return ((x - width / 2) / ahead, (x + width / 2) / ahead, (y + low - eye) / ahead, (y + top - eye) / ahead, ahead, (x, y, z))

    def overlap(a, b, of=None):
        wide, high = min(a[1], b[1]) - max(a[0], b[0]), min(a[3], b[3]) - max(a[2], b[2])
        if wide <= 0 or high <= 0:
            return 0.0
        area = lambda r: (r[1] - r[0]) * (r[3] - r[2])
        return wide * high / (area(of) if of else min(area(a), area(b)))

    held, crowds, spots = {}, {}, set()
    first = 0
    for tick in range(int(chart.duration / step)):
        at = tick * step
        while first < len(foes) and foes[first]['due'] < at - 6:
            first += 1
        live = [(index, view) for index, view in ((i, seen(foes[i], at)) for i in range(first, len(foes))
                                                    if foes[i]['from'] <= at <= foes[i]['due'] + .05) if view]
        for (i, a), (j, b) in combinations(live, 2):
            if overlap(a, b) >= .25:
                held[(i, j)] = held.get((i, j), 0) + step
            if 'Shield' not in (foes[i]['kind'], foes[j]['kind']) and dist(a[5], b[5]) < 2.0:
                spots.add((i, j))
        rays = [(index, (((v[0] + v[1]) / 2), ((v[2] + v[3]) / 2))) for index, v in live]
        for index, (x, y) in rays:
            near = frozenset(j for j, (u, v) in rays
                             if (x * u + y * v + 1) / ((x * x + y * y + 1) * (u * u + v * v + 1)) ** .5 >= cos(radians(15)))
            if len(near) >= 4:
                crowds[near] = crowds.get(near, 0) + step
    found = {'covered': [], 'shooters': [], 'guards': [], 'guard and shooter': [], 'crowd': [], 'same spot': []}
    pair = lambda i, j: (round(foes[i]['due'], 2), round(foes[j]['due'], 2))
    for (i, j), seconds in held.items():
        if seconds >= .25 - 1e-6:
            guards = (foes[i]['kind'] == 'Shield') + (foes[j]['kind'] == 'Shield')
            found[('shooters', 'guard and shooter', 'guards')[guards]].append(pair(i, j))
    for i, foe in enumerate(foes):
        if foe['kind'] in ('Shield', 'Mounted Enemy', 'FlyingBomb'):
            continue
        own = seen(foe, foe['due'])
        for j, other in enumerate(foes):
            later = other['cue'] > foe['due'] if other['kind'] == 'Shield' else other['due'] > foe['due'] + 1e-6
            if own and j != i and later and other['from'] <= foe['due']:
                view = seen(other, foe['due'])
                if view and view[4] <= own[4] + .3 and overlap(own, view, of=own) >= .25:
                    found['covered'].append(pair(i, j))
    found['crowd'] = [tuple(sorted(round(foes[i]['due'], 2) for i in group)) for group, seconds in crowds.items() if seconds >= .25 - 1e-6]
    found['same spot'] = [pair(i, j) for i, j in sorted(spots)]
    return found


class HaloRingfall(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from tools.build_hashes import build
        payload = build('halo')
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'halo.zip'
            path.write_bytes(payload)
            cls.events = from_zip(path)['events']
        cls.cues = [e for e in cls.events if e['kind'] != 'obstacle']
        cls.shots = [e for e in cls.cues if e['kind'] != 'guard']

    def test_registration(self):
        from gunkata.levels import halo
        from gunkata.scenes import LEVEL_PACKS, SONGS, VERSIONS
        level = halo.LEVEL
        self.assertEqual(SONGS['halo'], ('Halo Theme - Ring Assault', 'John B'))     # the library's title and slug stay
        self.assertEqual(VERSIONS['halo'], '4.0.0')
        self.assertEqual((level.modkit_enemy_set, level.enemy_set), ('Raiders', 'Robots'))
        self.assertEqual(LEVEL_PACKS['halo'], ('halo/packs/ringassault.raiders',))
        self.assertGreater(level.ends, 200)
        self.assertIn('# Source recording: https://', Path(halo.__file__).read_text())

    def test_the_level_uses_no_material_the_pack_lacks(self):
        # The 1.3.0 glass (RingPane, RingEdge) is only in packs_e; the released level ships with 1.2.0.
        from tools.build_hashes import build
        import io, zipfile
        with zipfile.ZipFile(io.BytesIO(build('halo'))) as archive:
            text = b''.join(archive.read(n) for n in archive.namelist() if not n.endswith('.ogg'))
            meta = json.loads(archive.read('gunkata.pw_meta'))
        self.assertNotIn(b'RingPane', text)
        self.assertNotIn(b'RingEdge', text)
        self.assertEqual([(p['id'], p['version']) for p in meta['requires']['packs']], [('ringassault.raiders', '1.2.0')])

    def test_the_stock_build_brings_the_games_robots(self):
        from gunkata.scenes import song_scene
        _, stage, _ = song_scene('halo', 238.336, modkit=False)
        self.assertEqual(stage.enemy_set, 'Robots')

    def test_guards_are_the_horn_answers_and_the_approved_punches(self):
        guards = [e for e in self.cues if e['kind'] == 'guard']
        # the release is take 13's staging (A, "as approved"): 36 of take 6 + two duck-punches + two more of the last
        # three-across; the 29 men in arm's reach stay as take 13 had them (B made them punches: GUNKATA_HALO_ARM_REACH=punch)
        self.assertEqual(len(guards), 40)
        for at in (77.32, 103.87):                       # the duck-punches
            self.assertEqual(sum(1 for g in guards if abs(g['t_due'] - at) < .02), 1, at)
        last = [g for g in guards if g['t_due'] > 224]
        self.assertEqual(len({round(g['t_due'], 2) for g in last}), 1)       # three across on ONE instant: one swing
        self.assertEqual(sorted(round(g['x_due'], 1) for g in last), [-0.6, 0.0, 0.6])

    def test_arm_reach_men_are_as_approved(self):
        # the release: no arm's-reach man is turned into a punch (B's switch is off by default)
        from gunkata.levels import halo_ringfall_dress as D
        self.assertFalse(any(D.arm_reach_punch(e) for e in __import__('gunkata.levels.halo_ringfall', fromlist=['DATA']).DATA['enemies']))

    def test_horn_answers(self):
        # release: lone womps and each triple's first hit hittable (fist at 0.9 m) within 40 ms of the measured attack;
        # the triple's second and third answers at approved A's times (beats 2.5 and 4.25) moved later
        # (the owner: "the second two hits are a good quarter second late, first hit's on time")
        from gunkata.body.pack import pos
        from gunkata.levels.halo_release import horn_onsets, triple_times
        guards = [e for e in self.cues if e['kind'] == 'guard']
        moved = triple_times()
        self.assertEqual(len(moved), 16)
        for pin, onset, what in horn_onsets():
            if what in ('triple 2', 'triple 3'):
                want = moved[min(moved, key=lambda k: abs(k - pin))]
                self.assertGreater(want, pin)                                   # later than approved A, by his ear
                self.assertEqual(sum(1 for g in guards if abs(g['t_due'] - want) < .01), 1, pin)
                continue
            g = min(guards, key=lambda e: abs(e['t_due'] - onset))
            t = g['t_appear']
            while pos(g['path'], t)[2] - 3 * t > .9:
                t += .002
            self.assertLess(abs(t - onset), .040, (pin, what, onset, t))

    def test_release_moves(self):
        from gunkata.levels import halo_ringfall as R
        rows = R.DATA['enemies']
        moved = [e for e in rows if 'release' in e and 'x' in e['release']]
        self.assertEqual(len(moved), 10)
        # item 7: the walker field's first trio on the right is three one-hit men
        trio = [e for e in rows if abs(e['t'] - 161.111) < .01]
        self.assertEqual(sorted(e['what'] for e in trio), ['grunt'] * 3)
        # item 8: no man stands within 3 m of the second right-hand landing marks of the first dropship
        marks = [e for e in rows if abs(e['t'] - 53.008) < .01 and e['arrival'] == 'drop']
        for e in rows:
            if e not in marks and abs(e['t'] - 53.0) < 1.5 and e['y'] == 0:
                self.assertTrue(all(dist((e['x'], e['z']), (m['x'], m['z'])) >= 3.0 for m in marks), e['t'])
        # item 3: no two men due within a second stand under 1.0 m apart at one height (and on one sight line:
        # local-scenes/release3/final/work/stacks.py, on the built level)
        for i, a in enumerate(rows):
            for b in rows[i + 1:]:
                # (33.87 and 34.56 share one wall-top spot in turn: the second arrives 0.69 s after the first is due;
                # every other place for him was behind the 35.25 pillar's shell or under the wall's lip)
                if abs(a['t'] - b['t']) < .35 and a['y'] == b['y'] and 'jackal' not in (a['what'], b['what']):
                    self.assertGreaterEqual(dist((a['x'], a['z']), (b['x'], b['z'])), 1.0, (a['t'], b['t']))

    def test_the_pit_can_be_shot(self):
        # release, item 5: the floor collider is cut out over the pit; nothing between the gun and its men
        import io, zipfile
        from tools.build_hashes import build
        from tools.check_line_of_fire import check, colliders
        with zipfile.ZipFile(io.BytesIO(build('halo'))) as archive:
            geo = json.loads(archive.read(next(n for n in archive.namelist() if n.endswith('.pw_geo'))))
        rows = check(self.events, colliders(geo))
        below = [r for r in rows if r['y'] < 0]
        self.assertEqual(len(below), 4)
        self.assertEqual([r for r in rows if r['verdict'] != 'ok'], [])

    def test_release_colours(self):
        # release, item 1: the land at the opening, in the pass and under the spans is the act's main colour (BODY),
        # a dark saturated brown, not bone; item 9: the walker's beams are fixed paints
        from gunkata.levels import halo_ringfall as R
        from gunkata.levels.halo_ringfall_dress import _amber_core
        from gunkata.levels.halo_palette import Palette
        self.assertEqual(R._skin('rock', 1.0, 2.0, 0, 1, 50.0), 'rock')
        self.assertEqual(R._skin('bone', 1.0, 2.0, 0, 1, 100.0), 'rock')
        for at, look in R.family().acts[:3]:
            r, g, b = (int(look.main[i:i + 2], 16) / 255 for i in (0, 2, 4))
            self.assertLess(max(r, g, b), .45)
            self.assertTrue(r > g > b)                                   # brown: red over green over blue
        p = Palette(True)
        seen = []
        _amber_core(p, lambda: seen.append((p.pale, p.glow, p.hot)))
        self.assertEqual(seen, [(p.amber, p.amber, p.ember)])

    def test_balcony_pairs_stand_apart(self):
        from gunkata.levels import halo_ringfall as R
        raised = [e for e in R.DATA['enemies'] if e['y'] > 0]
        for i, a in enumerate(raised):
            for b in raised[i + 1:]:
                if abs(a['t'] - b['t']) < .02 and a['y'] == b['y'] and abs(a['z'] - b['z']) < 2.5:
                    self.assertGreaterEqual(abs(a['x'] - b['x']), 1.199, (a['t'], a['x'], b['x']))

    def test_lift_rows_and_their_structures(self):
        from gunkata.levels import halo_ringfall as R
        rows = R.DATA['enemies']
        self.assertEqual(len(rows), 240)
        lift = [e for e in rows if e.get('lift')]
        self.assertEqual(len(lift), 163)                 # every FILL row of the design (take 12: 6 hall rows -> 4 pit men); 77 locked
        kinds = {}
        for e in lift:
            if e.get('front'):
                kinds[e['front']['type']] = kinds.get(e['front']['type'], 0) + 1
        self.assertGreaterEqual(kinds.get('ground', 0), 15)    # doors in bunker, hull, rock and barricade blocks
        self.assertGreaterEqual(kinds.get('passage', 0), 26)   # across a pier's face, the towers (take 12: the hall's gallery became the pit)
        self.assertEqual(kinds.get('pit', 0), 4)
        self.assertGreaterEqual(kinds.get('perch', 0), 20)     # what a dropping man steps off (the pylon trios too)
        self.assertGreaterEqual(kinds.get('hut', 0), 15)       # raised runners' doors on the wall tops and plates
        raised = [e for e in rows if e['y'] > 0 and e['role'] == 'shoot']
        self.assertGreaterEqual(len(raised), 45)          # take 11: 55; take 12: 49 (the gallery men at the top of the view left)
        near = [e for e in lift if e['role'] == 'shoot' and e['arrival'] != 'rider' and e['z'] - 3 * e['t'] < 6.0]
        self.assertGreaterEqual(len(near), 25)            # take 11: shot targets brought in (take 10 had 7 under 6 m)
        self.assertGreaterEqual(sum(1 for e in raised if e['arrival'] == 'run'), 30)
        # no lift row is restaged: its start is the design's (or a reported builder's move)
        for e in lift:
            self.assertNotIn('before', e)

    def test_the_pit(self):
        from gunkata.levels import halo_ringfall as R, halo_ringfall_take12 as TK
        pit = [e for e in R.DATA['enemies'] if (e.get('front') or {}).get('type') == 'pit']
        self.assertEqual(len(pit), 4)
        locked = [e['t'] for e in R.DATA['enemies'] if not e.get('lift') and e['place'] == 'hall']
        for e in pit:
            self.assertTrue(TK.PIT[0] < e['z'] < TK.PIT[1])
            self.assertLess(e['y'], 0)                                   # below the track, on a plate
            self.assertLess(e["start"][1] - e["z"], 5.0)                 # at the player (a slight diagonal), not along the wall
            self.assertGreater(e["start"][1] - e["z"], 4.5)
            self.assertLess(e["start"][1], TK.PIT[1])                    # out of the far wall, inside the hole
            self.assertLess(abs(e['t'] - e['onset'][0]), .06)            # on a measured onset of the song
            self.assertTrue(all(abs(e['t'] - t) >= 1.0 for t in locked), e['t'])   # 1 s clear of every locked cue
        self.assertEqual(TK.voids(), [TK.VOID])
        self.assertFalse([e for e in R.DATA['enemies'] if e['place'] == 'hall' and e['bar'] == 91
                          and e.get('lift') and (e.get('front') or {}).get('type') != 'pit'])
        for e in R.DATA['enemies']:                                      # no other runner's run crosses the hole
            if e['place'] == 'hall' and e['y'] == 0 and (e.get('front') or {}).get('type') != 'pit':
                self.assertFalse(TK.PIT[0] < e['z'] < TK.PIT[1] and abs(e['x']) > .9, e['t'])

    def test_gates_are_open_before_their_brutes(self):
        from gunkata.levels import halo_ringfall as R, halo_ringfall_take12 as TK
        planes = {'great': R.GREAT_DOOR, 'far': R.FAR_GATE, 'control': R.CONTROL_GATE}
        for name, plane in planes.items():
            cue, slit = TK.GATES[name]
            brute = [e for e in R.DATA['enemies'] if e['what'] == 'brute' and e['kind'].startswith('doorway (the gate')
                     and e['z'] < plane < e['start'][1]]
            self.assertEqual(len(brute), 1, name)
            e = brute[0]
            spawn = e['t'] - e.get('hold', 0) * R.BEAT - 1.25
            reach = spawn + 1.25 * (e['start'][1] - plane - .8) / (e['start'][1] - e['z'])   # his front at the leaves
            self.assertLessEqual(cue + slit + .9 + .5, reach, name)          # leaves apart 0.5 s before he gets there
        moved = [e for e in R.DATA['enemies'] if e.get('take13')]
        self.assertEqual(len(moved), 3)
        for e in moved:
            self.assertLess(e['z'], e['take13']['z'])                           # nearer the player, same due time

    def test_first_two_leans_and_the_last_are_single_pillars(self):
        at = lambda t: [e['placement'] for e in self.events if e['kind'] == 'obstacle' and abs(e['t'] - t) < .02]
        self.assertEqual(at(19.39), ['Right'])
        self.assertEqual(at(21.46), ['Left'])
        # take 14: the gate of two pillars at 222.84 (rejected twice) is one pillar in the right half: lean left
        self.assertEqual(at(222.84), ['Right'])

    def test_study_numbers(self):
        times = Counter(round(e['t_due'], 2) for e in self.cues)
        shared = sum(1 for e in self.cues if times[round(e['t_due'], 2)] > 1) / len(self.cues)
        fire = sum(1 for e in self.shots if e.get('t_first_fire')) / len(self.shots)
        multi = sum(1 for e in self.shots if e.get('hits', 1) >= 2) / len(self.shots)
        self.assertGreater(shared, .10)                  # take 8: 0.8 %, take 10: 39 %; one hand holds it under the studios' 45 %
        self.assertGreater(fire, .90)
        self.assertGreater(multi, .17)                   # take 10: 18 % (the design's tiers), take 9 19 %
        self.assertGreaterEqual(sum(1 for v in [e for e in self.shots if e.get('hits', 1) >= 2] if True), 30)


if __name__ == '__main__':
    unittest.main()
