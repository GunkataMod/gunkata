#!/usr/bin/env python3
"""The moments a person tapped to a song: merged, agreed across takes, put on the grid and beside the measured sounds.

    python3 tools/tap_moments.py local-scenes/motion/song/20261210-213000.json [MORE TAKES.json ...] \
        --bpm 120 --offset 0.17 --downbeat 0 \
        --lines local-scenes/song.lines.json --gestures local-scenes/song.gestures2.json \
        --audio local-scenes/song.wav --clip local-scenes/motion/song/moments.m4a --words local-scenes/words \
        -o local-scenes/motion/song/moments

Reads tap logs written by the recorder's tap mode (tools/motion_recorder.html, mode "tap"). Within one log, a later
pass over a stretch replaces the taps an earlier pass made there, and the passes of one loop count together (a
moment half or more of the passes agree on is kept, with how many hit it and their spread). Across several logs
(takes), moments within --tol seconds are one moment, with its agreement (takes that have it / takes).

Times are the calibrated times the page stored (t = t_raw - the person's calibrated lag for that input).
--lag-ms replaces that calibration with one number for every tap (t = t_raw - lag).

Writes PREFIX.csv (every moment), PREFIX.md (the moments and a per-bar summary), PREFIX.cues.txt (a cue list
in the --moves form tools/cue_track.py reads) and, with --audio and --clip, a clip of the song with a click on
every moment and, with --words, the moment's word spoken (tap.wav, big.wav, held.wav, change.wav in that folder;
--make-words makes them with the computer's own text-to-speech, macOS `say`, offline).

numpy and scipy; ffmpeg for the clip. Everything it writes stays in local-scenes/.
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np

KINDS = ("tap", "big", "held", "change")


# ------------------------------------------------------------ reading a log

def load_tap_log(path) -> dict:
    data = json.loads(Path(path).read_text())
    if data.get("format") != "gunkata-motion/1" or data.get("meta", {}).get("mode") != "tap":
        raise ValueError(f"{path}: not a tap-mode log")
    return data


def rows_of(log: dict, lag_ms: float | None = None) -> list[dict]:
    cols = log["columns"]
    out = []
    for r in log["rows"]:
        d = dict(zip(cols, r))
        t_raw = float(d["t_raw"])
        t = t_raw - lag_ms / 1000.0 if lag_ms is not None else float(d["t"])
        out.append({"t_raw": t_raw, "t": t, "kind": d["kind"], "dur": float(d.get("dur") or 0.0),
                    "pass": int(d["pass"]), "big": int(d.get("big") or 0), "input": d.get("input", "")})
    return out


def cluster(moms: list[dict], tol: float = 0.08, group: str = "pass") -> list[dict]:
    """Moments within tol of a cluster's first moment, at most one per `group` value, become one moment."""
    out = []
    for m in sorted(moms, key=lambda m: m["t"]):
        c = None
        for cand in reversed(out[-4:]):
            if m["t"] - cand["first"] <= tol and m[group] not in cand["groups"]:
                c = cand
                break
        if c is None:
            c = {"first": m["t"], "items": [], "groups": []}
            out.append(c)
        c["items"].append(m)
        c["groups"].append(m[group])
    res = []
    for c in out:
        ts = np.array([m["t"] for m in c["items"]])
        kinds = {}
        for m in c["items"]:
            kinds[m["kind"]] = kinds.get(m["kind"], 0) + 1
        kind = max(kinds, key=lambda k: (kinds[k], -KINDS.index(k) if k in KINDS else 0))
        durs = [m["dur"] for m in c["items"] if m["kind"] == "held"]
        res.append({"t": float(np.median(ts)), "kind": kind, "dur": float(np.median(durs)) if durs else 0.0,
                    "big": int(2 * sum(m["big"] for m in c["items"]) >= len(c["items"])),
                    "hits": len(c["items"]), "sd_ms": float(np.std(ts, ddof=1) * 1000) if len(ts) > 1 else 0.0,
                    "groups": list(c["groups"])})
    return res


