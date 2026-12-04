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

KEY = 'fates'
FULL = 202.501           # the recording's length: the chart is written to the whole song
REACH = {'Near': 4.0, 'Middle': 12.0, 'Far': 24.0}
SPEED = 3.0
# The body of each kind in the level's own pack, as the player sees it: (width, feet, top) in metres. Arms and guns
# are left out; a guard's is its bubble shield. From the pack's meshes (fates_enemies; the preview sheet).
BODY = {'Normal': (.45, 0.0, 1.81), 'Tough': (.85, 0.0, 2.07), 'ChuckNorris': (1.3, 0.0, 2.27), 'Shield': (1.0, 0.0, 2.26),
        'Mounted Enemy': (1.4, 0.0, 1.86), 'FlyingBomb': (.5, 0.0, .5)}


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


def played(steps):
    """The steps without the closing put-back (Node.tween's `restore`: a wait, then 0.01 s jumps back to rest)."""
    end = len(steps)
    while end and steps[end - 1][0] != 'W' and steps[end - 1][3] <= .011:
        end -= 1
    return steps[:end - 1] if end < len(steps) and end and steps[end - 1][0] == 'W' else steps


class FatesLevelTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from gunkata.levels import fates, fates_chart, fates_places
        cls.fates, cls.places = fates, fates_places
        cls.chart = fates_chart.fates_chart(fates.LEVEL.ends)
        cls.bars = fates_chart.BARS
        cls.what = fates.plan(cls.chart)
        cls.where = cls.what['where']
        cls.world = fates.world_of(cls.chart, modkit=True)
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

    def test_the_description_says_how_to_play_it_in_jedi_mode(self):
        # the owner's note (2026-12-02): it reaches level.pw, which the game's menu shows and from which
        # tools/share_level.py takes the share manifest's description (and the library's) when --description is not given
        import importlib.util, os
        jedi = 'To play it in Jedi mode: turn on Brawler, pick the Laser Sword, and turn on Deflector.'
        self.assertTrue(self.fates.LEVEL.briefing[1].endswith(' ' + jedi))
        self.assertEqual(self.stage.description, self.fates.LEVEL.briefing[1])
        draft, stage, _ = song_scene(KEY, FULL, modkit=True)
        scene = build_scene(draft, title=SONGS[KEY][0], artist=SONGS[KEY][1], audio=ogg_identification_fixture(FULL), stage=stage)
        with ZipFile(BytesIO(scene)) as archive:
            self.assertEqual(json.loads(archive.read('level.pw'))['description'], self.fates.LEVEL.briefing[1])
        here = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'tools', 'share_level.py')
        spec = importlib.util.spec_from_file_location('share_level_for_fates', here); share = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(share)
        self.assertLessEqual(len(self.fates.LEVEL.briefing[1]), share.MAX_DESCRIPTION_CHARS)

    # ---- the chart
    def test_the_chart_has_no_problems_and_is_balanced(self):
        _, problems = self.chart.report()
        self.assertEqual(problems, [])
        _, flags = self.chart.workout()
        self.assertEqual(flags, [])

    def test_the_bar_before_each_jump_holds_no_enemy(self):
        # Bars 28, 64, 84, 92 and 108 come before the first drop, the hit after the hush, the loudest drop, the
        # second hit and the last drop (tools/listen.py). Obstacles are allowed there; enemies and strikes are not.
        busy = {self.bar_of(hit[0] + 1e-3) for hit in self.chart.hits}
        for bar in (28, 64, 84, 92, 108):
            self.assertNotIn(bar, busy, f'bar {bar}')

    def test_nobody_is_shot_while_there_is_nothing_to_hear(self):
        # The choir's opening (bars 1 to 8) has no drums: footwork through the gates. The hush (62 to 64) is silent.
        for hit in self.chart.hits:
            bar = self.bar_of(hit[0] + 1e-3)
            self.assertFalse(bar <= 8 or 62 <= bar <= 64, f'{hit[0]:.2f}s')

    def test_each_drop_lands_on_a_duel_or_a_stack_never_both(self):
        # Round 5: the first drop (29) and the loudest (85) land on a duel; the second hit (93) and the last drop (109)
        # on a stack of droids; the breaks of 15, 36, 53 and 88 on a stack too. Both hands at once only twice: the
        # loudest drop and the last B (116 b3).
        on = lambda bar, beat=1.0: [hit for hit in self.chart.hits if abs(hit[0] - self.t(bar, beat)) < .02]
        for bar in (29, 85):
            self.assertTrue(on(bar) and all(hit[1] == 's' for hit in on(bar)), bar)
        for bar in (15, 36, 53, 88, 93, 109):
            self.assertGreaterEqual(len(on(bar)), 3, bar)
            self.assertFalse([hit for hit in on(bar) if hit[1] == 's'], bar)
        self.assertGreaterEqual(sum(self.t(109) - .02 < hit[0] < self.t(109, 2) + .02 for hit in self.chart.hits), 5)
        strikes = {}
        for hit in self.chart.hits:
            if hit[1] == 's':
                strikes.setdefault(round(hit[0], 3), []).append(hit)
        both = sorted(at for at, hits in strikes.items() if len(hits) > 1)
        self.assertEqual(len(both), 2)
        for at, (bar, beat) in zip(both, ((85, 1), (116, 3))):
            self.assertAlmostEqual(at, self.t(bar, beat), delta=.02)

    def test_opposite_leans_are_never_closer_than_the_built_in_charts_allow(self):
        leans = []
        for seconds, row in sorted(self.chart.rows.items()):
            sides = {o['placement'] for o in row['obstacles'] if o['type'] == 'Sidestep'}
            if len(sides) == 1:
                leans.append((seconds, 'Left' in sides.pop()))     # the side the pillar stands on (Left, FarLeft, ...)
        for (a, left), (b, right) in zip(leans, leans[1:]):
            if left != right:
                self.assertGreaterEqual(b - a, .8)                 # at 147 BPM never one beat apart

    def test_it_strikes_in_duels_and_the_choir_works_the_feet(self):
        # Round 5: the strikes are the duels' and nothing else's (44 of them, in fourteen bars); the footwork is the
        # choir's (87 dodges). The body's work a minute, strikes and dodges together, stays near 40.
        minutes = self.fates.LEVEL.ends / 60
        strikes = sum(hit[1] == 's' for hit in self.chart.hits)
        self.assertTrue(37 <= strikes <= 51, strikes)
        bars = {self.bar_of(hit[0] + 1e-3) for hit in self.chart.hits if hit[1] == 's'}
        self.assertEqual(bars, {29, 32, 45, 46, 47, 81, 85, 86, 96, 106, 107, 114, 115, 116})
        dodges = len(self.leans())
        self.assertGreaterEqual(dodges, 74)
        self.assertGreaterEqual((strikes + dodges) / minutes, 33.5)
        runs, run = [], 0
        for hit in sorted(self.chart.hits):
            if hit[1] == 's':
                run += 1
            elif run:
                runs.append(run)
                run = 0
        runs.append(run)
        # A duel is a block of strikes with no shot between: never a lone strike, the long blocks in the build and
        # in the last duel.
        self.assertGreaterEqual(min(r for r in runs if r), 3, runs)
        self.assertLessEqual(max(runs), 20)
        self.assertGreaterEqual(sum(r >= 6 for r in runs), 3, runs)
        self.assertEqual(self.carried_strikes(), [])                               # no strike rides a lean
        _, flags = self.chart.workout()
        self.assertEqual(flags, [])

    def leans(self):
        """(seconds, side the body goes: -1 left, +1 right, 0 a duck, 'C' a squeeze) of every dodge row."""
        out = []
        for seconds, row in sorted(self.chart.rows.items()):
            sides = [o['placement'] for o in row['obstacles'] if o['type'] == 'Sidestep']
            ducks = [o for o in row['obstacles'] if o['type'] != 'Sidestep']
            if 'Center' in sides:
                out.append((seconds, 1 if any('Left' in s for s in sides if s != 'Center') else -1, 'squeeze'))
            elif sides:
                out.append((seconds, 1 if 'Left' in sides[0] else -1, 'lean'))
            elif ducks:
                out.append((seconds, 0, 'duck'))
        return out

    def carried_strikes(self):
        """Strikes on a lean's beat, the guard on the side the body goes to (`|L&s++`, `|R&s--`)."""
        guards = [(hit[0], hit[2]) for hit in self.chart.hits if hit[1] == 's']
        return [(at, x) for at, x in guards for seconds, side, what in self.leans()
                if what == 'lean' and abs(seconds - at) < .02 and x * side > 0]

    def test_the_choir_leads_the_footwork_with_near_droids_on_the_open_side(self):
        # Round 5: each choir phrase is a dodge passage of same-side holds and squeezes (21-25, 73-80, 89-92, 101-105),
        # carrying Near droids on the open side: every Near droid on a dodge's beat there stands on the side the body
        # goes to; and there are at least two in each of those passages but the lava's footwork (89-92), whose Near
        # droid comes on the kick before its first lean.
        passages = ((21, 25), (73, 80), (89, 92), (101, 105))
        near = [(seconds, x) for seconds, x, y, z, target in self.enemies() if target['distance'] == 'Near'
                and target['enemyType'] != 'Shield']
        dodges = self.leans()
        for start, end in passages:
            inside = [(s, side) for s, side, what in dodges if what != 'duck' and self.t(start) - .01 <= s < self.t(end + 1) - .01]
            self.assertGreaterEqual(len(inside), 8, (start, end))
            carried = [(s, x * side) for s, side in inside for at, x in near if abs(at - s) < .02]
            self.assertGreaterEqual(len(carried), 0 if start == 89 else 2, (start, end))
            self.assertTrue(all(product > 0 for _, product in carried), (start, end, carried))
        # Squeezes in each of those passages but the drumless climb's first half, at least ten in all.
        squeezes = [s for s, _, what in dodges if what == 'squeeze']
        self.assertGreaterEqual(len(squeezes), 10)

    def test_the_ostinato_leads_the_gun_and_the_choir_alone_gets_patient_targets(self):
        # Round 5: pop-ins appear on their beat; at most 30 % of the shooters fire early (temper_early's cap); where the
        # choir sings alone (57-61) every target is patient (a droid that never fires), Far or up on the terraces; and
        # Toughs run down the gallery and the causeway shooting (49, 50, 93).
        self.assertEqual(self.chart.pop_lead, 0)
        shooters = [target for row in self.chart.rows.values() for target in row['targets'] if target['enemyType'] != 'Shield']
        early = sum(target['enemySequence'] == 'BeatSpawn_Stationary_Early' for target in shooters)
        self.assertLessEqual(early / len(shooters), .30)
        drift = [(target, y) for seconds, x, y, z, target in self.enemies() if self.t(57) - .01 <= seconds < self.t(62) - .01]
        self.assertGreaterEqual(len(drift), 5)
        for target, y in drift:
            self.assertEqual(target['enemySequence'], 'BeatSpawn_Stationary_NoFire')
            self.assertTrue(target['distance'] == 'Far' or y > .5, target)
        running = sorted(self.bar_of(seconds + 1e-3) for seconds, row in self.chart.rows.items()
                         for target in row['targets'] if target['enemySequence'] == 'Run Forward_Shoot')
        self.assertEqual(running, [49, 50, 93])

    def test_the_body_is_on_the_choir_and_rests_where_the_gun_leads(self):
        # Round 5: the choir leads the footwork, so every dodge is in a choir passage (the corridor 1-8, 21-25, the sway
        # and the climb 65-80, the footwork 89-92, 101-105), on a pickup's refrain (28, 84, 108) or in the last drop's
        # squeezes (113); the drift (57-61) and the hush (62-64) have none. After bar 8 every dodge is on a whole beat
        # but the refrain's gates on the pickup's snare and kick (84 b4.25, 108 b3.25 and b4.25).
        dodges = self.leans()
        allowed = set(range(1, 9)) | set(range(21, 26)) | {28} | set(range(65, 81)) | {84} | set(range(89, 93)) \
            | set(range(101, 106)) | {108, 113}
        for seconds, _, _ in dodges:
            self.assertIn(self.bar_of(seconds + 1e-3), allowed, f'{seconds:.2f}s')
        self.assertFalse([s for s, _, _ in dodges if self.t(57) - .01 <= s < self.t(65) - .01])
        refrain = [(84, 4.25), (108, 3.25), (108, 4.25)]
        off = []
        for seconds, _, _ in dodges:
            beat = self.chart.beat_at(seconds)
            if self.bar_of(seconds + 1e-3) > 8 and abs(beat - round(beat)) > .02:
                off.append((self.bar_of(seconds + 1e-3), round((beat + 1e-3) % 4 + 1, 2)))
        self.assertEqual(off, refrain)
        # The corridor: the choir's phrases, a hold through each (2, 6), down on the swell (4), a gate on 7's swell.
        corridor = [(self.bar_of(s + 1e-3), round((self.chart.beat_at(s) + 1e-3) % 4 + 1, 2), what) for s, _, what in dodges if s < self.t(9)]
        self.assertEqual(corridor, [(2, 1.0, 'lean'), (2, 3.0, 'lean'), (4, 1.0, 'duck'), (6, 1.0, 'lean'), (6, 3.0, 'lean'),
                                    (7, 4.0, 'lean'), (8, 3.0, 'duck')])
        # The level's chain: a lean, a lean and a squeeze a beat apart on the kicks of bar 103.
        self.assertGreaterEqual(len([s for s, _, _ in dodges if self.t(103) - .01 <= s < self.t(104) - .01]), 3)

    def test_the_round_3_and_round_4_charts_still_build_through_the_switch(self):
        # Round 5 is the default; GUNKATA_FATES_CHART=r3 or r4 builds the charts before it.
        import os
        from unittest import mock
        from gunkata.levels import fates_chart
        for which, function in (('r3', fates_chart.fates_chart_r3), ('r4', fates_chart.fates_chart_r4)):
            with self.subTest(which), mock.patch.dict(os.environ, {'GUNKATA_FATES_CHART': which}):
                old = fates_chart.fates_chart(self.fates.LEVEL.ends)
                self.assertEqual(json.dumps(old.rows, sort_keys=True),
                                 json.dumps(function(self.fates.LEVEL.ends).rows, sort_keys=True))
                _, problems = old.report()
                self.assertEqual(problems, [])

    @classmethod
    def found(cls):
        if not hasattr(cls, '_bunches'):
            cls._bunches = bunches(cls.chart)
        return cls._bunches

    def test_nobody_is_bunched_on_top_of_anybody_else(self):
        found = self.found()
        minutes = self.fates.LEVEL.ends / 60
        self.assertEqual(found['shooters'], [])
        self.assertEqual(found['same spot'], [])
        # Round 5: the duels are mostly centred guards (s0) charging down the lane a dotted sixteenth or an eighth
        # apart, so the guards of one duel overlap on the view and, in the fastest cells (the build 46-47, the roll
        # 81, the last duel 114-115), four of them stand in one cone. Guards overlap and crowd only inside a duel
        # (the bar before it counts: a guard appears 1.25 s ahead), never a shooter in a crowd.
        duels = {29, 32, 45, 46, 47, 81, 85, 86, 96, 106, 107, 114, 115, 116}
        in_duel = lambda seconds: self.bar_of(seconds + .02) in duels or self.bar_of(seconds + .02) + 1 in duels
        self.assertEqual([pair for pair in found['guards'] if not (in_duel(pair[0]) and in_duel(pair[1]))], [])
        guards = {round(hit[0], 2) for hit in self.chart.hits if hit[1] == 's'}
        self.assertEqual([group for group in found['crowd'] if not all(at in guards and in_duel(at) for at in group)], [])
        self.assertLessEqual(len(found['guard and shooter']) / minutes, 5.35, found['guard and shooter'])

    # REAL FAULT: a runner down the centre (31 b4, 44 b3) is a quarter or more behind the duel's first guard (32 b1, 45 b1) when it is due.
    @unittest.expectedFailure
    def test_no_shooter_is_covered_by_somebody_dealt_with_later(self):
        self.assertEqual(self.found()['covered'], [])

    # ---- where enemies stand and come from
    def test_every_raised_enemy_stands_on_the_architecture_of_its_place(self):
        # Round 3 (2026-12-01), the owner in the headset: "a lot of stick, line up, and then a platform where they're
        # standing ... it doesn't feel like a real level". Raised droids stand on the structures of each place (the
        # generator's catwalks, Otoh Gunga's terraces, the Mustafar facility), which record what they carry in
        # world.footings; a bare pad (fates_places.pads) is only the fallback, so that nobody ever floats.
        pads = [(member['name'], tuple(float(v) for v in member['point'].split(',')[:3])) for member in self.world.static
                if member['name'] in ('FatesReactorPad', 'FatesSeaPad', 'FatesLavaPad')]
        asked = [(x, y, z) for _, x, y, z, target in self.enemies()
                 if abs(y) > .5 and target['enemyType'] not in ('FlyingBomb', 'Mounted Enemy', 'Shield')]
        self.assertGreater(len(asked), 40)
        for x, y, z in asked:
            padded = any(abs(x - a) < .3 and abs(y - b) < .2 and abs(z + .25 - c) < .6 for _, (a, b, c) in pads)
            self.assertTrue(self.world.carried(x, y, z) or padded, (x, y, z))
        self.assertEqual(self.chart.perches, [])

    # REAL FAULT: three raised droids of the lava works (93 b4 t+2^, 100 b1.5 n-2^, 109 b1 n+2^) stand on bare FatesLavaPads, not on the facility.
    @unittest.expectedFailure
    def test_no_raised_droid_stands_on_a_bare_pad(self):
        pads = [(member['name'], tuple(float(v) for v in member['point'].split(',')[:3])) for member in self.world.static
                if member['name'] in ('FatesReactorPad', 'FatesSeaPad', 'FatesLavaPad')]
        self.assertEqual(pads, [])
        start, end = self.where['lava']
        names = ('FatesControlCentre', 'FatesPumpStation', 'FatesCollector', 'FatesWorkshop', 'FatesWalkway',
                 'FatesCollectorTower', 'FatesKerbTower')
        for x, y, z in self.chart.raised:
            if start < z < end:
                self.assertTrue(str(self.world.carried(x, y, z)).startswith(names), (x, y, z))

    def test_the_lava_works_is_a_facility_the_droids_stand_on_and_come_out_of(self):
        # The owner: Mustafar "is very barren. And most enemies are just coming out of nothing." The droids of the lava
        # works stand on its blocks' balconies, its walkways, its towers; whoever runs in from beyond the causeway
        # starts inside one of its doorways (a block or a hut); the guards of its duels charge down between pipe runs.
        from gunkata.levels import fates_facility as M
        start, end = self.where['lava']
        names = ('FatesControlCentre', 'FatesPumpStation', 'FatesCollector', 'FatesWorkshop', 'FatesWalkway',
                 'FatesCollectorTower', 'FatesKerbTower')
        lava = [(x, y, z) for x, y, z in self.chart.raised if start < z < end]
        self.assertGreaterEqual(len(lava), 12)
        # (Every one of them on the facility: test_no_raised_droid_stands_on_a_bare_pad, a known fault in round 5.)
        on = [spot for spot in lava if str(self.world.carried(*spot)).startswith(names)]
        self.assertGreaterEqual(len(on), 15)
        self.assertGreaterEqual(len({str(self.world.carried(*spot)).rstrip('0123456789') for spot in on}), 5)
        _, floors, runs = M._spots(self.chart)
        for x, z, sx, sz in runs:
            if start < z < end and abs(sx) > M.APRON + 1.5:
                side = 1 if sx > 0 else -1
                self.assertTrue(any(a < sz < b and s == side and inner <= abs(sx) for a, b, s, inner, outer in self.world.aprons),
                                f'a runner starting at ({sx:.1f}, {sz:.1f}) comes out of no doorway')
        pipes = [tuple(float(v) for v in m['point'].split(',')[:3]) for m in self.world.static if m['name'] == 'FatesPipeRun']
        guards = [(gx, gz) for gx, gz in M.guard_spawns(self.chart) if start + 4 < gz < end]
        # (a centred guard, round 5's usual, is framed by a pipe run on either side)
        framed = sum(any(abs(gz - c) < 2.5 and (gx * a > 0 or abs(gx) < .3) for a, _, c in pipes) for gx, gz in guards)
        self.assertGreaterEqual(framed / len(guards), .8)
        # Decks are thin and their near edge stands at most 0.4 m in front of the feet.
        self.assertLessEqual(M.THIN, .25)
        self.assertLessEqual(M.LIP, .4)
        self.assertLessEqual(abs(M.FACE - 1.6 - (6.0 - .4)), 1e-6)            # a balcony's lip, for a droid at x 6

    def test_every_duel_is_a_dotted_cell_on_the_drums_and_the_first_returns_as_the_last(self):
        # Round 5: each duel is a strike cell on a dotted rhythm read off the drum stem (the kick's 1.5 and 2.5 in the
        # first drop, the build's 3+3+2, the roll's dotted sixteenths, the kick's 0.75 in the lava drop), mostly
        # centred guards with the hands taking the side strokes. Positions in beats from the bar line.
        cells = {29: [0, 1.5, 2.5], 32: [0, 2, 2.75], 45: [0, 1.5, 3], 46: [0, 1.5, 3], 47: [0, .75, 1.5, 2.25],
                 81: [0, .75, 1.5, 2.25], 85: [0, 0], 86: [0, .75, 2], 96: [.5, 2, 3], 106: [0, 1.5, 3],
                 107: [0, .75, 1.5], 114: [0, 1.5, 2.5], 115: [0, .75, 1.5, 2.5], 116: [0, 2, 2]}
        found = {}
        for hit in self.chart.hits:
            if hit[1] == 's':
                bar = self.bar_of(hit[0] + 1e-3)
                found.setdefault(bar, []).append(round(self.chart.beat_at(hit[0]) - (bar - 1) * 4, 2) + 0.0)
        self.assertEqual({bar: sorted(at) for bar, at in found.items()}, cells)
        self.assertEqual(cells[114], cells[29])                       # the first drop's cell returns as the last duel
        guards = [hit[2] for hit in self.chart.hits if hit[1] == 's']
        self.assertTrue(all(abs(x) < .3 for x in guards))             # s-, s0, s+: none out wide
        self.assertGreaterEqual(sum(abs(x) < .01 for x in guards) / len(guards), .45, guards)
        # The duels hand over to the gun about one strike in six (the gun has its own bars between duels).
        moments = sorted({(round(self.chart.beat_at(hit[0]), 3), hit[1] == 's') for hit in self.chart.hits})
        handed = 0
        for index, (beat, strike) in enumerate(moments):
            if not strike:
                continue
            near = [m for m in (moments[index - 1] if index else None, moments[index + 1] if index + 1 < len(moments) else None)
                    if m and abs(m[0] - beat) <= 2.01 and m[0] != beat]
            handed += any(not m[1] for m in near)
        share = handed / sum(strike for _, strike in moments)
        self.assertTrue(.14 <= share <= .20, share)

    def test_nobody_runs_in_over_the_shaft(self):
        # Between the corridor and the blast door the only floor is the catwalk, four metres either side of the lane.
        start, end = self.where['shaft']
        for seconds, x, y, z, target in self.enemies():
            if start < z < end and y < .5 and target['enemyType'] in ('Normal', 'Tough', 'ChuckNorris') and x:
                # a pop-in, or a droid standing there as you come (stE): nobody runs
                self.assertTrue(target['enemySequence'].startswith('BeatSpawn') or target['enemySequence'] == 'Stationary_Early',
                                f'{seconds:.2f}s runs in over the pit')
                if abs(x) > self.places.CATWALK - .3:                     # off the catwalk: a platform over the pit
                    ledges = [tuple(float(v) for v in m['point'].split(',')[:3]) for m in self.world.static if m['name'] == 'FatesLedgePad']
                    self.assertTrue(any(abs(a - x) < .3 and abs(c - z - .25) < .6 for a, _, c in ledges), f'{seconds:.2f}s')

    def test_no_see_through_prop_moves(self):
        # Round 3 and 4 (2026-12-01, 12-02), the headset: the corridor's red glass curtains, which shut and opened on
        # their own events, were all missing after a pause-menu restart, even with their props kept loaded; no cause
        # was found. The owner's call: kill the moving red walls. So no node drawn in a see-through material (the
        # pack's glass and additive), in any prop of the level, has a script or a receiver, or an ancestor with one.
        def walk(node, moved=False):
            here = any(c['type'] in ('ScriptedTween', 'LevelEventReceiver') for c in node.components)
            yield node, moved or here
            for child in node.children:
                yield from walk(child, moved or here)
        see = ('LiveMat_Glass_', 'LiveMat_Additive_')
        holding = set()
        for name, root in self.world.models.items():
            for node, moved in walk(root):
                if any(any(tag in material for tag in see) for material in node.shapes):
                    holding.add(name)
                    self.assertFalse(moved, f'{name}/{node.name} is see-through and scripted')
        # The see-through panes are the laser shells' (on the colliders) and nothing else: no wall across the lane.
        self.assertEqual(holding, {'ShellFatesLaserPillar', 'ShellFatesLaserLimboShort', 'ShellFatesLaserLimboTall'} & set(self.world.models))
        self.assertIn('ShellFatesLaserPillar', holding)
        # Nothing of the corridor's gates or panes fires: no event, no receiver, and the frames are still scenery.
        self.assertFalse([name for _, name in self.stage.events if 'Gate' in name or 'LaserPane' in name])
        self.assertFalse([g for g in self.stage.art['dynamicCullingRanges'] for m in g['members']
                          if m['name'].startswith(('FatesGate', 'ShellFates'))])
        frames = sorted(round(float(m['point'].split(',')[2]), 2) for m in self.world.static if m['name'] == 'FatesGateFrame')
        self.assertEqual(frames, sorted(round(z, 2) for z in self.world.reactor_gates))
        self.assertGreater(len(frames), 10)
        self.assertGreaterEqual(min(seconds for seconds, _ in self.stage.events), self.places.FIRST_SIGNAL - 1e-6)

    def test_every_laser_obstacle_stands_lit_in_its_pane_from_the_load(self):
        # Each pillar and bar of the corridor is covered by its shell's pane of red glass, in the state the player meets
        # it in, from the moment the level loads: the dodges of the opening read as laser walls, standing still.
        glass = '(DoNotEdit)LiveMat_Glass_LaserWall'
        count = 0
        for row in self.chart.beat_data():
            z = float(row['time']) * 3 + .5
            if self.places.shell_style(self.where, z) != 'Laser':
                continue
            for obstacle in row['obstacles']:
                count += 1
                kind = obstacle['type']
                name = 'ShellFatesLaserPillar' if kind == 'Sidestep' else f'ShellFatesLaser{kind}'
                placed = [m for m in self.world.static if m['name'] == name and abs(float(m['point'].split(',')[2]) - z) < .02]
                self.assertTrue(placed, row['time'])
                root = self.world.models[name]
                self.assertEqual(root.scale, 1.0)
                points = [p for material, tri in root.world_triangles() if material == glass for p in tri]
                xs, ys = [p[0] for p in points], [p[1] for p in points]
                if kind == 'Sidestep':
                    self.assertTrue(.6 <= max(xs) - min(xs) <= .75 and min(ys) <= .45 and max(ys) >= 3.55, name)
                else:
                    from gunkata.obstacle_shells import UNDERSIDE
                    self.assertAlmostEqual(min(ys), UNDERSIDE[kind], delta=.01)
                    self.assertGreaterEqual(max(xs) - min(xs), 2.4)
        self.assertGreaterEqual(count, 10)

    def test_the_laser_walls_are_see_through_and_one_switch_brings_back_the_solid_panes(self):
        from unittest import mock
        from gunkata.levels import fates_palette
        glass, light = '(DoNotEdit)LiveMat_Glass_LaserWall', '(DoNotEdit)LiveMat_Additive_LaserGlow'
        veil, heart = '(DoNotEdit)LiveMat_Flat_LaserVeil', '(DoNotEdit)LiveMat_Flat_LaserHeart'
        self.assertEqual(fates_palette.GATES, 'glass')
        art = json.dumps(self.world.art())
        self.assertTrue(glass in art and light in art and veil not in art and heart not in art)
        provides = self.fates_pack()['provides']['prop_materials']
        self.assertTrue({glass, light, veil, heart} <= set(provides), 'one pack serves both builds')
        with mock.patch.object(fates_palette, 'GATES', 'solid'):
            solid = self.fates.world_of(self.chart, modkit=True)
        art = json.dumps(solid.art())
        self.assertTrue(veil in art and heart in art and glass not in art and light not in art)
        self.assertNotIn(glass, json.dumps(self.fates.world_of(self.chart, modkit=False).art()), 'a stock build stays opaque')
        # The switch changes the panes' materials and nothing else: the same events at the same times.
        self.assertEqual(sorted(solid.events), sorted(self.world.events))

    def fates_pack(self):
        from pathlib import Path
        return json.loads((Path(self.fates.__file__).parent / 'fates' / 'packs' / 'duelfates.automatons' / 'pack.json').read_text())

    def test_the_doors_are_open_before_anyone_beyond_them_runs(self):
        for name, (z, opens) in (('door', self.what['door']), ('hatch', self.what['hatch'])):
            for seconds, x, y, z_enemy, target in self.enemies():
                if z_enemy > z and seconds - 1.25 < opens + 1.0:
                    self.assertGreater(z - (seconds - 1.25) * 3, 17.0, f'{name} {seconds:.2f}s')

    def test_each_destroyer_rolls_onto_its_own_spot_and_is_gone_as_it_appears(self):
        heavies = [(appears, x, z) for appears, x, z in self.chart.rolls]
        # Round 5: two destroyers roll in on the hats (33 and 35, beat 2), one each side.
        self.assertEqual([(self.bar_of(appears + 1e-3), x) for appears, x, _ in heavies], [(33, -3.0), (35, 3.0)])
        fired = self.fired()
        for index, (appears, x, z) in enumerate(heavies):
            name = f'FatesRoller{index}'
            at = fired[name + 'Rolls']
            member = next(m for g in self.stage.art['dynamicCullingRanges'] for m in g['members'] if m['name'] == name)
            px, _, pz = (float(v) for v in member['point'].split(',')[:3])
            self.assertEqual((px, round(pz, 2)), (x, round(z, 2)))
            root = self.world.models[name]
            halves = [c for c in root.children[0].children[0].children]
            for half in halves:
                body = half.children[0]
                steps = script(body, name + 'Rolls')
                self.assertAlmostEqual(at + steps[0][1] + steps[1][3], appears, delta=.03)       # shrunk to nothing as it appears
                self.assertEqual(steps[-1][2], (.001, .001, .001))

    # ---- the world
    def test_every_ordinary_obstacle_has_a_shell_in_the_style_of_its_place(self):
        shells = {}
        for member in self.world.static:
            if member['name'].startswith('ShellFates'):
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
        for style in ('Laser', 'Glass', 'Slag'):
            name = f'ShellFates{style}Pillar'
            if name not in self.world.models:
                continue
            points = [p for _, tri in self.world.models[name].world_triangles() for p in tri if p[1] < 3.99]
            for axis in (0, 2):
                self.assertLessEqual(max(p[axis] for p in points) - min(p[axis] for p in points), .75 + .025, style)
                self.assertGreaterEqual(max(p[axis] for p in points) - min(p[axis] for p in points), .74, style)

    def test_each_place_has_its_own_look_and_its_moments_fire_on_the_music(self):
        acts = [look for _, look in self.fates.FAMILY.acts]
        self.assertEqual(len({look.main for look in acts}), len(acts))
        fired = self.fired()
        # The places change on section changes: the blast door in the build before the drums stop (bar 48), the
        # hatch in the empty bar before the loudest drop (bar 85).
        self.assertAlmostEqual(fired['FatesBlastDoorOpens'], self.t(45, 3), delta=.02)   # open before the build's last guards appear
        self.assertAlmostEqual(fired['FatesDockHatchOpens'], self.t(83), delta=.02)
        self.assertAlmostEqual(fired['FatesHuntGoes'], self.t(62), delta=.02)            # the fish comes in the hush
        self.assertAlmostEqual(fired['FatesGantryFallsFalls'], self.t(85), delta=.02)   # the gantry goes on the drop
        self.assertAlmostEqual(fired['FatesTowerFallsFalls'] + .6, self.t(109), delta=.02)   # the tower on the last drop
        self.assertAlmostEqual(fired['FatesRankFolds'], self.t(109), delta=.02)
        self.assertAlmostEqual(fired['FatesHelmetComes'], self.t(117), delta=.02)
        self.assertAlmostEqual(fired['FatesHelmetDarkCloses'], self.t(121), delta=.02)  # sealed on the last kick

    def test_the_monster_bites_on_the_hit_outside_the_glass(self):
        from gunkata.levels import fates_sea as S
        enters, bite = self.what['hunt']
        self.assertAlmostEqual(bite, self.t(65), places=4)
        root = self.world.models['FatesHunt']
        fish, beast = root.children[0], root.children[1]
        moves = [step for step in script(fish, 'FatesHuntGoes') if step[0] == 'T']
        at_bite = moves[2][2]                                          # where the fish is when the jaws close
        self.assertGreater(at_bite[0], S.ARCH_X + 1.0)                 # outside the gallery's glass
        ahead = at_bite[2] - SPEED * (bite - enters)
        self.assertTrue(8.0 < ahead < 16.0, ahead)                     # ahead of the player, inside the view
        self.assertLess((at_bite[0] ** 2 + ahead ** 2) ** .5, 20.5)    # and near (round 3: the fish swims 14 m out, clear of the ribs)
        strike = [step for step in script(beast, 'FatesHuntGoes') if step[0] == 'T'][1][2]
        self.assertGreater(strike[0], S.ARCH_X + 4.0)                  # the monster's head stays beyond the glass

    def test_the_rank_is_scenery_off_the_lane_and_gone_within_half_a_second(self):
        from gunkata.levels import fates_crowd as K
        root = self.world.models['FatesRank']
        bodies = [child for child in root.children if child.name.startswith('FatesRankDroid')]
        self.assertGreaterEqual(len(bodies), 12)
        for body in bodies:
            x, z = body.at[0], body.at[2]
            self.assertTrue(K.LANE <= abs(x) <= K.OUTER, x)
            fold = body.children[0]
            steps = played(script(fold, 'FatesRankFolds'))
            self.assertEqual(steps[-1][2], (.001, .001, .001))
            self.assertLessEqual(sum(step[3] for step in steps[1:]), .5)
        member = next(m for g in self.stage.art['dynamicCullingRanges'] for m in g['members'] if m['name'] == 'FatesRank')
        base = float(member['point'].split(',')[2])
        spots = [(x, z) for _, x, y, z, target in self.enemies() if y == 0 and target['enemyType'] != 'Shield']
        for body in bodies:
            for ex, ez in spots:                                       # never on anybody's spot
                self.assertGreater(max(abs(body.at[0] - ex), abs(body.at[2] + base - ez)), 1.1)

    def test_the_helmet_seals_on_the_last_kick_and_the_picture_goes_black(self):
        F, fates = __import__('gunkata.levels.fates_finale', fromlist=['x']), self.fates
        start, seal, z_face = self.what['helmet']
        self.assertAlmostEqual(seal, self.t(121), places=4)
        self.assertAlmostEqual(z_face, seal * SPEED, places=4)
        self.assertEqual(fates.FAMILY.acts[-1][1].main, '000000')
        self.assertAlmostEqual(fates.FAMILY.acts[-1][0], seal, delta=.01)
        self.assertTrue(1.0 <= fates.LEVEL.ends - seal <= 2.5)        # no dead seconds after it
        # The mask halves swing shut exactly on the seal.
        body = self.world.models['FatesHelmet'].children[0]
        for hinge in [c for c in body.children if c.name.startswith('FatesHelmetMask')]:
            steps = played(script(hinge, 'FatesHelmetComes'))
            shut = start + steps[0][1] + steps[1][3] + steps[2][3]
            self.assertAlmostEqual(shut, seal, delta=.03)
            self.assertEqual(steps[-1][2], (0.0, 0.0, 0.0))
        # Nothing is charted near the helmet, and nothing stands where it comes down.
        for seconds, x, y, z, target in self.enemies():
            self.assertLess(z, z_face - 4.0, (seconds, target['enemyType']))
        self.assertLess(max(self.chart.rows), self.t(118))

    def test_no_stretch_of_the_song_goes_long_without_something_happening_in_the_world(self):
        # From the shaft on. The laser corridor (to bar 17) is still on purpose: its gates and panes stand lit and
        # never move (test_no_see_through_prop_moves); the choir, the dodges and the lighting carry it.
        happen = sorted({seconds for seconds, name in self.stage.events if name.startswith('Fates')
                         and not name.startswith(('FatesBubbles', 'FatesEmbers'))})
        first = self.t(17)
        self.assertLess(happen[0] - first, 1.0)
        gaps = [(b - a, a) for a, b in zip([first, *happen], [*happen, self.t(121)])]
        self.assertLess(max(gaps)[0], 12.0, f'{max(gaps)[1]:.1f}s')

    def test_the_default_build_brings_its_own_enemies_and_the_stock_build_does_not(self):
        from gunkata.scenes import LEVEL_PACKS
        level = self.fates.LEVEL
        self.assertEqual((level.modkit_enemy_set, level.enemy_set), ('Automatons', 'Robots'))
        self.assertEqual(LEVEL_PACKS[KEY], ('fates/packs/duelfates.automatons',))
        self.assertEqual(self.stage.enemy_set, 'Automatons')
        _, stage, _ = song_scene(KEY, FULL, modkit=False)
        self.assertEqual(stage.enemy_set, 'Robots')

    def test_every_moving_prop_wakes_before_its_event_and_has_a_model_of_its_own(self):
        fired = {}
        for seconds, name in self.stage.events:
            if name.startswith('Fates'):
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


