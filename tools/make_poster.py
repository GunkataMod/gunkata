"""Make a level's poster: a picture from the level's own models, lettered like a film poster, and its cover.

    python3 tools/make_poster.py KEY                                   # the recipe of KEY, or the generic poster
    python3 tools/make_poster.py KEY --cover                           # and write gunkata/covers/KEY.png from it
    python3 tools/make_poster.py KEY --check                           # how far the cover is from the installed one
    python3 tools/make_poster.py KEY --hero gunkata.levels.KEY:hero --layer gunkata.levels.KEY:tower@-12,0,40,30,1.5 \\
        --lettering metal --enemies                                    # a generic poster, chosen by hand
    python3 tools/make_poster.py KEY --scene "local-scenes/Name.zip"   # a recipe that takes props from a built level

The master is written to local-scenes/posters/KEY.png (`--master FILE` elsewhere): 1152 x 2048, 9:16. `--cover`
reduces it to the game's 180 x 320 cover exactly as `tools/make_cover.py KEY --image MASTER` does, and writes
gunkata/covers/KEY.png (`-o FILE` elsewhere), which the next build of the level uses. Neither file is overwritten
without `--overwrite`.

Which poster: a level with a recipe (gunkata/poster/recipes/KEY.py) gets it. Any other level, or any level given
`--hero`, gets the generic poster (gunkata/poster/generic.py): the hero model near, `--layer` models behind it
(MODULE:FUNCTION, each optionally @x,y,z[,yaw[,scale]] in metres from the camera, which looks down +z),
`--enemies` adds the level's own pack enemies in a rank, colours from the level's lighting family, the title's
world name huge in `--lettering` (chrome, metal, outline, neon, tall, glitch), the artist above it, and the
credits block ("A CUSTOM LEVEL FOR PISTOL WHIP ... NO MUSIC INCLUDED") with the Gunkata mark at the foot. The
title and artist come from the registered level unless `--title` and `--artist` say otherwise. `--size small`
draws the generic poster at half size, for a quick look (a recipe always draws at full size).

Recipes that take props from a built level (derezzed, genesis, emperor) look for local-scenes/<title>.zip, or
`--scene`; without it they leave those props out and say so.

Fonts are looked for on this computer (gunkata/poster/fonts.py lists the free fonts each lettering asks for and
where it looks); a missing font is replaced and reported, and the poster then differs from the one installed.

`--check` makes the cover in memory and prints the mean absolute difference per channel (0 to 255) against
gunkata/covers/KEY.png; it writes nothing unless --master or --cover is also given.

Needs numpy, scipy and Pillow. A full-size poster takes about half a minute.
"""
import argparse
from io import BytesIO
import importlib.util
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from gunkata import poster  # noqa: E402
from gunkata.cover import COVERS  # noqa: E402


def _make_cover():
    spec = importlib.util.spec_from_file_location('gunkata_make_cover', Path(__file__).with_name('make_cover.py'))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def cover_bytes(master_path):
    """The 180 x 320 cover of a master PNG, as tools/make_cover.py --image makes it."""
    return _make_cover().image_cover(master_path)


def difference(cover_png, installed):
    """Mean absolute difference per channel, 0 to 255, between two cover images."""
    import numpy as np
    from PIL import Image
    a = np.asarray(Image.open(BytesIO(cover_png)).convert('RGB'), float)
    b = np.asarray(Image.open(installed).convert('RGB'), float)
    if a.shape != b.shape:
        return float('inf')
    return float(abs(a - b).mean())


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('key', help='The level key, as given to --track.')
    parser.add_argument('--master', type=Path, help='Where to write the master (default local-scenes/posters/KEY.png).')
    parser.add_argument('--cover', action='store_true', help='Also write the 180 x 320 cover (gunkata/covers/KEY.png).')
    parser.add_argument('-o', '--output', type=Path, help='With --cover: write the cover here instead.')
    parser.add_argument('--overwrite', action='store_true')
    parser.add_argument('--check', action='store_true', help='Compare the cover with the installed one.')
    parser.add_argument('--scene', type=Path, metavar='ZIP', help='A built level for recipes that take props from it.')
    parser.add_argument('--hero', metavar='MODULE:FUNCTION', help='Generic poster: the model in front.')
    parser.add_argument('--layer', action='append', default=[], metavar='MODULE:FUNCTION[@x,y,z,yaw,scale]',
                        help='Generic poster: a model behind the hero (repeatable).')
    parser.add_argument('--enemies', action='store_true', help="Generic poster: the level's own enemies in a rank.")
    parser.add_argument('--title', help='Generic poster: the title ("Song - World": the world name is lettered).')
    parser.add_argument('--artist', help='Generic poster: the artist.')
    parser.add_argument('--lettering', default='chrome', help='Generic poster: chrome, metal, outline, neon, tall, glitch.')
    parser.add_argument('--size', choices=('full', 'small'), default='full', help='Generic poster: small is half size.')
    parser.add_argument('--generic', action='store_true', help='Make the generic poster even if a recipe exists.')
    args = parser.parse_args(argv)

    generic = None
    if args.hero or args.layer or args.generic or args.key not in poster.recipes():
        from gunkata.poster.generic import SMALL
        generic = dict(hero=args.hero, layers=args.layer, title=args.title, artist=args.artist,
                       lettering_style=args.lettering, enemies=args.enemies,
                       size=SMALL if args.size == 'small' else None)
    master = args.master or poster.SCENES / 'posters' / f'{args.key}.png'
    cover = args.output or COVERS / f'{args.key}.png'
    write_master = not args.check or args.master is not None or args.cover
    for path, wanted in ((master, write_master), (cover, args.cover)):
        if wanted and path.exists() and not args.overwrite:
            parser.error(f'{path} exists: add --overwrite.')
    try:
        rgb, notes = poster.make(args.key, scene=args.scene, generic_options=generic)
    except (ValueError, ImportError, OSError) as error:
        parser.exit(1, f'Error: {error}\n')
    for note in notes:
        print(note)
    print(f'{"recipe" if generic is None else "generic poster"}: {args.key}')
    if write_master:
        poster.to_png(rgb, master)
        print(f'{master} ({rgb.shape[1]} x {rgb.shape[0]})')
        source = master
    else:
        source = BytesIO()
        poster.render.to_image(rgb).save(source, 'PNG')
        source.seek(0)
    data = cover_bytes(source)
    if args.cover:
        cover.parent.mkdir(parents=True, exist_ok=True)
        cover.write_bytes(data)
        print(f'{cover} (180 x 320)')
    if args.check:
        installed = COVERS / f'{args.key}.png'
        if not installed.exists():
            print(f'check: no installed cover at {installed}')
        else:
            print(f'check: mean difference from {installed.name}: {difference(data, installed):.2f} of 255')
    return 0


if __name__ == '__main__':
    sys.exit(main())
