# Hearing before design

Hearing builds a map of a recording before anyone chooses a chart or a world. The map identifies the grid, changes in
the music and figures that return. It gives the designer a place to start and gives the person something to check.

The assistant cannot hear. Measurements find candidates; the person's ear confirms them. A note detector can miss a
slow attack, split one sound into several notes or put it late. A section letter is an estimate, not a name for a
musical passage. Do the ear check before design, including for sounds the person names that the analysis missed. Do
not guess which sound the person means.

Keep the recording and everything derived from it in `local-scenes/`. The person supplies the recording; do not
download it. See [CLAUDE.md](../CLAUDE.md) for the full workflow and the source link to request. Use the same
recording for all the commands below.

## What the designer needs and where it comes from

| Needed | Where to find it |
| --- | --- |
| Grid and downbeat | `rhythm` estimate, checked against the recording and its returns |
| Sections and returns | `hear map` section table and repeated letters, checked by ear |
| Loudness per bar in three classes | `hear map` loudness columns |
| Drums entering and leaving, dead stops, fills | `listen.py` patterns and event notes |
| Drum hits by class | `song_notes.py` and the map's `drums_notes` cells |
| Big moments | `listen.py` jumps and the map's `events` column |
| Rests and the fade | Bar loudness, drum patterns and the recording's ending |
| Motifs that are not drums | `hear motifs` (notes), `hear stabs` (audio), gestures, layer clips and the person's ear; `hear like` for the other statements once one is confirmed |
| Hits in passages with no drums | `hear stabs` drumless lists (D1, D2...), checked by ear |
| Sixteenths a first-party charter would most likely answer (a proposal) | `hear salience`, and its column in `hear map` |

## 1. Find the grid

```sh
python3 -m gunkata rhythm local-scenes/song.wav -o local-scenes/song.rhythm.json
```

Read the estimated BPM, offset and confidence in `grid`. The offset is the first beat in seconds; the first sound can
be a pickup. Check the beat against the recording at the beginning and near the end. Check which beat starts a bar at
several returns; use that as the downbeat. Correct drift before relying on bar numbers. A low confidence or a drifting
grid needs the person's help. The commands below use 120 BPM, an offset of 0.17 seconds and downbeat 0 as examples.
Replace them with the checked values.

## 2. Separate the recording

```sh
python3 -m demucs -n htdemucs_6s -o local-scenes/separated local-scenes/song.wav
```

This writes six WAV layers under `local-scenes/separated/htdemucs_6s/song/`. They are drums, bass, guitar, piano,
other and vocals. Read the separator's output for failures and check which files exist. Separation is imperfect: a
sound can leak into another layer or be missing. If six stems are unavailable, record that gap and use the available
inputs.

## 3. Map drums and loudness

```sh
python3 tools/listen.py local-scenes/song.wav --bpm 120 --offset 0.17 --downbeat 0 \
  --stems local-scenes/separated/htdemucs_6s/song --json local-scenes/song.accents.json
```

Read every bar, not just the loudest ones. The pattern marks kick, snare and other detected hits on sixteen steps.
Read the event notes for kick entries and exits, fills, dead stops and level jumps. Find quiet bars, the biggest jumps
and the fade. Without stems the tool falls back to frequency bands of the mix; say so in the hand-off.

## 4. Find notes and syllables

```sh
python3 tools/song_notes.py local-scenes/song.wav \
  --stems local-scenes/separated/htdemucs_6s/song -o local-scenes/song.notes.json
```

Read the output for missing dependencies or stems. The JSON holds drum hits by class, note onsets by stem, syllable
timings and loudness. It does not keep sung words. Onsets and pitches are estimates, especially for sustained or
overlapping sounds. If notes cannot be made, the bar map can still be written, but the motif finder lacks its note
input.

## 5. Find slow gestures

```sh
python3 tools/song_gestures.py --stems local-scenes/separated/htdemucs_6s/song \
  --mix local-scenes/song.wav --bpm 120 --offset 0.17 --downbeat 0 \
  -o local-scenes/song.gestures.json --sheet
```

