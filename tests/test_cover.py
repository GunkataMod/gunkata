"""Covers: the files in gunkata/covers are the game's size, and tools/make_cover.py --image registers a poster."""
from io import BytesIO
from pathlib import Path
import importlib.util
import tempfile
import unittest

from gunkata.cover import COVERS, SIZE

ROOT = Path(__file__).resolve().parents[1]

try:
    from PIL import Image
except ImportError:                     # Pillow is in requirements.txt; without it these checks are skipped
    Image = None


def make_cover_module():
    spec = importlib.util.spec_from_file_location('gunkata_make_cover', ROOT / 'tools' / 'make_cover.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@unittest.skipIf(Image is None, 'needs Pillow')
class CoverTest(unittest.TestCase):
    def test_every_cover_file_is_an_rgb_png_of_the_games_size(self):
        for path in sorted(COVERS.glob('*.png')):
            with self.subTest(cover=path.name), Image.open(path) as image:
                self.assertEqual(image.format, 'PNG')
                self.assertEqual(image.size, SIZE)
                self.assertEqual(image.mode, 'RGB')

    def test_a_poster_of_any_shape_becomes_a_centred_cover(self):
        tool = make_cover_module()
        with tempfile.TemporaryDirectory() as folder:
            # A wide poster: red left third, green middle, blue right third. The crop keeps the middle.
            wide = Image.new('RGB', (900, 400), (0, 200, 0))
            wide.paste((200, 0, 0), (0, 0, 300, 400))
            wide.paste((0, 0, 200), (600, 0, 900, 400))
            source = Path(folder) / 'wide.png'
            wide.save(source)
            data = tool.image_cover(source)
            with Image.open(BytesIO(data)) as cover:
                self.assertEqual((cover.format, cover.size, cover.mode), ('PNG', SIZE, 'RGB'))
                r, g, b = cover.getpixel((SIZE[0] // 2, SIZE[1] // 2))
                self.assertGreater(g, 150)
                self.assertLess(r + b, 60)
            # A tall master with an alpha channel is flattened and reduced.
            tall = Image.new('RGBA', (1152, 2048), (10, 20, 30, 255))
            source = Path(folder) / 'tall.png'
            tall.save(source)
            output = Path(folder) / 'out.png'
            self.assertEqual(tool.main(['anykey', '--image', str(source), '-o', str(output)]), 0)
            with Image.open(output) as cover:
                self.assertEqual((cover.size, cover.mode), (SIZE, 'RGB'))

    def test_image_and_frame_are_not_given_together(self):
        tool = make_cover_module()
        with self.assertRaises(SystemExit):
            tool.main(['anykey', '--image', 'a.png', '--frame', 'b.zip', '--time', '3', '-o', '/nonexistent/x.png'])


if __name__ == '__main__':
    unittest.main()
