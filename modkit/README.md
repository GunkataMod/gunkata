# The mod kit

Gunkata levels use things Pistol Whip does not ship. The mod kit adds them to **your own copy** of the game's data file. It is for Pistol Whip on Quest, version **1.6.0.2 only**.

This folder is source code. It contains no game files, no patched files, and no audio or meshes taken from the game. Everything derived from the game is produced on your computer, from your file, when you run it. The models it adds are built from Gunkata's own model code (a pinned copy of `gunkata/imperium.py` and `gunkata/modelkit.py` in `kit/pinned_models/`), and the bolter sound is synthesised.

The desktop app in `app/` carries this kit as a frozen helper and does the whole job: backup, patch, copy and verify in its setup step ("Patch my game"), restore from its Settings. The command line below is the same code.

## What it adds

| What | How a level uses it |
|---|---|
| Obstacle set **Hidden**: obstacles that still collide and rise but draw nothing, so a prop can stand in for them | `"obstacleSet": "Hidden"` in `level.pw` |
| Four flat unlit prop materials | `(DoNotEdit)LiveMat_Flat_Red`, `_Gold`, `_Blue`, `_Bone` |
| Eight shaded prop paints that keep their colour whatever the level palette does | `(DoNotEdit)LiveMat_Paint_Blue`, `_Red`, `_Gold`, `_Bone`, `_Gunmetal`, `_Black`, `_Green`, `_White` |
| Enemy set **Marines** | `"enemySet": "Marines"` |
| Enemy set **Programs** | `"enemySet": "Programs"` |
| Themed projectiles, muzzle flashes and deaths for those two sets | nothing: they come with the sets |
| Boltgun mesh and a bolter shot | nothing: they replace the default pistol's mesh and its default sound set |
| Optional (`--gun-entry`): the Boltgun as its own entry in the gun case with its own sound, leaving the default pistol alone | nothing. Built and checked on the desktop; not yet played in a headset |

Nothing a stock level uses is changed: the game's own obstacle sets, enemy sets and materials keep their bytes and their positions, and the kit's objects are appended after them.

`tools/share_level.py` and the app call these features `obstacleSet:Hidden`, `materials:Flat`, `materials:Paint`, `enemySet:Marines` and `enemySet:Programs` in a level's `requires`.

## Using it from the command line

Needs Python 3.12 with the packages in `requirements.txt`, and about 4 GB of free disk space.

```sh
python3.12 -m venv .venv && .venv/bin/pip install -r modkit/requirements.txt

.venv/bin/python modkit/gunkata_modkit.py status  main.2105.com.cloudheadgames.pistolwhip.obb
.venv/bin/python modkit/gunkata_modkit.py build   original/main.2105….obb  out/main.2105….obb  --work work/
.venv/bin/python modkit/gunkata_modkit.py verify  original/main.2105….obb  out/main.2105….obb  --work work/
.venv/bin/python modkit/gunkata_modkit.py sequences original/main.2105….obb  sequences.json
```

The game file is `/sdcard/Android/obb/com.cloudheadgames.pistolwhip/main.2105.com.cloudheadgames.pistolwhip.obb` on the headset. Copy it off with `adb pull`, **keep that copy**, and copy the built file back to the same place with the game closed. The kit itself never talks to a headset and never writes to its input.

Every command prints JSON lines: `{"event": "progress", …}` while it works and one `{"event": "result", "ok": …}` at the end. Exit status 0 is success, 2 a refusal with a `code` (`not_original`, `no_space`, `hash_mismatch`, …), 1 anything else.

- **`status FILE`** hashes the file and says `original`, `patched` (a build in `known_builds.json`, or one described by the JSON beside it) or `unknown`.
- **`build ORIGINAL OUT`** refuses anything but the original 1.6.0.2 file, writes `OUT`, and writes `OUT.json` beside it:

  ```json
  {"format": 1, "tool": "gunkata-modkit", "kit_version": "0.7.0", "kit_source_sha256": "…",
   "game_version": "1.6.0.2",
   "input_sha256": "a82f…", "input_bytes": 1635634376,
   "output_sha256": "57a8…", "output_bytes": 1577828998,
   "options": {"gun_entry": false},
   "features": ["obstacleSet:Hidden", "materials:Flat", "materials:Paint", "enemySet:Marines", "enemySet:Programs"],
   "names": {"obstacle_sets": ["Hidden"], "materials": ["(DoNotEdit)LiveMat_Flat_Red", "…"], "enemy_sets": ["Marines", "Programs"], "guns": []},
   "also": ["themed projectiles, muzzle flashes and deaths for the two enemy sets", "…"]}
  ```