Read the printed sheet for swells, sweeps and pans, their timing and recurring gestures. These are candidates for
listening, not confirmed cues. A gesture file counts bar and beat from zero; the map converts them to musical
counting.

## 6. Make the bar map

```sh
python3 -m gunkata hear map --accents local-scenes/song.accents.json \
  --notes local-scenes/song.notes.json --gestures local-scenes/song.gestures.json \
  -o local-scenes/song.map.csv --markdown local-scenes/song.map.md --json local-scenes/song.map.json
```

The JSON map belongs in `local-scenes/` and supplies the body model. When the section letters give fewer than one section
in 32 bars (without notes they often give one or two for a whole song), the map guesses boundaries from sustained
loudness and drum changes (at least 4 bars held, sections at least 8 bars, the same loudness and drum state the same
letter) and warns you, in the terminal and the Markdown header, to check them by ear. On one test song without notes
the guess still gave only two sections and was not used: then cut the passages from the rows yourself.
Read the Markdown header, section summary, every row and the legend. The loudness classes compare each bar with the
recording's loud reference. The section letters can recur when the music returns; check those returns by ear. Read the
drum patterns beside the notes, lead, voice and slow gesture columns. The `events` column marks big moments; check the
bars leading into them too. Omit `--notes` or `--gestures` if that file is unavailable and note the empty columns.

## 7. List recurring figures

```sh
python3 -m gunkata hear motifs --accents local-scenes/song.accents.json \
  --notes local-scenes/song.notes.json --gestures local-scenes/song.gestures.json \
  -o local-scenes/song.motifs.csv --markdown local-scenes/song.motifs.md
```

Read each figure's period, beats, bars, evidence and confidence. The table lists every statement, including predicted
gaps with no detected evidence. The finder over-reports by design; a `sure` label is still a candidate for the ear. A
figure that has no detectable notes or gestures can be missing entirely.

### What to expect from the motif list

On one song the finder listed twelve candidate figures. A listener had pinned a slow-attack brass stab by ear on the
first beat of eight bars. The finder found it on all eight, but a sixteenth late (beat 1.25), inside a wider figure
that also sounded on eight other bars where the listener heard nothing special. A three-note answer the listener
pinned two bars later was not found at all: its notes were no stronger than the same beats in the bars around it. The
other eleven candidates were repeating parts of the eight-bar phrase, including riffs and bass figures.

The list is where the ear check starts. Every statement the design answers must be confirmed or pinned by the person.
When the person names a sound that is not listed, pin it with `layers` and `variants`; never guess.

## 7b. List stabs from the audio

```sh
python3 -m gunkata hear stabs --accents local-scenes/song.accents.json --audio local-scenes/song.wav \
  --stems local-scenes/separated/htdemucs_6s/song -o local-scenes/song.stabs.csv --markdown local-scenes/song.stabs.md
```

