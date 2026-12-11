#!/usr/bin/env python3
"""Turn a choreography recording into body events on the song's timeline.

    python3 tools/motion_events.py local-scenes/motion/song/20261210-213000.json
    python3 tools/motion_events.py LOG.json --bpm 120 --offset 0.17 --downbeat 0 --gun-hand right

Reads a log written by the recorder (tools/motion_recorder.html, served by
tools/motion_server.py) and writes, next to it unless --out-dir is given:

  <log>.events.csv   every event: lean, duck, rise, punch, sweep, snap, rest, mark
  <log>.bars.csv     the body score per bar (needs a beat grid: from the log or --bpm)
  <log>.bars.md      the same, readable
  <log>.png          the tracks against the beat grid, with the events drawn on

The lane frame is set from the countdown before the song (or the first two
seconds): the head's median place is the lane centre, its median heading is
forward, its median height is standing height. Lateral is positive to the
right, ahead is positive forward, yaw is positive to the right.

numpy and Pillow only. Thresholds are first guesses, not calibrated on play:
every one is a command-line option.
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import sys
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

RATE = 100.0  # Hz, the uniform rate the tracks are resampled to


# ---------------------------------------------------------------- loading

def load_log(path) -> dict:
    data = json.loads(Path(path).read_text())
    if data.get("format") != "gunkata-motion/1":
        raise ValueError(f"{path}: not a gunkata-motion/1 log")
    return data


def table(log: dict) -> dict:
    cols = log["columns"]
    arr = np.array([[np.nan if v is None else float(v) for v in r] for r in log["rows"]],
                   dtype=float).reshape(-1, len(cols))
    return {c: arr[:, i] for i, c in enumerate(cols)}


def quat_rotate(q: np.ndarray, v) -> np.ndarray:
    """Rotate vector v by quaternions q (N x 4, x y z w)."""
    v = np.asarray(v, dtype=float)
    x, y, z, w = q[:, 0], q[:, 1], q[:, 2], q[:, 3]
    vx, vy, vz = v
    # t = 2 * cross(q.xyz, v); v' = v + w t + cross(q.xyz, t)
    tx = 2 * (y * vz - z * vy)
    ty = 2 * (z * vx - x * vz)
    tz = 2 * (x * vy - y * vx)
    return np.stack([vx + w * tx + (y * tz - z * ty),
                     vy + w * ty + (z * tx - x * tz),
                     vz + w * tz + (x * ty - y * tx)], axis=1)


def heading(q: np.ndarray) -> np.ndarray:
    """Yaw of the -z axis in radians, WebXR sense (positive turns left)."""
    f = quat_rotate(q, (0.0, 0.0, -1.0))
    return np.arctan2(-f[:, 0], -f[:, 2])


@dataclass
class Frame:
    """The lane frame: centre (x, z), forward yaw, standing head height."""
    cx: float
    cz: float
    yaw: float
    stand: float
    source: str

    def pos(self, x, y, z):
        dx, dz = x - self.cx, z - self.cz
        c, s = math.cos(self.yaw), math.sin(self.yaw)
        xr = dx * c - dz * s
        zr = dx * s + dz * c
        return xr, y, -zr          # lateral (right +), height, ahead (+)

    def vec(self, v):
        c, s = math.cos(self.yaw), math.sin(self.yaw)
        xr = v[:, 0] * c - v[:, 2] * s
        zr = v[:, 0] * s + v[:, 2] * c
        return np.stack([xr, v[:, 1], -zr], axis=1)


def lane_frame(tab: dict, take: int) -> Frame:
    t, tk, pz = tab["t"], tab["take"], tab["paused"]
    ok = (tk == take) & (pz == 0) & np.isfinite(tab["hx"])
    cal = ok & (t < 0) & (t >= -3.0)
    source = "countdown"
    if cal.sum() < 10:
        cal = ok & (t >= 0) & (t < 2.0)
        source = "first two seconds"
    if cal.sum() < 3:
        cal = ok
        source = "whole take"
    q = np.stack([tab[k][cal] for k in ("hqx", "hqy", "hqz", "hqw")], axis=1)
    h = heading(q)
    yaw = math.atan2(float(np.mean(np.sin(h))), float(np.mean(np.cos(h))))
    return Frame(float(np.median(tab["hx"][cal])), float(np.median(tab["hz"][cal])), yaw,
                 float(np.median(tab["hy"][cal])), source)


@dataclass
class Tracks:
    t: np.ndarray
    head: np.ndarray                     # N x 3 lane frame
    hands: dict = field(default_factory=dict)   # 'l'/'r' -> N x 3 grip (or aim) position
    aim_yaw: dict = field(default_factory=dict)  # 'l'/'r' -> degrees, right +
    aim_pitch: dict = field(default_factory=dict)
    frame: Frame = None
    take: int = 0


def _interp(tu, ts, v):
    ok = np.isfinite(v)
    if ok.sum() < 2:
        return np.full_like(tu, np.nan)
    out = np.interp(tu, ts[ok], v[ok])
    # leave gaps longer than 0.25 s as nan
    tok = ts[ok]
    idx = np.searchsorted(tok, tu)
    lo = tok[np.clip(idx - 1, 0, len(tok) - 1)]
    hi = tok[np.clip(idx, 0, len(tok) - 1)]
    out[(hi - lo) > 0.25] = np.nan
    return out


def smooth(v: np.ndarray, n: int = 5) -> np.ndarray:
    if n <= 1:
        return v
    k = np.ones(n)
    good = np.isfinite(v)
    num = np.convolve(np.where(good, v, 0.0), k, mode="same")
    den = np.convolve(good.astype(float), k, mode="same")
    with np.errstate(invalid="ignore", divide="ignore"):
        out = num / den
    out[~good] = np.nan
    return out


def build_tracks(log: dict, take: int | None = None) -> Tracks:
    tab = table(log)
    takes = sorted({int(x) for x in tab["take"][np.isfinite(tab["take"])]})
    if not takes:
        raise ValueError("the log has no frames")
    if take is None:
        # the last take that reached the song
        reached = [k for k in takes if np.any((tab["take"] == k) & (tab["t"] >= 0))]
        take = reached[-1] if reached else takes[-1]
    frame = lane_frame(tab, take)
    sel = (tab["take"] == take) & (tab["paused"] == 0) & (tab["t"] >= 0)
    ts = tab["t"][sel]
    order = np.argsort(ts, kind="stable")
    ts = ts[order]
    keep = np.concatenate([[True], np.diff(ts) > 1e-6])
    idx = np.nonzero(sel)[0][order][keep]
    ts = ts[keep]
    if len(ts) < 2:
        raise ValueError("fewer than two frames in the song")
    tu = np.arange(ts[0], ts[-1], 1.0 / RATE)

    def col(name):
        return tab[name][idx]

    def resampled(x, y, z):
        lx, ly, lz = frame.pos(col(x), col(y), col(z))
        return np.stack([smooth(_interp(tu, ts, a)) for a in (lx, ly, lz)], axis=1)

    tr = Tracks(t=tu, head=resampled("hx", "hy", "hz"), frame=frame, take=take)
    for s in ("l", "r"):
        g = s + "g"
        a = s + "a"
        use = g if np.isfinite(col(g + "x")).sum() >= 2 else a
        tr.hands[s] = resampled(use + "x", use + "y", use + "z")
        q = np.stack([col(a + k) for k in ("qx", "qy", "qz", "qw")], axis=1)
        good = np.all(np.isfinite(q), axis=1)
        yaw = np.full(len(ts), np.nan)
        pitch = np.full(len(ts), np.nan)
        if good.any():
            f = frame.vec(quat_rotate(q[good], (0.0, 0.0, -1.0)))
            yaw[good] = np.degrees(np.unwrap(np.arctan2(f[:, 0], f[:, 2])))
            pitch[good] = np.degrees(np.arcsin(np.clip(f[:, 1], -1, 1)))
        tr.aim_yaw[s] = smooth(_interp(tu, ts, yaw))
        tr.aim_pitch[s] = smooth(_interp(tu, ts, pitch))
    return tr


# ---------------------------------------------------------------- events

@dataclass
class Event:
    kind: str
    t: float
    side: str = ""
    amplitude: float = float("nan")
    unit: str = ""
    duration: float = float("nan")
    start: float = float("nan")
    end: float = float("nan")
    detail: str = ""


def segments(mask: np.ndarray, t: np.ndarray, min_dur: float, merge_gap: float):
    """(i0, i1) index ranges (inclusive) where mask holds, gaps merged."""
    m = np.asarray(mask, dtype=bool)
    if not m.any():
        return []
    d = np.diff(np.concatenate([[0], m.astype(int), [0]]))
    starts, ends = np.nonzero(d == 1)[0], np.nonzero(d == -1)[0] - 1
    segs = []
    for a, b in zip(starts, ends):
        if segs and t[a] - t[segs[-1][1]] <= merge_gap:
            segs[-1] = (segs[-1][0], b)
        else:
            segs.append((a, b))
    return [(a, b) for a, b in segs if t[b] - t[a] >= min_dur]


def peaks(v: np.ndarray, t: np.ndarray, thr: float, sep: float):
    """Indices of local maxima above thr, at least sep seconds apart (largest first)."""
    v2 = np.where(np.isfinite(v), v, -np.inf)
    cand = np.nonzero((v2[1:-1] >= thr) & (v2[1:-1] >= v2[:-2]) & (v2[1:-1] > v2[2:]))[0] + 1
    chosen = []
    for i in sorted(cand, key=lambda i: -v2[i]):
        if all(abs(t[i] - t[j]) >= sep for j in chosen):
            chosen.append(i)
    return sorted(chosen)


def velocity(x: np.ndarray, t: np.ndarray) -> np.ndarray:
    return np.gradient(x, t, axis=0)


@dataclass
class Params:
    lean: float = 0.12        # m off the lane centre
    lean_min: float = 0.15    # s
    duck: float = 0.15        # m below standing height
    duck_min: float = 0.12    # s
    punch_speed: float = 1.6  # m/s, hand relative to head
    punch_reach: float = 0.15  # m travelled into the stroke
    punch_sep: float = 0.25   # s
    snap_rate: float = 250.0  # deg/s
    sweep_rate: float = 40.0  # deg/s
    sweep_travel: float = 20.0  # deg
    rest_head: float = 0.10   # m/s
    rest_hand: float = 0.25   # m/s
    rest_min: float = 1.0     # s
    gun_hand: str = "r"


def _dir_label(v):
    lat, up, ahead = v
    comps = {"right": lat, "left": -lat, "up": up, "down": -up, "forward": ahead, "back": -ahead}
    return max(comps, key=comps.get)


def find_events(tr: Tracks, log: dict, p: Params = Params()) -> list[Event]:
    t, ev = tr.t, []
    lat, hy = tr.head[:, 0], tr.head[:, 1]

    for a, b in segments(np.abs(lat) > p.lean, t, p.lean_min, 0.12):
        seg = lat[a:b + 1]
        i = a + int(np.nanargmax(np.abs(seg)))
        ev.append(Event("lean", t[i], "left" if lat[i] < 0 else "right", abs(lat[i]), "m",
                        t[b] - t[a], t[a], t[b]))

    depth = tr.frame.stand - hy
    vy = velocity(hy, t)
    for a, b in segments(depth > p.duck, t, p.duck_min, 0.1):
        i = a + int(np.nanargmax(depth[a:b + 1]))
        ev.append(Event("duck", t[i], "", depth[i], "m", t[b] - t[a], t[a], t[b]))
        j1 = min(len(t) - 1, b + int(0.3 * RATE))
        if j1 > i:
            k = i + int(np.nanargmax(vy[i:j1 + 1]))
            if vy[k] > 0.2:
                ev.append(Event("rise", t[k], "", vy[k], "m/s", detail=f"out of the duck at {t[i]:.2f}"))

    hv = velocity(tr.head, t)
    for s, pos in tr.hands.items():
        rel = pos - tr.head
        if not np.isfinite(rel).any():
            continue
        v = velocity(rel, t)
        speed = np.linalg.norm(v, axis=1)
        # A retraction (motion mostly back toward the player) is not a punch;
        # drop it before peaks are spaced, so a fast pull-back cannot hide the strike.
        back = (-v[:, 2] >= np.max(np.abs(v[:, :2]), axis=1)) & (v[:, 2] < 0)
        outward = np.where(back, 0.0, speed)
        for i in peaks(outward, t, p.punch_speed, p.punch_sep):
            i0 = max(0, i - int(0.25 * RATE))
            i1 = min(len(t) - 1, i + int(0.15 * RATE))
            d = np.linalg.norm(rel[i0:i1 + 1] - rel[i0], axis=1)
            reach = float(np.nanmax(d)) if np.isfinite(d).any() else 0.0
            direction = _dir_label(v[i])
            if reach < p.punch_reach or direction == "back":
                continue
            ev.append(Event("punch", t[i], "left" if s == "l" else "right", speed[i], "m/s",
                            detail=f"{direction}; reach {reach:.2f} m; "
                                   f"v=({v[i][0]:+.1f},{v[i][1]:+.1f},{v[i][2]:+.1f})"))

    g = p.gun_hand
    yaw = tr.aim_yaw.get(g)
    if yaw is not None and np.isfinite(yaw).sum() > 2:
        rate = velocity(yaw, t)
        for i in peaks(np.abs(rate), t, p.snap_rate, 0.2):
            a, b = max(0, i - 10), min(len(t) - 1, i + 10)
            ev.append(Event("snap", t[i], "right" if rate[i] > 0 else "left", abs(rate[i]), "deg/s",
                            detail=f"turn {yaw[b] - yaw[a]:+.0f} deg in 0.2 s"))
        for sign in (1, -1):
            for a, b in segments(sign * rate > p.sweep_rate, t, 0.1, 0.05):
                travel = yaw[b] - yaw[a]
                if abs(travel) >= p.sweep_travel:
                    ev.append(Event("sweep", t[a], "right" if travel > 0 else "left", abs(travel), "deg",
                                    t[b] - t[a], t[a], t[b], f"from {yaw[a]:+.0f} to {yaw[b]:+.0f} deg"))

    still = np.linalg.norm(hv, axis=1) < p.rest_head
    for s, pos in tr.hands.items():
        if np.isfinite(pos).any():
            hs = np.linalg.norm(velocity(pos - tr.head, t), axis=1)
            still &= ~(hs >= p.rest_hand)
    for a, b in segments(still, t, p.rest_min, 0.1):
        ev.append(Event("rest", t[a], "", t[b] - t[a], "s", t[b] - t[a], t[a], t[b]))

    for m in log.get("marks", []):
        if m.get("take", 0) == tr.take and m.get("t") is not None and m["t"] >= 0:
            ev.append(Event("mark", float(m["t"]), detail=f"button {m.get('by', '')}"))

    ev.sort(key=lambda e: (e.t, e.kind))
    return ev


# ---------------------------------------------------------------- the grid

@dataclass
class Grid:
    bpm: float
    first: float          # time of the first downbeat
    bpb: int = 4

    @property
    def spb(self):
        return 60.0 / self.bpm

    def bar_beat(self, t):
        b = (t - self.first) / self.spb
        return int(math.floor(b / self.bpb)) + 1, (b % self.bpb) + 1

    def bar_start(self, bar):
        return self.first + (bar - 1) * self.bpb * self.spb


def grid_from(log: dict, bpm=None, offset=None, downbeat=0, bpb=None) -> Grid | None:
    meta = log.get("meta", {})
    bpm = bpm or meta.get("bpm")
    if not bpm:
        return None
    off = offset if offset is not None else (meta.get("offset") or 0.0)
    bpb = bpb or meta.get("beats_per_bar") or 4
    return Grid(float(bpm), float(off) + downbeat * 60.0 / float(bpm), int(bpb))


def bar_scores(tr: Tracks, events: list[Event], grid: Grid, p: Params = Params()) -> list[dict]:
    t = tr.t
    last_bar, _ = grid.bar_beat(t[-1])
    first_bar = max(1, grid.bar_beat(t[0])[0])
    yaw = tr.aim_yaw.get(p.gun_hand)
    hv = np.linalg.norm(velocity(tr.head, t), axis=1)
    rows = []
    for bar in range(first_bar, last_bar + 1):
        t0, t1 = grid.bar_start(bar), grid.bar_start(bar + 1)
        sel = (t >= t0) & (t < t1)
        r = {"bar": bar, "start": round(t0, 3)}
        lat = tr.head[sel, 0]
        r["lean_left_cm"] = round(max(0.0, -float(np.nanmin(lat))) * 100) if sel.any() and np.isfinite(lat).any() else ""
        r["lean_right_cm"] = round(max(0.0, float(np.nanmax(lat))) * 100) if sel.any() and np.isfinite(lat).any() else ""
        dep = tr.frame.stand - tr.head[sel, 1]
        r["duck_cm"] = round(max(0.0, float(np.nanmax(dep))) * 100) if sel.any() and np.isfinite(dep).any() else ""
        r["head_path_m"] = round(float(np.nansum(hv[sel]) / RATE), 2) if sel.any() else ""
        inbar = [e for e in events if t0 <= e.t < t1]
        r["leans"] = sum(e.kind == "lean" for e in inbar)
        r["ducks"] = sum(e.kind == "duck" for e in inbar)
        r["punch_left"] = sum(e.kind == "punch" and e.side == "left" for e in inbar)
        r["punch_right"] = sum(e.kind == "punch" and e.side == "right" for e in inbar)
        r["snaps"] = sum(e.kind == "snap" for e in inbar)
        r["marks"] = sum(e.kind == "mark" for e in inbar)
        travel = widest = rev = ""
        if yaw is not None and sel.sum() > 2 and np.isfinite(yaw[sel]).sum() > 2:
            y = yaw[sel][np.isfinite(yaw[sel])]
            d = np.diff(y)
            travel = round(float(np.sum(np.abs(d))))
            sgn = np.sign(d[np.abs(d) > 0.05])
            turns = np.nonzero(np.diff(sgn) != 0)[0]
            rev = int(len(turns))
            # extremes between reversals: the widest one-way swing in the bar
            ext = [y[0]] + [y[np.nonzero(np.abs(d) > 0.05)[0][k] + 1] for k in turns] + [y[-1]]
            widest = round(float(np.max(np.abs(np.diff(ext))))) if len(ext) > 1 else 0
        r["aim_travel_deg"], r["widest_swing_deg"], r["reversals"] = travel, widest, rev
        rs = [e for e in events if e.kind == "rest" and e.end > t0 and e.start < t1]
        r["rest_share"] = round(sum(min(e.end, t1) - max(e.start, t0) for e in rs) / (t1 - t0), 2)
        rows.append(r)
    return rows


# ---------------------------------------------------------------- writing

EVENT_COLUMNS = ["kind", "t", "bar", "beat", "side", "amplitude", "unit", "duration", "start", "end", "detail"]


def _f(v, nd=3):
    if v is None or (isinstance(v, float) and not math.isfinite(v)):
        return ""
    return round(v, nd) if isinstance(v, float) else v


def write_events(path, events, grid):
    with open(path, "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(EVENT_COLUMNS)
        for e in events:
            bar, beat = grid.bar_beat(e.t) if grid else ("", "")
            w.writerow([e.kind, _f(e.t), bar, _f(beat, 2) if grid else "", e.side, _f(e.amplitude),
                        e.unit, _f(e.duration), _f(e.start), _f(e.end), e.detail])


def write_bars(csv_path, md_path, rows, tr: Tracks, grid: Grid, log: dict):
    if not rows:
        return
    keys = list(rows[0].keys())
    with open(csv_path, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=keys)
        w.writeheader()
        w.writerows(rows)
    meta = log.get("meta", {})
    lines = [f"# Body score: {meta.get('song', '?')}", "",
             f"Take {tr.take + 1}, {meta.get('mode', '?')} recording, {meta.get('frame_rate', '?')} Hz; "
             f"grid {grid.bpm:g} BPM, first downbeat {grid.first:.3f} s, {grid.bpb} beats a bar; "
             f"lane frame from the {tr.frame.source}, standing head height {tr.frame.stand:.2f} m; "
             f"audio offset {meta.get('audio_offset_ms', 0)} ms.", "",
             "Lean and duck are the largest in the bar (cm); punches and snaps are counts; aim is the gun hand's "
             "yaw travel, its widest one-way swing and its reversals; rest is the share of the bar spent still.", "",
             "| bar | s | lean L | lean R | duck | punch L | punch R | aim deg | widest | rev | snaps | rest | marks |",
             "|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]
    order = ["lean_left_cm", "lean_right_cm", "duck_cm", "punch_left", "punch_right", "aim_travel_deg",
             "widest_swing_deg", "reversals", "snaps", "rest_share", "marks"]
    for r in rows:
        cells = [str(r["bar"]), f"{r['start']:.1f}"] + ["." if r[k] in (0, 0.0, "") else str(r[k]) for k in order]
        lines.append("| " + " | ".join(cells) + " |")
    Path(md_path).write_text("\n".join(lines) + "\n")


def plot(path, tr: Tracks, events, grid: Grid | None, p: Params = Params(), strip_bars=8, strip_seconds=16.0):
    from PIL import Image, ImageDraw

    t = tr.t
    if grid:
        span = strip_bars * grid.bpb * grid.spb
        start0 = grid.bar_start(max(1, grid.bar_beat(t[0])[0]))
        start0 = min(start0, t[0])
    else:
        span, start0 = strip_seconds, 0.0
    nstrip = max(1, int(math.ceil((t[-1] - start0) / span)))
    W, left = 1600, 90
    tracks = [
        ("lean m", lambda: tr.head[:, 0], -0.5, 0.5, (120, 200, 255)),
        ("duck m", lambda: tr.frame.stand - tr.head[:, 1], -0.1, 0.8, (140, 255, 160)),
        ("L hand m/s", lambda: np.linalg.norm(velocity(tr.hands["l"] - tr.head, t), axis=1), 0, 5, (120, 255, 200)),
        ("R hand m/s", lambda: np.linalg.norm(velocity(tr.hands["r"] - tr.head, t), axis=1), 0, 5, (255, 200, 100)),
        ("gun yaw deg", lambda: tr.aim_yaw.get(p.gun_hand, np.full_like(t, np.nan)), -90, 90, (255, 140, 200)),
    ]
    vals = []
    for name, fn, lo, hi, colr in tracks:
        try:
            vals.append(fn())
        except (KeyError, ValueError):
            vals.append(np.full_like(t, np.nan))
    TH, GAP = 46, 26
    SH = len(tracks) * TH + GAP
    img = Image.new("RGB", (W, nstrip * SH + 10), (12, 14, 18))
    d = ImageDraw.Draw(img)
    pw = W - left - 10

    def X(tt, s0):
        return left + (tt - s0) / span * pw

    for k in range(nstrip):
        s0 = start0 + k * span
        s1 = s0 + span
        y0 = k * SH + GAP
        d.text((4, y0 - 20), f"{s0:6.1f} s", fill=(200, 200, 200))
        # beat grid
        if grid:
            b0 = math.floor((s0 - grid.first) / grid.spb)
            b1 = math.ceil((s1 - grid.first) / grid.spb)
            for b in range(b0, b1 + 1):
                tb = grid.first + b * grid.spb
                if s0 <= tb <= s1:
                    down = b % grid.bpb == 0
                    d.line([(X(tb, s0), y0), (X(tb, s0), y0 + len(tracks) * TH)],
                           fill=(90, 90, 110) if down else (38, 40, 48))
                    if down:
                        d.text((X(tb, s0) + 2, y0 - 12), f"bar {b // grid.bpb + 1}", fill=(170, 170, 200))
        else:
            for sec in range(int(s0), int(s1) + 1):
                d.line([(X(sec, s0), y0), (X(sec, s0), y0 + len(tracks) * TH)], fill=(38, 40, 48))
        sel = (t >= s0) & (t < s1)
        for j, ((name, _fn, lo, hi, colr), v) in enumerate(zip(tracks, vals)):
            ty = y0 + j * TH
            d.rectangle([left, ty, W - 10, ty + TH - 4], outline=(40, 44, 54))
            d.text((4, ty + 14), name, fill=colr)
            if lo < 0 < hi:
                yz = ty + (TH - 4) * (hi - 0) / (hi - lo)
                d.line([(left, yz), (W - 10, yz)], fill=(50, 54, 64))
            pts = []
            for tt, vv in zip(t[sel], v[sel]):
                if not np.isfinite(vv):
                    if len(pts) > 1:
                        d.line(pts, fill=colr)
                    pts = []
                    continue
                vv = min(max(vv, lo), hi)
                pts.append((X(tt, s0), ty + (TH - 4) * (hi - vv) / (hi - lo)))
            if len(pts) > 1:
                d.line(pts, fill=colr)
        for e in events:
            if not (s0 <= e.t < s1):
                continue
            x = X(e.t, s0)
            row = {"lean": 0, "duck": 1, "rise": 1, "punch": 2 if e.side == "left" else 3,
                   "snap": 4, "sweep": 4}.get(e.kind)
            if e.kind == "mark":
                d.line([(x, y0), (x, y0 + len(tracks) * TH)], fill=(255, 230, 60), width=2)
            elif e.kind == "rest":
                d.rectangle([X(max(e.start, s0), s0), y0 + len(tracks) * TH - 6,
                             X(min(e.end, s1), s0), y0 + len(tracks) * TH - 3], fill=(80, 80, 80))
            elif row is not None:
                ty = y0 + row * TH
                c = {"lean": (120, 200, 255), "duck": (140, 255, 160), "rise": (220, 255, 220),
                     "punch": (255, 80, 80), "snap": (255, 140, 200), "sweep": (180, 110, 160)}[e.kind]
                d.ellipse([x - 4, ty + 2, x + 4, ty + 10], fill=c)
    img.save(path)


def timing_against_beats(events, grid: Grid, kinds=("punch",)):
    """(median, q25, q75, n) in ms of each event's time minus its nearest beat, or None."""
    d = []
    for e in events:
        if e.kind in kinds:
            b = (e.t - grid.first) / grid.spb
            d.append((b - round(b)) * grid.spb * 1000.0)
    if len(d) < 3:
        return None
    a = np.array(d)
    return float(np.median(a)), float(np.percentile(a, 25)), float(np.percentile(a, 75)), len(a)