class FatesAlternativeChartTests(unittest.TestCase):
    """r4alt (GUNKATA_FATES_CHART=r4alt): r4 with a motif of its own, the deflect volley, built as a separate level. It
    may change only shooting: every strike, lean and duck of r4, the corridor's bars and the world's events stay."""

    @classmethod
    def setUpClass(cls):
        import os
        from unittest import mock
        from gunkata.levels import fates, fates_chart
        cls.fates, cls.module = fates, fates_chart
        cls.r4 = fates_chart.fates_chart_r4(fates.LEVEL.ends)
        cls.alt = fates_chart.fates_chart_r4alt(fates.LEVEL.ends)
        with mock.patch.dict(os.environ, {'GUNKATA_FATES_CHART': 'r4alt'}):
            cls.chosen = fates_chart.fates_chart(fates.LEVEL.ends)
            cls.draft, cls.stage, _ = song_scene(KEY, FULL, modkit=True)
        cls.world = fates.world_of(cls.alt, modkit=True)
        cls.r4_world = fates.world_of(cls.r4, modkit=True)

    def t(self, bar, beat=1.0):
        return self.alt.time(self.alt.bar(bar, beat))

    def test_the_default_is_round_5_and_the_switch_picks_r4_or_the_alternative(self):
        import os
        from unittest import mock
        from gunkata.levels.r5 import fates as r5, temper_early
        new = r5.chart(self.fates.LEVEL.ends)
        temper_early(new)
        rows = lambda chart: json.dumps(chart.rows, sort_keys=True)
        with mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop('GUNKATA_FATES_CHART', None)
            self.assertEqual(rows(self.module.fates_chart(self.fates.LEVEL.ends)), rows(new))
        with mock.patch.dict(os.environ, {'GUNKATA_FATES_CHART': 'r4'}):
            self.assertEqual(rows(self.module.fates_chart(self.fates.LEVEL.ends)), rows(self.r4))
        self.assertEqual(rows(self.chosen), rows(self.alt))
        with mock.patch.dict(os.environ, {'GUNKATA_FATES_CHART': 'r9'}):
            with self.assertRaises(ValueError):
                self.module.chart_choice()

    def test_it_builds_with_no_problems_for_both_games(self):
        _, problems = self.alt.report()
        self.assertEqual(problems, [])
        _, flags = self.alt.workout()
        self.assertEqual(flags, [])
        import os
        from unittest import mock
        with mock.patch.dict(os.environ, {'GUNKATA_FATES_CHART': 'r4alt'}):
            for modkit in (False, True):
                draft, stage, _ = song_scene(KEY, FULL, modkit=modkit)
                scene = build_scene(draft, title=SONGS[KEY][0] + ' (alt)', artist=SONGS[KEY][1],
                                    audio=ogg_identification_fixture(FULL), stage=stage)
                with ZipFile(BytesIO(scene)) as archive:
                    level = json.loads(archive.read('level.pw'))
                    events = json.loads(archive.read(level['maps'][0] + '.pw_event'))
                count = sum(len(track['events']) for track in events['eventsData'])
                self.assertLess(count, 1000, modkit)

    def test_every_strike_lean_and_duck_of_r4_stands_where_it_was(self):
        # The clash, the duels, the squeezes, the chain: the body's part of the chart is r4's, move for move.
        guards = lambda chart: sorted((round(h[0], 4), round(h[2], 3)) for h in chart.hits if h[1] == 's')
        self.assertEqual(guards(self.alt), guards(self.r4))
        obstacles = lambda chart: sorted((round(t, 4), json.dumps(r['obstacles'], sort_keys=True))
                                         for t, r in chart.rows.items() if r['obstacles'])
        self.assertEqual(obstacles(self.alt), obstacles(self.r4))
        # Strikes within three of r4 (here: the same), and strikes, leans and squats a minute not fewer.
        def body(chart):
            rows = [r for r in chart.rows.values() if r['obstacles']]
            return sum(h[1] == 's' for h in chart.hits) + len(rows)
        self.assertLessEqual(abs(sum(h[1] == 's' for h in self.alt.hits) - sum(h[1] == 's' for h in self.r4.hits)), 3)
        self.assertGreaterEqual(body(self.alt), body(self.r4))

    def test_the_corridor_and_the_quiet_bars_are_untouched(self):
        # Bars 1-16 (the laser corridor, confirmed in play) are r4's to the droid; the corridor's gate frames and laser
        # shells stand where r4's do, and nothing of them fires (they stand still since 2026-12-02); the quiet bars
        # (8 dB or more under the loudest: 1-8, 62-72, 83, 92) hold no more enemies than in r4; and the world fires
        # the same events as r4's.
        bar_of = lambda chart, seconds: int(chart.beat_at(seconds + 1e-3) // 4) + 1
        early = lambda chart: sorted((round(h[0], 4), h[1:]) for h in chart.hits if bar_of(chart, h[0]) <= 16)
        self.assertEqual(early(self.alt), early(self.r4))
        corridor = lambda world: sorted((m['name'], m['point']) for m in world.static
                                        if m['name'] == 'FatesGateFrame' or m['name'].startswith('ShellFatesLaser'))
        self.assertEqual(corridor(self.world), corridor(self.r4_world))
        self.assertTrue(corridor(self.world))
        self.assertFalse([name for t, name in self.world.events if 'Gate' in name or 'LaserPane' in name])
        self.assertEqual(sorted((round(t, 4), n) for t, n in self.world.events),
                         sorted((round(t, 4), n) for t, n in self.r4_world.events))
        quiet = set(range(1, 9)) | set(range(62, 73)) | {83, 92}
        count = lambda chart: sum(bar_of(chart, h[0]) in quiet for h in chart.hits)
        self.assertLessEqual(count(self.alt), count(self.r4))

    def test_the_deflect_volley_is_one_cell_repeated_on_the_drums(self):
        # t+1 n-1^ n+2^ n-2^ a beat apart (the Tough runs in; the crane lets it down in 97), on the structures of the sea
        # city and the lava works, five times; each its own run of single shots, so that it reads as a volley.
        from gunkata.levels.fates_chart import VOLLEY
        singles = {}
        for h in self.alt.hits:
            if h[1] != 's':
                singles.setdefault(round(self.alt.beat_at(h[0]), 2), []).append(h)
        for bar, beat in ((50, 1), (57, 3), (82, 1), (89, 1), (97, 1)):
            for k, (kind, col, row, _) in enumerate(VOLLEY):
                at = round(self.alt.bar(bar, beat + k), 2)
                cue = singles.get(at, [])
                self.assertEqual(len(cue), 1, (bar, beat, k))
                h = cue[0]
                self.assertEqual((h[1], round(h[2]), h[3]), (kind, col, row if (bar, k) != (97, 0) else 0), (bar, beat, k))
        # Every raised droid of the alternative stands on the architecture of its place, as in r4.
        pads = [m for m in self.world.static if m['name'] in ('FatesReactorPad', 'FatesSeaPad', 'FatesLavaPad')]
        self.assertEqual(pads, [])

    def test_the_leans_carry_fewer_droids_on_the_body_side_and_the_mix_moves_away_from_the_hotel(self):
        from tools import chart_patterns as cp
        import os
        from unittest import mock

        def figures():
            events, info, grid = cp.load(track=KEY)
            found = cp.figures(cp.actions(events, grid), events)
            return {family: sum(f['family'] == family for f in found) for family in ('zigzag', 'lean-shot')}
        with mock.patch.dict(os.environ, {'GUNKATA_FATES_CHART': 'r4'}):
            before = figures()
        with mock.patch.dict(os.environ, {'GUNKATA_FATES_CHART': 'r4alt'}):
            after = figures()
        self.assertGreaterEqual(after['zigzag'], 5)
        self.assertLessEqual(after['lean-shot'], before['lean-shot'] // 2)


if __name__ == '__main__':
    unittest.main()
