"""python3 -m gunkata gates ZIP: every gate on a built level, in three tiers (docs/gates.md).

    python3 -m gunkata gates "local-scenes/Song - World.zip" [--kind built|open|punch] [--motifs motifs.csv]
                             [--design KEY] [--song-map MAP.json] [--json OUT.json] [--no-cache] [--skip-sight] [--all]

FIRM        never bends: both sight checks (check_sightlines MUST FIX; the eyes' UNSEEN; the body share), the fire rules the built-in
            levels essentially never break (P9a-P9f, P7c, W5), and the project's play rules (R1-R5).
BOUNDED     inside the built-in levels' pooled range (gunkata/data/reference/gates.json, after_build): the place and
            placement gates and the chart bounds (C1-C6). A failure is fixed, or kept with its design reason in the
            level's checks_allow.
DESCRIPTIVE reported only: the route, the changes of scale, the checklists a human answers, the raw fire detectors,
            the body share under 70 %.

Desk measurement only: the ZIP is read, nothing is built or changed. Measurements are cached in
local-scenes/.gates-cache/ (derived from the ZIP; git-ignored). The exit status is 1 while a FIRM gate fails.
"""
import argparse
import io
import json
import sys
from contextlib import redirect_stdout
from pathlib import Path

from gunkata import reference

from . import place_gates as PG
from . import rules as RU

# Gates the built-in levels essentially never break (docs/gates.md, "Tiers"): firm. W1 and W3 are reports.
FIRM_PLACE = ('W5', 'P7c', 'P9a', 'P9b', 'P9c', 'P9d', 'P9e', 'P9f')
DESCRIPTIVE_PLACE = ('W1', 'W3', 'W4', 'W6', 'W7')


def configure(cfg_overrides=None):
    """place_gates.CFG with the shipped (or local study's) after-build bounds, then any overrides."""
    cfg = dict(PG.CFG)
    for k, v in reference.load('gates')['after_build'].items():
        cfg[k] = type(cfg[k])(float(v)) if isinstance(cfg[k], (int, float)) and not isinstance(cfg[k], bool) else v
    cfg.update(cfg_overrides or {})
    PG.CFG.update(cfg)
    return cfg


def tier_of(g):
    gid = g['id']
    if gid.startswith(('R', 'S')) or gid in FIRM_PLACE:
        return 'FIRM'
    if gid in DESCRIPTIVE_PLACE or gid.startswith('D') or g['status'] in ('REPORT', 'CHECK', PG.UNM):
        return 'DESCRIPTIVE'
    return 'BOUNDED'


def song_music(song, extra_bars=8):
    """A song-map-shaped grid (what gunkata.body.pack.from_zip takes as `music`) from a design's song: its tempo,
    offset and drift, so a ZIP's pop-ins are timed on the song's beats, not on beats counted from zero."""
    bars, b = [], 1
    while b <= song.last_bar + extra_bars:
        bars.append({'bar': b, 'start': song.t(b), 'end': song.t(b + 1)})
        b += 1
    return {'bpm': song.bpm, 'grid': bars}


def sight_gates(zip_path, music=None):
    """Both sight checks: geometry at appearance and at the beat (check_sightlines, lean 0.4), and the eyes."""
    from tools import check_sightlines as CS
    from gunkata.body import eyes as E
    from gunkata.body import pack as BP
    G = []
    with redirect_stdout(io.StringIO()):
        rep = CS.check(Path(zip_path), lean=0.4)
    mf = [r for r in rep['targets'] if r['verdict'] == CS.MUST_FIX]
    G.append(RU._gate('S1', 'sight lines: MUST FIX (check_sightlines --lean 0.4)', len(mf), '0', not mf,
                      [RU._off(r['time'], 'MUST FIX %s %s: %s' % (r['enemy'], r['distance'], '; '.join(
                          str(f[0]) for test in r['tests'] for f in test['findings'])[:100])) for r in mf][:20],
                      detail='%d targets, %d acceptable, %d run-ins to look at' % (
                          rep['target_count'], rep['acceptable'], rep['run_ins'])))
    with redirect_stdout(io.StringIO()):
        world = E.World(str(zip_path))
        look = E.look(world, BP.from_zip(str(zip_path), music=music))
    s = look['summary']
    unseen = [t for t in look['targets'] if t.get('flag') == 'UNSEEN']
    G.append(RU._gate('S2', 'the eyes: targets an honest player cannot see in time (UNSEEN)', s['UNSEEN'], '0',
                      not s['UNSEEN'], [RU._off(t.get('t_act') or 0, 'UNSEEN %s' % (t.get('id') or '')) for t in unseen][:20],
                      detail='LATE %d, TINY %d of %d targets' % (s['LATE'], s['TINY'], s['targets'])))
    G += body_gates(rep, look)
    return G


