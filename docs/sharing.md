# Sharing levels without audio

A built level ZIP contains two things that are not ours to hand out: the song, and the definitions of the game's enemy sequences that the level uses (what each enemy does and when; they are read from the player's own game by `gunkata setup`). A level is shared without either. The player supplies their own copy of the song, and the installer checks it is the recording the level was charted to and lines it up. The level names the sequences it uses, and the installer puts the definitions back from the player's own copy of the game.

**The rule: a shared level carries no sequence definition.** Its sequence dictionary lists names and nothing else. `pack` writes it that way, `validate` rejects anything else, and both installers refuse a download that is anything else. "No game data in sequences" below gives the exact definition.

`tools/share_level.py` does all of it. `pack`, `install` and `check` need numpy and ffmpeg; `index` and `validate` need only Python. `pack` and `install` also need the sequence cache that `python3 -m gunkata setup --game-file …` writes (CLAUDE.md, step 1): `--sequences PATH`, else the `GUNKATA_SEQUENCES` environment variable, else `local-data/sequences.json` beside the tool's folder. The tool uses nothing else from this repository, so it can be copied and run alone (one check in `validate` then has to be skipped, as described below).

The desktop app in `app/` does not run this file. It has its own port of `install` and `check` in Rust, with the same fingerprint definition (version 1), and reads the sequences from the player's game file itself (app/README.md, "Enemy sequences"). The manifests and `index.json` this tool writes are what the app reads, so a change to either format has to be made in both places.

```sh
python3 tools/share_level.py pack "local-scenes/Name.zip" site/ --song-title "Song" --artist "Artist"
python3 tools/share_level.py validate site/name
python3 tools/share_level.py index site/
python3 tools/share_level.py check site/name --audio ~/Music/song.mp3
python3 tools/share_level.py install site/name --audio ~/Music/song.mp3 "Name.zip"
```

## What `pack` writes

`pack LEVEL.zip OUTDIR` writes `OUTDIR/<slug>/`:

| File | Contents |
|---|---|
| `level.gunkata.zip` | The level with its audio file removed and its sequence dictionary (`*_sequenceDictionary.pw_seq`) replaced by a stub that lists names only. Every other entry is byte-identical. Entry timestamps are fixed, so the same level always packs to the same bytes. |
| `manifest.json` | Described below. |
| `cover.png` | The level's cover. |
| `preview-1.png` … `preview-3.png` | Frames rendered by `tools/preview_scene.py` at a quarter, half and three quarters of the song. Skipped, with a note, when that script or Pillow is missing or rejects the level. `--no-previews` skips them. |

`pack` refuses a level whose dictionary defines a sequence that is not in the local cache under the same name with the same contents (`custom_sequence`). Such a level uses a sequence of its own or was built against another game version, and the player's cache could not give it back. Levels built by `python3 -m gunkata cinematic` only use stock sequences and always pack.

The slug comes from the level title; `--slug` sets it. `--overwrite` replaces a folder that `pack` wrote earlier and refuses any other folder.

### manifest.json

```json
{
 "format": 2,
 "slug": "genesis-hotel-after-hours",
 "title": "Genesis - Hotel After Hours",
 "description": "…",
 "song": {"title": "Genesis", "artist": "Justice"},
 "mapper": "Gunkata",
 "tool": {"name": "gunkata-share", "version": "2.0.0"},
 "duration_seconds": 235.0093,
 "tempo_bpm": 117.0,
 "difficulties": ["Normal"],
 "audio": {"file": "song.ogg", "sample_rate": 48000, "channels": 2, "fingerprint": {…}},
 "requires": ["obstacleSet:Hidden", "materials:Flat", "materials:Paint"],
 "modkit": {"game_version": "1.6.0.2"},
 "sequences": ["__DefaultEnemySequence", "__DefaultShieldRun", "__RobotLand", "BeatSpawn_Stationary"],
 "counts": {"prop_models": 101, "model_triangles": 20688, "placed_triangles": 118538,
            "ground_triangles": 392, "enemies": {"Normal": 219}, "obstacles": {"Normal": 29}},
 "files": {"level": "level.gunkata.zip", "level_sha256": "…", "level_bytes": 218605,
           "cover": "cover.png", "previews": ["preview-1.png", "preview-2.png", "preview-3.png"]}
}
```

