#!/usr/bin/env python3
"""Mix spoken words ("punch", "shot", "lean", "duck") onto a song, or onto a desk video, at the times of a cue list.

It catches, by ear, a chart whose cues do not sit with the music: every punch, shot, lean and duck is spoken on its time.

    python3 tools/cue_track.py --audio song.wav --cues cues.txt -o spoken.m4a [--words DIR]
    python3 tools/cue_track.py --audio song.wav --zip "local-scenes/Name.zip" --write-cues cues.txt -o spoken.m4a
    python3 tools/cue_track.py --video desk.mp4 --zip "local-scenes/Name.zip" -o desk-spoken.mp4

--zip makes the cue list from a built level instead of --cues: a duck bar is "duck", a pillar to lean round is "lean",
a shield guard is "PUNCH", and so is a four-hit that comes within 2.6 m ahead and 1.6 m of the lane and never fires;
every other enemy is "shot" on its due time. A pillar that is part of a gate asks for no
dodge and gets no word, only a gate note line. --write-cues saves that list. --video mixes the words onto the video's
own sound (music at --music gain), copies the picture stream untouched and writes -o as an .mp4 with AAC sound.

A cue line starts with the time in seconds and holds, after it, one of the verbs PUNCH, shot, lean or duck (the first one
found on the line is the cue's verb; anything after it is a free description). Other lines are ignored. Example:

    12.400  bar 3 beat 1.0  shot  enemy 1-hit x -3.0
    13.200  bar 3 beat 3.0  PUNCH shield guard

--moves reads a BODY SCORE's cue list instead: the second field of each line is a body move written as one token
(lean-left, duck, punch, sweep-left, snap-right, hold, rest, ...), and its word is the file <move>.wav in --words. Any
move with a recording there can be spoken; a line whose move has none stops the run and names it. Example:

    49.20  duck        bar 25 beat 1: the drums cut dead
    49.57  punch-left  the first pulse of the held chord

The words are four mono WAV files (punch.wav, shot.wav, lean.wav, duck.wav) whose word starts at sample 0, read from
--words, or from the folder $GUNKATA_WORDS names when --words is not given. Cues of one verb within 0.05 s of each other share one voice
(merged). A cue closer than --min-gap seconds to the one before is dropped from the audio, never from the list; of
two such cues a PUNCH, lean or duck wins over a shot. Music at 0.35, voice at 0.95 of full scale by default.
Needs numpy, scipy and ffmpeg. The audio is only read and mixed; keep recordings out of the tracked tree.
"""
import argparse, os, re, subprocess, sys, tempfile
from pathlib import Path

import numpy as np
from scipy.io import wavfile

VERBS = {'punch': 'punch', 'shot': 'shot', 'lean': 'lean', 'duck': 'duck'}
LINE = re.compile(r'^\s*(\d+(?:\.\d+)?)\b.*?\b(PUNCH|punch|shot|lean|duck)\b')
URGENT = {'punch', 'lean', 'duck'}
CLOSE_AHEAD, CLOSE_SIDE = 2.6, 1.6        # m: a close non-firing four-hit inside this is spoken as PUNCH


def parse_cues(lines):
    """[(seconds, word)] from cue-list lines."""
    cues = []
    for line in lines:
        m = LINE.match(line)
        if m:
            cues.append((float(m.group(1)), VERBS[m.group(2).lower()]))
    return sorted(cues)


MOVE_LINE = re.compile(r'^\s*(\d+(?:\.\d+)?)\s+([A-Za-z][A-Za-z-]*)\b')


def parse_moves(lines):
    """[(seconds, move)] from a body score's cue lines: the time, then the move as one token."""
    cues = []
    for line in lines:
        m = MOVE_LINE.match(line)
        if m:
            cues.append((float(m.group(1)), m.group(2).lower()))
    return sorted(cues)


def plan(cues, min_gap=0.3, merge=0.05):
    """(kept, merged, dropped): the cues that get a voice, how many shared one, how many were dropped for overlap."""
    kept, merged, dropped = [], 0, 0
    for t, w in sorted(cues):
        if kept and w == kept[-1][1] and t - kept[-1][0] < merge:
            merged += 1
        elif kept and t - kept[-1][0] < min_gap:
            if w in URGENT and kept[-1][1] not in URGENT:
                kept[-1] = (t, w)
            dropped += 1
        else:
            kept.append((t, w))
    return kept, merged, dropped