def body_gates(rep, look=None):
    """S3 (FIRM) and D3 (DESCRIPTIVE): the body share (tools/check_sightlines.body_measure; the eyes report the same
    share with the same function). S3: nobody you are meant to shoot shows under half his body when due. D3: under
    70 % when due, or under half at appearance; no pooled built-in range exists for it yet, so it is reported only."""
    from tools import check_sightlines as CS

    def off(r, verdict):
        return RU._off(r['written'], 'body %s %s %s: %s' % (verdict, r['token'], r['enemy'], '; '.join(
            text for v, text in r['body']['findings'] if v == verdict)[:110]))

    must = [r for r in rep['targets'] if r['body']['verdict'] == CS.MUST_FIX]
    warn = [r for r in rep['targets'] if r['body']['verdict'] == CS.WARN]
    agree = ''
    if look is not None:
        eyes_must = look['summary'].get('body_must_fix')
        agree = '; the eyes count %s' % eyes_must
    G = [RU._gate('S3', 'body: under half of an enemy visible when due (a head over a lip)', len(must), '0', not must,
                  [off(r, CS.MUST_FIX) for r in must][:20],
                  detail='%d targets%s' % (rep['target_count'], agree)),
         RU._gate('D3', 'body: under 70 % visible when due, or under half at appearance', len(warn), 'reported', True,
                  [off(r, CS.WARN) for r in warn][:40], status='REPORT',
                  detail='no built-in range yet: derive one from a local study')]
    return G


def one_swing_pairs(design):
    """(t0, t1) seconds of the pairs of shield-guard rows a design tags as one swing: two guards sharing a run_tag."""
    tagged = {}
    for r in design.rows:
        if r.get('kind') == 'enemy' and r.get('arrival') == 'guard' and r.get('run_tag'):
            tagged.setdefault(r['run_tag'], []).append(design.song.t(int(r['bar']), float(r['beat'])))
    return [tuple(sorted(v)) for v in tagged.values() if len(v) in (2, 3)]


def run(zip_path, kind='built', motifs=None, cfg=None, use_cache=True, skip_sight=False, log=None, places=None,
        music=None, one_swing=()):
    cfg = configure(cfg)
    log = log or (lambda s: print(s, file=sys.stderr))
    M = PG.measure_zip(zip_path, use_cache=use_cache, log=log)
    G = PG.evaluate(M, kind, cfg, places)
    chart = M['chart']
    beat = 60.0 / chart['grid']['bpm'] if chart.get('grid', {}).get('bpm') else 0.5
    G += RU.play_rules(chart, motifs, beat, one_swing)
    G.append(RU.first_tempo_gate(zip_path))
    G += RU.chart_bounds(chart, beat)
    G.append(RU.optional_punches(chart))
    raw = M['deep']
    G.append(RU._gate('D1', 'raw fire detectors (gunkata/gates/fire.py): pop-ins within 5 m that fire; stacked pairs',
                      '%d / %d' % (len(raw.get('popins5') or []), len(raw.get('pairs') or [])), 'reported', True,
                      status='REPORT'))
    if not skip_sight:
        G = sight_gates(zip_path, music) + G
    for g in G:
        g['tier'] = tier_of(g)
    return M, G


