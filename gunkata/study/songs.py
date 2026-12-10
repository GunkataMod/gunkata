"""The built-in songs heard on their own charts' grids: an onset and loudness table per scene, the audio deleted.

    python3 -m gunkata study songs --game-file "/path/to/main.2105...obb" [--scenes A,B] [--jobs 4]
    python3 -m gunkata study songs --game-file ... --features --features-python STUDY_VENV/bin/python

Needs the charts step first (python3 -m gunkata study --only charts). For each scene: finds the .wem holding its music
(the chart's audio path, looked up in the game's SoundbanksInfo.xml), copies it out of the game file to the system
temporary folder, decodes it with vgmstream-cli (not shipped: `brew install vgmstream`, or the vgmstream-cli release
for your system; set $GUNKATA_VGMSTREAM to its path if it is not on the PATH), and measures it with the analysis of
tools/official_study/listen_official.py on the chart's own Koreography tempo sections. Then the audio is deleted.

Writes, in the study folder:
  songs/<Scene>.json   bars (loudness, a 16-step K/S/B/m pattern, fills, kick in and out, jumps), the kick, snare and
                       tune onsets [time, strength], loudness per bar in dB, and how far strong kicks sit from the grid
  songs/INDEX.json     scene -> .wem id, the scenes that share one recording, and each recording's length

With --features (slow: demucs separates each recording, minutes a song on a CPU), also the features file the study
measured music with (tools/song_features.py, in the study venv: its --help has the install lines), and from it the
per-sixteenth tables the event pack reads:
  features/<Scene>.json, music/<Scene>.csv, structure/<Scene>.json
The stems are deleted with the audio. Nothing of the song itself is kept: only these tables.
"""
import csv
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from . import common as C

XML = 'assets/Audio/GeneratedSoundBanks/Android/SoundbanksInfo.xml'
WEM = 'assets/Audio/GeneratedSoundBanks/Android/%s.wem'
SKIP = ('EnemyTestBed', 'HeathTest', 'QuickGame', 'Tutorial')
# The recording does not follow Soulbound's Hard grid but does follow its Normal one (measured in the study).
GRID_DIFFICULTY = {'Soulbound': 'Normal'}
LAYERS = ('kick', 'snare', 'hats', 'crash', 'bass', 'other', 'vocals', 'mix')


def decoder():
    """Path of vgmstream-cli, or a StudyError that says how to get it."""
    path = os.environ.get('GUNKATA_VGMSTREAM') or shutil.which('vgmstream-cli')
    if not path:
        raise C.StudyError('the game\'s music is Wwise Vorbis (.wem); decoding it needs vgmstream-cli, which is not '
                           'shipped: `brew install vgmstream` (macOS), the vgmstream-cli release for Windows or Linux, '
                           'or set GUNKATA_VGMSTREAM to its path')
    return path


def scene_wem(xml_text, charts_dir):
    """{scene: wem id} from the game's SoundbanksInfo.xml and each Hard chart's audio path."""
    ids = {}
    for wem_id, name in re.findall(r'<File Id="(\d+)"[^>]*>\s*<ShortName>([^<]*)</ShortName>', xml_text):
        ids.setdefault(name.replace('\\', '/').split('/')[-1].lower(), wem_id)
    found = {}
    for p in sorted(Path(charts_dir).glob('*_Hard.json')):
        m = json.loads(p.read_text())['meta']
        base = (m.get('audioPath') or '').split('/')[-1].lower()
        if base in ids:
            found[m['scene']] = ids[base]
    return found


