"""The v4.3 chase grid, paper anchors and isolation from the original level.

Take 23 is the default build (the release, 4.0.0): take 22 with the notes from four plays of it fixed; its tests are
ReleaseTake23Test. The older takes' tests run on a reload of the modules under their switch, and only where their rows
are in the folder (the public repository carries take 23 and take 16's anchors only).

Take 19 (GUNKATA_DEREZZED_TAKE=19) was the default build before it: take 18 with shield guards on the lead's last strong notes (99.097 and 100.339) and
doorways and cover blocks for the ending's runners (derezzed_chase_cover.py). Take 18: take 16 everywhere, and from bar 45 (89.2 s) to the end the raw transplant the owner
liked (clip 2B), fixed by moving men, never cutting (local-scenes/chase/take18/finesse18.py writes
derezzed_chase_take18.json). GUNKATA_DEREZZED_TAKE=16, 17 or 18 still builds those takes; take 16's own tests
run on a reload of the modules under that switch.
"""
import contextlib
import importlib
import math
import os
import colorsys
import hashlib
import json
import tempfile
from pathlib import Path
import unittest
from collections import Counter
from unittest.mock import patch

from gunkata.grid_craft import GridPalette
from gunkata.chartkit import SEQUENCES
from gunkata.design.load import load_design
from gunkata.design.to_chart import design_chart
from gunkata.levels.derezzed_chase_portal import arcade
from gunkata.levels import derezzed_chase as chase
from gunkata.levels import derezzed_chase_dress as dressing
from gunkata.places import check_places, load_anchors, summary
from tools import build_hashes, check_sightlines, check_world
from tools.preview_scene import Scene, see_through


def _archive():
    from gunkata.export import build_scene
    from gunkata.scenes import song_scene

    draft, stage, _ = song_scene(chase.LEVEL.key, chase.END_SECONDS, modkit=True)
    return build_scene(draft, title=chase.LEVEL.title, artist=chase.LEVEL.artist,
                       stage=stage, audio=build_hashes.stand_in(chase.END_SECONDS))


@contextlib.contextmanager
def take(number):
    """The chase modules reloaded under GUNKATA_DEREZZED_TAKE=number (they read the switch on import)."""
    from gunkata.levels import derezzed_chase_slice as slice_t

    def reload():
        # every chase module, the switch first and the level last: some read the take's flags when they are imported
        import sys
        others = sorted((m for name, m in sys.modules.items() if name.startswith('gunkata.levels.derezzed_chase_')
                        and m not in (slice_t, dressing)), key=lambda m: m.__name__)
        for module in (slice_t, *others, dressing, chase):
            importlib.reload(module)
        # The level registry copies a LEVEL's fields once, at its first build: give it this take's.
        from gunkata import levels, productions, scenes
        levels.install()
        level = chase.LEVEL
        scenes.ENDS.pop(level.key, None)
        if level.ends:
            scenes.ENDS[level.key] = level.ends
        scenes.BUILDERS[level.key] = level.builder
        scenes.WORLD_ALLOW[level.key] = tuple(level.checks_allow)
        productions.BRIEFINGS[level.key] = (int(level.briefing[0]), level.briefing[1])
        productions.PALETTE_CUES[level.key] = tuple(level.palette_cues)

    with patch.dict(os.environ, {'GUNKATA_DEREZZED_TAKE': str(number)}):
        reload()
        try:
            yield chase
        finally:
            pass
    reload()


# Takes 17 and 18 use five stock sequences the shared synthetic fixture does not describe (it covers exactly the chart kit's
# short names). This module adds rounded, hand-written stand-ins for them while its tests run.
EXTRA_SEQUENCES = {
    'BeatSpawn_Dance_01': (0, ['Dance_01']),
    'BeatSpawn_Dance_02': (0, ['Dance_02']),
    'Run_BeatShoot_Continue': (.5, ['aim', ('move', 2, .5), 'fire', ('move', 2, .5), ('wait', 1)]),
    'ShortRunNoFire': (0, ['aim', ('move', 1.25, .3), ('wait', .7), 'stop']),
    'Walk_Stop_Shoot': (.09, [('move', 5, 2.5), 'aim', ('wait', .5), 'fire', *(('wait', 2), 'fire') * 6]),
}
_SAVED_CACHE = []


def setUpModule():
    build_hashes._prepare()
    import sequence_fixture
    from gunkata.sequences import CACHE_ENV, FORMAT
    entries = sequence_fixture.sequences() + [sequence_fixture._entry(name, *spec) for name, spec in EXTRA_SEQUENCES.items()]
    handle, path = tempfile.mkstemp(prefix='gunkata-test-sequences-chase-', suffix='.json')
    with os.fdopen(handle, 'w') as stream:
        json.dump({'version': FORMAT, 'source': {'game_version': 'synthetic test fixture'},
                   'sequences': sorted(entries, key=lambda entry: entry['name'].lower())}, stream)
    _SAVED_CACHE.append((CACHE_ENV, os.environ.get(CACHE_ENV), path))
    os.environ[CACHE_ENV] = path


def tearDownModule():
    for env, old, path in _SAVED_CACHE:
        if old is None:
            os.environ.pop(env, None)
        else:
            os.environ[env] = old
        os.remove(path)


DATA16 = json.loads((Path(chase.__file__).with_name('derezzed_chase_anchors.json')).read_text())
STRETCH = (89.2, 101.2)          # take 18's transplanted ending (bar 45 on): before it everything is take 16's
LOCKED_IN_STRETCH = (92.2, 92.7, 93.2, 95.95)
KEPT_16 = (97.2, 98.95)          # take 16's loud bar 49 (a pair and a guard) kept in the ending, moved off the duck
# Clip 2B's raw transplant (slice T), enemies per bar from bar 45, frozen at take 18: the rows themselves stay out of the
# repository (local-data/derezzed_chase/), only these counts are kept.
SLICE_T_PER_BAR = {45: 4, 46: 3, 47: 4, 48: 6, 49: 0, 50: 2}
FLYER_DUCKS = (39.2, 65.2, 67.2, 95.2)
# 4.0.0 (tonight): the 19 men due in a dodge window before the ending, (new t, x) -> (take 16's t, x); see
# tools/check_duck_window.py --zip (0 listed but the punch after the dodge). The pop-in at x +8 comes before both lean
# pillars (after them he stood in the scenery, and 0.6 s from the 75.95 guard was too close).
DODGE_MOVES = {
    (4.45, 2.6): (4.7, 2.6), (6.45, 2.0): (6.7, 2.0), (6.45, 4.0): (6.7, 4.0),
    (41.95, -2.2): (42.2, -2.2), (43.7, 2.2): (44.2, 2.2), (43.825, 3.5): (43.45, 3.5), (43.95, 4.5): (43.2, 4.5),
    (43.95, 2.6): (45.2, 2.6), (45.95, -2.4): (45.2, -2.4), (45.95, -1.4): (45.2, -1.4), (45.95, -1.2): (46.2, -1.2),
    (47.7, -2.5): (47.2, -2.5), (55.45, 2.4): (54.7, 2.4),
    (60.7, -4.4): (61.2, -4.4), (60.7, -3.2): (61.2, -3.2), (60.7, -2.4): (61.2, -2.4), (62.7, 2.6): (62.2, 2.6),
    (75.325, 8.0): (77.7, 8.0), (79.7, -2.5): (79.2, -2.5),
}
# (t, x) -> (new start, take 16's start): seen past the pillar shell, not behind it
OPENING_GUARD_STARTS = {(7.7, -0.5): ([1.6, 28.43], [-3.0, 28.43]), (9.7, 0.5): ([-1.0, 34.43], [3.0, 34.43])}


