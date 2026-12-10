"""Enemy <-> place, on the layout study's 0.5 m occupancy grids (first-party: the decoded GeoSet of each of the 43 Hard
levels; ours: a built ZIP voxelised the same way by the study's grids.OursGrid, moving props posed at the moment).
placegate.py uses its helpers (gaps, behind) on a built ZIP's grid.

Per enemy, where it APPEARS (path start) and where it is DUE:
  gapL, gapR   metres to the first solid cell to its left/right at body height (feet + 0.5..1.7 m), up to 8 m (None = none)
  opening      both gaps <= 2.5 m (it stands in a slot/doorway/between columns <= 5 m wide); width = gapL + gapR
  beside       exactly one gap <= 2 m (at a wall, corner or column)
  behind       metres from the enemy to the first solid cell along the player's sight line continued past its chest
               (up to 30 m; None = open sky / void / beyond)
  near         the pack's staging.near_spawn / near_action (nearest thing >= 1 m tall within 4 m), hidden_at_spawn, stand
Lane, per 4 m of travel: first solid left and right of x = 0 at 0.75-2.5 m height (median over the slab, cap 16 m),
overhead cover over |x| <= 1 between 2.6 and 15 m.
"""
import json, math, sys
from pathlib import Path
import numpy as np
from . import fplib as F
from gunkata.study.layout import layout_lib as L, grids

C = L.CELL


def ix(x): return int(math.floor((x - L.X0) / C))
def iy(y): return int(math.floor((y - L.Y0) / C))


def solid_at(g, off, p):
    z = int(math.floor((p[2] - L.Z0) / C)) - off
    y, x = iy(p[1]), ix(p[0])
    return 0 <= z < g.shape[0] and 0 <= y < g.shape[1] and 0 <= x < g.shape[2] and bool(g[z, y, x])


def gaps(g, off, P):
    out = []
    for sgn in (-1, 1):
        hit = None
        for s in np.arange(0.5, 8.01, 0.5):
            if any(solid_at(g, off, (P[0] + sgn * s, P[1] + h, P[2])) for h in (0.6, 1.1, 1.6)):
                hit = float(s); break
        out.append(hit)
    return out


def behind(g, off, eye, P):
    chest = np.array([P[0], P[1] + 1.2, P[2]])
    d = chest - eye; n = np.linalg.norm(d)
    if n < 1e-6: return None
    u = d / n
    for s in np.arange(0.75, 30.01, 0.25):
        if solid_at(g, off, chest + u * s):
            return float(s)
    return None


def run(name):
    chart = F.load_chart(name)
    ours = name in F.OURS
    grid = grids.FirstPartyGrid(name)
    recs = []
    for e in chart['events']:
        if e['kind'] == 'obstacle' or not e.get('path') or e['kind'] == 'bomb':
            continue
        p0 = np.array(e['path'][0][1:], float); t0 = e['path'][0][0]
        pd = F.pos_at(e['path'], e['t_due']); td = e['t_due']
        r = {'id': e['id'], 'arrival': e['arrival'], 'hits': e['hits'], 't_due': td, 't_appear': e['t_appear'],
             'x_due': e['x_due'], 'y_due': e['y_due'], 'ahead_due': e['ahead_due'], 'run_m': e.get('run_m'),
             'stand': e['staging'].get('stand'), 'staging': e['staging'].get('staging'), 'hidden': e['staging'].get('hidden_at_spawn'),
             'near_spawn': e['staging'].get('near_spawn'), 'near_action': e['staging'].get('near_action'),
             'emerge': e['staging'].get('emerge'), 'ahead_spawn': float(p0[2] - 3 * t0)}
        for lab, P, t in (('s', p0, t0), ('d', pd, td)):
            g, off, _ = grid.window(min(P[2], 3 * t) - 4, P[2] + 34, t)
            gl, gr = gaps(g, off, P)
            r[f'gapL_{lab}'], r[f'gapR_{lab}'] = gl, gr
            r[f'behind_{lab}'] = behind(g, off, np.array([0, 1.65, 3 * t]), P)
        recs.append(r)
    # lane
    solid = grid.solid
    xs = (np.arange(solid.shape[2]) + .5) * C + L.X0
    y0, y1 = iy(0.75), iy(2.5) + 1
    r0, r1 = iy(2.6), iy(15.0)
    x_l, x_r = ix(-1.0), ix(1.0) + 1
    body = solid[:, y0:y1, :].any(1)                      # [z, x]
    lane = []
    zend = chart['duration'] * 3
    cx0 = ix(0.0)
    for z in np.arange(0, zend, 4.0):
        a = int((z - L.Z0) / C); b = int((z + 4 - L.Z0) / C)
        if b > body.shape[0]: break
        L_, R_ = [], []
        for k in range(a, b):
            row = body[k]
            right = np.nonzero(row[cx0:])[0]; left = np.nonzero(row[:cx0][::-1])[0]
            R_.append(min(16.0, (right[0] + .5) * C) if len(right) else 16.0)
            L_.append(min(16.0, (left[0] + .5) * C) if len(left) else 16.0)
        roof = float(solid[a:b, r0:r1, x_l:x_r].any(axis=(1, 2)).mean())
        lane.append({'z': float(z), 't': float(z / 3), 'L': float(np.median(L_)), 'R': float(np.median(R_)), 'roof': roof})
    json.dump({'name': name, 'enemies': recs, 'lane': lane, 'duration': chart['duration']}, open(Path(F.HERE) / 'place' / f'{name}.json', 'w'), default=float)
    print(name, len(recs), len(lane), flush=True)


if __name__ == '__main__':
    names = sys.argv[1:]
    if names == ['all43']:
        names = [p.stem for p in sorted(((F.SC.OUT or F.SC.default_dir()) / 'pack').glob('*.json')) if json.load(open(p)).get('origin') == 'builtin']
    for n in names:
        try: run(n)
        except Exception:
            import traceback; traceback.print_exc(); print('FAILED', n, flush=True)
