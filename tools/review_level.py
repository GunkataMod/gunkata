"""Make whole-level contact sheets, a phone video and a one-hand desk report."""
import argparse
import contextlib
import io
from concurrent.futures import ThreadPoolExecutor
import json
import math
from pathlib import Path
import shlex
import subprocess
import sys
import tempfile
import zipfile

try:
    from . import one_hand, preview_scene
except ImportError:
    import one_hand
    import preview_scene

ROOT = Path(__file__).resolve().parents[1]
PREVIEW = ROOT / 'tools' / 'preview_scene.py'


def command_text(command):
    """Quote a command so it can be run again in a shell."""
    return ' '.join(shlex.quote(str(part)) for part in command)


def checked(command):
    """Run a command and stop if it fails."""
    subprocess.run([str(part) for part in command], check=True, stdout=subprocess.DEVNULL)


def bar_beat(at, sections, rate):
    """Calculate the bar and beat using the chart's tempo sections."""
    beats = 0.0
    for index, section in enumerate(sections):
        start = int(section['startSample']) / rate
        end = int(sections[index + 1]['startSample']) / rate if index + 1 < len(sections) else at
        if at < start:
            break
        beats += max(0, min(at, end) - start) * rate / float(section['samplesPerBeat'])
        if at < end:
            break
    measure = int(sections[0].get('beatsPerMeasure', 4))
    whole = math.floor(beats + 1e-8)
    return f'{whole // measure + 1}.{whole % measure + 1}'


def chart_grid(package, scene):
    """Read the tempo grid and soundtrack sample rate."""
    with zipfile.ZipFile(package) as archive:
        name = preview_scene.chart_name(scene.level, None)
        sections = preview_scene.record(archive, name + '.pw_event')['tempoSections']
        header = archive.read(scene.level['songLocation'])[:64]
    pos = header.find(b'\x01vorbis') + 12
    return sections, int.from_bytes(header[pos:pos + 4], 'little')


def output_allowed(output):
    """Keep song-bearing output outside the repository except local-scenes."""
    path = output.resolve()
    return not path.is_relative_to(ROOT) or path.is_relative_to(ROOT / 'local-scenes')


def make_sheets(scene, output, start, stop, every, sections, rate, overwrite):
    """Render labelled sheets through the simulator's contact-sheet function."""
    count = math.ceil((stop - start) / every)
    times = [start + index * every for index in range(count)]
    for index in range(0, len(times), 12):
        views = [(at, 0, f'BAR.BEAT {bar_beat(at, sections, rate)}', False) for at in times[index:index + 12]]
        preview_scene.contact_sheet(scene, views, output / f'sheet_{index // 12 + 1:02d}.png',
                                    94, 3.0, 1.65, None, overwrite)


def make_video(args, scene, start, stop, commands):
    """Render parallel clips, then join them with the soundtrack."""
    frames = math.ceil((stop - start) * args.fps - 1e-9)
    parts = min(args.parts, frames)
    with tempfile.TemporaryDirectory(prefix='gunkata-review-') as temp:
        folder = Path(temp)
        jobs = []
        clips = []
        for index in range(parts):
            first = frames * index // parts
            last = frames * (index + 1) // parts
            a = start + first / args.fps
            b = min(stop, start + last / args.fps)
            clip = folder / f'part_{index:03d}.mp4'
            sheet = folder / f'part_{index:03d}.png'
            cmd = [sys.executable, PREVIEW, args.package.resolve(), sheet, '--review', '--times', str(a),
                   '--hit-gap', str(args.hit_gap), '--clip', clip, '--clip-range', str(a), str(b),
                   '--fps', str(args.fps)]
            if args.honest_shots:
                cmd += ['--honest-shots', args.honest_shots.resolve()]
            if args.as_headset:
                cmd.append('--as-headset')
            jobs.append(cmd)
            clips.append(clip)
            commands.append(command_text(cmd))
        with ThreadPoolExecutor(max_workers=parts) as pool:
            list(pool.map(checked, jobs))
        concat = folder / 'concat.txt'
        concat.write_text(''.join("file '" + str(clip).replace("'", "'\\''") + "'\n" for clip in clips))
        audio = folder / 'song.ogg'
        with zipfile.ZipFile(args.package) as archive:
            audio.write_bytes(archive.read(scene.level['songLocation']))
        cmd = ['ffmpeg', '-nostdin', '-loglevel', 'error', '-y', '-f', 'concat', '-safe', '0', '-i', concat,
               '-ss', str(start), '-i', audio, '-t', str(stop - start), '-map', '0:v:0', '-map', '1:a:0',
               '-c:v', 'libx264', '-crf', '30', '-preset', 'medium', '-pix_fmt', 'yuv420p',
               '-c:a', 'aac', '-b:a', '96k', '-movflags', '+faststart', args.output / 'desk video.mp4']
        commands.append(command_text(cmd))
        checked(cmd)
    size = (args.output / 'desk video.mp4').stat().st_size / 1_000_000
    print(f'Desk video: {size:.1f} MB' + (' (over 30 MB)' if size > 30 else ''))