_LEVELS = Path(chase.__file__).parent


def _have(*takes):
    """Whether the rows of these takes are in the folder (takes 18 to 22 are kept out of the public repository)."""
    return all((_LEVELS / f'derezzed_chase_take{n}.json').is_file() for n in takes)


def _locked(rows):
    return sorted((e['t'], e['x'], e['seq'], e['ahead'], tuple(e['start'])) for e in rows
                  if e['arrival'] in ('guard', 'rider') or e['t'] in RIFF_SHOTS or e['t'] == 59.2)


def _punch(e):
    return e['arrival'] == 'guard' or (abs(e['x']) <= .6 and .6 <= e['ahead'] <= 1.4)


# SHA-256 of sorted (t, x, seq) rows in the 124-enemy pre-T14
# a temporary t14-baseline.json snapshot, captured before additions.
BASELINE_CUES_SHA256 = '1c1510b430139987f64c1df52194cca67dbfdf7b54000f1f95916b212b81efd6'      # take 14's 124 paper cues (history)
# Take 15 re-stages the fill but keeps every locked row of take 14 exactly: the 44 shield guards, the 7 riders, the riff's
# 12 shots (bars 6-16, approved by ear and on video) and the brute dropped at 59.2 s.
RIFF_SHOTS = (11.931, 13.931, 15.931, 17.931, 19.931, 21.931, 23.931, 25.931, 27.931, 28.575, 29.931, 30.575)
LOCKED_ROWS_SHA256 = '00391cbed7e5fa58d6c1e5b12f85e35e103931c95e8a2609128ccad16428bb56'


