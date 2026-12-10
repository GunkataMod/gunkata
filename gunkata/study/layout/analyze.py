"""Per-enemy staging and per-10-m layout measurements, first-party and ours, on the same grid.

    python3 analyze.py first-party [SCENE ...] [--diff Hard]
    python3 analyze.py ours KEY=ZIP ...

Writes <study>/layout/out/<name>.json.
"""
import json, math, os, sys
from collections import Counter

import numpy as np
from scipy import ndimage

from . import layout_lib as L
from . import grids

OUT = os.path.join(L.STUDY, 'layout', 'out')
FLYERS = {'FlyingBomb'}
WIN = 10.0          # metres of travel per layout window
EYE = 1.6


def cz(z, off):
    return int(math.floor((z - L.Z0) / L.CELL)) - off


def cx(x):
    return int(math.floor((x - L.X0) / L.CELL))


def cy(y):
    return int(math.floor((y - L.Y0) / L.CELL))


def occluded(g, off, eye, target, skip_start=.5, skip_end=.6):
    d = target - eye
    n = np.linalg.norm(d)
    if n < 1e-6:
        return False
    steps = np.arange(skip_start, n - skip_end, .2)
    if not len(steps):
        return False
    pts = eye + np.outer(steps / n, d)
    iz = np.floor((pts[:, 2] - L.Z0) / L.CELL).astype(int) - off
    iy = np.floor((pts[:, 1] - L.Y0) / L.CELL).astype(int)
    ix = np.floor((pts[:, 0] - L.X0) / L.CELL).astype(int)
    ok = (iz >= 0) & (iz < g.shape[0]) & (iy >= 0) & (iy < g.shape[1]) & (ix >= 0) & (ix < g.shape[2])
    return bool(g[iz[ok], iy[ok], ix[ok]].any())


def view_blocked(g, off, eye, foot):
    """Share of three rays (knee, chest, head) blocked."""
    return sum(occluded(g, off, eye, foot + np.array([0, h, 0])) for h in (.6, 1.2, 1.7)) / 3


def support(g, off, foot, own=None, grid=None):
    """Top of what is under the feet: (y, cell) or (None, None)."""
    z, x = cz(foot[2], off), cx(foot[0])
    y_hi, y_lo = cy(foot[1] + .3), cy(foot[1] - 1.25)
    best = None
    for dz in (-1, 0, 1):
        for dx in (-1, 0, 1):
            zz, xx = z + dz, x + dx
            if not (0 <= zz < g.shape[0] and 0 <= xx < g.shape[2]):
                continue
            col = g[zz, max(0, y_lo):max(0, y_hi + 1), xx]
            hits = np.nonzero(col)[0]
            if len(hits):
                yy = max(0, y_lo) + hits[-1]
                if best is None or yy > best[1]:
                    best = (zz, yy, xx)
    if best is None:
        return None, None
    return L.Y0 + best[1] * L.CELL + L.CELL, best


def structure_near(g, off, foot, radius, lo=.4, hi=3.0, exclude_support=None):
    """Horizontal distance to the nearest solid cell between foot+lo and foot+hi, within radius (else None)."""
    z, x = cz(foot[2], off), cx(foot[0])
    r = int(math.ceil(radius / L.CELL))
    ya, yb = max(0, cy(foot[1] + lo)), min(g.shape[1], cy(foot[1] + hi) + 1)
    za, zb = max(0, z - r), min(g.shape[0], z + r + 1)
    xa, xb = max(0, x - r), min(g.shape[2], x + r + 1)
    if za >= zb or xa >= xb or ya >= yb:
        return None
    cnt = g[za:zb, ya:yb, xa:xb].sum(1)
    # only what rises: at least 1 m of vertical surface in the column (a wall, column, crate, parapet), not a floor
    blk = cnt >= 2
    tall = g[za:zb, max(ya, cy(foot[1] + 1.0)):yb, xa:xb].any(1)
    blk &= tall
    hz, hx = np.nonzero(blk)
    if not len(hz):
        return None
    dz = (hz + za - z) * L.CELL
    dx = (hx + xa - x) * L.CELL
    d = np.hypot(dz, dx)
    d = d[d <= radius]
    return float(d.min()) if len(d) else None


