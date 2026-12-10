"""Eyes for the virtual player: what a person on the rail can actually see, sample by sample.

    python3 -m gunkata.body.eyes ZIP PACK.json [--json OUT.json] [--honest-shots OUT.json]

Additive to skeleton.py: skeleton.analyse() is not changed. This module reads its result (the head track and each
target's action time) and the level's real geometry (the repo's tools/preview_scene.Scene, imported, never edited),
and answers, for every target:

  t_first50     first time the enemy is >= HALF of its body points visible (within FOG m ahead)
  seen_s        seconds of continuous >= HALF visibility right before the skeleton's action time (t_act)
  frac_act      share of body points visible at t_act (either eye; glass counted transparent)
  ang_deg       apparent height of the whole body at t_act (degrees)
  flag          UNSEEN (seen_s < 0.25 or frac_act < 0.5), LATE (seen_s < 0.45), TINY (ang_deg < TINY_DEG), '' (fine)
  blocker       what stops the rays in the last READ s before t_act (a scenery part, a shell, a game obstacle)
  glass         the same judgement with see-through materials counted OPAQUE ('flag_glass_opaque'), and with the
                game's collider boxes drawn solid as the desk video draws them without --pane-obstacles
                ('flag_video'): the difference is what relies on glass, or is a drawing artefact
  body_appear,   the body share (tools/check_sightlines.body_measure, the same function and points that check uses):
  body_due,     15 points over the enemy's width and height seen from one upright eye on the lane, at a pop-in's
  body_flag     appearance and when due. MUST FIX under half when due; WARN under 70 % when due or half at
                appearance (a visible head is not a visible enemy: docs/lessons/mistakes.md)
  t_shot_honest when an honest player takes it: t_act if not UNSEEN; else t_clear + REACT if that is before the enemy
                passes (t_gone); else None (a miss)

A built-in level's world comes from a local study (`python3 -m gunkata study`, layout/tris): gunkata/gates/fplib.fp_world.

Hooks
  World(zip)                                         the geometry, cached per level (build once)
  look(world, chart, res=None) -> report              the per-target table above (res = skeleton.analyse(chart))
  attach(res, report) -> res                          adds res['eyes'] and per-target 'eyes_*' keys (no key changed)
  honest_shots(report) -> {id: t or None}             the shot times the video tool should draw
  scene_keys(world, chart) -> {id: (row time, index)} the preview Scene's (beat_data row time, target index) per id
  spots(world, t_due, arrival, ...) -> (ok, rejected) placement query for the generator (see its docstring)
"""
import argparse
import json
import math
from collections import Counter, defaultdict
from functools import lru_cache
from pathlib import Path

import numpy as np

from tools import preview_scene as PS
from tools.check_sightlines import POP_IN, body_findings, body_measure, identity
from tools.target_pose import target_position
from . import skeleton as S
from . import pack

SPEED = 3.0
EYE = 1.65            # standing eye height (the repo's tools use 1.65; the skeleton's own drop is added to it)
IPD = 0.064
FOG = 26.0            # m ahead: further than this is lost in the haze (preview's haze 1-exp(-(z/17)^2) = 86 % at 24 m;
                      # first-party charts make turrets at 21 m; 17 m cut those as unseen: tuned 2026-12-05)
DT = 0.05             # s between samples
HALF = 0.5            # share of body points that counts as "seen"
READ = 0.45           # s of clear sight a person needs before the shot (owner/brief)
GAP = 0.30            # s: a dropout this short (a pillar sweeping past the head) does not break sight: a person keeps
                      # tracking a target through it (tuned 2026-12-05 on first-party pillar slaloms)
SHOT_TOL = 0.15       # s: the shot may land this far either side of the beat; the best moment in it is judged
TOL = \
    0.03            # s: sampling tolerance (first-party pop-ins appear one beat, 0.47 s at 128 bpm, before their beat)
REACT = 0.25          # s from first clear sight to an honest shot (skeleton's SEE)
UNSEEN_S = 0.25
TINY_DEG = 3.0        # whole-body apparent height below this is hard to read (a 1.8 m figure at ~34 m; bombs 1.2)
TINY_BOMB = 1.2
SLICE = 16.0
CHUNK = 1_500_000     # ray x triangle pairs per numpy batch

# body points relative to the feet: (sideways, up). Sideways is across the line of sight.
BODY = {
    'humanoid': [(0, 1.65), (0, 1.30), (0, 0.95), (-0.22, 1.25), (0.22, 1.25)],
    'heavy':    [(0, 1.85), (0, 1.45), (0, 1.05), (-0.30, 1.40), (0.30, 1.40)],
    'bomb':     [(0, 0.0), (-0.18, 0.0), (0.18, 0.0), (0, 0.18), (0, -0.18)],
    'rider':    [(0, 1.95), (0, 1.45), (0, 0.75), (-0.45, 0.9), (0.45, 0.9)],
}
HEIGHT = {'humanoid': 1.8, 'heavy': 2.0, 'bomb': 0.45, 'rider': 2.1}


def shape_of(etype):
    return {'ChuckNorris': 'heavy', 'FlyingBomb': 'bomb', 'Mounted Enemy': 'rider'}.get(etype, 'humanoid')


def is_obstacle(name):
    return name.startswith(('Shell', 'Obstacle'))


