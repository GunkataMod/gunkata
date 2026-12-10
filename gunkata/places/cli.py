"""Check paper places or build a registered level with places only."""
import argparse
import json
from dataclasses import asdict
from pathlib import Path

from gunkata.design.load import find_design, load_design
from . import Geo, build_places, check_places, from_design, summary


def main(argv=None):
    """Run the places command."""
    parser = argparse.ArgumentParser(prog='python3 -m gunkata places', description=__doc__, epilog=(
        'A level must check places_only() to omit dressing its own builder derives from its chart. '
        'Ringfall also supports its own places switch.'))
    sub = parser.add_subparsers(dest='command', required=True)
    check = sub.add_parser('check', help='Check generic places and their anchors on paper.')
    check.add_argument('design')
    check.add_argument('--json')
    build = sub.add_parser('build', help='Build the registered level with places only.')
    build.add_argument('key')
    build.add_argument('output')
    build.add_argument('--audio', required=True)
    build.add_argument('--stock', action='store_true')
    build.add_argument('--overwrite', action='store_true')
    build.add_argument('--title')
    args = parser.parse_args(argv)
    if args.command == 'build':
        from gunkata.__main__ import main as run
        from gunkata.scenes import SONGS
        title = args.title or SONGS[args.key][0] + ' (places only)'
        cmd = ['cinematic', args.output, '--track', args.key, '--audio', args.audio, '--places-only', '--title', title]
        if args.stock:
            cmd.append('--stock')
        if args.overwrite:
            cmd.append('--overwrite')
        return run(cmd)
    design = load_design(find_design(args.design))
    if design.problems:
        print('\n'.join(design.problems))
        return 1
    song = design.song
    anchors = from_design(design)
    places = [dict(key=p.key, kind=p.kind, z0=song.t(p.first_bar) * song.speed,
                   z1=song.t(p.last_bar + 1) * song.speed, lane_half=p.lane_half) for p in design.places]
    geo = Geo(song.speed)
    try:
        report = build_places(geo, places, anchors)
    except (KeyError, ValueError) as exc:
        print(f'Cannot build places: {exc}; mixed places need a builder option.')
        return 1
    rejected = []
    for key, result in report.items():
        for item in result['unbuilt']:
            print(key, item['anchor'].label, item['reason'])
            rejected.append(dict(place=key, anchor=asdict(item['anchor']), reason=item['reason']))
    records = check_places(geo, anchors)
    print(summary(records))
    if args.json:
        Path(args.json).write_text(json.dumps({'unbuilt': rejected, 'records': [dict(r, anchor=asdict(r['anchor'])) for r in records]}, indent=2, default=str) + '\n')
    return 0