def deck(g, off, cell, radius=6.0):
    """The surface an elevated enemy stands on: area (m2), share of the area below it that is filled, whether
    something rises behind or beside it, whether it spans the lane, and its extent."""
    zz, yy, xx = cell
    r = int(radius / L.CELL)
    za, zb = max(0, zz - r), min(g.shape[0], zz + r + 1)
    xa, xb = max(0, xx - r), min(g.shape[2], xx + r + 1)
    band = g[za:zb, max(0, yy - 1):yy + 2, xa:xb].any(1)
    lab, _ = ndimage.label(band)
    me = lab[zz - za, xx - xa]
    comp = lab == me if me else np.zeros_like(band)
    area = float(comp.sum()) * L.CELL * L.CELL
    xs = (np.nonzero(comp)[1] + xa) * L.CELL + L.X0 + L.CELL / 2
    spans = bool(len(xs) and xs.min() < -1.0 and xs.max() > 1.0)
    # what is under the deck within 1.5 m of the feet
    r2 = 3
    zb2, xb2 = slice(max(0, zz - r2), zz + r2 + 1), slice(max(0, xx - r2), xx + r2 + 1)
    below = g[zb2, cy(.4):max(cy(.4), yy - 1), xb2]
    below_share = float(below.any(1).mean()) if below.size else 0.0
    # mass under the whole deck component (filled columns below the deck, not just a pole)
    under = g[za:zb, cy(.4):max(cy(.4), yy - 1), xa:xb].any(1) & comp
    under_share = float(under.sum() / max(1, comp.sum()))
    above = g[zb2 if False else slice(max(0, zz - 5), zz + 6), yy + 2:yy + 8, slice(max(0, xx - 5), xx + 6)]
    backdrop = bool(above.any())
    return {'area': round(area, 2), 'below_share': round(below_share, 2), 'under_share': round(under_share, 2),
            'backdrop': backdrop, 'spans_lane': spans}


def body_of(g, off, cell, half=8.0):
    """The connected solid (above 0.5 m) that holds the support cell, within +-half m: cells, plan area, extents,
    whether it reaches the ground (below 1 m)."""
    zz, yy, xx = cell
    r = int(half / L.CELL)
    za, zb = max(0, zz - r), min(g.shape[0], zz + r + 1)
    xa, xb = max(0, xx - r), min(g.shape[2], xx + r + 1)
    ya, yb = cy(.5) + 1, min(g.shape[1], yy + 16)
    if yy < ya:
        return None
    blk = g[za:zb, ya:yb, xa:xb]
    lab, _ = ndimage.label(blk, structure=np.ones((3, 3, 3)))
    me = lab[zz - za, yy - ya, xx - xa]
    if not me:
        return None
    comp = lab == me
    cz_, cy_, cx_ = np.nonzero(comp)
    plan = comp.any(1)
    gap = None
    if plan.sum() * L.CELL * L.CELL < 6.0:
        other = blk & ~comp
        if other.any():
            dist = ndimage.distance_transform_edt(~other) * L.CELL
            gap = round(float(dist[comp].min()), 2)
    return {'cells': int(comp.sum()), 'plan': round(float(plan.sum()) * L.CELL * L.CELL, 2),
            'dx': round(float(np.ptp(cx_) + 1) * L.CELL, 1), 'dz': round(float(np.ptp(cz_) + 1) * L.CELL, 1),
            'dy': round(float(np.ptp(cy_) + 1) * L.CELL, 1), 'grounded': bool(cy_.min() == 0),
            'above': bool(cy_.max() + ya > yy + 2), 'gap': gap}


