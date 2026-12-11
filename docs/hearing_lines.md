# Hearing the lines: `tools/hear_lines.py`

The other hearing tools follow the drums well and the melodic lines badly. This tool is for the lines: the lead, the riff, the horn call, the big accent under a held note. It was built in a hearing lab against times a person had pinned by ear on click and spoken-number clips, and this page says how far it gets and where it must hand over to the ear. Everything it prints is a candidate for the ear check ([hearing.md](hearing.md), section 8), never a finding.

```sh
python3 tools/hear_lines.py local-scenes/song.wav --stems local-scenes/separated/htdemucs/song \
  --bpm 120 --offset 0.17 --downbeat 0 -o local-scenes/song.lines.json \
  --csv local-scenes/song.lines.csv --markdown local-scenes/song.lines.md --pictures local-scenes/lines/
```

It needs numpy, scipy, Pillow (for the pictures) and ffmpeg. About ten seconds a song and layer. Its outputs contain nothing of the recording but times and levels; the pictures are drawn from the recording, so keep them in `local-scenes/`.

## What it measures

**Note starts by new pitch, not by loudness.** Each layer (the mix and every stem) is turned into a pitch picture: 24 bands an octave from 40 Hz to 8 kHz, long windows low and short windows high. A note start is energy appearing in pitch bands that were quiet over the previous 120 ms. So:

- a held note that swells is not a note (nothing new appears);
- a soft note on a new pitch is a note, even with no jump in loudness and between drum hits;
- a legato change of pitch is a note;
- the end of a note is not a note (the layer falls away after it);
- a weaker peak in the shadow of a stronger one just before it is marked as its echo.

Each note has:

| Field | Meaning |
|---|---|
| `time` | Seconds of the recording, at the half-rise of the attack plus 8 ms (the constant that centred it on the ear pins) |
| `strength` | 0 to about 1 inside its passage: 1 is the passage's strong notes. Use it for graded emphasis |
| `song` | The same peak on the whole song's scale (1 is a top moment of the mix), comparable across layers |
| `attack` | `sharp` or `soft` |
| `confidence` | `high` (strength 0.5 or more), `medium` (0.3 to 0.5), `low` (0.12 to 0.3) |

**Passages.** Two bars each with a grid (four seconds without). For every stem: its share of the loudness, its clear notes and their mass. `follows` is a proposal: the melodic stem (`other`, `vocals`, `guitar`, `piano`) when it carries at least two clear notes, otherwise the rhythm stem that does; `also` names a second layer that carries accents in the same passage. It is the designer's starting point, not a decision.

**Reasons to ask the ear**, per passage, merged into runs:

- no note of the followed line stands out;
- its notes are faint on the song's scale;
- it is dense and even;
- a line is loud but held, with no attacks of its own (and how many hits another layer has under it).

**The song's form.** Change points (a layer enters, leaves or changes level by register, with the layer that changed most) and builds (the top end climbing for three seconds or more).

**Reading pictures** (`--pictures`): for each passage to ask about (every passage with `--all-pictures`), each layer's pitch picture over three curves (loudness, rise, new pitch) at 400 pixels a second, with the candidate notes as numbered lines and `KEY.txt` giving each line's time. Read them yourself before you ask anyone: a line in the middle of a stripe is a sustain; a held stripe in one layer with tall hits in another layer under it is a held note answered on the other layer's hits.

## Measured accuracy

Against 64 ear-pinned note starts and 12 ear-rejected times (sustains of held notes, candidates the person said were on nothing, pins he moved) on three recordings: a brass line without drums, a fast synth riff, and accents under a held horn. The pins are themselves only good to about 50 ms: several sit 60 to 80 ms after the attack the pictures show. Recall is the share of pinned notes found; precision is measured only in the stretches where the pins are complete. "Held out" means the threshold and the timing constant were chosen on the other recordings.

| Method | Found within 60 ms | within 100 ms | within 30 ms | Precision | Rejected times answered | Notes in a confirmed silence |
|---|---|---|---|---|---|---|
| This tool, the right layer named, strength 0.3 or more | 0.81 | 0.88 | 0.70 | 0.73 | 1 of 12 | 0 |
| The same, held out | 0.81 | 0.89 | 0.72 | 0.71 | 1 of 12 | 0 |
| This tool, its own `follows` layer | 0.77 | 0.83 | 0.69 | 0.72 | 2 of 12 | 0 |
| This tool on the mix alone (no stems) | 0.69 | 0.78 | 0.56 | 0.83 | 1 of 12 | 0 |
| The onset list of `song_notes.py`, melodic stem, everything | 0.97 | 1.00 | 0.33 | 0.23 | 6 of 12 | 15 |
| The same, held out | 0.59 | 0.64 | 0.48 | 0.49 | 4 of 12 | 0 |
| A note transcriber on the melodic stem, everything | 0.73 | 0.83 | 0.66 | 0.19 | 8 of 12 | 23 |
| The best pair of off-the-shelf detectors agreeing, held out | 0.69 | | 0.62 | 0.62 | 0 of 12 | 0 |
| A large multi-instrument transcriber on the mix (two recordings only) | 0.42 | 0.47 | 0.23 | 0.75 | 1 of 12 | 1 |

