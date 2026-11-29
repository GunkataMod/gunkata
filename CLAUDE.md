# Gunkata: guide for an AI assistant

Gunkata builds custom levels for Pistol Whip on Quest (game version 1.6.0.2) from Python: a chart on the game's beat grid, a themed world of low-polygon scenery and animated set pieces, and lighting that follows the music. The output is a ZIP the game imports from `CustomLevels/zip`.

You are here because someone said something like "make me a level for this song in this theme". Work through the eight steps below in order. Each step names its command, what to read in the output, and when to stop and fix.

## Rules that do not bend

- **Nothing of the game's and no music goes into the repository.** `local-scenes/` (built levels, which contain the song) and `local-data/` (data read from the player's own game) are git-ignored. Keep audio, the game file and anything derived from them there or outside the repository. Never commit them, paste them into a file, or upload them.
- **The player supplies the song and owns the game.** Do not download songs or game files for them.
- **Say which checks you ran.** Desktop checks prove a level is well formed. Only a headset run shows whether it plays well. Report the two separately and never describe a level as tested when it was only built.
- **Use stock sequence names.** Chart in beats with the short names in `SEQUENCES` (`gunkata/chartkit.py`). The game ignores the movement of an invented sequence.
- Run `python3 -m unittest discover -s tests` before you call anything finished.

## Where things are

| Path | What it is |
|---|---|
| `gunkata/chartkit.py` | `Chart`: phrase notation, the report, the workout summary, easier difficulties |
| `gunkata/scenes.py` | The three example levels: charts, stage builders, the registries a new level joins |
| `gunkata/autochart.py` | A first-draft chart from the accent map |
| `gunkata/modelkit.py` | Low-polygon models as node trees with tweens |
| `gunkata/perches.py`, `gunkata/obstacle_shells.py`, `gunkata/lighting.py` | Platforms for raised enemies, themed shells round the game's obstacles, colour cues |
| `gunkata/sequences.py` | Reads the game's enemy sequences from the player's own game file into `local-data/` |
| `gunkata/export.py` | Writes the ZIP |
| `tools/listen.py` | Bar-by-bar drum and loudness map of a recording |
| `tools/preview_scene.py`, `tools/check_sightlines.py`, `tools/flow_metrics.py`, `tools/model_view.py` | Desktop simulator, hidden-enemy check, comparison with the built-in charts, single-model render |
| `tools/share_level.py` | Packs a level without its audio for sharing |
| `modkit/` | Patches the player's own game file with extra enemy sets, materials and invisible obstacles |
| `app/` | Desktop app that installs shared levels and runs the mod kit |

Detailed guides, to read when a step says so:

- [docs/charting.md](docs/charting.md): how to chart so it flows, the numbers to aim for, phrase notation, and the list of things that cost a playtest to learn. **Read all of it before writing a chart.**
- [docs/worlds.md](docs/worlds.md): how to build a themed world and register a new level.
- [docs/music_to_chart.md](docs/music_to_chart.md): what the built-in charts do with the music, measured.
- [docs/autochart.md](docs/autochart.md): the automatic first draft.
- [docs/format.md](docs/format.md): what the game's loader accepts. Its last section, "How the game reads a scene", is authoritative; earlier sections are older notes.
- [docs/sharing.md](docs/sharing.md): sharing a level without its audio, and the public level index.
- [modkit/README.md](modkit/README.md), [app/README.md](app/README.md): the mod kit and the desktop app.

## The workflow

### 0. Ask before you start

Get from the person: the path of their own audio file; the theme, in a sentence or two; whether a Quest is connected by USB with developer mode on; whether they want the mod kit (step 6). If they named moments they care about ("the drop at 1:10"), write them down.

### 1. Set up (once per computer)

```sh
python3 --version                      # 3.9 or newer
python3 -m pip install -r requirements.txt     # numpy, scipy, Pillow for the tools
ffmpeg -version                        # needed to read and encode audio
adb devices -l                         # the headset should be listed as "device"
adb shell dumpsys package com.cloudheadgames.pistolwhip | grep versionName    # must be 1.6.0.2
```

If `adb` is not on the PATH it is usually in the Android SDK's `platform-tools` folder. With several Android devices attached, add `-s SERIAL` (from `adb devices`) to every `adb` command.

The enemy sequence definitions are the game's data and are not in the repository. Read them from the player's own copy, once:

```sh
mkdir -p local-data
adb pull /sdcard/Android/obb/com.cloudheadgames.pistolwhip/main.2105.com.cloudheadgames.pistolwhip.obb local-data/
python3.12 -m venv .venv && .venv/bin/pip install -r modkit/requirements.txt
.venv/bin/python -m gunkata setup --game-file local-data/main.2105.com.cloudheadgames.pistolwhip.obb
python3 -m gunkata setup               # prints "115 enemy sequences in .../local-data/sequences.json"
```

