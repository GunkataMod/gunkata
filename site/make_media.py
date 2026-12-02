"""Make the site's pictures and clips from the poster masters and the headset recording, sized for the web.

    python3 site/make_media.py                   # posters, stills, the trailer's poster frame
    python3 site/make_media.py --clips           # and the nine silent level clips (needs ffmpeg)

Sources (not in the repository; nothing here carries sound):
- posters: the 1152 x 2048 masters, ~/.gunkata/tmp/posters/KEY/master.png (tools/make_poster.py writes the same
  masters to local-scenes/posters/KEY.png; give --posters local-scenes/posters to use those);
- stills: frames from the headset playthrough of 1 December 2026, ~/.gunkata/video/frames/;
- clips: the same playthrough (~/.gunkata/video/playthrough-*.mp4), cut without audio;
- the trailer's poster frame: ~/.gunkata/video/trailer-v3-poster.jpg (the trailer v3's own).
Writes site/assets/posters/KEY-{288,576}.webp, site/assets/stills/NAME-{480,960}.webp, site/assets/clips/KEY.{mp4,webp}
and site/assets/trailer-poster.jpg.
"""
import argparse
import subprocess
import tempfile
from pathlib import Path

from PIL import Image

HOME = Path.home()
OUT = Path(__file__).resolve().parent / 'assets'
FRAMES = HOME / '.gunkata/video/frames'
VIDEO = HOME / '.gunkata/video'
KEYS = 'fates saga matrix pirates rapture derezzed genesis emperor halo'.split()

STILLS = {
    'fates': 'fates/lava_rec29-10_s159.jpg', 'saga': 'saga/walker_rec1-12_s92.jpg',
    'matrix': 'matrix/ending_booth_rec13-46_s242.jpg', 'pirates': 'pirates/kraken_maw_s139_rec4-43.0.jpg',
    'rapture': 'rapture/diver_shot_rec8-04.75_s81.4.jpg', 'derezzed': 'derezzed/grid_rec14-40_s33.jpg',
    'genesis': 'genesis/lobby_rec21-40_s5.5.jpg', 'emperor': 'emperor/trench_rec19-40_s152.jpg',
    'halo': 'halo/orange_sky_rec6-56_s159.jpg',
    'fates-2': 'fates/droideka_roll_red_wheel_rec27-24_s53.jpg', 'saga-2': 'saga/forest_rec1-28_s108.jpg',
    'matrix-2': 'matrix/freeway_rec12-32_s168.jpg', 'pirates-2': 'pirates/port_s7.jpg',
    'rapture-2': 'rapture/revolver_rec7-07.jpg', 'genesis-2': 'genesis/garage_rec24-50_s196.jpg',
    'emperor-2': 'emperor/plaza_rec16-50_s2.jpg', 'halo-2': 'halo/hangar_blue_rec5-52_s95.jpg',
    'gun-blaster': 'saga/bunker_tan_rec2-24_s164.jpg', 'gun-flintlock': 'pirates/flintlock_rec3-39.5.jpg',
    'gun-revolver': 'rapture/revolver_rec10-20.0.jpg', 'gun-sword': 'guns/lasersword-blade-fates_3106.jpg',
    'gun-boltgun': 'guns/boltgun-basilica_1651.jpg', 'gun-magnum': 'guns/magnum-ringassault_0453-slide-recoil.jpg',
}

# key: (recording, start in seconds); each clip is 4.5 s. R1 and R2 as in ~/.gunkata/video/TRAILER.md.
R1, R2 = 'playthrough-20261201-1313.mp4', 'playthrough-20261201-1358-pirates-bioshock.mp4'
CLIPS = {'fates': (R1, 1907.46), 'saga': (R1, 70.02), 'matrix': (R1, 607.33), 'pirates': (R2, 171.25),
         'rapture': (R2, 482.94), 'derezzed': (R1, 883.07), 'genesis': (R1, 1508.11), 'emperor': (R1, 1179.27),
         'halo': (R1, 289.93)}


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--posters', type=Path, help='a folder of KEY.png masters instead of ~/.gunkata/tmp/posters')
    parser.add_argument('--clips', action='store_true', help='also cut the silent clips')
    args = parser.parse_args()
    for sub in ('posters', 'stills', 'clips'):
        (OUT / sub).mkdir(parents=True, exist_ok=True)
    for key in KEYS:
        master = args.posters / f'{key}.png' if args.posters else HOME / '.gunkata/tmp/posters' / key / 'master.png'
        image = Image.open(master).convert('RGB')
        for width in (576, 288):
            image.resize((width, width * 16 // 9), Image.LANCZOS).save(OUT / 'posters' / f'{key}-{width}.webp', quality=80, method=6)
    for name, source in STILLS.items():
        image = Image.open(FRAMES / source).convert('RGB')
        for width in (960, 480):
            image.resize((width, width * 9 // 16), Image.LANCZOS).save(OUT / 'stills' / f'{name}-{width}.webp', quality=74, method=6)
    Image.open(VIDEO / 'trailer-v3-poster.jpg').convert('RGB').resize((1280, 720), Image.LANCZOS).save(
        OUT / 'trailer-poster.jpg', quality=78, optimize=True, progressive=True)
    if args.clips:
        for key, (recording, start) in CLIPS.items():
            clip = OUT / 'clips' / f'{key}.mp4'
            subprocess.run(['ffmpeg', '-v', 'error', '-y', '-ss', str(start), '-i', str(VIDEO / recording), '-t', '4.5', '-an',
                            '-vf', 'scale=960:-2,fps=30', '-c:v', 'libx264', '-profile:v', 'high', '-pix_fmt', 'yuv420p',
                            '-crf', '29', '-preset', 'slow', '-movflags', '+faststart', str(clip)], check=True)
            with tempfile.TemporaryDirectory() as tmp:
                frame = Path(tmp) / 'first.png'
                subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', str(clip), '-frames:v', '1', str(frame)], check=True)
                Image.open(frame).convert('RGB').save(OUT / 'clips' / f'{key}.webp', quality=70, method=6)
    print(f'wrote {OUT}')


if __name__ == '__main__':
    main()
