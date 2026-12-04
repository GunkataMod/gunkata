# Gunkata: guide for an AI assistant

Gunkata builds custom levels for Pistol Whip on Quest (game version 1.6.0.2) from Python: a chart on the game's beat grid, a themed world of low-polygon scenery and animated set pieces, and lighting that follows the music. The output is a ZIP the game imports from `CustomLevels/zip`.

You are here because someone said something like "make me a level for this song in this theme". Work through the eight steps below in order. Each step names its command, what to read in the output, and when to stop and fix.

## Rules that do not bend

- **Nothing of the game's and no music goes into the repository.** `local-scenes/` (built levels, which contain the song) and `local-data/` (data read from the player's own game) are git-ignored. Keep audio, the game file and anything derived from them there or outside the repository. Never commit them, paste them into a file, or upload them.
- **The player supplies the song and owns the game.** Do not download songs or game files for them.
- **Say which checks you ran.** Desktop checks prove a level is well formed. Only a headset run shows whether it plays well. Report the two separately and never describe a level as tested when it was only built.
- **You cannot hear, and you cannot see the headset.** Measurements and desk checks find what differs; they never approve a sound or a look. Send every sound to the person as an audio file they can play (with an A/B file against any reference) before it goes into a build ([modkit/README.md, "Making a gun's sounds"](modkit/README.md#making-a-guns-sounds)). Send a render of anything modelled after a reference, beside that reference at the same angle, before building ([docs/worlds.md, "Working from a reference"](docs/worlds.md#working-from-a-reference)). A round at the desk takes minutes; a round through the headset takes an hour.
- **Use stock sequence names.** Chart in beats with the short names in `SEQUENCES` (`gunkata/chartkit.py`). The game ignores the movement of an invented sequence.
- Run `python3 -m unittest discover -s tests` before you call anything finished.

## Where things are

| Path | What it is |
|---|---|
| `gunkata/chartkit.py` | `Chart`: phrase notation, the report, the workout summary, easier difficulties |
| `gunkata/scenes.py` | The three example levels: charts, stage builders, and `song_scene`, which assembles any level |
| `gunkata/levels/` | Your levels: one module each, written by `python3 -m gunkata new-level` and registered by itself |
| `gunkata/autochart.py` | A first-draft chart from the accent map |
| `gunkata/modelkit.py` | Low-polygon models as node trees with tweens |
| `gunkata/packkit.py` | A level's own enemies: models on the game's skeletons, written as an asset pack (`python3 -m gunkata pack …`) |
| `gunkata/perches.py`, `gunkata/obstacle_shells.py`, `gunkata/lighting.py` | Platforms for raised enemies, themed shells round the game's obstacles, colour cues |
| `gunkata/sequences.py` | Reads the game's enemy sequences from the player's own game file into `local-data/` |
| `gunkata/export.py` | Writes the ZIP |
| `tools/listen.py` | Bar-by-bar drum and loudness map of a recording |
| `tools/song_notes.py`, `tools/score_sheet.py` | Note-level hearing (drum hits by class, notes per instrument, syllables) and the song bar by bar with a chart beside it |
| `tools/song_gestures.py`, `tools/cue_listen.py` | The slow movement note-level hearing misses (sweeps, swells, pans); the song with a sound on every cue, for the person to check by ear before a headset round |
| `tools/song_features.py` | The fuller music map the pattern advisor reads (stems, notes, risers, structure); needs the study venv |
| `tools/chart_patterns.py`, `tools/pattern_advisor.py` | The figures a chart is made of, its identity and how alike two levels are; what the built-in charters would do in each section of a song |
| `tools/preview_scene.py`, `tools/check_sightlines.py`, `tools/flow_metrics.py`, `tools/model_view.py` | Desktop simulator, hidden-enemy check, comparison with the built-in charts, single-model render |
| `tools/make_poster.py`, `gunkata/poster/` | A level's poster in the game's house style, made from its own models; its 180 × 320 cover |
| `tools/make_cover.py` | A level's cover image: the default one, a frame of the built level, or a poster made elsewhere (`--image`) |
| `tools/share_level.py` | Packs a level for sharing without its audio and without the game's sequence definitions, with any enemy packs of its own; validates and installs such folders |
| `modkit/` | Patches the player's own game file: invisible obstacles, materials, and enemy sets from asset packs (its own two, and any a level brings) |
| `app/` | Desktop app that sets the mod kit up on the player's game and installs shared mod-kit levels |

Detailed guides, to read when a step says so:

- [docs/charting.md](docs/charting.md) (current): how to chart so it flows, the numbers to aim for, phrase notation, and the list of things that cost a playtest to learn. **Read all of it before writing a chart.**
- [docs/patterns.md](docs/patterns.md) (current): the figures passages are made of, what gives each built-in level its identity, how this project's first nine levels came out alike, and the method for giving a level its own. **Read it before choosing what a level's passages are.**
- [docs/worlds.md](docs/worlds.md) (current): scaffolding and registering a level, building a themed world, lighting, the game's enemy and obstacle sets.
- [docs/layout.md](docs/layout.md) (current): building places the way the built-in levels do: where raised enemies stand, how enemies enter, measured numbers. **Read it before building a world.**
- [docs/autochart.md](docs/autochart.md) (current): the automatic first draft.
- [docs/packs.md](docs/packs.md) (current): a level's own enemies. "Making your own enemies" is the workflow, the bones and proportions, and the rules that keep enemies readable; the rest is the pack format.
- [docs/sharing.md](docs/sharing.md) (current): sharing a level without its audio, the link to its recording, the public level index and how a level is submitted to it.
- [docs/music_to_chart.md](docs/music_to_chart.md) (reference): what the built-in charts do with the music, measured. charting.md carries its conclusions; read it when you want the evidence behind a number.
- [docs/format.md](docs/format.md) (reference): what the game's loader accepts. Read its last section, "How the game reads a scene", which is authoritative. The earlier sections are older notes.
- [docs/quest.md](docs/quest.md) (reference): copying a ZIP to the headset by hand, with or without adb.
- [modkit/README.md](modkit/README.md), [app/README.md](app/README.md) (current): the mod kit and the desktop app.
- Older notes, not needed to make a level: [docs/authoring.md](docs/authoring.md) (an earlier JSON route, `python3 -m gunkata chart`), [docs/cinematic.md](docs/cinematic.md) (the first staging of the examples), [docs/research.md](docs/research.md) (the first prototype). Where they disagree with charting.md or worlds.md, those are right. `docs/index-repo/` holds the files of the level index repository (workflows, issue form, the maintainer's scripts); they are samples here and do not run in this repository.
- `tools/check_contacts.py` and `tools/review_choreography.py` read an older registry in `gunkata/productions.py` and know only the three example levels. They are not steps of this workflow.

## The workflow

### 0. Ask before you start

Get from the person: the path of their own audio file; **the link to that exact recording** (where it can be found online, normally its YouTube page: step 0a); the song's title and artist; the theme, in a sentence or two, and a reference picture for anything that must look like something in particular (a vehicle, a creature, a gun); where their game file is, or whether a Quest is connected by USB with developer mode on (step 1); whether their game is patched with the mod kit or they are willing to patch it (step 6: the default build needs it). If they named moments they care about ("the drop at 1:10"), write them down.

When you cannot ask, or the person does not know, use these defaults and say in the hand-off which ones you used:

| Unknown | Do this |
|---|---|
| Link to the recording | Do not guess one and do not search for one. Build the level, pack it with `--no-source` if it is packed at all, and say in the hand-off that the level has no source link and cannot be submitted until the person supplies it. |
| Song title and artist | Read the file's tags: `ffprobe -v error -show_entries format_tags=title,artist:stream_tags=title,artist -of default=nw=1 "song.mp3"`. With no tags, use the file name as the title and `Unknown artist`. They become the level's name in the game, so say they are a guess. |
| Mod kit | Build the default (Gunkata, mod-kit) version: it is the one the desktop app and the public index take. It plays only on a game patched with the kit, so never patch the game unasked. If the person may not want their game patched, also build `--stock` and say which is which. |
| Headset | `adb devices -l` answers it. With no headset, do everything up to step 6 and hand over the ZIP. |
| Game file | Look for `main.2105.com.cloudheadgames.pistolwhip.obb` where the person keeps game files and in `local-data/`. Without it and without a headset you can listen, draft, design and run the tests, but you cannot build a ZIP: say so. |
| Theme details | Decide, and write down what you decided. |

### 0a. Record the link to the recording

Every shared level names its source: an https link to the exact recording it was charted to. The desktop app shows that link to other players and, when they have installed the song helper, fetches the song from it; a level without it cannot enter the public index.

- **Ask for it when the level is made**, in the same breath as the audio file: "Where can this exact recording be found online? A YouTube link is the usual answer." The same release matters: a live version, a remaster with a different arrangement or a radio edit will not line up with the chart. If the linked video has an intro before the music that the audio file does not have, ask roughly how many seconds.
- **Ask for a backup link too**: "Is the same recording uploaded anywhere else? A second link helps players in countries where the first video is blocked." A video can be blocked in one country and play in another; up to five backup links are tried in order when the first does not give the song, and a copy is used only when it matches the level's fingerprint. A backup is optional and must be the same recording, not another version. Do not search for one yourself.
- **Write it down where the level lives**: as a comment at the top of `gunkata/levels/KEY.py` (`# Source recording: https://…`, and a `# Backup link: https://…` line for each backup), and repeat it in the hand-off. It is an address, not audio, so it may be committed.
- **Use it when the level is packed**: `--source-url "https://…"` (and `--start-offset-hint SECONDS` for an intro), and `--backup-url "https://…"` once per backup (`"https://… SECONDS"` when that upload has its own intro). See "Sharing a finished level".
- You still do not download the song. The person supplies the audio file; the link only says where that recording is.

### 1. Set up (once per computer)

**To build you need the game file, not the headset.** The headset is only for copying the file off it (route B) and for playing the level (step 7).

```sh
python3 --version                      # 3.9 or newer
python3 -m pip install -r requirements.txt     # numpy, scipy, Pillow for the tools
ffmpeg -version                        # needed to read and encode audio
ffmpeg -hide_banner -encoders | grep libvorbis    # without it some songs fail to encode: step 6
python3.12 -m venv .venv && .venv/bin/pip install -r modkit/requirements.txt    # UnityPy, for `setup` only
```

There are two Pythons on purpose. Your ordinary `python3` runs the builder, the tools and the tests. `.venv` (Python 3.12 with UnityPy and a pinned numpy, the mod kit's requirements) is used for one command, `setup --game-file`, and for the mod kit. Do not install `requirements.txt` into `.venv`: the mod kit's packages are pinned so that it writes the same bytes every time.

The enemy sequence definitions are the game's data and are not in the repository. Read them once from the player's own game file, `main.2105.com.cloudheadgames.pistolwhip.obb` (1.6 GB). Take whichever route applies.

**Route A: the game file is already on this computer.** Read it where it is. Any path will do. The file is only read: it is not copied into the repository and not changed.

```sh
.venv/bin/python -m gunkata setup --game-file "/path/to/main.2105.com.cloudheadgames.pistolwhip.obb"
```

**Route B: copy it off the headset** (only when a headset is connected: USB, developer mode on).

```sh
adb devices -l                         # the headset should be listed as "device"
adb shell dumpsys package com.cloudheadgames.pistolwhip | grep versionName    # must be 1.6.0.2
mkdir -p local-data
adb pull /sdcard/Android/obb/com.cloudheadgames.pistolwhip/main.2105.com.cloudheadgames.pistolwhip.obb local-data/
.venv/bin/python -m gunkata setup --game-file local-data/main.2105.com.cloudheadgames.pistolwhip.obb
```

If `adb` is not on the PATH it is usually in the Android SDK's `platform-tools` folder. With several Android devices attached, add `-s SERIAL` (from `adb devices`) to every `adb` command. Keep the pulled file: it is also the original the mod kit needs, and the way back from a patch.

Either way, check the result with the ordinary Python:

```sh
python3 -m gunkata setup               # prints "115 enemy sequences in .../local-data/sequences.json"
```

- **`setup` succeeding is the version check.** It refuses any file that is not the 1.6.0.2 original, by checksum, and says so when it passes. Without a headset there is no other check and none is needed. A game already patched by the mod kit is refused too: use the saved original.
- `setup` takes a few seconds on a fast disk (1.7 s measured on one Mac). It copies the game data inside the file (0.5 GB) to the system temporary folder, reads it and deletes the copy. It prints the size and the folder before it starts. It writes `local-data/sequences.json`, and from the original file also `local-data/skeletons.json` (the joints of the enemy skeletons, needed only to make your own enemies: step 4).
- Without that file every build stops with a message that repeats both routes. With no game file and no headset you can still listen, draft, design and run the tests, but you cannot build a ZIP.

Then `python3 -m unittest discover -s tests` must pass. The tests use their own synthetic sequences (`tests/sequence_fixture.py`) and need no game file.

### 2. Listen

```sh
python3 -m gunkata rhythm "song.mp3" -o local-scenes/song.rhythm.json   # a first estimate: read "grid" (bpm, offset, confidence)
python3 -m pip install demucs                               # optional, once: separated drums
python3 -m demucs -o local-scenes/separated "song.mp3"      # writes local-scenes/separated/htdemucs/song/{drums,bass,other,vocals}.wav
python3 tools/listen.py "song.mp3" --bpm 120 --offset 0.17 --stems local-scenes/separated/htdemucs/song --json local-scenes/song.accents.json
```

- **The first estimate.** `rhythm` prints `"grid": {"bpm": 120.09, "offset": 0.02, "confidence": "estimated"}`. `confidence` has two values, `estimated` and `low`: both are guesses, and `low` is the weaker. A studio recording is nearly always at a whole tempo, so try the nearest whole number first (120, not 120.09) and let `listen.py` confirm it. This is a rule of thumb.
- **Demucs is optional.** It is not in `requirements.txt`. Installing it pulls PyTorch (hundreds of megabytes to a few gigabytes, by platform) and its first run downloads a model (about 80 MB); these sizes are approximate and were not measured here. It needs the network once and takes minutes for a song on a CPU. The stems are named after the audio file. Keep them in `local-scenes/`. Leave out `--stems` to go without.
- **What you lose without stems.** The kick and the sections are still reliable. Kick and snare are not told apart: expect `B` (both) on most beats of a groove and `fill` on many bars. So you cannot apply the rules that need the snare (strikes that lean to the snare, a strike on each hit of a fill). Say in the hand-off that the map was made without stems.
- **Read the two "kick lands" lines first.** `kick lands N ms after the grid (middle half within M ms)`, then N for each quarter of the recording. N is the median distance of the strong kicks from the nearest half beat, positive when late. M is the width of the band that holds the middle half of them. Aim for N within 10 ms of zero and M under 45 ms: the map only hears a drum within 45 ms of a grid cell, and charting.md says tens of milliseconds are enough to feel wrong. These two thresholds are rules of thumb, not measured limits.
  - N steady in every quarter: an offset error. Add N/1000 to `--offset`.
  - M far over 45 ms and quarters that disagree: the tempo is wrong.
  - Quarters that climb or fall steadily: a slightly wrong tempo, or a played recording that drifts. Give `--drift beat:seconds,...`.
  - M a little over 45 ms with steady quarters (40 ms is fine): usually no stems, or kicks on the sixteenths.
- **Find the real downbeat** (`--downbeat N`): the first sound is often a pickup (charting.md, Method steps 1 and 2). In the table, look for the kick on beats 1 and 3, the snare on 2 and 4, and section changes (`KICK BACK`, `kick out`, `HIT`) that begin at the start of a row. If they begin part way along the rows, try `--downbeat 1`, `2` or `3` and keep the one that lines them up. The same number is the level's `downbeat`.
- **Read every bar line of the output.** It is the nearest thing you have to hearing the song. The legend for `K S B m`, the `#` bar and every note is printed under the table (`--no-legend` hides it; `--help` shows it). Write down, with times: the sections; where the kick enters and leaves; dead stops; fills; the quiet bars; every jump in level and its size; and the three or four biggest moments. Those moments get the set pieces.
- Keep the accent map (`--json`). Steps 3, 5 and 6 use it. It derives from the recording, so it stays in `local-scenes/`.
- **Optional, worth it for a level that should feel great:** the note-level picture. Separate six stems (`python3 -m demucs -n htdemucs_6s`), run `tools/song_notes.py` in its own venv (its help has the install lines) and read `python3 tools/score_sheet.py local-scenes/song.notes.json --accents local-scenes/song.accents.json`: the drum line per bar, riffs as motif letters, sung syllables, a tension figure and section letters ([patterns.md, "Hearing a song at note level"](docs/patterns.md#hearing-a-song-at-note-level)).
- **Optional, with stems: the features file** for the pattern advisor (step 4), which cuts the song into passages with what the music does in each; without it, cut the passages from the `listen.py` table by hand. `~/.gunkata/study-venv/bin/python tools/song_features.py "song.mp3" --stems local-scenes/separated/htdemucs/song --bpm 120 --offset 0.17 --downbeat 0 -o local-scenes/song.features.json` (or `--track KEY` once the level exists). It needs its own Python 3.12 venv with librosa, essentia and basic-pitch; the script's `--help` has the install commands. About 25 s a song.

### 3. Draft

```sh
python3 -m gunkata new-level KEY --title "Song" --artist "Artist" --world "World name" --bpm 120 --offset 0.17
```

**Choose the level's identity before any chart is written** ([patterns.md, "Choosing an identity"](docs/patterns.md#choosing-an-identity-for-a-level)): one to three axes it pushes past the built-in range (Near, height, strikes, squats, pop-ins, walls…), a palette of three to five figures, its two or three signature passages placed on the biggest moments from step 2, a strike budget, and an intensity arc of three tiers with the top one late. It must differ from every level already in `gunkata/levels/`: read their `# The identity:` lines and run `python3 tools/chart_patterns.py --compare --track KEY derezzed genesis emperor halo fates saga matrix pirates rapture` once the stub builds (under 70% figure-mix similarity and over 1.1 identity distance against each). Nine levels that each mixed every verb in every bar felt like one level. Write the identity at the top of the chart.

This writes `gunkata/levels/KEY.py` (a chart stub, a lighting family, a road, the registration) and `tests/test_level_KEY.py`. The level builds at once and no other file needs editing ([docs/worlds.md](docs/worlds.md#adding-a-level-scaffold-it)). `KEY` is a short lower-case name; the title in the game becomes `Song - World name`, and the level's own version is the `version` field of its `LEVEL` (`1.0.0`).

```python
from gunkata.autochart import draft_chart, explain, to_source
chart = draft_chart('local-scenes/song.accents.json', seed=0, style='balanced')     # outdoors: add open_sky=True
print(explain(chart)); print(to_source(chart, name='KEY_chart'))
```

Try a few seeds and styles (`balanced`, `melee`, `gun`, `cardio`; [docs/autochart.md](docs/autochart.md)). `open_sky=True` lets enemies stand two rows up; leave it out under a roof. The draft is scaffolding: it gets density, rests and the empty bar before each drop about right and has no ideas, and it mixes verbs in every bar, which is what made levels feel alike: rewrite it into the identity's passages. It is not checked for left/right balance, so read the `?` lines of the workout summary. It has never been played in a headset. Paste `to_source` output over the chart stub in `gunkata/levels/KEY.py` and rewrite it section by section in step 4.

### 4. Design

Chart ([docs/patterns.md](docs/patterns.md), then [docs/charting.md](docs/charting.md)):

- **Hold to the identity chosen in step 3**: its axes, its palette of figures, its signature passages on the biggest moments, its arc with the top tier late and the climax figure introduced early in a simpler form.
- `python3 tools/pattern_advisor.py local-scenes/song.features.json --track KEY --similar` lists the song's sections with what the music does there, what the chart does now, and the most similar built-in passages in phrase notation. Its output contains built-in chart passages: use it, never commit it. It needs the study folder (`--study`); without one, leave out `--similar`.
- **Decide what leads each passage and give it one cell** ([patterns.md, "Passages"](docs/patterns.md#passages-what-leads-one-cell-and-the-ear-before-the-headset)): above every passage write its LEAD (what a listener follows there), its CELL of a bar or two, the one AXIS it grows on and its ENDING. State the cell twice before varying it. A figure that recurs for three bars is played however quiet the bars are; run `tools/song_gestures.py` so a sweep or a swell is not invisible. Make the moves big: chains of dodges, columns out to 2 and 3, centre pillars and gates, wide guards, runners.
- **Give each passage one verb**: a shooting figure, a punch sequence (four to eighteen strikes), a dodge sequence, or air. Change the verb or the figure between neighbours; mix all three inside four bars only at a climax. When a section of the music returns, keep its verb and change the figure.
- **Full moves, locked and rested** ([patterns.md, "What the tens do"](docs/patterns.md#what-the-tens-do-the-body-locked-to-the-music)): the player's tens ask two things at once (a Near target on the lean, a duck under a wall, a pillar with a bar), put the body's moves on the drummer's hits (the score sheet's drum line), rest the body in quiet bars with real breaths, and build each passage from a cell that repeats and grows where the music does. Physicality does not need strikes: most rated charts have none.
- **The verb is the spine, not all of it** ([patterns.md, "Feel"](docs/patterns.md#feel-what-the-one-verb-rechart-lost)): taken literally, one verb per passage made the levels "a downgrade in fun" and the punching "not on beat". Hand strikes over to shots (25 to 55% of strikes with a shot just before or after; a bare run of eight or more once or twice a level), keep a one-beat pulse in the loud bars, write a punch run as a repeated rhythmic cell the drums play (never 1.5-beat or wandering gaps), give it a shape (widths, hand order, an angled or dropping guard, a lean into a guard), and place enemies off the grid points and out of something visible.
- **Keep the body working.** Strikes go into runs and blocks, not away. When you rechart, compare the workout summary with the old one: strikes, leans and squats a minute together must not fall unless the identity names the trade ([patterns.md, "Keep the body working"](docs/patterns.md#keep-the-body-working)). Give a long strike run two or three beats of air after it and vary the hand pattern from run to run.
- Dodge, then punch; never punch, then dodge. Write an enemy on the beat it should be shot on.
- **Do not write figures that hide their own enemies.** A pop-in stands in the world one or two beats before its beat, so the obstacle before it hides it: no alternating pop-ins on a two-beat slalom, no lean-shots inside a fast slalom, nobody in the centre columns before a duck. Same-side guards about three beats apart or more ([charting.md, "Figures that hide their own enemies"](docs/charting.md#figures-that-hide-their-own-enemies) and ["Guards"](docs/charting.md#guards)).
- Use stock sequences. Those marked unconfirmed in [charting.md, "Stock sequences"](docs/charting.md#stock-sequences) go into the step 8 questions.
- Leave the bar before a big jump empty. Put set pieces in the rests and on the biggest moments from step 2. The drumless-intro slalom and the dodge-dodge-dodge-punch-shoot drop are one level's signature each, not every level's.
- **Write the identity into `tests/test_level_KEY.py`**: its strike range, where its blocks are, its footwork floor, its set-piece timing ([patterns.md, "Identity in the tests"](docs/patterns.md#identity-in-the-tests)).

World ([docs/worlds.md](docs/worlds.md)):

- The level is already registered: `LEVEL` at the foot of `gunkata/levels/KEY.py` (step 3) holds its title, enemy set, downbeat, perch and shell styles, lighting family and road. Edit it there. worlds.md lists every field.
- Enemy set: `Normal`, `Robots` and `Fantasy` are known to load. The others are untested: [worlds.md, "Enemy sets"](docs/worlds.md#enemy-sets) has the table and the fallback. The kit adds `Marines` and `Programs` (`modkit_enemy_set`).
- **Enemies of the level's own**, when the theme asks for them: `python3 -m gunkata pack new KEY --id yourname.packname --set SetName` scaffolds `gunkata/levels/KEY_enemies.py`; model the tiers there, then `python3 -m gunkata pack build KEY --preview local-scenes/KEY-enemies.png` and look at the picture. Name the set and the pack in `LEVEL` (`modkit_enemy_set='SetName', packs=('KEY/packs/yourname.packname',)`). In the headset an enemy's colour shows only as a tint under the game's enemy shimmer, not as painted colour (seen in a headset run of the Sentinels test level; scenery paints do show as real colour). So one-hit, two-hit and four-hit enemies must differ first in size and silhouette; give each tier one dominant colour over its whole body, not many small colour blocks, with a glow element that contrasts with it; do not rely on colour alone. A painted face does not exist in the game: sculpt features on true proportions and make eyes glow (white eyes; black glow for vents and frowns). Judge every tier in the headset view, `pack build KEY --preview OUT.png --headset`, near and at fighting distance, and send that sheet to the person: [packs.md, "Rules that keep enemies readable"](docs/packs.md#rules-that-keep-enemies-readable). Read "Making your own enemies" first.
- Cover: none is needed for the first build, which makes a default one. A finished level gets a poster in the game's house style, made from its own models: `python3 tools/make_poster.py KEY --cover` ([worlds.md, "The cover"](docs/worlds.md#the-cover)). Send the master to the person before installing it as the cover.
- Lighting: put the colours in `FAMILY` and nowhere else; the stage reads them from it. Build with `--accents` and no baking is needed. **Pale colours read as white in the headset**: keep main and fog at about 0.8 brightness or less and 0.4 saturation or more, unless the place should look white ([worlds.md, "Colours that read in the headset"](docs/worlds.md#colours-that-read-in-the-headset)). [worlds.md, "Lighting families"](docs/worlds.md#lighting-families) says what a family obliges, what main, fog and glow paint, and how to keep enemies visible in a dark palette.
- Anything the player should see through (an energy wall, glass, a hologram) is a see-through material from the level's pack, a pane rather than a lattice of beams ([worlds.md, "See-through materials"](docs/worlds.md#see-through-materials)).
- Stand raised enemies on architecture (ledges, balconies, bridges over the lane, rooftops), not on bare pads on poles, and give enemies doors, alleys and cover to come out of ([docs/layout.md](docs/layout.md)).
- Plan the level as a journey through distinct places, each with a set piece recognisable from its outline, not one corridor with themed textures ([worlds.md, "A theme is a journey"](docs/worlds.md#a-theme-is-a-journey)).
- Build a theme kit: ground and scenery that repeat every six to eight metres within nine metres of the lane, a shell style for the game's obstacles, a foothold style for raised enemies, a lighting family (`Family` of `Look`s).
- **Footholds and carving.** `footholds='masonry'` in `LEVEL` (a scaffolded level has it; also `scaffold`, `timber`, `rock`, `crates`, `neon`, or a style of your own) makes the build stand every raised enemy on a ledge, bridge, terrace or tower of that style instead of a pole perch, open enemy paths and sight lines through the level's repeated props, and give enemies that appear out of nothing a doorway. Each part is tested against sight lines and paths before it is kept; anything it cannot do (a set piece in a runner's way, the ground mesh, a spot where only a pad fits) is printed in the build report. Build walls from repeated segments so they can be opened; list props that must not move in `no_carve`. [layout.md, "Footholds and carving"](docs/layout.md#footholds-and-carving-the-builder-does-it).
- Build models with `gunkata/modelkit.py` and look at each one: `python3 tools/model_view.py BUILDER out.png --module gunkata.levels.KEY --views 0 315 270` (BUILDER is a function in that module that returns a `Node`; view 0 is what the approaching player sees: [worlds.md](docs/worlds.md#which-way-a-model-faces-and-the-view-angles)).
- Stage set pieces with tweens fired by chart events, within about fourteen metres of the player (the fog is close). Nothing deeper than about 47 m is drawn: a sky object rides with the player within that, wholly above the tallest scenery, with nothing low riding with it ([worlds.md, "Sky objects"](docs/worlds.md#sky-objects)).
- End the level on purpose: a recording's fade-out leaves the player standing in a finished world. Set `ends` on the `Level`, about 2 s after the last event ([worlds.md, "Ending the level"](docs/worlds.md#ending-the-level)). Bring enemies in through events where the theme allows: a door, a pod, a beam.
- A prop the player must dodge hides one of the game's obstacles, which is what actually collides. On an obstacle that cannot rise it is in place four seconds early. Sizes, the greatest depth along the lane, rotation signs and a worked example: [worlds.md, "Building a prop round an obstacle"](docs/worlds.md#building-a-prop-round-an-obstacle).

The three example levels are worked examples for all of this: a neon grid chase (`derezzed`: `grid_*.py`), a hotel (`genesis`: `hotel_*.py`) and a gothic siege (`emperor`: `imperium*.py`).

### 5. Check on the desktop

Build (step 6), then run every check and fix what it reports. Repeat until clean.

| Check | Command | Meaning |
|---|---|---|
| Chart report | printed by the build | One line per section: enemies, enemies a minute, moves. Read each against the loudness of that section (charting.md, "What the music decides"). A line starting `!` with a time (`pillars on both halves leave no way through`, `shield guard under a duck bar`, `shield guards 0.20s apart`, too many shooters at once, an obstacle straight after a strike) stops the build with `Chart problems`: fix the chart at that time. |
| Accents | build with `--accents local-scenes/song.accents.json` | `strikes on a drum hit: 22/22; shots on a drum or note: 72/73`, then each strike with no drum under it and each shot with nothing under it: time, bar and beat, token. Move every one of those. |
| Workout | printed by the build | Squats and leans a minute, strikes per hand, spells of work and rest, left/right balance. A line starting `?` is a side taking more than 60%. On a rechart, put it beside the old chart's: strikes, leans and squats a minute together must not fall unless the identity says so. Then the `texture:` line: share of four-bar blocks given to one verb (aim for 40% or more) and blocks mixing all three (under 10%). |
| Footholds | printed by the build: `footholds (STYLE): N raised spots: ... on bare pads; carving: ... left for the author` | How many raised enemies stand on existing structure, ledges, bridges, supports and bare pads, and how many paths were opened or left. Keep bare pads under 10% of the raised: each `bare pad:` line says what failed (usually two raised enemies close in depth): move one. Each `left for the author:` line is a path through something it may not cut (a set piece, a shell, the ground mesh): open it by hand or move the enemy. |
| Floating enemies | the build fails with `Enemies floating in mid-air` | A raised enemy has no perch. Add one, or lower the enemy. |
| Sightlines | `python3 tools/check_sightlines.py "local-scenes/Name.zip" --lean 0.4`, after any change to the chart, a shell or a set piece | Each line names an enemy by the time it was written on, its token, column, height and sequence. Fix every `MUST FIX` line (`hidden`, `partly hidden`, `floating: no surface at feet`); the command exits with status 1 while one is left. An `acceptable` line is an enemy on the open side of a pillar that the lean uncovers: leave it. Look at each `RUN-IN` line: a runner that starts behind scenery (charting.md, "Choosing your lane width"). The output starts with this legend. |
| Paths | `python3 tools/check_paths.py "local-scenes/Name.zip"` (about 20 s; `--frames out.png` draws the three worst), after any change to the chart or the scenery beside the lane | Follows every enemy that moves along its whole path (run-in, rider, drop, bomb). `MUST FIX` `runs through`: its body passes through solid scenery while the player sees it (time written, token, column, sequence, bar, the part, how deep, for how many metres): move the enemy, give it a pop-in sequence, or open the scenery. `MUST FIX` `never reaches`: a flying bomb whose straight flight passes more than 0.75 m from the player: write bombs in the lane (`b0`, `b-1`, `b+1`; charting.md, "Flying bombs"). `WARN`: `grazes`, `foliage`, `feet` (the ground rises over a runner's feet), `after its beat`. Exit status 1 while a `MUST FIX` remains. |
| World | `python3 tools/check_world.py "local-scenes/Name.zip"` (about 30 s) | Faults that were found only in the headset. `MUST FIX` `depth`: a part that rides with the player reaches past the draw depth (about 47 m). `MUST FIX` `bare` (mod-kit builds, whose obstacles are invisible): under 85% of an obstacle's near face below 2.2 m has scenery over it at contact (time, obstacle, share, the parts over it). `WARN` `rides`: scenery passes through a part that keeps pace with the player (time and both names); `WARN` `ending`: more than 3 s after the last thing that happens: set `ends`; `WARN` `late`: an obstacle covered at contact but not 1 s before: the player cannot see it coming. Notes: `depth` (a moving or still part never inside the draw depth), `detached` (a model part touching nothing of its body; `FLOATING` at 0.1 m or more: look at each, some float on purpose), `menu` (how much of the game's menu panel scenery hides at each obstacle: a report on estimated sizes), `oversize` (scenery more than 12 cm outside a collider below head height where the player passes), `cover` (how many obstacles were looked at; a `--stock` build is not). A finding made on purpose goes in `checks_allow` of the level's `Level` with a reason. Exit status 1 only for `MUST FIX`. [worlds.md, "Checking the world"](docs/worlds.md#checking-the-world). |
| Replay | `python3 tools/check_world.py "local-scenes/Name.zip" --only replay restart` (a part of the World check) | Desk models of what a second run might inherit from the first. In the headset (a probe level, four kinds of run) props in their culling range were put back at rest on every kind of restart, no script carried over and waits were exact, so these lines are prompts, not faults. `MUST FIX` `replay`: a tweened part that ends the run away from its authored transform and is in view before its step comes round again: the shape of the one unexplained fault (fates curtains missing after an in-level restart, perhaps a prop culled out at that moment not being reset); check that its rest state tells the truth if its event never comes. `MUST FIX` `restart` models scripts running on through a restart, which the headset refuted. Rest every prop in the state that is true if its event never comes; one tween per node. [worlds.md, "Set pieces must survive a restart"](docs/worlds.md#set-pieces-must-survive-a-restart). In the headset, play the level, restart it from the pause menu, Replay it from the results screen, and quit and reload it. |
| Simulator | `python3 tools/preview_scene.py "local-scenes/Name.zip" out.png --encounters --times 54 55 56 57` | Frames from a camera that leans and squats like a player. The game's own obstacles are red boxes at collider size. Look at a frame a second before every set piece and in every dense passage. Defects: red showing outside a shell; a prop wider than the red inside it; an enemy you cannot find; a set piece already grey with fog; a moving prop parked in the lane before its cue. Add `--clip out.mp4 --clip-range START STOP` for a moving clip. `--motion-event EVENT` renders four frames round a set piece's event and needs no `--times`. `--difficulty` chooses the chart. `--help` explains the lines printed to the terminal and when the camera squats. |
| Tens | `python3 tools/feel_check.py --track KEY --accents local-scenes/song.accents.json [--notes local-scenes/song.notes.json]` | The numbers that separate the player's tens: compound dodges, two verbs on one moment, dodges carrying an enemy, the side of the shot after a lean, body work in loud and quiet bars, breaths, runners, the body on the drum hits, each beside the built-in spread and the tens' range; `<` or `>` outside every ten. A prompt to read the passage, not a verdict ([patterns.md](docs/patterns.md#what-the-tens-do-the-body-locked-to-the-music)). |
| Figures | `python3 tools/chart_patterns.py --track KEY --reference`, and `--compare --track KEY ...` with every other registered level | Bar by bar: verbs, repeats and the figures in each bar; then the identity and variety numbers beside the built-in spread, and each figure's rate. Aim for one-verb blocks of 40% or more and all-three blocks under 10%, and for the identity axes you chose to stand out. The feel numbers printed with them (strikes handed to a shot, one- and two-beat steps, aim crossings, enemies off the grid, trigger pulls) have targets in [patterns.md, "The method"](docs/patterns.md#the-method), step 10. `--compare` warns when levels are closer than 90% of pairs of built-in levels. Two levels can measure alike while built on different moves (ducks and leans count as one verb): a close pair is a reason to read both charts, not a verdict. A bar of dodges with no enemy counts as rest here and in Flow. |
| Staging | `python3 tools/check_staging.py "local-scenes/Name.zip"` (about 15 s) | `WARN perch` (raised enemy on a bare pad), `WARN nothing` (appears in view with nothing 1 m tall within 2 m), `WARN barren` / `WARN lonely` (empty stretches, or enemies standing about in empty space), and the level's layout signature beside the built-in spread. Fix them by building architecture ([docs/layout.md](docs/layout.md)). |
| Flow | `python3 tools/flow_metrics.py "local-scenes/Name.zip"` | Density, rest bars, height, aim swing and hand-offs, each beside the 10th percentile, median and 90th percentile of the built-in Hard charts. The reference figures ship with the repository and the output says what each row means. A figure outside the range is unusual, not wrong. |
| Enemy pack | `python3 -m gunkata pack validate KEY` and `python3 -m gunkata pack preview KEY local-scenes/KEY-headset.png --headset` (only for a level with its own enemies) | The mod kit's own reader accepts the pack, and no line starts with `?` (two tiers that look alike). Then the headset sheet: dim tinted silhouettes with only the glow bright, near and at fighting distance (about 40 px tall). Could you tell the tiers apart, and read each face, in the far row? Send it to the person. |
| Poster | `python3 tools/make_poster.py KEY` (when the level is finished) | The master poster in `local-scenes/posters/`. Look at it and send it to the person; `--cover` then installs it as `gunkata/covers/KEY.png` ([worlds.md, "The cover"](docs/worlds.md#the-cover)). |
| By ear | `python3 tools/cue_listen.py --track KEY --audio "song.wav" -o local-scenes/KEY.cues.m4a` | The song with a sound on every cue. Send it to the person before the headset round (with the old chart's on a rechart) and ask what in the music has no answer and whether, by the third repeat, they can tell what comes next. It contains the song: it stays in `local-scenes/`. |
| Tests | `python3 -m unittest discover -s tests` | Must pass. The level's own test, `tests/test_level_KEY.py`, holds its identity as numbers (strike range, block bars, footwork floor, set-piece timing: [patterns.md, "Identity in the tests"](docs/patterns.md#identity-in-the-tests)). One file: `python3 -m unittest tests.test_level_KEY`; one test: add `-k NAME`. |

Look at the rendered frames yourself. Do not report a check as passed because the command exited with status 0: only the sightline check sets its exit status by what it found.

A scaffolded level has its own test, `tests/test_level_KEY.py`: put the level's invariants there.

### 6. Build

```sh
python3 -m gunkata cinematic "local-scenes/Song - World.zip" --track KEY --audio "song.mp3" --accents local-scenes/song.accents.json
python3 -m gunkata cinematic "local-scenes/Song - World (stock).zip" --track KEY --audio "song.mp3" --accents local-scenes/song.accents.json --stock
```

- **The first is the Gunkata build, and it is the default.** It needs a game patched with the mod kit ([modkit/README.md](modkit/README.md), or the desktop app's setup step): invisible obstacles inside exact-size shells, painted materials, and the kit's enemy sets. Its title and file name carry no suffix. It is the only kind the desktop app and the public index take. Say plainly that it needs the person's installed game modified, and how that is undone ("Restore original game").
- **`--stock` builds the stock-game version** for the unmodified game: the game's own enemies and obstacles, and ` (stock)` after the title; name the file the same way. Build it when the person does not want their game patched, or wants both. It can be played and passed around by hand, but the app and the index do not carry it. (`--modkit` is still accepted and does nothing: it is the default.)
- **A level with its own enemies leaves its pack beside the ZIP**: `Song - World.zip` and `Song - World.packs/<id>/`. Keep them together and name both in the hand-off. The build stops if the pack is missing or invalid (`Enemy packs: …`): run `python3 -m gunkata pack build KEY` and build again. Such a level plays only on a game file that contains the pack: the desktop app adds it when it sends the shared level (a rebuild of the game file, a minute or so and then the copy), and modkit/README.md has the command for doing it by hand. Never do that to a headset unasked.
- A level counts as a Gunkata level only if it uses something the kit adds: a shell style (hidden obstacles), a kit enemy set or one from a pack, or painted or flat materials ([worlds.md](docs/worlds.md)). A freshly scaffolded level uses none yet, so both builds of it are stock-game levels until its world does.
- The command refuses to overwrite a file. While you fix and rebuild the same ZIP (step 5), add `--overwrite`. The game lists levels by title, so while a level is being playtested give each build you send its own working title and file name with `--title "Song - World (take 2)"`. The registered title carries no number: when the level is finished, its version is the `version` field of its `LEVEL` (`1.0.0` for a first release; raise it for a revision), and `pack --level-version` puts it in the share manifest.
- **An untested enemy set needs a fallback.** If the level names a set other than `Normal`, `Robots` or `Fantasy`, also build it with `--classic-targets --title "Song - World (Normal enemies)"`. That flag writes the enemy set `Normal` and changes nothing else. Send both. If the first does not load and the second does, the set was the cause ([worlds.md, "Enemy sets"](docs/worlds.md#enemy-sets)).
- Finished ZIPs stay in `local-scenes/`, which git ignores: they contain the song. Give the person the full path of each ZIP in the hand-off. Do not copy them into a tracked folder.
- `--difficulty Normal` or `Easy` builds the thinned chart as a separate level.
- **If the build fails while encoding the audio**: an ffmpeg without libvorbis (Homebrew's, for one) falls back to its own experimental Vorbis encoder, which failed on some `.ogg` recordings that also had to be resampled. Convert the same recording to a 48 kHz WAV and build from that: `ffmpeg -i "song.ogg" -ar 48000 "local-scenes/song.wav"`, then `--audio local-scenes/song.wav`. It stays in `local-scenes/`.
- Run step 5 on each ZIP you intend to send.

### 7. Send to the headset

Only when a headset is connected (`adb devices -l` lists it as "device"). Without one, hand over the ZIP paths and these commands, and go to step 8.

```sh
adb shell am force-stop com.cloudheadgames.pistolwhip
adb shell mkdir -p /sdcard/Android/data/com.cloudheadgames.pistolwhip/files/CustomLevels/zip
adb push "local-scenes/Song - World.zip" /sdcard/Android/data/com.cloudheadgames.pistolwhip/files/CustomLevels/zip/
adb shell ls -l /sdcard/Android/data/com.cloudheadgames.pistolwhip/files/CustomLevels/zip/
```

The game imports the ZIP on its next launch; the level appears under **Remixes > Local**. If it is not listed, the game rejected `level.pw` ([docs/format.md](docs/format.md), "The level list"). The desktop app in `app/` does the same for people who do not use a terminal, and installs levels shared without audio ([docs/quest.md](docs/quest.md) has the manual routes). A Gunkata build plays only on a patched game. Applying the mod kit to the headset is a separate, explicit step: do it only when asked, with the app's setup step ("Patch my game") or the commands in modkit/README.md, and keep the original file. By hand, never replace the game file while the game runs: copy it to a temporary name, compare its checksum on the headset, then rename it ([modkit/README.md](modkit/README.md#using-it-from-the-command-line)), and say that the build has not been booted until the person has started the game on it.

### 8. Ask the human

You cannot hear the song or wear the headset. After sending, say exactly what you checked at the desk and what nobody has checked yet, then ask for feedback you can act on. Ask specific questions, and ask for times:

- Did the level appear in the list and play to the end? Was the music in time with the first enemies?
- Which moments felt great, and where (a time or "the part after the first drop")? Which felt flat, crowded or unfair?
- Was any enemy or obstacle hard to see, or did anything hit you that you could not see coming?
- Did each set piece read as what it is meant to be? Was any of it lost in the fog or hidden behind something?
- Colours in the headset: can you always see the enemies against the scene? Any cue too dark or too bright?
- Did each place read as its colour, or did anything look washed out or white?
- For a level with its own enemies: could you tell the one-hit, two-hit and four-hit enemies apart at a glance? Did their faces and eyes read, or were they blank shapes?
- Anything see-through (glass, an energy wall, a hologram): did it look like what it is meant to be?
- Did this level feel different from the others you have played? What was it about (its identity), in your words?
- The long strike runs: a fight, or a chore? Was there air after them?
- How hard did it feel on the body: enough squats and leans, one arm doing all the work, enough rest?
- Any enemy whose sequence is still unconfirmed ([charting.md, "Stock sequences"](docs/charting.md#stock-sequences)): did it move and fire as expected?
- Is it fun? What would you want more of?

Turn each answer into a change in the chart or the world, rebuild under the next working title, rerun step 5, and send again. When a lesson would have saved a playtest, add it to "Things that cost a playtest to learn" in docs/charting.md.

## Sharing a finished level

A built ZIP contains the song and the game's enemy sequence definitions (copied from `local-data/`), so it is never shared as it is.

```sh
python3 tools/share_level.py pack "local-scenes/Name.zip" out/ --index --level-version 1.0.0 --source-url "https://…" --backup-url "https://…" --song-title "Song" --artist "Artist" --tag neon --tag chase
python3 tools/share_level.py validate --strict out/<slug>
```

- `pack` writes a folder without the song and without the definitions: a fingerprint lets the installer recognise the other player's copy of the recording and line it up, and the level lists the names of the sequences it uses. It also records the link (step 0a), the tags, and a workout summary counted from the chart.
- **A level's own enemy packs go with it.** `pack` finds them beside the ZIP (`Name.packs/`), checks each with the mod kit's reader and copies it to `packs/<id>/` in the folder, with a preview sheet of its enemies. It refuses a missing, changed or invalid pack. `validate --strict --index /path/to/gunkata-levels/levels` also refuses a pack id or enemy-set name that another pack in the library already holds (`pack_collision`): choose another name.
- **The public index takes Gunkata (mod-kit) levels only.** `--index` makes `pack` refuse a stock-game level, and `validate --strict` rejects one (`stock_level`): pack the default build, not the `--stock` one. Without `--index`, a stock-game level still packs for passing around by hand. The folder's name (the slug) comes from the title and carries no version; `--level-version` records the level's version in the manifest.
- **`pack` refuses to run without `--source-url`.** If the person has not given the link, ask for it. `--no-source` is only for a pack that stays on this computer; `python3 tools/share_level.py set-source out/<slug> --source-url "https://…"` adds the link later without rebuilding anything.
- **Backup links are optional** (`--backup-url`, repeatable, up to five): other uploads of the same recording, for players the first link does not play for (a video blocked in their country). Ask for one when the level is made (step 0a). `set-source out/<slug> --backup-url "https://…"` adds one later, `--remove-backup-url URL` or `--clear-backups` takes them out, and `validate --strict` checks them like the primary. `--release-note "Album version"` says which release the level was charted to.
- **Do not include the audio** unless the person tells you it is theirs to share (their own work, written permission, or a Creative Commons licence) and gives you a sentence saying so. Then: `--include-audio --licence "own work" --licence-note "…"`. A commercial release is never included.
- `validate --strict` must pass before the folder goes anywhere. It rejects audio that is not declared, any sequence definition, a missing or malformed link, and a stock-game level.
- `install` (and the desktop app) put the definitions back from the installing player's own game, so `install` needs step 1's `setup` on that computer.

**Submitting to the public index.** Levels are not added by pull request. The person submits, and the maintainer plays each submission on a headset before it is listed.

1. The level has been played to the end in a headset by the person (step 8). Do not suggest submitting a level that has only desktop checks.
2. Either the person opens the desktop app's **Submit a level** page and chooses the built ZIP (the app packs, checks and makes the file, with the level's packs from `Name.packs/` beside the ZIP; it refuses a stock-game build), or you pack and validate as above and zip the folder: `cd out && zip -r <slug>.gunkata-submission.zip <slug>`.
3. The person opens the "Level submission" form on the index repository (the app's **Open submission page** fills it in), attaches the file (the app writes it to their Downloads folder) and submits it under their own GitHub account. You do not open issues for them.
4. A level's own enemies need no pull request: they are in the submission as a pack (docs/packs.md), and the maintainer sees them listed with their preview before playing. A pull request on the Gunkata repository is the route only for what a pack cannot express: a new base mechanism, player guns, sounds. Open one when the person asks; it holds the changes under `modkit/` only, never the level, the song or anything of the game's. Its link goes in the form's "Kit pull request link" field, which the app shows only for such a level, and the level is added to the library after that kit change is released.
5. Submissions are reviewed by hand: each one is played before it is accepted. This can take up to five days. You will get a reply on your submission either way.

[docs/sharing.md](docs/sharing.md) has the format, the rules for hosted audio, the public level index and the maintainer's side.