# ---------------------------------------------------------------- main

def analyse(log_path, out_dir=None, bpm=None, offset=None, downbeat=0, bpb=None, take=None,
            params: Params = Params(), make_plot=True) -> dict:
    log = load_log(log_path)
    tr = build_tracks(log, take)
    events = find_events(tr, log, params)
    grid = grid_from(log, bpm, offset, downbeat, bpb)
    log_path = Path(log_path)
    out = Path(out_dir) if out_dir else log_path.parent
    out.mkdir(parents=True, exist_ok=True)
    stem = out / log_path.stem
    files = {"events": f"{stem}.events.csv"}
    write_events(files["events"], events, grid)
    rows = []
    if grid:
        rows = bar_scores(tr, events, grid, params)
        files["bars_csv"], files["bars_md"] = f"{stem}.bars.csv", f"{stem}.bars.md"
        write_bars(files["bars_csv"], files["bars_md"], rows, tr, grid, log)
    if make_plot:
        files["plot"] = f"{stem}.png"
        plot(files["plot"], tr, events, grid, params)
    return {"tracks": tr, "events": events, "grid": grid, "bars": rows, "files": files}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("log")
    ap.add_argument("--out-dir")
    ap.add_argument("--bpm", type=float, help="default: the log's meta (from the page)")
    ap.add_argument("--offset", type=float, help="time of beat 0 in seconds (default: the log's)")
    ap.add_argument("--downbeat", type=int, default=0, help="which beat after --offset is bar 1, beat 1")
    ap.add_argument("--beats-per-bar", type=int)
    ap.add_argument("--take", type=int, help="take number counted from 0 (default: the last that reached the song)")
    ap.add_argument("--gun-hand", choices=["right", "left"], default="right")
    ap.add_argument("--no-plot", action="store_true")
    for f, v in Params().__dict__.items():
        if f != "gun_hand":
            ap.add_argument("--" + f.replace("_", "-"), type=float, default=v, help=f"threshold (default {v})")
    a = ap.parse_args(argv)
    params = Params(**{f: getattr(a, f) for f in Params().__dict__ if f != "gun_hand"},
                    gun_hand="r" if a.gun_hand == "right" else "l")
    res = analyse(a.log, a.out_dir, a.bpm, a.offset, a.downbeat, a.beats_per_bar, a.take, params,
                  not a.no_plot)
    ev = res["events"]
    counts = {}
    for e in ev:
        counts[e.kind] = counts.get(e.kind, 0) + 1
    tr = res["tracks"]
    print(f"take {tr.take + 1}: {tr.t[-1] - tr.t[0]:.1f} s of song; lane frame from the {tr.frame.source}")
    print("events: " + (", ".join(f"{k} {v}" for k, v in sorted(counts.items())) or "none"))
    if not res["grid"]:
        print("no beat grid (give --bpm and --offset) : no per-bar score")
    else:
        lag = timing_against_beats(ev, res["grid"])
        if lag:
            print("punch peaks against the nearest beat: median {:+.0f} ms, middle half {:+.0f} to {:+.0f} ms "
                  "({} punches; a steady lag in a metronome take is audio latency plus habit)".format(*lag))
    for k, v in res["files"].items():
        print(f"{k}: {v}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
