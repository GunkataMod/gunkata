# Sharing levels

A built level ZIP contains two things that are not ours to hand out: the song, and the definitions of the game's enemy sequences that the level uses (what each enemy does and when; they are read from the player's own game by `gunkata setup`). A level is shared without either. It says where the recording it was charted to can be found (a link), the player's copy of the song comes from there or from their own files, and the installer checks it is that recording and lines it up. The level names the sequences it uses, and the installer puts the definitions back from the player's own copy of the game.

**A level you built and play yourself is not shared.** The desktop app's **My levels** (0.4.3 and newer) takes a built ZIP, song and all, from "Add a level I built" or from `python3 tools/add_to_app.py`, and installs it on the person's own Quest or Steam game. It goes only where the person installs it: My levels uploads nothing, submits nothing and sends it to nobody, and it takes a stock-game build too ([app/README.md](../app/README.md), "My levels"). Nothing on this page changes because of it: a built ZIP is still never shared as it is.

**Every level names its source.** The manifest's `source` is an https link to the exact recording the level was charted to, normally its YouTube page. The desktop app shows it, and fetches the song from it when the user has installed the song helper (app/README.md, "The song"). A level without the link cannot enter the public index.

**A level can name backup links too.** A video can be blocked in some countries, or taken down: a player in Germany could not get a level's song because its one YouTube link does not play there. `backup_sources` lists up to five other uploads of the same recording. The app tries the primary link first, then each backup in order, and uses the first whose audio matches the level's fingerprint; it never uses audio that does not match, and it tells the player which link worked. Ask for a backup link when the level is made, beside the primary one.

**Audio travels with a level only when it is cleared.** A level may host its audio beside the level ZIP if the submitter declares the right to share it ("Audio hosted with a level" below). Without that declaration a folder with audio in it is refused.

**The rule: a shared level carries no sequence definition.** Its sequence dictionary lists names and nothing else. `pack` writes it that way, `validate` rejects anything else, and both installers refuse a download that is anything else. "No game data in sequences" below gives the exact definition.

**A level can bring its own enemies.** They are asset packs ([packs.md](packs.md)): folders of plain data, never programs. A shared level carries the packs that are not the mod kit's own under `packs/<id>/`, each checked with the kit's reader, and its manifest lists every pack it needs by id, version and sha256 ("Asset packs" below). The level ZIP for the headset never holds them: the player's game file has to, and the desktop app sees to that.

`tools/share_level.py` does all of it. `pack`, `install` and `check` need numpy and ffmpeg; `index` and `validate` need only Python, and for a level that brings packs also numpy and the mod kit's reader (`modkit/kit/packs.py` beside the tool, as in a checkout of this repository). `pack` and `install` also need the sequence cache that `python3 -m gunkata setup --game-file …` writes (CLAUDE.md, step 1): `--sequences PATH`, else the `GUNKATA_SEQUENCES` environment variable, else `local-data/sequences.json` beside the tool's folder. The tool uses nothing else from this repository, so it can be copied and run alone (one check in `validate` then has to be skipped, as described below).

The desktop app in `app/` does not run this file. It has its own port of `install` and `check` in Rust, with the same fingerprint definition (version 1), and reads the sequences from the player's game file itself (app/README.md, "Enemy sequences"). The manifests and `index.json` this tool writes are what the app reads, so a change to either format has to be made in both places.

```sh
python3 tools/share_level.py pack "local-scenes/Name.zip" site/ --index --level-version 1.0.0 --source-url "https://…" --song-title "Song" --artist "Artist" --tag neon
python3 tools/share_level.py set-source site/name --source-url "https://…"     # add or change the link later
python3 tools/share_level.py set-source site/name --backup-url "https://…" --backup-url "https://… 12.5"    # add backup links
python3 tools/share_level.py set-source site/name --remove-backup-url "https://…"   # or --clear-backups
python3 tools/share_level.py validate --strict site/name
python3 tools/share_level.py index site/
python3 tools/share_level.py check site/name --audio ~/Music/song.mp3
python3 tools/share_level.py install site/name --audio ~/Music/song.mp3 "Name.zip"
```

**What the index accepts: mod-kit levels only.** The desktop app's library and the public index carry levels that use something the mod kit adds (its enemies, colours or hidden obstacles: a non-empty `requires`, below). A plain stock-game remix is something players can already make and share with the game's own tools, so it is not what this library is for. `pack --index` refuses a stock-game level before writing anything, and `validate --strict`, which the index's workflows and the app's Submit page run, rejects one (`stock_level`). Plain `pack` and plain `validate` still take a stock-game level (`python3 -m gunkata cinematic … --stock`), for a folder that is passed around by hand; `install` completes it like any other.

`pack` stops unless it is given `--source-url` or `--no-source`. `--no-source` writes `"source": null`: such a pack is for this computer. `validate` passes it with a note, `validate --strict` fails it (`no_source`), and the index's workflow runs `--strict`. `set-source` writes the link into a folder that is already packed: it edits `manifest.json` only, so the level ZIP, its hash and the previews stay as they are and the built level is not needed.

`pack --backup-url "URL"` (repeatable, up to five; `"URL SECONDS"` gives that upload its own start-offset hint) writes the backup links, and `--release-note "Album version, 2003"` says in a few words which release the level was charted to. `set-source` adds backups (`--backup-url`), takes one out (`--remove-backup-url URL`) or all (`--clear-backups`) without rebuilding anything; backups need a primary link. `--release-notes "…"` on `pack` (or on `set-source`, where `""` takes them out) says in a few lines what changed in this version of the level and which parts are worth playing again; the app shows it on the level's page and beside "Update available". `pack` prints each backup after the source line.

## What `pack` writes

`pack LEVEL.zip OUTDIR` writes `OUTDIR/<slug>/`:

| File | Contents |
|---|---|
| `level.gunkata.zip` | The level with its audio file removed and its sequence dictionary (`*_sequenceDictionary.pw_seq`) replaced by a stub that lists names only. Every other entry is byte-identical. Entry timestamps are fixed, so the same level always packs to the same bytes. |
| `manifest.json` | Described below. |
| `cover.png` | The level's cover. |
| `poster.jpg` | Optional: the same picture as the cover, larger, for the app and the index page to show. A 576 x 1024 baseline JPEG, quality 88, with no metadata. See "The poster" below. |
| `audio.ogg`, `audio.opus` or `audio.mp3` | Only with `--include-audio`: the audio, hosted beside the level ZIP, never inside it. |
| `preview-1.png` … `preview-3.png` | Frames rendered by `tools/preview_scene.py` at a quarter, half and three quarters of the song. Skipped, with a note, when that script or Pillow is missing or rejects the level. `--no-previews` skips them. Enemies from the level's own packs are drawn from the packs. |
| `packs/<id>/` | Only for a level with packs of its own: each one's `pack.json` and the mesh files it lists, and nothing else. |
| `pack-<id>.png` | One sheet per such pack: every enemy from the front, three-quarter and back (`tools/enemy_models.py`). |