def enemy_record(grid, e):
    rec = {'t': round(e['cue'], 3), 'type': e['type'], 'seq': e['seq'], 'col': e['col'], 'row': e['row'],
           'dist': e['dist'], 'A': [round(v, 2) for v in e['A']], 'S': [round(v, 2) for v in e['S']],
           'lead': round(e['lead'], 2), 'noGround': bool(e.get('noGround')), 'noCarve': bool(e.get('noCarve'))}
    A, S = e['A'], e['S']
    ts = e['spawn_t']
    eye_s = np.array([0, EYE, ts * 3.0])
    eye_c = np.array([0, EYE, e['cue'] * 3.0])
    zlo = min(eye_s[2], S[2], A[2]) - 8
    zhi = max(S[2], A[2]) + 8
    g, off, own = grid.window(zlo, zhi, e['cue'])
    # support at the action point
    sy, cell = support(g, off, A)
    rec['support_y'] = None if sy is None else round(sy, 2)
    rec['elevated'] = bool(A[1] >= 1.0)
    if cell is not None and own is not None:
        rec['support_name'] = grid.name_of(own, cell)
    if rec['elevated']:
        if cell is None:
            rec['stand'] = 'none'
        else:
            dk = deck(g, off, cell)
            rec['deck'] = dk
            body = body_of(g, off, cell)
            rec['body'] = body
            name = rec.get('support_name', '')
            big = body is not None and body['plan'] >= 6.0 and max(body['dx'], body['dz']) >= 3.0
            if body is None:
                kind = 'low'
            elif not big:
                if body['gap'] is not None and body['gap'] <= 1.0:
                    kind = 'ledge-slab'       # a small slab against a larger structure: reads as part of it
                else:
                    kind = 'pole-pad' if body['grounded'] else 'floating-pad'
            elif dk['spans_lane'] and abs(A[0]) < 5:
                kind = 'bridge'
            elif body['above']:
                kind = 'facade'           # a ledge, balcony, window or rim with the structure rising past the feet
            else:
                kind = 'top'              # the top of a roof, wall, terrace or tower: open above
            rec['stand'] = kind
            rec['perch_prop'] = name.startswith('Perch')
    else:
        rec['stand'] = 'ground' if (sy is not None and sy < 1.2) else ('none' if sy is None else 'raised-ground')
    # staging at the spawn
    gs, offs, _ = grid.window(zlo, zhi, ts)
    move = A - S
    horiz = float(np.hypot(move[0], move[2]))
    rec['run'] = round(horiz, 2)
    rec['dy'] = round(float(move[1]), 2)
    blocked = view_blocked(gs, offs, eye_s, S)
    rec['hidden_at_spawn'] = round(blocked, 2)
    rec['near_spawn'] = structure_near(gs, offs, S, 4.0)
    rec['near_action'] = structure_near(g, off, A, 4.0)
    # framed: solid within 2 m on two opposite sides, or behind and above
    fr = 0
    for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        hit = False
        for s in np.arange(.5, 2.01, .5):
            p = S + np.array([dx * s, 1.0, dz * s])
            iz, iy, ix = cz(p[2], offs), cy(p[1]), cx(p[0])
            if 0 <= iz < gs.shape[0] and 0 <= iy < gs.shape[1] and 0 <= ix < gs.shape[2] and gs[iz, iy, ix]:
                hit = True
                break
        fr += hit
    lintel = False
    iz, ix = cz(S[2], offs), cx(S[0])
    if 0 <= iz < gs.shape[0] and 0 <= ix < gs.shape[2]:
        lintel = bool(gs[iz, cy(S[1] + 2.0):cy(S[1] + 4.0), ix].any())
    rec['framed'] = fr
    rec['lintel'] = lintel
    # emergence: how far along its path before it is first seen
    emerge = 0.0
    if blocked >= .67 and e['lead'] > 0:
        emerge = None
        prev = S
        dist = 0.0
        for i in range(1, 25):
            t = ts + e['lead'] * i / 24
            p = L.enemy_at(e, t)
            dist += float(np.linalg.norm(p - prev))
            prev = p
            gg, oo, _ = grid.window(zlo, zhi, t) if grid.kind == 'ours' else (gs, offs, None)
            if view_blocked(gg, oo, np.array([0, EYE, t * 3.0]), p) < .67:
                emerge = round(dist, 2)
                rec['emerge_t'] = round(t - ts, 2)
                break
    rec['emerge'] = emerge
    # body clearance along the path
    pts = L.path(e, 16)
    clear = []
    inside = 0
    for p in pts:
        c = structure_near(g, off, p, 2.0, lo=.5, hi=1.7)
        clear.append(2.5 if c is None else c)
        iz, ix = cz(p[2], off), cx(p[0])
        if 0 <= iz < g.shape[0] and 0 <= ix < g.shape[2] and g[iz, cy(p[1] + .6):cy(p[1] + 1.6), ix].any():
            inside += 1
    rec['path_clear'] = round(min(clear), 2) if clear else None
    rec['path_inside'] = inside
    # staging label
    if e['type'] in FLYERS:
        lab = 'flyer'
    elif blocked >= .67:
        if rec['dy'] < -1.5:
            lab = 'hidden-drop'
        elif rec['dy'] > 1.0:
            lab = 'hidden-rise'
        elif horiz > .75:
            lab = 'hidden-run'
        else:
            lab = 'hidden-pop'
    else:
        if rec['dy'] < -1.5:
            lab = 'drop'
        elif rec['dy'] > 1.0:
            lab = 'rise'
        elif fr >= 2 and lintel:
            lab = 'doorway'
        elif rec['near_spawn'] is not None and rec['near_spawn'] <= 2.0:
            lab = 'by-structure'
        elif rec['near_spawn'] is not None and rec['near_spawn'] <= 4.0:
            lab = 'near-structure'
        else:
            lab = 'open'
        if lab in ('by-structure', 'near-structure', 'open') and horiz > .75:
            lab = lab + '+run'
    rec['staging'] = lab
    return rec


