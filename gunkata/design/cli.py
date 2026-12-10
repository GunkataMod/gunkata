"""Create a paper design with ``python3 -m gunkata design new KEY``."""
import argparse
import csv
import json
import os
import re
import sys
from pathlib import Path

from gunkata import reference
from .load import AUTHORED, MOTIFS

LEVELS = Path(__file__).resolve().parent.parent / 'levels'


PLACEHOLDERS = {
    'About': 'One paragraph: what the level is about and what the player does, in the person’s terms.',
    'What you will be doing': 'Describe what the player will do and how it will feel.',
    'Places': 'Describe the journey through the places.',
    'From the person': '- Write down what the person asked for.',
    'Chosen': 'Explain the choices you made because the person did not specify them.',
    'Changed': 'Describe what changed since the last page, if anything.',
}

def scaffold(key, title=None, bpm=120, offset=0, last_bar=64, kind='open', song_map=None, levels_root=None):
    if not re.fullmatch(r'[a-z][a-z0-9_]*', key):
        raise ValueError('Key must start with a lowercase letter and contain only lowercase letters, '
                         'digits and underscores.')
    if bpm <= 0 or last_bar < 1:
        raise ValueError('BPM and last bar must be positive.')
    if kind not in ('open', 'mixed', 'built'):
        raise ValueError('Unknown level kind.')
    folder = Path(levels_root or LEVELS) / key / 'design'
    relative_map = None
    if song_map:
        try:
            relative_map = Path(os.path.relpath(Path(song_map).resolve(), folder.resolve())).as_posix()
        except ValueError as exc:
            raise ValueError('Keep the song map under the repository.') from exc
    folder.mkdir(parents=True, exist_ok=False)
    song = {
        'bpm': bpm, 'offset': offset, 'last_bar': last_bar, 'speed': 3.0, 'first_bar': 1,
        'song_map': relative_map,
        'loudness': None if song_map else 'loudness.csv',
    }
    data = {
        'schema': 'gunkata.design/1', 'key': key, 'title': title or key.replace('_', ' ').title(),
        'level_kind': kind, 'song': song, 'sections': [{'name': 'all', 'first': 1, 'last': last_bar}],
    }
    (folder / 'design.json').write_text(json.dumps(data, indent=2) + '\n')
    targets = {k: v['all']['median'] for k, v in reference.load('identity')['numbers'].items()}
    text = '\n'.join('## ' + k + '\n\n' + v + '\n' for k, v in PLACEHOLDERS.items())
    text += '\n<!-- These numbers are the built-in levels’ medians; replace them with your choices (see '
    text += '`python3 -m gunkata design form`). -->\n\n```json\n'
    text += json.dumps({'level_kind': kind, 'targets': targets}, indent=2) + '\n```\n'
    (folder / 'identity.md').write_text(text)

    def write(name, fields, rows):
        with (folder / name).open('w', newline='', encoding='utf-8') as f:
            writer = csv.DictWriter(f, fieldnames=fields)
            writer.writeheader()
            writer.writerows(rows)

    placefields = 'key first_bar last_bar name kind hue lane_half act anchors note'.split()
    write('places.csv', placefields, [dict(
        key='place', first_bar=1, last_bar=last_bar, name='A place', kind='open', hue='',
        lane_half='', act='', anchors='', note='Describe this place.',
    )])
    figures = [('FIRST FIGURE', 'leading'), ('SECOND FIGURE', 'leading'), ('THIRD FIGURE', 'occasional')]
    (folder / 'palette.md').write_text('\n'.join(
        f'## {name}\n\n- use: {use}\n- stands in: Describe where it stands.\n'
        '- comes out of: Describe where it comes from.\n- ladder: Describe how each return changes.\n'
        '\nDescribe the figure.\n' for name, use in figures
    ))
    write('bars.csv', AUTHORED, [])
    write('motifs.csv', MOTIFS, [])
    if not song_map:
        write('loudness.csv', ['bar', 'loudness_class'],
              [dict(bar=i, loudness_class='mid') for i in range(1, last_bar + 1)])
    return folder