def main():
    """Create the review files for a built level."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('package', type=Path)
    parser.add_argument('-o', '--output', type=Path, required=True)
    parser.add_argument('--honest-shots', type=Path)
    parser.add_argument('--hit-gap', type=float, default=.18,
                        help='Measured: a burst about 0.18 s apart, the first pull on the beat.')
    parser.add_argument('--parts', type=int, default=8)
    parser.add_argument('--fps', type=int, default=15)
    parser.add_argument('--range', type=float, nargs=2, dest='span', metavar=('START', 'STOP'))
    parser.add_argument('--sheet-every', type=float, default=2.0)
    parser.add_argument('--no-video', action='store_true')
    parser.add_argument('--as-headset', action='store_true', help='draw no red collider boxes on the kit\'s hidden obstacle set')
    parser.add_argument('--overwrite', action='store_true')
    args = parser.parse_args()
    if not output_allowed(args.output):
        parser.error('Output must be outside the repository or under local-scenes/.')
    if args.output.exists() and (not args.output.is_dir() or any(args.output.iterdir()) and not args.overwrite):
        parser.error('Output folder is not empty; use --overwrite.')
    if (not math.isfinite(args.hit_gap) or args.hit_gap <= 0 or not math.isfinite(args.sheet_every)
            or args.sheet_every <= 0 or args.parts < 1 or not 1 <= args.fps <= 60):
        parser.error('Use positive hit gap, sheet interval and parts, and 1–60 frames per second.')
    try:
        scene = preview_scene.Scene(args.package, encounters=True, difficulty=None, enemy_models=True)
        scene.review = True
        scene.kill_marks = True
        scene.hit_gap = args.hit_gap
        scene.as_headset = args.as_headset
        if args.honest_shots:
            data = json.loads(args.honest_shots.read_text())
            scene.honest = {(round(float(v[0]), 3), int(v[1])): data['honest'].get(k)
                            for k, v in data['keys'].items()}
        start, stop = args.span or (0, scene.duration)
        if not 0 <= start < stop <= scene.duration:
            parser.error('Choose a range inside the level.')
        sections, rate = chart_grid(args.package, scene)
        args.output.mkdir(parents=True, exist_ok=True)
        if args.overwrite:
            for old in args.output.glob('sheet_[0-9][0-9]*.png'):
                old.unlink()
            if args.no_video:
                (args.output / 'desk video.mp4').unlink(missing_ok=True)
        with contextlib.redirect_stdout(io.StringIO()):          # the simulator prints a record per frame
            make_sheets(scene, args.output, start, stop, args.sheet_every, sections, rate, args.overwrite)
        acts = one_hand.acts_from_zip(args.package)
        body_text, _ = one_hand.body_report(one_hand.pack.from_zip(args.package))
        (args.output / 'one_hand.txt').write_text(body_text + '\nSimple scheduler (0.12 and 0.18 s):\n'
                                                  + one_hand.report(acts))
        commands = [command_text([sys.executable, *sys.argv])]
        if not args.no_video:
            make_video(args, scene, start, stop, commands)
        readme = ['sheet_NN.png: contact sheets, labelled by time and bar.beat.',
                  'desk video.mp4: the level with its song.' if not args.no_video else 'Video was not requested.',
                  'one_hand.txt: measured body model and simple scheduler at 0.12 and 0.18 seconds.',
                  f'Yellow bursts mark kills, cyan marks punched shields, and small orange marks earlier hits '
                  f'{args.hit_gap:g} s apart.',
                  'Enemies are drawn until a player would take them.',
                  'This is a desk model, not the headset.', '', 'Commands:', *commands]
        (args.output / 'README.txt').write_text('\n'.join(readme) + '\n')
    except (OSError, ValueError, KeyError, zipfile.BadZipFile, subprocess.CalledProcessError) as error:
        parser.error(str(error))


if __name__ == '__main__':
    main()
