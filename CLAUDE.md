# Gunkata: guide for an AI assistant

Gunkata builds custom levels for Pistol Whip on Quest (game version 1.6.0.2) and on Steam (PC VR, game version 1.6.0.3) from Python: a chart on the game's beat grid, a themed world of low-polygon scenery and animated set pieces, and lighting that follows the music. The output is a ZIP the game imports: on Quest from `CustomLevels/zip`, on Steam from `%PUBLIC%\PistolWhip\Sideloads\zip\`. The same ZIP serves both. A maker with only a Steam copy of the game takes route C in step 1 and the Steam way in step 11; no Quest is needed at any step.

You are here because someone said something like "make me a level for this song in this theme". Work through the steps below in order. Each step names its command, what to read in the output, and when to stop and fix.

**You are the designer.** The tools do the deterministic work: they hear the song as far as measurement can, check a design on paper, build what you design and measure the result against the game's own levels. They cannot choose the level's identity, its places or the figure each passage is made of. That is your job, after talking to the person about the level they want. A generator that learned everything the game's levels offer chose a passage's figure no better than always answering "a line" ([docs/lessons/what_data_cannot_decide.md](docs/lessons/what_data_cannot_decide.md)).

**The old workflow is superseded.** This project first made levels by drafting a chart automatically, writing the chart first, fitting a world round it, fixing faults row by row and testing each change in a headset. It produced subpar results: nine levels that felt alike, charts inside every measured range that were no fun, enemies standing in mid-floor with scenery merely nearby, and rounds of fixes that made each level tamer ([docs/lessons/mistakes.md](docs/lessons/mistakes.md)). Its documents are kept and marked superseded ("The superseded workflow", at the end). Do not follow them as a method.

## Rules that do not bend

- **Nothing of the game's and no music goes into the repository.** `local-scenes/` (built levels, which contain the song, and everything derived from the recording) and `local-data/` (data read from the player's own game) are git-ignored. Keep audio, the game file and anything derived from them there or outside the repository. Never commit them, paste them into a file, or upload them. `tests/test_publish_line.py` checks the tracked tree for this line.
- **The player supplies the song and owns the game.** Do not download songs or game files for them.
- **Say which checks you ran.** Desktop checks prove a level is well formed. Only a headset run shows whether it plays well. Report the two separately and never describe a level as tested when it was only built.
- **You cannot hear, and you cannot see the headset.** Measurements and desk checks find what differs; they never approve a sound or a look. The person's ear decides which sounds matter (step 2). Send every sound to the person as an audio file they can play (with an A/B file against any reference) before it goes into a build ([modkit/README.md, "Making a gun's sounds"](modkit/README.md#making-a-guns-sounds)). Send a render of anything modelled after a reference, beside that reference at the same angle, before building ([docs/worlds.md, "Working from a reference"](docs/worlds.md#working-from-a-reference)). A round at the desk takes minutes; a round through the headset takes an hour.
- **Hear everything before you choose anything.** Run every hearing aid in step 2, and have the person confirm what matters, before the identity is chosen. A timing finding bolted onto a finished design does not work ([docs/lessons/mistakes.md](docs/lessons/mistakes.md), item 16).
- **Nobody grades their own work.** The design (step 5) and the built level (step 8) are read by a reviewer who did not make them: a fresh agent or another model, given copies of the documents, not your conclusions ([docs/lessons/mistakes.md](docs/lessons/mistakes.md), items 9 and 11). Every reviewer gets the same rule book and attacks the work against it; every point is adopted or rejected in writing ([docs/lessons/body_score.md](docs/lessons/body_score.md), section 7).
- **The body score comes before the staging.** The person taps the song once; their taps and the analysis become a choice map and then a body score (what the body does, beat by beat), checked by their ear as a spoken track before any enemy is placed (step 2b). Every move added or changed later names the stress it answers and, where it is staged from the game's own levels, the idea lifted ([docs/lessons/body_score.md](docs/lessons/body_score.md)).
- **Firm rules never bend; bounded rules give way to the design.** Firm: physical impossibilities and the project's play rules below; a firm failure is fixed. Bounded: anything calibrated on the built-in levels; inside their range passes, and a failure is fixed or kept with its design reason. Descriptive: reported only ([docs/gates.md](docs/gates.md)).
- **One headset ask, at the end.** Everything that can be judged at the desk is judged there first. The person plays a level that has passed the gates and the desk review, once (step 11).
- **Use stock sequence names.** Chart in beats with the short names in `SEQUENCES` (`gunkata/chartkit.py`). The game ignores the movement of an invented sequence.
- Run `python3 -m unittest discover -s tests` before you call anything finished.
- Read [docs/lessons/README.md](docs/lessons/README.md) before your first level. It is one page: the ten findings to carry into every level and what to read at each step.

### The project's rules for a good level

These are this project's rules, learned from playing every build in a headset ([docs/lessons/verdicts.md](docs/lessons/verdicts.md)). The gates enforce them as firm ([docs/gates.md](docs/gates.md), R1 to R5 and S2). The built-in levels do not all keep them; each says what they do instead.

- **Single pistol, in the right hand.** Every target, shot or punched, is taken by one gun hand; two punches under 0.35 s apart, or a punch under 0.30 s after a shot, cannot be done. The built-in charts are written for two guns.
- **A punch the design depends on is a shield guard.** Any punch that answers a motif, or that the figure cannot do without, is a shield guard. Many built-in levels (28 of 43) have no shield guards at all.
- **A brute to be shot stands alone.** Nobody else is due within 0.6 s of a four-hit enemy that is shot; a line of shot targets is two-hit at most. In the built-in levels half the four-hit enemies have company.
- **Close runners keep coming and end in the player's path.** A punch target comes on a diagonal, fires on the run and ends in front of the player, within reach; every other runner goes from cover to cover. Nothing stops 1.2 to 4 m beside the player and fires (at most six such a level, the built-in levels' 0 to 6). Few built-in runners end in the player's path.
- **One punch target approaching at a time**, except a declared shoulder-to-shoulder guard figure (R1a, `--one-swing` or a shared `run_tag`). A punch target is a shield guard or a four-hit who appears close; a multi-hit enemy to be shot is in clear view 0.9 s (two-hit) or 1.3 s (four-hit) first.
- **Nobody is due during a dodge** (0.7 s before to 1.0 s after a duck or lean pillar) except the punch right after it, and a pillar forces a real lean: no pillar pairs as a lean.
- **Nobody fires unseen.** An honest player must see every enemy in time to deal with it. The built-in levels essentially never break this.
- **Every confirmed motif statement is answered.** A sound the person has heard and confirmed (step 2) gets its answer every time it comes. The reference levels answer motifs only by chance; in play, a horn with nothing on it was "super weird".

The desk tools of step 8 check the rules learned from the body-score rounds ([docs/lessons/verdicts.md](docs/lessons/verdicts.md), rules 38 to 47): punch targets end in front of the player without crossing his path, no man to be shot stands on a runner's line, opposite posts leave a gap a body can cross, every obstacle is seen coming for a second and never drops from overhead, no shot line passes where an obstacle will stand, and nothing leaves the player waiting in loud music. The peaks braid shots, punches and dodges in every bar, and a run of zeros on the desk checks says a level is fair, not that it is intense.

The gates do not yet enforce these, the rules from the latest rework rounds ([docs/lessons/verdicts.md](docs/lessons/verdicts.md), rules 25 to 37): each audible part of the song has one figure bound to named hits and every return of a layer is a hit ([mapping.md](docs/lessons/mapping.md)); figure types change from part to part, enemies go from cover to cover, face the player, stand on something visible inside the view, and fire ([staging.md](docs/lessons/staging.md)); the player never passes through scenery; nothing pale or near white; a set piece never costs the place its walls.

## Where things are