def official_grid(meta, duration):
    """The chart's Koreography tempo sections as a beat grid (beats, beatsPerMeasure, barStarts, sections): sorted by
    start sample, the last of several sections at one start wins, bars restart at a section start unless its
    startNewMeasure is false."""
    secs = {}
    for s in sorted(meta['tempoSectionsAsStored'], key=lambda s: s['startSample']):
        secs[s['startSample']] = s
    secs = [secs[k] for k in sorted(secs)]
    rate = meta['sampleRate']
    beats, bpms, bar_starts, sec_out = [], [], [], []
    for i, s in enumerate(secs):
        start = s['startSample'] / rate
        end = secs[i + 1]['startSample'] / rate if i + 1 < len(secs) else duration
        spb = s['samplesPerBeat'] / rate
        first = len(beats)
        k = 0
        while start + k * spb < end - 1e-6:
            beats.append(start + k * spb); bpms.append(s['beatsPerMeasure']); k += 1
        if k == 0:
            continue
        if s['startNewMeasure'] or not bar_starts:
            phase0 = first
        else:
            phase0 = bar_starts[-1]
            while phase0 + s['beatsPerMeasure'] <= first:
                phase0 += s['beatsPerMeasure']
            if phase0 < first:
                phase0 += s['beatsPerMeasure']
        for b in range(phase0, len(beats), s['beatsPerMeasure']):
            bar_starts.append(b)
        sec_out.append(dict(name=s['name'], startTime=round(start, 4), bpm=s['bpm'], beatsPerMeasure=s['beatsPerMeasure'],
                            startNewMeasure=s['startNewMeasure'], firstBeat=first))
    bar_starts = sorted(set([0] + bar_starts))
    return dict(beats=[round(b, 5) for b in beats], beatsPerMeasure=bpms, barStarts=bar_starts, sections=sec_out,
                source='Koreography tempo sections of the Hard chart')


def music_rows(feat):
    """The per-sixteenth table (music/<Scene>.csv) from a features file: onset strength per layer, bar loudness."""
    st = feat['steps']
    n = len(st['mix'])
    beats = feat['grid']['beats']
    bar_of_beat = {}
    for b in feat['bars']:
        for j in range(b['beats']):
            bar_of_beat[b['firstBeat'] + j] = (b['bar'], j, b['loud_db']['mix'])
    rows = []
    for k in range(n):
        beat = k // 4
        bb = bar_of_beat.get(beat, (None, None, None))
        t = None
        if beat < len(beats):
            nxt = beats[min(beat + 1, len(beats) - 1)]
            t = round(beats[beat] + (k % 4) * ((nxt - beats[beat]) / 4), 3)
        r = {'step': k, 't': t, 'beat': beat, 'bar': bb[0], 'beat_in_bar': bb[1], 'sub': k % 4, 'bar_db': bb[2]}
        for layer in LAYERS:
            r[layer] = round(st[layer][k], 2)
        rows.append(r)
    return rows


def structure(feat, bpm):
    S = feat['structure']
    return {'bpm': bpm, 'segments': S['segments'], 'repeat_of': S['repeat_of'], 'novelty': S['novelty'],
            'events': feat['events'], 'key': feat.get('key'),
            'bars': [{'bar': b['bar'], 'time': b['time'], 'db': b['loud_db']['mix'], 'vocal_presence': b.get('vocal_presence'),
                      'flags': b.get('flags'), 'feel': b.get('feel')} for b in feat['bars']]}


