"""Describe one-hand aim timing with the body model; this desk model is not a verdict.

The measured profile has medium confidence: one player in three recordings. Its flags
use the pooled built-in Hard-level slack and rate thresholds in the body reference.
The optional simple scheduler omits aim travel unless a swing speed is supplied.
"""
import argparse
from dataclasses import dataclass
import math
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from gunkata import reference
from gunkata.body import pack, skeleton

try:
    from . import preview_scene
except ImportError:
    import preview_scene


@dataclass
class Act:
    t: float
    kind: str
    hits: int
    x: float
    label: str


def acts_from_zip(path, difficulty=None):
    """Read a chart's targets and obstacles from a level ZIP (the level's own chart unless a difficulty is named)."""
    scene = preview_scene.Scene(path, encounters=True, difficulty=difficulty)
    acts = []
    for row in scene.beat_data:
        cue = float(row['time'])
        for target in row['targets']:
            kind = target['enemyType']
            col = int(target['placement'].split(',')[0])
            lead = scene.target_leads.get(target['enemySequence'], 0)
            due = cue if lead else cue + scene.pop_grace - .05
            label = f'{due:.2f}s {kind} col {col:+d}'
            x = float(preview_scene.target_position(target, cue)[0][0])
            acts.append(Act(due, 'punch' if kind == 'Shield' else 'shoot',
                            scene.HITS.get(kind, 1), x, label))
        for obstacle in (*row['obstacles'], *row.get('dynamicObstacles', ())):
            label = f"{cue:.2f}s {obstacle.get('type', 'obstacle')} {obstacle.get('placement', '')}"
            acts.append(Act(cue, 'dodge', 1, 0, label))
    return sorted(acts, key=lambda act: act.t)


def schedule(acts, gap, *, shot_punch_s=.3, swing_deg_per_s=None):
    """Schedule shots and punches, postponing actions when the hand is busy."""
    if gap <= 0 or shot_punch_s < 0 or (swing_deg_per_s is not None and swing_deg_per_s <= 0):
        raise ValueError('Use positive shot and swing speeds and a nonnegative punch clearance.')
    ordered = sorted(acts, key=lambda act: act.t)
    dodges = [act.t for act in ordered if act.kind == 'dodge']
    last_pull = -math.inf
    last_punch = -math.inf
    last_x = None
    records = []
    for act in ordered:
        planned = act.t - (act.hits - 1) * gap if act.kind == 'shoot' else act.t
        start = planned
        if act.kind == 'shoot':
            travel = 0
            if swing_deg_per_s is not None and last_x is not None:
                travel = abs(math.degrees(math.atan2(act.x, 10) - math.atan2(last_x, 10))) / swing_deg_per_s
            start = max(start, last_pull + gap + travel, last_punch + shot_punch_s)
            done = start + (act.hits - 1) * gap
            last_pull = done
            last_x = act.x
        elif act.kind == 'punch':
            start = max(start, last_pull + shot_punch_s, last_punch)
            for dodge in dodges:
                if abs(start - dodge) < shot_punch_s:
                    start = dodge + shot_punch_s
            done = start
            last_punch = done
        else:
            done = start
        records.append({'act': act, 'planned': planned, 'done': done, 'late_s': max(0, done - act.t)})
    return records


def problems(records, late_limit_s=.25):
    """Describe acts that finish more than the allowed time after their beat."""
    return [f"{r['act'].label}: {r['late_s']:.2f}s late" for r in records if r['late_s'] > late_limit_s + 1e-9]


def compare(acts, fast=.12, slow=.18):
    """Compare late acts at two shot gaps."""
    fast_records = schedule(acts, fast)
    slow_records = schedule(acts, slow)
    only = [s for f, s in zip(fast_records, slow_records) if s['late_s'] > .25 + 1e-9
            and f['late_s'] <= .25 + 1e-9]
    return {'fast': fast_records, 'slow': slow_records, 'only_fast_passes': only}


def report(acts, fast=.12, slow=.18, also=None):
    """Return a readable comparison of the requested shot gaps."""
    lines = []
    for gap in (fast, slow) + (() if also is None else (also,)):
        records = schedule(acts, gap)
        late = sorted((r for r in records if r['late_s'] > .25 + 1e-9),
                      key=lambda r: r['late_s'], reverse=True)
        lines.append(f'{gap:g} s gap: {len(late)} late acts')
        lines.extend(problems(late[:10]))
    lines.append('passes only at a fast double-tap')
    lines.extend(problems(compare(acts, fast, slow)['only_fast_passes']) or ['None'])
    return '\n'.join(lines) + '\n'


