import legacy_levels  # noqa: F401  pins the 3.x Derezzed for this module
import sequence_fixture  # noqa: F401  synthetic enemy sequences: the tests need no game file
import unittest

from gunkata.lighting import (MAX_CUES, MIN_CUE, Family, Look, accent_cues, baked, check, distance, fingerprint,
                              readable, variant)
from gunkata.productions import FAMILIES, PALETTE_CUES

FAMILY = Family(acts=((0.0, Look('203040', '304860', '90D0FF')), (40.0, Look('503060', '604070', 'F0B0FF'))),
                accent=Look('601010', '401010', 'FF5030'), enemy='000000', hot_enemy='FF3020')
EARLY = Family(**{**FAMILY.__dict__, 'peak': 0.0})      # the accent out of the way, on the first bar


def setUpModule():          # a test of the 3.x level: since 4.0.0 derezzed is the chase
    legacy_levels.pin()


def tearDownModule():
    legacy_levels.unpin()


def song(pattern, bar=2.0):
    """An accent map from one letter per bar: L loud, l loud and a little quieter, - no kick, q a hush."""
    bars = []
    for index, letter in enumerate(pattern):
        kick = letter in 'Ll'
        notes = []
        if index and kick and pattern[index - 1] in '-q':
            notes.append('KICK BACK')
        if index and not kick and pattern[index - 1] in 'Ll':
            notes.append('kick out')
        bars.append({'bar': index + 1, 'time': index * bar, 'level': {'L': -2.0, 'l': -3.0, '-': -9.0, 'q': -15.0}[letter],
                     'kicks': 4 if kick else 0, 'snares': 2 if kick else 0, 'notes': notes})
    grid = [{'beat': index * 4.0, 'time': index * bar, 'kick': float(letter in 'Ll'), 'snare': 0.0, 'tune': 0.0}
            for index, letter in enumerate(pattern)]
    return {'bars': bars, 'grid': grid, 'duration': len(pattern) * bar}


class AccentCueTests(unittest.TestCase):
    def cues(self, pattern, family=FAMILY, **options):
        accents = song(pattern)
        cues = accent_cues(accents, family, accents['duration'], **options)
        self.assertEqual(check(cues, accents['duration']), [])
        return cues

    def at(self, cues, seconds):
        return next(cue for cue in cues if cue[0] <= seconds < cue[1])

    def test_kick_out_dims_and_its_return_snaps_bright(self):
        cues = self.cues('LLLL--------LLLL', EARLY)
        base = FAMILY.acts[0][1]
        dim, bright = variant(FAMILY, base, 'dim'), variant(FAMILY, base, 'bright')
        self.assertEqual(self.at(cues, 9.0)[2:5], (dim.main, dim.fog, dim.glow))
        back = self.at(cues, 24.0)
        self.assertEqual((back[0], back[2:5], back[5]), (24.0, (bright.main, bright.fog, bright.glow), 0.0))
        self.assertLess(sum(int(dim.glow[i:i + 2], 16) for i in (0, 2, 4)),
                        sum(int(base.glow[i:i + 2], 16) for i in (0, 2, 4)) * .6)

    def test_a_long_drop_out_ramps_back_over_its_last_bars(self):
        cues = self.cues('LLLL--------LLLL', EARLY)
        ramp = self.at(cues, 17.0)
        self.assertEqual((ramp[0], ramp[1], ramp[5]), (16.0, 24.0, 8.0))
        self.assertEqual(ramp[2], FAMILY.acts[0][1].main)

    def test_the_biggest_hit_gets_one_bar_of_the_accent(self):
        cues = self.cues('LLLL--------LLLL')
        self.assertEqual([cue[0] for cue in cues if cue[2] == FAMILY.accent.main], [24.0])     # the biggest jump in level
        named = self.cues('LLLL--------LLLLLLLL', Family(**{**FAMILY.__dict__, 'peak': 32.0}))
        flash = self.at(named, 32.5)
        self.assertEqual((flash[0], flash[1], flash[2], flash[5]), (32.0, 34.0, FAMILY.accent.main, 0.0))

    def test_a_drumless_introduction_keeps_its_look_and_the_hush_before_the_drop_dims(self):
        cues = self.cues('-------qLLLL')
        self.assertEqual(self.at(cues, 5.0)[2], FAMILY.acts[0][1].main)
        self.assertEqual(self.at(cues, 15.0)[2], variant(FAMILY, FAMILY.acts[0][1], 'dim').main)

    def test_pulses_fill_the_budget_and_never_exceed_it(self):
        loud = 'L' * 120
        quiet = Family(**{**FAMILY.__dict__, 'pulses': False})
        self.assertLess(len(self.cues(loud, quiet)), 6)
        cues = self.cues(loud)
        self.assertGreater(len(cues), 12)
        self.assertLessEqual(len(cues), MAX_CUES)
        self.assertTrue(all(cue[1] - cue[0] >= MIN_CUE for cue in cues))
        self.assertLessEqual(len(self.cues(loud, max_cues=12)), 12)

    def test_an_act_keeps_its_own_colours(self):
        cues = self.cues('L' * 40, Family(**{**FAMILY.__dict__, 'pulses': False, 'peak': 0.0}))
        self.assertEqual(self.at(cues, 30.0)[2], FAMILY.acts[0][1].main)
        self.assertEqual(self.at(cues, 60.0)[2], FAMILY.acts[1][1].main)

    def test_enemy_colour_is_never_close_to_main_or_fog(self):
        murky = Family(acts=((0.0, Look('0A0A0A', '101010', '808080')),), accent=Look('F0F0F0', 'FFFFFF', 'FFFFFF'),
                       enemy='000000')
        for cue in self.cues('LLLL----LLLL', murky):
            self.assertTrue(readable(cue[6], Look(cue[2], cue[3], cue[4])), cue)
        self.assertFalse(readable('000000', Look('0A0A0A', '101010', '')))
        self.assertGreater(distance('000000', 'FFFFFF'), 1.7)


