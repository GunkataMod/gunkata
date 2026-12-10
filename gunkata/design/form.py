"""Compare a design's identity choices with pooled reference ranges."""
from gunkata import reference as references

STATS = {
    'in_reach': 'in_reach_pct', 'movers': 'movers_pct', 'crossing': 'crossing_pct_of_runs',
    'hidden': 'hidden_or_door_pct', 'near': 'near_band_pct_of_shot', 'raised': 'raised_pct',
    'grouped': 'grouped_pct', 'epm': 'per_minute', 'air': 'air_s_per_minute',
    'obst': 'obstacles_per_minute', 'heavy': 'tiers_pct_1_2_4', 'two': 'tiers_pct_1_2_4',
}


def _spread(values):
    """Format a reference distribution."""
    return ' / '.join(str(values[k]) for k in ('p10', 'median', 'p90'))


def ranges_table(reference=None):
    """Render the twelve identity choices and their reference ranges."""
    data = reference if reference is not None else references.load('identity')
    lines = ['| choice | built-in p10 / median / p90 | reference levels p10 / median / p90 |',
             '|---|---|---|']
    for key, item in data['numbers'].items():
        lines.append(f"| {item['label']} ({key}) | {_spread(item['all'])} | {_spread(item['reference_levels'])} |")
    return '\n'.join(lines) + '\n'


def compare(design, report):
    """Compare targets and measurements with the built-in ranges."""
    targets = design.identity.get('numbers', {}).get('targets', {})
    result = []
    for key, item in references.load('identity')['numbers'].items():
        measured = report.stats.get(STATS[key])
        if measured is not None and key in ('heavy', 'two'):
            measured = measured[2 if key == 'heavy' else 1]
        lo, hi = item['all']['p10'], item['all']['p90']
        status = 'inside' if measured is None or lo <= measured <= hi else ('below' if measured < lo else 'above')
        result.append(dict(key=key, label=item['label'], target=targets.get(key), measured=measured,
                           all=item['all'], reference_levels=item['reference_levels'], status=status))
    return result


def design_table(rows):
    """Render identity comparisons with targets and measured values."""
    lines = ['| choice | target | measured | built-in p10 / median / p90 | '
             'reference levels p10 / median / p90 | status |', '|---|---|---|---|---|---|']
    for row in rows:
        target = row['target'] if row['target'] is not None else '—'
        measured = row['measured'] if row['measured'] is not None else '—'
        lines.append(f"| {row['label']} ({row['key']}) | {target} | {measured} | {_spread(row['all'])} | "
                     f"{_spread(row['reference_levels'])} | {row['status']} |")
    return '\n'.join(lines) + '\n'


def density_table(reference=None):
    """Render the density medians by loudness."""
    data = reference if reference is not None else references.load('identity')
    density = data['density_by_loudness']
    lines = ['Density by loudness (built-in medians):', '', '| measure | quiet | mid | loud |', '|---|---|---|---|']
    for label, key in [('enemies per minute', 'enemies_per_minute'), ('empty bars %', 'empty_bar_share_pct')]:
        values = density[key]
        lines.append(f"| {label} | {values['quiet']} | {values['mid']} | {values['loud']} |")
    return '\n'.join(lines) + '\n'