def body_report(chart, legacy=False):
    """Return the body-model report and whether its measured thresholds flag anything."""
    previous = skeleton.profile()
    try:
        skeleton.set_profile('legacy' if legacy else 'measured')
        result = skeleton.analyse(chart)
    finally:
        skeleton.set_profile(previous)
    calibration = reference.load('body')['one_hand']
    builtin = calibration['rate_per_min_builtin']
    refs = calibration['rate_per_min_reference_levels']
    grid = skeleton.Grid(chart)
    shots = [shot for shot in result['score'] if shot['type'] == 'shot'
             and shot.get('aim_slack') is not None and shot['aim_slack'] < 0]
    shots.sort(key=lambda shot: shot['aim_slack'])
    duration = float(chart['duration'])
    if duration <= 0:
        raise ValueError('Level duration must be positive.')
    rate = len(shots) * 60 / duration
    threshold = calibration['slack_flag_s']
    level_flag = not legacy and rate > builtin['p90']
    flagged = [shot for shot in shots if not legacy and shot['aim_slack'] < threshold]
    lines = [f"One-hand body model: {'legacy' if legacy else 'measured'} profile",
             f'Short moments: {len(shots)} ({rate:.2f}/min)',
             f"Built-in p10 / median / p90: {builtin['p10']:.2f} / {builtin['median']:.2f} / "
             f"{builtin['p90']:.2f} per min",
             f"Reference levels p10 / median / p90: {refs['p10']:.2f} / {refs['median']:.2f} / "
             f"{refs['p90']:.2f} per min"]
    if legacy:
        lines.append('Thresholds belong to the measured profile; legacy results are not flagged.')
    else:
        lines.append(f'FLAGGED level: {"yes" if level_flag else "no"} (rate above built-in p90)')
        lines.append(f'FLAGGED moments: {len(flagged)} (slack below {threshold:.2f} s)')
    lines.append('Worst short moments: time  bar:beat  hits  slack  aim travel')
    for shot in shots:
        mark = ' FLAGGED' if not legacy and shot['aim_slack'] < threshold else ''
        lines.append(f"  {shot['t']:.2f}s  {grid.label(shot['t'])}  {shot['hits']}  "
                     f"{shot['aim_slack']:.3f}s  {shot['aim_travel']:.1f} deg{mark}")
    if not shots:
        lines.append('  None')
    from gunkata.body.aim_path import report as aim_report
    lines.append(aim_report(result, grid))
    return '\n'.join(lines) + '\n', bool(flagged or level_flag)


def main():
    """Print the one-hand report for a level."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('package', type=Path)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--simple', action='store_true', help='Use the older scheduler.')
    mode.add_argument('--legacy', action='store_true', help='Use the legacy body-model profile.')
    parser.add_argument('--fast', type=float, default=.12, help='Simple scheduler fast gap in seconds.')
    parser.add_argument('--slow', type=float, default=.18, help='Simple scheduler slow gap in seconds.')
    parser.add_argument('--also', type=float, help='Additional simple scheduler gap in seconds.')
    parser.add_argument('--strict', action='store_true')
    parser.add_argument('--song-map', help='song map JSON from hear map')
    parser.add_argument('--difficulty', choices=('Easy', 'Normal', 'Hard'), help='Chart for --simple only.')
    args = parser.parse_args()
    if args.difficulty and not args.simple:
        parser.error('--difficulty is available only with --simple; the body model reads the default chart.')
    try:
        if args.simple:
            acts = acts_from_zip(args.package, args.difficulty)
            text = report(acts, args.fast, args.slow, args.also)
            flagged = bool(problems(schedule(acts, args.slow)))
        else:
            from gunkata.hear.song_map import load_map
            music = load_map(args.song_map) if args.song_map else None
            text, flagged = body_report(pack.from_zip(args.package, music=music), legacy=args.legacy)
    except (ValueError, OSError, KeyError) as error:
        parser.error(str(error))
    print(text, end='')
    return int(args.strict and flagged)


if __name__ == '__main__':
    raise SystemExit(main())