The note finder reads note onsets, so a horn whose notes are no stronger than the notes on the same beats of the
bars around it is invisible to it. `hear stabs` reads the audio instead (numpy and scipy only; a few seconds a song).
It takes the mix and, from a Demucs folder, `other` (with a six-stem folder's guitar and piano added back) and
`bass`. Every sixteenth of every bar gets two scores, compared with the same sixteenth one to three bars either side:

- `onset`: a new held note starts there, in a low, middle or high band, more than at that sixteenth nearby;
- `entry`: a sound there adds energy over the most similar of those bars: a new timbre over a riff that keeps the
  same rhythm. It is placed only to the sixteenth, because a held sound adds energy for as long as it rings.

`S` figures are sixteenths that score high every 4, 8 or 16 bars (at least three times). `D` lists are the
strongest onsets of each passage of two or more bars where the accent map has no kick or snare: nothing in the drum
map answers them, and contrast with nearby bars cannot find a figure that is the whole passage. The CSV has the same
columns as the motif CSV, so `tools/ear_clip.py` makes click clips from it.

What it found, measured against sounds a listener pinned by ear (a hit counts as found within 60 ms):

| Song and sound | Result |
| --- | --- |
| Halo: lone low-horn stab on beat 1 of eight bars | 8 of 8, in one figure with 4 more heard statements (six-stem folder; 8 of 8 with four stems; 7 of 8 from the mix alone) |
| Halo: three-note horn answer on beats 1, 2.5 and 4.25 of eight bars | 8 of 24: the last note in 5 bars, the first in 3, the middle note in none, in a figure with 10 more statements (2 of 24 with four stems, 0 from the mix alone) |
| Genesis: "big horn, dun dun dun" near 25 s, in a passage with no drums | the drumless list D2 has 23.9 s and 25.7 s; a third low hit near 27.0 s visible in the spectrogram is not listed. The listener has not confirmed which hits he meant |
| Synthetic tests (tests/test_hear_stabs.py) | a stab every eight bars and the outer notes of a three-note figure are found within 60 ms; a bed with no stab gives no figure |

The middle note of the three-note answer lands on the same sixteenth as a riff note in every bar around it and
differs from it only in pitch and timbre after the attack; the synthetic test reproduces this, so it is a limit of
the method, not of one song. Such a note is not listed; when the person hears more notes in a figure than it shows,
offer timings with `variants`. Most of the method (the two scores, how figures are assembled, the threshold of 2)
was chosen while looking at the Halo recording, so the Halo numbers flatter it; on the other recordings nothing has
been confirmed by ear yet. Some songs give only two or three figures: that says the finder heard little that stands
out from the bars around it, not that the song has no stabs.

Taken together, on the Halo recording the two finders placed about half of the hits a listener had pinned (16 of 32:
all eight lone stabs, 8 of the 24 notes of the triple). Two open-source note-transcription models were tried on the
same sounds and did worse than `hear stabs`. Do not expect a better model to replace the ear check.

### More like this one

Once the person has confirmed one statement of a figure, `hear like` ranks the others:

```sh
python3 -m gunkata hear like --audio local-scenes/song.wav --stems local-scenes/separated/htdemucs/song \
  --bpm 120 --offset 0.17 --downbeat 0 --seed 23.92,25.71,26.22,27.05 -o local-scenes/ear/like-horn
```

`--seed` takes the hits in seconds or as `BAR:BEAT` on the grid; a second `--seed` adds another confirmed statement
of the same figure. `--stems` may be given twice (a four-stem and a six-stem folder). It needs numpy, scipy and
ffmpeg only (its constant-Q spectrogram matches the librosa one the method was developed on to within a constant);
a song takes 5 to 20 seconds. Two matchers score every instant of the recording:

- **pitch**: the semitones that rise at each seed hit and the new spectrum after it, against the same place one to
  three bars either side, on each layer (mix, `other`, the six-stem `other`, `bass`) and three scorings; the view
  whose twelve best matches fall most often at the seed's place in the bar is kept. It finds a figure played on the
  same notes.
- **timbre**: the shape of the new sound after each hit (harmonic envelope, attack, octave bands, how much of it is in
  the bass layer) whatever its pitch, with the seed's rhythm. It finds a figure that changes note from hit to hit.

Each matcher's cutoff is the 99th percentile of its score at 2000 random instants of the same song. A candidate's
strength is 0 at that cutoff and 1 at the seed's own level, and the better of the two ranks it. Candidates at the
seed's place in the bar are listed first, then the rest: a figure that recurs, recurs on the grid. The list gives
both scores, the matcher that ranked it, its place in the bar and whether its hits are held or short (over 0.35 s
of the sound after each hit), a further cue for the ear. The click clip holds only the top eight (`--top`), with a
high click on the seed and a lower one on each candidate; the list says how many it held back. The CSV has the motif
table's columns (status `predicted`), for `ear_clip.py confirm` and `variants`.

What it found on the real recordings (a hit counts within 60 ms; seeds excluded):

| Song, seed | Result |
| --- | --- |
| Halo, the lone horn at bar 69 (four- and six-stem folders) | all 7 other statements, ranked 1-4 and 6-8; the top eight held one statement nobody pinned |
| Halo, the three-note answer at bar 72 | all 7 other statements, all three hits each within 60 ms, ranked 1-2 and 4-8; the top eight held one unpinned |
| Halo, both seeds | 28 of the 28 pinned hits outside the seeds; 16 candidates in the top eights, 14 of them pinned |
| Halo, mix alone | lone horn 5 of 7; answer 7 of 7 |
| Genesis, the person's four-hit horn phrase at 23.9 s (four-stem folder) | the confirmed repeat at 28.0 s ranked 3rd of 19; the others, including two ranked above it, are not confirmed or rejected |
| Genesis, mix alone | the confirmed repeat ranked 2nd |
| Synthetic tests (tests/test_hear_like.py) | a three-note figure every four bars over a riff, found from one statement; the same figure moving to other notes; a bed with no figure gives little |

How it was tuned, honestly: the pitch matcher was developed on the Halo recording (it found 32 of 32 pinned hits there
before it came into the repository) and failed on Genesis, whose horn changes pitch from hit to hit; the timbre
matcher was developed on Genesis's four pinned hits and found 14 of 32 on Halo. Combining them, two choices were made
while looking at both songs: the note times come from the pitch matcher whenever it is above its cutoff (the timbre
matcher placed some Halo hits 60 to 80 ms off), and candidates at the seed's place in the bar come first (without it,
the timbre matcher's matches one hit out of step pushed three true Halo statements out of the list, and Genesis's
confirmed repeat fell to eighth). A second seed statement did not help on Halo. Nothing here has been tried on a third
song. The list is where the ear check starts, not a finding: send the clip, mark only what the person confirms.

