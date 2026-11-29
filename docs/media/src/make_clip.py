"""A short moving piece: the simulator flying through one set piece in each example level.

    python3 docs/media/src/make_clip.py            # needs the example levels in local-scenes/, and ffmpeg

Writes flythrough.mp4, flythrough.gif and flythrough-poster.jpg. Neither page shows them any more: the moving
pictures there are headset captures (make_captures.py). Kept for checking a set piece at a desk; do not commit the output.
Give a folder as the first argument to keep the frames there and reuse them on the next run.
"""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

import gk

sys.path.insert(0, os.path.join(gk.REPO, 'tools'))
sys.path.insert(0, gk.REPO)

# (slug, level, name, from, to, field of view, how far the eye stands off the centre line)
PARTS = [('grid', 'Derezzed - Grid Pursuit', 'GRID PURSUIT', 52.8, 56.4, 88, 1.2),
         ('hotel', 'Genesis - Hotel After Hours', 'HOTEL AFTER HOURS', 185.3, 188.5, 94, 0.0),
         ('basilica', 'For The Emperor - Scrap Basilica', 'SCRAP BASILICA', 220.6, 224.6, 108, 0.0)]
POSTER = ('grid', '0005.png')      # the light cycle, its wall, three programs and the ship coming in
FPS = 24


def frames(folder):
    import preview_scene as ps
    for slug, file, _, start, stop, fov, eye_x in PARTS:
        target = os.path.join(folder, slug)
        if os.path.isdir(target) and os.listdir(target):
            continue
        os.makedirs(target, exist_ok=True)
        scene = ps.Scene(Path(gk.REPO, 'local-scenes', file + '.zip'), encounters=True, difficulty=None, enemy_models=True)
        for index, at in enumerate(np.arange(start, stop, 1 / FPS)):
            frame, _ = ps.render(scene, float(at), (1920, 1080), eye_x=eye_x, eye_y=1.65, speed=3.0, fov=fov)
            frame.resize((1280, 720), Image.LANCZOS).save(os.path.join(target, '%04d.png' % index))


def main():
    folder = sys.argv[1] if len(sys.argv) > 1 else tempfile.mkdtemp()
    frames(folder)
    joined = os.path.join(folder, 'joined')
    os.makedirs(joined, exist_ok=True)
    count = 0
    for slug, _, name, *_ in PARTS:
        label = gk.text_image(name, 22, gk.BONE)
        for file in sorted(os.listdir(os.path.join(folder, slug))):
            frame = Image.open(os.path.join(folder, slug, file)).convert('RGB')
            shade = Image.new('L', (1, 720), 0)
            for y in range(720):
                shade.putpixel((0, y), int(190 * max(0.0, (y - 590) / 130.0) ** 1.6))
            frame.paste(Image.new('RGB', frame.size, gk.rgb(gk.INK)), (0, 0), shade.resize(frame.size))
            gk.diamond(ImageDraw.Draw(frame), 44, 720 - 36 - 11, 9)
            frame.paste(label, (66, 720 - 36 - 22), label)
            frame.save(os.path.join(joined, '%04d.png' % count))
            if (slug, file) == POSTER:
                frame.save(os.path.join(gk.MEDIA, 'flythrough-poster.jpg'), quality=86, optimize=True)
            count += 1
    source = ['-framerate', str(FPS), '-i', os.path.join(joined, '%04d.png')]
    quiet = ['ffmpeg', '-nostdin', '-loglevel', 'error', '-y']
    subprocess.run(quiet + source + ['-c:v', 'libx264', '-crf', '21', '-preset', 'slow', '-pix_fmt', 'yuv420p', '-movflags', '+faststart',
                                     os.path.join(gk.MEDIA, 'flythrough.mp4')], check=True)
    palette = 'fps=10,scale=560:-1:flags=lanczos,split[a][b];[a]palettegen=max_colors=80:stats_mode=diff[p];[b][p]paletteuse=dither=none:diff_mode=rectangle'
    subprocess.run(quiet + source + ['-filter_complex', palette, os.path.join(gk.MEDIA, 'flythrough.gif')], check=True)


if __name__ == '__main__':
    main()