The pull is 1.6 GB. Keep the file: it is also the original the mod kit needs, and the way back from a patch. `setup` refuses a file that is not the 1.6.0.2 original (a game already patched by the mod kit is refused too: use the saved original). Without the cache every build stops with a message that repeats these commands. If no headset is available yet you can still listen, draft and run the tests, but you cannot build.

Then `python3 -m unittest discover -s tests` must pass. The tests use their own synthetic sequences (`tests/sequence_fixture.py`) and need no game file.

### 2. Listen

```sh
python3 -m gunkata rhythm "song.mp3" -o local-scenes/song.rhythm.json   # a first estimate: read "grid" (bpm, offset, confidence)
python3 -m demucs "song.mp3"                                # optional, much better drums: writes stems
python3 tools/listen.py "song.mp3" --bpm 120 --offset 0.17 --stems separated/htdemucs/song --json local-scenes/song.accents.json
```

- Read the "kick lands" line first. A steady non-zero figure is an offset error: correct `--offset`. A figure that grows is a tempo error or a played recording that drifts: give `--drift beat:seconds,...`. Rerun until it is near zero.
- Find the real downbeat (`--downbeat N`): the first sound is often a pickup. charting.md, Method steps 1 and 2.
- **Read every bar line of the output.** It is the nearest thing you have to hearing the song. Write down, with times: the sections; where the kick enters and leaves; dead stops; fills; the quiet bars; every jump in level and its size; and the three or four biggest moments. Those moments get the set pieces.
- Keep the accent map (`--json`). Steps 3, 5 and 6 use it. It derives from the recording, so it stays in `local-scenes/`.

### 3. Draft

```python
from gunkata.autochart import draft_chart, explain, to_source
chart = draft_chart('local-scenes/song.accents.json', seed=0, style='balanced')
print(explain(chart)); print(to_source(chart))
```

Try a few seeds and styles (`balanced`, `melee`, `gun`, `cardio`; [docs/autochart.md](docs/autochart.md)). The draft is scaffolding: it gets density, rests and the empty bar before each drop about right and has no ideas. It has never been played in a headset. Paste `to_source` output into `gunkata/scenes.py` as `<key>_chart(duration)` and rewrite it section by section in step 4.

### 4. Design

Chart ([docs/charting.md](docs/charting.md)):

- One idea per section, two to seven bars each, and change one thing between neighbours. Bring an idea back mirrored or with one thing added.
- Alternate strikes and shots so each move sets up the next. Dodge, then punch; never punch, then dodge.
- Write an enemy on the beat it should be shot on. No drums means footwork; a drop or a return of the kick takes a strike, then the shooting starts.
- Leave the bar before a big jump empty. Put set pieces in the rests and on the biggest moments from step 2.

World ([docs/worlds.md](docs/worlds.md)):

- Register the level under a new key (`SONGS`, `ENEMY_SETS`, `PERCH_STYLES`, `DOWNBEATS` and a builder in `song_scene` in `gunkata/scenes.py`; `BRIEFINGS`, `PALETTE_CUES` and `FAMILIES` in `gunkata/productions.py`; a cover PNG): worlds.md has the checklist and a minimal world that builds.
- Build a theme kit: ground and scenery that repeat every six to eight metres within nine metres of the lane, a shell style for the game's obstacles, a perch style for raised enemies, a lighting family (`Family` of `Look`s).
- Build models with `gunkata/modelkit.py` and look at each one: `python3 tools/model_view.py BUILDER out.png --module gunkata.yourmodule` (BUILDER is a function in that module that returns a `Node`).
- Stage set pieces with tweens fired by chart events, within about fourteen metres of the player (the fog is close). Bring enemies in through events where the theme allows: a door, a pod, a beam.
- A prop the player must dodge is in place four seconds early and hides one of the game's obstacles, which is what actually collides.

The three example levels are worked examples for all of this: a neon grid chase (`derezzed`: `grid_*.py`), a hotel (`genesis`: `hotel_*.py`) and a gothic siege (`emperor`: `imperium*.py`).

### 5. Check on the desktop

Build (step 6), then run every check and fix what it reports. Repeat until clean.