## 7c. A proposal map: hear salience

```sh
python3 -m gunkata hear salience local-scenes/song.wav --accents local-scenes/song.accents.json \
  --map local-scenes/song.map.json -o local-scenes/song.salience.json
python3 -m gunkata hear map --accents local-scenes/song.accents.json --notes local-scenes/song.notes.json \
  --salience local-scenes/song.salience.json -o local-scenes/song.map.csv --markdown local-scenes/song.map.md
```

A small network scores every sixteenth of the grid from 0 to 1: how likely the game's own charters were to put
something due there (an enemy to shoot or punch, or an obstacle). It reads 0.8 s of the song's spectrum round the
sixteenth, the sixteenth's place in the bar, the loudness over a beat and over two bars, and the timbre of the two
bars around it. It was trained on the Hard charts and songs of the game's 43 built-in levels; the weights (about
400 KB a variant) and a card with the numbers below are in `gunkata/data/models/`. It needs numpy, scipy and ffmpeg
only, and takes 4 to 5 s for a four-minute song on a laptop (decoding and resampling about 1 s, the network
about 1.5 s). The grid comes from `--bpm`,
`--offset` and `--downbeat`, or from the accent map.

What it writes (the terminal shows the summary; the JSON holds everything):

- per sixteenth, the score and its percentile within the song;
- the **picks**: the top-scoring sixteenths at the built-in charts' rate (11.6 % of sixteenths), ranked across the
  whole song. A quiet section can get none even where a charter would put a few things;
