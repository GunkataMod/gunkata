"""Stills, loops and the montage cut from recordings made in the headset.

    python3 docs/media/src/make_captures.py GRID.mov HOTEL.mov BASILICA.mov            # needs ffmpeg

The recordings are the owner's own screen captures of the three example levels and are not in the repository.
Each one's soundtrack is the level's song, so nothing written here has an audio track.
Stills are single frames, scaled down and lightly sharpened; nothing is added to or removed from them
(the three-worlds strip puts each level's name under its panel). The times below are seconds into each recording.
"""
import os
import subprocess
import sys
import tempfile

from PIL import Image, ImageDraw, ImageFilter

import gk

# The first still of each level is its lead picture.
STILLS = {
    'grid': [64.200, 81.600, 106.200, 73.100, 83.667, 96.700],
    'hotel': [16.933, 48.800, 44.767, 163.600, 78.267, 168.767],
    'basilica': [2.533, 8.967, 10.433, 4.767, 6.850],
}
NAMES = {'grid': 'GRID PURSUIT', 'hotel': 'HOTEL AFTER HOURS', 'basilica': 'SCRAP BASILICA'}
STRIP = {'grid': 0.50, 'hotel': 0.40, 'basilica': 0.61}       # where each strip panel looks, across the lead still
LOOPS = {'grid': (61.75, 68.20), 'hotel': (43.25, 49.20), 'basilica': (1.95, 9.15)}
# The montage: hard cuts, each shot starting on a sharp frame, the Warhound last.
MONTAGE = [('hotel', 2.20, 5.00), ('grid', 62.50, 65.30), ('hotel', 47.40, 49.20), ('grid', 105.25, 107.70),
           ('hotel', 16.70, 18.20), ('basilica', 2.15, 7.00)]
POSTER = ('basilica', 2.533)
QUIET = ['ffmpeg', '-nostdin', '-loglevel', 'error', '-y']


def frame(source, at):
    with tempfile.TemporaryDirectory() as folder:
        out = os.path.join(folder, 'f.png')
        subprocess.run(QUIET + ['-ss', '%.3f' % at, '-i', source, '-frames:v', '1', out], check=True)
        return Image.open(out).convert('RGB')


def still(image, size):
    return image.resize(size, Image.LANCZOS).filter(ImageFilter.UnsharpMask(radius=1.2, percent=45, threshold=2))


def strip(leads, width=2400, height=720, gap=12):
    """Three panels cut on the brand's lean (1 in 10), each with its level's name."""
    page = Image.new('RGB', (width, height), gk.rgb(gk.INK))
    lean = height * 0.10
    panel = (width - 2 * gap + 2 * lean) / 3
    over = 2
    for index, (slug, image) in enumerate(leads):
        left = index * (panel + gap - lean)
        scaled = image.resize((int(image.width * height / image.height), height), Image.LANCZOS)
        focus = STRIP[slug] * scaled.width
        x0 = int(min(max(focus - panel / 2, 0), scaled.width - panel))
        tile = scaled.crop((x0, 0, x0 + int(panel) + 1, height))
        shade = Image.new('L', (1, height), 0)
        for y in range(height):
            shade.putpixel((0, y), int(200 * max(0.0, (y - (height - 150)) / 150.0) ** 1.5))
        tile.paste(Image.new('RGB', tile.size, gk.rgb(gk.INK)), (0, 0), shade.resize(tile.size))
        mask = Image.new('L', (tile.width * over, height * over), 0)
        a = 0 if index == 0 else lean
        b = 0 if index == 2 else lean
        ImageDraw.Draw(mask).polygon([(a * over, 0), (tile.width * over, 0), ((tile.width - b) * over, height * over), (0, height * over)], fill=255)
        page.paste(tile, (int(left), 0), mask.resize(tile.size, Image.LANCZOS))
        label = gk.text_image(NAMES[slug], 24, gk.BONE)
        lx = int(left + 40 + (0 if index == 0 else lean * 0.2))
        gk.diamond(ImageDraw.Draw(page), lx + 9, height - 40 - 12, 10)
        page.paste(label, (lx + 32, height - 40 - 24), label)
    return page


