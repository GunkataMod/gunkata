# The mod kit

Gunkata levels use things Pistol Whip does not ship. The mod kit adds them to **your own copy** of the game's data file. It is for Pistol Whip on Quest, version **1.6.0.2 only**. A second build, Steam 1.6.0.3, builds and verifies on a desktop but has not been played: see "Other builds of the game" below and [docs/steam.md](../docs/steam.md).

This folder is source code and data of our own. It contains no game files, no patched files, and no audio or meshes taken from the game. Everything derived from the game is produced on your computer, from your file, when you run it. The enemies it adds come from **asset packs**: folders of plain data (our own geometry, colours and options) in `packs/`. The bolter sound is synthesised.

A build is the **base kit** plus a set of packs. The base is what the kit's code does. A pack is data the kit reads and applies, so a new enemy set needs a pack and no new kit. [docs/packs.md](../docs/packs.md) is the pack format.

The desktop app in `app/` carries this kit as a frozen helper and does the whole job: backup, patch, copy and verify in its setup step ("Patch my game"), restore from its Settings. The command line below is the same code.

## What it adds

| What | Where it comes from | How a level uses it |
|---|---|---|
| Obstacle set **Hidden**: obstacles that still collide and rise but draw nothing, so a prop can stand in for them | base | `"obstacleSet": "Hidden"` in `level.pw` |
| Four flat unlit prop materials | base | `(DoNotEdit)LiveMat_Flat_Red`, `_Gold`, `_Blue`, `_Bone` |
| Eight shaded prop paints that keep their colour whatever the level palette does | base | `(DoNotEdit)LiveMat_Paint_Blue`, `_Red`, `_Gold`, `_Bone`, `_Gunmetal`, `_Black`, `_Green`, `_White` |
| Boltgun mesh and a bolter shot | base | nothing: they replace the default pistol's mesh and its default sound set |
| Optional (`--gun-entry`): the Boltgun as its own entry in the gun case with its own sound, leaving the default pistol alone | base | nothing. Built and checked on the desktop; not yet played in a headset |
| Enemy set **Marines**, with its projectiles, muzzle flash and deaths | pack `gunkata.marines` (`packs/marines/`) | `"enemySet": "Marines"` |
| Enemy set **Programs**, with its projectiles, muzzle flash and deaths | pack `gunkata.programs` (`packs/programs/`) | `"enemySet": "Programs"` |
| Any other enemy set or prop material | a pack you name with `--packs`: a level's own, made with `python3 -m gunkata pack` ([docs/packs.md](../docs/packs.md), "Making your own enemies"), which the desktop app adds when it sends the level | the names in its `provides` |

Why the base is code and not a pack: "Hidden" is a mechanism (clones of stock obstacles with their renderers off), the twelve prop materials are used by every Gunkata level and sit before everything else, and the boltgun and its sound change stock objects and the sound bank, which a pack may not do. Packs only add.

Nothing a stock level uses is changed: the game's own obstacle sets, enemy sets and materials keep their bytes and their positions, and the kit's objects are appended after them.

`tools/share_level.py` and the app call these features `obstacleSet:Hidden`, `materials:Flat`, `materials:Paint`, `enemySet:Marines` and `enemySet:Programs` in a level's `requires`.

## Using it from the command line

Needs Python 3.12 with the packages in `requirements.txt`, and about 4 GB of free disk space.

```sh
python3.12 -m venv .venv && .venv/bin/pip install -r modkit/requirements.txt

.venv/bin/python modkit/gunkata_modkit.py status  main.2105.com.cloudheadgames.pistolwhip.obb
.venv/bin/python modkit/gunkata_modkit.py build   original/main.2105….obb  out/main.2105….obb  --work work/
.venv/bin/python modkit/gunkata_modkit.py verify  original/main.2105….obb  out/main.2105….obb  --work work/
.venv/bin/python modkit/gunkata_modkit.py build   original/main.2105….obb  out/main.2105….obb  --work work/ --packs builtin modkit/examples/sentinels
.venv/bin/python modkit/gunkata_modkit.py packs validate modkit/examples/sentinels
.venv/bin/python modkit/gunkata_modkit.py packs list out/main.2105….obb
.venv/bin/python modkit/gunkata_modkit.py sequences original/main.2105….obb  sequences.json
```

The game file is `/sdcard/Android/obb/com.cloudheadgames.pistolwhip/main.2105.com.cloudheadgames.pistolwhip.obb` on the headset. Copy it off with `adb pull`, **keep that copy**, and copy the built file back to the same place with the game closed. The kit itself never talks to a headset and never writes to its input.