- per section (the map's sections with `--map`, else eight-bar phrases), picks a minute and the mean percentile: how
  the built-in charters would have spread the song's density;
- **music the drum map does not show**: picks where the accent map has no kick or snare. These are the candidates
  for the ear check most likely to be missed: a stab between the drums, a figure in a drumless passage;
- `hear map --salience` adds a `salience` column of 16 cells to every bar: `#` a pick, `+` the song's top quarter.

How well it does, held out by song (five folds; each song's chart and audio unseen in training), as average precision
of finding the sixteenths a built-in chart answered:

| Scored by | Average precision |
| --- | --- |
| this model | 0.47 |
| bar phase times bar loudness | 0.43 |
| bar phase alone | 0.39 |
| the drum map (kick and snare strength) | 0.37 |
| plain onsets | 0.28 |
| chance (the share of sixteenths with something due) | 0.11 |

Trained on 10, 20 and 34 songs it scored 0.44, 0.47 and 0.47: near its plateau, so more of the same data would not
help much. Picks at the built-in rate hold about half of a built-in chart's due sixteenths (50 %; 39 to 62 % at the
10th and 90th percentile of the songs). What kind of thing is due (one-hit, multi-hit, punch target, obstacle) and on
which side are at chance from the music (balanced accuracy 0.28 against 0.25 for kind, 0.31 against 0.33 for side),
where the events before it predict them far better. **It says when, never what or where.** It is not a charter, and
a chart written from its picks would be the built-in average with the identity left out
([lessons/what_data_cannot_decide.md](lessons/what_data_cannot_decide.md)).

`--grid-free` uses a variant trained without the place in the bar, which hears only the audio. On a drumless intro
with a syncopated horn figure it placed six of eight hits a listener had pinned in its top picks of that passage,
against one of eight for the grid model; on the beat it did about the same (8 against 9 of 32 pinned horn hits). Use
it when the grid is unsure or the figures sit off the beat, and compare the two.

**Read it before the identity is chosen**, beside the drum map and the motif table, as one more proposal for the ear
check and the conversation with the person. The designer may overrule any of it. Its findings are never fitted onto
a finished design: on the Halo level it pointed, after the design was done, at a snare on beat 2 of the horn bars
that nothing answered; answers were added a beat after the shield-guard punches on the horns and failed (the guard
filled the view, so the answer was an unseen speck) and were cut ([lessons/mistakes.md](lessons/mistakes.md), item
16). Known at the start, that backbeat could have shaped a different identity.

### While the passages are being chosen: --against

```sh
python3 -m gunkata hear salience local-scenes/song.wav --accents local-scenes/song.accents.json \
  --against "local-scenes/Name.zip" -o local-scenes/song.salience-vs.json
```

`--against` takes a built ZIP, a design folder or key, or an event pack JSON (the format `gunkata/body` reads) and
lists the picks with nothing due within a sixteenth, strongest first, the two-bar stretches the chart fills where the
model would rest, and the share of the chart's due sixteenths that land on picks beside the built-in range above. The
standing caveat is printed with it: picks are ranked across the whole song, so quiet sections get none, and the
built-in charts answer the drums more than this project's levels do. Disagreement is a question for the designer,
not a fault. On the Halo level's fourth take it gave 53 % agreement (inside the built-in range), and the top of the
list was the beat-2 snare of the horn bars: the finding that came too late.

### Retraining

The shipped weights make it unnecessary. With your own study (docs/study.md: the charts, the songs step, and for the
same labels as the shipped model the event packs), `python3 -m gunkata study train-salience --game-file OBB
--torch-python VENV/bin/python [--grid-free] [--epochs 8]` decodes each built-in song from your game file to the
temporary folder, deletes it after reading it, trains and writes `local-data/study/salience/salience.npz` with a card;
`hear salience --model PATH` uses it. Training needs PyTorch, which Gunkata does not install: give a Python that has
it. Without the event packs (`study --only geo,layout,pack`) it labels from the charts' written cue times, which
match the packs' due times on about 80 % of sixteenths, and says so. Retrained weights are not held out, so their
card claims no accuracy.

## 8. The ear check is the gate

Send the clips to the person who supplied the recording. Ask them to play them and report what they hear; do not
approve on their behalf. Keep the clips private with the recording in `local-scenes/`.

1. Play a full survey with a different click for each motif and a thump at big moments (the same command takes
   the stab CSV):

   ```sh
   python3 tools/ear_clip.py all --audio local-scenes/song.wav --motifs local-scenes/song.motifs.csv \
     --map local-scenes/song.map.csv -o local-scenes/ear/
   ```

   Read `local-scenes/ear/all_motifs.txt` for the click key and descriptions. Predicted statements have softer clicks.
   Pitches repeat after eight motifs.
2. When the person names a sound, locate it with layers around their moment:

   ```sh
   python3 tools/ear_clip.py layers --stems local-scenes/separated/htdemucs_6s/song \
     --at 93.9 --span 12 -o local-scenes/ear/
   ```

   Send the layer clips and ask which one holds the sound and how many seconds into the clip.
   `local-scenes/ear/layers.txt` gives the question for each layer. Use the clip's start in its filename to translate
   that answer to song time.
3. Offer candidate timings blind, rather than guessing which sound they meant:

   ```sh
   python3 tools/ear_clip.py variants --audio local-scenes/song.wav --motifs local-scenes/song.motifs.csv \
     --motif M1 --motif M3 --from 90 --to 130 -o local-scenes/ear/
   ```

   Send the lettered clips and ask which click follows the sound. Keep `local-scenes/ear/variants.txt` as the mapping
   from letter to motif.
4. Confirm the whole recurrence, including predicted statements:

   ```sh
   python3 tools/ear_clip.py confirm --audio local-scenes/song.wav \
     --motifs local-scenes/song.motifs.csv --motif M1 -o local-scenes/ear/
   ```

   Send the clip and use its text file to discuss each click time. Mark each statement `confirmed` or `rejected` in
   the motif CSV from the person's answers. Pin any missing figure by ear using layers and candidate timings; record
   its statements and evidence. Repeat until the person has checked the sounds that matter to them.

5. **Ask by number.** The text file beside each clip lists its clicks in order; ask "which numbers are late, which
   are on nothing?" rather than "does it sound right?". A person can say "three and seven are late" where "some of
   them" is all a yes-or-no question gets back. A clip that speaks the numbers over the clicks works even better when
   the person listens away from the text.

## 9. Parts, and the spoken cue track

Before the design, cut the song into its audible parts with the person: where a layer enters or leaves, each phrase
and how often it repeats, and what returns at each seam. Ask what they would do on each part; it is the one design
question a player answers well ([lessons/mapping.md](lessons/mapping.md)). Do not take the lead melody from the map's
`lead` column: it names the layer with the most notes, which on two songs was the catch-all layer on nearly every
sixteenth. Find the lead with the layer clips above.

When the paper design has its cues, send the whole song with a spoken word on every cue before anything is built:

```sh
GUNKATA_WORDS=/path/to/words python3 tools/cue_track.py --audio local-scenes/song.wav --cues local-scenes/KEY.cues.txt \
  -o local-scenes/KEY.spoken.m4a
```

A cue line starts with the time in seconds and holds `PUNCH`, `shot`, `lean` or `duck` (the `--help` text gives the
format). The words are four short recordings of your own (`punch.wav`, `shot.wav`, `lean.wav`, `duck.wav`, the word
starting at sample 0), in a folder `--words` or `$GUNKATA_WORDS` names; keep them outside the tracked tree. Once a
level is built, `--zip ZIP` makes the cue list from the level itself, and `--video VIDEO` mixes the words onto a desk
video's own sound (CLAUDE.md, step 9). A click on every cue (`tools/cue_listen.py`) says that something happens; a word
says what, so the person can hear whether the punches are on the horn and the shots on the snare.

## Deliverables before design

- The map CSV, with one row per bar and the available evidence.
- A passage table with bar ranges, seconds, loudness, changes and returning sections.
- The motif table with every statement, its confidence and the person's decisions.
- A list of passages timed without drums, including the evidence used for their timing.
- The salience map: its picks the drum map does not show, and its density per section, as proposals.
- The parts table: each audible part, its bars and seconds, the layers playing, the phrase and how often it repeats,
  what leaves or returns at its seams, whether a drop-out is a rest or a build, and the person's words on what it
  should do.

Only then talk to the person about the level and choose its identity and passages
([CLAUDE.md](../CLAUDE.md), steps 3 and 4). In the hand-off, identify drumless passages timed from analysis, each
motif's confidence, what the person confirmed, and missing stems, notes or other gaps. A desk check does not
establish how a level plays in a headset.

**Run every hearing aid before the identity is chosen.** A finding about the music shapes a design only if it
arrives before the design's identity does. On the Halo level a timing finding arrived late: a snare on beat 2 of the
horn bars that nothing answered. Answers were added after the shield-guard punches on the horns, and they failed: at
the punch the guard fills the player's view, so a new enemy a beat later was an unseen speck, and the answers were
cut. Known at the start, the same backbeat could have shaped a different, valid identity built round it
([lessons/mistakes.md](lessons/mistakes.md), item 16).
