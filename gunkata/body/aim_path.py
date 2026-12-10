"""Describe the one-hand aim path in blocks and, for designs, places."""
import argparse
from pathlib import Path

from . import skeleton


def _measure(events):
    """Measure consecutive signed swings in action order."""
    yaw = [float(e['yaw']) for e in events]
    swings = [b - a for a, b in zip(yaw, yaw[1:])]
    signs = [1 if d > 0 else -1 for d in swings if abs(d) > 5]
    widest = max(range(len(swings)), key=lambda i: abs(swings[i])) if swings else None
    return dict(yaws=[round(v) for v in yaw], travel=round(sum(abs(v) for v in swings), 1),
                reversals=sum(a != b for a, b in zip(signs, signs[1:])),
                widest=round(abs(swings[widest]), 1) if widest is not None else 0,
                widest_time=events[widest + 1]['t'] if widest is not None else None)


def aim_path(chart_or_result, grid, bars=4):
    """Return the aim path for each block and any supplied design places."""
    places = None
    if isinstance(chart_or_result, (str, Path)):
        path = Path(chart_or_result)
        if path.is_dir():
            from gunkata.design.load import load_design
            places = load_design(path).places
        chart_or_result = skeleton.load(path)
    result = chart_or_result if 'score' in chart_or_result else skeleton.analyse(chart_or_result)
    events = sorted((e for e in result['score'] if e['type'] in ('shot', 'punch', 'strike')
                     and e.get('yaw') is not None), key=lambda e: e['t'])
    blocks = {}
    for event in events:
        bar = grid.pos(event['t'])[0]
        start = ((bar - 1) // bars) * bars + 1
        blocks.setdefault(start, []).append(event)
    records = [dict(first_bar=k, last_bar=k + bars - 1, **_measure(v)) for k, v in sorted(blocks.items())]
    if places:
        for place in places:
            members = [e for e in events if place.first_bar <= grid.pos(e['t'])[0] <= place.last_bar]
            records.append(dict(place=place.name, kind=place.kind, first_bar=place.first_bar,
                                last_bar=place.last_bar, **_measure(members)))
    return records


def report(result, grid, places=None):
    """Format the descriptive aim path report."""
    lines = ['Aim path', 'No built-in range is shipped for these numbers.']
    for block in aim_path(result, grid):
        lines.append(f"  bars {block['first_bar']}-{block['last_bar']}: {block['yaws']}; "
                     f"travel {block['travel']:.1f} deg; reversals {block['reversals']}; "
                     f"widest {block['widest']:.1f} deg at {block['widest_time']} s")
    if places:
        events = [e for e in result['score'] if e['type'] in ('shot', 'punch', 'strike') and e.get('yaw') is not None]
        for p in places:
            m = _measure(sorted((e for e in events if p.first_bar <= grid.pos(e['t'])[0] <= p.last_bar),
                                key=lambda e: e['t']))
            lines.append(f"  {p.name} ({p.kind}): {m['yaws']}; travel {m['travel']:.1f} deg; "
                         f"reversals {m['reversals']}; widest {m['widest']:.1f} deg at {m['widest_time']} s")
    return '\n'.join(lines)


def main(argv=None):
    """Print the report for a ZIP, design folder or body pack."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('input')
    args = parser.parse_args(argv)
    chart = skeleton.load(args.input)
    result = skeleton.analyse(chart)
    places = None
    if Path(args.input).is_dir():
        from gunkata.design.load import load_design
        places = load_design(args.input).places
    print(report(result, skeleton.Grid(chart), places))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