def report(M, G, show_all=False, limit=8):
    out = ['%s  bounds: %s' % (M['title'], reference.source('gates'))]
    for tier in ('FIRM', 'BOUNDED', 'DESCRIPTIVE'):
        gs = [g for g in G if g['tier'] == tier]
        fails = sum(g['status'] == 'FAIL' for g in gs)
        out.append('')
        out.append('%s  (%d gates, %d failing)' % (tier, len(gs), fails))
        for g in gs:
            v = g['value']
            vs = PG.fmt(v) if not isinstance(v, str) else v
            stat = 'cannot be measured yet' if g['status'] == PG.UNM else g['status']
            out.append('  %-5s %-6s %20s  %-12s %s%s' % (g['id'], stat, vs, g['range'], g['name'],
                                                        ('  [%s]' % g['detail']) if g.get('detail') else ''))
            if g['status'] == 'FAIL' and g['offenders']:
                offs = g['offenders'] if show_all else g['offenders'][:limit]
                out += ['          ' + PG.offender_text(o) for o in offs]
                if len(g['offenders']) > len(offs):
                    out.append('          ... %d more (--all)' % (len(g['offenders']) - len(offs)))
    return '\n'.join(out)



def design_places(design):
    """Convert declared bar boundaries to time and world distance."""
    song = design.song
    return [dict(key=p.key, name=p.name, kind=p.kind, lane_half=p.lane_half,
                 t0=song.t(p.first_bar), t1=song.t(p.last_bar + 1),
                 z0=song.t(p.first_bar) * song.speed, z1=song.t(p.last_bar + 1) * song.speed)
            for p in design.places]


def main(argv=None):
    ap = argparse.ArgumentParser(prog='python3 -m gunkata gates', description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('zip')
    ap.add_argument('--kind', choices=('built', 'open', 'punch'), default='built')
    ap.add_argument('--motifs', help='a motif table (the design format\'s motifs.csv: time_s, status, answer)')
    ap.add_argument('--design', help='a design folder or level key: read its motifs.csv and places.csv')
    ap.add_argument('--song-map', help='a hear-map JSON (hear map --json) of the song: the grid the eyes check '
                                       'times pop-ins on')
    ap.add_argument('--json')
    ap.add_argument('--one-swing', action='append', default=[], metavar='T0,T1[,T2]',
                    help='seconds of two or three shield guards the level declares one swing (shoulder to shoulder); '
                         'repeatable; added to the design\'s run_tag groups')
    ap.add_argument('--no-cache', action='store_true')
    ap.add_argument('--skip-sight', action='store_true', help='leave out the two sight checks (they take a minute)')
    ap.add_argument('--all', action='store_true', help='print every offender')
    a = ap.parse_args(argv)
    motifs = None
    places = None
    music = None
    one_swing = []
    if a.song_map:
        from gunkata.hear.song_map import load_map
        music = load_map(a.song_map)
    if a.design:
        from gunkata.design.load import find_design, load_design
        design = load_design(find_design(a.design))
        if design.problems:
            ap.error('; '.join(design.problems))
        places = design_places(design)
        one_swing = one_swing_pairs(design)
        if music is None:
            music = song_music(design.song)       # tempo, offset and drift of the design's song grid
    one_swing += [tuple(sorted(float(v) for v in g.split(','))) for g in a.one_swing]
    if a.motifs:
        motifs = RU.read_motifs(a.motifs)
    elif a.design:
        from gunkata.design.load import find_design
        folder = find_design(a.design)
        if (Path(folder) / 'motifs.csv').is_file():
            motifs = RU.read_motifs(Path(folder) / 'motifs.csv')
    if music is None and not a.skip_sight:
        print('warning: no song grid (--design or --song-map): the eyes time pop-ins on beats counted from zero, '
              'which can be wrong on a ZIP built with a song grid (agreement fell from 53% to 28% in one check).',
              file=sys.stderr)
    M, G = run(a.zip, a.kind, motifs, use_cache=not a.no_cache, skip_sight=a.skip_sight, places=places, music=music,
                one_swing=one_swing)
    print(report(M, G, a.all))
    if a.json:
        Path(a.json).write_text(json.dumps({'zip': M['zip'], 'kind': a.kind, 'bounds': reference.source('gates'),
                                            'gates': G}, indent=1, default=float))
    return 1 if any(g['tier'] == 'FIRM' and g['status'] == 'FAIL' for g in G) else 0


if __name__ == '__main__':
    sys.exit(main())
