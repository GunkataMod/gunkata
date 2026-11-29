"""Step 2: listen to every official song on its chart's own beat grid.

For each scene, runs tools/listen.py's analysis on the decoded recording and lays it on
the Koreographer tempo sections stored with the chart (each section restarts the bar
count at its start time). Writes one JSON per scene: bars (level, 16-step pattern,
notes), the raw kick/snare/melody onsets, and how far strong kicks sit from the grid.

    python3 listen_official.py CHARTS_DIR AUDIO_DIR scene_wem.json OUT_DIR [--jobs 8]

AUDIO_DIR holds <wem id>.ogg or .wav (see wem2ogg.py). Nothing from the game is written
anywhere but OUT_DIR.
"""
import argparse, json, sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import listen as L  # noqa: E402

SKIP = ('EnemyTestBed', 'HeathTest', 'QuickGame', 'Tutorial')


def sections(meta):
    """[(start, bpm)] with later duplicates of a start time winning."""
    out = {}
    for s in meta['tempoSections']:
        out[round(s['startTime'], 4)] = (s['startTime'], s['bpm'], s['name'])
    return [out[k] for k in sorted(out)]


def analyse(job):
    scene, chart, audio, out = job
    meta = json.load(open(chart))['meta']
    heard = L.listen(audio)
    dur = heard['duration']
    secs = sections(meta)
    loud = heard['loud']
    ceiling = np.percentile(loud, 95) or 1.0

    def level(t0, t1):
        part = loud[int(t0 / .05):max(int(t0 / .05) + 1, int(t1 / .05))]
        return float(20 * np.log10(max(np.sqrt(np.mean(part ** 2)), ceiling * 1e-3) / ceiling)) if len(part) else -60.0

    ev = {k: (np.array([t for t, _ in heard[k]]), np.array([s for _, s in heard[k]])) for k in ('kick', 'snare', 'tune')}

    def near(kind, t, window):
        ts, ss = ev[kind]
        if not len(ts):
            return 0.0
        lo, hi = np.searchsorted(ts, [t - window, t + window])
        return float(ss[lo:hi].max()) if hi > lo else 0.0

    bars = []
    for i, (start, bpm, name) in enumerate(secs):
        end = secs[i + 1][0] if i + 1 < len(secs) else dur
        spb = 60 / bpm
        window = min(.045, spb / 4 * .45)
        n = 0
        while start + n * 4 * spb < end - .25 * spb:
            t0 = start + n * 4 * spb
            t1 = min(t0 + 4 * spb, end)
            steps = int(round((t1 - t0) / (spb / 4)))
            cells = [(near('kick', t0 + k * spb / 4, window), near('snare', t0 + k * spb / 4, window),
                      near('tune', t0 + k * spb / 4, window)) for k in range(steps)]
            pattern = ''.join('B' if k >= .4 and s >= .4 else 'K' if k >= .4 else 'S' if s >= .4 else
                              'm' if m >= .7 else '.' for k, s, m in cells)
            bars.append({'bar': len(bars), 'section': i, 'section_name': name, 'in_section': n, 'time': round(t0, 4),
                         'end': round(t1, 4), 'bpm': bpm, 'partial': steps < 16, 'pattern': pattern,
                         'kicks': sum(c in 'KB' for c in pattern), 'snares': sum(c in 'SB' for c in pattern),
                         'tunes': sum(m >= .7 for _, _, m in cells), 'level': round(level(t0, t1), 1), 'notes': []})
            n += 1
    for prev, bar in zip([None, *bars], bars):
        late, early = bar['pattern'][8:], bar['pattern'][:8]
        if sum(c in 'SB' for c in late) >= 3 and sum(c in 'SB' for c in late) > sum(c in 'SB' for c in early):
            bar['notes'].append('fill')
        if bar['level'] < -14:
            bar['notes'].append('quiet')
        if prev and not bar['partial'] and not prev['partial']:
            if prev['kicks'] >= 3 and bar['kicks'] <= 1:
                bar['notes'].append('kick_out')
            if prev['kicks'] <= 1 and bar['kicks'] >= 3:
                bar['notes'].append('kick_back')
            if prev['kicks'] + prev['snares'] >= 3 and bar['kicks'] + bar['snares'] == 0:
                bar['notes'].append('drums_stop')
        if prev:
            bar['jump'] = round(bar['level'] - prev['level'], 1)
            if bar['jump'] >= 3.5:
                bar['notes'].append('hit')
            if bar['jump'] <= -4:
                bar['notes'].append('drop_out')
    # how far strong kicks sit from the nearest half beat of the chart's grid
    late = []
    for t, s in heard['kick']:
        if s < .5:
            continue
        sec = [x for x in secs if x[0] <= t + 1e-6]
        if not sec:
            continue
        start, bpm, _ = sec[-1]
        v = (t - start) * bpm / 60 * 2 % 1
        late.append((v - 1 if v > .5 else v) * 30 / bpm * 1000)
    # which of the four beat phases carries the most bar-to-bar level jumps (a check on the bar line)
    found = {'scene': scene, 'duration': round(dur, 3), 'songLength': meta['songLength'],
             'sections': [[round(a, 4), b, c] for a, b, c in secs],
             'kick_lands_ms': round(float(np.median(late)), 1) if late else None,
             'kick_spread_ms': round(float(np.percentile(late, 75) - np.percentile(late, 25)), 1) if late else None,
             'strong_kicks': len(late), 'bars': bars,
             'onsets': {k: [[round(float(t), 3), round(float(s), 2)] for t, s in heard[k]] for k in ('kick', 'snare', 'tune')},
             'loud_db': [round(float(20 * np.log10(max(v, ceiling * 1e-3) / ceiling)), 1) for v in loud]}
    Path(out).write_text(json.dumps(found))
    return scene, found['kick_lands_ms'], found['kick_spread_ms'], len(bars), round(dur - meta['songLength'], 2)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('charts', type=Path)
    ap.add_argument('audio', type=Path)
    ap.add_argument('scene_wem', type=Path)
    ap.add_argument('out', type=Path)
    ap.add_argument('--jobs', type=int, default=6)
    a = ap.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    jobs = []
    for scene, wem in sorted(json.loads(a.scene_wem.read_text()).items()):
        if scene.startswith(SKIP):
            continue
        audio = next((p for p in (a.audio / f'{wem}.wav', a.audio / f'{wem}.ogg') if p.exists()), None)
        if audio:
            jobs.append((scene, str(a.charts / f'{scene}_Hard.json'), str(audio), str(a.out / f'{scene}.json')))
    with ProcessPoolExecutor(a.jobs) as pool:
        for row in pool.map(analyse, jobs):
            print('%-24s kick lands %6s ms (spread %5s)  %3d bars  audio-songLength %+.2f s' % row)


if __name__ == '__main__':
    main()