| Check | Command | Meaning |
|---|---|---|
| Chart report | printed by the build | One line per section: enemies, enemies a minute, moves. Read each against the loudness of that section (charting.md, "What the music decides"). A line starting `!` with a time (`pillars on both halves leave no way through`, `shield guard under a duck bar`, `shield guards 0.20s apart`, too many shooters at once, an obstacle straight after a strike) stops the build with `Chart problems`: fix the chart at that time. |
| Accents | build with `--accents local-scenes/song.accents.json` | `strikes on a drum hit: 22/22; shots on a drum or note: 72/73`, then each strike that lands on no drum. Move every one of those. |
| Workout | printed by the build | Squats and leans a minute, strikes per hand, spells of work and rest, left/right balance. A line starting `?` is a side taking more than 60%. |
| Floating enemies | the build fails with `Enemies floating in mid-air` | A raised enemy has no perch. Add one, or lower the enemy. |
| Sightlines | `python3 tools/check_sightlines.py "local-scenes/Name.zip" --lean 0.4` | Each line is an enemy the player cannot see (`blocked via <prop>`) or with `no surface at feet`. Clear all of them. |
| Simulator | `python3 tools/preview_scene.py "local-scenes/Name.zip" out.png --encounters --times 54 55 56 57` | Frames from a camera that leans and squats like a player. The game's own obstacles are red boxes at collider size. Look at a frame a second before every set piece and in every dense passage. Defects: red showing outside a shell; a prop wider than the red inside it; an enemy you cannot find; a set piece already grey with fog; a moving prop parked in the lane before its cue. Add `--clip out.mp4 --clip-range START STOP` for a moving clip. `--difficulty` chooses the chart. |
| Flow | `python3 tools/flow_metrics.py "local-scenes/Name.zip"` | Density, rests, height and aim swing beside the built-in charts' figures in charting.md. |
| Tests | `python3 -m unittest discover -s tests` | Must pass. Add a test for your level's invariants next to the examples in `tests/test_chartkit.py`. |

Look at the rendered frames yourself. Do not report a check as passed because the command exited with status 0.

### 6. Build both versions

```sh
python3 -m gunkata cinematic "local-scenes/Song - World v1.zip" --track KEY --audio "song.mp3" --accents local-scenes/song.accents.json
python3 -m gunkata cinematic "local-scenes/Song - World v1 (mod kit).zip" --track KEY --audio "song.mp3" --accents local-scenes/song.accents.json --modkit --title "Song - World v1 (mod kit)"
```

- The first plays on the unmodified game. The second needs a game patched with the mod kit ([modkit/README.md](modkit/README.md)): invisible obstacles inside exact-size shells, painted materials, and the kit's enemy sets. Build the mod-kit version only if the person wants the kit, and say plainly that it modifies their installed game and how to undo it.
- The command refuses to overwrite a file. Put a version number in the title and raise it for every build you send: the game lists levels by title.
- `--difficulty Normal` or `Easy` builds the thinned chart as a separate level.
- Run step 5 on each ZIP you intend to send.

### 7. Send to the headset

```sh
adb shell am force-stop com.cloudheadgames.pistolwhip
adb push "local-scenes/Song - World v1.zip" /sdcard/Android/data/com.cloudheadgames.pistolwhip/files/CustomLevels/zip/
adb shell ls -l /sdcard/Android/data/com.cloudheadgames.pistolwhip/files/CustomLevels/zip/
```

The game imports the ZIP on its next launch; the level appears under **Remixes > Local**. If it is not listed, the game rejected `level.pw` ([docs/format.md](docs/format.md), "The level list"). The desktop app in `app/` does the same for people who do not use a terminal, and installs levels shared without audio ([docs/quest.md](docs/quest.md) has the manual routes). Applying the mod kit to the headset is a separate, explicit step: do it only when asked, with the app's Mod kit page or the commands in modkit/README.md, and keep the original file.

### 8. Ask the human

You cannot hear the song or wear the headset. After sending, say exactly what you checked at the desk and what nobody has checked yet, then ask for feedback you can act on. Ask specific questions, and ask for times:

- Did the level appear in the list and play to the end? Was the music in time with the first enemies?
- Which moments felt great, and where (a time or "the part after the first drop")? Which felt flat, crowded or unfair?
- Was any enemy or obstacle hard to see, or did anything hit you that you could not see coming?
- Did each set piece read as what it is meant to be? Was any of it lost in the fog or hidden behind something?
- Colours in the headset: can you always see the enemies against the scene? Any cue too dark or too bright?
- How hard did it feel on the body: enough squats and leans, one arm doing all the work, enough rest?
- Is it fun? What would you want more of?

Turn each answer into a change in the chart or the world, rebuild under the next version number, rerun step 5, and send again. When a lesson would have saved a playtest, add it to "Things that cost a playtest to learn" in docs/charting.md.

## Sharing a finished level

A built ZIP contains the song, so it is never shared as it is. `python3 tools/share_level.py pack "local-scenes/Name.zip" out/ --song-title "Song" --artist "Artist"` writes a folder without the audio, with a fingerprint the installer uses to fit the other player's own copy of the song; `validate` checks it. [docs/sharing.md](docs/sharing.md) describes the public level index and how to submit to it.