# ================================================================================================ the world
class World:
    """Triangles of a level, split into opaque and see-through, in 16 m slices, with the preview's draw windows.
    Build once per level; every query reuses it."""

    def __init__(self, zip_path=None):
        self.kind = 'ours'
        self.scene = None
        self.tri = np.zeros((0, 3, 3), np.float32)
        if zip_path is None:
            return
        sc = PS.Scene(zip_path, encounters=True)
        self.scene = sc
        tris, names, glass, place = [], [], [], []
        self.names = []
        self.windows = []          # per placement id: (prop_z or None, windows)
        def add(faces, name, g, pid):
            if not faces.size:
                return
            k = len(self.names)
            self.names.append(name)
            tris.append(faces.astype(np.float32))
            names.append(np.full(len(faces), k))
            glass.append(np.full(len(faces), g))
            place.append(np.full(len(faces), pid))
        for faces, material, name in sc.world:
            add(np.asarray(faces), name, bool(PS.see_through(material)), -1)
        self.moving_places = []
        for name, center, transform, node, scripts, windows in sc.placements:
            if scripts:
                continue
            pid = len(self.windows)
            self.windows.append((float(center[2]), list(windows)))
            for faces, material in PS.transformed(node, transform, {}):
                add(np.asarray(faces), name, bool(PS.see_through(material)), pid)
        self.has_shells = any(n.startswith('Shell') for n, *_ in sc.placements)
        # the game's own obstacles at collider size: opaque when no shell stands round them (a stock build); the
        # desk-video variant draws them always (that is what preview_scene does without --pane-obstacles)
        coll = []
        for row in sc.beat_data:
            z = float(row['time']) * SPEED + .5
            for o in (*row.get('obstacles', ()), *row.get('dynamicObstacles', ())):
                for lo, hi in PS.Scene.collider_boxes(o, z):
                    coll.append((np.asarray(PS.Scene._box(lo, hi), np.float32), 'Obstacle' + o['type']))
        self._finish(tris, names, glass, place, coll)
        self.has_moving = any(s for *_, s, _ in sc.placements)

    def _finish(self, tris, names, glass, place, coll):
        # the game's obstacles: opaque in a level without shells; flagged 'collider' for the video variant
        ctris, cnames = [], []
        for faces, name in coll:
            if name not in self.names:
                self.names.append(name)
            ctris.append(faces)
            cnames.append(np.full(len(faces), self.names.index(name)))
        self.tri = np.concatenate(tris) if tris else np.zeros((0, 3, 3), np.float32)
        self.name = np.concatenate(names) if names else np.zeros(0, int)
        self.glass = np.concatenate(glass) if glass else np.zeros(0, bool)
        self.place = np.concatenate(place) if place else np.zeros(0, int)
        n0 = len(self.tri)
        if ctris:
            self.tri = np.concatenate([self.tri] + ctris)
            self.name = np.concatenate([self.name] + cnames)
            self.glass = np.concatenate([self.glass, np.zeros(len(self.tri) - n0, bool)])
            self.place = np.concatenate([self.place, np.full(len(self.tri) - n0, -1)])
        self.collider = np.zeros(len(self.tri), bool)
        self.collider[n0:] = True
        self.lo = self.tri.min(1)
        self.hi = self.tri.max(1)
        self.cells = defaultdict(list)
        for i in range(len(self.tri)):
            for c in range(int(math.floor(self.lo[i, 2] / SLICE)), int(math.floor(self.hi[i, 2] / SLICE)) + 1):
                self.cells[c].append(i)
        self.cells = {k: np.array(v) for k, v in self.cells.items()}

    def _nid(self, name):
        if not hasattr(self, '_ids'):
            self._ids = {n: i for i, n in enumerate(self.names)}
        if name not in self._ids:
            self._ids[name] = len(self.names)
            self.names.append(name)
        return self._ids[name]

    @lru_cache(maxsize=4096)
    def _active_places(self, view_slice):
        """Placements drawn while the eye is in this 16 m slice (the preview's windows and 225 m reach)."""
        vz = view_slice * SLICE
        return np.array([abs(pz - vz) <= 225 + SLICE and any(lo <= view_slice <= hi for lo, hi in win)
                         for pz, win in self.windows] + [True], bool)   # last entry: place -1 (always)

    @lru_cache(maxsize=2048)
    def _moving(self, stamp):
        """Moving props posed at a tenth-of-a-second stamp: (tris, name ids, glass)."""
        if not self.has_moving:
            return None
        sc = self.scene
        view_slice = math.floor(stamp * SPEED / 16)
        tris, nm, gl = [], [], []
        for name, center, transform, node, scripts, windows in sc.placements:
            if not scripts or not any(lo <= view_slice <= hi for lo, hi in windows):
                continue
            ch = PS.tween_values(scripts, sc.events, stamp)
            for faces, material in PS.transformed(node, transform, ch):
                faces = np.asarray(faces)
                if not faces.size:
                    continue
                tris.append(faces.astype(np.float32))
                nm.append(np.full(len(faces), self._nid(name)))
                gl.append(np.full(len(faces), bool(PS.see_through(material))))
        if not tris:
            return None
        return np.concatenate(tris), np.concatenate(nm), np.concatenate(gl)

    def cast(self, origins, ends, ats, *, colliders=None, exact=False):
        """Rays origins[i] -> ends[i] at times ats[i]. Returns (opaque, glass): name id of the nearest opaque hit or
        -1, and of the nearest see-through hit (any, before the end) or -1. colliders: None = the game's obstacles
        are solid only in a level without shells (as in the game); True = always solid, as in the desk video.
        exact: pose moving props at each ray's own time, not the nearest tenth of a second (the body share does, as
        tools/check_sightlines.py does)."""
        R = len(origins)
        op = np.full(R, -1)
        op_d = np.full(R, np.inf)
        gl = np.full(R, -1)
        if R == 0:
            return op, gl
        use_coll = (not self.has_shells) if colliders is None else colliders
        vz = ats * SPEED
        slices = np.floor(vz / SLICE).astype(int)
        for s in np.unique(slices):
            ri = np.nonzero(slices == s)[0]
            o, e = origins[ri], ends[ri]
            blo = np.minimum(o, e).min(0) - 0.02
            bhi = np.maximum(o, e).max(0) + 0.02
            cand = [self.cells.get(c) for c in range(int(math.floor(blo[2] / SLICE)), \
                int(math.floor(bhi[2] / SLICE)) + 1)]
            cand = [c for c in cand if c is not None]
            if cand:
                idx = np.unique(np.concatenate(cand))
                keep = np.all(self.lo[idx] <= bhi, 1) & np.all(self.hi[idx] >= blo, 1)
                idx = idx[keep]
                if self.windows:
                    act = self._active_places(int(s))
                    idx = idx[act[self.place[idx]]]
                if not use_coll:
                    idx = idx[~self.collider[idx]]
                T = self.tri[idx]
                NM = self.name[idx]
                GL = self.glass[idx]
            else:
                T = np.zeros((0, 3, 3), np.float32)
                NM = np.zeros(0, int)
                GL = np.zeros(0, bool)
            # moving props, per tenth-of-a-second stamp of these rays
            stamps = ats[ri] if exact else np.round(ats[ri] * 10) / 10
            groups = [(T, NM, GL, ri)] if not self.has_moving else []
            if self.has_moving:
                for st in np.unique(stamps):
                    rj = ri[stamps == st]
                    m = self._moving(float(st))
                    if m is None:
                        groups.append((T, NM, GL, rj))
                    else:
                        mt, mn, mg = m
                        o2, e2 = origins[rj], ends[rj]
                        lo2 = np.minimum(o2, e2).min(0) - .02
                        hi2 = np.maximum(o2, e2).max(0) + .02
                        k = np.all(mt.min(1) <= hi2, 1) & np.all(mt.max(1) >= lo2, 1)
                        groups.append((np.concatenate([T, mt[k]]), np.concatenate([NM, mn[k]]), \
                            np.concatenate([GL, mg[k]]), rj))
            for T2, NM2, GL2, rj in groups:
                if not len(T2):
                    continue
                d_op, n_op, n_gl = _mt(origins[rj], ends[rj], T2, NM2, GL2)
                op[rj] = n_op
                op_d[rj] = d_op
                gl[rj] = n_gl
        return op, gl