@unittest.skipUnless(_have(19), 'take 19 rows are not in this repository')
class ChasePlacesTest(unittest.TestCase):
    """Take 19, the earlier release candidate, under GUNKATA_DEREZZED_TAKE=19."""

    @classmethod
    def setUpClass(cls):
        cls._take = take(19)
        cls._take.__enter__()

    @classmethod
    def tearDownClass(cls):
        cls._take.__exit__(None, None, None)

    def test_place_looks_meet_headset_colour_rule(self):
        self.assertEqual(set(chase.LOOKS), {place['key'] for place in chase.PLACES})
        for place, look in chase.LOOKS.items():
            for field in ('main', 'fog', 'glow'):
                colour = getattr(look, field)
                rgb = tuple(int(colour[i:i + 2], 16) / 255 for i in (0, 2, 4))
                _, saturation, brightness = colorsys.rgb_to_hsv(*rgb)
                with self.subTest(place=place, field=field, colour=colour):
                    self.assertGreaterEqual(saturation, .4)
                    if field != 'glow':
                        self.assertLessEqual(brightness, .8)

    def test_enemy_hues_contrast_with_each_place_and_floor_marks(self):
        def hue(colour):
            rgb = tuple(int(colour[i:i + 2], 16) / 255 for i in (0, 2, 4))
            return colorsys.rgb_to_hsv(*rgb)[0] * 360

        for place, look in chase.LOOKS.items():
            enemy = hue(chase.PLACE_TINTS[place])
            # Entrance floor marks use the live glow material.
            for field in ('main', 'fog', 'glow'):
                other = hue(getattr(look, field))
                distance = abs((enemy - other + 180) % 360 - 180)
                with self.subTest(place=place, field=field):
                    self.assertGreaterEqual(distance, 60)

    def test_locked_rows_are_take_14s(self):
        locked = _locked(DATA16['enemies'])
        self.assertEqual(len(locked), 64)
        digest = hashlib.sha256(json.dumps(locked, separators=(',', ':')).encode()).hexdigest()
        self.assertEqual(digest, LOCKED_ROWS_SHA256)

    def test_take_18_is_take_16_before_the_ending_and_keeps_its_locked_rows(self):
        def key(r):
            return json.dumps(r, sort_keys=True)

        def before(rows):          # ints and floats alike (2 and 2.0 were written by different tools)
            return sorted(json.loads(json.dumps([r for r in rows if r['t'] < STRETCH[0]]), parse_int=float), key=key)
        moved = {75.95}            # take 16's guard at 75.7 (a punch target exactly 1.0 s after the one at 74.7)
        ours = [r for r in before(chase.DATA['enemies']) if r['t'] not in moved]
        theirs = [r for r in before(DATA16['enemies']) if r['t'] != 75.7]
        # 4.0.0: the 2.7 s runner runs in through the opening gates instead of through their right post
        # (tools/check_doors.py); only his start changed, his stand, due time and verb are take 16's
        for r in ours:
            if r['t'] == 2.7 and r['x'] == 3.5:
                self.assertEqual(r.pop('start'), [6.5, 19.6])
                r.pop('start_note')
                r['start'] = [7.83, 19.6]
            # 4.0.0 (tonight): the two opening guards start in view past their pillar shells (same stand, time, verb)
            if (r['t'], r['x']) in OPENING_GUARD_STARTS:
                new, old = OPENING_GUARD_STARTS[r['t'], r['x']]
                self.assertEqual(r.pop('start'), new)
                r.pop('start_note')
                r['start'] = old
        # 4.0.0 (tonight): men due in a dodge window moved to the nearest measured onset outside it, never cut
        stable = ('x', 'y', 'seq', 'tier', 'what', 'arrival', 'anchor', 'place', 'role')
        moved_ours = sorted(((r['t'],) + tuple(r[k] for k in stable) for r in ours if (r['t'], r['x']) in DODGE_MOVES))
        ours = [r for r in ours if (r['t'], r['x']) not in DODGE_MOVES]
        old = set(DODGE_MOVES.values())
        moved_theirs = sorted((new[0],) + tuple(r[k] for k in stable)
                              for new, was in DODGE_MOVES.items() for r in theirs if (r['t'], r['x']) == was)
        theirs = [r for r in theirs if (r['t'], r['x']) not in old]
        self.assertEqual(moved_ours, moved_theirs)
        self.assertEqual(len(moved_ours), len(DODGE_MOVES))
        self.assertEqual(sorted(ours, key=key), sorted(theirs, key=key))
        # the ending replaces take 16's guard at 96.7 and rider at 93.7 with 2B (its guard at 98.7 moves to 99.097);
        # take 19 adds the guard on the 100.339 note
        self.assertEqual(len(_locked(chase.DATA['enemies'])), len(_locked(DATA16['enemies'])) - 1)
        # obstacles before the ending: take 16's, every pillar now covering the lane centre, the 78.2 gate one pillar
        ob16 = [(o['t'], o['where']) for o in DATA16['obstacles'] if o['t'] < STRETCH[0]]
        ob18 = [(o['t'], o['where']) for o in chase.DATA['obstacles'] if o['t'] < STRETCH[0]]
        expect = sorted((t, w[-1] if w in ('EL', 'ER') else w) for t, w in ob16 if (t, w) != (78.2, 'EL'))
        self.assertEqual(sorted(ob18), expect)

    def test_take_18_ending_rules(self):
        """The owner's verdicts on 2B and take 17 as rules: move, never cut."""
        enemies, obstacles = chase.DATA['enemies'], chase.DATA['obstacles']
        ending = [e for e in enemies if e['t'] >= STRETCH[0]]

        def bar(t):
            return int((t - 1.2) // 2) + 1
        raw = SLICE_T_PER_BAR
        ours = Counter(bar(e['t']) for e in ending)
        t16 = Counter(bar(e['t']) for e in DATA16['enemies'] if e['t'] >= STRETCH[0])
        for b in range(45, 51):
            with self.subTest(bar=b):
                self.assertGreaterEqual(ours[b], math.ceil(.95 * raw[b]))      # 2B's count, every bar
                self.assertGreaterEqual(ours[b], t16[b])                       # and never thinner than take 16
        # no gates: every pillar covers the lane centre (L, R or C), one at an instant
        pillars = Counter(o['t'] for o in obstacles if o['what'] == 'pillar')
        self.assertFalse([t for t, n in pillars.items() if n > 1])
        self.assertFalse([o for o in obstacles if o['what'] == 'pillar' and o['where'] not in ('L', 'R', 'C')])
        # punch targets: outside the approved figures nobody is punched within 1.0 s of another punch target
        approved = [(11, 32.1), (33.1, 34.3), (69.1, 69.8), (92.1, 93.3)]
        pu = sorted(e['t'] for e in enemies if _punch(e))
        close = [(a, b) for a, b in zip(pu, pu[1:]) if b - a <= 1.0
                 and not any(lo <= a and b <= hi for lo, hi in approved)]
        self.assertEqual(close, [])
        self.assertFalse([e['t'] for e in enemies if e['tier'] == 4 and _punch(e)])
        for e in enemies:
            dv = e['y'] + 1.04 - 1.65
            angle = math.degrees(math.atan2(dv, math.hypot(e['x'], e['ahead'])))
            with self.subTest(t=e['t'], x=e['x']):
                self.assertLessEqual(angle, 20)                      # nobody above 20 degrees look-up
                if e['y'] < -.5:                                     # a lower-deck man is seen coming
                    self.assertGreaterEqual(e['ahead'], 4)
                    self.assertGreaterEqual(angle, -25)
                    self.assertFalse(any(0 <= e['t'] - o['t'] < .8 for o in obstacles))
        # the ending: nobody due from 0.7 s before to 1.0 s after a duck or lean but the punch right after it
        dodges = [o['t'] for o in obstacles if o['t'] >= STRETCH[0] - 1]
        for e in ending:
            for c in dodges:
                d = e['t'] - c
                self.assertFalse(-.7 <= d < 1.0 - 1e-6 and not (_punch(e) and .3 <= d), (e['t'], e['x'], c))
        # a four-hit to be shot stands back and alone (0.6 s), off the lane centre so he is not run into
        for e in ending:
            if e['tier'] == 4:
                self.assertFalse(any(o is not e and abs(o['t'] - e['t']) < .6 for o in enemies), e['t'])
                self.assertGreaterEqual(e['ahead'], 7)
                self.assertGreaterEqual(abs(e['x']), 1.5)
        # the three guards at the end stand without a multi-hit man among them; no body near a landing flyer
        self.assertEqual([e['what'] for e in enemies if 91.9 <= e['t'] <= 93.3], ['jackal'] * 3)
        for c in FLYER_DUCKS:
            zc = c * 3 + .5
            for e in enemies:
                if e['arrival'] == 'rider' or e['y'] >= 2.6:
                    continue
                with self.subTest(flyer=c, t=e['t']):
                    for x, z in ((e['x'], e['z']), tuple(e['start'])):
                        self.assertFalse(abs(x) < 2.6 and abs(z - zc) < 1.4 and abs(e['t'] - c) < 3)

    def test_take_19_note_punches_and_cover(self):
        guards = {e['t']: e for e in chase.DATA['enemies'] if e['arrival'] == 'guard' and e['t'] >= 98}
        self.assertEqual(sorted(guards), [99.097, 100.339])      # the lead's notes 0.49 and 0.50 (take19/lead_notes.json)
        for e in guards.values():
            self.assertTrue(abs(e['x']) <= .6 and .6 <= e['ahead'] <= 1.4)      # ends in the player's path
        self.assertIn(100.339, chase.DATA['allowed_crowding'])
        cover = dict(next(n[1] for n in chase.geometry().notes if n[0] == 'take 19 cover'))
        self.assertEqual(len(cover), 17)
        self.assertGreaterEqual(sum(any(p.startswith('door') for p in v) for v in cover.values()), 10)
        # 4.0.0 tonight: the lower-deck men moved in to 3.5 m, where one has no room for a stand block
        self.assertGreaterEqual(sum('cover' in v for v in cover.values()), 10)

    def test_take_18_cues_on_measured_onsets(self):
        notes = build_hashes.ROOT / 'local-scenes' / 'derezzed.notes.json'
        if not notes.is_file():
            self.skipTest('the local hearing pack is unavailable')
        data = json.loads(notes.read_text())
        onsets = sorted([t for t, s in data['onsets']['drums'] if s >= .3] + [t for t, s in data['onsets']['bass'] if s >= .3]
                        + [t for t, s in data['onsets']['other'] if s >= .5]
                        + [t for t, _, _, a in data['notes']['other'] if a >= .4]
                        + [t for t, _, _, a in data['notes']['bass'] if a >= .4])
        cues = [r['t'] for r in chase.DATA['enemies'] + chase.DATA['obstacles'] if r['t'] >= STRETCH[0] or r['t'] == 75.95]
        for t in cues:
            self.assertLessEqual(min(abs(t - o) for o in onsets), .06, t)

    def test_take_16_still_builds(self):
        with take(16) as t16:
            self.assertEqual(t16.DATA, DATA16)
            self.assertEqual(t16.slice_t.SKIP_PIECES, ())
            chart, _, _ = t16.build(t16.END_SECONDS)
            self.assertIn('PistonGate', {name for _, name in chart.events})

    def test_allowances_are_the_documented_ones(self):
        """check_lane reads no allowance and finds nothing in this level: the only allowance is the arcade hall's replay note."""
        self.assertEqual([entry[:2] for entry in chase.LEVEL.checks_allow], [('replay', 'GridArcade/GridArcadeHall')])

    def test_blackout_and_return_cues(self):
        cues = {round(cue[0], 3): cue for cue in chase.palette_cues()}
        self.assertEqual(cues[58.575][2:5], ('000000', '000000', '8FE3FF'))      # lights out, glow parts stay lit
        self.assertTrue(all(at in cues and at + .5 in cues for at in (51.2, 69.2, 92.2)))
        self.assertFalse(any(90.2 < at < 92.2 for at in cues))
        chart, _, _ = chase.build(chase.END_SECONDS)
        self.assertIn((58.575, 'BlackoutFlyover'), chart.events)
        self.assertFalse(any(row['obstacles'] and abs(float(row['time']) - 58.575) < .001
                             for row in chart.beat_data()))

    def test_bar_45_scene_stays_still(self):
        build_hashes._prepare()
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'chase.zip'
            path.write_bytes(_archive())
            scene = Scene(path)
            colours = set()
            # Include the start, sample every 0.05 s, and stop just before the return.
            for i in range(40):
                at = 90.2 + i * .05
                self.assertFalse(scene.moving_props(at, linger=0), f'moving at {at:.2f}')
                colours.add(tuple(scene.color(at)[key] for key in
                                  ('mainColor', 'fogColor', 'glowColor', 'enemyColor')))
            self.assertEqual(len(colours), 1)

    def test_four_flyer_events_and_ducks(self):
        chart, _, stage = chase.build(chase.END_SECONDS)
        for i, bar in enumerate((20, 33, 34, 48), 1):
            self.assertIn((chase.time(bar) - 2.2, f'FlyerLanding{i}'), chart.events)
            self.assertTrue(any(o['type'].startswith('Limbo') for o in chart.rows[chase.time(bar)]['dynamic']))
        self.assertEqual(sum(m['key'].startswith('FlyerLanding') for m in stage.art['propsDictionary']), 4)

    def test_duck_punches_and_obstacles(self):
        ducks = [o for o in chase.DATA['obstacles'] if o['what'] == 'duck' and o.get('section') != 'slice T']
        self.assertEqual([(o['bar'], o['beat'], o['t']) for o in ducks],
                         [(20, 1.0, 39.2), (33, 1.0, 65.2),
                          (34, 1.0, 67.2), (48, 1.0, 95.2)])
        for due, duck in ((40.075, 39.2), (95.95, 95.2)):
            guard, = [e for e in chase.DATA['enemies'] if e['t'] == due]
            self.assertEqual((guard['arrival'], guard['seq'], guard['role'], guard['x'], guard['ahead'], guard['fires_s_from_due']),
                             ('guard', 'shield', 'punch', 0.0, 1.0, None))
            self.assertTrue(.45 <= due - duck <= .9)
            # nobody due in the 0.35 s before the punch; take 17's transplanted shot comes 0.25 s after the last one
            self.assertEqual([e['t'] for e in chase.DATA['enemies'] if due - .35 < e['t'] < due + .2], [due])
            self.assertFalse(any(duck < e['t'] < due for e in chase.DATA['enemies']))
        self.assertEqual(len(chase.DUCK_PUNCH_EXCEPTIONS), 4)

    def test_places_tile_the_song(self):
        self.assertEqual(len(chase.PLACES), 10)
        self.assertEqual([b for p in chase.PLACES for b in range(p['first_bar'], p['last_bar'] + 1)], list(range(1, 52)))
        self.assertAlmostEqual(chase.time(1), 1.2)
        self.assertAlmostEqual(chase.time(51), 101.2)

    def test_anchors_and_paper_geometry(self):
        with take(16) as t16:
            places, anchors = load_anchors(t16.Path(t16.__file__).with_name('derezzed_chase_anchors.json'))
            self.assertEqual(len(anchors), 146)
            self.assertEqual({name for p in places for name in p['anchors']}, {a.label for a in anchors})
            geo = t16.geometry()
            geo.voids = [(t16.zbar(10), t16.zbar(14))]
            counts = summary(check_places(geo, anchors))
            for key in ('stands', 'runway_clear', 'seen_from_12m'):
                self.assertEqual(counts[key], 0, counts)
            # A rider gate is built where no re-staged man would stand behind its posts (take 15 had none; take 16 has one).
            self.assertTrue(any(width == 2.5 for _, _, width, _, _, _ in geo.openings))
            self.assertGreaterEqual(sum(width == 1.5 for _, _, width, _, _, _ in geo.openings), 20)
        # Take 18: every anchor stands and is seen; the transplanted runs are judged on the built world by
        # tools/check_paths.py (0 MUST FIX), which this paper runway test only approximates.
        places, anchors = load_anchors(chase.Path(chase.__file__).with_name('derezzed_chase_take19.json'))
        self.assertEqual(len(anchors), 158)
        geo = chase.geometry()
        geo.voids = [(chase.zbar(10), chase.zbar(14))]
        counts = summary(check_places(geo, anchors))
        self.assertEqual((counts['stands'], counts['seen_from_12m']), (0, 0), counts)
        self.assertLessEqual(counts['runway_clear'], 4, counts)

    def test_empty_build(self):
        with patch.dict(os.environ, {'GUNKATA_DEREZZED_CHASE': 'places'}):
            chart, _, stage = chase.build(105.047)
            self.assertEqual(chart.beat_data(), [])
            self.assertEqual(stage.events, ())
            self.assertTrue(stage.art['propsDictionary'])

    def test_due_times_and_ground_stands_match_the_anchors(self):
        chart = chase.chart_for_design(chase.END_SECONDS)
        targets = Counter()
        for seconds, row in chart.rows.items():
            for target, act in zip(row['targets'], row.get('acts', ())):
                column, level = map(int, target['placement'].split(','))
                dx, dy, dz = map(float, target['enemyOffset'].split(',')[:3])
                self.assertEqual(level, 0)
                self.assertIn(dy, (0, 3.0, 4.0, -2.5))     # the 4 m ring and decks, the trench's 3 m gantry; lower decks 2.5 m down
                targets[(round(act[0], 3), round(column * 3 + dx, 3),
                         round(seconds * 3 + 12 + dz, 3), target['enemySequence'])] += 1
        enemies = chase.DATA['enemies']
        self.assertEqual(targets, Counter((e['t'], e['x'], e['z'], SEQUENCES.get(e['seq'], e['seq']))
                                   for e in enemies))
        self.assertEqual(Counter(e['arrival'] for e in enemies), {
            'run': 96, 'pop': 9, 'rider': 6, 'guard': 44, 'drop': 3})
        self.assertEqual([(e['t'], e['y']) for e in enemies if e['y'] != 0 and not STRETCH[0] <= e['t'] < STRETCH[1]],
                         [(47.7, 4.0), (47.7, 4.0)])      # take 16's balcony pair (its first man moved out of the 46.7 lean
        # window to stand with the second: a mirrored pair); the ending's decks are 2B's
        for bar in range(6, 17):
            guards = [e for e in enemies if e['bar'] == bar and e['arrival'] == 'guard']
            self.assertEqual(sorted(e['beat'] for e in guards), [1.208, 1.708])
            if bar < 16:
                self.assertTrue(any(e['bar'] == bar and e['beat'] == 2.462 for e in enemies))
        obstacles = [{**row, 'obstacles': row['obstacles'] + row['dynamicObstacles']}
                     for row in chart.beat_data() if row['obstacles'] or row['dynamicObstacles']]
        self.assertEqual(len(obstacles), 15)
        self.assertEqual(sum(len(row['obstacles']) for row in obstacles), 15)
        self.assertEqual(sum(len(row['obstacles']) == 2 for row in obstacles), 0)      # no gates (take 18)
        self.assertEqual(sum(o['type'].startswith('Limbo') for row in obstacles for o in row['obstacles']), 5)
        self.assertEqual(sum(t['enemyType'] == 'Shield' for row in chart.beat_data() for t in row['targets']), 44)

    def test_paper_converter_preserves_due_times(self):
        path = build_hashes.ROOT / 'local-scenes' / 'designs' / 'derezzed' / 'design'
        if not path.is_dir():
            self.skipTest('local v4.3 paper design is unavailable')
        design = load_design(path)
        self.assertEqual(design.problems, [])
        chart, _ = design_chart(design)
        # Take 15 re-staged the fill; the locked figure (guards, riders, riff shots, the brute) still sits on the paper's times.
        paper = Counter(round(hit[0], 3) for hit in chart.hits)
        locked = Counter(e['t'] for e in chase.DATA['enemies']
                         if e['arrival'] in ('guard', 'rider') or e['t'] in RIFF_SHOTS or e['t'] == 59.2)
        # takes 18-19 moved two of take 16's guards off their paper beats (75.7 -> 75.95, 98.7 -> 99.097) and added
        # one on the lead note at 100.339
        self.assertEqual(locked - paper, Counter({75.95: 1, 99.097: 1, 100.339: 1}))
        built = chase.chart_for_design(chase.END_SECONDS)
        self.assertEqual([round(t, 1) for t, r in sorted(built.rows.items()) if any(o['type'].startswith('Limbo') for o in r.get('dynamic', []))], [39.2, 65.2, 67.2, 95.2])

    def test_built_shells_pack_and_due_times(self):
        from gunkata.body.pack import from_zip
        from gunkata.gates.place_gates import zip_chart
        from gunkata.study.layout.grids import OursGrid

        build_hashes._prepare()
        with patch.dict(os.environ, {'GUNKATA_DEREZZED_CHASE': '1'}):
            from gunkata.scenes import song_scene
            _, stage, _ = song_scene('derezzed', chase.END_SECONDS, modkit=True)
        self.assertEqual([p['id'] for p in stage.packs], ['gunkata.programs'])
        self.assertEqual(stage.obstacle_set, 'Hidden')
        shells = [m for group in stage.art['staticCullingRanges'] for m in group['members']
                  if m['name'].startswith('ShellChase')]
        self.assertEqual(len(shells), 11)  # Four rising ducks are covered by their flyers.
        # the four flyer ducks have no shell (their craft covers them); take 18's one transplanted duck has one
        self.assertEqual(sum('Limbo' in m['name'] for m in shells), 1)
        materials = {name for model in stage.art['propsDictionary']
                     for node in dressing.pieces._nodes(model['object'])
                     for part in node['components'] if part['type'] == 'MeshRenderer'
                     for name in part['materials']}
        self.assertFalse({name for name in materials if see_through(name)})
        allowances, key = check_world.allowances(chase.LEVEL.title)
        self.assertEqual(key, chase.LEVEL.key)
        self.assertFalse(any(check == 'bare' for check, _, _ in allowances))

        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'chase.zip'
            path.write_bytes(_archive())
            expected = Counter(e['t'] for e in chase.DATA['enemies'])
            # Raw written rows and the anchor schedule are compared above;
            # sequence-dependent readers can infer different due times from a
            # stand-in cache, but must retain all targets.
            for packed in (from_zip(path), zip_chart(path, OursGrid(path))):
                self.assertEqual(sum(e['kind'] != 'obstacle' for e in packed['events']), 158)
            scene = Scene(path, encounters=True)
            sight = check_sightlines.check(path, lean=.4,
                                           geometry=check_sightlines.GeometryIndex(scene, glass_solid=True))
            self.assertEqual(sight['must_fix'], 0)
            self.assertEqual(sight['target_count'], 158)
            self.assertEqual([(row['written'], row['body']['due']) for row in sight['targets']
                              if row['body']['due'] < .70], [])
            # Bridge holds the trench look throughout bar 45; its own look
            # settles after the return flash at 92.2 seconds.
            def place_sample(place):
                return 92.71 if place['key'] == 'bridge' else chase.time(place['first_bar']) + .01
            self.assertEqual(len({scene.color(place_sample(p))['fogColor']
                                  for p in chase.PLACES}), 10)
            for place in chase.PLACES:
                colour = scene.color(place_sample(place))
                self.assertEqual(colour['enemyColor'], chase.PLACE_TINTS[place['key']])
            # The city brute remains a drop. The stand-in sequence cache does
            # not model the real animation lifetime, so inspect the written row.
            brute = [e for e in chase.DATA['enemies'] if e['t'] == 59.2]
            self.assertEqual([(e['arrival'], e['seq'], e['tier']) for e in brute],
                             [('drop', 'drop', 4)])

    def test_set_piece_events_are_on_the_chart(self):
        chart, _, stage = chase.build(chase.END_SECONDS)
        events = {name: at for at, name in chart.events}
        for name, bar, beat in (
            ('ForkedArch', 1, 1), ('DerezWall', 17, 1), ('RiderServiceGates', 17, 1),
            ('PistonGate', 23, 1), ('RelayDisconnect', 40, 1), ('DroneReturn', 44, 1),
            ('FreightBargeReturn', 44, 2), ('RelayCarrier', 46, 3), ('CarrierCoreBlast', 50, 1),
            ('WhiteClosing', 51, 1), ('GunkataGridArcadeHall', 51, 2),
        ):
            with self.subTest(cue=name):
                self.assertAlmostEqual(events[name], chase.time(bar, beat))
        self.assertAlmostEqual(max(events.values()) + 2, chase.END_SECONDS)
        # take 17 leaves out the pieces that covered the view or marked take 16 men who are gone
        self.assertFalse([name for name in events if name.startswith(chase.slice_t.SKIP_PIECES)])
        models = {model['key']: model['object'] for model in stage.art['propsDictionary']}
        for name in ('ForkedArch', 'DerezWall', 'RiderServiceGates', 'RelayCarrier', 'GridArcade'):
            with self.subTest(model=name):
                root, = models[name]['children']
                rest = root['children'][0]['components'][0]['values']
                self.assertLess(max(float(axis) for axis in rest.split(',')[-3:]), .01)

    def test_dressing_keeps_the_sequence_placements_and_arcade(self):
        with patch.object(chase, 'dress', side_effect=lambda stage, *_: stage):
            before, _, undressed = chase.build(chase.END_SECONDS, modkit=True)
        after, _, dressed = chase.build(chase.END_SECONDS, modkit=True)
        self.assertEqual(before.beat_data(), after.beat_data())
        self.assertEqual(before.events, after.events)
        self.assertEqual(undressed.geometry, dressed.geometry)
        self.assertTrue(set(undressed.events).issubset(dressed.events))
        self.assertEqual(undressed.art['staticCullingRanges'], dressed.art['staticCullingRanges'])

        def members(stage):
            return [member for group in stage.art['dynamicCullingRanges'] for member in group['members']]

        self.assertEqual(members(undressed), members(dressed))
        old_models = {model['key']: model for model in undressed.art['propsDictionary']}
        new_models = {model['key']: model for model in dressed.art['propsDictionary']}
        self.assertEqual(new_models['GridArcade'], old_models['GridArcade'])
        at = chase.time(51, 2)
        palette = GridPalette(modkit=True)
        expected, _, _ = arcade({'white': at - .33, 'hit': at}, palette, chase.END_SECONDS,
                                runner_material=palette.ally)
        self.assertEqual(new_models['GridArcade'], expected[0])
        for member in members(undressed):
            name = member['name']
            if name != 'GridArcade' and not name.startswith('FlyerLanding'):
                with self.subTest(model=name):
                    self.assertNotEqual(new_models[name], old_models[name])
                    moving_parts = [node['name'] for node in dressing.pieces._nodes(new_models[name]['object'])
                                    if any(part['type'] == 'ScriptedTween' for part in node['components'])]
                    self.assertEqual(len(moving_parts), len(set(moving_parts)))


@unittest.skipUnless(_have(19, 20), 'takes 19 and 20 rows are not in this repository')
class Take20Test(unittest.TestCase):
    """Take 20 (GUNKATA_DEREZZED_TAKE=20, "Derezzed Chase (take 20)"): bars 1-17 as take 19, bars 18-52 remapped after
    the owner's first play (local-scenes/chase/take20/compose20.py), with the two scenery fixes the loading build proved."""

    @classmethod
    def setUpClass(cls):
        cls.t19 = json.loads(Path(chase.__file__).with_name('derezzed_chase_take19.json').read_text())
        cls.t20 = json.loads(Path(chase.__file__).with_name('derezzed_chase_take20.json').read_text())

    def test_opening_and_riff_are_take_19s(self):
        before = [e for e in self.t19['enemies'] if e['t'] < 35.2]
        self.assertEqual([e for e in self.t20['enemies'] if e['t'] < 35.2], before)
        self.assertEqual([o for o in self.t20['obstacles'] if o['t'] < 35.2],
                         [o for o in self.t19['obstacles'] if o['t'] < 35.2])
        for t in RIFF_SHOTS:
            self.assertTrue(any(abs(e['t'] - t) < .001 for e in before), t)

    def test_approved_figures_are_kept(self):
        rows = {(round(e['t'], 3), e['x']) for e in self.t20['enemies']}
        for t in (40.075, 51.2, 51.7, 59.2, 69.2, 69.7, 70.2, 92.2, 92.7, 93.2, 95.95):
            old = [(round(e['t'], 3), e['x']) for e in self.t19['enemies'] if abs(e['t'] - t) < .01]
            self.assertTrue(old and set(old) <= rows, t)
        ducks = sorted(o['t'] for o in self.t20['obstacles'] if o['what'] == 'duck')
        for t in FLYER_DUCKS:
            self.assertIn(t, ducks)

    def test_ending_on_the_last_hit(self):
        guards = sorted(e['t'] for e in self.t20['enemies'] if e['arrival'] == 'guard' and e['t'] > 102)
        self.assertEqual(guards, [103.2, 103.2, 103.2])                 # three across, one sweep, on the last hit
        self.assertEqual(sorted(e['x'] for e in self.t20['enemies'] if e['t'] == 103.2), [-.6, 0.0, .6])
        self.assertEqual(max(e['t'] for e in self.t20['enemies']), 103.2)
        duck = [o['t'] for o in self.t20['obstacles'] if o['what'] == 'duck' and o['t'] > 100]
        self.assertEqual(duck, [102.7])                                  # duck, then the punch half a second later
        with take(20) as t20:
            self.assertEqual(t20.FINAL, 52)
            self.assertGreater(t20.time(52, 2), 103.2)                 # the arcade comes after the last hit
            self.assertLess(t20.END_SECONDS, 105.047)
            self.assertGreater(t20.END_SECONDS, t20.time(52, 2) + 1)
            chart = t20.chart_for_design(t20.END_SECONDS)
            self.assertIn(103.2, chart.allowed_crowding)

    def test_new_cues_on_measured_onsets(self):
        notes = Path(chase.__file__).parent.parent.parent / 'local-scenes' / 'derezzed.notes.json'
        if not notes.exists():
            self.skipTest('the hearing pack is the player\'s own (local-scenes)')
        data = json.loads(notes.read_text())
        onsets = sorted([t for t, s in data['onsets']['drums'] if s >= .3] + [t for t, s in data['onsets']['bass'] if s >= .3]
                        + [t for t, s in data['onsets']['other'] if s >= .35] + [t for t, _ in data['drums']['kick']]
                        + [t for t, _, _, a in data['notes']['other'] if a >= .35]
                        + [t for t, _, _, a in data['notes']['bass'] if a >= .3])
        for r in self.t20['enemies'] + self.t20['obstacles']:
            if r['t'] >= 35.2:
                self.assertLessEqual(min(abs(r['t'] - o) for o in onsets), .06, r['t'])

    def test_lower_deck_men_have_decks(self):
        low = [e for e in self.t20['enemies'] if e['y'] < -.5]
        self.assertTrue(low)
        self.assertTrue(all(e.get('deck') for e in low))

    def test_scenery_ids_and_line_of_fire(self):
        from tools import check_line_of_fire, check_scenery_ids
        build_hashes._prepare()
        with take(20) as t20, tempfile.TemporaryDirectory() as folder:
            from gunkata.export import build_scene
            from gunkata.scenes import song_scene
            draft, stage, _ = song_scene(t20.LEVEL.key, t20.END_SECONDS, modkit=True)
            path = Path(folder) / 'take20.zip'
            path.write_bytes(build_scene(draft, title='Derezzed Chase (take 20)', artist=t20.LEVEL.artist, stage=stage,
                                         audio=build_hashes.stand_in(t20.END_SECONDS)))
            art, events = check_scenery_ids.read_zip(path)
            self.assertEqual([f for f in check_scenery_ids.check(art, events) if f[0] == 'MUST FIX'], [])
            self.assertEqual(check_line_of_fire.main([str(path)]), 0)


@unittest.skipUnless(_have(20, 21), 'takes 20 and 21 rows are not in this repository')
class Take21Test(unittest.TestCase):
    """Take 21 (GUNKATA_DEREZZED_TAKE=21, "Derezzed take 21"): take 20's world, the whole chart realised from the owner's
    body score v2 (local-scenes/chase/take21/compose21.py); the play rules are checked on the rows."""

    @classmethod
    def setUpClass(cls):
        cls.t20 = json.loads(Path(chase.__file__).with_name('derezzed_chase_take20.json').read_text())
        cls.t21 = json.loads(Path(chase.__file__).with_name('derezzed_chase_take21.json').read_text())

    def test_riff_pairs_are_take_20s(self):
        for t0 in [round(11.304 + 2 * i, 3) for i in range(11)]:
            for t in (t0, round(t0 + .25, 3)):
                old = [(abs(e['x']), e['arrival']) for e in self.t20['enemies'] if abs(e['t'] - t) < .001]
                new = [(abs(e['x']), e['arrival']) for e in self.t21['enemies'] if abs(e['t'] - t) < .001]
                self.assertEqual(new, old, t)      # pass 2: the pairs after the 28.94 and 30.94 leans swing mirrored

    def test_flyers_land_on_the_score_ducks(self):
        flyers = [o['t'] for o in self.t21['obstacles'] if o.get('flyer')]
        self.assertEqual(flyers, self.t21['flyers'])
        self.assertEqual([round(t, 2) for t in flyers], [39.16, 65.16, 95.16])

    def test_play_rules(self):
        enemies, obstacles = self.t21['enemies'], self.t21['obstacles']
        declared = {33.2, 33.7, 34.2, 92.16, 92.66, 93.16} | {round(11.304 + 2 * i + d, 3) for i in range(11) for d in (0, .25)}
        for o in obstacles:                       # pass 2: the dodge allowances of the coordinator's ruling
            for e in enemies:
                d = e['t'] - o['t']
                if not -.7 <= d < 1.0 - 1e-6:
                    continue
                if e['role'] == 'punch':          # the punch 0.3 s or more after a dodge, or 0.35 s or more before it
                    self.assertTrue(d >= .3 - 1e-6 or d <= -.35 + 1e-6, (o['t'], e['t']))
                else:                             # a shot no closer than 0.25 s; inside a lean's reach on its open side
                    self.assertGreaterEqual(abs(d), .25 - 1e-6, (o['t'], e['t']))
                    if o['what'] == 'pillar' and -.5 < d < 0:
                        self.assertEqual(e['x'] < 0, o['where'] == 'R', (o['t'], e['t']))
        guards = sorted(e['t'] for e in enemies if e['arrival'] == 'guard')
        for a, b in zip(guards, guards[1:]):      # one guard approaching at a time (the second punch rezzes in close)
            if not (round(a, 3) in declared and round(b, 3) in declared):
                self.assertGreaterEqual(b - a, 1.25 - 1e-6, (a, b))
        for e in enemies:
            if e['role'] == 'shoot':
                self.assertGreaterEqual(abs(e['x']), 1.2, e['t'])

    def test_switch_builds_take_21(self):
        with take(21) as t21:
            self.assertEqual(t21.FINAL, 52)
            self.assertEqual(len(t21.DATA['enemies']), len(self.t21['enemies']))
            chart = t21.chart_for_design(t21.END_SECONDS)
            self.assertIn(92.16, chart.allowed_crowding)
        self.assertEqual(chase.slice_t.TAKE, '23')


@unittest.skipUnless(_have(22), 'take 22 rows are not in this repository')
class Take22(unittest.TestCase):
    """Take 22: take 21 with the owner's notes from playing it (punch targets end in front of him, pillar pairs a body
    can cross, a thinner riff on raised galleries, more dodges late)."""

    @classmethod
    def setUpClass(cls):
        cls.d = json.loads(Path(chase.__file__).with_name('derezzed_chase_take22.json').read_text())

    def test_punch_targets_end_in_front_without_crossing(self):
        for e in self.d['enemies']:
            if e['role'] != 'punch':
                continue
            self.assertLessEqual(abs(e['x']), .6 + 1e-9, e['t'])
            sx = e['start'][0]
            self.assertFalse(abs(sx) > .05 and abs(e['x']) > .05 and (sx > 0) != (e['x'] > 0), e['t'])

    def test_opposite_pillars_leave_time_to_cross(self):
        posts = sorted((o['t'], o['where']) for o in self.d['obstacles'] if o['what'] == 'pillar')
        for (a, wa), (b, wb) in zip(posts, posts[1:]):
            if wa != wb:
                self.assertGreaterEqual(b - a, .45 - 1e-6, (a, b))

    def test_riff_is_thinner_and_on_the_galleries(self):
        riff = [e for e in self.d['enemies'] if 11 < e['t'] < 33 and e['role'] == 'shoot']
        self.assertLessEqual(len(riff), 20)
        self.assertTrue(all(e.get('gallery') and e['y'] >= 3.5 for e in riff))

    def test_switch_builds_take_22(self):
        with take(22) as t22:
            self.assertTrue(t22.slice_t.TAKE22 and t22.slice_t.TAKE21)
            self.assertEqual(len(t22.DATA['enemies']), len(self.d['enemies']))
        self.assertEqual(chase.slice_t.TAKE, '23')


class ReleaseTake23Test(unittest.TestCase):
    """Take 23, the default build and the release (4.0.0, "Derezzed - Grid Pursuit"): take 22 with the notes from four
    plays of it fixed (flyers from ahead, drop gates down early, arriving posts earlier, light cycles on the riff,
    the riff's rows alternating between the galleries and the deck below the lane)."""

    @classmethod
    def setUpClass(cls):
        cls.d = json.loads((_LEVELS / 'derezzed_chase_take23.json').read_text())

    def test_take_23_is_the_default(self):
        self.assertEqual(chase.slice_t.TAKE, '23')
        self.assertTrue(chase.slice_t.TAKE23 and chase.slice_t.TAKE22 and chase.slice_t.TAKE21)
        self.assertEqual(chase.DATA, self.d)
        self.assertEqual(chase.FINAL, 52)

    def test_derezzed_builds_the_chase_as_recorded(self):
        # `derezzed` is the chase by default, under the library's title, and builds to its recorded hashes.
        from gunkata.scenes import SONGS, VERSIONS, resolve_track
        with patch.dict(os.environ, {}, clear=False):
            os.environ.pop('GUNKATA_DEREZZED_CHASE', None)
            os.environ.pop('GUNKATA_DEREZZED_TAKE', None)
            self.assertEqual(resolve_track('derezzed'), 'derezzed_chase')
            self.assertEqual(build_hashes.compare(['derezzed'], report=lambda _: None), [])
        self.assertEqual(SONGS['derezzed_chase'][0], 'Derezzed - Grid Pursuit')
        self.assertEqual((chase.LEVEL.version, VERSIONS['derezzed']), ('4.0.0', '4.0.0'))
        with patch.dict(os.environ, {'GUNKATA_DEREZZED_CHASE': '0'}):
            self.assertEqual(resolve_track('derezzed'), 'derezzed')          # the 3.x grid, for comparison

    def test_place_looks_meet_headset_colour_rule(self):
        ChasePlacesTest.test_place_looks_meet_headset_colour_rule(self)

    def test_enemy_hues_contrast_with_each_place_and_floor_marks(self):
        ChasePlacesTest.test_enemy_hues_contrast_with_each_place_and_floor_marks(self)

    def test_allowances_are_the_documented_ones(self):
        ChasePlacesTest.test_allowances_are_the_documented_ones(self)

    def test_empty_build(self):
        ChasePlacesTest.test_empty_build(self)

    def test_places_tile_the_song(self):
        self.assertEqual(len(chase.PLACES), 10)
        self.assertEqual([b for p in chase.PLACES for b in range(p['first_bar'], p['last_bar'] + 1)], list(range(1, 53)))
        self.assertGreater(chase.END_SECONDS, chase.time(52, 2) + 1)
        self.assertLess(chase.END_SECONDS, 105.047)

    def test_flyers_come_from_ahead_on_the_ducks(self):
        ducks = {round(o['t'], 2) for o in self.d['obstacles'] if o.get('flyer') and o['what'] == 'duck'}
        self.assertEqual(len(self.d['flyers']), 4)
        self.assertTrue({round(t, 2) for t in self.d['flyers']} <= ducks)       # each flyer sets down on a score duck
        self.assertIn(84.69, ducks)                                              # and the one drop gate kept

    def test_punch_targets_end_in_front_without_crossing(self):
        Take22.test_punch_targets_end_in_front_without_crossing(self)

    def test_opposite_pillars_leave_time_to_cross(self):
        Take22.test_opposite_pillars_leave_time_to_cross(self)

    def test_lean_sides_alternate(self):
        sides = [o['where'] for o in sorted(self.d['obstacles'], key=lambda o: o['t']) if o['what'] == 'pillar']
        run = longest = 1
        for a, b in zip(sides, sides[1:]):
            run = run + 1 if a == b else 1
            longest = max(longest, run)
        self.assertLessEqual(longest, 5)          # "a lot of left blocks ... in a row": no long one-sided runs

    def test_every_enemy_fires_or_is_a_declared_exception(self):
        idle = [e['t'] for e in self.d['enemies'] if e['seq'] in ('bsN', 'nofire') and e['role'] == 'shoot']
        self.assertLessEqual(len(idle), 12)       # the men due on arrival before a post hides them (NoFire on purpose)

    def test_set_pieces_and_scenery_ids(self):
        from tools import check_scenery_ids
        build_hashes._prepare()
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'take23.zip'
            path.write_bytes(_archive())
            art, events = check_scenery_ids.read_zip(path)
            self.assertEqual([f for f in check_scenery_ids.check(art, events) if f[0] == 'MUST FIX'], [])


if __name__ == '__main__':
    unittest.main()