class StockLightingTests(unittest.TestCase):
    def test_baked_cues_match_the_families_and_are_fit_to_export(self):
        import json

        from gunkata.lighting import BAKED

        on_file = json.loads(BAKED.read_text())
        for track, family in FAMILIES.items():
            # The three example levels are always baked. A level in gunkata/levels/ may be built from its
            # accent map alone; once it has baked cues they are held to the same rules.
            if track not in ('derezzed', 'genesis', 'emperor') and track not in on_file:
                continue
            cues = baked(track, family)
            self.assertIsNotNone(cues, f'{track}: re-bake gunkata/data/lighting.json (python3 -m gunkata.lighting)')
            self.assertEqual(check(cues, cues[-1][1]), [])
            self.assertGreater(len(cues), len(PALETTE_CUES[track]))
            # One bar of the accent, on the level's biggest hit.
            flashes = [cue for cue in cues if cue[2] == family.accent.main]
            self.assertEqual(len(flashes), 1)
            if family.peak is not None:
                self.assertAlmostEqual(flashes[0][0], family.peak, places=2)
            self.assertEqual(flashes[0][5], 0)

    def test_baked_cues_are_ignored_for_another_recording_or_a_changed_family(self):
        family = FAMILIES['derezzed']
        self.assertIsNone(baked('derezzed', family, duration=90.0))
        self.assertIsNone(baked('derezzed', Family(**{**family.__dict__, 'enemy': '111111'})))
        self.assertNotEqual(fingerprint(family), fingerprint(FAMILIES['genesis']))


class ExportTests(unittest.TestCase):
    def test_a_cue_may_carry_its_own_enemy_colour(self):
        from gunkata.cinematic import Stage
        from gunkata.export import _color_sections

        stage = Stage({'All': '101010'}, {}, (), palette_cues=((2.0, 4.0, 'AAAAAA', 'BBBBBB', 'CCCCCC', 0.0, 'FF0000'),
                                                               (4.0, 6.0, '111111', '222222', '333333', .5)),
                      enemy_color='00FF00')
        draft = {'phases': [{'name': 'All', 'start': 0, 'end': 10}]}
        sections = _color_sections(draft, stage, 10)
        self.assertEqual([(s['secondsStart'], s['enemyColor'], s['transitionTime']) for s in sections],
                         [(0, '00FF00', 0), (2.0, 'FF0000', 0.0), (4.0, '00FF00', .5), (6.0, '00FF00', 0)])
        self.assertEqual([(s['start'], s['end']) for s in sections], [(0, 5), (6, 11), (12, 17), (18, 29)])


class SceneLightingTests(unittest.TestCase):
    def test_the_stock_scene_uses_baked_cues_and_an_accent_map_replaces_them(self):
        from gunkata.scenes import song_scene

        _, stage, text = song_scene('derezzed', 105.047)
        self.assertEqual(stage.palette_cues, baked('derezzed', FAMILIES['derezzed']))
        self.assertIn('colour cues from gunkata/data/lighting.json', text)
        _, other, text = song_scene('derezzed', 105.047, accents=song('LLLL----LLLL' + 'L' * 40))
        self.assertNotEqual(other.palette_cues, stage.palette_cues)
        self.assertIn('colour cues from the accent map', text)
        self.assertEqual(check(other.palette_cues, 105.047), [])

    def test_without_baked_cues_the_hand_written_ones_stand(self):
        from unittest import mock

        from gunkata import lighting
        from gunkata.scenes import song_scene

        with mock.patch.object(lighting, 'BAKED', lighting.BAKED.with_name('missing.json')):
            _, stage, text = song_scene('derezzed', 105.047)
        self.assertEqual(stage.palette_cues, PALETTE_CUES['derezzed'])
        self.assertIn('hand-written colour cues', text)


if __name__ == '__main__':
    unittest.main()