- **Sustains.** None of the four pinned swells of held notes was reported as a note.
- **Confidence.** In the stretches where the pins are complete, in the two clear passages every `high` note (36 of 36) and 12 of 14 `medium` notes were within 100 ms of a pinned note; 8 of 32 `low` notes were. In a soft, busy passage 2 of 7 `high` notes were: the tool flags that kind of passage ("faint on the song's scale"), and its notes there are not to be trusted.
- **Timing.** The mean error is under 10 ms, and seven in ten pinned notes are found within 30 ms, which is about what the pins allow.

## What it cannot hear

- **Which layer the ear follows when two carry something.** A horn figure a person heard as three hits was one horn attack and then a held note; his second and third hits were low drum hits under it, which separation puts in the drum stem. The tool finds all three (within 50 ms), but in the drum stem and the mix; its `follows` proposal for that passage is the horn's stem, where they are not, and it does not flag the passage (it shows `+drums`). Look at the picture of such a passage, and ask.
- **A continuous choir or pad.** No attacks, no notes: the tool says "loud but held" and that is all it knows. Ask the ear where the phrases turn.
- **Soft, busy passages.** Flagged, not solved.
- **Stutters and glitches.** A detector for gated gaps found none of the three stutter passages a person named on one recording. `tools/hear_gestures.py` (below) tries again and still finds none of four at the stated times.
- **Layer entries that are not a change of level.** Change points caught 7 of 11 places a person named where "things change", with 15 change points reported in all on those two recordings; a new sound entering quietly (an effect, a run of horns over the same groove) was missed.
- **Which sound is a horn.** It knows pitch bands and layers, not instruments.
- A better separator did not help: three newer separators (two transformer models and a fine-tuned Demucs) were within noise of `htdemucs` on the same pins.

## The pictures, read by an assistant

Tested blind: assistants given only the pictures of twelve passages, no pins, no audio.

- **Reading note times off the pictures** works about as well as the tool and no better: with the curves under the pitch picture, 0.67 to 0.88 of the pinned notes within 60 ms at a precision of 0.45 to 0.74; without the curves, precision fell to 0.38 to 0.53.
- **Checking a list of numbered lines** is the useful form: a reader called 82 to 89 % of the lines on pinned notes "note", 1 of 23 lines planted on nothing, and 1 to 3 of the 12 lines on sustains and rejected times. It does not settle dense passages: there the reader called a quarter to a half of the tool's unpinned candidates notes.

So: use the pictures to throw out cues that sit on nothing and to see which layer a hit lives in. Do not use them in place of the ear.

## The ear check for a passage

One clip a passage, in the order that has worked:

1. **A numbered clip.** The passage with two seconds before it, at full speed, a spoken number on each candidate (`high` and `medium` notes of the followed layer; at most nine). Ask: which numbers are notes, which sit on nothing, and is a note missing? Slow it to 60 to 75 % only when the notes come faster than about five a second.
2. **Only if a time is disputed, variants.** The same clip three or four times with the disputed clicks moved together: 30 to 60 ms steps for a sharp attack, 60 to 125 ms for a swell (a slow brass or string attack is heard 20 to 90 ms after it starts, and listeners differ by about 30 ms). Ask which one clicks with the sound.
3. **Mark only what the person says.**

On four recordings the tool flagged 3 to 13 passages each (7 on average). With one numbered clip for each confirmed figure, that is about ten clips of twelve seconds a song.

## Gestures: `tools/hear_gestures.py`

