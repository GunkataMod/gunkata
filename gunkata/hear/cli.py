"""Write a song map, motifs, stabs or the salience proposal map, or find more like one statement: python3 -m gunkata hear --help."""
import argparse
import json
from pathlib import Path
import subprocess
import sys

from . import drift as _drift
from . import like, motifs, salience, song_map, stabs


def main(argv=None):
    parser = argparse.ArgumentParser(prog='python3 -m gunkata hear')
    sub = parser.add_subparsers(dest='command', required=True)
    helps = {'map': 'the song bar by bar: sections, loudness, drums, riffs (from an accent map and notes)',
             'motifs': 'recurring melodic figures read from a note map (statements marked predicted are guesses)'}
    for name in ('map', 'motifs'):
        p = sub.add_parser(name, help=helps[name])
        p.add_argument('--accents', required=True)
        p.add_argument('--notes', required=name == 'motifs')
        p.add_argument('--gestures')
        p.add_argument('-o', required=True)
        p.add_argument('--markdown')
        if name == 'map':
            p.add_argument('--json', help='write the full map JSON under local-scenes/')
            p.add_argument('--salience', help='a hear-salience JSON: adds its picks as a 16-cell column')
        if name == 'motifs':
            p.add_argument('--min-contrast', type=float, default=.35)
            p.add_argument('--max', type=int, default=12)
    p = sub.add_parser('stabs', help='recurring stabs and drumless hits, read from the audio')
    p.add_argument('--accents', required=True)
    p.add_argument('--audio', help='the recording (the mix)')
    p.add_argument('--stems', help='a Demucs folder with other.wav and bass.wav (six-stem folders work too)')
    p.add_argument('-o', required=True)
    p.add_argument('--markdown')
    p.add_argument('--threshold', type=float, default=stabs.THRESHOLD)
    p.add_argument('--max', type=int, default=16)
    p.add_argument('--no-drumless', action='store_true', help='leave out the strongest onsets of drumless passages')
    p = sub.add_parser('like', help='more like this one: rank the other statements of a figure the person confirmed',
                       description=like.__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--audio', required=True, help='the recording (the mix); the click clip is made from it')
    p.add_argument('--stems', action='append', default=[],
                   help='a Demucs folder (four- or six-stem); give it twice for both kinds')
    p.add_argument('--seed', action='append',
                   help='the hits of one confirmed statement: seconds (23.92,25.71) or BAR:BEAT (72:1,72:2.5); '
                        'a second --seed adds another statement of the same figure')
    p.add_argument('--seed-from', action='append', default=[], metavar='FILE.csv:MOTIF:N',
                   help='the Nth statement of a motif in a hear-motifs CSV; refused when it is marked predicted '
                        '(only a statement the person heard can seed)')
    p.add_argument('--bpm', type=float, help='the grid (needed for BAR:BEAT and to print bar and beat)')
    p.add_argument('--offset', type=float, default=0.0, help='the first beat in seconds')
    p.add_argument('--drift', default='', help='beat:seconds corrections, comma separated, as tools/listen.py '
                                               '--drift (default: the accent map\'s, if --accents is given)')
    p.add_argument('--only', help='click only these candidate ranks (2,5) in a short sparse clip')
    p.add_argument('--window', nargs=2, type=float, action='append', metavar=('START', 'END'),
                   help='keep only this stretch of the recording (seconds) in the clip; repeatable')
    p.add_argument('--downbeat', type=int, default=0, help='beats from the offset to the first downbeat')
    p.add_argument('--accents', help='an accent map from tools/listen.py: its bpm and offset, if --bpm is not given')
    p.add_argument('--top', type=int, default=8, help='how many candidates the click clip holds (default 8)')
    p.add_argument('--wav', action='store_true', help='write the clip as WAV instead of M4A')
    p.add_argument('-o', required=True, help='output prefix under local-scenes/: writes .txt, .csv, .json and the clip')
    p = sub.add_parser('salience', help='a proposal map: which sixteenths a first-party charter would answer',
                       description=salience.__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('audio', help='the recording (the mix)')
    p.add_argument('--bpm', type=float, help='the grid (else the accent map\'s)')
    p.add_argument('--offset', type=float, help='the first beat in seconds (else the accent map\'s)')
    p.add_argument('--drift', default=None, help='beat:seconds corrections, comma separated, as tools/listen.py '
                                                 '--drift (else the accent map\'s)')
    p.add_argument('--downbeat', type=int, help='beats from the offset to the first downbeat (default 0, or the '
                                                'accent map\'s)')
    p.add_argument('--accents', help='an accent map from tools/listen.py: its grid, and its drums for the list of '
                                     'music the drum map does not show')
    p.add_argument('--map', help='a hear-map JSON (hear map --json): its sections for the per-section density')
    p.add_argument('--grid-free', action='store_true', help='the variant that does not read the bar phase')
    p.add_argument('--model', help='weights to use instead of the shipped ones (study train-salience output)')
    p.add_argument('--against', help='a built ZIP, a design folder or key, or an event pack JSON: compare its due '
                                     'times with the picks')
    p.add_argument('--top', type=int, default=15, help='how many moments each list prints (default 15)')
    p.add_argument('-o', required=True, help='the JSON to write, under local-scenes/')
    args = parser.parse_args(argv)
    if args.command == 'like':
        return _like(args)
    if args.command == 'salience':
        return _salience(args)
    try:
        accents = song_map.load_json(args.accents)
        notes = song_map.load_json(args.notes) if getattr(args, 'notes', None) else None
        gestures = song_map.load_json(args.gestures) if getattr(args, 'gestures', None) else None
        if args.command == 'stabs':
            found = stabs.find_stabs(accents, stabs.load_sources(args.audio, args.stems), threshold=args.threshold,
                                     max_figures=args.max, drumless=not args.no_drumless)
            motifs.write_csv(found, args.o)
            if args.markdown:
                stabs.write_markdown(found, args.markdown)
            print(f"Found {len(found)} figures: " + '; '.join(
                f"{m.name}: {len([s for s in m.statements if s.evidence])} heard" for m in found))
        elif args.command == 'map':
            found = song_map.song_map(accents, notes, gestures,
                                      salience=song_map.load_json(args.salience) if args.salience else None)
            song_map.write_csv(found, args.o)
            if args.json:
                Path(args.json).write_text(json.dumps(found, indent=2) + '\n', encoding='utf-8')
            if found['sections_guessed']:
                print(song_map.GUESS_WARNING)
            if args.markdown:
                song_map.write_markdown(found, args.markdown)
            print(f"Wrote {len(found['rows'])} rows, {len(found['sections'])} sections.")
        else:
            found = motifs.find_motifs(accents, notes, gestures, min_contrast=args.min_contrast, max_motifs=args.max)
            motifs.write_csv(found, args.o)
            if args.markdown:
                motifs.write_markdown(found, args.markdown)
            print(f"Found {len(found)} motifs: " + '; '.join(f"{m.name}: {', '.join(map(str, m.bars))}" for m in found))
        return 0
    except (OSError, ValueError, TypeError, KeyError, IndexError, AttributeError, ZeroDivisionError,
            subprocess.CalledProcessError) as exc:
        print(f'Error: {exc}', file=sys.stderr)
        return 1


def _salience(args):
    """hear salience: the proposal map, and with --against its comparison with a chart."""
    try:
        accents = song_map.load_json(args.accents) if args.accents else None
        bpm = args.bpm if args.bpm is not None else (accents or {}).get('bpm')
        offset = args.offset if args.offset is not None else (accents or {}).get('offset')
        downbeat = args.downbeat
        if downbeat is None:
            downbeat = int(accents['bars'][0]['beat']) % 4 if accents and accents.get('bars') else 0
        if bpm is None or offset is None:
            raise ValueError('give the grid: --bpm and --offset, or --accents')
        drift = _drift.parse_drift(args.drift) if args.drift is not None else (accents or {}).get('drift') or []
        found = salience.salience(args.audio, bpm, offset, downbeat, drift=drift, grid_free=args.grid_free, accents=accents,
                                  song_map=song_map.load_map(args.map) if args.map else None, model_path=args.model)
        comparison = None
        if args.against:
            times = salience.due_times(args.against, salience.Grid(**found['grid']), found['cells'][-1]['t'])
            comparison = salience.against(found, times, top=args.top)
            found['against'] = dict(comparison, chart=Path(args.against).name)
        Path(args.o).write_text(json.dumps(found, indent=1) + '\n', encoding='utf-8')
        print('\n'.join(salience.summary_lines(found, comparison, top=args.top)))
        print(f'\nWrote {args.o}')
        return 0
    except (OSError, ValueError, KeyError, subprocess.CalledProcessError) as exc:
        print(f'Error: {exc}', file=sys.stderr)
        return 1


def _only(text):
    if not text:
        return None
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'tools'))
    import ear_clip
    return ear_clip.parse_only(text)


