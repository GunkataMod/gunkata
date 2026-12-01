import sequence_fixture  # noqa: F401  synthetic enemy sequences: the tests need no game file
from io import BytesIO
from itertools import combinations
import json
from math import atan2, cos, degrees, dist, radians, sin
import unittest
from zipfile import ZipFile

from test_export import ogg_identification_fixture
from gunkata.export import build_scene
from gunkata.scenes import SONGS, song_scene

KEY = 'pirates'
FULL = 183.577           # the recording's length: the chart is written to the whole song
REACH = {'Near': 4.0, 'Middle': 12.0, 'Far': 24.0}
SPEED = 3.0
# The body of each kind in the level's own pack, as the player sees it: (width, feet, top) in metres. Arms and guns
# are left out; a guard's is its hatch grating. From the pack's meshes (pirates_enemies; the preview sheet).
BODY = {'Normal': (.45, 0.0, 1.93), 'Tough': (.7, 0.0, 2.46), 'ChuckNorris': (1.0, 0.0, 2.6), 'Shield': (1.1, 0.0, 2.16),
        'Mounted Enemy': (1.4, 0.0, 2.18), 'FlyingBomb': (.5, 0.0, .5)}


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


def script(node, signal):
    """The steps of `node`'s tween on `signal`, read back from what the exporter writes: [('W', s) or (kind, a, b, s)]."""
    found = [part['Script'] for part in node.components if part.get('type') == 'ScriptedTween' and part['Name'] == signal + node.name]
    assert len(found) == 1, (node.name, signal)
    tokens, steps = found[0].split(';')[:-1], []
    while tokens:
        head = tokens.pop(0)
        if head.startswith('W'):
            steps.append(('W', float(head[1:])))
        else:
            a, b, seconds = (tokens.pop(0) for _ in range(3))
            vector = lambda text: tuple(float(v) for v in text.split(','))
            steps.append((head[0], vector(a), vector(b), float(seconds)))
    return steps


class PiratesLevelTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from gunkata.levels import pirates, pirates_chart, pirates_places
        cls.pirates, cls.places = pirates, pirates_places
        cls.chart = pirates_chart.pirates_chart(FULL)
        cls.bars = pirates_chart.BARS
        cls.what = pirates.plan(cls.chart)
        cls.where = cls.what['where']
        cls.world = pirates.world_of(cls.chart, modkit=True)
        cls.stage = song_scene(KEY, FULL, modkit=True)[1]

    def t(self, bar, beat=1.0):
        return self.chart.time(self.chart.bar(bar, beat))

    def bar_of(self, seconds):
        return int(self.chart.beat_at(seconds) // 4) + 1

    def enemies(self):
        """(row seconds, x, y, z, target) of every enemy, where it stands when it appears."""
        for seconds, row in self.chart.rows.items():
            for target in row['targets']:
                col, level = (int(v) for v in target['placement'].split(','))
                offset = [float(v) for v in target['enemyOffset'].split(',')]
                yield seconds, col * 3 + offset[0], level * 4 + offset[1], seconds * 3 + REACH[target['distance']] + offset[2], target

    def fired(self):
        return dict((name, seconds) for seconds, name in self.stage.events)

    def test_every_difficulty_builds_for_both_games(self):
        for modkit in (False, True):
            for difficulty in ('Hard', 'Normal', 'Easy'):
                with self.subTest(modkit=modkit, difficulty=difficulty):
                    draft, stage, _ = song_scene(KEY, FULL, modkit=modkit, difficulty=difficulty)
                    scene = build_scene(draft, title=SONGS[KEY][0], artist=SONGS[KEY][1],
                                        audio=ogg_identification_fixture(FULL), stage=stage)
                    with ZipFile(BytesIO(scene)) as archive:
                        level = json.loads(archive.read('level.pw'))
                        self.assertEqual(level['sceneDisplayName'], SONGS[KEY][0])
                        self.assertIsInstance(level['previewTime'], int)
                        self.assertEqual(level['obstacleSet'], 'Hidden' if modkit else 'Rocks')
                        art = json.loads(archive.read(level['sharedLevelArt']))
                    for ranges in ('staticCullingRanges', 'dynamicCullingRanges'):
                        self.assertTrue(all(group['members'] for group in art[ranges]))

    # ---- the chart
    def test_the_chart_has_no_problems_and_is_balanced(self):
        _, problems = self.chart.report()
        self.assertEqual(problems, [])
        _, flags = self.chart.workout()
        self.assertEqual(flags, [])

    def test_the_bar_before_each_jump_holds_no_enemy(self):
        # Bars 13, 37 and 85 come before the drums (bar 14, +4 dB), the first drop (38, +11 dB) and the last drop
        # (86, +6 dB): tools/listen.py. Obstacles are allowed there; enemies and strikes are not.
        busy = {self.bar_of(hit[0] + 1e-3) for hit in self.chart.hits}
        for bar in (13, 37, 85):
            self.assertNotIn(bar, busy, f'bar {bar}')

    def test_nobody_is_shot_while_the_music_is_quiet(self):
        # Bars 1 to 5 (the orchestra's first hits, under -14 dB) and 55 to 57 (the cave's hush) are footwork only.
        for hit in self.chart.hits:
            bar = self.bar_of(hit[0] + 1e-3)
            self.assertFalse(bar <= 5 or 55 <= bar <= 57, f'{hit[0]:.2f}s')

    def test_each_drop_lands_on_a_broadside_and_the_crane_on_a_guard_for_each_hand(self):
        # Broadside: the drums' entry (14), the first drop (38) and the beast's eruption (86, beat 3) land on a wall of
        # three pop-ins on one side of the lane, the ship's guns firing; the crane (46) on a guard for each hand.
        for bar, beat in ((14, 1), (38, 1), (86, 3)):
            wall = [hit for hit in self.chart.hits if hit[1] != 's' and abs(hit[0] - self.t(bar, beat)) < .02]
            self.assertEqual(len(wall), 3, bar)
            self.assertEqual(len({hit[2] > 0 for hit in wall}), 1, bar)
            self.assertTrue(all(hit[2] != 0 for hit in wall), bar)
        guards = [hit for hit in self.chart.hits if hit[1] == 's' and abs(hit[0] - self.t(46)) < .02]
        self.assertEqual(sorted(hit[2] for hit in guards), [-.5 / 3, .5 / 3])

    def test_opposite_leans_are_never_closer_than_the_built_in_charts_allow(self):
        leans = []
        for seconds, row in sorted(self.chart.rows.items()):
            sides = {o['placement'] for o in row['obstacles'] if o['type'] == 'Sidestep'}
            sides |= {('Left' if float(o['localOffset'].split(',')[0]) < 0 else 'Right') for o in row.get('dynamic', ())
                      if o['type'] == 'Sidestep'}
            if len(sides) == 1:
                leans.append((seconds, sides.pop()))
        for (a, left), (b, right) in zip(leans, leans[1:]):
            if left != right:
                self.assertGreaterEqual(b - a, .8)                 # at 135 BPM never one beat apart

    def test_the_sword_fights_are_clashes_and_duels_never_a_lone_guard(self):
        # Broadside's strikes: a clash after an exchange (a guard for each hand, two centre blows, a one-two) and
        # four duels of six to ten, each in its own rhythm; never a guard on its own. Fewer strikes than the old house
        # rule (21 a minute), more leaning and ducking: the body works at least as hard as the chart before.
        minutes = self.pirates.LEVEL.ends / 60
        guards = sorted(hit for hit in self.chart.hits if hit[1] == 's')
        self.assertTrue(13.0 <= len(guards) / minutes <= 17.0, len(guards) / minutes)
        beats = [self.chart.beat_at(hit[0]) for hit in guards]
        for index, beat in enumerate(beats):
            others = beats[:index] + beats[index + 1:]
            self.assertTrue(any(abs(beat - other) <= 2.0 + 1e-6 for other in others), f'lone guard at {guards[index][0]:.2f}s')
        runs, run = [], [guards[0]]
        for hit in guards[1:]:
            shot = any(run[-1][0] < h[0] < hit[0] for h in self.chart.hits if h[1] != 's')
            if self.chart.beat_at(hit[0]) - self.chart.beat_at(run[-1][0]) <= 3.0 + 1e-6 and not shot:
                run.append(hit)
            else:
                runs.append(run)
                run = [hit]
        runs.append(run)
        duels = [r for r in runs if len(r) >= 6]
        self.assertEqual([self.bar_of(r[0][0] + 1e-3) for r in duels], [46, 50, 78, 99])
        shape = lambda r: tuple((round(self.chart.beat_at(h[0]) - self.chart.beat_at(r[0][0]), 2), round(h[2] * 3, 1)) for h in r)
        self.assertEqual(len({shape(r) for r in duels}), 4)                    # each in its own rhythm
        for r in duels:                                                         # none runs in behind another
            for side in (-1, 1):
                beats = [self.chart.beat_at(h[0]) for h in r if h[2] * side > 0]
                self.assertTrue(all(b - a >= 3.0 - 1e-6 for a, b in zip(beats, beats[1:])), r)
        self.assertGreaterEqual(len(self.chart.hits) / minutes, 60.0)
        squats = sum(1 for row in self.chart.rows.values() for o in row['obstacles'] + list(row.get('dynamic', ()))
                     if o['type'].startswith('Limbo'))
        leans = sum(1 for row in self.chart.rows.values() for o in row['obstacles'] + list(row.get('dynamic', ()))
                    if o['type'] == 'Sidestep')
        self.assertGreaterEqual(squats / minutes, 6.0)          # the chart before: 4.5 squats and 9.3 leans a minute
        self.assertGreaterEqual(leans / minutes, 10.0)

    def test_nobody_is_bunched_on_top_of_anybody_else(self):
        found = bunches(self.chart)
        minutes = self.pirates.LEVEL.ends / 60
        self.assertEqual(found['covered'], [])
        self.assertEqual(found['shooters'], [])
        self.assertEqual(found['crowd'], [])
        self.assertEqual(found['same spot'], [])
        self.assertLessEqual(len(found['guards']) / minutes, 2.05, found['guards'])
        self.assertLessEqual(len(found['guard and shooter']) / minutes, 5.35, found['guard and shooter'])

    # ---- where enemies stand and how they arrive
    def test_every_raised_enemy_stands_on_a_platform_of_its_place(self):
        pads = [(member['name'], tuple(float(v) for v in member['point'].split(',')[:3])) for member in self.world.static
                if member['name'] in ('PiratesPortPad', 'PiratesCavePad', 'PiratesDeckPad')]
        asked = [(x, y, z) for _, x, y, z, target in self.enemies()
                 if abs(y) > .5 and target['enemyType'] not in ('FlyingBomb', 'Mounted Enemy', 'Shield')]
        self.assertGreater(len(asked), 25)
        for x, y, z in asked:
            near = [name for name, (a, b, c) in pads if abs(x - a) < .3 and abs(y - b) < .2 and abs(z + .25 - c) < .6]
            self.assertTrue(near, (x, y, z))
            self.assertEqual(near[0], f'Pirates{self.places.shell_style(self.where, z)}Pad')
        self.assertEqual(self.chart.perches, [])

    def test_every_pop_in_arrives_through_the_world_and_its_prop_is_gone_before_it_appears(self):
        from gunkata.levels import pirates_places as L
        arrivals = {}
        for member, wake, until in self.world.active:
            name = member['name']
            if name.startswith(('PiratesSurfRise', 'PiratesRunOut', 'PiratesGoldRise', 'PiratesSwing')):
                arrivals[int(''.join(ch for ch in name if ch.isdigit()))] = name
        spots = list(L.pop_ins(self.chart))
        self.assertEqual(sorted(arrivals), list(range(len(spots))))
        fired = {}
        for seconds, name in self.stage.events:
            fired.setdefault(name, seconds)
        for index, (appears, x, z, kind) in enumerate(spots):
            name = arrivals[index]
            root = self.world.models[name]
            signal = next(s for s in fired if s.startswith(name) and s[len(name):] in ('Rises', 'Runs', 'Swings'))
            body = next(node for node in _walk(root) if node.name == name + 'Body')
            steps = script(body, signal)
            clock = fired[signal]
            for step in steps:
                if step[0] == 'S' and step[2] == (.001, .001, .001):
                    break
                clock += step[1] if step[0] == 'W' else step[3]
            gone = clock + step[3]
            self.assertLess(gone, appears - .04, name)               # never there on the enemy's own second
            self.assertGreater(gone, appears - .3, name)             # and there until just before it

    # ---- the world
    def test_every_ordinary_obstacle_has_a_shell_in_the_style_of_its_place(self):
        shells = {}
        for member in self.world.static:
            if member['name'].startswith('ShellPirates'):
                x, _, z = (float(v) for v in member['point'].split(',')[:3])
                shells[(round(x, 3), round(z, 2))] = member['name']
        count = 0
        for row in self.chart.beat_data():
            for obstacle in row['obstacles']:
                count += 1
                z = round(float(row['time']) * 3 + .5, 2)
                found = [name for (x, at), name in shells.items() if abs(at - z) < .02]
                self.assertTrue(found, row['time'])
                self.assertIn(self.places.shell_style(self.where, z), found[0], row['time'])
        self.assertEqual(count, len(shells))
        for style in ('Port', 'Cave', 'Deck'):
            name = f'ShellPirates{style}Pillar'
            if name not in self.world.models:
                continue
            points = [p for _, tri in self.world.models[name].world_triangles() for p in tri if p[1] < 3.99]
            for axis in (0, 2):
                self.assertLessEqual(max(p[axis] for p in points) - min(p[axis] for p in points), .75 + .025, style)
                self.assertGreaterEqual(max(p[axis] for p in points) - min(p[axis] for p in points), .74, style)

    def test_each_tentacle_is_in_place_before_its_obstacle_rises_and_no_wider_than_it(self):
        from gunkata.levels import pirates_beast as X
        fired = self.fired()
        self.assertGreaterEqual(len(self.chart.tentacles), 5)
        rising = {round(float(row['time']), 3) for row in self.chart.beat_data() if row['dynamicObstacles']}
        for index, (beat, kind, x) in enumerate(self.chart.tentacles):
            cue = self.chart.time(beat)
            self.assertIn(round(cue, 3), rising)
            name = f'PiratesTentacle{index}'
            signal = name + ('Bursts' if kind == 'Sidestep' else 'Slams')
            body = self.world.models[name].children[0]
            steps = script(body, signal)
            settled = fired[signal] + steps[0][3] + steps[1][3]
            self.assertLessEqual(settled, cue - (2.0 if kind == 'Sidestep' else 4.0), name)   # a bar's loop is seen from 13 m off
            rest = body.at
            local = [tuple(a - b for a, b in zip(p, rest)) for _, tri in body.world_triangles() for p in tri]
            low = [p for p in local if 0 < p[1] < 1.3]
            if kind == 'Sidestep':
                self.assertLessEqual(max(p[0] for p in low) - min(p[0] for p in low), .75 + 2 * .13, name)   # round, holding the pillar
            else:
                beam = [p for p in local if abs(p[0]) < 1.2 and 0 < p[1] < 2.13]          # up to the collider's top
                self.assertGreaterEqual(min(p[1] for p in beam), 1.375 - .13, name)   # at most a few centimetres under the bar's underside
                self.assertLessEqual(max(abs(p[2]) for p in beam), .375 + .13, name)     # round, within 13 cm of the collider's faces
            self.assertLess(X.LEAD, 5.0)

    def test_every_obstacle_is_wholly_covered_by_its_prop_at_the_moment_of_contact(self):
        """From straight ahead, at the cue, every point of the collider's near face is behind a prop's surface no
        more than a few centimetres in front of it: nothing of the game's (invisible) obstacle is bare."""
        from gunkata.obstacle_shells import CENTRES, UNDERSIDE
        from gunkata.levels import pirates_beast as X
        world, fired = self.world, self.fired()
        static = {}
        for member in world.static:
            x, y, z = (float(v) for v in member['point'].split(',')[:3])
            q = [float(v) for v in member['point'].split(',')[3:7]]
            static.setdefault(round(z, 1), []).append((member['name'], (x, y, z), q))
        active = {member['name']: [float(v) for v in member['point'].split(',')[:3]] for member, _, _ in world.active}
        checked = 0
        for row in self.chart.beat_data():
            cue = float(row['time'])
            zc = cue * 3 + .5
            things = [(o['type'], CENTRES.get(o.get('placement'), 0.0)) for o in row['obstacles']]
            things += [(o['type'], float(o['localOffset'].split(',')[0])) for o in row['dynamicObstacles']]
            for kind, xc in things:
                tris = []
                for zz in (round(zc, 1), round(zc - .1, 1), round(zc + .1, 1)):
                    for name, (x, y, z), q in static.get(zz, ()):
                        node = world.models[name]
                        flip = -1 if abs(q[1]) > .7 else 1                   # a yaw of 180
                        for _, tri in node.world_triangles():
                            tris.append(tuple((x + flip * p[0], y + p[1], z + flip * p[2]) for p in tri))
                for name, (x, y, z) in active.items():
                    if abs(z - zc) > 3 or not name.startswith(('PiratesTentacle', 'PiratesMast')):
                        continue
                    root = world.models[name]
                    signal = next(sig for sig, at in fired.items() if sig.startswith(name) and sig[len(name):] in ('Bursts', 'Slams', 'Falls'))
                    pose = pose_at(root, signal, cue - .02 - fired[signal])
                    for _, tri in root.world_triangles(pose=pose):
                        tris.append(tuple((x + p[0], y + p[1], z + p[2]) for p in tri))
                near = zc - .375
                if kind == 'Sidestep':
                    points = [(xc + dx, yy, near - .3) for dx in (-.33, 0, .33) for yy in (.2, 1.0, 2.0, 3.0, 3.8)]
                else:
                    low = UNDERSIDE[kind]
                    points = [(xx, low + dy, near - .3) for xx in (-1.9, -1.0, 0.0, 1.0, 1.9) for dy in (.05, .37, .7)]
                    points += [(s * xx, yy, near - .3) for s in (-1, 1) for xx in (1.3, 1.95) for yy in (.2, 1.0)]
                close = [tri for tri in tris if min(p[2] for p in tri) < zc + .4 and max(p[2] for p in tri) > near - .1]
                for point in points:
                    self.assertTrue(_hits(point, close), f'{kind} at {cue:.2f}s: {point} is bare')
                # And the reverse: below head height, over the collider's own width, nothing of the prop stands more
                # than about 12 cm outside the collider (the player is never made to dodge more than it).
                if kind == 'Sidestep':
                    boxes = [((xc - .375, xc + .375), (0.0, 4.0), (zc - .375, zc + .375))]
                    wide = (xc - .505, xc + .505)
                else:
                    low = UNDERSIDE[kind]
                    boxes = [((-2.0, 2.0), (low, low + .75), (zc - .375, zc + .375))]
                    boxes += [(tuple(sorted((s_ * 2.0, s_ * 1.25))), (0.0, 2.0), (zc - .375, zc + .375)) for s_ in (-1, 1)]
                    wide = (-2.0, 2.0)

                def outside(q, box):
                    return max(max(lo - v, 0.0, v - hi) for v, (lo, hi) in zip(q, box))
                for tri in tris:
                    for q in tri:
                        if .05 < q[1] < 1.8 and wide[0] <= q[0] <= wide[1] and abs(q[2] - zc) < 1.5:
                            self.assertLessEqual(min(outside(q, box) for box in boxes), .13, f'{kind} at {cue:.2f}s: {q} stands proud')
                checked += 1
        self.assertGreaterEqual(checked, 40)
        self.assertGreaterEqual(X.LEAD, 4.0)

    def test_the_mast_is_down_across_the_deck_before_its_bar_rises(self):
        shot, cue = self.what['mast']
        self.assertIn(round(cue, 3), {round(float(row['time']), 3) for row in self.chart.beat_data() if row['dynamicObstacles']})
        root = self.world.models['PiratesMast']
        spar = root.children[0]
        steps = script(spar, 'PiratesMastFalls')
        down = self.fired()['PiratesMastFalls'] + sum(s[1] if s[0] == 'W' else s[3] for s in steps[:3])
        self.assertLessEqual(down, cue - 2.0)
        self.assertEqual(steps[2][2], (0.0, 0.0, -90.0))          # lying flat, across the lane

    def test_each_place_has_its_own_look_and_its_moments_fire_on_the_music(self):
        acts = [look for _, look in self.pirates.FAMILY.acts]
        self.assertEqual(len({look.main for look in acts}), len(acts))
        fired = self.fired()
        self.assertAlmostEqual(fired['PiratesBelfryGoes'], self.t(38), delta=.02)        # the belfry on the first drop
        self.assertAlmostEqual(fired['PiratesCraneJibBreaks'], self.t(46), delta=.02)    # the crane as the kick returns
        self.assertAlmostEqual(fired['PiratesChestWakesWakes'], self.t(62), delta=.02)   # the chest as the drums return
        self.assertAlmostEqual(fired['PiratesErupt0Rears'], self.t(86, 3), delta=.02)   # the beast on the last drop
        self.assertAlmostEqual(fired['PiratesEndComes'], self.t(101), delta=.02)
        # The black ship fires on the orchestra's hits.
        ship = self.world.models['PiratesBayShip']
        gun = next(node for node in _walk(ship) if node.name == 'PiratesBayShipFiresGun0')
        clock, volleys = fired['PiratesBayShipFires'], []
        for step in script(gun, 'PiratesBayShipFires'):
            if step[0] == 'W':
                clock += step[1]
            else:
                if step[1] == (.001, .001, .001):
                    volleys.append(clock)
                clock += step[3]
        for bar in (2, 6, 10, 12, 14):
            self.assertTrue(any(abs(v - self.t(bar)) < .03 for v in volleys), bar)

    def test_the_beast_takes_the_player_under_on_the_last_blow_and_the_picture_goes_black(self):
        pirates = self.pirates
        rises, under, black = self.what['end']
        self.assertAlmostEqual(under, self.t(102), places=4)
        self.assertAlmostEqual(black, self.t(103) + .6, places=4)
        self.assertEqual(pirates.FAMILY.acts[-1][1].main, '000000')
        self.assertAlmostEqual(pirates.FAMILY.acts[-1][0], black, delta=.01)
        self.assertTrue(1.0 <= pirates.LEVEL.ends - black <= 2.5)
        end = self.world.models['PiratesEnd'].children[0]
        sea = next(node for node in end.children if node.name == 'PiratesEndSea')
        steps = script(sea, 'PiratesEndComes')
        self.assertAlmostEqual(steps[0][1], under - rises, places=3)
        self.assertGreater(max(step[2][1] for step in steps if step[0] == 'T'), 1.65 + 1.0)   # the sea's surface ends above the eye
        dark = next(node for node in end.children if node.name == 'PiratesEndDark')
        self.assertAlmostEqual(rises + script(dark, 'PiratesEndComes')[0][1], black, places=3)
        # Nobody is left to shoot once the beast has the ship.
        self.assertLess(max(hit[0] for hit in self.chart.hits), under - .5)
        self.assertLess(max(self.chart.rows), under - 1.0)

    def test_no_stretch_of_the_song_goes_long_without_something_happening_in_the_world(self):
        happen = sorted({seconds for seconds, name in self.stage.events if name.startswith('Pirates')
                         and not name.endswith('Rides')})
        gaps = [(b - a, a) for a, b in zip([0.0, *happen], [*happen, self.t(103)])]
        self.assertLess(max(gaps)[0], 12.0, f'{max(gaps)[1]:.1f}s')

    def test_the_default_build_brings_its_own_enemies_and_the_stock_build_does_not(self):
        from gunkata.scenes import LEVEL_PACKS
        level = self.pirates.LEVEL
        self.assertEqual((level.modkit_enemy_set, level.enemy_set), ('CursedCrew', 'Normal'))
        self.assertEqual(LEVEL_PACKS[KEY], ('pirates/packs/blacktide.cursedcrew',))
        self.assertEqual(self.stage.enemy_set, 'CursedCrew')
        _, stage, _ = song_scene(KEY, FULL, modkit=False)
        self.assertEqual(stage.enemy_set, 'Normal')

    def test_every_moving_prop_wakes_before_its_event_and_has_a_model_of_its_own(self):
        fired = {}
        for seconds, name in self.stage.events:
            if name.startswith('Pirates'):
                fired.setdefault(name, seconds)
        placed = {}
        for group in self.stage.art['dynamicCullingRanges']:
            for member in group['members']:
                self.assertNotIn(member['name'], placed)
                placed[member['name']] = group['range']
        for signal, at in fired.items():
            owners = [name for name in placed if signal.startswith(name)]
            self.assertTrue(owners, signal)
            key = max(owners, key=len)
            lo, hi = (int(v) for v in placed[key].split(','))
            self.assertLessEqual(lo, int(at * 3 // 16), key)
            self.assertGreaterEqual(hi, int(at * 3 // 16), key)

    def test_public_text_names_nothing_trademarked(self):
        level = self.pirates.LEVEL
        from gunkata.levels import pirates_enemies as E
        pack = E.enemy_pack()
        text = ' '.join((level.title, level.briefing[1], E.PACK_ID, E.SET, pack.description)).lower()
        for word in ('caribbean', 'sparrow', 'barbossa', 'black pearl', 'kraken', 'davy jones', 'dutchman', 'disney', 'aztec'):
            self.assertNotIn(word, text)


def _state(steps, elapsed, rest):
    """The value a tween script holds `elapsed` seconds after its signal, for one kind of step ('T', 'R' or 'S')."""
    value, clock = rest, 0.0
    for step in steps:
        if step[0] == 'W':
            clock += step[1]
            continue
        kind, a, b, seconds = step
        if elapsed <= clock:
            break
        if elapsed >= clock + seconds:
            value = (kind, b)
        else:
            f = (elapsed - clock) / seconds if seconds else 1.0
            value = (kind, tuple(x + (y - x) * f for x, y in zip(a, b)))
        clock += seconds
    return value


def pose_at(root, signal, elapsed):
    """{node name: {'at':, 'rot':, 'scale':}} for every node of `root` that `signal` moves, `elapsed` seconds in."""
    from gunkata.modelkit import euler
    pose = {}
    for node in _walk(root):
        found = [part['Script'] for part in node.components if part.get('type') == 'ScriptedTween' and part['Name'] == signal + node.name]
        if not found:
            continue
        steps = script(node, signal)
        override = {}
        for kind in ('T', 'R', 'S'):
            mine = [step for step in steps if step[0] in (kind, 'W')]
            if not any(step[0] == kind for step in mine):
                continue
            first = next(step for step in mine if step[0] == kind)
            state = _state(mine, elapsed, (kind, first[1]))
            if kind == 'T':
                override['at'] = state[1]
            elif kind == 'R':
                override['rot'] = euler(*state[1])
            else:
                override['scale'] = state[1]
        pose[node.name] = override
    return pose


def _hits(origin, triangles):
    """Whether a ray from `origin` along +z meets any of `triangles` (Moller-Trumbore)."""
    ox, oy, oz = origin
    for a, b, c in triangles:
        e1 = (b[0] - a[0], b[1] - a[1], b[2] - a[2])
        e2 = (c[0] - a[0], c[1] - a[1], c[2] - a[2])
        px, py, pz = -e2[1], e2[0], 0.0                   # cross((0, 0, 1), e2)
        det = e1[0] * px + e1[1] * py + e1[2] * pz
        if abs(det) < 1e-12:
            continue
        tx, ty, tz = ox - a[0], oy - a[1], oz - a[2]
        u = (tx * px + ty * py + tz * pz) / det
        if not 0 <= u <= 1:
            continue
        qx, qy, qz = ty * e1[2] - tz * e1[1], tz * e1[0] - tx * e1[2], tx * e1[1] - ty * e1[0]
        v = qz / det                                       # dot((0, 0, 1), q)
        if v >= 0 and u + v <= 1:
            return True
    return False


def _walk(node):
    yield node
    for child in node.children:
        yield from _walk(child)


if __name__ == '__main__':
    unittest.main()