def merge_moments(rows: list[dict], passes: list[dict], tol: float = 0.08) -> list[dict]:
    """Later passes replace earlier taps in their range; a loop's passes keep what half or more agree on.
    Mirrors mergeMoments in the page."""
    by_pass = {}
    for r in rows:
        by_pass.setdefault(r["pass"], []).append(r)
    units, loops = [], {}
    for p in sorted(passes, key=lambda p: p["id"]):
        to = math.inf if p.get("to") is None else float(p["to"])
        if p.get("loop") is None:
            units.append({"order": p["id"], "from": float(p["from"]), "to": to, "passes": [p["id"]], "loop": False})
            continue
        u = loops.get(p["loop"])
        if u is None:
            u = loops[p["loop"]] = {"order": p["id"], "from": float(p["from"]), "to": to, "passes": [], "loop": True}
            units.append(u)
        u["passes"].append(p["id"])
        u["order"] = p["id"]
        u["from"], u["to"] = min(u["from"], float(p["from"])), max(u["to"], to)
    units.sort(key=lambda u: u["order"])
    kept = []
    for u in units:
        kept = [m for m in kept if m["t_raw"] < u["from"] or m["t_raw"] > u["to"]]
        if not u["loop"]:
            kept += [dict(m, hits=1, of=1, sd_ms=0.0) for m in by_pass.get(u["passes"][0], [])]
            continue
        allm = [m for pid in u["passes"] for m in by_pass.get(pid, [])]
        need = math.ceil(len(u["passes"]) / 2)
        for c in cluster(allm, tol):
            if c["hits"] >= need:
                kept.append({"t_raw": c["t"], "t": c["t"], "kind": c["kind"], "dur": c["dur"], "big": c["big"],
                             "pass": u["passes"][-1], "hits": c["hits"], "of": len(u["passes"]), "sd_ms": c["sd_ms"]})
    return sorted(kept, key=lambda m: m["t"])


def log_moments(log: dict, tol: float = 0.08, lag_ms: float | None = None) -> list[dict]:
    return merge_moments(rows_of(log, lag_ms), log.get("meta", {}).get("passes", []), tol)


def across_takes(takes: list[list[dict]], tol: float = 0.08) -> list[dict]:
    """One list of moments from several takes, each with its agreement."""
    allm = [dict(m, take=i) for i, ms in enumerate(takes) for m in ms]
    out = []
    for c in cluster(allm, tol, group="take"):
        out.append({"t": c["t"], "kind": c["kind"], "dur": c["dur"], "big": c["big"], "takes": c["hits"],
                    "of": len(takes), "spread_ms": c["sd_ms"]})
    # carry the within-loop agreement of a single take through
    if len(takes) == 1:
        for o, m in zip(out, sorted(takes[0], key=lambda m: m["t"])):
            o["loop_hits"], o["loop_of"], o["loop_sd_ms"] = m.get("hits", 1), m.get("of", 1), m.get("sd_ms", 0.0)
    return out


# ------------------------------------------------------------ grid and sounds

class Grid:
    def __init__(self, bpm, first, bpb=4):
        self.bpm, self.first, self.bpb = float(bpm), float(first), int(bpb)
        self.spb = 60.0 / self.bpm

    def bar_beat(self, t):
        b = (t - self.first) / self.spb
        return int(math.floor(b / self.bpb)) + 1, (b % self.bpb) + 1


def grid_for(log, bpm=None, offset=None, downbeat=0, bpb=None):
    meta = log.get("meta", {})
    bpm = bpm or meta.get("bpm")
    if not bpm:
        return None
    off = offset if offset is not None else (meta.get("offset") or 0.0)
    return Grid(bpm, float(off) + downbeat * 60.0 / float(bpm), bpb or meta.get("beats_per_bar") or 4)