def windows(grid, duration):
    """Per 10 m of travel: side fill, lane clearance, roof, floor beside the lane, heights."""
    out = []
    end = duration * 3.0
    solid = grid.solid
    if grid.kind == 'ours':
        solid = grid.solid      # static only, for the layout signature
    xs = (np.arange(solid.shape[2]) + .5) * L.CELL + L.X0
    ys = (np.arange(solid.shape[1]) + .5) * L.CELL + L.Y0
    body = (ys > .75) & (ys < 15)
    for z in np.arange(0, end, WIN):
        a, b = cz(z, 0), cz(z + WIN, 0)
        blk = solid[a:b]
        if not len(blk):
            break
        colfill = blk[:, body, :].any(1)        # [z, x] structure above 0.75 m
        rec = {'z': z, 't': round(z / 3.0, 2)}
        for name, sel in (('L', xs < 0), ('R', xs > 0)):
            ax = np.abs(xs)
            for n in (6, 9, 12):
                rec[f'fill{n}{name}'] = round(float(colfill[:, sel & (ax > 1.5) & (ax <= n)].mean()), 3)
            # nearest structure at body height (0.75-3 m) per z, median
            bodyband = blk[:, (ys > .75) & (ys < 3), :][:, :, sel].any(1)
            dist = []
            for row in bodyband:
                hit = ax[sel][row]
                hit = hit[hit > 1.0]
                dist.append(hit.min() if len(hit) else 16.0)
            rec[f'clear{name}'] = round(float(np.median(dist)), 2)
            # tallest within 12 m
            sub = blk[:, :, sel & (ax > 1.5) & (ax <= 12)]
            hy = np.nonzero(sub.any((0, 2)))[0]
            rec[f'top{name}'] = round(float(ys[hy.max()]), 1) if len(hy) else None
            # floor beside the lane
            fl = blk[:, (ys > -1.0) & (ys < .6), :][:, :, sel & (ax > 2) & (ax <= 6)].any(1)
            rec[f'floor{name}'] = round(float(fl.mean()), 2)
        lane = (np.abs(xs) < 1.5)
        rec['roof'] = round(float(blk[:, (ys > 2.6) & (ys < 15), :][:, :, lane].any((1, 2)).mean()), 2)
        rec['fill9'] = round((rec['fill9L'] + rec['fill9R']) / 2, 3)
        rec['fill6'] = round((rec['fill6L'] + rec['fill6R']) / 2, 3)
        rec['fill12'] = round((rec['fill12L'] + rec['fill12R']) / 2, 3)
        # distinct height levels on the sides (terracing): number of distinct top heights in 1 m bins
        tops = []
        for name, sel in (('L', xs < -1.5), ('R', xs > 1.5)):
            sub = blk[:, :, sel & (np.abs(xs) <= 12)]
            col = sub.any(0)        # [y, x]
            for xi in range(col.shape[1]):
                h = np.nonzero(col[:, xi] & (ys > .75))[0]
                if len(h):
                    tops.append(round(ys[h.max()]))
        rec['levels'] = len(set(tops))
        if getattr(grid, 'far', None) is not None:
            fz = int(z - L.Z0)
            far = grid.far[fz:fz + int(WIN)]
            fx = np.arange(far.shape[1]) - 48
            sky = far[:, np.abs(fx) >= 16]
            rec['horizon'] = round(float(sky.max()), 1) if sky.size and sky.max() > -50 else None
        out.append(rec)
    return out


def place_label(w):
    l, r = w['clearL'], w['clearR']
    fl, fr = w['fill9L'], w['fill9R']
    wall_l, wall_r = l <= 7 or fl > .25, r <= 7 or fr > .25
    if w['roof'] >= .5 and wall_l and wall_r:
        return 'interior'
    if w['floorL'] < .3 and w['floorR'] < .3:
        base = 'causeway'
    elif wall_l and wall_r:
        base = 'street'
    elif wall_l or wall_r:
        base = 'edge'
    else:
        base = 'open'
    if w['roof'] >= .5:
        base += '+roofed'
    return base