Every command prints JSON lines: `{"event": "progress", …}` while it works and one `{"event": "result", "ok": …}` at the end. Exit status 0 is success, 2 a refusal with a `code` (`not_original`, `no_space`, `hash_mismatch`, …), 1 anything else.

- **`status FILE`** hashes the file and says `original`, `patched` (a build in `known_builds.json`, or one described by the JSON beside it) or `unknown`.
- **`build ORIGINAL OUT [--packs PACK …]`** refuses anything but the original 1.6.0.2 file, reads and checks the packs before it writes anything, writes `OUT`, and writes `OUT.json` beside it:

  ```json
  {"format": 1, "tool": "gunkata-modkit", "kit_version": "0.8.0", "kit_source_sha256": "…",
   "game_version": "1.6.0.2",
   "input_sha256": "a82f…", "input_bytes": 1635634376,
   "output_sha256": "57a8…", "output_bytes": 1577828998,
   "options": {"gun_entry": false},
   "base": {"kit_version": "0.8.0", "features": ["obstacleSet:Hidden", "materials:Flat", "materials:Paint"]},
   "packs": [{"id": "gunkata.marines", "version": "1.0.0", "sha256": "7ad5…", "name": "Marines", "provides": {"enemy_sets": ["Marines"], "prop_materials": []}},
             {"id": "gunkata.programs", "version": "1.0.0", "sha256": "2cdc…", "name": "Programs", "provides": {"enemy_sets": ["Programs"], "prop_materials": []}}],
   "build_key": "…",
   "features": ["obstacleSet:Hidden", "materials:Flat", "materials:Paint", "enemySet:Marines", "enemySet:Programs"],
   "names": {"obstacle_sets": ["Hidden"], "materials": ["(DoNotEdit)LiveMat_Flat_Red", "…"], "enemy_sets": ["Marines", "Programs"], "guns": []},
   "also": ["themed projectiles, muzzle flashes and deaths for the enemy sets of gunkata.marines", "…"]}
  ```

  A `PACK` is a folder, a zip, `builtin` (the kit's own packs, all of them) or `builtin:marines`. Without `--packs` the build takes the kit's own packs; `--packs` with nothing after it builds the base alone. A pack that is malformed, over a limit, or in conflict with another one stops the build with `bad_pack` or `pack_conflict` and nothing is written.

- **`verify ORIGINAL OUT [--packs PACK …]`** checks both files against that JSON and the packs against the ones it records (`packs_mismatch` otherwise), then reloads the patched file from disk and runs the kit's own checks: the archive has the same entries in the same order with only the game data and the sound bank changed; no object of the game is lost; the only stock objects that differ are the lists that grow (and the pistol mesh); the file equals an independent rebuild from the original and the packs, object for object; every added object is accounted to the base or to one pack. When the packs are exactly the kit's own two, it also runs the checks the kit had before packs, which regenerate every mesh from the model code and compare.
- **`packs validate PACK …`** reads and checks packs. It needs no game file.
- **`packs list OUT`** (or `OUT.json`) gives the base version and each pack's id, version and sha256. With `--sha256 HASH` it also says whether the JSON describes the file with that hash.
- **`packs key [--packs PACK …] [--gun-entry]`** gives the build key those packs would have, without building.
- **`packs bases`** prints the allow-list a pack chooses from.
- **`sequences ORIGINAL OUT.json`** reads the game's enemy sequence definitions out of the original 1.6.0.2 file and writes them as the cache `python3 -m gunkata setup` writes (it runs the same code, `gunkata/sequences.py`). It patches nothing. The desktop app uses it to complete a level shared without game data ([docs/sharing.md](../docs/sharing.md)); the file it writes is the player's own and is not for sharing.

## How it works

The game file is a ZIP. Two entries in it are replaced and everything else is copied byte for byte:

- `assets/bin/Data/data.unity3d`, the Unity data. The kit loads it with UnityPy, clones existing prefabs (the "Rocks" obstacles with their renderers off; for each pack the henchman, robot, turret, rider and other enemy prefabs it names, with the pack's meshes on the game's own skeletons; projectiles and ragdolls), builds the new meshes, appends the new sets to the game's tables of obstacle sets, enemy sets, ragdolls and materials, and saves.
- `…/Global.bnk`, the Wwise sound bank. Sixteen synthesised PCM samples are appended and the default pistol's sound objects are pointed at them. No stock sample is overwritten.

The kit's modules are in `kit/`: `platforms/` (the build descriptions), `pw_modkit.py` (obstacles, materials, sound bank, the ZIP rewrite, the build and verify commands), `packs.py` (the one reader of asset packs: strict, data only), `pack_bases.py` (the allow-list of stock objects a pack may build on), `pw_packs.py` (applies packs: the one path that adds enemy sets), `pw_marine.py` and `pw_fx.py` (the cloning machinery that path uses: prefab clones, script layouts, projectiles, flashes, deaths), `pw_gun.py` (the gun-case entry), `pw_meshpatch.py` (mesh replacement), and `boltgun.obj`, the Gunkata boltgun exported by `bolter_export.py`. `pw_marine.py`, `pw_models.py` and `kit/pinned_models/` also hold the model code the kit's own two packs were generated from; a build does not run it.

### Packs are applied in one order

Whatever order packs are named in, the kit's own are applied first and together, then every other pack in the order of its id, each in one block of object ids of its own. So one set of packs gives one file, and adding a pack moves nothing that was there: every object of the smaller build is in the larger one with the same id and bytes, apart from the game's lists that grow. Built with the example pack as well, the default build keeps 128 509 of its 128 511 objects byte for byte (EnemyDB and RagdollDB grow) and gains 519.

### Pinned to one game version

The kit parses several of the game's structures by hand, at offsets that hold for 1.6.0.2 and nothing else. So:

- `build` checks the sha256 of the whole game file against the original in `known_builds.json`, then the sha256 of `data.unity3d` and of `Global.bnk` inside it. Any other file is refused before anything is written.
- Every hand-parsed structure is asserted before it is changed, and a failed assertion stops the build.
- When the game updates, the kit will refuse it. It has to be re-derived for the new version; there is no "try anyway" in this interface.

What the source does contain about the game is identification, not content: sha256 hashes of the three files, object IDs, names of the game's prefabs and script classes, byte offsets of fields in those classes, and Wwise event and sample IDs.

### Other builds of the game

Everything above that belongs to one build (the names of the files, the object ids, the byte offsets, the hashes, where the sound bank is) is not in the code. It is in a **build description**, one per build, in `kit/platforms/`; the modules take their constants from the description that is active. `gunkata_modkit.py platforms` lists them:

| Build | Status | What that means |
|---|---|---|
| `quest-1.6.0.2` | supported | Built, verified and played. The default; nothing about it changed, and it gives the same bytes as before. |
| `steam-windows-1.6.0.3` | desktop-verified | `--platform steam-windows-1.6.0.3 build GAME_FOLDER OUT_FOLDER` reads the Steam game folder and writes the three files that change, with `gunkata-manifest.json` (each file's sha256 and size before and after), into a folder outside it; `verify` passes. **Never run in the game.** Nothing is installed. |

When a build starts, every object the description names is looked up again in the player's file **by class and name** (a mesh or material by its own name, a component by the name of its GameObject, its script and its size). Where a name is unique, the recorded id has to be the object found; where several objects share a name, the recorded id has to be one of them. A disagreement stops the build before anything is changed.

A PC build is a folder Steam owns, so a patch has to replace files in place. `kit/platforms/loose.py` does that with a backup folder beside the game folder, hashes before and after, and a restore; it is unit-tested and switched off until a description of that kind is "supported", which needs someone to have played the result.

A new build is described from facts, not files: `tools/probe_game.py` writes a report of an installed copy (names, sizes, hashes, counts; no content), `tools/compare_probe.py` compares it with the Quest report and writes a draft description. [docs/steam.md](../docs/steam.md) is the status.

### The same input gives the same output

Two runs on the same machine give byte-identical files, whatever the working folder, time zone or Python hash seed: object IDs are allocated in a fixed order, the synthesiser is seeded, the ZIP headers are copied from the original, and nothing records a time or a path. The JSON beside the output has no timestamp either.

The output depends on the kit's source (`kit_source_sha256` covers `kit/`), on the packs (each named by the sha256 of its `pack.json`, which covers its data files) and on numpy's arithmetic. The Marine and Program meshes are data now: `packs/marines/` and `packs/programs/` hold the vertices that `kit/pinned_models/` and the kit's model code produced, in 64-bit, and the kit derives UVs, tangents and bounds from them exactly as it did from the code. So the kit's own two packs reproduce the build the kit made before it had packs, byte for byte, and editing `gunkata/imperium.py` or `gunkata/modelkit.py` for level art still changes nothing. To change the kit's own models, change the pinned code, run `tools/export_packs.py` and record the new pack hashes and build hashes in `known_builds.json` (`kit/pinned_models/__init__.py`; `test_cli.py` and `test_packs.py` fail until they agree). Builds on another operating system or numpy version may differ in the last bit of a float and so in hash. This is why a build is identified by its JSON and not only by a list of known hashes.

### Which build is on a headset

With packs there is no fixed list of builds, so a file is recognised from the record of the build that made it:

1. **The JSON beside the build is the record.** It holds the output's sha256, the base version and every pack's id, version and sha256. Whoever builds keeps it (the app keeps a list of the builds made on this computer).
2. **The sha256 of the file on the headset decides.** Hash the file there and look the hash up in the records. A record whose `output_sha256` is that hash describes the file exactly; anything else says nothing about it. `packs list RECORD.json --sha256 HASH` answers this.
3. **A copy of the JSON goes to the headset beside the game file** (`main.2105….obb.gunkata.json`), so that another computer, or this one after its records are gone, can read which packs are installed. It is a hint that the hash confirms: a JSON that does not match the hash of the file beside it is ignored. The kit writes the JSON and checks it; copying it is the app's job, as every other step that talks to a headset.
4. **`build_key` answers "is this the build I want?" without building.** It is one hash over the kit's source, the game file, the options and the packs; `packs key --packs …` computes it for a wanted set and the record holds it for the installed one.

Recomputing the expected hash from a pack list without building is not possible, and not needed: the build is the only thing that knows the bytes, and it writes them down.

## Going back

The patched file replaces the original on the headset, so going back means putting the original back:

- **With the app:** Settings > "Restore original game". The app saved your original on this computer before it patched, and checks its hash before and after copying.
- **By hand:** close the game and copy your saved original over the patched file, then check it: `adb shell sha256sum` on the headset should print `a82f1951e17e89929762d781673158a106d26b1436929284a360ebb3c9ea2a46`.
- **Without a saved original:** uninstall Pistol Whip and install it again from the store.

Gunkata levels need the kit and will not load correctly on an unpatched game; stock-game builds (`python3 -m gunkata cinematic … --stock`) are unaffected either way. The patch is unofficial and not supported by the game's makers.

## Files

```text
gunkata_modkit.py     the command line described above
known_builds.json     sha256 of the original, of the kit's reference builds and of its own packs (hashes only)
requirements.txt      the Python packages, pinned
kit/                  the patching code, the pack reader and the allow-list
kit/platforms/        one description per build of the game (ids, offsets, hashes), and the loose-files container
kit/pinned_models/    the model code the kit's own packs were generated from
packs/marines/        the kit's own packs: pack.json and mesh files, our own data
packs/programs/
examples/sentinels/   an example pack by a third party's rules: one enemy, 14 kB
tools/                developer tools, never part of a build: export_packs.py (the kit's packs from its model code),
                      make_sentinels.py (the example pack), preview_pack.py (draw a pack without a game file)
test_cli.py           python3 -m unittest discover -s modkit -p 'test_*.py'. test_packs.py breaks a good pack in every
test_packs.py         way the format forbids and needs no game file. With GUNKATA_ORIGINAL_OBB set, test_cli.py also
                      builds: the default build's hash, and the base with the example pack, built and verified
```

`app/helper/` freezes this folder into the program the app ships (`build.sh`, `gunkata-modkit.spec`). The frozen helper carries `packs/` as data and the modules `packs`, `pack_bases` and `pw_packs` (`build.sh` checks that it does; without the folder `build` stops with `missing_builtin_packs`). Packs add no dependency: the reader needs numpy and the standard library.

## Tested, and not

Tested on a desktop, from source: `build` and `verify` on the original 1.6.0.2 file with the kit's own two packs, with and without `--gun-entry`; both reproduce the reference builds in `known_builds.json` byte for byte, which are the builds the kit made before it had packs. Also built and verified: the base alone, each of the two packs alone, the two named in the other order (the same file), and the example pack with none, one and both of them (`reference_builds.by_packs` has the hashes).

The frozen helper carries the packs and gives the same bytes: its default build is the reference build, and with the test level's pack (`gunkata/levels/sentinels_test/packs/example.sentinel-squad`, made through `gunkata/packkit.py`) it gives the file the source gives (`app/core/tests/backend.rs`, the tests named `the_frozen_helper_…`, with `GUNKATA_ORIGINAL_OBB` set).

Not tested in a headset: only the default build's bytes have been played, in an earlier kit; `--gun-entry`, the base alone, a single pack, and any build with a third pack have not.