| Path | What it is |
|---|---|
| `gunkata/hear/` | `python3 -m gunkata hear` (`map`, `motifs`, `stabs`, `like`): the song bar by bar, recurring figures from the notes, stabs and drumless hits from the audio, and the other statements of a figure the person confirmed |
| `tools/listen.py`, `tools/song_notes.py`, `tools/song_gestures.py`, `tools/score_sheet.py` | The grid, drums and loudness; notes, drum classes and syllables; slow sweeps and swells; the song bar by bar on one sheet |
| `tools/ear_clip.py` | Click clips, layer clips and timing variants for the person's ear check |
| `tools/motion_recorder.html`, `tools/motion_server.py`, `tools/tap_moments.py`, `tools/motion_events.py` | The tap-out: the person taps the song once on the laptop (tap mode), and the taps are merged, put on the grid and set beside the measured sounds ([docs/motion_capture.md](docs/motion_capture.md)) |
| `tools/hear_lines.py`, `tools/hear_gestures.py` | The lines a listener follows (lead, riff, bass) and the gestures (held notes, layer cuts) for the choice map ([docs/hearing_lines.md](docs/hearing_lines.md)) |
| `tools/cue_track.py --moves` | The choice map (one neutral word on every stress) and the body score (a spoken body move on every chosen stress), for the person's ear |
| `tools/cue_listen.py`, `tools/cue_track.py` | The song with a click on every cue of a built level; the song (or a desk video) with a spoken word on every cue, from a cue list or a built ZIP |
| `gunkata/design/` | `python3 -m gunkata design` (`new`, `check`, `page`, `form`): the design folder, its paper checks, the one page the person reads, the identity ranges |
| `gunkata/places/` | Places first, as a Python library: `Geo` (solids, carves, doors, runways), place kinds, anchors from a design, a paper check of the built places |
| `gunkata/body/` | The body model: one torso and one gun hand playing a chart (`skeleton`), an honest player's sight (`eyes`), exertion beside the reference levels (`score`), the event format (`pack`) |
| `gunkata/gates/` | `python3 -m gunkata gates ZIP`: every desk gate on a built level, in three tiers |
| `gunkata/study/` | `python3 -m gunkata study`: the built-in levels read from the player's own game (the Quest file, or the charts from a Steam folder) into `local-data/study/` (optional) |
| `gunkata/study/patterns.py` | `python3 -m gunkata study patterns` (`index`, `search`, `remix`, `figures`, `templates`): passages of the built-in levels cut, tagged and searched on the player's own computer, to lift staging from; the figure catalogue is [docs/lessons/figures.md](docs/lessons/figures.md) and its pooled templates `gunkata/data/reference/figures.json` |
| `gunkata/data/reference/` | The shipped pooled ranges the checks read (no level named, no per-level value) |
| `tools/review_level.py`, `tools/one_hand.py`, `tools/preview_scene.py` | Whole-level contact sheets and desk video with kill marks; the one-hand timing check; the desktop simulator |
| `gunkata/chartkit.py` | `Chart`: phrase notation, the stock sequences, the report, the workout summary, easier difficulties |
| `gunkata/levels/` | Your levels: one module each (written by `new-level`), and `gunkata/levels/KEY/design/` for each design |
| `gunkata/levels/halo_ringfall*.py` | The worked example in code: places built first, every enemy on a named anchor ([examples/ringfall](examples/ringfall/README.md)) |
| `gunkata/modelkit.py` | Low-polygon models as node trees with tweens |
| `gunkata/packkit.py` | A level's own enemies: models on the game's skeletons, written as an asset pack (`python3 -m gunkata pack …`) |
| `gunkata/perches.py`, `gunkata/obstacle_shells.py`, `gunkata/lighting.py` | Platforms for raised enemies, themed shells round the game's obstacles, colour cues |
| `gunkata/sequences.py` | Reads the game's enemy sequences from the player's own game file into `local-data/` (from a Steam game folder through the mod kit's `sequences` command: step 1, route C) |
| `gunkata/export.py` | Writes the ZIP |
| `gunkata/scenes.py` | The three example levels and `song_scene`, which assembles any level |
| `tools/check_sightlines.py`, `tools/check_paths.py`, `tools/check_world.py`, `tools/check_staging.py`, `tools/flow_metrics.py`, `tools/feel_check.py`, `tools/chart_patterns.py` | Desk checks of a built level (step 8) |
| `tools/check_lane.py`, `tools/check_doors.py`, `tools/check_line_of_fire.py`, `tools/check_duck_window.py`, `tools/check_multihit_view.py`, `tools/frame_colour_audit.py`, `tools/frame_strip.py` | Desk checks written after faults the gates passed: the player through scenery, bodies through closed doors, shots blocked by the collider floor, men due during a dodge, multi-hit men with too little time in view, white and blank frames, a frame strip to look at ([docs/gates.md](docs/gates.md#desk-tools-beside-the-gates)) |
| `tools/check_punch_end.py`, `tools/check_runner_blocks.py`, `tools/check_pillar_gap.py`, `tools/check_obstacle_warning.py`, `tools/check_fire_through_obstacles.py`, `tools/check_eager.py` | Desk checks written after the body-score rounds: punch targets that run past the player, shot targets behind or run through by a runner, opposite posts with no gap, obstacles not seen in time or dropping from overhead, shots stopped by an obstacle's collider before its prop arrives, and stretches of loud music with nothing to do ([docs/gates.md](docs/gates.md#desk-tools-beside-the-gates)) |
| `tools/variety.py`, `tools/lift_fidelity.py` | Figure types per part of a design; whether a lifted part still resembles its built-in source, against random passages |
| `tools/make_poster.py`, `gunkata/poster/`, `tools/make_cover.py` | A level's poster in the game's house style, and its cover |
| `tools/share_level.py` | Packs a level for sharing without its audio and without the game's sequence definitions, with any enemy packs of its own; validates and installs such folders |
| `tools/add_to_app.py` | Hands a built level ZIP (and its enemy packs) to the desktop app's My levels, for the person to install with one button (step 11); standard library only |
| `tools/build_hashes.py` | Proves the registered levels still build to the same bytes after a change to shared code |
| `modkit/` | Patches the player's own game file (Quest) or game folder (Steam): invisible obstacles, materials, and enemy sets from asset packs |
| `app/` | Desktop app that sets the mod kit up on the player's game (a Quest, or Steam in the Windows app), installs shared mod-kit levels, and installs a level the person built (My levels, from 0.4.3) |
| `gunkata/autochart.py`, `tools/pattern_advisor.py`, `tools/song_features.py` | Superseded as a method: the automatic first draft and the old passage advisor (see the end) |

Detailed guides, to read when a step says so:

- [docs/lessons/](docs/lessons/README.md) (current): what this project learned, readable without running anything. [mapping.md](docs/lessons/mapping.md) (mapping a song by its parts, and the order of work with the person), [staging.md](docs/lessons/staging.md) (variety, cover to cover, groups, lifting from the game's levels), [what_holds.md](docs/lessons/what_holds.md) (what holds across the built-in levels and what is one family's habit), [built_in_levels.md](docs/lessons/built_in_levels.md) (what the game's own levels do), [verdicts.md](docs/lessons/verdicts.md) (the project's rules from play), [what_data_cannot_decide.md](docs/lessons/what_data_cannot_decide.md), [grammar.md](docs/lessons/grammar.md) (the one-page grammar of a level), [music.md](docs/lessons/music.md), [mistakes.md](docs/lessons/mistakes.md), [rules.md](docs/lessons/rules.md) (every rule audited against the built-in levels), [body_score.md](docs/lessons/body_score.md) (the tap-out, the choice map, the body score, staging it by lifting from the game's own levels, and the one-rule-book review).
- [examples/ringfall](examples/ringfall/README.md) (current): one level made this way from brief to desk review, with every document it produced. **Ringfall has been checked at the desk only; its headset verdict is still to come.**
- [docs/hearing.md](docs/hearing.md) (current): every hearing command, what to read, the motif table and the ear check.
- [docs/gates.md](docs/gates.md), [docs/body.md](docs/body.md) (current): the gates and their tiers; the body model and the one-hand check.
- [docs/study.md](docs/study.md) (current): studying the built-in levels from your own game.
- [docs/worlds.md](docs/worlds.md) (current): scaffolding and registering a level, building a themed world, lighting, the game's enemy and obstacle sets, shells, set pieces, the ending.
- [docs/layout.md](docs/layout.md) (current, measured): where raised enemies stand in the built-in levels and how enemies enter.
- [docs/packs.md](docs/packs.md) (current): a level's own enemies. "Making your own enemies" is the workflow; the rest is the pack format.
- [docs/sharing.md](docs/sharing.md) (current): sharing a level without its audio, the link to its recording, the public level index.
- [docs/steam.md](docs/steam.md) (current): Gunkata on a Steam (PC VR) copy of the game. Read it when the person plays on Steam.
- [modkit/README.md](modkit/README.md), [app/README.md](app/README.md) (current): the mod kit and the desktop app.
- [docs/format.md](docs/format.md) (reference): what the game's loader accepts. Its last section, "How the game reads a scene", is authoritative.
- [docs/quest.md](docs/quest.md) (reference): copying a ZIP to the headset by hand.
- [docs/charting.md](docs/charting.md) (superseded as a method; still the reference for phrase notation, the stock sequences and "Things that cost a playtest to learn"), [docs/patterns.md](docs/patterns.md), [docs/autochart.md](docs/autochart.md), [docs/music_to_chart.md](docs/music_to_chart.md) (superseded or reference: their conclusions are corrected in docs/lessons/). Older notes, not needed: [docs/authoring.md](docs/authoring.md), [docs/cinematic.md](docs/cinematic.md), [docs/research.md](docs/research.md). `docs/index-repo/` holds samples of the level index repository's files; they do not run here.

## The workflow

| Step | What | You hand the person |
|---|---|---|
| 0, 0a | Ask; record the link to the recording | |
| 1 | Set up (once per computer) | |
| 2 | Hear the song, cut it into parts; the person confirms by ear | click clips |
| 2b | The tap-out, the choice map and the body score | the choice map, then the spoken body score |
| 3 | Talk about the level they want, part by part | a one-page brief |
| 4 | Design on paper: stage the body score, lifting from the game's own levels | the design page, then the spoken cue track |
| 5 | Adversarial critique of the design, against one rule book | the revised page, if a place or figure changed |
| 6 | Build the places, empty, and look | |
| 7 | Enemies on their anchors, set pieces, lighting | |
| 8 | Gates, desk checks and the adversarial review of the build | |
| 9 | The ear check of the chart, and the desk video | the cue clip and the desk video with spoken cues |
| 10 | Build the ZIPs to send | the ZIP paths |
| 11 | One headset run | the questions |
| 12 | Turn the verdict into changes and lessons | |

### 0. Ask before you start

Get from the person: the path of their own audio file; **the link to that exact recording** (where it can be found online, normally its YouTube page: step 0a); the song's title and artist; the theme, in a sentence or two, and a reference picture for anything that must look like something in particular (a vehicle, a creature, a gun); **whether they play on a Quest or on Steam (PC VR)**; where their game file is (Quest: the `.obb`; Steam: the game folder, normally `…\steamapps\common\Pistol Whip`), or whether a Quest is connected by USB with developer mode on (step 1); whether their game is patched with the mod kit or they are willing to patch it (step 10: the default build needs it). If they named moments they care about ("the drop at 1:10"), write them down. The questions about the level itself come in step 3, after you have heard the song.

When you cannot ask, or the person does not know, use these defaults and say in the hand-off which ones you used:

| Unknown | Do this |
|---|---|
| Link to the recording | Do not guess one and do not search for one. Build the level, pack it with `--no-source` if it is packed at all, and say in the hand-off that the level has no source link and cannot be submitted until the person supplies it. |
| Song title and artist | Read the file's tags: `ffprobe -v error -show_entries format_tags=title,artist:stream_tags=title,artist -of default=nw=1 "song.mp3"`. With no tags, use the file name as the title and `Unknown artist`. They become the level's name in the game, so say they are a guess. |
| Mod kit | Build the default (Gunkata, mod-kit) version: it is the one the desktop app and the public index take. It plays only on a game patched with the kit, so never patch the game unasked. If the person may not want their game patched, also build `--stock` and say which is which. |
| Quest or Steam | A Quest listed by `adb devices -l`, or a Quest game file, means Quest. A Steam game folder (one holding `Pistol Whip_Data`) on this computer, or a copy of one, means Steam. Ask when you find neither or both. The design and the world are the same for both; only steps 1, 10 and 11 differ. |
| Headset | Quest: `adb devices -l` answers it. With no headset, do everything up to step 10 and hand over the ZIP. Steam: there is nothing to detect; a PC VR headset is needed only to play (step 11). |
| Game file | Look for `main.2105.com.cloudheadgames.pistolwhip.obb` where the person keeps game files and in `local-data/`, and for a Steam game folder (`steamapps/common/Pistol Whip`). Without either and without a headset you can hear, talk, design, critique and run the tests, but you cannot build a ZIP: say so. |
| The person's ear (step 2) | Without it no motif is confirmed: design to the drums and the loudness, answer no motif as a firm promise, and say in the hand-off that nothing was confirmed by ear. |
| The vibe (step 3) | Decide, write it on the page as your choice, and say so. |

### 0a. Record the link to the recording

Every shared level names its source: an https link to the exact recording it was charted to. The desktop app shows that link to other players and, when they have installed the song helper, fetches the song from it; a level without it cannot enter the public index.

- **Ask for it when the level is made**, in the same breath as the audio file: "Where can this exact recording be found online? A YouTube link is the usual answer." The same release matters: a live version, a remaster with a different arrangement or a radio edit will not line up with the chart. If the linked video has an intro before the music that the audio file does not have, ask roughly how many seconds.
- **Ask for a backup link too**: "Is the same recording uploaded anywhere else? A second link helps players in countries where the first video is blocked." A video can be blocked in one country and play in another; up to five backup links are tried in order when the first does not give the song, and a copy is used only when it matches the level's fingerprint. A backup is optional and must be the same recording, not another version. Do not search for one yourself.
- **Write it down where the level lives**: as a comment at the top of `gunkata/levels/KEY.py` (`# Source recording: https://…`, and a `# Backup link: https://…` line for each backup), and repeat it in the hand-off. It is an address, not audio, so it may be committed.
- **Use it when the level is packed**: `--source-url "https://…"` (and `--start-offset-hint SECONDS` for an intro), and `--backup-url "https://…"` once per backup (`"https://… SECONDS"` when that upload has its own intro). See "Sharing a finished level".
- You still do not download the song. The person supplies the audio file; the link only says where that recording is.

### 1. Set up (once per computer)

**To build you need the game's data, not the headset.** That is the Quest game file (routes A and B) or the Steam game folder (route C). The headset is only for copying the file off a Quest (route B) and for playing the level (step 11).

```sh
python3 --version                      # 3.9 or newer
python3 -m pip install -r requirements.txt     # numpy, scipy, Pillow for the tools
ffmpeg -version                        # needed to read and encode audio
ffmpeg -hide_banner -encoders | grep libvorbis    # empty is acceptable: ffmpeg's own encoder is used; if a build fails encoding, step 10
python3.12 -m venv .venv && .venv/bin/pip install -r modkit/requirements.txt    # UnityPy, for `setup` and `study` only
```

There are two Pythons on purpose. Your ordinary `python3` runs the builder, the tools and the tests. `.venv` (Python 3.12 with UnityPy and a pinned numpy, the mod kit's requirements) is used for reading the game file (`setup --game-file`, `study`) and for the mod kit. Do not install `requirements.txt` into `.venv`: the mod kit's packages are pinned so that it writes the same bytes every time. The hearing tools of step 2 add optional installs of their own (Demucs, and a venv for `tools/song_notes.py`); step 2 says when.

The enemy sequence definitions are the game's data and are not in the repository. Read them once from the player's own copy of the game: the Quest game file, `main.2105.com.cloudheadgames.pistolwhip.obb` (1.6 GB), or the Steam game folder. Take whichever route applies.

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

**Route C: Steam on a PC** (Pistol Whip bought on Steam, version 1.6.0.3; no Quest needed). `setup --game-file` reads only the Quest file: given a folder it stops with `No such file`. The mod kit's `sequences` command reads the Steam game folder instead, with the same reader (`gunkata/sequences.py`, given the Steam build's script ids from `modkit/kit/platforms/steam_windows_1_6_0_3.py`), and writes the same cache. Run it from the repository folder with `.venv`. The game folder is the one Steam installed (in Steam: right-click Pistol Whip, Manage, Browse local files); the folder is only read.

```sh
# Windows (PowerShell, in the repository folder)
py -3.12 -m venv .venv
.venv\Scripts\pip install -r modkit\requirements.txt
.venv\Scripts\python modkit\gunkata_modkit.py --platform steam-windows-1.6.0.3 sequences "C:\Program Files (x86)\Steam\steamapps\common\Pistol Whip" local-data\sequences.json

# macOS or Linux, reading a copy of that whole game folder taken off the PC
.venv/bin/python modkit/gunkata_modkit.py --platform steam-windows-1.6.0.3 sequences "/path/to/Pistol Whip" local-data/sequences.json
```

- It prints JSON lines; the last is the result: `"ok": true`, `"count": 115`, `"game_version": "1.6.0.3"`, `"read_from": "original"` (or `"patched"`). The 115 definitions are the same as the Quest 1.6.0.2 file's (`modkit/test_cli.py` compares them when both are present), so a level charted from either plays on both.
- **Its success is the version check.** The files the kit knows in the folder are checked by sha256 against Steam 1.6.0.3 or a Gunkata build of it. Anything else (another game version, a file changed by another tool) is refused with exit status 2 and `not_original`, nothing is written, and the message says to let Steam verify the game files. There is no `--force` for a folder. A folder Gunkata already set up is read as it is (the sequence database is in none of the files the kit replaces); a copy of such a folder made without the `Pistol Whip.gunkata-backup` folder beside it is read only when it is a build the kit lists, so copy the game folder before setting Gunkata up, or copy the backup folder with it.
- **The output goes to `local-data/sequences.json`**, the cache every build reads. Written elsewhere, point `GUNKATA_SEQUENCES` at it. It is the player's own game data: it stays out of the repository and is not shared.
- **Already using the Windows app?** After it has installed a level on that PC, the app has read the same definitions with the same command into its data folder (`%APPDATA%\Gunkata\sequences\steam-sequences.json` on most PCs, [app/README.md, "Steam on this PC"](app/README.md#steam-on-this-pc-windows-app-experimental)). Setting `GUNKATA_SEQUENCES` to that file does the same as the command, without `.venv`.
- **Route C reads no enemy skeletons**, so it writes no `local-data/skeletons.json`. A level's own enemies (`pack build`, step 7) need them, and today they are read only from the Quest file (routes A and B). With Steam alone, use the game's enemy sets and the kit's (`Marines`, `Programs`).
- On Windows, `py` (or `python`) stands for `python3` and `.venv\Scripts\python` for `.venv/bin/python` in the rest of this guide. The docs record the mod kit's commands run on Windows (through the app) but no run of the level builder itself there yet: say so in the hand-off if you build on Windows.

Whichever route, check the result with the ordinary Python:

```sh
python3 -m gunkata setup               # prints "115 enemy sequences in .../local-data/sequences.json"
```

- **`setup` succeeding is the version check** (routes A and B). It refuses any file that is not the 1.6.0.2 original, by checksum, and says so when it passes. Without a headset there is no other check and none is needed. A game already patched by the mod kit is refused too: use the saved original.
- `setup` takes a few seconds on a fast disk. It copies the game data inside the file (0.5 GB) to the system temporary folder, reads it and deletes the copy. It prints the size and the folder before it starts. It writes `local-data/sequences.json`, and from the original file also `local-data/skeletons.json` (the joints of the enemy skeletons, needed only to make your own enemies: step 7).
- Without that file every build stops with a message that repeats the routes. With no game file, no Steam game folder and no headset you can still hear, talk, design, critique and run the tests, but you cannot build a ZIP.

**Optional: study the built-in levels from your own game** (the Quest file; or, for the charts and the pattern library, a Steam game folder). The lessons and the shipped ranges come from a study of the game's 43 built-in levels; with your own game you can read the same data onto your own disk and run the same measurements, and search its passages for staging to lift in step 4 ([docs/study.md](docs/study.md)):

```sh
.venv/bin/python -m gunkata study --game-file "/path/to/main.2105.com.cloudheadgames.pistolwhip.obb"     # about 10 minutes, about 190 MB
.venv/bin/python -m gunkata study --game-file "/path/to/...obb" --only charts                            # the charts alone
.venv/bin/python -m gunkata study --game-file "/path/to/Pistol Whip"                                      # Steam 1.6.0.3: the charts only
python3 -m gunkata study patterns index                                                                    # the passage library, under a second
```

It writes only to `local-data/study/` (or `$GUNKATA_STUDY_DIR`), refuses a folder inside the tracked tree, and never reads the music unless you run `study songs` (which keeps an onset and loudness table and deletes the audio; it needs `vgmstream-cli`). Nothing from it is ever committed, pasted or uploaded. A Steam folder gives the charts only (the worlds and their grids are read from the Quest file only); it is checked by sha256 against Steam 1.6.0.3, as the mod kit's `sequences` command checks it, reads a folder Gunkata has set up through the originals saved beside it, and refuses anything else. Without a study every check uses the shipped aggregates in `gunkata/data/reference/`, and its first line says so; without a passage index, `study patterns search` says so and prints the shipped figure templates instead. Recomputing those aggregates from your study (`study calibrate`) and `design form --nearest` are not written yet.

Then `python3 -m unittest discover -s tests` must pass. The tests use their own synthetic data (`tests/sequence_fixture.py`, `tests/skeleton_fixture.py`, `tests/pattern_fixture.py`) and need no game file.

### 2. Hear the song

You cannot hear. Everything in this step is measurement, and the person's ear confirms what matters before you design. Read [docs/hearing.md](docs/hearing.md) (every command and what to read in it) and [docs/lessons/music.md](docs/lessons/music.md) (what the music decides and what it does not). **Do all of it before step 3**: what the music asks for has to shape the identity, not be fitted to it afterwards.

Work from one WAV copy of the person's recording, kept in `local-scenes/`. The stems folder is named after it (`song`). The numbers below (120 BPM, offset 0.17 s, downbeat 0) are examples: use the values you measure.

```sh
ffmpeg -i "song.mp3" -ar 48000 local-scenes/song.wav
python3 -m gunkata rhythm local-scenes/song.wav -o local-scenes/song.rhythm.json      # a first estimate of the grid
python3 -m pip install demucs                                                          # once: stems
python3 -m demucs -n htdemucs_6s -o local-scenes/separated local-scenes/song.wav     # six stems: drums, bass, guitar, piano, other, vocals
python3 tools/listen.py local-scenes/song.wav --bpm 120 --offset 0.17 --downbeat 0 \
  --stems local-scenes/separated/htdemucs_6s/song --json local-scenes/song.accents.json
VENV/bin/python tools/song_notes.py local-scenes/song.wav \
  --stems local-scenes/separated/htdemucs_6s/song -o local-scenes/song.notes.json     # VENV: see below
python3 tools/song_gestures.py --stems local-scenes/separated/htdemucs_6s/song --mix local-scenes/song.wav \
  --bpm 120 --offset 0.17 --downbeat 0 -o local-scenes/song.gestures.json --sheet
python3 -m gunkata hear salience local-scenes/song.wav --accents local-scenes/song.accents.json \
  -o local-scenes/song.salience.json                                                    # a proposal map, numpy only
python3 -m gunkata hear map --accents local-scenes/song.accents.json --notes local-scenes/song.notes.json \
  --gestures local-scenes/song.gestures.json --salience local-scenes/song.salience.json \
  -o local-scenes/song.map.csv --markdown local-scenes/song.map.md --json local-scenes/song.map.json
python3 -m gunkata hear motifs --accents local-scenes/song.accents.json --notes local-scenes/song.notes.json \
  --gestures local-scenes/song.gestures.json -o local-scenes/song.motifs.csv --markdown local-scenes/song.motifs.md
python3 -m gunkata hear stabs --accents local-scenes/song.accents.json --audio local-scenes/song.wav \
  --stems local-scenes/separated/htdemucs_6s/song -o local-scenes/song.stabs.csv --markdown local-scenes/song.stabs.md
```

- **The grid.** `rhythm` writes `"grid": {"bpm": …, "offset": …, "confidence": …}` into its JSON (also printed in the terminal); both `estimated` and `low` are guesses. A studio recording is nearly always at a whole tempo: try the nearest whole number first and let `listen.py` confirm it. In `listen.py`, read the two "kick lands" lines first: N ms after the grid (aim within 10 ms of zero; add N/1000 to `--offset` if it is steady in every quarter) and the middle half within M ms (aim under 45 ms; M far over 45 with quarters that disagree means the tempo is wrong; quarters that climb or fall steadily want `--drift beat:seconds,...`). Find the real downbeat with `--downbeat N`: the one that puts the kick on 1 and 3, the snare on 2 and 4 and the section changes (`KICK BACK`, `kick out`, `HIT`) at the start of a row. The same number is the level's `downbeat`. `new-level` and `design new` take no downbeat: give their `--offset` the time of the first downbeat in seconds, `offset + downbeat × 60 / bpm` (for example 0.17 + 1 × 0.5 = 0.67 at 120 BPM). It must not be negative (a negative offset stops the build with `Invalid tempo section`); if your measured offset is a few milliseconds below zero, count from the next downbeat instead.
- **Installs.** Demucs is optional but strongly recommended (it pulls PyTorch, and its first run downloads a model; minutes a song on a CPU). Without stems the kick and the sections are still reliable, kick and snare are not told apart, and `ear_clip.py layers` has nothing to play: say so in the hand-off. `tools/song_notes.py` needs its own Python 3.12 venv (`VENV` above); its `--help` prints the install lines. `song_notes.py` reports missing layers and fails if all three are empty. Open the notes JSON: if it holds no notes, say so and lean on `hear stabs` (it needs only the accents and the audio) and the ear check. `song_gestures.py` runs on the mix alone (`--mix` without `--stems`).
- **Read every bar** of `song.map.md` and the `listen.py` table. The map's section letters are an estimate and can lump a whole song into one letter; the passage table is yours to make from the `listen.py` event notes and the loudness: the sections and their returns (a return is the same letter), the loudness class of each bar (quiet, mid, loud: they set the budget, about 22 / 51 / 74 enemies a minute and 67 / 33 / 14 % empty bars), where the drums enter and leave, dead stops, fills, the jumps of 4 dB or more and the three or four biggest moments, and the fade.
- **Read every motif and stab candidate** with its statements, evidence and confidence. They are candidates, not findings. Measured on one song against hits a listener had pinned by ear, the automatic finders got about half: a lone horn stab on all eight of its bars, but only 8 of the 24 notes of a three-note answer two bars later ([docs/hearing.md](docs/hearing.md), "What it found"). Two open-source transcription models were tried on the same sounds and did worse. A figure whose notes are no stronger than the bars around it can be missing entirely.
- **Read the salience proposal beside the drum line and the motif table**, before step 3. `hear salience` scores every sixteenth by how likely the built-in charters were to put something due there (a small network trained on the 43 built-in charts, shipped in `gunkata/data/models/`; held out by song it finds those sixteenths better than the drum map or the bar phase, average precision 0.47 against 0.37 and 0.39). Its terminal summary gives each section the density those charters would have given it and lists the picks the drum map does not show: candidates for the ear check. The map's `salience` column marks them per bar (`#` a pick). It is a proposal the designer may overrule: it says when, never what or which side (both at chance from the music), and its picks are ranked across the whole song, so a quiet section gets none. `--grid-free` hears figures off the beat better. `--against` a design or ZIP lists what it would answer that the chart leaves empty, for while the passages are still being chosen; its findings are never fitted onto a finished design ([docs/hearing.md, section 7c](docs/hearing.md#7c-a-proposal-map-hear-salience)).

**The ear check is the gate before the design** ([docs/hearing.md](docs/hearing.md), section 8). Send the person the clips; keep them in `local-scenes/` (they contain the recording).

```sh
python3 tools/ear_clip.py all --audio local-scenes/song.wav --motifs local-scenes/song.motifs.csv \
  --map local-scenes/song.map.csv -o local-scenes/ear/                          # a click on every candidate
python3 tools/ear_clip.py all --audio local-scenes/song.wav --motifs local-scenes/song.stabs.csv \
  --map local-scenes/song.map.csv -o local-scenes/ear-stabs/                    # its own folder: `all` overwrites its files
python3 tools/ear_clip.py layers --stems local-scenes/separated/htdemucs_6s/song --at 93.9 --span 12 -o local-scenes/ear/
python3 tools/ear_clip.py variants --audio local-scenes/song.wav --motifs local-scenes/song.motifs.csv \
  --motif M1 --motif M3 --from 90 --to 130 -o local-scenes/ear/
python3 tools/ear_clip.py confirm --audio local-scenes/song.wav --motifs local-scenes/song.motifs.csv --motif M1 -o local-scenes/ear/
```

1. Send the survey (`all`; its `all_motifs.txt` is the click key) and ask which clicks follow a sound they would want answered, and what sound in the song they would want answered that has no click.
2. For a sound they name that you cannot find, send the layer clips round their moment (`layers`) and ask which layer holds it and how many seconds in. Do not guess which sound they mean: two guesses from the analysis were both wrong ([docs/lessons/mistakes.md](docs/lessons/mistakes.md), item 12).
3. Offer candidate timings blind (`variants`: one lettered clip per motif you name) and let them pick the one that clicks with the sound. To offer two timings of one sound, add a second motif row set to the CSV by hand (the same bars, shifted) and name both.
4. **More like this one.** Once the person has confirmed one statement of a figure (the times of its hits), rank the other statements that sound like it and send a click clip of the best few:

   ```sh
   python3 -m gunkata hear like --audio local-scenes/song.wav --stems local-scenes/separated/htdemucs/song \
     --bpm 120 --offset 0.17 --seed 23.92,25.71,26.22,27.05 -o local-scenes/ear/like-horn     # or --seed 72:1,72:2.5,72:4.25
   ```

   Two matchers score every instant against the seed: one for the same notes, one for the same kind of sound in the same rhythm on any note. Each cutoff is the 99th percentile of its score at random instants of the song; candidates at the seed's place in the bar come first, then the rest, each group ranked by the better matcher. `like-horn.txt` lists every candidate with both scores and whether its hits are held or short; the clip (`.m4a`) clicks only the top eight (`--top`) and the list says how many more it held back. `like-horn.csv` has the motif table's columns, so `ear_clip.py confirm --motifs local-scenes/ear/like-horn.csv` and `variants` take it. `hear like` takes `--drift beat:seconds,...` as `listen.py` does (default: the accent map's), `--seed-from motifs.csv:M1:3` (refused when that statement is marked predicted), and `--only 2,5` and `--window START END` for a short sparse clip; `ear_clip.py confirm` takes `--only` and `--window` too. A strength is 0 at a matcher's cutoff and 1 at the seed's own level or above (capped). Ask which clicks fall on the sound; mark only what the person confirms. On the two test songs it found all 14 other statements of two horn figures on one and ranked the person's confirmed repeat third on the other, with unconfirmed candidates beside them ([docs/hearing.md](docs/hearing.md#more-like-this-one)). Numpy, scipy and ffmpeg only; without stems it reads the mix alone and finds less.
5. Mark each statement `confirmed` or `rejected` in the motif CSV, from the person's answers only. A time the person pins by ear is not moved by a later measurement; change it only by what they say, judged where the punch lands, with a click clip of the new landing times ([docs/lessons/mistakes.md](docs/lessons/mistakes.md), item 34).

It took about five exchanges and no headset to pin the horn of the worked example. Ask by number ("which clicks are late?"), not yes or no. Find the lead melody this way, by ear: the map's automatic `lead` column names the layer with the most notes, and on two songs pointed at nothing audible ([docs/lessons/mapping.md](docs/lessons/mapping.md), section 6). **Cut the song into its audible parts**: where a layer enters or leaves, each phrase and how often it repeats, what returns at each seam, and whether each drop-out is a rest or a build ([docs/hearing.md](docs/hearing.md), section 9). **Deliverables before step 3:** the bar map; a passage table (bar ranges, seconds, loudness class, drum figure, returns); the parts table; the motif table with every statement, its confidence and the person's decision; the list of passages timed without drums. Name the gaps in the hand-off: what was timed from analysis, each motif's confidence, what the person did and did not confirm, missing stems or notes.

### 2b. The tap-out, the choice map and the body score

A person hears a level as what their body does to the music. Spoken cues that said "shot, shot, punch" on measured onsets never matched what the player heard; a track that spoke body moves on the music's stresses matched at once, on every song tried. Read [docs/lessons/body_score.md](docs/lessons/body_score.md) first.

1. **The person taps the song once: the tap-out is the body score's input.** Start the recorder with `python3 tools/motion_server.py --songs FOLDER` (the folder holding the person's own copy of the song; the server binds to 127.0.0.1 and nothing leaves the computer). On the laptop, open http://localhost:8765 and choose **Tap mode**; on a Quest, the headset browser can reach the same page through `adb reverse tcp:8765 tcp:8765` over USB ([docs/motion_capture.md](docs/motion_capture.md), "Reaching the page from the headset"). They tap where their body feels a stress, at full speed; loose is fine. **What has been used:** tap mode on the laptop, by one player on four songs. Recording in VR, and tapping in the headset browser, have never been tried in a headset: offer the laptop first and say so. Then `tools/tap_moments.py` turns the taps into moments on the grid, beside the measured sounds, for the body score:

   ```sh
   python3 tools/tap_moments.py local-scenes/motion/song/TAKE.json --bpm 120 --offset 0.17 --downbeat 0      --audio local-scenes/song.wav --clip local-scenes/motion/song/moments.m4a -o local-scenes/motion/song/moments
   ```

   Taps were within about 15 ms of measured stresses on average, and supplied patterns no detector found (a riff's tail, off-beat bass notes, a pulse through a build). They are a guide, not a chart: a person taps early from anticipation, especially on a first note. Where taps and analysis disagree, the taps win for which stresses matter.
2. **The choice map.** Every stress the song has (taps, notes, drums, gestures, the confirmed motifs), each marked with one neutral word ("hit"), rendered as a track with `python3 tools/cue_track.py --moves` ([docs/hearing.md](docs/hearing.md), section 9). The person moves to it and says where a hit is off and where a stress has none. One word, not many verbs: a track of many verbs sounds finished and cannot be checked by moving.
3. **The body score.** Per passage, choose which stresses become moves (lean left or right, duck, punch, shot, sweep, hold) and which are travel: in a dense run every other stress; between a dodge right and a dodge left, the stress in the middle is the travel. Escalate: state sparsely, restate, add one thing each time. At the loudest, most driving passages use every tapped note and braid shot, punch and dodge in each bar ([docs/lessons/verdicts.md](docs/lessons/verdicts.md), rule 38). Render it as a spoken-moves track and send it; **build nothing until their ear has checked it.** The score fixes the rhythm and the kind of movement; the staging (step 4) may still differ in direction and vehicle.

Keep the tap logs, the choice map and the score in `local-scenes/`: they are made from the recording.

### 3. Talk to the person about the level

The level's identity is not in the song or in the data ([docs/lessons/what_data_cannot_decide.md](docs/lessons/what_data_cannot_decide.md)). Ask what a player can answer; never ask them to make a design decision (which figure, which identity numbers, which place kind): those are yours. Read [docs/lessons/verdicts.md](docs/lessons/verdicts.md) first, so you know what this project already holds and do not ask it again.

1. What is the level about, and what does the player do in it?
2. What should it feel like: corridors, halls, an open stage, a chase, a duel?
3. Levels they love, and the moment in them they love.
4. How physical: a workout, or a ride?
5. How much punching, and of whom?
6. Close or at a distance; high or level?
7. Which three or four moments of the song matter most, and which sound must be answered every time (play them the confirmed clips from step 2)?
8. For each part of the parts table: what would you want to do there? ("A dodge on the bass and a punch on the snare"; "punch, punch, shoot, getting harder until the bass comes back".) Players answer this well, and it was the most useful thing said about mapping ([docs/lessons/mapping.md](docs/lessons/mapping.md)).

Write their answers, in their words, into a one-page brief and send it back: what you heard them ask for, and what you will decide yourself. Where they cannot answer, use the project's rules and the reference levels' medians, and say on the page that you chose. [examples/ringfall/01_brief.md](examples/ringfall/01_brief.md) is a brief.

### 4. Design on paper

You choose; the data bounds. Read first: [docs/lessons/built_in_levels.md](docs/lessons/built_in_levels.md), [what_data_cannot_decide.md](docs/lessons/what_data_cannot_decide.md), [grammar.md](docs/lessons/grammar.md), [verdicts.md](docs/lessons/verdicts.md), and the worked example's design versions ([examples/ringfall](examples/ringfall/README.md), 03_design_v1 to v3). `tests/fixtures/design_ringfall/` is a complete design folder to copy the shape of every file from.

```sh
python3 -m gunkata new-level KEY --title "Song" --artist "Artist" --world "World name" --bpm 120 --offset 0.17
python3 -m gunkata design new KEY --title "Song - World name" --bpm 120 --offset 0.17 --last-bar 96 --kind built
python3 -m gunkata design form                       # the identity ranges: built-in and reference levels, and density by loudness
```

`new-level` writes `gunkata/levels/KEY.py` (a level that builds at once: a chart stub, a lighting family, a road, the registration) and `tests/test_level_KEY.py` ([docs/worlds.md](docs/worlds.md#adding-a-level-scaffold-it)). `KEY` is a short lower-case name. `design new` writes `gunkata/levels/KEY/design/`: `design.json` (the grid and the sections), `identity.md`, `places.csv`, `palette.md`, `bars.csv`, `motifs.csv` and `loudness.csv`. `--kind` is `built`, `mixed` or `open`. Fill `loudness.csv` from the map's `bar` and `loudness_class` columns, and the sections in `design.json` from the passage table. (`--out DIR` writes `DIR/KEY/design/` instead of under `gunkata/levels/`; a song with drift takes `"drift": [[beat, seconds], ...]` in `design.json`'s `song`, as `Chart(drift=...)`, and `design chart` and every design reader follow it. `--song-map local-scenes/song.map.csv` reads the classes from the map instead, and records its path relative to the design folder; keep the map under `local-scenes/`.) Copy the confirmed statements of the motif table into `motifs.csv`, each with its `answer` (`punch`, `shoot`, `dodge` or `any`).

- **Identity** (`identity.md`): one paragraph in the person's terms; the kind of level; what you took from the person and what you chose; the identity numbers in its JSON block, each a choice inside the ranges `design form` prints. It must differ from every level in `gunkata/levels/`: read their `# The identity:` lines, and after the first build run `python3 tools/chart_patterns.py --compare --track KEY derezzed genesis emperor halo fates saga matrix pirates rapture`. Nine levels that mixed every verb in every bar felt like one level.
- **Places** (`places.csv`): about ten to eighteen, a median of six to eighteen seconds each, at least two changes of scale on the biggest moments, one hue each. Each has its bars, its kind (`tight`, `hall`, `street`, `side`, `open`, `void` or `mixed`), its lane half-width and the anchors its figures need: door slots on a pitch, a ledge run, balconies, gaps, wall tops, floor marks, slabs in threes ([docs/lessons/built_in_levels.md](docs/lessons/built_in_levels.md), sections 1 to 4). Plan it as a journey through distinct places, each recognisable from its outline ([docs/worlds.md, "A theme is a journey"](docs/worlds.md#a-theme-is-a-journey)).
- **Palette** (`palette.md`): three leading figures and up to three occasional ones, each with where it stands, what it comes out of, and its ladder: what changes on each restatement, on one axis (tier, firing, an added obstacle). Add a figure where the music and the place call for one; a figure invented once reads as random.
- **Aim path**: state the order its enemies are shot in and the path the aim travels (a row swept neighbour to neighbour; a wave left to right then right to left; a closing-in shape), chosen on purpose: a player who aims by turning the torso feels every swing. Ringfall's dropship rows were first dealt outside-in, which cost the widest swing between consecutive men and made the level's tightest hand moment; dealt as sweeps, it went away. `python3 -m gunkata.body.aim_path` (and `tools/one_hand.py`'s Aim path section) prints each four bars' yaw sequence, total travel, reversals and widest swing.
- **Stage the body score, lifting from the game's own levels** ([docs/lessons/body_score.md](docs/lessons/body_score.md), sections 4 and 5). The score fixes when the body moves and how; the staging says who and what makes it move. For each passage of the score, find passages in the built-in levels whose rhythm and kind of movement fit (with the pattern library: read your own game once, `python3 -m gunkata study --only charts` (seconds; a Steam folder works), then `python3 -m gunkata study patterns index`; `patterns search` ranks passages by how well their verbs and gaps fit a stretch of the score, `--figure` finds a named figure and `--braid` the densest stretches mixing shot, punch and dodge; [docs/lessons/figures.md](docs/lessons/figures.md) is the catalogue, read it first), take one staging idea (where enemies come from, how they move, where they stand), fit it to the score's times with a small variation (`patterns remix` maps a found passage onto the score's notes and says what changed), and mix sources across the level. Write down for each lift the idea taken (in your own words: never a built-in level's name or rows in the repository) and what it changes on screen. Each verb has several vehicles and they rotate by passage: a lean is a post, a prop arriving with the post inside it, incoming fire, or a close enemy rushing one side; a punch is a shield guard, a runner who closes too fast to shoot, a heavy standing in the path seen from far off. The punch after a dodge comes on the side the dodge leaves the body. Each section has its own shape in space (ahead then above, ahead then below, above and below, a narrow crowded corridor, wide and far). What the search and remix print is the game's chart data: it stays in `local-scenes/`. Without the game's data, use the figure templates in the catalogue (pooled numbers, no passages), and say in the hand-off that no passage was lifted.
- **Parts and figure types** ([docs/lessons/mapping.md](docs/lessons/mapping.md), [staging.md](docs/lessons/staging.md)): each part of the parts table gets one body figure bound to named hits (the lead melody's strong notes take the punches and big events, the bass the weight, the snare the steady shots), restated and escalated on one axis; every return of a layer is a hit. Neighbouring parts use different figure types (pop-in volley, ladder, line on a bridge, lower deck, runners out of doors, walker, drop, guard figure, obstacle run with a punch); no type over about 40 % of the level, no distance band over about a third (`python3 tools/variety.py KEY`). Enemies start behind cover and end beside structure, face the player, stand on something visible, look-up 20 degrees or less. Some arrive together (one sweep within about 0.35 s, a mirrored pair, a flam on a real onset); about a third on shared instants and 15 to 25 % multi-hit, within the one-hand rules. Lift staging from the game's own levels one idea at a time ([staging.md](docs/lessons/staging.md), section 5). Keep a proof table: every cue's layer and measured onset.
- **Every bar** (`bars.csv`): above every passage, decide its one followed layer and lead (what a listener follows there: most cues land on that layer's onsets, the others give only their biggest hits, emphasis is graded and its rests are rests on screen; report each passage's loose and strict shares: [docs/lessons/mapping.md](docs/lessons/mapping.md), section 8), its cell of a bar or two, the one axis it grows on and its ending. Then every enemy, obstacle, set piece and reload seam is a row on a whole beat: what it is (default names `grunt` one hit, `elite` two, `brute` four, `jackal` a shield guard, `ghost` a rider; rename them with an `enemies` map in `design.json`), its role, where it stands (`x`, `y`, `ahead`), its named `anchor` and `anchor_kind`, how it arrives (`run`, `pop`, `drop`, `guard`, `rider`) and its behaviour (`seq`). Every confirmed motif statement has its answer on its beat and nothing else beside it.
- **Values the files accept** (the loader names any other as a problem). `places.csv` `kind`: `tight`, `hall`, `street`, `side`, `open`, `void`, `mixed`; the anchor kinds each builds are `tight`: door, ledge, floor; `hall`: door, balcony, floor; `street`: gap, top, floor; `side`: balcony, floor; `open`: cover, top, floor, formation; `void`: bridge, floor, formation. `bars.csv` `anchor_kind` is read by its first words: `doorway`/`door`, `balcony`, `ledge`/`wall top`, `cover`, `pylon`/`top of structure`/`standing tower`, `gap`, `bridge`, `formation`; anything else is floor. `kind`: `enemy`, `obstacle`, `setpiece`. `arrival`: `run`, `pop`, `drop`, `guard`, `rider`. `seq` is the paper behaviour, not a stock sequence name (those are chosen when the chart is written in step 7): `def`, `rfs`, `nofire`, `bs`, `drop`, `shield`, `rideBeat`, `rideLate` (`gunkata/design/format.py`). `tests/fixtures/design_ringfall/bars.csv` shows every column filled; the columns `design new` leaves out are derived by `design check`.
- Hold to the project's rules above. Put body moves and obstacles on whole beats, on the kick or snare; rest when the music is calm, not before; thin the bar before a jump of 6 dB or more.

Check it, and see the body on paper:

```sh
python3 -m gunkata design check KEY --write          # "Problems (0)" or the rows to fix; writes CHECKS.md and reload_seams.csv
python3 -m gunkata design form KEY                   # the plan's identity numbers beside your targets
python3 -m gunkata.body.skeleton gunkata/levels/KEY/design --strip local-scenes/KEY.paper-body.txt
python3 -m gunkata design page KEY                   # writes gunkata/levels/KEY/design/PAGE.md
```

- `design check` prints Problems (firm rules on paper: zero tolerance; the exit status is 1 while any remain), Notes (magazine, figures used in `bars.csv` but missing from the palette, allowed exceptions), and the plan's identity numbers. Read every note. Each problem starts with a code (E1 fires too soon after appearing, E3 a firing enemy stops too close or a punch target that fires, E4 two targets due together not separable on screen, E5 unanchored, E6 too far off the view, E7 a motif with no answer or something else on it, E8 a section that opens with nobody on screen, E9 an obstacle on a punch's path, E10 and E11 a brute not alone, E12 punches too close for one hand); `gunkata/design/paper.py` has each test. Some identity numbers will sit outside the built-in range because of the project's rules (every motif punched by a shield guard raises the share in reach): bounded numbers give way to the design; say so on the page.
- The skeleton plays the plan with one torso and one gun hand ([docs/body.md](docs/body.md)) and names where the body is asked for more than it can give. It writes the strip and prints nothing; it does not read `loudness.csv` (its loudness column shows `?`), and the body tools count bars from 0 where the design counts from 1.
- Read PAGE.md before you send it: it is written from `identity.md` and the places' notes; unchanged identity placeholders are left out.
- **Then the spoken cue track**: the whole song with a spoken word on every cue (`python3 tools/cue_track.py`: [docs/hearing.md](docs/hearing.md), section 9). Send it with the page; their ear corrects the mapping on paper, where it costs a line.
- **Send PAGE.md to the person and build nothing until it comes back.** It says what the level is about, what they will be doing, the journey, how it feels on the body, and what changed. Write their corrections into the design, rerun `design check`, and send the page again if a place or a figure changed.
- Write the identity into `tests/test_level_KEY.py`: its strike range, where its blocks are, its footwork floor, its set-piece timing.

### 5. Critique the design

You do not see the faults of your own design ([docs/lessons/mistakes.md](docs/lessons/mistakes.md), items 9 and 11). Give a reviewer that has not seen your work (a fresh agent, or another model) a folder holding only copies of `PAGE.md`, `bars.csv`, `CHECKS.md`, the skeleton strip, the body score, a change table and `docs/lessons/`: never the repository, `local-data/`, audio, or anything personal. Do not give it your conclusions.

**One rule book, adversarial.** Use two or more reviewers when you can (other models are best), and give every one of them the same rule book: [body_score.md](docs/lessons/body_score.md), the project's rules above, [staging.md](docs/lessons/staging.md) and [verdicts.md](docs/lessons/verdicts.md). The change table lists every move added or changed since the last version with the stress it answers (tap or measured onset) and the lifted idea it stages, described generically (no built-in level's name or data). Ask each reviewer to attack: where the work breaks a rule, where a move answers no stress, where a lift was invented by feel. Reviewers without the rule book give general game-design advice; reviewers with it disagree about the rules' application, which is the useful kind of disagreement ([docs/lessons/mistakes.md](docs/lessons/mistakes.md), item 40). Ask also:

- Can one hand do this, bar by bar?
- Where does it read as random, or as one figure in one geometry for too long?
- Where is the body's effort lost, and is the top of the level really the top?
- Which confirmed hit has no answer, and which figure is invented once?
- Does each place resemble a kind of place the game builds?

Two independent readers that agree are a finding. Adopt or reject every point in writing, with a reason, in `gunkata/levels/KEY/design/CHANGES.md` (a ruling per point: what was said, adopted or rejected, why, and what changed); rerun `design check`; send the person the new page if a place or a figure changed. [examples/ringfall/04_critique.md](examples/ringfall/04_critique.md) shows a critique and what was adopted.

### 6. Build the places first, empty

In a built place the anchor is made to the enemy; footholds fitted under a finished chart made enemies stand in mid-floor ([docs/lessons/built_in_levels.md](docs/lessons/built_in_levels.md), [examples/ringfall/06_places.md](examples/ringfall/06_places.md)). So the places are built and checked before anyone stands in them, when changing a wall costs nothing.

`gunkata/places/` is a Python library you call from `gunkata/levels/KEY.py`. Its parts:

- `gunkata.design.load.load_design(gunkata.design.load.find_design('KEY'))` reads the design; `gunkata.places.from_design(design)` turns its enemy rows into named anchors.
- `gunkata.places.Geo(speed=3.0)` holds solids, carves (a box minus a box: a door is a real opening), free shapes and the openings it measured; it has builders for bays, doors, runways, piers, columns, tops and cover.
- `gunkata.places.build_places(geo, places, anchors)` builds each place by its kind (`tight`, `hall`, `street`, `side`, `open`, `void`; `mixed` names a builder in its options) round the anchors that kind allows, and reports each anchor it could not build and why. Each place is a dict with `key`, `kind`, `z0`, `z1` (metres along the lane: the player moves 3 m a second), and optionally `lane_half` and `options`.
- `geo.models(world, materials)` turns the geometry into static models of the level's world.
- `gunkata.places.check_places(geo, anchors)` and `gunkata.places.summary(records)` check every anchor on paper: it stands on something, its opening is as wide as declared, its runway is clear, and it is seen from where the player is on its beat.

A first look from the design alone, before any level code:

```sh
python3 -m gunkata places check KEY
python3 -m gunkata places build KEY "local-scenes/KEY places.zip" --audio local-scenes/song.wav --overwrite
```

The shared pipeline omits chart events and its chart-driven dressing. Dressing built from the chart inside a level's own builder is omitted only when it checks `gunkata.places.places_only()`; Ringfall also keeps its own switch.

It prints each anchor a place could not build and why (`wrong anchor kind for this place`: see the table of anchor kinds in step 4; `outside the place`: an enemy stands beyond its place's last bar), then how many anchors fail each test (`stands`, `opening`, `runway_clear`, `seen_from_12m`); a `mixed` place needs `options={'builder': ...}`. It is a first look, not a pass mark: the worked example itself gets refusals and failures here, because Ringfall was built with its own builders, not these. The generic place builders are tested on synthetic places only. Ringfall, the one level built this way, uses `Geo` with its own builders (`gunkata/levels/halo_ringfall.py`, whose places-only build is switched by an environment variable it reads). Give your level the helper check for its own chart-driven dressing, then:

1. Build the empty places: `python3 -m gunkata places build KEY "local-scenes/KEY places.zip" --audio local-scenes/song.wav --overwrite`.
2. Run the places check; every anchor must stand, open and be seen. Fix the place, never by moving the enemy off its figure.
3. Look at every place from the player's eye: `python3 tools/preview_scene.py "local-scenes/KEY places.zip" local-scenes/KEY-places.png --times 10 30 50`, with a time in each place and one a second before each set piece. Does each place read as its kind, with its doors and ledges where the figures need them?
4. Dress the places: scenery that repeats every six to eight metres within nine metres of the lane, shells for the game's obstacles in the place's own material, the sky ([docs/worlds.md](docs/worlds.md)). Run the places check again: dressing must not close an anchor.

The gates' place measures need enemies, so they judge places only in step 8; this step's check is the one for empty places.

### 7. Enemies on their anchors, set pieces, lighting

Use `python3 -m gunkata design chart KEY` to convert the paper to chart events, optionally saving source or JSON. Set pieces remain the level’s responsibility; hand edits after the paper are the designer’s.

- **The chart comes from `bars.csv`.** Write it in `gunkata/levels/KEY.py` with `Chart` (phrase notation and the stock sequences: [docs/charting.md](docs/charting.md), "Stock sequences"), every enemy on its named anchor. There is no general converter from `bars.csv` to a chart yet; `chart()` in `gunkata/levels/halo_ringfall_dress.py` is the worked example (it reads the level's anchors file). Where an anchor fails in the real world, move the enemy to the nearest placement that keeps the figure (same side, same beat) and write why beside it. Do not invent a figure to fit.
- **Enemy set**: `Normal`, `Robots` and `Fantasy` are known to load; the kit adds `Marines` and `Programs` (`modkit_enemy_set`); the others are untested ([docs/worlds.md, "Enemy sets"](docs/worlds.md#enemy-sets)). The level's `LEVEL` at the foot of `gunkata/levels/KEY.py` holds its title, enemy set, downbeat, shell style, lighting family and road.
- **Enemies of the level's own**, when the theme asks for them (they need `local-data/skeletons.json`, read from the Quest game file only): `python3 -m gunkata pack new KEY --id yourname.packname --set SetName`, model the tiers, then `python3 -m gunkata pack build KEY --preview local-scenes/KEY-enemies.png --headset` and send the sheet to the person. In the headset an enemy's colour shows only as a tint under the game's shimmer: one-hit, two-hit and four-hit enemies differ first in size and silhouette, one dominant colour each with a contrasting glow, sculpted faces with glowing eyes ([docs/packs.md, "Rules that keep enemies readable"](docs/packs.md#rules-that-keep-enemies-readable)).
- **Lighting**: one hue per place, the enemy colour well away from it; put the colours in `FAMILY` and nowhere else. Pale colours read as white in the headset: keep main and fog at about 0.8 brightness or less ([docs/worlds.md, "Colours that read in the headset"](docs/worlds.md#colours-that-read-in-the-headset)). See-through things are a pane from the level's pack ([docs/worlds.md, "See-through materials"](docs/worlds.md#see-through-materials)).
- **Set pieces**: tweens fired by chart events; stage what must be read within about fourteen metres; a sky object rides with the player within the 47 m draw depth, above the tallest scenery ([docs/worlds.md, "Sky objects"](docs/worlds.md#sky-objects)). Rest every prop in the state that is true if its event never comes. A prop the player must dodge hides one of the game's obstacles ([docs/worlds.md, "Building a prop round an obstacle"](docs/worlds.md#building-a-prop-round-an-obstacle)). Look at each model: `python3 tools/model_view.py BUILDER out.png --module gunkata.levels.KEY --views 0 315 270`.
- **End on purpose**: set `ends` on the `Level` a few seconds after the last event ([docs/worlds.md, "Ending the level"](docs/worlds.md#ending-the-level)).

Build a working ZIP and read the build's report:

```sh
python3 -m gunkata cinematic "local-scenes/Song - World.zip" --track KEY --audio local-scenes/song.wav \
  --accents local-scenes/song.accents.json --overwrite
```

The report prints one line per section, the accents (strikes on a drum hit, shots on a drum or note, then each that lands on nothing), the workout (squats and leans a minute, `?` lines for a side over 60 %, the `texture:` line) and the footholds line. A line starting `!` stops the build with `Chart problems`: fix the chart at that time. `Enemies floating in mid-air` means an anchor is missing.

### 8. Gates and desk review

```sh
python3 -m gunkata gates "local-scenes/Song - World.zip" --design KEY        # half a minute to two minutes; --skip-sight while iterating
```

It prints FIRM, BOUNDED and DESCRIPTIVE gates, each with its value, its bound and every offender with its time ([docs/gates.md](docs/gates.md)); the first line says which bounds it used. `--design` reads the motif table and the places in `places.csv`, and hands the eyes the design's song grid (tempo, offset, drift); `--song-map MAP.json` does the same from a `hear map --json`. With neither, the command warns: a ZIP built with a song grid is read on beats counted from zero and its pop-ins are timed wrong. The exit status is 1 while a FIRM gate fails. FIRM failures are fixed. A BOUNDED failure is fixed, or kept with its design reason in `checks_allow` of the level's `Level`. Never report a gate as passed from its exit status alone: read it.

- **Report both sight checks**, every time: S1, the geometric sightline check (`tools/check_sightlines.py "local-scenes/Song - World.zip" --lean 0.4`: every `MUST FIX` line), and S2, the eyes (an honest player's continuous sight before each action: UNSEEN, LATE, TINY). The gate names S2 offenders by enemy id; run `gunkata.body.eyes` (below) with `--md` to see each one with its time. A level once passed one and failed the other with 31 enemies, and only the first was reported ([docs/lessons/mistakes.md](docs/lessons/mistakes.md), item 7). Report the **body share** with them: S3 (`MUST FIX` `body`: under half of an enemy visible when due) and D3 (`WARN` `body`: under 70 % when due, or under half at appearance). A raised man standing back from his ledge's lip shows only his head, which S1 and S2 count as seen; that was found only in the headset (item 18).
- **The body beside the reference levels** ([docs/body.md](docs/body.md)):

  ```sh
  python3 -m gunkata.body.skeleton "local-scenes/Song - World.zip" --strip local-scenes/KEY.body.txt
  python3 -m gunkata.body.eyes "local-scenes/Song - World.zip" --honest-shots local-scenes/KEY.honest.json --md local-scenes/KEY.eyes.md
  python3 -c "from gunkata.body import pack; pack.save(pack.from_zip('local-scenes/Song - World.zip'), 'local-scenes/KEY.pack.json')"
  python3 -m gunkata.body.score local-scenes/KEY.pack.json
  python3 tools/one_hand.py "local-scenes/Song - World.zip"
  ```

  Pass `--song-map local-scenes/song.map.json` to score a ZIP against the song map; without it each window is `0.0 dB mid`. The score prints exertion per eight-bar window beside the reference levels' windows, the hard faults, and effort a minute (shots, aim degrees, head travel, leans, squats, punches). Compare it with the paper design's numbers: fixes that remove faults tend to remove effort too ([docs/lessons/mistakes.md](docs/lessons/mistakes.md), item 8). It does not rank fun; never present it as proof that a level is good. The shooting and turning timings are measured from play (a multi-hit enemy is a burst about 0.18 s between pulls; aim is a turn of the torso), and with them built-in levels players handle comfortably show many "short moments": read the one-hand check against the built-in range it prints (a moment short by more than about 0.45 s, or a rate above the built-in 90th percentile), not as an absolute.
- **The other desk checks**, after any change to the chart or the scenery beside the lane:

| Check | Command | Meaning |
|---|---|---|
| Paths | `python3 tools/check_paths.py "local-scenes/Name.zip"` (about 20 s; `--frames out.png` draws the three worst) | `MUST FIX` `runs through`: an enemy's body passes through solid scenery in view; `never reaches`: a flying bomb whose flight misses the player (write bombs in the lane). `WARN`: `grazes`, `foliage`, `feet`, `after its beat`. Exit status 1 while a `MUST FIX` remains. |
| World | `python3 tools/check_world.py "local-scenes/Name.zip"` (about 30 s) | `MUST FIX` `depth` (a part riding with the player past the 47 m draw depth) and `bare` (mod-kit builds: under 85 % of an obstacle's near face covered at contact). `WARN` `rides`, `ending`, `late`; notes on detached parts and oversize scenery. A finding made on purpose goes in `checks_allow` with a reason ([docs/worlds.md, "Checking the world"](docs/worlds.md#checking-the-world)). |
| Replay | `python3 tools/check_world.py "local-scenes/Name.zip" --only replay restart` | Desk models of what a second run might inherit; prompts, not faults ([docs/worlds.md, "Set pieces must survive a restart"](docs/worlds.md#set-pieces-must-survive-a-restart)). |
| Staging, flow, feel, figures | `python3 tools/check_staging.py`, `tools/flow_metrics.py` on the ZIP; `tools/feel_check.py --track KEY --accents local-scenes/song.accents.json`; `tools/chart_patterns.py --track KEY --reference` | Descriptive numbers beside the built-in spread. Outside the range is unusual, not wrong; read the passage. |
| Lane, doors, line of fire, dodges, multi-hit, colour | `python3 tools/check_lane.py ZIP`; `tools/check_doors.py ZIP`; `tools/check_line_of_fire.py ZIP`; `tools/check_duck_window.py --zip ZIP`; `tools/check_multihit_view.py --zip ZIP`; `tools/frame_colour_audit.py ZIP` | The player through scenery; bodies through doors not yet open; a man the gun cannot reach because the level's collider floor runs under him (cut it out over a pit: [docs/lessons/mistakes.md](docs/lessons/mistakes.md), item 33); anyone due during a dodge but the punch after it; multi-hit men to be shot with too little time in view; gold, flat and white frames. Each was found by the person after the gates passed ([docs/gates.md](docs/gates.md#desk-tools-beside-the-gates)). |
| Punch ends, runners, posts, warning, fire through, dead air | `python3 tools/check_punch_end.py ZIP`; `tools/check_runner_blocks.py ZIP`; `tools/check_pillar_gap.py ZIP`; `tools/check_obstacle_warning.py ZIP`; `tools/check_fire_through_obstacles.py ZIP`; `tools/check_eager.py ZIP --design KEY` | A punch target that crosses the lane or ends out of reach; a shot target behind or run through by another enemy; opposite posts too close for a body to cross; an obstacle seen for under a second before contact, or one that drops from overhead; a shot line through an obstacle's collider that is in place before its prop arrives; a stretch of 1.9 s or more with nothing to do in mid or loud music for a player who takes everything as soon as he can. Written after the body-score rounds' headset runs ([docs/lessons/verdicts.md](docs/lessons/verdicts.md), rules 38 to 47). All at zero means fair, not intense: read the peaks yourself. |
| Enemy pack | `python3 -m gunkata pack validate KEY` and `python3 -m gunkata pack preview KEY local-scenes/KEY-headset.png --headset` | Only for a level with its own enemies: no `?` line (two tiers that look alike); the tiers tell apart in the far row. |
| Tests | `python3 -m unittest discover -s tests` | Must pass, including `tests/test_level_KEY.py` with the level's identity. |

- **The whole level, looked at by you**:

  ```sh
  python3 tools/review_level.py "local-scenes/Song - World.zip" -o local-scenes/review/KEY \
    --honest-shots local-scenes/KEY.honest.json
  ```

  It writes contact sheets of the whole route, a desk video for a phone, and the one-hand report (one to a few minutes; `--no-video` for the sheets alone). Add `--as-headset` to draw what the player sees (no red collider boxes on hidden obstacles). Then make a frame strip of the whole level, one frame a second with the enemies on screen counted: `python3 tools/frame_strip.py VIDEO ZIP --honest local-scenes/KEY.honest.json --start 0 --stop 240 --out local-scenes/review/KEY/strip.png`. **Look at all of it yourself** before anything goes to the person: an empty loud stretch, one figure repeated, a blank wall or a pale surface show at a glance; a clean gate table is not a look ([docs/lessons/mistakes.md](docs/lessons/mistakes.md), item 26). Sheets are small: open single frames at full size where enemies or kill marks are hard to make out. Enemies are drawn until an honest player takes them, with a kill mark at that moment (a preview that removed enemies at their cue once made a level look clean while an honest player missed them: [docs/lessons/mistakes.md](docs/lessons/mistakes.md), item 10). Look at every sheet yourself: red showing outside a shell, an enemy you cannot find, a set piece lost in fog, a moving prop parked in the lane before its cue. For a closer look at a moment: `python3 tools/preview_scene.py "local-scenes/Name.zip" out.png --review --times 54 55 56 57`.
- **Then the adversarial review** by reviewers who did not build it (step 5's rules: copies only, no conclusions, the same rule book for every one of them, and the change table) gets the sheets, the frame strip, the gate and desk-check output, the body numbers, the one-hand Aim path section and the page, and marks every passage beside its paper intent and its body score. Ask them also where the loudest passages are less intense than the music, and where the player is left waiting. Adopt or reject each point in writing, in a rulings file. Fix by changing the design (page, places or bars), not by nudging rows ([docs/lessons/mistakes.md](docs/lessons/mistakes.md), item 6), and rerun this step. Fix by moving a man, never by deleting him: the enemies in a bar never fall to satisfy a check (item 29). A bounded failure is answered one by one; the worker whose work failed never loosens the test (item 27).

### 9. The ear check of the chart, and the desk video

```sh
python3 tools/cue_listen.py --track KEY --audio local-scenes/song.wav -o local-scenes/KEY.cues.m4a
```

Send the person the song with a sound on every cue, and the desk video from step 8 (under about 30 MB for a phone) with a spoken word on every cue mixed in: `python3 tools/cue_track.py --zip "local-scenes/Song - World.zip" --video local-scenes/review/KEY/VIDEO.mp4 -o local-scenes/KEY.spoken.mp4` (the words folder from `--words` or `$GUNKATA_WORDS`: [docs/hearing.md](docs/hearing.md), section 9). Ask what in the music has no answer, whether each confirmed sound gets its answer, and whether by the third repeat of a figure they can tell what comes next. Both contain the song: they stay in `local-scenes/`. Change the design for what they say, and repeat steps 7 and 8 before going on.

### 10. Build the ZIPs to send

```sh
python3 -m gunkata cinematic "local-scenes/Song - World.zip" --track KEY --audio local-scenes/song.wav --accents local-scenes/song.accents.json
python3 -m gunkata cinematic "local-scenes/Song - World (stock).zip" --track KEY --audio local-scenes/song.wav --accents local-scenes/song.accents.json --stock
```

- **The first is the Gunkata build, and it is the default.** It needs a game patched with the mod kit ([modkit/README.md](modkit/README.md), or the desktop app's setup step): invisible obstacles inside exact-size shells, painted materials, and the kit's enemy sets. Its title and file name carry no suffix. It is the only kind the public index and the app's Submit page take. Say plainly that it needs the person's installed game modified, and how that is undone ("Restore original game").
- **`--stock` builds the stock-game version** for the unmodified game: the game's own enemies and obstacles, and ` (stock)` after the title; name the file the same way. Build it when the person does not want their game patched, or wants both. It can be played (the app's My levels installs it too, with no setup) and passed around by hand, but the app's library and the index do not carry it. (`--modkit` is still accepted and does nothing: it is the default.)
- **A level with its own enemies leaves its pack beside the ZIP**: `Song - World.zip` and `Song - World.packs/<id>/`. Keep them together and name both in the hand-off. The build stops if the pack is missing or invalid (`Enemy packs: …`): run `python3 -m gunkata pack build KEY` and build again. Such a level plays only on a game file that contains the pack: the desktop app adds it when it installs the level, from My levels or the library (a rebuild of the game file, a minute or so and then the copy), and modkit/README.md has the command for doing it by hand. Never do that to a headset unasked.
- **On Steam the Gunkata build needs the Steam game set up with the kit**, on the PC that runs it, with Pistol Whip closed, and only when the person asks: the Windows app's **Set up Gunkata** (one button: [docs/steam.md](docs/steam.md)), or by hand `.venv\Scripts\python modkit\gunkata_modkit.py --platform steam-windows-1.6.0.3 patch "GAME_FOLDER" --work WORK_FOLDER` (the work folder not inside the game folder). Either saves the three originals in `Pistol Whip.gunkata-backup` beside the game folder before it changes anything, and refuses a folder that is not Steam 1.6.0.3 or a Gunkata build of it. A level with its own enemies needs its pack in that patch: `--packs builtin "local-scenes/Song - World.packs/<id>"`. A patch builds the whole set, so also name every pack the levels already installed need (`status "GAME_FOLDER"` lists the current build's packs). Undo: the app's Settings, **Restore original game**; `restore "GAME_FOLDER"` with the same `--platform`; or Steam's "Verify integrity of game files". A `--stock` build needs no setup; the docs record no run of a `--stock` build on Steam yet.
- A level counts as a Gunkata level only if it uses something the kit adds: a shell style (hidden obstacles), a kit enemy set or one from a pack, or painted or flat materials ([docs/worlds.md](docs/worlds.md)). A freshly scaffolded level uses none yet, so both builds of it are stock-game levels until its world does.
- The command refuses to overwrite a file; add `--overwrite` to rebuild. The game lists levels by title, so while a level is being playtested give each build you send its own working title and file name with `--title "Song - World (take 2)"`. The registered title carries no number: when the level is finished, its version is the `version` field of its `LEVEL` (`1.0.0` for a first release; raise it for a revision), and `pack --level-version` puts it in the share manifest.
- **An untested enemy set needs a fallback.** If the level names a set other than `Normal`, `Robots` or `Fantasy`, also build it with `--classic-targets --title "Song - World (Normal enemies)"`. That flag writes the enemy set `Normal` and changes nothing else. Send both. If the first does not load and the second does, the set was the cause ([docs/worlds.md, "Enemy sets"](docs/worlds.md#enemy-sets)).
- Finished ZIPs stay in `local-scenes/`, which git ignores: they contain the song. Give the person the full path of each ZIP in the hand-off. Do not copy them into a tracked folder.
- `--difficulty Normal` or `Easy` builds the thinned chart as a separate level.
- **If the build fails while encoding the audio**: an ffmpeg without libvorbis (Homebrew's, for one) falls back to its own experimental Vorbis encoder, which failed on some `.ogg` recordings that also had to be resampled. Build from a 48 kHz WAV of the same recording (step 2 already makes one).
- Run step 8's gates and checks on each ZIP you intend to send.
- If you changed shared code (anything outside your level's own modules), `python3 tools/build_hashes.py` must report the registered levels unchanged.

### 11. One headset run

Only a level that has passed steps 8 and 9 goes to the headset, and the person is asked once. Say exactly what you checked at the desk and what nobody has checked yet.

**First route: the app's My levels** (app 0.4.3 or newer; Quest, or Steam in the Windows app). Hand the level to the app, then the person installs it:

```sh
python3 tools/add_to_app.py "local-scenes/Song - World.zip"
```

- It copies the ZIP, and its enemy packs from `Song - World.packs/` when it brings its own, into the app's inbox in the app's data folder; the original is not changed. It works with the app closed; the app picks the level up when it starts or when its window comes back to the front. Exit status 0 copied, 1 a file refused (the message says why), 2 the app's data folder does not exist: the person opens the Gunkata app once, then you run it again. It still copies, but warns, when the app on this computer has not shown My levels yet (older than 0.4.3: the person updates it) and when it is run by the Microsoft Store Python on Windows (which may hide the copy from the app: use Python from python.org, `py tools\add_to_app.py …`); pass any warning on to the person. The person can do the same without a terminal: **Add a level I built** on the My levels page, choosing the ZIP.
- Then the person opens Gunkata, goes to **My levels** and presses **Install**, with the Quest plugged in, or, in the Windows app, with the Steam game on that PC. Install takes the same checks as a library level: the game and its ownership check, Gunkata set up for a Gunkata build (a `--stock` build needs none), and the one question when the level brings its own enemies. The level holds the song: My levels never uploads it, submits it or sends it to anyone; it goes only to the person's own headset or game.
- A new build under the same title (compared ignoring case) replaces the copy in My levels, which keeps the one before it (**Restore previous build** swaps back); **Reinstall** puts it on the device. Give each playtest take its own title (step 10) when the person wants to keep the old one.
- What is recorded: My levels has been tested with the app's stand-ins only (a fake adb, a made-up Steam library). Nobody has yet installed a level through My levels on a real Quest or a real Steam game: say so, and treat the first run as the first. With an app older than 0.4.3, or when it fails, use the manual routes below.

**Quest, by hand (the fallback).** Only when a headset is connected (`adb devices -l` lists it as "device"). Without one, hand over the ZIP paths and these commands.

```sh
adb shell am force-stop com.cloudheadgames.pistolwhip
adb shell mkdir -p /sdcard/Android/data/com.cloudheadgames.pistolwhip/files/CustomLevels/zip
adb push "local-scenes/Song - World.zip" /sdcard/Android/data/com.cloudheadgames.pistolwhip/files/CustomLevels/zip/
adb shell ls -l /sdcard/Android/data/com.cloudheadgames.pistolwhip/files/CustomLevels/zip/
```

The game imports the ZIP on its next launch; the level appears under **Remixes > Local**. If it is not listed, the game rejected `level.pw` ([docs/format.md](docs/format.md), "The level list"). The desktop app in `app/` does the same for people who do not use a terminal (My levels, above), and installs levels shared without audio ([docs/quest.md](docs/quest.md) has the manual routes). A Gunkata build plays only on a patched game. Applying the mod kit to the headset is a separate, explicit step: do it only when asked, with the app's setup step ("Patch my game") or the commands in modkit/README.md, and keep the original file. By hand, never replace the game file while the game runs: copy it to a temporary name, compare its checksum on the headset, then rename it ([modkit/README.md](modkit/README.md#using-it-from-the-command-line)), and say that the build has not been booted until the person has started the game on it.

**Steam (PC VR), by hand (the fallback).** The same ZIP; nothing is pushed. Close Pistol Whip, copy the ZIP into the game's levels folder on the PC that runs the game, then start the game from Steam. Built on another computer, hand the ZIP over to be copied there.

```powershell
New-Item -ItemType Directory -Force "$env:PUBLIC\PistolWhip\Sideloads\zip"
Copy-Item "local-scenes\Song - World.zip" "$env:PUBLIC\PistolWhip\Sideloads\zip\"
```

- The folder is `%PUBLIC%\PistolWhip\Sideloads\zip\` (type it into Explorer's address bar). The game imports each ZIP into `…\Sideloads\mix\<name>\` at its next start and removes the ZIP; the level appears under **Remixes > Local**.
- **The mod.io screen.** The first time REMIXES is opened on Steam, the game asks the player to agree to mod.io (the game's mod service) and Cloudhead Games' terms. No local level is listed until they press I AGREE. That choice is between the player and the game: tell them the screen will come, do not choose for them ([docs/steam.md, "The mod.io screen"](docs/steam.md#the-modio-screen)).
- This is the folder and the import the Windows app uses for library levels (it writes its ZIPs there under its own names), so a ZIP copied there by hand is imported the same way. What is recorded: on a Windows virtual machine with the real Steam game, a custom level was listed and run from that folder, and a player installed library levels with the app and played them. Nobody has yet reported playing a level built with this guide and copied in by hand: say so, and treat the first run as the first.
- **The Windows app is the no-command-line route** for everything but the build: it finds the game in Steam, sets Gunkata up and restores the original with one button each, installs library levels, and from 0.4.3 installs a built ZIP through My levels (the first route above). The copy into the folder above is the fallback.
- **While the game is set up with Gunkata, play local custom levels only**: the game's own scenes post scores to its online leaderboards. Restore the original files before playing those ([docs/steam.md, "While Gunkata is set up"](docs/steam.md#while-gunkata-is-set-up)).
- If the level is not listed, the game rejected it ([docs/format.md](docs/format.md), "The level list"); the game's log is `%USERPROFILE%\AppData\LocalLow\Cloudhead Games, Ltd_\Pistol Whip\Player.log`.

**Ask for feedback you can act on, with times.** Specific questions:

- Did the level appear in the list and play to the end? Was the music in time with the first enemies?
- Which moments felt great, and where (a time or "the part after the first drop")? Which felt flat, crowded, random or unfair?
- Did every sound you confirmed get its answer? Anything in the music that had none?
- Was any enemy or obstacle hard to see, or did anything hit you that you could not see coming? Did anyone fire at you from where you could not see them?
- Did the close enemies come at you and end within reach, or stop just out of reach?
- Did each place read as what it is meant to be, and did enemies seem to come from somewhere? Was any set piece lost in the fog or hidden behind something?
- Colours in the headset: can you always see the enemies against the scene? Did each place read as its colour, or did anything look washed out or white?
- For a level with its own enemies: could you tell the one-hit, two-hit and four-hit enemies apart at a glance? Did their faces and eyes read?
- Anything see-through (glass, an energy wall, a hologram): did it look like what it is meant to be?
- Did this level feel different from the others you have played? What was it about, in your words?
- How hard did it feel on the body: enough squats and leans, one arm doing all the work, enough rest? Could one hand do everything?
- Any enemy whose sequence is still unconfirmed ([docs/charting.md, "Stock sequences"](docs/charting.md#stock-sequences)): did it move and fire as expected?
- Is it fun? What would you want more of?

On Steam, ask these as well:

- Which headset, and which PC VR runtime (SteamVR, Meta's PC app over Link, another)?
- Did the mod.io screen come up, and was the level listed under Remixes > Local after it?
- Anything see-through: nobody has yet reported how see-through materials look in a PC headset. Was the glass visible and see-through, tinted, with what is behind it showing? Did glows draw as light added to the scene, not as black or white boxes? If they look wrong, the app's Settings > "Draw see-through materials solid" (or `--opaque-see-through` on `patch`) builds them as opaque stand-ins ([docs/steam.md, "What looks different on Steam"](docs/steam.md#what-looks-different-on-steam)).
- If anything went wrong, the game's `Player.log`.

### 12. Turn the verdict into changes, and into the lessons

- **Ship what clearly beats the release.** Once a level loads, plays through in the headset and is clearly better than the version that is out (or, for a new level, than nothing), list what is left as known issues for the next revision rather than another round ([docs/lessons/mistakes.md](docs/lessons/mistakes.md), item 31). A desk-video approval is not a headset verdict.
- Turn each answer into a change of the design: the page, a place or a figure. A complaint about one bar is usually a fault of the figure or the place: redesign it, do not nudge the row ([docs/lessons/mistakes.md](docs/lessons/mistakes.md), item 6).
- Rerun the design check, the critique if a figure or a place changed, and steps 6 to 9; rebuild under the next working title; then ask again, once.
- When a lesson would have saved a round, add it to [docs/lessons/mistakes.md](docs/lessons/mistakes.md) (what happened, what it cost, how it was caught, the rule now), or to [verdicts.md](docs/lessons/verdicts.md) when it is a rule for a good level. Keep the publishing line: no names, no dates beyond "a playtest", no audio.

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
- `install` (and the desktop app) put the definitions back from the installing player's own game, so `install` needs step 1's sequence cache (from any of its routes) on that computer.

**Submitting to the public index.** Levels are not added by pull request. The person submits, and the maintainer plays each submission on a headset before it is listed.

1. The level has been played to the end in a headset by the person (step 11). Do not suggest submitting a level that has only desktop checks.
2. Either the person opens the desktop app's **Submit a level** page and chooses the built ZIP (the app packs, checks and makes the file, with the level's packs from `Name.packs/` beside the ZIP; it refuses a stock-game build), or you pack and validate as above and zip the folder: `cd out && zip -r <slug>.gunkata-submission.zip <slug>`.
3. The person opens the "Level submission" form on the index repository (the app's **Open submission page** fills it in), attaches the file (the app writes it to their Downloads folder) and submits it under their own GitHub account. You do not open issues for them.
4. A level's own enemies need no pull request: they are in the submission as a pack (docs/packs.md), and the maintainer sees them listed with their preview before playing. A pull request on the Gunkata repository is the route only for what a pack cannot express: a new base mechanism, player guns, sounds. Open one when the person asks; it holds the changes under `modkit/` only, never the level, the song or anything of the game's. Its link goes in the form's "Kit pull request link" field, which the app shows only for such a level, and the level is added to the library after that kit change is released.
5. Submissions are reviewed by hand: each one is played before it is accepted. This can take up to five days. You will get a reply on your submission either way.

[docs/sharing.md](docs/sharing.md) has the format, the rules for hosted audio, the public level index and the maintainer's side.

## The superseded workflow

Kept as history, not as a method. The old steps were: listen with `tools/listen.py`; scaffold with `new-level`; draft a chart with `gunkata/autochart.py` (`draft_chart`, [docs/autochart.md](docs/autochart.md)); choose an identity and rewrite the draft passage by passage with [docs/patterns.md](docs/patterns.md), [docs/charting.md](docs/charting.md) and `tools/pattern_advisor.py`; build a world round the finished chart, with footholds and carving fitted under enemies already placed ([docs/layout.md, "Footholds and carving"](docs/layout.md#footholds-and-carving-the-builder-does-it)); run the desk checks; then a headset round for each change. Its faults and what each cost are in [docs/lessons/mistakes.md](docs/lessons/mistakes.md).

What survives from it, inside the new steps: `Chart` and its phrase notation, the stock sequence list and "Things that cost a playtest to learn" in charting.md; the build report, accents and workout; the desk checks of step 8; `new-level` as the level's scaffold. Several of its written rules were wrong when measured against the built-in levels ("never punch, then dodge", "three is a wall", "leave the bar before a big jump empty", "nobody in the centre columns before a duck", "the top tier late"): [docs/lessons/rules.md](docs/lessons/rules.md) has each rule's verdict and corrected wording. Where an old document and this guide or the lessons disagree, the guide and the lessons are right.