def places(ws, min_len=2):
    labs = [place_label(w) for w in ws]
    # smooth: a run shorter than min_len windows joins its predecessor
    runs = []
    for i, lab in enumerate(labs):
        if runs and runs[-1][0] == lab:
            runs[-1][2] = i
        else:
            runs.append([lab, i, i])
    merged = []
    for r in runs:
        if merged and (r[2] - r[1] + 1) < min_len:
            merged[-1][2] = r[2]
        elif merged and merged[-1][0] == r[0]:
            merged[-1][2] = r[2]
        else:
            merged.append(r)
    return labs, [{'label': lab, 'start': ws[a]['t'], 'end': round(ws[b]['t'] + WIN / 3, 2)} for lab, a, b in merged]


def sections(features_path):
    """Section boundaries (seconds) from 4-bar loudness and kick changes in a features file."""
    if not features_path or not os.path.exists(features_path):
        return []
    f = json.load(open(features_path))
    bars = f['bars']
    loud = np.array([b['loud_db']['mix'] for b in bars], float)
    kick = np.array([min(1, b['onset_count'].get('kick', 0)) for b in bars], float)
    times = [b['time'] for b in bars]
    out, last = [], -99
    for i in range(4, len(bars) - 3):
        d = abs(loud[i:i + 4].mean() - loud[i - 4:i].mean())
        k = abs(kick[i:i + 4].mean() - kick[i - 4:i].mean())
        if (d >= 3.0 or k >= .5) and i - last >= 4:
            out.append(times[i])
            last = i
    return out


def obstacle_records(grid, obstacles):
    out = []
    for o in obstacles:
        z = o['z']
        g, off, _ = grid.window(z - 3, z + 3, o['t'])
        iz = cz(z, off)
        if not (0 <= iz < g.shape[0]):
            continue
        band = g[max(0, iz - 2):iz + 3]
        xs = (np.arange(g.shape[2]) + .5) * L.CELL + L.X0
        ys = (np.arange(g.shape[1]) + .5) * L.CELL + L.Y0
        body = band[:, (ys > .5) & (ys < 2.2), :].any((0, 1))
        left = xs[(xs < -1.2) & body]
        right = xs[(xs > 1.2) & body]
        cl = float(-left.max()) if len(left) else 16.0
        cr = float(right.min()) if len(right) else 16.0
        over = band[:, (ys > 2.4) & (ys < 7), :][:, :, np.abs(xs) < 1.5].any()
        out.append({'t': round(o['t'], 3), 'type': o['type'], 'placement': o['placement'],
                    'clearL': round(cl, 2), 'clearR': round(cr, 2), 'over': bool(over),
                    'gate': bool(cl <= 3 and cr <= 3), 'arch': bool(over and cl <= 4 and cr <= 4)})
    return out