`pack` refuses a level whose dictionary defines a sequence that is not in the local cache under the same name with the same contents (`custom_sequence`). Such a level uses a sequence of its own or was built against another game version, and the player's cache could not give it back. Levels built by `python3 -m gunkata cinematic` only use stock sequences and always pack.

### The poster

Every cover is a 180 x 320 (9:16) PNG, the size the game shows. `poster.jpg` is the same picture at 576 x 1024, for places that show it larger. A folder without one is still valid, and the app and the index page fall back to the cover.

- `--poster FILE` takes a PNG or a JPEG near 9:16. `pack` crops nothing: it refuses a picture more than 2% off 9:16 (`bad_poster`), and resizes the rest to 576 x 1024.
- Without `--poster`, `pack` looks beside the level ZIP: `Name.poster.png`, then `Name.poster.jpg` (for `Name.zip`), then every PNG in a `posters/` folder. `tools/make_poster.py` writes its 1152 x 2048 masters to `local-scenes/posters/KEY.png`, beside the built ZIPs.
- A picture found this way is used only if it is the cover's picture. `pack` reduces it to 180 x 320 the way `tools/make_cover.py --image` does and compares it with the ZIP's `cover.png`: the mean difference per colour channel must be under 6 (of 255). Each of the nine example posters measures 0.0 against its own cover from its master, and 1.4 to 2.2 from the 576 x 1024 `poster.jpg` that `pack` writes (130 to 170 KB); the closest two different levels measure 32.8. So a poster drawn after the level was built is not used until the level is built again with the new cover.
- `--no-poster` writes none and looks for none.
- `pack` prints one line saying which poster it used, or why it used none. The posters need Pillow: without it `pack` looks for none and refuses `--poster`.

The slug comes from the level title (`Derezzed - Grid Pursuit` gives `derezzed-grid-pursuit`); `--slug` sets it. Titles carry no version number, so a revised level keeps its slug: its version is `--level-version` (three numbers, `1.0.0` when not given), written to the manifest as `version`. `--overwrite` replaces a folder that `pack` wrote earlier and refuses any other folder.

### manifest.json

```json
{
 "format": 3,
 "slug": "genesis-hotel-after-hours",
 "title": "Genesis - Hotel After Hours",
 "version": "1.0.0",
 "description": "…",
 "song": {"title": "Genesis", "artist": "Justice"},
 "mapper": "Gunkata",
 "tool": {"name": "gunkata-share", "version": "3.0.0"},
 "source": {"kind": "link", "url": "https://…", "start_offset_hint": 0.0},
 "backup_sources": [{"kind": "link", "url": "https://…"}, {"kind": "link", "url": "https://…", "start_offset_hint": 12.5}],
 "tags": ["hotel", "heist"],
 "added": "2026-11-29",
 "duration_seconds": 235.0093,
 "tempo_bpm": 117.0,
 "difficulties": ["Normal"],
 "workout": {"squats_per_minute": 2.8, "leans_per_minute": 6.1, "strikes_per_minute": 5.4, "intensity": 17.1},
 "audio": {"file": "song.ogg", "sample_rate": 48000, "channels": 2, "included": false, "fingerprint": {…}},
 "requires": ["obstacleSet:Hidden", "materials:Flat", "materials:Paint"],
 "modkit": {"game_version": "1.6.0.2"},
 "sequences": ["__DefaultEnemySequence", "__DefaultShieldRun", "__RobotLand", "BeatSpawn_Stationary"],
 "counts": {"prop_models": 101, "model_triangles": 20688, "placed_triangles": 118538,
            "ground_triangles": 392, "enemies": {"Normal": 219}, "obstacles": {"Normal": 29}},
 "files": {"level": "level.gunkata.zip", "level_sha256": "…", "level_bytes": 218605,
           "cover": "cover.png", "poster": "poster.jpg",
           "previews": ["preview-1.png", "preview-2.png", "preview-3.png"],
           "audio": null, "audio_sha256": null, "audio_bytes": null}
}
```

- `files.poster` is optional: `"poster.jpg"` when the folder carries a poster, otherwise absent (or `null`). It did not change the format number, because older apps ignore a field they do not know. An older `validate`, though, reports `poster.jpg` as a stray file (`unexpected_file`): the tools the index repository pins must be updated before it accepts a submission that carries one. Like the cover and the previews, the poster has no hash or size in the manifest.