def main(argv=None):
    parser = argparse.ArgumentParser(prog='gunkata design')
    sub = parser.add_subparsers(dest='command', required=True)
    new = sub.add_parser('new')
    new.add_argument('key')
    new.add_argument('--title')
    new.add_argument('--bpm', type=float, default=120)
    new.add_argument('--offset', type=float, default=0)
    new.add_argument('--last-bar', type=int, default=64)
    new.add_argument('--kind', choices=('open', 'mixed', 'built'), default='open')
    new.add_argument('--song-map')
    new.add_argument('--out', help='Folder to write KEY/design/ under (default: gunkata/levels).')
    check_parser = sub.add_parser('check')
    check_parser.add_argument('design')
    check_parser.add_argument('--write', action='store_true')
    page = sub.add_parser('page')
    page.add_argument('design')
    page.add_argument('-o', '--output')
    form = sub.add_parser('form')
    form.add_argument('design', nargs='?')
    form.add_argument('--nearest', action='store_true')
    chart = sub.add_parser('chart', help='Convert a paper design to a chart.')
    chart.add_argument('design')
    chart.add_argument('--source')
    chart.add_argument('--json')
    args = parser.parse_args(argv)
    if args.command == 'chart':
        from .to_chart import chart_command
        return chart_command(args.design, args.source, args.json)
    if args.command == 'page':
        return page_command(args.design, args.output)
    if args.command == 'form':
        return form_command(args.design, args.nearest)
    if args.command == 'check':
        return check_command(args.design, args.write)
    try:
        print(scaffold(args.key, args.title, args.bpm, args.offset, args.last_bar, args.kind, args.song_map,
                       levels_root=args.out))
        return 0
    except (ValueError, OSError) as exc:
        print(f'Error: {exc}', file=sys.stderr)
        return 1


def check_command(key_or_path, write=False):
    """Check a design folder and optionally write the report and reload seams."""
    from .load import find_design, load_design
    from .paper import check, checks_md, write_checks_md

    design = load_design(find_design(key_or_path))
    if design.problems:
        for problem in design.problems:
            print(problem, file=sys.stderr)
        return 1
    report = check(design)
    print(checks_md(design, report), end='')
    if write:
        write_checks_md(design, report, design.folder / 'CHECKS.md')
        with (design.folder / 'reload_seams.csv').open('w', newline='', encoding='utf-8') as f:
            writer = csv.writer(f)
            writer.writerow(['start_s', 'end_s'])
            writer.writerows(report.seams)
    return 1 if report.problems else 0


def _checked_design(key_or_path):
    """Load a design and report folder problems before checking it."""
    from .load import find_design, load_design
    from .paper import check

    design = load_design(find_design(key_or_path))
    if design.problems:
        for problem in design.problems:
            print(problem, file=sys.stderr)
        return None, None
    return design, check(design)


def page_command(key_or_path, output=None):
    """Write the person's page for a valid design."""
    from .page import render_page

    try:
        design, report = _checked_design(key_or_path)
        if design is None:
            return 1
        path = Path(output) if output else design.folder / 'PAGE.md'
        path.write_text(render_page(design, report), encoding='utf-8')
        print(path)
        return 0
    except (ValueError, OSError) as exc:
        print(f'Error: {exc}', file=sys.stderr)
        return 1


def form_command(key_or_path=None, nearest=False):
    """Print the identity ranges and optional design comparisons."""
    from .form import density_table, design_table, ranges_table

    if nearest:
        print('needs a local study of your own game (python3 -m gunkata study); not available yet')
        return 0
    try:
        if key_or_path:
            design, report = _checked_design(key_or_path)
            if design is None:
                return 1
            print(design_table(report.descriptive), end='')
            for row in report.descriptive:
                target, measured = row['target'], row['measured']
                if target is not None and measured is not None and abs(target - measured) > 5:
                    print(f"{row['label']}: target {target}, measured {measured}.")
        else:
            print(ranges_table(), end='')
        print('')
        print(density_table(), end='')
        return 0
    except (ValueError, OSError) as exc:
        print(f'Error: {exc}', file=sys.stderr)
        return 1