- `song.title` defaults to the part of the level title before ` - `; pass `--song-title` when that is wrong. `song.artist` and `mapper` come from `level.pw` unless given.
- `audio.sample_rate` matters: the chart's beat data stores sample positions, so the player's audio is encoded at this rate.
- `requires` is `[]` for a level that plays on the unmodified game. Otherwise it lists the mod-kit names the level uses, found by reading `level.pw` and scanning the art files:

  | Entry | Found when |
  |---|---|
  | `obstacleSet:Hidden` | `level.pw` has `"obstacleSet": "Hidden"` |
  | `enemySet:Marines`, `enemySet:Programs` | `level.pw` has that `enemySet` |
  | `materials:Paint`, `materials:Flat` | a `.pw_art` file names `(DoNotEdit)LiveMat_Paint_*` or `(DoNotEdit)LiveMat_Flat_*` |

  `modkit.game_version` is the game version the mod kit is pinned to, and is `null` when `requires` is empty.
- `sequences` lists the names of the game's enemy sequences the level uses, as its stub does. They are names; the definitions are not in the folder.
- `format` is 2. Format 1 was the same without `sequences`, and its level ZIP carried the sequence definitions. Nothing reads format 1 any more: pack the level again.
- `counts.placed_triangles` counts every placement of every prop (what the scene asks the headset to hold); `model_triangles` counts each prop once. `enemies` counts targets per difficulty.

### No game data in sequences

A built level's dictionary is `{"version": "0.4", "sequences": [{"name": …, "playerActionLerp": …, "enemySequence": [{"enemyAction": …, "properties": {…}}, …]}, …]}`. The shared level's is a **stub**:

```json
{"version":"0.4","sequences":[{"name":"__DefaultEnemySequence"},{"name":"BeatSpawn_Stationary"}]}
```

What counts as a sequence definition, for `validate` and for both installers:

- In any `.pw` or `.pw_*` file of the level ZIP, at any depth: an object with an `enemyAction` key (one action and its timing), an object with a `playerActionLerp` key, or an object whose `enemySequence` value is anything but text. A target in a beat file names its sequence as text under `enemySequence`; that is a name and is allowed.
- A `.pw_seq` file that is not exactly the stub shape: an object with no keys but `version` and `sequences`, where every item of `sequences` is an object with the one key `name`, a non-empty text, no name twice.

The keys are compared after JSON parsing, so an escaped spelling does not hide one.

Everything else in a pack is the mapper's own work, checked for the six example levels: `level.pw` (titles, the names of the game's enemy, obstacle and material sets, colours), the beat file (the chart: times, lanes, sequence and enemy-type names), the event file (the level's own event names), the geometry and art files (models built by `gunkata/modelkit.py`, with the names of the game's materials), a constant `do_not_ship.pw_meta` the builder writes, the cover, the previews (drawn by `tools/preview_scene.py`) and the manifest. Names of the game's sets, materials and sequences appear throughout; no definition, model, texture, animation or sound of the game does.

### The fingerprint

The fingerprint describes the recording well enough to recognise a re-encoded copy and to measure where it starts. It is two small tables of numbers, about 12–35 KB of the manifest; no sound can be rebuilt from it.

The audio is decoded by ffmpeg to mono at 12 kHz and divided by its own RMS, so loudness does not matter. An 80 ms Hann window moves in 10 ms steps (100 frames a second). Each frame gives the level in dB of twelve bands between 80 Hz and 5 kHz (edges in `band_edges_hz`), floored at −60 dB. Lossy encoders discard sound above roughly 16 kHz; the bands stop far below that.