def cue_lines(events):
    """Cue-list lines (`seconds  bar  pos  verb  description`, after one header line) from pack events."""
    rows = []
    gates = set()
    for e in events:
        kind = e.get('kind')
        if kind == 'obstacle':
            otype = e.get('otype', '')
            if otype == 'pillar' and e.get('gate'):
                key = round(e['t'], 3)
                if key not in gates:
                    gates.add(key)
                    rows.append((e['t'], e.get('bar') or 0, e.get('pos') or 0.0, 'gate',
                                 'pillar pair walked through upright, no word'))
                continue
            verb = 'duck' if otype.startswith('duck') else 'lean'
            rows.append((e['t'], e.get('bar') or 0, e.get('pos') or 0.0, verb, f"{otype} {e.get('placement', '')}".strip()))
        elif kind == 'guard':
            rows.append((e['t_due'], e.get('bar') or 0, e.get('pos') or 0.0, 'PUNCH',
                         f"shield guard ends x {e.get('x_due') or 0:+.1f}"))
        elif (e.get('hits', 1) >= 4 and e.get('t_first_fire') is None and (e.get('ahead_due') or 99) <= CLOSE_AHEAD
              and abs(e.get('x_due') or 0) <= CLOSE_SIDE and abs(e.get('y_due') or 0) < .5):
            # a four-hit that comes to arm's reach and never fires is a punch the design means, as a shield guard is
            rows.append((e['t_due'], e.get('bar') or 0, e.get('pos') or 0.0, 'PUNCH',
                         f"{kind} 4-hit at arm's reach, never fires, ends x {e.get('x_due') or 0:+.1f}"))
        else:
            fires = 'yes' if e.get('t_first_fire') is not None else 'no'
            rows.append((e['t_due'], e.get('bar') or 0, e.get('pos') or 0.0, 'shot',
                         f"{kind} {e.get('hits', 1)}-hit x {e.get('x_due') or 0:+.1f} y {e.get('y_due') or 0:.1f} "
                         f"at {e.get('ahead_due') or 0:.0f} m, {e.get('arrival', '?')}, fires {fires}"))
    rows.sort(key=lambda r: (r[0], r[3]))
    lines = ['# seconds  bar  pos  verb  description']
    lines += [f'{t:8.2f}  {b:3d}  {round(p, 2) + 0.0:5.2f}  {v:5s}  {w}' for t, b, p, v, w in rows]
    return lines


def cues_from_zip(path):
    """Cue-list lines of a built level ZIP (see cue_lines)."""
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from gunkata.body import pack
    return cue_lines(pack.from_zip(path)['events'])


def load_words(folder, names=None):
    words = {}
    for w in (set(VERBS.values()) if names is None else set(names)):
        f = Path(folder) / ('%s.wav' % w)
        if not f.exists():
            raise SystemExit('no recording for the word "%s" in %s (it needs %s.wav)' % (w, folder, w))
        sr, x = wavfile.read(str(f))
        x = x.astype(np.float32) / (32768.0 if x.dtype == np.int16 else 1.0)
        words[w] = x / (np.abs(x).max() + 1e-9)
    return words


def lay_words(y, cues, words, rate, voice):
    """Add each cue's word at voice gain into the float signal y, in place."""
    for t, w in cues:
        i = int(round(t * rate))
        if 0 <= i < len(y):
            v = words[w] * voice
            n = min(len(v), len(y) - i)
            y[i:i + n] += v[:n]
    return y


def media_seconds(path):
    out = subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'default=nw=1:nk=1',
                          str(path)], check=True, capture_output=True, text=True).stdout.strip()
    return float(out)


