# Studying the built-in levels from your own game (`python3 -m gunkata study`)

The lessons in [docs/lessons/](lessons/README.md) and the bounds the checks use ([gates.md](gates.md)) come from a study of
the game's 43 built-in levels. The repository ships the conclusions in prose and the pooled ranges
(`gunkata/data/reference/`), never the game's data. With your own copy of the game you can read the same data onto your
own disk and run the same measurements: the same code, the same game, so the numbers should come out the same.

## The line it holds

- It reads **your own** game file, opened read-only, after checking it is the 1.6.0.2 original (sha256 of its
  `data.unity3d`, as `setup` does). Members are copied to the system temporary folder and deleted afterwards.
- It writes **only** to the study folder: `local-data/study/` (git-ignored) or `$GUNKATA_STUDY_DIR`. It refuses a folder
  inside the repository's tracked tree. Nothing it writes is ever committed, pasted, uploaded or shared.
- It reads serialized data only: UnityPy's typetree reads, Unity's built-in types, byte layouts worked out from the data
  and the public MS-NRBF format. No game code is decompiled.
- Quest 1.6.0.2 only for now. A Steam folder is not read yet (its files and checksums have not been measured).

## Running it

```sh
.venv/bin/python -m gunkata study --game-file "/path/to/main.2105.com.cloudheadgames.pistolwhip.obb"
python3 -m gunkata study songs --game-file "/path/to/...obb"          # optional: the songs' onset and loudness table
```

One command runs every step; the steps that read the game file need UnityPy (the mod kit's `.venv`), the measuring
steps need scipy (`python3`), and the command starts each group with the Python that has its packages. `--only` runs
some steps (`--only charts`), `--scenes A,B` a few levels, `--out DIR` another study folder.

| step | what it reads | what it writes (in the study folder) | time, size (one Mac) |
|---|---|---|---|
| charts | every chart (Hard, Normal, Easy) of every scene, the sequence database, enemy, obstacle and material sets, the level metadata | `charts/<Scene>_<Difficulty>.json`, `charts/levels/`, `charts/sets.json`, `charts/INDEX.json` | 7 s, 26 MB |
| world | each level's baked world (GeoSet), its props and decorator cubes; LevelData (sections, the editor's section list, colour shift points, volumes, world objects, culling); the prefabs LevelData places (meshes, box colliders, animator clips); obstacle sets | `levels/<Scene>/{world.npz, geoset_props.json, cubes.npz, leveldata.json, props.json, setpieces.json, palette.json, markers.json}`, `meshlib/`, `prefabs.json`, `obstacle_sets.json`, `prefab_refs.json` | 75 s, 140 MB |
| geo | the GeoSets again | `layout/geo/<Scene>_Hard.npz` (0.5 m occupancy grids), `layout/tris/<Scene>_Hard.npz` (triangles for the eyes) | 1 min, 15 MB |
| layout | the grids and charts | `layout/out/<Scene>_Hard.json`: every enemy's staging (hidden at spawn, what it stands on, the nearest thing 1 m tall), places per 10 m | 1 min, 9 MB |
| pack | charts and layout (and `music/`, `structure/` when the songs were measured with `--features`) | `pack/<Scene>.json`: one event per enemy and obstacle, the format `gunkata/body` reads | 3 s, 15 MB |
| derive | everything above | `levels/<Scene>/{enemies_place.json, timeline.json}`, `COVERAGE.md` | 6 min |
| songs | the music of each scene (`.wem`), decoded to the temporary folder | `songs/<Scene>.json` (per bar: loudness, a 16-step kick/snare/melody pattern, fills, kick in and out, jumps; the onsets), `songs/INDEX.json`; with `--features` also `features/`, `music/`, `structure/` | minutes; tables only |

All of it: about 10 minutes and 190 MB without the songs.