def cut(source, start, stop, out, width, rate):
    """A silent H.264 clip, two passes at a fixed rate so the size is known."""
    with tempfile.TemporaryDirectory() as folder:
        log = os.path.join(folder, 'pass')
        base = QUIET + ['-ss', '%.3f' % start, '-i', source, '-t', '%.3f' % (stop - start), '-an',
                        '-vf', 'scale=%d:-2:flags=lanczos' % width, '-r', '30', '-c:v', 'libx264', '-preset', 'veryslow',
                        '-b:v', rate, '-pix_fmt', 'yuv420p', '-passlogfile', log]
        subprocess.run(base + ['-pass', '1', '-f', 'null', os.devnull], check=True)
        subprocess.run(base + ['-pass', '2', '-movflags', '+faststart', out], check=True)


def montage(sources, out_mp4, out_gif):
    with tempfile.TemporaryDirectory() as folder:
        inputs, labels = [], []
        for index, (slug, start, stop) in enumerate(MONTAGE):
            inputs += ['-ss', '%.3f' % start, '-t', '%.3f' % (stop - start), '-i', sources[slug]]
            labels.append('[%d:v]fps=30,scale=1280:720:flags=lanczos,setsar=1,setpts=PTS-STARTPTS[v%d]' % (index, index))
        joined = ';'.join(labels) + ';' + ''.join('[v%d]' % i for i in range(len(MONTAGE))) + 'concat=n=%d:v=1:a=0[out]' % len(MONTAGE)
        master = os.path.join(folder, 'master.mp4')
        subprocess.run(QUIET + inputs + ['-filter_complex', joined, '-map', '[out]', '-an', '-c:v', 'libx264', '-crf', '12',
                                         '-preset', 'fast', '-pix_fmt', 'yuv420p', master], check=True)
        log = os.path.join(folder, 'pass')
        base = QUIET + ['-i', master, '-an', '-c:v', 'libx264', '-preset', 'veryslow', '-b:v', '1700k', '-pix_fmt', 'yuv420p', '-passlogfile', log]
        subprocess.run(base + ['-pass', '1', '-f', 'null', os.devnull], check=True)
        subprocess.run(base + ['-pass', '2', '-movflags', '+faststart', out_mp4], check=True)
        palette = ('fps=10,scale=460:-1:flags=lanczos,split[a][b];[a]palettegen=max_colors=52:stats_mode=diff[p];'
                   '[b][p]paletteuse=dither=none:diff_mode=rectangle')
        subprocess.run(QUIET + ['-i', master, '-filter_complex', palette, out_gif], check=True)


def main():
    sources = dict(zip(('grid', 'hotel', 'basilica'), sys.argv[1:4]))
    only = sys.argv[4:] or ['stills', 'loops', 'montage']
    media = gk.MEDIA
    site = os.path.join(gk.REPO, 'site', 'assets')        # the videos are only on the website, so they are written there
    if 'stills' in only:
        leads = []
        for slug, times in STILLS.items():
            for number, at in enumerate(times, 1):
                raw = frame(sources[slug], at)
                if number == 1:
                    leads.append((slug, raw))
                still(raw, (1600, 900) if number == 1 else (1280, 720)).save(
                    os.path.join(media, 'capture-%s-%d.jpg' % (slug, number)), quality=84, optimize=True, progressive=True)
        strip(leads).save(os.path.join(media, 'three-worlds.jpg'), quality=86, optimize=True, progressive=True)
        still(frame(sources[POSTER[0]], POSTER[1]), (1280, 720)).save(os.path.join(media, 'gameplay-poster.jpg'), quality=84, optimize=True)
    if 'loops' in only:
        for slug, (start, stop) in LOOPS.items():
            cut(sources[slug], start, stop, os.path.join(site, 'loop-%s.mp4' % slug), 960, '1250k')
    if 'montage' in only:
        montage(sources, os.path.join(site, 'gameplay.mp4'), os.path.join(media, 'gameplay.gif'))


if __name__ == '__main__':
    main()