def load_onsets(lines=None, gestures=None) -> tuple[list, list]:
    """([(time, layer, strength)], [(start, end, type, layer)]) from hear_lines (JSON or CSV) and hear_gestures JSON."""
    notes, gests = [], []
    if lines:
        p = Path(lines)
        if p.suffix.lower() == ".csv":
            with open(p) as fh:
                for r in csv.DictReader(fh):
                    notes.append((float(r["time"]), r.get("layer", ""), float(r.get("strength") or 0)))
        else:
            data = json.loads(p.read_text())
            for layer, ns in data.get("notes", {}).items():
                for n in ns:
                    notes.append((float(n["time"]), layer, float(n.get("strength", 0))))
    if gestures:
        data = json.loads(Path(gestures).read_text())
        for g in data.get("gestures", []):
            gests.append((float(g["start"]), float(g.get("end", g["start"])), g.get("type", ""), g.get("layer", "")))
    notes.sort()
    gests.sort()
    return notes, gests


def nearest(moments, notes, gests, window=0.25):
    """Add each moment's nearest note start (any layer) and nearest gesture start within the window."""
    nt = np.array([n[0] for n in notes]) if notes else np.array([])
    for m in moments:
        m["onset"] = m["onset_layer"] = m["onset_ms"] = ""
        m["gesture"] = m["gesture_ms"] = ""
        if len(nt):
            i = int(np.argmin(np.abs(nt - m["t"])))
            d = (nt[i] - m["t"]) * 1000
            if abs(d) <= window * 1000:
                m["onset"], m["onset_layer"], m["onset_ms"] = round(float(nt[i]), 3), notes[i][1], round(d)
        best = None
        for s, e, typ, layer in gests:
            d = (s - m["t"]) * 1000
            if abs(d) <= window * 1000 and (best is None or abs(d) < abs(best[0])):
                best = (d, typ, layer)
        if best:
            m["gesture"], m["gesture_ms"] = f"{best[1]} {best[2]}".strip(), round(best[0])
    return moments


# ------------------------------------------------------------ writing

COLUMNS = ["t", "bar", "beat", "kind", "big", "dur", "takes", "of", "spread_ms", "loop_hits", "loop_of",
           "loop_sd_ms", "onset", "onset_layer", "onset_ms", "gesture", "gesture_ms"]


def label(m):
    if m["kind"] == "held":
        return "held big" if m["big"] else "held"
    if m["big"] or m["kind"] == "big":
        return "big"
    return m["kind"]