def _mt(o, e, T, NM, GL, margin=0.02):
    """Moller-Trumbore on the ray/triangle pairs whose boxes overlap. Returns nearest opaque distance and name, and a
    see-through name (nearest) where a pane lies on the ray before any opaque hit."""
    R = len(o)
    d = e - o
    L = np.linalg.norm(d, axis=1)
    u = d / np.maximum(L, 1e-9)[:, None]
    rlo = np.minimum(o, e) - 1e-6
    rhi = np.maximum(o, e) + 1e-6
    tlo = T.min(1)
    thi = T.max(1)
    best = np.full(R, np.inf)
    bname = np.full(R, -1)
    gbest = np.full(R, np.inf)
    gname = np.full(R, -1)
    step = max(1, CHUNK // max(1, len(T)))
    for a in range(0, R, step):
        m = np.all(tlo[None] <= rhi[a:a + step, None], -1) & np.all(thi[None] >= rlo[a:a + step, None], -1)
        ri, ti = np.nonzero(m)
        if not len(ri):
            continue
        ri = ri + a
        v0 = T[ti, 0].astype(np.float64)
        e1 = (T[ti, 1] - T[ti, 0]).astype(np.float64)
        e2 = (T[ti, 2] - T[ti, 0]).astype(np.float64)
        uu = u[ri]
        oo = o[ri]
        h = np.cross(uu, e2)
        det = (e1 * h).sum(-1)
        ok = np.abs(det) > 1e-9
        inv = np.where(ok, 1.0 / np.where(ok, det, 1.0), 0.0)
        s = oo - v0
        bu = (s * h).sum(-1) * inv
        q = np.cross(s, e1)
        bv = (uu * q).sum(-1) * inv
        t = (e2 * q).sum(-1) * inv
        hit = ok & (bu >= -1e-7) & (bv >= -1e-7) & (bu + bv <= 1 + 1e-7) & (t > margin) & (t < L[ri] - margin)
        for want, bd, bn in ((~GL[ti], best, bname), (GL[ti], gbest, gname)):
            k = hit & want
            if not k.any():
                continue
            r2, t2, n2 = ri[k], t[k], NM[ti[k]]
            order = np.lexsort((t2, r2))
            r2, t2, n2 = r2[order], t2[order], n2[order]
            first = np.r_[True, r2[1:] != r2[:-1]]
            r2, t2, n2 = r2[first], t2[first], n2[first]
            better = t2 < bd[r2]
            bd[r2[better]] = t2[better]
            bn[r2[better]] = n2[better]
    gname = np.where(gbest < best, gname, -1)
    return best, bname, gname


# ================================================================================================ positions
def pos_at(path, t):
    a = np.asarray(path, float)
    if len(a) == 1:
        return a[0, 1:].copy()
    return np.array([np.interp(t, a[:, 0], a[:, i]) for i in (1, 2, 3)])


def head_at(res, t):
    """The skeleton's head (sideways, drop) at time t, from its 0.05 s trace."""
    tr = res['trace']
    i = t / tr['dt']
    x = np.interp(i, np.arange(len(tr['x'])), tr['x'])
    y = np.interp(i, np.arange(len(tr['y'])), tr['y'])
    return float(x), float(y)


def points_for(shape, foot, eye):
    """World body points of a figure with its feet at `foot`, sideways measured across the line of sight."""
    look = foot[[0, 2]] - eye[[0, 2]]
    n = np.linalg.norm(look)
    side = np.array([look[1], -look[0]]) / n if n > 1e-6 else np.array([1.0, 0.0])
    return np.array([[foot[0] + sx * side[0], foot[1] + up, foot[2] + sx * side[1]] for sx, up in BODY[shape]])


# ================================================================================================ judging targets
VIDEO_HALF_X, VIDEO_HALF_Y = 47.0, 31.0     # preview_scene's video camera: fov 94 across an 800 x 450 frame, no pitch


def video_eye(world, t):
    """Where preview_scene's camera is at t (its own lean and squat, Scene.player), or the upright eye."""
    if world.scene is not None:
        lean, h = world.scene.player(t, EYE)
        return np.array([lean, h, SPEED * t])
    return np.array([0.0, EYE, SPEED * t])


def in_frame(eye, p):
    dz = p[2] - eye[2]
    if dz <= 0.12:
        return False
    return (math.degrees(math.atan2(abs(p[0] - eye[0]), dz)) <= VIDEO_HALF_X and
            math.degrees(math.atan2(abs(p[1] - eye[1]), dz)) <= VIDEO_HALF_Y)


def _sample(world, events_t, res, variants=True):
    """events_t: list of (id, path, shape, t0, t1). Visibility time series per id at DT.
    vis   the skeleton's two eyes, glass see-through, the game's obstacles as the game shows them (the truth we model)
    visg  the same eyes with see-through materials OPAQUE (how much relies on glass)
    visv  preview_scene's video camera: its eye (Scene.player), the game's colliders drawn SOLID (as without
          --pane-obstacles), glass see-through, and only points inside its 94 x 62 degree frame"""
    O, E, Tm, owner = [], [], [], []
    VO, VE, VT, vown = [], [], [], []
    meta = {}
    for tid, path, shape, t0, t1 in events_t:
        ts = np.arange(t0, t1 + 1e-6, DT)
        rows = []
        for t in ts:
            hx, hy = head_at(res, t) if res is not None else (0.0, 0.0)
            foot = pos_at(path, t)
            ahead = foot[2] - SPEED * t
            eyes = [np.array([hx + s * IPD / 2, EYE + hy, SPEED * t]) for s in (-1, 1)]
            pts = points_for(shape, foot, eyes[0] * .5 + eyes[1] * .5)
            infog = 0.3 < ahead <= FOG
            r = len(rows)
            rows.append((t, ahead, infog, foot, eyes, pts))
            if infog:
                for ei, eye in enumerate(eyes):
                    for pi, p in enumerate(pts):
                        O.append(eye)
                        E.append(p)
                        Tm.append(t)
                        owner.append((tid, r, ei, pi))
                if variants:
                    ve = video_eye(world, t)
                    for pi, p in enumerate(pts):
                        if in_frame(ve, p):
                            VO.append(ve)
                            VE.append(p)
                            VT.append(t)
                            vown.append((tid, r, pi))
        meta[tid] = rows
    arr = lambda x: np.array(x) if x else np.zeros((0, 3))
    op, gl = world.cast(arr(O), arr(E), np.array(Tm))
    opv, _ = world.cast(arr(VO), arr(VE), np.array(VT), colliders=True) if variants else (np.zeros(0, int), None)
    out = {}
    for tid, rows in meta.items():
        n = len(rows)
        npts = len(rows[0][5]) if rows else 5
        out[tid] = {'rows': rows, 'vis': np.zeros((n, 2, npts), bool), 'visg': np.zeros((n, 2, npts), bool),
                    'visv': np.zeros((n, 1, npts), bool), 'block': [[None] * npts for _ in range(n)],
                    'vin': np.zeros((n, npts), bool), 'vblock': [[None] * npts for _ in range(n)]}
    for k, (tid, r, ei, pi) in enumerate(owner):
        d = out[tid]
        o, g = op[k], gl[k]
        d['vis'][r, ei, pi] = o < 0
        d['visg'][r, ei, pi] = o < 0 and g < 0
        if o >= 0:
            d['block'][r][pi] = world.names[o]
        elif g >= 0 and d['block'][r][pi] is None:
            d['block'][r][pi] = 'glass:' + world.names[g]
    for k, (tid, r, pi) in enumerate(vown):
        out[tid]['visv'][r, 0, pi] = opv[k] < 0
        out[tid]['vin'][r, pi] = True
        if opv[k] >= 0:
            out[tid]['vblock'][r][pi] = world.names[opv[k]]
    for tid, d in out.items():
        for key in ('vis', 'visg', 'visv'):
            d['f_' + key] = d[key].any(1).mean(1) if len(d[key]) else np.zeros(0)   # either eye sees the point
    return out


def _judge_series(ts, frac, t_act):
    """(see below) seen is measured from the first sample of the clear run to t_act itself."""
    return _judge_series0(ts, frac, t_act)


def _bridge(ok, n):
    """Fill runs of False no longer than n samples that have True on both sides."""
    ok = ok.copy()
    i = 0
    while i < len(ok):
        if not ok[i]:
            j = i
            while j < len(ok) and not ok[j]:
                j += 1
            if i > 0 and j < len(ok) and j - i <= n:
                ok[i:j] = True
            i = j
        else:
            i += 1
    return ok


def _judge_series0(ts, frac, t_act):
    """first >= HALF time, the continuous run ending at t_act, the fraction at t_act, the clear-run start after t_act.
    Sight carries through dropouts of GAP s or less; the fraction is the best within SHOT_TOL of t_act."""
    if len(ts):
        k = int(round(SHOT_TOL / DT))
        i0 = int(np.clip(math.floor((t_act - ts[0]) / DT + 1e-6), 0, len(ts) - 1))
        lo, hi = max(0, i0 - k), min(len(ts), i0 + k + 1)
        j = lo + int(np.argmax(frac[lo:hi]))
        if frac[j] > frac[i0] + 1e-9:
            t_act = float(ts[j])          # the best moment within the shot's tolerance
    ok = _bridge(frac >= HALF, int(round(GAP / DT)))
    first = float(ts[np.argmax(ok)]) if ok.any() else None
    i_act = int(np.clip(math.floor((t_act - ts[0]) / DT + 1e-6), 0, len(ts) - 1)) if len(ts) else 0
    f_act = float(frac[i_act]) if len(ts) else 0.0
    seen = 0.0
    if len(ts) and ok[i_act]:
        j = i_act
        while j - 1 >= 0 and ok[j - 1]:
            j -= 1
        seen = float(t_act - ts[j])
    # first moment from t_act on that starts a clear run
    t_clear = None
    for j in range(i_act, len(ts)):
        if ok[j]:
            t_clear = float(ts[j])
            break
    if ok[i_act] if len(ts) else False:
        t_clear = float(t_act) - seen
    return first, seen, f_act, t_clear


def _flag(seen, f_act, ang, shape):
    if f_act < HALF or seen < UNSEEN_S - TOL:
        return 'UNSEEN'
    if seen < READ - TOL:
        return 'LATE'
    if ang < (TINY_BOMB if shape == 'bomb' else TINY_DEG):
        return 'TINY'
    return ''


def _t_judge(t, e, written=None):
    """The moment a target is judged at: a shot at the beat the chart wrote it for (t_due, or for our builds the
    time chartkit wrote the token on, which for a drop (__RobotLand) is whole beats after it lands: the pack's t_due
    for drops is the landing); the skeleton may shoot earlier to beat its fire, which is its own choice. A whip or
    strike is judged at its contact (t_act)."""
    if t['how'] == 'shoot' and e.get('t_due') is not None:
        w = (written or {}).get(t['id'])
        return max(float(e['t_due']), w) if w is not None else float(e['t_due'])
    return float(t['t_act'])


def written_times(world, chart):
    """{pack id: time the token was written on} for one of our builds (check_sightlines.identity), else {}."""
    if world.scene is None:
        return {}
    tempo = float(world.scene.level.get('tempo') or 120)
    rows = {(round(float(r['time']), 4), i): tg for r in world.scene.beat_data for i, tg in enumerate(r['targets'])}
    out = {}
    for tid, (at, i) in scene_keys(world, chart).items():
        tg = rows.get((round(at, 4), i))
        if tg is not None:
            out[tid] = float(identity(tg, at, tempo)['written'])
    return out


def look(world, chart, res=None, *, ids=None):
    """Per-target eyes report for a pack chart on a World. res: skeleton.analyse(chart) (made if None)."""
    if res is None:
        res = S.analyse(chart)
    ev = {e['id']: e for e in chart['events'] if e['kind'] != 'obstacle'}
    written = written_times(world, chart)
    work = []
    for t in res['targets']:
        if ids and t['id'] not in ids:
            continue
        e = ev[t['id']]
        path = e.get('path') or [[e['t_due'], e.get('x_due') or 0, e.get('y_due') or 0, SPEED * \
            e['t_due'] + (e.get('ahead_due') or 0)]]
        t0 = max(e.get('t_appear') or path[0][0], 0.0)
        gone = t['w']['t_gone']
        tj = _t_judge(t, e, written)
        t1 = min(max(tj, t0) + 2.5, gone)
        t1 = max(t1, tj, t['t_act'])
        work.append((t['id'], path, shape_of(t['etype']), t0, t1))
    ser = _sample(world, work, res)
    rep = []
    tmap = {t['id']: t for t in res['targets']}
    grid = S.Grid(chart)
    for tid, path, shape, t0, t1 in work:
        t = tmap[tid]
        e = ev[tid]
        d = ser[tid]
        ts = np.array([r[0] for r in d['rows']])
        t_skel = float(t['t_act'])
        t_act = _t_judge(t, e, written)          # the judged moment (named t_act in the report for the table)
        row = {'id': tid, 'at': grid.label(t_act), 't_act': round(t_act, 3), 't_skeleton': \
            round(t_skel, 3), 't_due': e.get('t_due'), 'how': t['how'],
               'etype': t['etype'], 'hits': t['hits'], 'arrival': e.get('arrival'), 'seq': e.get('seq'),
               'x': e.get('x_due'), 'y': e.get('y_due'), 'ahead': e.get('ahead_due'), 't_appear': e.get('t_appear')}
        for key, fk in (('', 'f_vis'), ('_glass_opaque', 'f_visg'), ('_video', 'f_visv')):
            first, seen, f_act, t_clear = _judge_series(ts, d[fk], t_act)
            i_act = int(np.clip(math.floor((t_act - ts[0]) / DT + 1e-6), 0, len(ts) - 1))
            r_ = d['rows'][i_act]
            dist = float(np.linalg.norm(r_[3] + [0, HEIGHT[shape] / 2, 0] - (r_[4][0] + r_[4][1]) / 2))
            ang = math.degrees(2 * math.atan2(HEIGHT[shape] / 2, max(dist, 0.3)))
            fl = _flag(seen, f_act, ang, shape)
            row['flag' + key] = fl
            row['frac' + key] = round(f_act, 2)
            row['seen_s' + key] = round(seen, 2)
            if key == '':
                row['t_first50'] = None if first is None else round(first, 2)
                row['ang_deg'] = round(ang, 1)
                row['dist_m'] = round(dist, 1)
                row['t_clear'] = t_clear
                # the honest player: it acts at the skeleton's moment only if it has seen the target REACT s by then
                gone = t['w']['t_gone']
                _, seen_k, f_k, clear_k = _judge_series(ts, d[fk], t_skel)
                if f_k >= HALF and seen_k >= REACT - TOL:
                    row['t_shot_honest'] = round(t_skel, 3)
                    row['honest'] = 'on time'
                elif clear_k is not None and clear_k + REACT <= gone:
                    row['t_shot_honest'] = round(max(t_skel, clear_k + REACT), 3)
                    row['honest'] = 'late' if row['t_shot_honest'] > t_act + TOL else 'on time'
                else:
                    row['t_shot_honest'] = None
                    row['honest'] = 'miss'
        # what blocks it: rays stopped in the READ s before t_act (glass named separately)
        cnt = Counter()
        for (tt, ahead, infog, *_), bl in zip(d['rows'], d['block']):
            if t_act - READ - 1e-6 <= tt <= t_act + 1e-6 and infog:
                for b in bl:
                    if b:
                        cnt[b] += 1
        if not any(r[2] for r in d['rows'] if t_act - READ - 1e-6 <= r[0] <= t_act + 1e-6):
            cnt['(beyond the fog)'] += 1
        row['blockers'] = cnt.most_common(3)
        vc = Counter()
        vout = 0
        for (tt, ahead, infog, *_), bl, vin in zip(d['rows'], d['vblock'], d['vin']):
            if t_act - READ - 1e-6 <= tt <= t_act + 1e-6 and infog:
                vout += int((~vin).sum())
                for b in bl:
                    if b:
                        vc['collider box' if b.startswith('Obstacle') else b] += 1
        if vout:
            vc['outside the video frame'] = vout
        row['video_hidden_by'] = vc.most_common(2)
        opq = [(b, n) for b, n in cnt.most_common() if not b.startswith('glass:')]
        row['blocker'] = opq[0][0] if opq else (cnt.most_common(1)[0][0] if cnt else '')
        row['blocker_kind'] = ('' if not row['blocker'] else 'glass' if row['blocker'].startswith('glass:') else
                               'fog' if row['blocker'].startswith('(') else
                               'obstacle' if is_obstacle(row['blocker']) else 'scenery')
        rep.append(row)
    _body(world, ev, written, rep)
    rep.sort(key=lambda r: r['t_act'])
    tot = Counter(r['flag'] for r in rep)
    totg = Counter(r['flag_glass_opaque'] for r in rep)
    totv = Counter(r['flag_video'] for r in rep)
    glass_only = [r['id'] for r in rep if r['flag'] in ('', 'TINY') and r['flag_glass_opaque'] in ('UNSEEN', 'LATE')]
    video_only = [r['id'] for r in rep if r['flag'] in ('', 'TINY') and r['flag_video'] in ('UNSEEN', 'LATE')]
    summary = {'targets': len(rep), 'UNSEEN': tot['UNSEEN'], 'LATE': tot['LATE'], 'TINY': tot['TINY'],
               'glass_opaque': {k: totg[k] for k in ('UNSEEN', 'LATE', 'TINY')},
               'video': {k: totv[k] for k in ('UNSEEN', 'LATE', 'TINY')},
               'relies_on_glass': glass_only, 'video_artefact': video_only,
               'body_must_fix': sum(r['body_flag'] == 'MUST FIX' for r in rep),
               'body_warn': sum(r['body_flag'] == 'WARN' for r in rep),
               'honest_late': sum(r['honest'] == 'late' for r in rep), 'honest_miss': sum(r['honest'] \
                   == 'miss' for r in rep),
               'constants': {'EYE': EYE, 'FOG': FOG, 'DT': DT, 'HALF': HALF, 'READ': READ, 'REACT': REACT,
                             'UNSEEN_S': UNSEEN_S, 'TINY_DEG': TINY_DEG, 'TINY_BOMB': TINY_BOMB}}
    return {'summary': summary, 'targets': rep}


def _body(world, ev, written, rep):
    """The body share (tools/check_sightlines.body_measure, the one definition both checks use) of every target in
    `rep`, from the upright eye on the lane: at a pop-in's appearance (its cue) and when due (the time the token was
    written on, else t_due), where it stands then. Adds body_appear, body_due (0-1, or None), body_flag ('MUST FIX',
    'WARN', 'acceptable' or '') and body_text to each row."""
    def cast(origins, ends, times):
        return [world.names[i] if i >= 0 else None for i in world.cast(origins, ends, times, exact=True)[0]]

    # Where it stands, exactly as check_sightlines places it (the pack's path is rounded to the centimetre).
    exact = {}
    if world.scene is not None:
        rows = {(round(float(row['time']), 4), i): tg for row in world.scene.beat_data
                for i, tg in enumerate(row['targets'])}
        for tid, (at, i) in scene_keys(world, {'events': [ev[r['id']] for r in rep]}).items():
            tg = rows.get((round(at, 4), i))
            if tg is not None:
                exact[tid] = target_position(tg, at)[0]
    items, slots = [], []
    for r in rep:
        e = ev[r['id']]
        cue = float(e.get('t_cue') if e.get('t_cue') is not None else e.get('t_appear') or 0)
        due = max(cue, float(written.get(r['id'], e.get('t_due') or cue)))
        if world.scene is not None:
            due = min(due, float(world.scene.duration))
        path = e.get('path') or [[due, e.get('x_due') or 0, e.get('y_due') or 0, SPEED * due + (e.get('ahead_due') or 0)]]
        moments = ([('appear', cue)] if str(e.get('seq') or '').startswith(POP_IN) and due - cue > 1e-6 else [])
        for key, t in moments + [('due', due)]:
            items.append((r['etype'], exact[r['id']] if r['id'] in exact else pos_at(path, t), t))
            slots.append((r, key))
    measured = body_measure(cast, items, EYE) if items else []
    found = defaultdict(dict)
    for (r, key), m in zip(slots, measured):
        found[id(r)][key] = m
    for r in rep:
        m = found[id(r)]
        verdicts = body_findings(m.get('appear'), m.get('due'))
        kinds = [v for v, _ in verdicts]
        r['body_appear'] = m['appear']['share'] if 'appear' in m else None
        r['body_due'] = m['due']['share'] if 'due' in m else None
        r['body_flag'] = next((k for k in ('MUST FIX', 'WARN', 'acceptable') if k in kinds), '')
        r['body_text'] = '; '.join(text for _, text in verdicts)


# ================================================================================================ hooks
def honest_shots(report):
    """{target id: honest shot time, or None for a miss}. The video tool draws a target until this time (not its
    beat) and the kill there; a None is drawn as a miss (the enemy runs past)."""
    return {r['id']: r['t_shot_honest'] for r in report['targets']}


def attach(res, report):
    """Add the eyes to a skeleton result without changing a key it has: res['eyes'] (summary, with 'hard_faults' =
    UNSEEN count, which the scorer counts as hard faults) and per target 'eyes_flag', 'eyes_seen_s', 'eyes_frac',
    'eyes_blocker', 't_shot_honest'."""
    by = {r['id']: r for r in report['targets']}
    for t in res['targets']:
        r = by.get(t['id'])
        if r is None:
            continue
        t['eyes_flag'] = r['flag']
        t['eyes_seen_s'] = r['seen_s']
        t['eyes_frac'] = r['frac']
        t['eyes_blocker'] = r['blocker']
        t['t_shot_honest'] = r['t_shot_honest']
    res['eyes'] = dict(report['summary'], hard_faults=report['summary']['UNSEEN'],
                       faults=[{'id': r['id'], 'at': r['at'], 't': r['t_act'], 'flag': r['flag'], \
                           'blocker': r['blocker']}
                               for r in report['targets'] if r['flag'] in ('UNSEEN', 'LATE')])
    return res


def scene_keys(world, chart):
    """{pack id: (beat_data row time, target index)} in the preview Scene, matched by cue time and position."""
    rows = [(float(r['time']), i, tg) for r in world.scene.beat_data for i, tg in enumerate(r['targets'])]
    out = {}
    for e in chart['events']:
        if e['kind'] == 'obstacle':
            continue
        end = np.array(e['path'][-1][1:]) if e.get('path') else None
        best = None
        for at, i, tg in rows:
            if abs(at - e['t_cue']) > 0.02:
                continue
            p = target_position(tg, at)[0]
            dd = float(np.linalg.norm(p - end)) if end is not None else 0
            if best is None or dd < best[0]:
                best = (dd, at, i)
        if best:
            out[e['id']] = (best[1], best[2])
    return out


# ================================================================================================ placement query
RUN = {'pop': None, 'stand': None, 'run': (0.0, 5.0, \
    1.25)}   # (dx, dz, seconds): the default run-in comes 5 m down the lane


def spots(world, t_due, arrival='pop', *, xs=(-6.0, -4.4, -3.0, -1.5, 0.0, 1.5, 3.0, 4.4, 6.0), heights=(0.0, 4.0),
          aheads=(6.0, 9.0, 12.0, 15.0), pop_lead=0.75, run=None, head=(0.0, 0.0), shape='humanoid', cap=2.0, step=0.1):
    """Where an enemy due at t_due can stand so the player sees it in time, BEFORE it is placed.

    world     World(zip) of the level as built (cache it: build once per level, ~1 s)
    arrival   'pop' (appears pop_lead s before t_due and stands), 'stand' (stands from t_due - cap), or 'run'
              (runs in: run=(dx, dz, seconds) is where it starts relative to its spot and how long the run takes;
              default 5 m straight down the lane over 1.25 s)
    xs, heights, aheads   the candidate grid: sideways x (m), feet height (m), metres ahead of the player at t_due
    head      the player's head (sideways, drop) to look from (the skeleton's at t_due, if known)
    Returns (ok, rejected). ok: dicts {x, y, ahead, arrival, seen_s, frac, ang_deg} sorted by seen_s then size,
    only those with seen_s >= READ and frac >= HALF at t_due. rejected: the others, each with 'blocker'.
    seen_s is capped at `cap` (looking back from t_due in `step` s; it stops at the first moment under HALF)."""
    if run is None and arrival == 'run':
        run = RUN['run']
    t_start = {'pop': t_due - pop_lead, 'stand': t_due - cap, 'run': t_due - (run[2] if run else 0)}[arrival]
    ts = np.arange(t_due, max(t_start, t_due - cap) - 1e-6, -step)
    cands = [(x, y, a) for x in xs for y in heights for a in aheads]
    O, E, T, own = [], [], [], []
    for ci, (x, y, a) in enumerate(cands):
        spot = np.array([x, y, SPEED * t_due + a])
        for k, t in enumerate(ts):
            if arrival == 'run' and run:
                f = max(0.0, (t_due - t) / run[2])
                foot = spot + np.array([run[0], 0, run[1]]) * min(f, 1.0)
            else:
                foot = spot
            eye = np.array([head[0], EYE + head[1], SPEED * t])
            if not (0.3 < foot[2] - eye[2] <= FOG):
                own.append((ci, k, -1, None))
                continue
            for pi, p in enumerate(points_for(shape, foot, eye)):
                O.append(eye)
                E.append(p)
                T.append(t)
                own.append((ci, k, pi, len(O) - 1))
    op, gl = world.cast(np.array(O) if O else np.zeros((0, 3)), np.array(E) if E else np.zeros((0, 3)), np.array(T))
    npts = len(BODY[shape])
    vis = np.zeros((len(cands), len(ts), npts), bool)
    fog = np.zeros((len(cands), len(ts)), bool)
    blk = [Counter() for _ in cands]
    for ci, k, pi, ri in own:
        if pi < 0:
            fog[ci, k] = True
            continue
        vis[ci, k, pi] = op[ri] < 0
        if op[ri] >= 0:
            blk[ci][world.names[op[ri]]] += 1
    ok, bad = [], []
    for ci, (x, y, a) in enumerate(cands):
        frac = vis[ci].mean(1)
        good = frac >= HALF
        if good[0]:
            good = _bridge(good, int(round(GAP / step)))     # a pillar sweeping past does not end sight
        n = int(np.argmin(good)) if not good.all() else len(ts)
        seen = (n - 1) * step if n > 0 else 0.0
        if n == len(ts) and arrival in ('pop', 'run'):
            seen = t_due - t_start        # visible from the moment it exists
        dist = math.hypot(math.hypot(x - head[0], a), y + HEIGHT[shape] / 2 - EYE)
        ang = math.degrees(2 * math.atan2(HEIGHT[shape] / 2, dist))
        d = {'x': x, 'y': y, 'ahead': a, 'arrival': arrival, 'seen_s': round(min(seen, cap), 2),
             'frac': round(float(frac[0]), 2), 'ang_deg': round(ang, 1)}
        if d['frac'] >= HALF and d['seen_s'] >= READ:
            ok.append(d)
        else:
            d['blocker'] = blk[ci].most_common(1)[0][0] if blk[ci] else ('(beyond the fog)' if fog[ci].any() else '')
            d['why'] = 'under half visible at its beat' if d['frac'] < HALF else f"seen only {d['seen_s']} s"
            bad.append(d)
    ok.sort(key=lambda d: (-d['seen_s'], -d['ang_deg']))
    return ok, bad


# ================================================================================================ CLI
def _body_cell(r):
    if r.get('body_due') is None:
        return '-'
    shares = ('%.2f/' % r['body_appear'] if r.get('body_appear') is not None else '-/') + '%.2f' % r['body_due']
    return shares + (' ' + r['body_flag'] if r.get('body_flag') in ('MUST FIX', 'WARN') else '')


def table_md(rep, grid=None, limit=None):
    out = ['| bar:beat | time s | who | how | where (x, height, ahead) | flag | visible at beat | seen s | '
           'blocks it | glass/opaque | video draws | body (appear/due) |',
           '|---|---|---|---|---|---|---|---|---|---|---|---|']
    rows = [r for r in rep['targets'] if r['flag'] or r['flag_glass_opaque'] or r['flag_video'] in ('UNSEEN', 'LATE')
            or r.get('body_flag') in ('MUST FIX', 'WARN')]
    for r in rows[:limit]:
        who = f"{r['etype']} {r['hits']}h {r['arrival']}"
        kind = r['blocker_kind'] or '-'
        out.append(f"| {r['at']} | {r['t_act']:.2f} | {who} | {r['how']} | {r['x']}, {r['y']}, {r['ahead']} | "
                   f"{r['flag'] or '(ok)'} | {r['frac']:.2f} | {r['seen_s']:.2f} | {r['blocker'] or '-'} | {kind} | "
                   f"{r['flag_video'] or 'ok'} ({r['frac_video']:.2f}) | {_body_cell(r)} |")
    return '\n'.join(out)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('zip')
    ap.add_argument('pack', nargs='?', help='pack JSON; defaults to converting the ZIP')
    ap.add_argument('--json')
    ap.add_argument('--md')
    ap.add_argument('--song-map', help='song map JSON from hear map')
    ap.add_argument('--honest-shots')
    args = ap.parse_args()
    world = World(args.zip)
    from gunkata.hear.song_map import load_map
    music = load_map(args.song_map) if args.song_map else None
    chart = pack.load(args.pack) if args.pack else pack.from_zip(args.zip, music=music)
    rep = look(world, chart)
    if args.json:
        Path(args.json).write_text(json.dumps(rep, indent=1, default=lambda o: o.item()))
    if args.md:
        Path(args.md).write_text(table_md(rep) + '\n')
    if args.honest_shots:
        data = {'honest': honest_shots(rep), 'keys': scene_keys(world, chart)}
        Path(args.honest_shots).write_text(json.dumps(data, indent=1))
    print(json.dumps(rep['summary'], indent=1))
    print(table_md(rep))


if __name__ == '__main__':
    main()