def _listen_official():
    path = C.REPO / 'tools' / 'official_study' / 'listen_official.py'
    spec = importlib.util.spec_from_file_location('listen_official', path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _analyse(job):
    return _listen_official().analyse(job)


def run(game_file, out=None, scenes=None, features=False, features_python=None, demucs_python=None, jobs=4,
        log=print):
    C.configure(out, game_file)
    if C.OBB is None or not Path(C.OBB).is_file():
        raise C.StudyError('songs reads your own game file: --game-file PATH')
    if not (C.CHARTS / 'INDEX.json').is_file():
        raise C.StudyError('run the charts step first: python3 -m gunkata study --only charts --game-file ...')
    vgm = decoder()
    if features and not features_python:
        raise C.StudyError('--features needs --features-python (the study venv\'s python; tools/song_features.py '
                           '--help has the install lines)')
    out_songs = C.OUT / 'songs'
    out_songs.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix='gunkata-songs-'))
    log('songs: audio is decoded to %s and deleted after; only the tables are kept' % tmp)
    try:
        with zipfile.ZipFile(C.OBB) as z:
            xml = z.read(XML).decode('utf-8', 'replace')
            mapping = scene_wem(xml, C.CHARTS)
            todo = sorted(s for s in mapping if not s.startswith(SKIP) and (not scenes or s in scenes))
            index_path = out_songs / 'INDEX.json'
            index = json.loads(index_path.read_text()) if index_path.is_file() else {}
            index.setdefault('audio', {})
            index['scene_wem'] = mapping
            canon = {}
            for s, w in sorted(mapping.items()):
                canon.setdefault(w, s)
            index['scene_recording'] = {s: canon[w] for s, w in mapping.items()}
            # One recording at a time (a few in parallel): decode, measure every scene that uses it, delete.
            by_wem = {}
            for s in todo:
                by_wem.setdefault(mapping[s], []).append(s)
            wems = sorted(by_wem)
            for i in range(0, len(wems), max(1, jobs)):
                batch = wems[i:i + max(1, jobs)]
                decoded = {}
                for wem in batch:
                    src = z.extract(WEM % wem, tmp)
                    wav = tmp / ('%s.wav' % wem)
                    subprocess.run([vgm, '-o', str(wav), src], check=True, stdout=subprocess.DEVNULL)
                    os.remove(src)
                    decoded[wem] = wav
                job_list = [(s, str(C.CHARTS / ('%s_Hard.json' % s)), str(decoded[w]), str(out_songs / ('%s.json' % s)))
                            for w in batch for s in by_wem[w]]
                with ProcessPoolExecutor(max(1, jobs)) as pool:
                    for row in pool.map(_analyse, job_list):
                        log('%-24s kick lands %6s ms (spread %5s)  %3d bars  audio-songLength %+.2f s' % row)
                if features:
                    _features([s for w in batch for s in by_wem[w]], mapping, decoded, features_python,
                              demucs_python, tmp, log)
                for wav in decoded.values():
                    wav.unlink()
            for s in todo:
                d = json.loads((out_songs / ('%s.json' % s)).read_text())
                index['audio'][s] = {'wem': mapping[s], 'seconds': d['duration']}
            index_path.write_text(json.dumps(index, indent=1))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    from . import index as charts_index
    charts_index.main(C.OUT)


def _features(todo, mapping, decoded, python, demucs_python, tmp, log):
    stems_root = tmp / 'stems'
    grids = tmp / 'grids'
    grids.mkdir(exist_ok=True)
    for d in ('features', 'music', 'structure'):
        (C.OUT / d).mkdir(exist_ok=True)
    separated = {}
    for scene in todo:
        wem = mapping[scene]
        if wem not in separated:
            subprocess.run([demucs_python or sys.executable, '-m', 'demucs', '-o', str(stems_root), str(decoded[wem])],
                           check=True)
            separated[wem] = stems_root / 'htdemucs' / wem
        gd = GRID_DIFFICULTY.get(scene, 'Hard')
        meta = json.loads((C.CHARTS / ('%s_%s.json' % (scene, gd))).read_text())['meta']
        song = json.loads((C.OUT / 'songs' / ('%s.json' % scene)).read_text())
        g = official_grid(meta, song['duration'])
        g['source'] = 'Koreography tempo sections of the %s chart' % gd
        gp = grids / ('%s.json' % scene)
        gp.write_text(json.dumps(g))
        fp = C.OUT / 'features' / ('%s.json' % scene)
        subprocess.run([python, str(C.REPO / 'tools' / 'song_features.py'), str(decoded[wem]), '--stems',
                        str(separated[wem]), '--grid', str(gp), '--name', scene, '-o', str(fp)], check=True)
        feat = json.loads(fp.read_text())
        rows = music_rows(feat)
        with open(C.OUT / 'music' / ('%s.csv' % scene), 'w', newline='') as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0]))
            w.writeheader()
            w.writerows(rows)
        bpm = json.loads((C.CHARTS / ('%s_Hard.json' % scene)).read_text())['meta']['tempoSections'][-1]['bpm']
        (C.OUT / 'structure' / ('%s.json' % scene)).write_text(json.dumps(structure(feat, bpm)))
        log('   features %s' % scene)
    shutil.rmtree(stems_root, ignore_errors=True)