A listener describing a song does not list note starts. He says "the bass cuts out and comes back", "a stutter", "a build", "the riff changes", "laser sounds come in", "a note held". This tool reads the same pitch pictures for those gestures, so that a passage can be designed as movement that answers what the music is doing ([the body score](#the-body-score)), not only when its notes fall.

```sh
python3 tools/hear_gestures.py local-scenes/song.wav --stems local-scenes/separated/htdemucs/song \
  --bpm 120 --offset 1.17 -o local-scenes/song.gestures2.json --markdown local-scenes/song.gestures2.md
```

`--offset` is the time of the first downbeat in seconds. Numpy, scipy and ffmpeg; ten to fifty seconds a song. Without `--stems` it reads the mix alone and treats the mix's low, middle and top registers as layers. The outputs hold times and words only. Every line is a candidate for the ear.

| Type | What is measured |
|---|---|
| `DROPOUT`, `RETURN`, `ENTRY`, `EXIT`, `SINGLE_HIT` | A layer falls 20 dB under its own playing level for 1.5 beats or more (and longer than its own usual gaps), comes back, enters, leaves for good; a stretch under a beat long alone in such a gap is a lone hit. Reported for drums and bass at any length, for melodic stems from two bars |
| `SILENCE` | The mix 24 dB down for 1.5 beats (`silent`), or no clear note start in any layer for four beats (`still`: a tail ringing out, a held chord) |
| `IMPACT` | The mix's next beat 5 dB over the two beats before, at a top level |
| `RISER` | Top end, brightness, level or note rate of one layer climbing as a ramp (not a step) over 3 to 12 s; slow upward pitch glides |
| `STUTTER` | `gate`: one sound repeated in even pulses faster than 0.8 of a beat, the same picture on each pulse, in at most a few places of the song (a layer that does it everywhere gets one `TEXTURE` line); `cut`: a sustained layer cut dead and back within two beats |
| `HELD` | A clear note with no new attack in its layer for a second and two beats, its level kept; what other layers hit under it |
| `OSTINATO`, `BREAK` | A one- or two-bar figure (new-pitch picture on sixteenths) repeating three times or more, with its count; a half bar where the figure breaks off and the old one returns |
| `RIFF_CHANGE`, `HANDOVER`, `LEVEL` | A layer's figure or its sound changing at a bar line while its level stays within 6 dB; the note mass passing from one melodic stem to another; a lasting step of 4 dB in a layer |
| `CHIRP` | Fast pitch sweeps above 1 kHz in the mix ("laser" sounds), where they come thick |
| `WOMP` | Bass notes with a slow attack or a filter sweep. Not usable: see below |
| `CLIMAX`, `ENDING` | The top stretches by level, top end and note rate together; whether the song fades, stops cold, thins, or ends at its top |

### Measured against a listener's own description

Two recordings, 34 moments one listener had named with a time ("at 47/48 seconds there's kind of a stutter", "the bass cuts out till 1:06 with one bass hit"). A moment counts as found when a detection of the right type falls inside his stated time, widened by the slack his wording gives (one to two seconds). Half the thresholds were chosen on one recording before the other was run; the second column is that first, untouched run on the held-out recording.

| Gesture | Found, both recordings | Held-out run | What to know |
|---|---|---|---|
| Layer cuts out / comes back | 9 of 10 | 1 of 2 | The reliable one. The listener's "bass" was sometimes the kick: the tool names the stem, the ear names the weight |
| Lone hit in a gap | 0 of 1 (1 of 1 with one more second) | | Found, 1.1 s from his stated time |
| Held note | 3 of 3 | 3 of 3 | |
| Silence | 1 of 1 | 0 of 1 | His "silence" was a tail ringing out at -3 to -9 dB for four seconds: only the `still` kind finds it, added after the held-out run |
| The big hit | 1 of 1 | 1 of 1 | Impacts are reported about every 15 to 30 s, so one near a named time proves little |
| Laser sweeps | 2 of 2 | 0 of 2 | Found only after the detector was pointed at the top of the mix: the separated stems do not hold them |
| A figure repeating N times | 1 of 1 | | Counted 10 of his 11 |
| The top of the song at its end | 1 of 1 | | |
| Riff change | 1 of 2 | 1 of 1 | A change inside a bar (half a bar of a new figure) is missed |
| Build, run-up, walk-up | 4 of 4 named, none above chance | the same | It reports builds over most of a song; a hit means nothing. Not perceived |
| Stutter | 0 of 4 (1 of 4 with one more second) | 3 of 3, all at chance | The one it finds is a held chord re-struck in sixteenths while the drums are out. Fast re-trigger buzzes are not found: on a distorted bass or brass the same test fires hundreds of times |
| Womps | 0 of 1 | 0 of 1 | Fires on most bass notes |

In all, 26 of 34 at his tolerance, but only 10 of those from a type that fires rarely enough for the match to mean something (a detection of that type would land on a random moment less than half the time), plus the long drop-outs, whose spans match his within two seconds. An assistant given only this tool's listing and the pictures, with no notes and no audio, named 18 of the 34 in its own list of twenty moments a song: every cut, return, silence, held note and big hit; one of two laser passages; no stutter at his time, no build, no womp.

So: **layers leaving and returning, lone hits, stillness, held notes, impacts and laser sweeps are perceived; stutters, builds and womps are not.** For those, ask the ear: one clip with a spoken number at each candidate, as for notes.

### The body score

A passage is designed as what the body does before any enemy exists. One line a move: the time (on a measured note or gesture), the move as one token (`lean-left`, `lean-right`, `duck`, `rise`, `punch`, `sweep-left`, `sweep-right`, `snap-left`, `snap-right`, `step`, `again`, `hold`, `rest`), its amplitude, which layer and gesture it answers, what it was measured on, and the intent. `tools/cue_track.py --moves` speaks the moves over the song for the person's ear:

```sh
python3 tools/cue_track.py --audio local-scenes/clip.wav --cues body_score.txt --moves --words WORDS -o local-scenes/clip-moves.m4a
```

`WORDS` holds one mono 48 kHz WAV a move (`duck.wav`, `sweep-left.wav`); keep the words under half a second. A line whose move has no recording stops the run and names it.