def _like(args):
    """hear like: both matchers on the seed, the ranked list and the click clip of the top few."""
    try:
        bpm, offset = args.bpm, args.offset
        if bpm is None and args.accents:
            accents = song_map.load_json(args.accents)
            bpm, offset = accents['bpm'], accents['offset']
            if not args.drift:
                args.drift = ','.join(f'{b:g}:{s:g}' for b, s in accents.get('drift') or [])
        grid = like.Grid(bpm, offset, args.downbeat, drift=_drift.parse_drift(args.drift)) if bpm else None
        statements = [like.parse_seed(s, grid) for s in args.seed or []]
        statements += [like.seed_from_csv(s) for s in args.seed_from]
        if not statements:
            raise ValueError('give a seed: --seed (seconds or BAR:BEAT) or --seed-from FILE.csv:MOTIF:N')
        bar_s = grid.bar_s if grid else None
        if bar_s is None:
            raise ValueError('give the grid (--bpm and --offset, or --accents): the matchers compare each instant '
                             'with the same place one to three bars away')
        print('Reading the layers (a few seconds each)...')
        layers = like.load_layers(args.audio, args.stems, bar_s)
        result = like.more_like(layers, statements, bar_s, grid)
        print(like.write_outputs(result, args.audio, args.o, top=args.top, wav=args.wav,
                                 only=_only(args.only), windows=[tuple(w) for w in args.window or []]))
        return 0
    except (OSError, ValueError, KeyError, subprocess.CalledProcessError) as exc:
        print(f'Error: {exc}', file=sys.stderr)
        return 1
