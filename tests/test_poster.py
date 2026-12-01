"""Posters: the renderer, the style helpers, fonts, the generic poster and tools/make_poster.py, on a synthetic model.

The nine levels' recipes are not drawn here (half a minute each); `tools/make_poster.py KEY --check` compares one
with its installed cover.
"""
from contextlib import redirect_stdout
import importlib.util
import io
from pathlib import Path
import tempfile
import unittest
import unittest.mock

ROOT = Path(__file__).resolve().parents[1]

try:
    import numpy as np
    import scipy  # noqa: F401
    from PIL import Image
    HAVE = True
except ImportError:          # the poster needs numpy, scipy and Pillow
    HAVE = False


def tower():
    """A synthetic model: a dark block with a lit band, 6 m tall."""
    from gunkata.modelkit import BODY, GLOW, Node
    root = Node('PosterTestTower')
    root.shape(BODY).box((0, 3.0, 0), (2.0, 6.0, 2.0))
    root.shape(GLOW).box((0, 4.5, -1.02), (1.6, .3, .05))
    return root


@unittest.skipUnless(HAVE, 'needs numpy, scipy and Pillow')
class Renderer(unittest.TestCase):
    def test_a_silhouette_is_darker_than_the_gradient_behind_it(self):
        from gunkata.poster import render as pr, style as hs
        size = (144, 256)
        with hs.canvas(*size):
            meshes = pr.node_mesh(tower(), pr.Paints(main='808080', glow='FFE0A0'), at=(0, 0, 12), layer=1)
            cam = pr.Camera((0, 1.5, 0), (0, 3.0, 12), fov=50, size=size)
            out = pr.shade(cam, meshes, ssaa=2)
            self.assertEqual(out['rgb'].shape, (256, 144, 3))
            alpha = pr.layer_alpha(out, 1)
            self.assertGreater(alpha.mean(), .02)
            sky = hs.vgrad([(0, '203060'), (1, 'A0C0FF')])
            rgb = hs.paint(out, cam, sky, {1: dict(stops=[(0, '020204'), (1, '101018')])})
            inside, outside = alpha > .99, alpha < .01
            self.assertLess(hs.lum(rgb)[inside].mean(), hs.lum(rgb)[outside].mean() - .2)
            self.assertGreater(out['emissive'].max(), .5)          # the lit band is a glow part

    def test_halftone_follows_intensity(self):
        from gunkata.poster import style as hs
        dots = hs.halftone(np.tile(np.linspace(0, 1, 200)[None, :], (60, 1)), cell=10)
        self.assertLess(dots[:, :40].mean(), dots[:, -40:].mean())


@unittest.skipUnless(HAVE, 'needs numpy, scipy and Pillow')
class Fonts(unittest.TestCase):
    def test_a_missing_font_falls_back_and_is_reported(self):
        from gunkata.poster import fonts
        fonts.NOTES.clear()
        face = fonts.face('NoSuchFace-Gunkata-Test.ttf')
        self.assertIsNone(face.path)
        self.assertTrue(any('NoSuchFace-Gunkata-Test.ttf' in note for note in fonts.NOTES))
        self.assertGreater(face.truetype(40).getbbox('TITLE')[2], 20)

    def test_every_role_resolves_to_something_drawable(self):
        from gunkata.poster import fonts, style as hs
        with hs.canvas(400, 200):
            for role in fonts.ROLES:
                mask = hs.title_mask('AB', role, 60, (200, 100))
                self.assertGreater(mask.sum(), 0, role)


@unittest.skipUnless(HAVE, 'needs numpy, scipy and Pillow')
class GenericPoster(unittest.TestCase):
    def test_the_generic_poster_has_a_picture_a_title_and_credits(self):
        from gunkata.poster import generic
        rgb = generic.poster('derezzed', hero='tests.test_poster:tower', size=(144, 256), lettering_style='metal')
        self.assertEqual(rgb.shape, (256, 144, 3))
        self.assertTrue(np.isfinite(rgb).all() and rgb.min() >= 0 and rgb.max() <= 1)
        lum = rgb.mean(2)
        title = lum[int(256 * .66):int(256 * .85)]
        credits = lum[int(256 * .88):int(256 * .97)]
        self.assertGreater(title.max() - np.median(title), .3)
        self.assertGreater(credits.max() - np.median(credits), .1)

    def test_layers_parse_with_and_without_placement(self):
        from gunkata.poster.generic import LETTERING, parse_layer, split_title
        self.assertEqual(parse_layer('m:f'), ('m:f', None))
        self.assertEqual(parse_layer('m:f@1,2,3,45,2'), ('m:f', (1.0, 2.0, 3.0, 45.0, 2.0)))
        self.assertEqual(split_title('Derezzed - Grid Pursuit'), ('GRID', 'PURSUIT'))
        self.assertEqual(set(LETTERING), {'chrome', 'metal', 'outline', 'neon', 'tall', 'glitch'})

    def test_the_tool_writes_a_master_and_a_cover(self):
        spec = importlib.util.spec_from_file_location('make_poster_under_test', ROOT / 'tools' / 'make_poster.py')
        tool = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(tool)
        with tempfile.TemporaryDirectory() as folder:
            master, cover = Path(folder) / 'm.png', Path(folder) / 'c.png'
            with redirect_stdout(io.StringIO()):
                tool.main(['derezzed', '--hero', 'tests.test_poster:tower', '--size', 'small', '--lettering', 'neon',
                           '--master', str(master), '--cover', '-o', str(cover)])
            self.assertEqual(Image.open(master).size, (576, 1024))
            self.assertEqual(Image.open(cover).size, (180, 320))
            with self.assertRaises(SystemExit), redirect_stdout(io.StringIO()), \
                    unittest.mock.patch('sys.stderr', io.StringIO()):          # no overwrite without --overwrite
                tool.main(['derezzed', '--hero', 'tests.test_poster:tower', '--size', 'small',
                           '--master', str(master)])


class Registry(unittest.TestCase):
    def test_the_nine_levels_have_recipes(self):
        from gunkata import poster
        self.assertEqual(set(poster.recipes()), {'derezzed', 'genesis', 'emperor', 'halo', 'fates', 'saga', 'matrix',
                                                 'pirates', 'rapture'})


if __name__ == '__main__':
    unittest.main()