- `format` is 3 for a level that needs only what every Gunkata game has, and 4 for a level that brings packs of its own; a format 4 manifest also has `packs` ("Asset packs" below). Both are current: `pack` writes whichever the level is, and every command reads both.
- `source` is `{"kind": "link", "url": …}` or `null`. `kind` is always `"link"`. `url` must be a well-formed https address: no other scheme, no user name, a real host name, no spaces, at most 500 characters. Nothing is fetched to check it. `start_offset_hint` is optional: the seconds into the linked recording at which the charted audio starts, when that is not zero (a video with an intro, for example); the app allows that much extra start difference for a fetched song.
- `backup_sources` is optional and absent unless backups were given (a manifest without them is byte for byte what it was before 0.4.1). When present it is a list of one to five link records exactly like `source` (the same rules, each with its own optional `start_offset_hint`), placed right after `source`; no link may repeat the primary or another backup, and a manifest with backups must have a primary. They are other uploads of the same recording, not other recordings: the fingerprint decides, so a backup that turns out to be another version is passed over. `release` is optional too: which release the level was charted to, in the submitter's words, 1 to 200 characters on one line. The app names the recording with it ("Artist - Title, 4:45 long (Album version)") wherever it asks for or fails to get the song. `release_notes` is optional too: what changed in this version of the level, in the submitter's words, 1 to 1000 characters; line breaks are allowed, other control characters are not. It sits after `version`. `updated` is the day this version of the level was published, YYYY-MM-DD: `pack` writes today unless `--updated DATE` says otherwise, and `set-source --updated DATE` changes it; it sits after `version` (after `release_notes` when there are some). For a copy on a player's game that the app has no version record of (installed before the app kept one), the app compares it with when that copy arrived and offers "Update" only when it arrived more than a day before (in UTC). Raise it with each new version you publish. The app shows `release_notes` on the level's page and under "Update available" when the player has an older version installed; an app that does not know the field ignores it, and a manifest without it is byte for byte what it was before. None of these changed the format number: apps before 0.4.1 ignore `backup_sources` and `release`, and 0.4.1 and earlier ignore `release_notes` and `updated` (their manifest and index readers take only the keys they know, and their `validate` checks only that the keys it knows are present), and a library whose index carries them reads in those apps as before.
- `tags` are world or theme words (`--tag`, repeatable): lowercase letters, digits and hyphens, at most eight. `added` is the date the level entered a library (`--added`, or the maintainer's `review.py accept`), or `null`.
- `workout` is counted from the chart at pack time, per minute: a squat is a moment with a bar to duck under, a lean is a moment with a pillar on one side, a strike is a shield guard. `intensity` is `2 × squats + leans + strikes`, one number to sort by. It is the same counting as the build's workout summary (`Chart.workout` in `gunkata/chartkit.py`), read from the built level so that any level has it. `validate` recomputes it.
- `song.title` defaults to the part of the level title before ` - `; pass `--song-title` when that is wrong. `song.artist` and `mapper` come from `level.pw` unless given.
- `audio.sample_rate` matters: the chart's beat data stores sample positions, so the player's audio is encoded at this rate.
- `version` is the level's own version, three numbers, from `--level-version`. A manifest packed before levels carried one has no `version`; that is still valid.
- `requires` lists the mod-kit names the level uses, found by reading `level.pw` and scanning the art files. It is `[]` for a stock-game level, which the public index does not accept. The app compares it with the features of the game file on the headset, and names a feature to the player only when the game lacks it ("Update Gunkata on your game"):

  | Entry | Found when |
  |---|---|
  | `obstacleSet:Hidden` | `level.pw` has `"obstacleSet": "Hidden"` |
  | `enemySet:<Name>` | `level.pw` names an `enemySet` that is not one of the game's eight: the kit's `Marines` or `Programs`, or a set from a pack |
  | `materials:Paint`, `materials:Flat` | a `.pw_art` file names `(DoNotEdit)LiveMat_Paint_*` or `(DoNotEdit)LiveMat_Flat_*` |
  | `material:<full name>` | such a name is not one of the kit's twelve: a pack's prop material |

  A feature that one of the level's `packs` provides (its `enemy_sets` and `prop_materials`) is met by adding that pack. One that neither the kit nor a pack provides means the level waits for a change to the kit.

  `modkit.game_version` is the game version the mod kit is pinned to, and is `null` when `requires` is empty.
- `sequences` lists the names of the game's enemy sequences the level uses, as its stub does. They are names; the definitions are not in the folder.
- Format 2 lacked `source`, `tags`, `added`, `workout` and the audio declaration. Format 1 also lacked `sequences`, and its level ZIP carried the sequence definitions. Nothing reads formats 1 and 2 any more: pack the level again (`pack --overwrite`; the level ZIP comes out with the same bytes).
- `counts.placed_triangles` counts every placement of every prop (what the scene asks the headset to hold); `model_triangles` counts each prop once. `enemies` counts targets per difficulty.

### Asset packs

A level built with enemies of its own carries the entry `gunkata.pw_meta` (`{"format": 1, "requires": {"packs": [{"id", "version", "sha256", …}]}}`), and the builder leaves the packs' files beside the ZIP: `Name.zip` and `Name.packs/<id>/`. `pack` takes them from there (`--packs-dir DIR` names another place), has the mod kit's reader check each one, and refuses before writing anything when a pack is not there (`missing_pack`), is not the one the level was built with (`pack_mismatch`), is refused by the reader (`bad_pack`, with the reader's reason), or cannot share a game with another of the level's packs (`pack_collision`).

```json
"format": 4,
"requires": ["enemySet:Sentinels"],
"packs": [{"id": "example.sentinel-squad", "version": "1.0.0", "sha256": "4236…", "name": "Sentinel Squad", "author": "Gunkata",
           "license": "MIT", "description": "…", "builtin": false, "enemy_sets": ["Sentinels"], "prop_materials": [],
           "path": "packs/example.sentinel-squad", "bytes": 81274, "triangles": 1364, "preview": "pack-example.sentinel-squad.png"}]
```

- `packs` lists **every** pack the level needs. One of the kit's own (`gunkata.marines`, `gunkata.programs`) is listed with `"builtin": true` and no path: every Gunkata game has it, so it is named and never carried. A level that needs only those is format 3 and has no `packs`.
- `sha256` is the sha256 of the pack's `pack.json`, which lists every other file of the pack with its own hash. It is the pack's identity everywhere: in the level, the manifest, the index, the app's pack store and the record of a built game file.
- A carried pack is a folder, never a zip, named by its id. It holds `pack.json` and the `.mesh` files that lists: no program, no link, no other kind of file, at most one folder deep. A level brings at most 4 packs and 8 MiB of them.
- The level ZIP keeps `gunkata.pw_meta` and never holds a pack's files.

**One name, one pack.** A game file holds the packs of every installed level at once, and two packs cannot both provide an enemy set called `Sentinels`. So in a library a pack id belongs to one version and one hash, and an enemy-set or prop-material name to one pack. `validate --index LIBRARY` (a folder of packed levels, or its `index.json`) reports `pack_collision` for a level whose pack takes an id or a name the library already has under another pack; `validate --all DIR` checks a library against itself the same way. The same pack, byte for byte, may come with any number of levels, and a level's own entry in the library is not held against its revision. Names of the game's and the kit's own sets are refused by the reader itself.

`install` and `check` are unchanged for the level: packs do not go into the ZIP for the headset. `install` says which packs the game file must contain; the desktop app builds that file ([app/README.md](../app/README.md)), and `modkit/gunkata_modkit.py build … --packs builtin FOLDER/packs/<id>` does it by hand.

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

### Audio hosted with a level

A level may carry its audio in the library only when the submitter declares the right to share it:

```sh
python3 tools/share_level.py pack "Name.zip" site/ --source-url "https://…" --include-audio --licence "own work" --licence-note "I wrote and recorded this piece myself."
```

```json
"audio": {"file": "song.ogg", "sample_rate": 48000, "channels": 2, "included": true,
          "licence": "own work", "licence_note": "I wrote and recorded this piece myself.", "fingerprint": {…}},
"files": {…, "audio": "audio.ogg", "audio_sha256": "…", "audio_bytes": 2412345}
```

`audio.file` is still the name the level gives its song; the hosted file is named in `files.audio`. The rules, enforced by `pack` and by `validate`:

| Rule | Value |
|---|---|
| Format | Ogg Vorbis (`audio.ogg`), Ogg Opus (`audio.opus`) or MP3 (`audio.mp3`). Uncompressed and lossless audio are refused. `validate` reads the container itself and needs no ffmpeg. |
| Bit rate | At most 192 kbit/s, measured as the file's bytes over its length. |
| Size | At most 12 MiB. |
| Length | Within 1 s of `duration_seconds`. |
| `audio.licence` | One of `own work`, `permission`, `CC0-1.0`, `CC-BY-3.0`, `CC-BY-4.0`, `CC-BY-SA-3.0`, `CC-BY-SA-4.0`, `CC-BY-NC-3.0`, `CC-BY-NC-4.0`, `CC-BY-NC-SA-3.0`, `CC-BY-NC-SA-4.0`. |
| `audio.licence_note` | A sentence in the submitter's words, 20 to 600 characters. |

A built level's own audio is usually a little over 192 kbit/s, so `pack` encodes it again when it is over a limit: Ogg Vorbis where the ffmpeg has libvorbis, MP3 at 160 kbit/s otherwise. `--audio-file` hosts another file instead. Without `audio.included` a folder must hold no audio at all (`undeclared_audio`), and the level ZIP never holds audio either way.

The app installs such a level with no song from the player: the hosted file is downloaded with the level, checked against `files.audio_sha256`, and then goes through the same fingerprint check and alignment as any other file. `install` in the Python tool does the same when `--audio` is left out. The app's decoder reads Vorbis and MP3; **it cannot read Opus yet**, so an `audio.opus` passes `validate` and fails to install in the app.

A person still has to judge the declaration: no check can tell whether "own work" is true.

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

`validate FOLDER [FOLDER...]` checks packed level folders before they are published. `validate --all DIR` checks every folder directly inside DIR, and also that DIR holds nothing else (names starting with a dot, `index.json`, `index.html`, `ratings.json`, `README.md`, `LICENSE` and `CONTRIBUTING.md` are allowed). It reads; it never writes, and it never unpacks a ZIP to disk.

It reports every problem it finds, not only the first, as `code: message`. The exit status is 0 when every folder passes, 1 when any fails, 2 when it was called wrongly. `--json` prints one object: `{"ok", "strict", "problems": [...], "levels": [{"folder", "slug", "ok", "problems": [{"code", "message"}], "skipped": [...]}]}`.

| Code | Meaning |
|---|---|
| `not_a_folder`, `no_manifest`, `bad_manifest_json` | The folder or its `manifest.json` is missing or unreadable. |
| `manifest_missing_key`, `manifest_wrong_type` | A key every manifest has is absent or has the wrong type. The message gives its dotted path. When any of these is reported, the checks that compare the manifest with the files are left out; the file checks still run. |
| `unsupported_format` | `format` is not 3 or 4. Pack the level again. |
| `no_source` | `source` is `null`. A note when not strict; a failure with `--strict`. |
| `bad_source` | `source` is not `{"kind": "link", "url": …}` with a well-formed https address, or `start_offset_hint` is not a number of seconds. Also: `backup_sources` is not a list of one to five such records, repeats a link, or is there without a primary. |
| `bad_tags` | `tags` are not up to eight different lowercase words. |
| `bad_audio_licence` | `audio.included` is true and `audio.licence` is not on the list, or `audio.licence_note` is missing or too short. |
| `undeclared_audio` | The folder holds an audio file, or the manifest names one or a licence, while `audio.included` is false. |
| `bad_audio_file`, `audio_too_large`, `audio_bitrate`, `audio_duration` | The hosted audio breaks a rule in "Audio hosted with a level". |
| `bad_slug`, `slug_mismatch` | `slug` is not lowercase letters, digits and single hyphens (at most 80), or is not the folder's name. |
| `manifest_value` | A value is out of range: an empty or over-long title, a description over the limit, an implausible sample rate or tempo, a hash that is not 64 hexadecimal digits. |
| `bad_duration` | `duration_seconds` is outside 10 s to 20 min, or more than 1 s from the length of the fingerprint. |
| `unsupported_fingerprint` | The fingerprint's parameters are not those of version 1. |
| `bad_fingerprint` | `band_rows` does not follow from `onset_frames`, a table is not base64 and zlib, or it unpacks to a different size than declared. |
| `bad_file_name` | `files.level` is not `level.gunkata.zip`, `files.cover` is not `cover.png`, `files.poster` is set but not `poster.jpg`, or a preview is not named `preview-N.png`. |
| `no_cover`, `no_preview`, `missing_file` | There is no cover, no preview at all, or a listed file is absent. |
| `bad_png` | The cover or a preview is not a complete PNG (signature, header, every chunk's checksum, nothing after the end), or a side is outside 64 to 4096 pixels. |
| `bad_jpeg` | The poster is not a complete JPEG (start-of-image marker, every segment through to a baseline or progressive frame header and the compressed data, the end-of-image marker, nothing after it), or is not portrait 9:16 within 1% (height over width 1.76 to 1.795), or is outside 288 to 1152 pixels wide. Nothing is decoded. |
| `unexpected_file` | The folder holds something `pack` does not write: any other file, a subfolder other than a format 4 level's `packs`, a link. A `poster.jpg` that `files.poster` does not name is one. |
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
| `missing_pack` | The manifest lists a pack under `packs/<id>/` and it is not there; or the level was built with a pack and the folder is format 3. |
| `bad_pack` | The mod kit's reader refuses a pack: a wrong hash or size, a file `pack.json` does not list, a limit, a reserved name, a broken mesh. The message carries its reason. |
| `pack_mismatch` | A `packs` entry does not describe the pack in the folder (id, version, sha256, name, author, sets, size), is not the pack the level was built with (`gunkata.pw_meta`), or claims to be one of the kit's own and is not. |
| `unexpected_pack_file` | Something in `packs/` that a shared pack does not hold: a file that is not `pack.json` or a `.mesh`, a link, a deeper folder, a pack the manifest does not list. |
| `executable_in_pack` | A file in a pack has a program's name or starts as one. |
| `packs_too_large` | More than 4 packs, or more than 8 MiB of them. |
| `pack_collision` | With `--index` or `--all`: a pack id, enemy-set name or prop-material name that another pack in the library holds. Also two packs of one level that cannot share a game. |
| `pack_validator_unavailable` | The mod kit's reader is not beside the tool, so a pack was not checked. Reported as skipped; a failure with `--strict`. |
| `stock_level` | With `--strict`: `requires` is empty. The level uses nothing the mod kit adds, and the index carries mod-kit levels only. |
| `modkit_mismatch` | `modkit.game_version` must be set when `requires` is not empty, and `modkit` must be `null` when it is empty. |
| `metadata_mismatch` | `counts`, `difficulties`, `sequences`, `workout` or `audio.file` differ from the level files. |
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
| `MAX_POSTER_BYTES` | 512 KiB | The optional poster. `pack` writes it at quality 88, and lowers the quality in steps only for a picture that would not fit. |
| `MAX_MANIFEST_BYTES` | 256 KiB | The manifests here are 12 to 34 KB; the fingerprint grows with the song's length. |
| `MAX_FOLDER_BYTES` | 24 MiB | Everything in the folder. |
| `MAX_PACKS`, `MAX_PACKS_BYTES` | 4, 8 MiB | A level's own packs. The test level's three-tier pack is 81 KB. |
| `MAX_AUDIO_BYTES`, `MAX_AUDIO_BITS_PER_SECOND` | 12 MiB, 192 000 | Hosted audio, when declared. |
| `MIN_IMAGE_SIDE`, `MAX_IMAGE_SIDE` | 64, 4096 px | |
| `MIN_DURATION_SECONDS`, `MAX_DURATION_SECONDS` | 10 s, 20 min | |
| `MAX_NAME_CHARS`, `MAX_DESCRIPTION_CHARS` | 120, 2000 | Title, song title, artist, mapper; description. |

What `validate` cannot see: audio or other data encoded as text inside a level's JSON, or carried in a PNG's pixels or extra chunks. The size limits bound it and a person has to look (below).

## Hosting a library

`index DIR` writes `DIR/index.json` and a plain `DIR/index.html` listing every packed level directly inside DIR. All paths are relative, so the folder can be served from anywhere.

`index.json` is `{"format": 3, "title": …, "levels": [...]}`, and `{"format": 4, …, "levels": [...], "packs": [...]}` once a level in the library brings a pack. Each level repeats the manifest's title, song, mapper, duration, tempo, difficulties, requirements, sequence names, counts, `source`, `tags`, `added` and `workout` (and, only when the manifest has them, `backup_sources`, `release`, `release_notes` and `updated`), and adds the relative paths `manifest`, `level`, `cover`, `previews` and `page` (the level's place on `index.html`, `index.html#<slug>`), `level_sha256`, and for hosted audio `audio_included`, `audio_licence`, `audio`, `audio_sha256` and `audio_bytes`. A format 4 level also has `packs`: each pack's `id`, `version`, `sha256`, `name`, `author`, `builtin`, `enemy_sets`, `prop_materials` and `preview` (relative to the index). Since Gunkata 0.3.1 each level also carries three figures derived from those fields, added without renaming or removing any (older apps ignore them): `enemies_per_minute` (the enemies of the level's largest chart over its length), `moves_per_minute` (`workout`'s squats plus leans a minute) and `intensity_band` (`"light"`, `"moderate"` or `"high"`); each is `null` when the level lacks what it is made from. Each level also has `poster`, the relative path of its `poster.jpg`, or `null` for a level without one (show the cover instead); it too was added without renaming or removing anything. That is everything the app's library page searches, sorts and filters by, so it needs no request per level.

**The intensity word.** It sets enemies a minute (E) and squats and leans a minute (M) against Pistol Whip's own Hard levels, as `tools/official_study/flow_reference.json` keeps them for `flow_metrics.py` (43 charts; E: 10th percentile 53.31, median 64.54, 90th percentile 77.71; "body moves" M: 2.95, 11.36, 25.42; M is the same count as the reference's body moves, which `flow_metrics.py` confirms on the library's levels). **High**: E or M at or above the 90th percentile, or both above the median. **Light**: both below the median. **Moderate**: the rest. The app's library (`app/ui/view.js`, `HARD_LEVELS`) and this tool (`HARD_LEVELS`) hold the same figures; a test on each side reads the reference file. Strikes are shown but not part of the word: the reference has no strikes to compare them with (its median Hard chart has none).

`index.html` shows on each level its intensity word, squats, leans, enemies and strikes a minute, and has a small sort and filter form (length, intensity, squats and leans) run by a script inside the page, with no library and no build step. Without JavaScript the form stays hidden and the page is the plain list in library order. A level without the figures is listed, says "Workout not measured", is left out only by a workout filter, and sorts last by the workout.

The top-level `packs` is the catalogue: every pack the library's levels bring, once each, sorted by id, with `id`, `version`, `sha256`, `name`, `author`, `license`, `description`, `bytes`, `triangles`, `enemy_sets`, `prop_materials`, `levels` (the slugs that use it), `preview`, and `path`, the folder of the first of those levels that carries it. The app fetches a pack once from there and keeps it: `<path>/pack.json` must have the catalogue's sha256, and each file it lists the size and hash it gives. An index of format 3 levels alone is written as before, so an app from before packs keeps reading it; an index with a format 4 level is format 4, and such an app says to update. The app reads this file from a folder or a URL, refuses paths that leave the library, and checks every downloaded level and audio file against its hash. From a URL it keeps a copy and asks again with `If-None-Match` and `If-Modified-Since`, so an unchanged index costs one small request; with the network gone it shows the kept copy and says so.

Both files are a function of the manifests alone: levels are sorted by folder name and nothing records a date, so rebuilding an unchanged library changes no byte.

## The public index

The public index is a GitHub repository, `GunkataMod/gunkata-levels`, to be served by GitHub Pages. Everything that belongs in it is kept in this repository under `docs/index-repo/` (so that its workflows do not run here) and copied over: the workflows, the issue form, `CONTRIBUTING.md`, and the maintainer's scripts.

```text
gunkata-levels/
  .github/workflows/levels.yml         validate, build index.json and ratings.json, publish levels/ to Pages (disabled, see below)
  .github/workflows/submission.yml     the intake: validate a submitted file, keep one comment and a label on the issue
  .github/workflows/accept.yml         the maintainer's /accept and /reject: add, publish and close, or close with a reason
  .github/ISSUE_TEMPLATE/level-submission.yml
  tools/intake.py  tools/review.py  tools/ratings.py  tools/publish_site.sh
  tests/test_intake.py                 the intake's offline tests
  README.md  LICENSE  CONTRIBUTING.md
  levels/
    genesis-hotel-after-hours/
      manifest.json  level.gunkata.zip  cover.png  preview-1.png  preview-2.png  preview-3.png
    another-level/
      …
```

The published site is the `levels/` folder with `index.json`, `index.html` and `ratings.json` built into it. The app's built-in library address (`INDEX_URL` in `app/core/src/config.rs`, replaceable through the remote config in `app/remote-config.json`) is `https://gunkatamod.github.io/gunkata-levels/index.json` (`https://mikecerisano.github.io/gunkata-levels/index.json` in app 0.3.1 and earlier); it answers once the repository is public and Pages is switched on. Pages must be set to deploy from GitHub Actions (Settings > Pages > Source).

### How a level gets in

Nobody but the maintainer adds a level. Submissions come to the maintainer, who plays each one on a headset first.

The submitter:

1. Builds the level and plays it to the end in a headset.
2. Opens the app's **Submit a level** page, chooses the built ZIP, pastes the link to the recording (and, optionally, up to five backup links: other uploads of the same recording, one per line, for players the first does not play for, and which release it is), fills in title, artist, mapper, description and tags, and ticks the audio declaration only if the audio is theirs to share.
3. Presses **Check the level and make the submission file**. The app packs the level without its song and without game data, runs `validate --strict`, and either lists what is wrong in plain words or writes `<slug>.gunkata-submission.zip` (the packed folder, zipped) to the Downloads folder. **Show the file** selects it there.
4. Presses **Open submission page**. The browser opens the index repository's "Level submission" issue form with the fields filled in. They drag the file into the form and submit it. The app has no GitHub token and sends nothing itself.

**A level with its own enemies.** The submission file carries them: the app's Submit page finds the packs beside the chosen ZIP (`Name.packs/`), checks them and puts them in. No pull request is needed. A pull request on the Gunkata repository is only for a level that needs something a pack cannot express (a new mechanism, player guns, sounds: [packs.md](packs.md#what-a-pack-cannot-bring)); the Submit page and the issue form have a **Kit pull request link** field for that case, which takes only an address of the form `https://github.com/<owner>/<name>/pull/<number>`, and such a level is added after that kit change is released.

**Backup links on the form.** The issue form has an optional **Backup links** field (`backup_urls`, one per line), which the app fills from the Submit page; the links that count are the ones in the submission file's manifest, which the intake comment and `review.py fetch` list. The form's other field ids are unchanged, so apps 0.3.1 and 0.4.0 still fill it as before.

**How long it takes.** Submissions are reviewed by hand: each one is played before it is accepted. This can take up to five days. You will get a reply on your submission either way.

Without the app: `pack --index --source-url …`, `validate --strict`, zip the folder as `<slug>.gunkata-submission.zip` with the folder as its one top entry, and open the same form by hand.

**What the submitter sees next.** Within a few minutes the Submission workflow comments on the issue: whether the file passes `validate --strict` (against the library as it stands), each problem in plain words, the file's sha256, and what it read from the manifest (title, song, length, link, tags, what the level needs from the mod kit, the workout, any enemy pack of its own with its id and enemy set, the audio declaration, the pictures in the file by name and size, and whether it would replace a listed level). The issue is labelled `ready-to-play` or `needs-fixes`. To fix a problem the submitter edits the issue and attaches the new file; the check runs again and edits the same comment, and a new file means a new sha256 and fresh labels. A same-slug submission must carry a higher level version than the listed one (an update); the same or a lower version is refused. An update is `ready-to-play` only when the issue's author is the account that submitted the listed level, compared by GitHub's numeric account id (so a renamed account still counts). From any other account the comment says in bold that it would replace a level submitted by someone else, the label is `needs-maintainer`, and only the maintainer's `/accept <prefix> replace` takes it.

**The submitter record.** `submitters.json` at the root of the index repository, outside `levels/`: `{"format": 1, "levels": {"<slug>": {"login": …, "id": …, "issue": …, "version": …}}}`, written and committed by the Accept workflow with each accepted level. It sits outside `levels/` because a level folder may hold only what `pack` writes and `levels/` only its index files, so it is never published to `gh-pages`, never validated and never read by the apps (the 0.2.1 and 0.3.0 apps read only `index.json` and the level folders). A level with no entry (the four listed before the record existed, or one accepted by hand with `review.py accept`) counts as the repository owner's.

### The maintainer's side

The maintainer's part is to play the level and comment one line. Everything else is done by two workflows in the index repository, `submission.yml` and `accept.yml`; all their logic is in `tools/intake.py`, which `tests/test_intake.py` tests offline. Only the repository owner or a collaborator with write access can command them: the workflow asks GitHub's API for the commenter's permission. A command from anyone else does nothing and gets no reply. A command must be the first line of its comment.

1. Look at the issues labelled `ready-to-play`. Read the intake comment for what no check judges: title, description, mapper, the link, an audio declaration, a pack's licence, and whether the level would **replace** a listed one.
2. In the app, tick **Show the Maintainer page** in Settings and open the page. It lists the open submissions as GitHub shows them: **Ready to play** (labelled `ready-to-play`, or `needs-maintainer` for one that would replace someone else's level, and only when the bot's marker agrees with the label), **Being checked**, and **Needs fixes** (read-only). Press **Install as test level**: the app downloads the attachment by the intake's host rules, refuses it unless its sha256 is the one in the bot's marker ("The file changed after it was checked; wait for the new check"), unpacks it by `review.py`'s rules into its own data folder, shows the cover, previews and pack sheet, and installs it on the headset or the Steam game as `REVIEW – <title>`, with the song from the level's link or your own file, the pack question if it brings enemies, and the sequences from your game. **Remove test level** takes it off again. The app does not run `validate --strict` itself: the file is byte for byte the one the intake validated.
3. Play it. Then the page shows the exact line, `/accept <the first 16 characters of the sha256>` (with ` replace` for a `needs-maintainer` one). **Accept** is offered only after that very file was installed as a test level in that session of the app; **Reject** needs a reason, which the app makes one line. With the GitHub CLI (`gh`) installed and signed in, and after you press **Use my GitHub CLI** on the page (the app then asks gh who is signed in and whether that account can write to the library), Accept and Reject ask for confirmation and post the line with `gh api`; the app never sees or keeps a token. Otherwise the page gives **Copy the line** and **Open the submission**, and you paste it as a new comment. After a post the page waits for the workflow's reply (asking every twenty seconds, for at most ten minutes, with Accept and Reject off meanwhile) and shows it.
   By hand, without the app: `python3 tools/review.py fetch N` downloads the attachment into `review/N-<slug>/<slug>/`, unpacks it the same way, runs `validate --strict --index levels`, refuses a file whose sha256 is not the one the intake comment names (`--any-file` overrides), and prints the line to paste.
4. The command is a comment whose first line is `/accept 3c5b7d7f550ac9c9` (at least 12 characters of the sha256), or `/reject <reason>`, or `/recheck` to run the check again.
   - `/accept`: the workflow fetches `main` as it is now, downloads the attachment **again**, refuses unless its sha256 is the one the bot's intake comment names and starts with the characters typed, validates it with `--strict --index levels` again, applies the version rule, puts it under `levels/<slug>/` (replacing the older version of an update), stamps `added`, rebuilds `index.json` and `index.html` with the pinned tools, runs `validate --strict --all levels`, and only then, in a step that never opens the submission, commits as the repository owner's GitHub no-reply address (`<id>+<login>@users.noreply.github.com`, as `publish_site.sh` uses), pushes `main`, pushes the `levels/` tree to `gh-pages` as one commit (as `publish_site.sh` does), comments the link to the level's place on the index page with the published cover and previews, and closes the issue as completed. Any refusal is a reply that says why; nothing is changed.
   - `/accept <prefix> replace`: the same, for an update labelled `needs-maintainer`; a plain `/accept` on such an issue is refused with a reply, both by the `decide` job and again by the step that adds the level, which checks the issue author's id against the record itself. Accepting writes the issue author into `submitters.json`.
   - `/reject <reason>`: comments the reason, labels `rejected`, closes the issue as not planned.
5. On the maintainer's computer: `git pull`, and for a new level `python3 tools/review.py rating-thread <slug> --post` opens its rating thread. `ratings.json` is refreshed by `tools/publish_site.sh`.

Accepts run one at a time (a concurrency group). GitHub keeps one waiting run per group and cancels an older waiting one without a comment, so wait for the reply to one `/accept` before typing the next.

**By hand**, when the workflows are off, in a clone of the index repository (`gh` signed in):

1. `python3 tools/review.py list` shows open submissions.
2. `python3 tools/review.py fetch N`, as above, writes `review/N-<slug>/review.json`. A pack the level brings is listed with its author, enemy sets, triangles, size and the preview sheet to look at.
3. Play it: the app's Maintainer page fetches and installs submissions from GitHub itself (above); a folder `review.py fetch` wrote is not read by the app any more.
4. After playing it: `python3 tools/review.py accept N` checks the collision rule against the library once more, copies the level's folder with its packs to `levels/<slug>/`, stamps `added`, rebuilds the index and its catalogue of packs and stages the changes, then prints the publish, `gh issue close` and rating-thread `gh issue create` commands for the maintainer to run. `accept N --dry-run` does the same on a scratch copy and shows what would be added, changing nothing. `python3 tools/review.py reject N --reason "…"` prints the closing command (`--post` runs it, and removes the fetched copy).
5. `tools/publish_site.sh -m "Add <title>"` publishes: it fetches the Gunkata tools at the commit pinned as `GUNKATA_REF` in `submission.yml`, rebuilds `index.json`, `index.html` and `ratings.json`, runs `validate --strict --all levels`, commits, pushes `main`, pushes the `levels/` tree as one commit to the `gh-pages` branch that GitHub Pages serves, and waits until the public files are the new ones. `-n` is a dry run.

The whole flow was rehearsed on 2026-11-29 with a test submission (issue #1 of the index repository): made by the app, attached in a browser, checked by the workflow, fetched, dry-run accepted, rejected. What it turned up is fixed: the app's opener refused the form's address as too long (over 500 characters); GitHub fills only text fields from that address, so the form's Audio answer is now a text field; `fetch` failed on a Python without its own certificates.

`CONTRIBUTING.md` in the index repository states the bar: every check passes, the link leads to the exact recording, the submitter has played it, audio only when cleared, and the maintainer's playtest. It also tells submitters and the maintainer what the intake does, in plain words.

### Ratings

There is no server. Each level has one GitHub **issue** in the index repository (label `level-rating`, body marker `<!-- gunkata-level: SLUG -->`). A rating is a comment with a line `Rating: N`, N from 1 to 5; a person's latest rating counts. Issues were chosen over Discussions because Discussions can only be read through GitHub's GraphQL API, which needs a token for every request, while issues and their comments can be read through the REST API without one.

`tools/ratings.py` reads the threads and writes `ratings.json`: `{"format": 1, "repository": …, "levels": {"<slug>": {"average": 4.25, "count": 4, "thread": "https://github.com/…/issues/12"}}}`. The workflow runs it on every publish and every six hours and publishes the file beside `index.json`. The app reads that one static file (with the same ETag check as the index), shows the average and the count, and **Rate this level** opens the thread in the browser. Apart from the Maintainer page (above), the app never calls GitHub's API.

Limits: without a token GitHub allows 60 API requests an hour per address; the workflow's own token allows 1000 an hour per repository. One run costs one request per hundred threads plus one per thread that has comments, so about 200 levels fit a run with the token and do not fit without it. Ratings are as fresh as the last run. A rating needs a GitHub account. Nothing stops a person from asking friends to rate; the maintainer can delete comments.

### What the workflows check

The first, one-job `submission.yml` ran on 2026-11-29 (issue #1, a rehearsal). The intake that replaced it (three-job `submission.yml` and `accept.yml`) is tested offline only and has not run on GitHub yet. `levels.yml` has never run to the end and is disabled in the index repository: it publishes through a Pages artifact and the account's Actions storage quota is full. The intake uses no artifacts and no cache: results pass between jobs as job outputs, and `accept.yml` publishes by pushing the `levels/` tree to `gh-pages` the way `tools/publish_site.sh` does. Ratings are as fresh as the last run of `publish_site.sh`. All of them fetch this repository at the commit pinned as `GUNKATA_REF` (the same line in all three files) with plain `git`, use no secrets beyond the workflow's own token, and pin every action they use by commit.

- `levels.yml`, on a pull request: `validate --strict` on every `levels/<slug>` folder the pull request touches, with a read-only token.
- `levels.yml`, on a push to the default branch, every six hours and on request: `validate --strict --all levels`, then the index and `ratings.json` are built in a clean copy and published to Pages. A push that fails validation publishes nothing.
- `submission.yml`, when an issue labelled `submission` is opened, edited, reopened or labelled, or the maintainer comments `/recheck`: a `gate` job decides whether to check (for `/recheck`, by the commenter's permission); a `check` job, whose token has no permissions at all, finds the attachment, downloads it, unpacks it, validates it and composes the comment; a `report` job, which never sees the file, writes the one comment (found again by a marker on its first line, only among the bot's own comments) and sets the label.
- `accept.yml`, on a comment: a `decide` job checks the commenter's permission and the command, does `/reject`, and for `/accept` reads the checked sha256 from the bot's intake comment; an `accept` job does the rest in two steps, the first (no token) downloading, verifying, validating and staging, the second (token) committing, pushing and commenting.

What the intake defends against, and how:

| Risk | Defence |
|---|---|
| A stranger's text run as code | The issue and comments are read from the event file (`GITHUB_EVENT_PATH`); no `${{ github.event... }}` text is pasted into a `run:` line. Job outputs are base64 or checked plain tokens. |
| A stranger's file reaching a token | The job that opens it in `submission.yml` has `permissions: {}`; in `accept.yml` the step that opens it gets no token, and the step that holds the token reads no file of the submission. Repositories are fetched with plain `git`, so no credentials are left in `.git/config`. Every action is pinned by commit. |
| Downloading from elsewhere | Only `https://github.com/user-attachments/files/<n>/<name>.gunkata-submission.zip` (or the older `github.com/<this repository>/files/...` form) found in the issue body, one of them; any other `*.gunkata-submission.zip` link is refused by name. Redirects are followed only to `github.com` and `objects.githubusercontent.com`, at most three, https only, with no token sent. |
| A huge or hostile ZIP | At most 32 MB downloaded; at most 32 MB unpacked and 276 entries, read from the ZIP's directory before anything is written, each entry read no further than its declared size; only the file names a packed level has; absolute paths, `..`, backslashes, colons, control characters, encrypted entries, links, devices, pipes and sockets are refused before anything is written (`review.read_submission`, shared with `review.py fetch`). |
| Markdown, HTML, mentions or workflow commands in the comment and the log | Every stranger's string is either backslash-escaped prose with zero-width breaks after `@` and `#` and inside `://` (no mention, reference, link, HTML or emphasis) or an inline code span; line breaks and control and format characters are removed. Log lines never start with `::`, and the steps that open a submission turn workflow commands off (`::stop-commands::`). |
| Someone else typing `/accept` | The commenter's permission is asked of GitHub's API (`admin` or `write`); anyone else's command does nothing and gets no reply. A marker copied into another person's comment is ignored. |
| The file changing between the playtest and the accept | `/accept` needs the start of the sha256; the workflow downloads the file again and refuses unless its sha256 is the checked one and starts with that prefix. |
| A bad file reaching the library | `accept.yml` validates the submission again, then the whole library with it (`validate --strict --all`), before it commits; any failure leaves the checkout as it was and pushes nothing. |
| Overwriting a listed level | A same-slug submission needs a higher version, and both the intake comment and the commit say it replaces the listed level. An update from an account other than the recorded submitter (numeric id, from `submitters.json`, else the repository owner) is labelled `needs-maintainer` and is taken only with `/accept <prefix> replace`. |

### What a maintainer still checks

The checks show that a folder is well formed. Before accepting, a person checks:

- The level plays: it loads, the music is in time, nothing is unfair or hidden. Only a headset shows this.
- The link leads to the recording the level was charted to. The app's fetch and fingerprint check prove it for a link that works; nothing proves it will keep working.
- The title, description, mapper name, cover and previews are fit to publish, and are the contributor's to share.
- An audio declaration is believable. No check can tell whether "own work" or "permission" is true.
- A pack is what it says. The reader proves it is well-formed data inside the limits. Look at its preview sheet and at the enemies in the headset: that they are the submitter's own work and fit to publish, that the three tiers can be told apart, and that the name it takes is one to keep (a name is first come, first served).
- No game data came in. `validate` rules out audio files under any name and sequence definitions in any level file; it cannot rule out data hidden as text inside a `.pw_art` or as pixels. A level ZIP much larger than its `counts` suggest deserves a look inside. Models and textures taken from the game are not the mapper's to share, and no check finds them.
- `requires` is what the mapper intends: every level in the index plays only on a game patched with the kit, and one that uses a kit feature by accident (one painted prop) should be a deliberate mod-kit level, not a stock-game remix let in.

Protect the default branch so that only the maintainer pushes, and set workflows from first-time contributors to wait for approval.

## Tests

`python3 -m unittest tests.test_share` builds synthetic songs with numpy and covers: the pack → install round trip, late and early starts corrected to within 3 ms, a resampled quiet copy, an MP3 copy, refusal of a different song (and that nothing is written), the length gate, the large-offset gate, the `songLength` repair, a damaged download, `requires` detection, the index, the command line's JSON, and the sequences: a packed level names them and carries none, `install` gives back the built level's dictionary byte for byte and refuses without a cache or with one that lacks a name, `pack` refuses a changed or invented sequence, and a format 1 folder is refused. For the source link: `pack` needs it or `--no-source`, a pack without it passes only when not strict, `set-source` adds it without touching the level ZIP, and addresses that are not plain https are refused. For hosted audio: it needs the declaration, installs without a file from the player, and each rule (format, bit rate, size, length, licence, statement, hash, undeclared) is reported under its code. The workout is counted from a chart. For `validate`: a packed folder passes, and audio under another name, audio outside the ZIP's entries, a wrong hash, a slug that is not the folder name, wrong `requires`, a missing preview, oversize files, a ZIP that unpacks too large, entry names that leave the folder, programs, stray files, broken fingerprint tables, and sequence definitions (the built dictionary, one definition among names, a single action, a lone timing value, in another level file, at depth, under an escaped key) are each reported under their code. For packs: a level with its own pack is format 4 and carries the pack as data; a missing, changed or invalid pack stops `pack`; `validate` reports a program, a stray file, a link, a tampered mesh, a wrong hash and an oversize pack under their codes; the index lists each level's packs and a catalogue that the files on disk agree with; a name another pack holds cannot join a library, and the same pack can. For the poster: `--poster` writes a 576 x 1024 baseline JPEG and `files.poster`, a picture that is not 9:16 is refused, `pack` finds the poster beside the ZIP that matches the cover and ignores another level's, `--no-poster` writes none, and `validate` reports a wrong name, a cut-short JPEG, bytes after its end, the wrong shape, an oversize file and an unlisted `poster.jpg` under their codes; the index gives its path or `null`. Those need Pillow too. They are skipped without numpy or ffmpeg. They prove the files are well formed. One real level (the hotel example) has been packed, installed with the real song and compared with the built ZIP at the desk: every entry but the re-encoded audio is byte-identical, the sequence dictionary included. No level installed from this format has been played in a headset yet.

`python3 -m unittest tests.test_index_tools` covers the index repository's scripts against fixture GitHub responses and a stand-in `gh`: rating aggregation (pages, a person's latest rating, bots, values out of range, two threads for one level, the rate limit), and `review.py` (list, fetch, a hostile submission file, a submission with a pack, the collision rule at fetch and at accept, accept, reject, the check against the intake comment's sha256 and the printed `/accept` line, the rating thread). Neither script has been run against GitHub.

The intake (`tools/intake.py`) has its own tests in the index repository, `python3 -m unittest discover -s tests` there (copied here as `docs/index-repo/tests/test_intake.py`): a good submission (a real library level, zipped), one with audio, a stock level without a link, a traversal path, an oversize file, a symlink and special files, a wrong host and redirect, the download cap, sha256 mismatches at accept, a same-version resubmission and a higher-version update, who may update a listed level (the same submitter plainly; another account only with `replace`; a level with no record as the owner's; a renamed account by its id), a non-maintainer `/accept` and `/reject`, the escaping of hostile text, the one comment edited in place, the job output round trip, and the workflow files themselves (no expression in a `run:` line, actions pinned, no token in the jobs that open a submission, one `GUNKATA_REF`). The ones that validate real levels need the pinned tools under `.tools/`, which `publish_site.sh` fetches. Accept is tested against a local bare repository standing in for GitHub.
