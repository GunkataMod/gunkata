"""Make a level's cover image (180 x 320 PNG).

    python3 tools/make_cover.py KEY                              # the default cover: title, mark, the level's colours
    python3 tools/make_cover.py KEY --frame "local-scenes/Name.zip" --time 54
    python3 tools/make_cover.py KEY --frame "local-scenes/Name.zip" --time 54 --pan 0.3 --markers
    python3 tools/make_cover.py KEY --image poster.png          # a hand-made poster, any size

Both forms write gunkata/covers/KEY.png, which the next build of KEY uses (`-o FILE` writes elsewhere).
A build with no such file makes the default cover by itself, so the first build never needs this tool.

`--frame` renders the built level at `--time` seconds with the desktop simulator (tools/preview_scene.py)
and crops an upright 9:16 window from the 16:9 frame. `--pan` slides the window: 0 is the left edge,
0.5 the centre (default), 1 the right edge. `--markers` keeps the simulator's red obstacle boxes and
amber enemy figures; without it the frame is the scenery alone, lit and fogged as in the simulator.
The picture is the simulator's, not the game's: colours and fog are approximations.

`--image` registers a poster made elsewhere (a master of any size, best at 9:16, for example 1152 x 2048): it is
cropped to 9:16 about its centre, reduced to 180 x 320 and lightly sharpened. The game shows the whole cover in its
level list; the desktop app's library shows its centre square, so keep the subject there.

Needs Pillow; `--frame` also needs numpy.
"""
import argparse
import importlib.util
from io import BytesIO
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from gunkata.cover import COVERS, SIZE, default_cover, opening_colours  # noqa: E402

FRAME = (960, 540)


def default_for(key, duration=120.0):
    """The default cover of a registered level: its title and the colours of its first phase."""
    from gunkata.scenes import BUILDERS, SONGS

    if key not in SONGS:
        raise ValueError(f'No level named {key}. Registered: {", ".join(SONGS)}.')
    try:
        _, phases, stage = BUILDERS[key](duration)
        colours = opening_colours(stage, phases)
    except Exception as error:      # an example level refuses a length that is not its recording's
        print(f'Using the default colours ({type(error).__name__}: {error}).', file=sys.stderr)
        colours = ()
    return default_cover(SONGS[key][0], *colours)


def frame_cover(level_zip, at, *, pan=.5, markers=False):
    """A cover cropped from a simulator frame of a built level, as PNG bytes."""
    from PIL import Image

    script = Path(__file__).resolve().parent / 'preview_scene.py'
    sys.path.insert(0, str(script.parent))
    try:
        spec = importlib.util.spec_from_file_location('gunkata_preview_scene', script)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        scene = module.Scene(level_zip, encounters=True)
        if not markers:
            # Keep the fog and the sky of the encounter view; leave out the obstacle boxes and enemy figures.
            scene.obstacles = lambda *args, **kwargs: ()
            scene.target_markers = lambda *args, **kwargs: ()
        frame, _ = module.render(scene, at, FRAME, eye_x=0, eye_y=1.65, speed=3.0, fov=94)
    finally:
        if sys.path and sys.path[0] == str(script.parent):
            sys.path.pop(0)
    frame = frame.convert('RGB')
    width = round(FRAME[1] * SIZE[0] / SIZE[1])
    left = round((FRAME[0] - width) * min(1.0, max(0.0, pan)))
    cover = frame.crop((left, 0, left + width, FRAME[1])).resize(SIZE, Image.LANCZOS)
    out = BytesIO()
    cover.save(out, 'PNG', optimize=True)
    return out.getvalue()


def image_cover(path):
    """A cover from a hand-made poster: centre-cropped to 9:16, reduced to SIZE, RGB, as PNG bytes."""
    from PIL import Image, ImageFilter

    with Image.open(path) as source:
        image = source.convert('RGB')
    width, height = image.size
    if width * SIZE[1] > height * SIZE[0]:                      # too wide: trim the sides
        keep = round(height * SIZE[0] / SIZE[1])
        image = image.crop(((width - keep) // 2, 0, (width - keep) // 2 + keep, height))
    else:                                                        # too tall: trim top and bottom
        keep = round(width * SIZE[1] / SIZE[0])
        image = image.crop((0, (height - keep) // 2, width, (height - keep) // 2 + keep))
    cover = image.resize(SIZE, Image.LANCZOS)
    if image.width > 2 * SIZE[0]:
        cover = cover.filter(ImageFilter.UnsharpMask(radius=1.0, percent=60, threshold=1))
    out = BytesIO()
    cover.save(out, 'PNG', optimize=True)
    return out.getvalue()


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('key', help='The level key, as given to --track.')
    parser.add_argument('--frame', type=Path, metavar='ZIP', help='A built level to take a simulator frame from.')
    parser.add_argument('--time', type=float, help='Seconds into the level, with --frame.')
    parser.add_argument('--pan', type=float, default=.5, help='Where the 9:16 window sits across the frame, 0 to 1.')
    parser.add_argument('--markers', action='store_true', help='Keep the obstacle boxes and enemy figures.')
    parser.add_argument('--image', type=Path, metavar='FILE', help='A hand-made poster to register as the cover.')
    parser.add_argument('-o', '--output', type=Path, help='Write here instead of gunkata/covers/KEY.png.')
    parser.add_argument('--overwrite', action='store_true')
    args = parser.parse_args(argv)
    output = args.output or COVERS / f'{args.key}.png'
    if output.exists() and not args.overwrite:
        parser.error(f'{output} exists: add --overwrite.')
    if (args.frame is None) != (args.time is None):
        parser.error('--frame and --time go together.')
    if args.image is not None and args.frame is not None:
        parser.error('Choose --image or --frame, not both.')
    try:
        if args.image is not None:
            data = image_cover(args.image)
        else:
            data = default_for(args.key) if args.frame is None else frame_cover(args.frame, args.time, pan=args.pan,
                                                                                 markers=args.markers)
    except (ValueError, OSError, ImportError) as error:
        parser.exit(1, f'Error: {error}\n')
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_bytes(data)
    print(f'{output} ({SIZE[0]} x {SIZE[1]})')
    return 0


if __name__ == '__main__':
    sys.exit(main())