| Field | What it is | Used for |
|---|---|---|
| `onset_envelope` | Per frame, how many dB the bands rose since the previous frame, summed. One byte per frame, zlib, base64. | Finding the offset, and the rhythm score. |
| `band_table` | Per second, the mean level of each band. Twelve bytes per second, zlib, base64. | The tone score. |
| `first_onset_seconds` | The middle of the first frame within 20 dB of the song's loud passages. | Shown to people; a sanity check, not used for alignment. |

`version`, `sample_rate`, `hop`, `window`, `band_edges_hz` and `floor_db` record the parameters. A tool that computes them differently must refuse the fingerprint, as this one does.

## What `install` does

`install FOLDER --audio SONG OUT.zip` (and `check`, which stops before writing):

1. Checks `level.gunkata.zip` against `files.level_sha256`, and reads the names in its sequence stub. `install` loads the sequence cache and stops here, before any audio work, when the cache is missing (`no_sequences`, with the `setup` commands) or lacks a name the level uses (`missing_sequences`). `check` goes on and reports the same thing as a warning.
2. Decodes the player's file. A length more than 45 s from the manifest's is refused at once.
3. Cross-correlates the player's onset envelope with the manifest's over ±60 s. The peak is the **offset**: positive when the same sound comes later in the player's file. A parabola through the peak and its neighbours refines it below one frame. The **rhythm score** is the correlation of the two envelopes at that offset over the part they share.
4. Shifts the player's band table by the offset and correlates it with the manifest's, per band with each band's mean removed. This is the **tone score**.
5. Refuses unless rhythm ≥ 0.35 and tone ≥ 0.60. A high tone score with a low rhythm score means the right song at a different speed or in a different edit, and the message says so.
6. Refuses an offset beyond `--max-offset` (5 s by default) with the measured figure, so a much longer lead-in is a decision the player makes.
7. Decodes the player's file at the charted sample rate, cuts the offset from its start or pads it with silence, and cuts or pads the end to the charted length. Offsets under 2 ms are left alone. A difference of more than 2 s at the end is reported as a warning.
8. Encodes Ogg Vorbis (libvorbis when the ffmpeg build has it, FFmpeg's own encoder otherwise), adds it under the name `level.pw` gives in `songLocation`, replaces the sequence stub with the definitions of the names it lists, taken from the cache and written the way the level builder writes them, and writes the ZIP. Every other entry is copied unchanged. With the cache the level was built from, the dictionary has the bytes it had in the built level.
9. Rewrites `songLength` in `level.pw` only when the encoded audio differs from it by more than half a millisecond. Because the audio is fitted to the charted length, this normally does not happen. Nothing else in `level.pw` is touched, so `previewTime` stays the integer the game requires.

The chart is never edited. `--json` prints progress and the report as JSON lines; a refusal exits with status 2 and a `code` (`different_recording`, `offset_too_large`, `damaged_level`, `unreadable_audio`, `no_sequences`, `missing_sequences`, `sequence_data_in_level`, …).

### How well it works

Measured on this machine with three real songs and their own re-encodings, and with synthetic audio in `tests/test_share.py`:

| Player's file | Rhythm | Tone | Offset found |
|---|---|---|---|
| The source MP3 the level was built from | 0.98–0.99 | 1.00 | 0 ms |
| 96 kbit/s MP3, 370 ms of silence added | 0.99 | 1.00 | 370.0 ms |
| AAC, first 250 ms cut | 0.99 | 1.00 | −250.1 ms |
| Mono 22 kHz WAV, 9 dB quieter, 2.5 s late | 0.99 | 1.00 | 2499.9 ms |
| 64 kbit/s MP3 after bass boost, compression and limiting | 0.90 | 0.98 | 4.6 ms |
| Same song 0.5 % fast | 0.13 | 0.88 | refused |
| Same song 3 % fast | 0.07 | 0.51 | refused |
| A different song (three pairs, lengths made equal) | 0.04 | 0.00–0.12 | refused |

On synthetic audio the offset error stayed under 2 ms across twelve offsets, and ten unrelated synthetic songs scored at most 0.29 rhythm and 0.16 tone. The synthetic songs share one click sound and one rhythm grid, which is why they score higher than unrelated real music.

Not covered: recordings whose speed differs by a fraction of a percent (some vinyl and cassette transfers) are refused rather than stretched; a different master with the same timing passes, which is the intent; whether the thresholds hold across a large catalogue is untested.

## Checking a folder: `validate`

`validate FOLDER [FOLDER...]` checks packed level folders before they are published. `validate --all DIR` checks every folder directly inside DIR, and also that DIR holds nothing else (names starting with a dot, `index.json`, `index.html`, `README.md`, `LICENSE` and `CONTRIBUTING.md` are allowed). It reads; it never writes, and it never unpacks a ZIP to disk.

It reports every problem it finds, not only the first, as `code: message`. The exit status is 0 when every folder passes, 1 when any fails, 2 when it was called wrongly. `--json` prints one object: `{"ok", "strict", "problems": [...], "levels": [{"folder", "slug", "ok", "problems": [{"code", "message"}], "skipped": [...]}]}`.

| Code | Meaning |
|---|---|
| `not_a_folder`, `no_manifest`, `bad_manifest_json` | The folder or its `manifest.json` is missing or unreadable. |
| `manifest_missing_key`, `manifest_wrong_type` | A key every manifest has is absent or has the wrong type. The message gives its dotted path. When any of these is reported, the checks that compare the manifest with the files are left out; the file checks still run. |
| `unsupported_format` | `format` is not 2. Format 1 folders carried sequence definitions: pack them again. |
| `bad_slug`, `slug_mismatch` | `slug` is not lowercase letters, digits and single hyphens (at most 80), or is not the folder's name. |
| `manifest_value` | A value is out of range: an empty or over-long title, a description over the limit, an implausible sample rate or tempo, a hash that is not 64 hexadecimal digits. |
| `bad_duration` | `duration_seconds` is outside 10 s to 20 min, or more than 1 s from the length of the fingerprint. |
| `unsupported_fingerprint` | The fingerprint's parameters are not those of version 1. |
| `bad_fingerprint` | `band_rows` does not follow from `onset_frames`, a table is not base64 and zlib, or it unpacks to a different size than declared. |
| `bad_file_name` | `files.level` is not `level.gunkata.zip`, `files.cover` is not `cover.png`, or a preview is not named `preview-N.png`. |
| `no_cover`, `no_preview`, `missing_file` | There is no cover, no preview at all, or a listed file is absent. |
| `bad_png` | The cover or a preview is not a complete PNG (signature, header, every chunk's checksum, nothing after the end), or a side is outside 64 to 4096 pixels. |
| `unexpected_file` | The folder holds something `pack` does not write: any other file, a subfolder, a link. |
| `file_too_large`, `folder_too_large`, `zip_too_large` | Over a limit in the table below. |
| `size_mismatch`, `hash_mismatch` | `level.gunkata.zip` does not match `files.level_bytes` or `files.level_sha256`. |
| `bad_zip` | The level ZIP, or an entry in it, cannot be read. |
| `audio_in_level` | An entry has an audio file name (`.ogg`, `.mp3`, `.wav`, `.flac`, `.m4a`, `.aac`, `.opus`, `.wma`, `.aiff` and others) or its first bytes are an audio container's: Ogg, RIFF, AIFF, FLAC, ID3, an MPEG audio frame, MPEG-4 `ftyp`, ASF, Matroska and a few rarer ones. The name does not matter for the second test. |
| `song_in_level` | The entry `level.pw` names in `songLocation` is in the ZIP. |
| `sequence_data_in_level` | A level file holds a sequence definition, or the `.pw_seq` file is not a stub ("No game data in sequences" above has the definition). The message counts the objects found. |
| `executable_in_level` | An entry has a program's file name or starts as one (Windows, ELF, Mach-O, a `#!` script, a nested ZIP). |
| `unexpected_entry`, `bad_level_entry` | An entry is neither a `.pw`/`.pw_*` level file nor a `.png`; or it is one and is not JSON, or not a complete PNG. |
| `unsafe_entry`, `duplicate_entry` | An entry name is absolute, contains `..`, a backslash, a colon or a control character, or is a link; or two entries share a name. |
| `zip_hidden_data` | The ZIP holds bytes that belong to no entry: before the first entry, between entries, after a compressed stream, after the directory, or in extra fields and comments. `pack` writes none. |
| `not_a_level`, `bad_level` | There is no `level.pw`, or the level files cannot be read. |
| `requires_mismatch` | `requires` is not what the level files give (the table under manifest.json). |
| `modkit_mismatch` | `modkit.game_version` must be set when `requires` is not empty, and `modkit` must be `null` when it is empty. |
| `metadata_mismatch` | `counts`, `difficulties`, `sequences` or `audio.file` differ from the level files. |
| `inspect_failed` | `python3 -m gunkata inspect` refused the level, warned about it, or found no scene name or no targets. |
| `inspect_unavailable` | The `gunkata` package is not beside the tool or installed. Reported as skipped; a failure with `--strict`. |
| `duplicate_slug` | The same folder name was given twice. |

`python3 -m gunkata inspect` reads `level.pw` and the beat files and nothing else, so it works on a level without its song. `validate` runs it on `level.gunkata.zip` as it is: no copy is made and no placeholder audio is added.

Limits, as constants at the top of the validate section of the tool:

| Limit | Value | Why |
|---|---|---|
| `MAX_LEVEL_ZIP_BYTES` | 16 MiB | The largest level here is 0.8 MiB without audio. The songs removed from the levels here were 3 to 6 MB, so this limit alone does not rule a song out; the other checks do. |
| `MAX_UNPACKED_BYTES`, `MAX_ZIP_ENTRIES` | 128 MiB, 500 | Read from the ZIP's directory before any entry is unpacked. The largest level here unpacks to 6 MiB in 8 entries. |
| `MAX_COVER_BYTES`, `MAX_PREVIEW_BYTES`, `MAX_PREVIEWS` | 2 MiB, 2 MiB each, 6 | Covers and previews here are under 40 KB. |
| `MAX_MANIFEST_BYTES` | 256 KiB | The manifests here are 12 to 34 KB; the fingerprint grows with the song's length. |
| `MAX_FOLDER_BYTES` | 24 MiB | Everything in the folder. |
| `MIN_IMAGE_SIDE`, `MAX_IMAGE_SIDE` | 64, 4096 px | |
| `MIN_DURATION_SECONDS`, `MAX_DURATION_SECONDS` | 10 s, 20 min | |
| `MAX_NAME_CHARS`, `MAX_DESCRIPTION_CHARS` | 120, 2000 | Title, song title, artist, mapper; description. |

What `validate` cannot see: audio or other data encoded as text inside a level's JSON, or carried in a PNG's pixels or extra chunks. The size limits bound it and a person has to look (below).

## Hosting a library

`index DIR` writes `DIR/index.json` and a plain `DIR/index.html` listing every packed level directly inside DIR. All paths are relative, so the folder can be served from anywhere.

`index.json` is `{"format": 2, "title": …, "levels": [...]}`. Each level repeats the manifest's title, song, mapper, duration, requirements, sequence names and counts, and adds the relative paths `manifest`, `level`, `cover` and `previews` plus `level_sha256`. The app reads this file from a folder or a URL, refuses paths that leave the library, and checks every downloaded level against its hash.

Both files are a function of the manifests alone: levels are sorted by folder name and nothing records a date, so rebuilding an unchanged library changes no byte.

## The public index

The public index is a GitHub repository served by GitHub Pages. Its address is not set yet; this document uses the placeholder

```text
https://OWNER.github.io/REPO/index.json
```

which is what goes in the app as the library URL. The page for people is `https://OWNER.github.io/REPO/`.

The repository holds level folders exactly as `pack` writes them, and little else:

```text
REPO/
  .github/workflows/levels.yml    copied from docs/level-index-workflow.yml in this repository
  README.md  LICENSE  CONTRIBUTING.md
  genesis-hotel-after-hours/
    manifest.json  level.gunkata.zip  cover.png  preview-1.png  preview-2.png  preview-3.png
  another-level/
    …
```

`index.json` and `index.html` are not committed. The workflow builds them on every push to the default branch and publishes them with the level folders, so the published site is:

```text
index.json  index.html
genesis-hotel-after-hours/…
another-level/…
```

Pages must be set to deploy from GitHub Actions (Settings > Pages > Source). If it is ever served from a branch instead, commit the two index files and an empty `.nojekyll` file at the top, so GitHub serves the files as they are.

### Submitting a level

1. Build the level and pack it: `python3 tools/share_level.py pack "Name.zip" out/ --song-title "Song" --artist "Artist"`. Previews need `tools/preview_scene.py` and Pillow; a level needs at least one.
2. Check it: `python3 tools/share_level.py validate out/<slug>`.
3. Fork the index repository, copy `out/<slug>/` to its top level, and open a pull request that adds that one folder and changes nothing else.

To update a level, pack it again with the same slug and replace the folder.

### What the workflow checks

`docs/level-index-workflow.yml` is the workflow, kept here so that it does not run in this repository. It checks out this repository at a pinned commit for the tool, needs no secrets, and runs with read-only permissions except for the job that publishes.

- On a pull request it runs `validate --strict` on every top-level folder the pull request touches. It uses the `pull_request` event, so a fork's files run with a read-only token. It warns when the pull request changes anything outside level folders.
- On a push to the default branch it runs `validate --strict --all`, copies the level folders to a clean directory, runs `index` there and publishes that directory to Pages. A push that fails validation publishes nothing, and the site stays as it was.

### What a maintainer still checks

The workflow shows that a folder is well formed. Before merging, a person checks:

- The pull request adds or replaces one level folder and touches nothing else. A pull request can edit the workflow that checks it, so a green result on one that changes `.github/` proves nothing.
- The title, description, mapper name, cover and previews are fit to publish, and the cover and previews are the contributor's to share.
- The song title and artist are right. Nothing can check that the fingerprint belongs to the song named.
- No audio and no game data came in. `validate` rules out audio files under any name and sequence definitions in any level file; it cannot rule out data hidden as text inside a `.pw_art` or as pixels. A level ZIP much larger than its `counts` suggest deserves a look inside. Models and textures taken from the game are not the mapper's to share, and no check finds them.
- `requires` is what the mapper intends: a level listed as needing the mod kit is one only patched games can play.

Set the repository so that workflows from first-time contributors wait for approval, and protect the default branch so that only maintainers merge.

## Tests

`python3 -m unittest tests.test_share` builds synthetic songs with numpy and covers: the pack → install round trip, late and early starts corrected to within 3 ms, a resampled quiet copy, an MP3 copy, refusal of a different song (and that nothing is written), the length gate, the large-offset gate, the `songLength` repair, a damaged download, `requires` detection, the index, the command line's JSON, and the sequences: a packed level names them and carries none, `install` gives back the built level's dictionary byte for byte and refuses without a cache or with one that lacks a name, `pack` refuses a changed or invented sequence, and a format 1 folder is refused. For `validate`: a packed folder passes, and audio under another name, audio outside the ZIP's entries, a wrong hash, a slug that is not the folder name, wrong `requires`, a missing preview, oversize files, a ZIP that unpacks too large, entry names that leave the folder, programs, stray files, broken fingerprint tables, and sequence definitions (the built dictionary, one definition among names, a single action, a lone timing value, in another level file, at depth, under an escaped key) are each reported under their code. They are skipped without numpy or ffmpeg. They prove the files are well formed. One real level (the hotel example) has been packed, installed with the real song and compared with the built ZIP at the desk: every entry but the re-encoded audio is byte-identical, the sequence dictionary included. No level installed from this format has been played in a headset yet.