**The songs.** The game's music is Wwise Vorbis (`.wem`). Decoding it needs `vgmstream-cli`, which is not shipped
(`brew install vgmstream` on macOS; the vgmstream-cli release elsewhere; or `GUNKATA_VGMSTREAM=/path/to/vgmstream-cli`).
Each song is decoded to the temporary folder, measured with the analysis in `tools/official_study/listen_official.py`
on its chart's own tempo sections, and deleted; only the table stays. `--features` also separates stems with demucs
and runs `tools/song_features.py` (in the study venv: `--features-python`), which is what the event pack's music
columns and the study's music findings were measured with. It is slow (demucs, minutes a song on a CPU).

## What reads it

- `gunkata.reference.load()` prefers `local-data/study/reference/NAME.json` to the shipped aggregate when both exist
  with the same schema; every report says which it used.
- `gunkata/gates/fplib.py` builds a built-in level's world for the eyes from `layout/tris/`; `load_chart` reads `pack/`.
- `gunkata/body` scores any event pack: `python3 -m gunkata.body.score local-data/study/pack/Shred.json`, and with
  `--versus` two charts of one recording.
- `python3 -m gunkata study train-salience --game-file ... --torch-python VENV/bin/python` retrains the model behind
  `hear salience` from `pack/` (or, without it, the charts' cue times) and the songs decoded again from your game
  file, kept in memory only. It needs PyTorch, which is not installed with Gunkata; the shipped weights make it
  unnecessary ([hearing.md](hearing.md), section 7c). On one Mac: 43 songs read in about 50 s, eight epochs in about
  two minutes.
- The layout code also measures your own built ZIPs on the same grid (`gunkata/study/layout/grids.OursGrid`), which is
  what the place gates use ([gates.md](gates.md)).

## How it was checked

On the original 1.6.0.2 file, every output of every step was compared with the private study's data that the lessons
and shipped ranges were made from: the charts (206 files), the worlds, props, prefabs and meshes (2,460 files), the
grids and staging (86), the event packs (43; equal but for the label naming the music's source), the derived tables
(86) and the coverage table are byte for byte the same.

The songs step was run on the same file (about 3 minutes for 51 scenes and 43 song tables, four at a time; the temporary
folder empty at the end). vgmstream-cli decodes each `.wem` to the same number of samples, at the same rate and peak, as
the study's decode, which used the same decoder. The study then measured a lossy Ogg re-encode of that audio, and this
step measures the decoded audio itself, so the tables are close, not equal. On the same analysis, over 4,996 bars,
loudness per bar agrees within 0.2 dB, the median kick offset within 0.5 ms, and 12.5 % of bars differ in at least one
of their 16 pattern cells (an onset strength near a threshold). The scene-to-recording map and the grid,
per-sixteenth and structure tables `--features` derives were checked equal to the study's from the same input.
`--features` was not run: demucs on about 37 distinct recordings is minutes a song on a CPU (roughly an hour or two
for all of them, a few GB of temporary stems one song at a time), plus about 25 s a song for the features.

## Not yet

- `study calibrate` (recomputing `gunkata/data/reference/*.json` from your own study) is not written: the shipped
  aggregates are used. The code that made them runs over exactly the data above.
- Steam's install folder is not read. What it would take (a Steam 1.6.0.3 folder holds every piece): the game's data
  is loose serialized files in `Pistol Whip_Data/` (globalgamemanagers, level*, sharedassets*, resources.assets), not
  a `data.unity3d`, so the readers need a source that opens the folder (UnityPy loads one) and checks the kit's
  sha256 list for 1.6.0.3 (`modkit/kit/platforms/steam_windows_1_6_0_3.py`); the GeoSet bundles are in
  `StreamingAssets/aa/StandaloneWindows64/geosets_assets_<scene>_hard.bundle`; the music in
  `StreamingAssets/Audio/GeneratedSoundBanks/Windows/<id>.wem` with its `SoundbanksInfo.xml`. The missing piece is the
  class identities: the chart, world and prefab readers recognise classes by the path ids of their MonoScripts in
  1.6.0.2's globalgamemanagers.assets (charts.py `S_TRACK`, `S_LEVEL`, ... and the action ids), and the kit's Steam
  table carries such ids only for the sequence classes. Resolving them by MonoScript class name instead would serve
  both builds; then every output should be checked equal to the Quest study, as the kit's test does for sequences.