- **`verify ORIGINAL OUT`** checks both files against that JSON, then reloads the patched file from disk and runs the kit's own checks: the archive has the same entries in the same order with only the game data and the sound bank changed; no object of the game is lost; every object that differs is one the kit meant to change; every added object is accounted for.
- **`sequences ORIGINAL OUT.json`** reads the game's enemy sequence definitions out of the original 1.6.0.2 file and writes them as the cache `python3 -m gunkata setup` writes (it runs the same code, `gunkata/sequences.py`). It patches nothing. The desktop app uses it to complete a level shared without game data ([docs/sharing.md](../docs/sharing.md)); the file it writes is the player's own and is not for sharing.

## How it works

The game file is a ZIP. Two entries in it are replaced and everything else is copied byte for byte:

- `assets/bin/Data/data.unity3d`, the Unity data. The kit loads it with UnityPy, clones existing prefabs (the "Rocks" obstacles with their renderers off; the henchman, robot, turret, rider and other enemy prefabs with new meshes on the game's own skeletons; projectiles and ragdolls), builds the new meshes, appends the new sets to the game's tables of obstacle sets, enemy sets, ragdolls and materials, and saves.
- `…/Global.bnk`, the Wwise sound bank. Sixteen synthesised PCM samples are appended and the default pistol's sound objects are pointed at them. No stock sample is overwritten.

The kit's modules are in `kit/`: `pw_modkit.py` (obstacles, materials, sound bank, the ZIP rewrite, the build and verify commands), `pw_marine.py` and `pw_models.py` (the enemy sets and their models), `pw_fx.py` (projectiles, muzzle flashes, deaths), `pw_gun.py` (the gun-case entry), `pw_meshpatch.py` (mesh replacement), and `boltgun.obj`, the Gunkata boltgun exported by `bolter_export.py`.

### Pinned to one game version

The kit parses several of the game's structures by hand, at offsets that hold for 1.6.0.2 and nothing else. So:

- `build` checks the sha256 of the whole game file against the original in `known_builds.json`, then the sha256 of `data.unity3d` and of `Global.bnk` inside it. Any other file is refused before anything is written.
- Every hand-parsed structure is asserted before it is changed, and a failed assertion stops the build.
- When the game updates, the kit will refuse it. It has to be re-derived for the new version; there is no "try anyway" in this interface.

What the source does contain about the game is identification, not content: sha256 hashes of the three files, object IDs, names of the game's prefabs and script classes, byte offsets of fields in those classes, and Wwise event and sample IDs.

### The same input gives the same output

Two runs on the same machine give byte-identical files, whatever the working folder, time zone or Python hash seed: object IDs are allocated in a fixed order, the synthesiser is seeded, the ZIP headers are copied from the original, and nothing records a time or a path. The JSON beside the output has no timestamp either.

The output does depend on the kit's source (`kit_source_sha256` covers `kit/`, including the two pinned model files) and on numpy's arithmetic. The Marine and Program meshes are generated from `kit/pinned_models/imperium.py` and `modelkit.py`, the kit's own frozen copies of the level builder's model code, so editing `gunkata/imperium.py` or `gunkata/modelkit.py` for level art does not change a build. Changing the pinned copies does change the hash of every build made afterwards: `kit/pinned_models/__init__.py` says when and how to update them, and `test_cli.py` fails if they drift from the digest recorded in `known_builds.json`. Builds on another operating system or numpy version may differ in the last bit of a float and so in hash. This is why a build is identified by its JSON and not only by a list of known hashes.

## Going back

The patched file replaces the original on the headset, so going back means putting the original back:

- **With the app:** Settings > "Restore original game". The app saved your original on this computer before it patched, and checks its hash before and after copying.
- **By hand:** close the game and copy your saved original over the patched file, then check it: `adb shell sha256sum` on the headset should print `a82f1951e17e89929762d781673158a106d26b1436929284a360ebb3c9ea2a46`.
- **Without a saved original:** uninstall Pistol Whip and install it again from the store.

Gunkata levels need the kit and will not load correctly on an unpatched game; stock-game builds (`python3 -m gunkata cinematic … --stock`) are unaffected either way. The patch is unofficial and not supported by the game's makers.

## Files

```text
gunkata_modkit.py     the command line described above
known_builds.json     sha256 of the original and of the kit's reference builds (hashes only)
requirements.txt      the Python packages, pinned
kit/                  the patching code
kit/pinned_models/    the model code the meshes are generated from, pinned for reproducible patches
test_cli.py           python3 -m unittest discover -s modkit -p 'test_*.py'; with GUNKATA_ORIGINAL_OBB set it also
                      builds and checks the default build's hash
```

`app/helper/` freezes this folder into the program the app ships (`build.sh`, `gunkata-modkit.spec`).

## Tested, and not

Tested on a desktop: `build` and `verify` on the original 1.6.0.2 file, with and without `--gun-entry`, from source and from the frozen helper; both reproduce the reference builds in `known_builds.json` byte for byte. An earlier build of the kit (enemy sets and effects) was played in a headset. The latest additions and `--gun-entry` have not been.