def summarise(enemies, ws, places_, obst, secs, duration):
    s = {}
    n = len(enemies)
    s['enemies'] = n
    el = [e for e in enemies if e['elevated'] and e['type'] not in FLYERS]
    s['elevated'] = len(el)
    s['elevated_share'] = round(len(el) / max(1, n), 3)
    s['stand'] = dict(Counter(e.get('stand') for e in el))
    s['staging'] = dict(Counter(e['staging'] for e in enemies))
    nonfly = [e for e in enemies if e['type'] not in FLYERS]
    s['hidden_at_spawn_share'] = round(sum(e['hidden_at_spawn'] >= .67 for e in nonfly) / max(1, len(nonfly)), 3)
    s['open_spawn_share'] = round(sum(e['staging'].startswith('open') for e in nonfly) / max(1, len(nonfly)), 3)
    s['near_spawn_median'] = float(np.median([e['near_spawn'] if e['near_spawn'] is not None else 4.5 for e in nonfly])) if nonfly else None
    em = [e['emerge'] for e in nonfly if e['emerge'] not in (None, 0.0)]
    s['emerge_median'] = round(float(np.median(em)), 2) if em else None
    s['path_inside_share'] = round(sum(e['path_inside'] > 0 for e in nonfly if e['run'] > .75) /
                                   max(1, sum(e['run'] > .75 for e in nonfly)), 3)
    f9 = [w['fill9'] for w in ws]
    s['fill9_median'] = round(float(np.median(f9)), 3) if f9 else None
    s['fill9_p10'] = round(float(np.percentile(f9, 10)), 3) if f9 else None
    s['fill6_median'] = round(float(np.median([w['fill6'] for w in ws])), 3) if ws else None
    s['clear_median'] = round(float(np.median([min(w['clearL'], w['clearR']) for w in ws])), 2) if ws else None
    s['roof_share'] = round(float(np.mean([w['roof'] >= .5 for w in ws])), 3) if ws else None
    s['levels_median'] = float(np.median([w['levels'] for w in ws])) if ws else None
    tops = [max([v for v in (w['topL'], w['topR']) if v is not None], default=0) for w in ws]
    s['top_median'] = float(np.median(tops)) if tops else None
    s['top_max'] = float(max(tops)) if tops else None
    s['top_max_t'] = ws[int(np.argmax(tops))]['t'] if tops else None
    hz = [w.get('horizon') for w in ws if w.get('horizon') is not None]
    s['horizon_share_8m'] = round(sum(h >= 8 for h in hz) / max(1, len(ws)), 3)
    s['places'] = len(places_)
    s['place_len_median_s'] = round(float(np.median([p['end'] - p['start'] for p in places_])), 1) if places_ else None
    s['place_labels'] = dict(Counter(p['label'] for p in places_))
    # place changes at section boundaries
    changes = [p['start'] for p in places_[1:]]
    if secs and changes:
        hit = sum(any(abs(c - b) <= 6.7 for c in changes) for b in secs)
        s['sections'] = len(secs)
        s['section_with_place_change'] = round(hit / len(secs), 3)
        rng = np.random.default_rng(0)
        base = []
        for _ in range(200):
            rb = rng.uniform(0, duration, len(secs))
            base.append(sum(any(abs(c - b) <= 6.7 for c in changes) for b in rb) / len(secs))
        s['section_change_chance'] = round(float(np.mean(base)), 3)
    # barren: windows under a fixed fill threshold, longest run in seconds
    s['obstacles'] = len(obst)
    if obst:
        s['obst_gate_share'] = round(sum(o['gate'] for o in obst) / len(obst), 3)
        s['obst_arch_share'] = round(sum(o['arch'] for o in obst) / len(obst), 3)
        s['obst_over_share'] = round(sum(o['over'] for o in obst) / len(obst), 3)
        s['obst_side_clear_median'] = round(float(np.median([min(o['clearL'], o['clearR']) for o in obst])), 2)
    return s


def run_one(name, grid, enemies, obstacles, duration, features=None):
    recs = [enemy_record(grid, e) for e in enemies]
    ws = windows(grid, duration)
    labs, pl = places(ws)
    for w, lab in zip(ws, labs):
        w['label'] = lab
    obst = obstacle_records(grid, obstacles)
    secs = sections(features)
    summ = summarise(recs, ws, pl, obst, secs, duration)
    out = {'name': name, 'duration': duration, 'summary': summ, 'places': pl, 'sections': secs,
           'windows': ws, 'enemies': recs, 'obstacles': obst}
    os.makedirs(OUT, exist_ok=True)
    json.dump(out, open(os.path.join(OUT, name + '.json'), 'w'), default=float)
    return out


def main():
    mode = sys.argv[1]
    if mode == 'first-party':
        diff = 'Hard'
        args = [a for a in sys.argv[2:] if not a.startswith('--')]
        if '--diff' in sys.argv:
            diff = sys.argv[sys.argv.index('--diff') + 1]
            args = [a for a in args if a != diff]
        scenes = args or L.playable()
        for sc in scenes:
            ch = L.load_chart(sc, diff)
            grid = grids.FirstPartyGrid(sc, diff)
            en = L.enemies_of(ch)
            out = run_one(f'{sc}_{diff}', grid, en, L.obstacles_of(ch), ch['meta']['songLength'],
                          os.path.join(L.STUDY, 'features', sc + '.json'))
            s = out['summary']
            print(sc, s['enemies'], s['elevated'], s['stand'], s['open_spawn_share'], s['fill9_median'], s['places'],
                  flush=True)
    else:
        for arg in sys.argv[2:]:
            key, path = arg.split('=', 1)
            grid = grids.OursGrid(path)
            out = run_one('ours_' + key, grid, grid.enemies(), grid.obstacles(), grid.scene.duration,
                          os.path.join(L.STUDY, 'features', 'ours', key + '.json'))
            s = out['summary']
            print(key, s['enemies'], s['elevated'], s['stand'], s['open_spawn_share'], s['fill9_median'], s['places'],
                  flush=True)


if __name__ == '__main__':
    main()