def voice_video(video, cues, words, out, music=0.35, voice=0.95, sr=48000):
    """Write out (.mp4): the video's picture copied, its sound at music gain with each cue's word on top."""
    n = int(round((media_seconds(video) + 0.5) * sr))
    y = lay_words(np.zeros(n, np.float32), cues, words, sr, voice)
    with tempfile.TemporaryDirectory() as td:
        wav = os.path.join(td, 'voice.wav')
        wavfile.write(wav, sr, (np.clip(y, -1, 1) * 32767).astype(np.int16))
        subprocess.run(['ffmpeg', '-nostdin', '-loglevel', 'error', '-y', '-i', str(video), '-i', wav, '-filter_complex',
                        '[0:a]volume=%g[a];[a][1:a]amix=inputs=2:duration=first:normalize=0[o]' % music,
                        '-map', '0:v', '-map', '[o]', '-c:v', 'copy', '-c:a', 'aac', '-b:a', '160k', str(out)],
                       check=True)


def mix(audio, cues, words, out, music=0.35, voice=0.95, sr=48000):
    """Write out (.m4a, or .wav) holding the audio at music gain with each cue's word on top."""
    out = str(out)
    with tempfile.TemporaryDirectory() as td:
        wav = os.path.join(td, 'mix.wav')
        subprocess.run(['ffmpeg', '-nostdin', '-loglevel', 'error', '-y', '-i', str(audio), '-ar', str(sr), '-ac', '1', wav],
                       check=True)
        rate, x = wavfile.read(wav)
        y = lay_words(x.astype(np.float32) / 32768.0 * music, cues, words, rate, voice)
        pcm = (np.clip(y, -1, 1) * 32767).astype(np.int16)
        if out.endswith('.wav'):
            wavfile.write(out, rate, pcm)
        else:
            wavfile.write(wav, rate, pcm)
            subprocess.run(['ffmpeg', '-nostdin', '-loglevel', 'error', '-y', '-i', wav, '-c:a', 'aac', '-b:a', '160k', out],
                           check=True)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--audio', help='the song (required unless --video is given)')
    ap.add_argument('--video', help='a desk video: mix the words onto its own sound and copy its picture')
    src = ap.add_mutually_exclusive_group(required=True)
    src.add_argument('--cues', help='cue list text file')
    src.add_argument('--zip', help='a built level ZIP: make the cue list from its chart')
    ap.add_argument('--write-cues', help='with --zip: save the cue list made from the level to this file')
    ap.add_argument('-o', '--out', required=True)
    ap.add_argument('--words', default=os.environ.get('GUNKATA_WORDS'),
                    help='folder of punch.wav, shot.wav, lean.wav and duck.wav (default: $GUNKATA_WORDS)')
    ap.add_argument('--moves', action='store_true',
                    help='the cue list is a body score: each line is "seconds move ..." and the word is <move>.wav in --words')
    ap.add_argument('--min-gap', type=float, default=0.3)
    ap.add_argument('--music', type=float, default=0.35)
    ap.add_argument('--voice', type=float, default=0.95)
    a = ap.parse_args(argv)
    if not a.audio and not a.video:
        ap.error('give --audio SONG (or --video DESK.mp4)')
    if a.write_cues and not a.zip:
        ap.error('--write-cues needs --zip')
    if not a.words:
        ap.error('give --words DIR or set GUNKATA_WORDS to the folder of the four word recordings')
    if a.zip:
        lines = cues_from_zip(a.zip)
        if a.write_cues:
            Path(a.write_cues).write_text('\n'.join(lines) + '\n', encoding='utf-8')
    else:
        lines = Path(a.cues).read_text(encoding='utf-8').splitlines()
    cues = parse_moves(lines) if a.moves else parse_cues(lines)
    kept, merged, dropped = plan(cues, a.min_gap)
    words = load_words(a.words, {w for _, w in kept} if a.moves else None)
    if a.video:
        voice_video(a.video, kept, words, a.out, a.music, a.voice)
    else:
        mix(a.audio, kept, words, a.out, a.music, a.voice)
    print('cues %d, voiced %d, merged %d, dropped for overlap %d -> %s' % (len(cues), len(kept), merged, dropped, a.out))
    return {'cues': len(cues), 'voiced': len(kept), 'merged': merged, 'dropped': dropped}


if __name__ == '__main__':
    main()