def write_outputs(prefix, moments, grid, takes_meta):
    prefix = Path(prefix)
    prefix.parent.mkdir(parents=True, exist_ok=True)
    for m in moments:
        m["bar"], m["beat"] = (grid.bar_beat(m["t"]) if grid else ("", ""))
    with open(f"{prefix}.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(COLUMNS)
        for m in moments:
            w.writerow([round(m["t"], 3), m["bar"], round(m["beat"], 2) if grid else "", label(m), m["big"],
                        round(m["dur"], 3), m["takes"], m["of"], round(m["spread_ms"]),
                        m.get("loop_hits", ""), m.get("loop_of", ""), round(m.get("loop_sd_ms", 0)) if "loop_sd_ms" in m else "",
                        m["onset"], m["onset_layer"], m["onset_ms"], m["gesture"], m["gesture_ms"]])
    L = [f"# Tapped moments: {takes_meta['song']}", "",
         f"{len(moments)} moments from {takes_meta['takes']} take(s); "
         + (f"grid {grid.bpm:g} BPM, first downbeat {grid.first:.3f} s. " if grid else "no grid. ")
         + f"Calibration: {takes_meta['calibration']}.", "",
         "| s | bar | beat | moment | held | takes | spread ms | loop | nearest note (ms) | gesture (ms) |",
         "|---:|---:|---:|---|---:|---:|---:|---:|---|---|"]
    for m in moments:
        loop = f"{m['loop_hits']}/{m['loop_of']}" if m.get("loop_of", 1) > 1 else ""
        note = f"{m['onset_layer']} {m['onset_ms']:+d}" if m["onset"] != "" else ""
        gest = f"{m['gesture']} {m['gesture_ms']:+d}" if m["gesture"] != "" else ""
        L.append(f"| {m['t']:.2f} | {m['bar']} | {m['beat'] if not grid else round(m['beat'], 2)} | {label(m)} | "
                 f"{'%.2f' % m['dur'] if m['dur'] else ''} | {m['takes']}/{m['of']} | {round(m['spread_ms']) if m['of'] > 1 else ''} | "
                 f"{loop} | {note} | {gest} |")
    if grid:
        L += ["", "## Per bar", "", "| bar | moments (beat: kind) |", "|---:|---|"]
        bars = {}
        for m in moments:
            bars.setdefault(m["bar"], []).append(m)
        for b in sorted(bars):
            cells = []
            for m in bars[b]:
                s = f"{m['beat']:.2f}".rstrip("0").rstrip(".") + ": " + label(m)
                if m["kind"] == "held":
                    s += f" {m['dur'] / grid.spb:.1f} beats"
                if m["of"] > 1 and m["takes"] < m["of"]:
                    s += f" ({m['takes']}/{m['of']})"
                cells.append(s)
            L.append(f"| {b} | {'; '.join(cells)} |")
    Path(f"{prefix}.md").write_text("\n".join(L) + "\n")
    with open(f"{prefix}.cues.txt", "w") as fh:
        for m in moments:
            word = "big" if (m["big"] or m["kind"] == "big") and m["kind"] != "held" else m["kind"]
            fh.write(f"{m['t']:.3f}  {word}  {label(m)}\n")
    return {"csv": f"{prefix}.csv", "md": f"{prefix}.md", "cues": f"{prefix}.cues.txt"}


def click(rate, freq, gain, length=0.035):
    n = int(rate * length)
    tt = np.arange(n) / rate
    return (gain * np.sin(2 * np.pi * freq * tt) * np.exp(-tt / (length / 4))).astype(np.float32)


def lay(y, at, sig, rate):
    i = int(round(at * rate))
    if 0 <= i < len(y):
        n = min(len(sig), len(y) - i)
        y[i:i + n] += sig[:n]



def make_words(folder):
    """tap/big/held/change .wav made offline with macOS `say` (and ffmpeg)."""
    say = shutil.which("say")
    if not say:
        raise SystemExit("no `say` on this computer: record tap.wav, big.wav, held.wav and change.wav yourself")
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    for w in KINDS:
        with tempfile.TemporaryDirectory() as td:
            aiff = Path(td) / f"{w}.aiff"
            subprocess.run([say, "-o", str(aiff), w], check=True)
            subprocess.run(["ffmpeg", "-nostdin", "-loglevel", "error", "-y", "-i", str(aiff), "-ac", "1", "-ar",
                            "48000", "-af", "silenceremove=start_periods=1:start_threshold=-45dB",
                            str(folder / f"{w}.wav")], check=True)
    return folder


def make_clip(audio, moments, out, words=None, music=0.45, rate=48000):
    """The song at `music` gain with a click on every moment (big lower and louder, change a double click, held a
    second soft click at its end) and, with words, the moment's word just after the click."""
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from scipy.io import wavfile
    wordset = None
    if words:
        import cue_track
        wordset = cue_track.load_words(words, KINDS)
    with tempfile.TemporaryDirectory() as td:
        wav = str(Path(td) / "mix.wav")
        subprocess.run(["ffmpeg", "-nostdin", "-loglevel", "error", "-y", "-i", str(audio), "-ar", str(rate), "-ac", "1",
                        wav], check=True)
        _, x = wavfile.read(wav)
        y = x.astype(np.float32) / 32768.0 * music
        for m in moments:
            k = label(m)
            if k == "change":
                lay(y, m["t"], click(rate, 1500, 0.6), rate)
                lay(y, m["t"] + 0.06, click(rate, 1000, 0.6), rate)
            elif "big" in k:
                lay(y, m["t"], click(rate, 520, 0.9, 0.06), rate)
            else:
                lay(y, m["t"], click(rate, 1000, 0.6), rate)
            if m["kind"] == "held" and m["dur"]:
                lay(y, m["t"] + m["dur"], click(rate, 700, 0.35), rate)
            if wordset:
                w = "big" if "big" in k and m["kind"] != "held" else m["kind"]
                lay(y, m["t"] + 0.07, wordset[w] * 0.5, rate)
        pcm = (np.clip(y, -1, 1) * 32767).astype(np.int16)
        out = str(out)
        if out.endswith(".wav"):
            wavfile.write(out, rate, pcm)
        else:
            wavfile.write(wav, rate, pcm)
            subprocess.run(["ffmpeg", "-nostdin", "-loglevel", "error", "-y", "-i", wav, "-c:a", "aac", "-b:a", "160k",
                            out], check=True)
    return out


# ------------------------------------------------------------ main

def analyse(paths, tol=0.08, lag_ms=None, bpm=None, offset=None, downbeat=0, bpb=None, lines=None, gestures=None,
            window=0.25):
    logs = [load_tap_log(p) for p in paths]
    takes = [log_moments(lg, tol, lag_ms) for lg in logs]
    moments = across_takes(takes, tol)
    notes, gests = load_onsets(lines, gestures)
    nearest(moments, notes, gests, window)
    grid = grid_for(logs[0], bpm, offset, downbeat, bpb)
    cal = "replaced by --lag-ms %g" % lag_ms if lag_ms is not None else "as stored by the page: " + (
        "; ".join(sorted({f"{k} {v.get('offset_ms')} ms (spread {v.get('spread_ms')} ms)"
                          for lg in logs for k, v in lg.get("meta", {}).get("calibration", {}).items()})) or "none")
    return moments, grid, {"song": logs[0]["meta"].get("song", "?"), "takes": len(logs), "calibration": cal}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("logs", nargs="+", help="one or more tap logs of the same song (each is a take)")
    ap.add_argument("-o", "--out", help="output prefix (default: beside the first log, <log>.moments)")
    ap.add_argument("--tol", type=float, default=0.08, help="seconds within which taps are one moment (default 0.08)")
    ap.add_argument("--lag-ms", type=float, help="replace the stored calibration: t = t_raw - lag")
    ap.add_argument("--bpm", type=float)
    ap.add_argument("--offset", type=float, help="time of beat 0 (default: the log's)")
    ap.add_argument("--downbeat", type=int, default=0)
    ap.add_argument("--beats-per-bar", type=int)
    ap.add_argument("--lines", help="tools/hear_lines.py JSON (-o) or CSV (--csv)")
    ap.add_argument("--gestures", help="tools/hear_gestures.py JSON (-o)")
    ap.add_argument("--window", type=float, default=0.25, help="seconds to look for the nearest note or gesture")
    ap.add_argument("--audio", help="the song, for --clip")
    ap.add_argument("--clip", help="write the song with a click (and word) on every moment (.m4a or .wav)")
    ap.add_argument("--words", help="folder with tap.wav, big.wav, held.wav, change.wav")
    ap.add_argument("--make-words", help="make those four words in this folder with macOS `say`, then use them")
    a = ap.parse_args(argv)
    moments, grid, meta = analyse(a.logs, a.tol, a.lag_ms, a.bpm, a.offset, a.downbeat, a.beats_per_bar,
                                  a.lines, a.gestures, a.window)
    prefix = a.out or str(Path(a.logs[0]).with_suffix("")) + ".moments"
    files = write_outputs(prefix, moments, grid, meta)
    if a.clip:
        if not a.audio:
            ap.error("--clip needs --audio")
        words = make_words(a.make_words) if a.make_words else a.words
        files["clip"] = make_clip(a.audio, moments, a.clip, words)
    counts = {}
    for m in moments:
        counts[label(m)] = counts.get(label(m), 0) + 1
    print(f"{len(moments)} moments from {meta['takes']} take(s): " + ", ".join(f"{k} {v}" for k, v in sorted(counts.items())))
    if meta["takes"] > 1:
        full = sum(1 for m in moments if m["takes"] == m["of"])
        print(f"{full} in every take; median spread {np.median([m['spread_ms'] for m in moments if m['takes'] > 1] or [0]):.0f} ms")
    for k, v in files.items():
        print(f"{k}: {v}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
