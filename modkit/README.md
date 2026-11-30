# The mod kit

Gunkata levels use things Pistol Whip does not ship. The mod kit adds them to **your own copy** of the game's data file. It is for Pistol Whip on Quest, version **1.6.0.2**, and, **experimentally**, Steam 1.6.0.3 on Windows (seen to run in a Windows VM, not yet played in a headset): see "Other builds of the game" below and [docs/steam.md](../docs/steam.md).

This folder is source code and data of our own. It contains no game files, no patched files, and no audio or meshes taken from the game. Everything derived from the game is produced on your computer, from your file, when you run it. The enemies it adds come from **asset packs**: folders of plain data (our own geometry, colours and options) in `packs/`. The guns' sounds are synthesised and their icons drawn from their models.

A build is the **base kit** plus a set of packs. The base is what the kit's code does. A pack is data the kit reads and applies, so a new enemy set needs a pack and no new kit. [docs/packs.md](../docs/packs.md) is the pack format.

The desktop app in `app/` carries this kit as a frozen helper and does the whole job: backup, patch, copy and verify in its setup step ("Patch my game"), restore from its Settings. The command line below is the same code.

## What it adds

| What | Where it comes from | How a level uses it |
|---|---|---|
| Obstacle set **Hidden**: obstacles that still collide and rise but draw nothing, so a prop can stand in for them | base | `"obstacleSet": "Hidden"` in `level.pw` |
| Four flat unlit prop materials | base | `(DoNotEdit)LiveMat_Flat_Red`, `_Gold`, `_Blue`, `_Bone` |
| Eight shaded prop paints that keep their colour whatever the level palette does | base | `(DoNotEdit)LiveMat_Paint_Blue`, `_Red`, `_Gold`, `_Bone`, `_Gunmetal`, `_Black`, `_Green`, `_White` |
| The kit's guns, **Boltgun** and **Magnum**, at the end of the pistols in the gun case, each with its own sound and icon; the default pistol stays the game's own, mesh and sound | base, the default since 0.9.0 | nothing: the player picks a gun in the gun case. Built and checked on the desktop; **not yet played in a headset** ("The guns" below) |
| `--legacy-pistol-swap`: the boltgun mesh and the bolter shot on the default pistol, no gun added to the case | base, instead of the row above | nothing. What every build before 0.9.0 did: the build players installed, reproduced byte for byte so it can be recognised and replaced |
| Enemy set **Marines**, with its projectiles, muzzle flash and deaths | pack `gunkata.marines` (`packs/marines/`) | `"enemySet": "Marines"` |
| Enemy set **Programs**, with its projectiles, muzzle flash and deaths | pack `gunkata.programs` (`packs/programs/`) | `"enemySet": "Programs"` |
| Any other enemy set or prop material | a pack you name with `--packs`: a level's own, made with `python3 -m gunkata pack` ([docs/packs.md](../docs/packs.md), "Making your own enemies"), which the desktop app adds when it sends the level | the names in its `provides` |

Why the base is code and not a pack: "Hidden" is a mechanism (clones of stock obstacles with their renderers off), the twelve prop materials are used by every Gunkata level and sit before everything else, and the guns grow stock objects (the gun database, the default-sound table) and the sound bank, which a pack may not do. Packs only add.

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
.venv/bin/python modkit/gunkata_modkit.py build   original/main.2105….obb  out/main.2105….obb  --work work/ --legacy-pistol-swap
.venv/bin/python modkit/gunkata_modkit.py guns
.venv/bin/python modkit/gunkata_modkit.py packs validate modkit/examples/sentinels
.venv/bin/python modkit/gunkata_modkit.py packs list out/main.2105….obb
.venv/bin/python modkit/gunkata_modkit.py sequences original/main.2105….obb  sequences.json

# Steam (experimental): a game folder, patched in place with the originals saved beside it
.venv/bin/python modkit/gunkata_modkit.py --platform steam-windows-1.6.0.3 status  "D:/SteamLibrary/steamapps/common/Pistol Whip"
.venv/bin/python modkit/gunkata_modkit.py --platform steam-windows-1.6.0.3 patch   "D:/SteamLibrary/steamapps/common/Pistol Whip" --work work/
.venv/bin/python modkit/gunkata_modkit.py --platform steam-windows-1.6.0.3 restore "D:/SteamLibrary/steamapps/common/Pistol Whip"
```

The game file is `/sdcard/Android/obb/com.cloudheadgames.pistolwhip/main.2105.com.cloudheadgames.pistolwhip.obb` on the headset. Copy it off with `adb pull`, **keep that copy**, and copy the built file back to the same place with the game closed. The kit itself never talks to a headset and never writes to its input.

Every command prints JSON lines: `{"event": "progress", …}` while it works and one `{"event": "result", "ok": …}` at the end. Exit status 0 is success, 2 a refusal with a `code` (`not_original`, `no_space`, `hash_mismatch`, …), 1 anything else.

- **`status FILE`** hashes the file and says `original`, `patched` (a build in `known_builds.json`, or one described by the JSON beside it) or `unknown`. For a Gunkata build it adds `kit_version`, `gun_layout` (`gun-case`, `pistol-swap` or `gun-entry`) and `older`: true for a build made by a kit older than this one or without the gun case, which is what the app offers to update.
- **`build ORIGINAL OUT [--packs PACK …] [--legacy-pistol-swap]`** refuses anything but the original 1.6.0.2 file, reads and checks the packs before it writes anything, writes `OUT`, and writes `OUT.json` beside it:

  ```json
  {"format": 1, "tool": "gunkata-modkit", "kit_version": "0.9.0", "kit_source_sha256": "…",
   "game_version": "1.6.0.2",
   "input_sha256": "a82f…", "input_bytes": 1635634376,
   "output_sha256": "d633…", "output_bytes": …,
   "options": {"gun_entry": false, "gun_case": true},
   "base": {"kit_version": "0.9.0", "features": ["obstacleSet:Hidden", "materials:Flat", "materials:Paint"]},
   "packs": [{"id": "gunkata.marines", "version": "1.0.0", "sha256": "7ad5…", "name": "Marines", "provides": {"enemy_sets": ["Marines"], "prop_materials": []}},
             {"id": "gunkata.programs", "version": "1.0.0", "sha256": "2cdc…", "name": "Programs", "provides": {"enemy_sets": ["Programs"], "prop_materials": []}}],
   "build_key": "…",
   "features": ["obstacleSet:Hidden", "materials:Flat", "materials:Paint", "enemySet:Marines", "enemySet:Programs"],
   "names": {"obstacle_sets": ["Hidden"], "materials": ["(DoNotEdit)LiveMat_Flat_Red", "…"], "enemy_sets": ["Marines", "Programs"], "guns": ["Boltgun", "Magnum"]},
   "also": ["themed projectiles, muzzle flashes and deaths for the enemy sets of gunkata.marines", "…"],
   "gun_layout": "gun-case"}
  ```

  With `--legacy-pistol-swap` the record has `"options": {"gun_entry": false, "legacy_pistol_swap": true}`, `"guns": []` and `"gun_layout": "pistol-swap"`. A record written by a kit before 0.9.0 has `"options": {"gun_entry": false}` alone: a pistol swap. `--gun-case` and `--gun-entry` are still accepted and build the default.

  A `PACK` is a folder, a zip, `builtin` (the kit's own packs, all of them) or `builtin:marines`. Without `--packs` the build takes the kit's own packs; `--packs` with nothing after it builds the base alone. A pack that is malformed, over a limit, or in conflict with another one stops the build with `bad_pack` or `pack_conflict` and nothing is written.

- **`verify ORIGINAL OUT [--packs PACK …]`** checks both files against that JSON and the packs against the ones it records (`packs_mismatch` otherwise), then reloads the patched file from disk and runs the kit's own checks: the archive has the same entries in the same order with only the game data and the sound bank changed; no object of the game is lost; the only stock objects that differ are the lists that grow (the gun database and the default-sound table among them; with `--legacy-pistol-swap` the pistol mesh instead); the file equals an independent rebuild from the original and the packs, object for object; every added object is accounted to the base or to one pack. When the packs include the kit's own two, it also runs the deep check: the checks the kit had before packs, which regenerate every mesh of the kit's own packs from the model code and compare (a level's own packs beside them are checked by the pack checks).
- **`packs validate PACK …`** reads and checks packs. It needs no game file.
- **`packs list OUT`** (or `OUT.json`) gives the base version and each pack's id, version and sha256. With `--sha256 HASH` it also says whether the JSON describes the file with that hash.
- **`packs key [--packs PACK …] [--legacy-pistol-swap]`** gives the build key those packs would have, without building.
- **`guns`** prints the kit's gun list and which build has which guns. It needs no game file.
- **`version`** names the kit (`kit_version`, `source_sha256`), the default build's hash (`default_build`), `gun_layout` and every build of the game it has a description for (`platforms`: id, status, experimental).
- **`packs bases`** prints the allow-list a pack chooses from.
- **`sequences ORIGINAL OUT.json`** reads the game's enemy sequence definitions out of the original 1.6.0.2 file and writes them as the cache `python3 -m gunkata setup` writes (it runs the same code, `gunkata/sequences.py`). It patches nothing. The desktop app uses it to complete a level shared without game data ([docs/sharing.md](../docs/sharing.md)); the file it writes is the player's own and is not for sharing.

### A game folder (Steam, experimental): status, patch, restore

With `--platform steam-windows-1.6.0.3` three commands work on the game folder itself (`<Steam library>/steamapps/common/Pistol Whip/`). The app calls them; they print the same JSON lines.

- **`status GAME_FOLDER`** hashes the four files the description names and says `state`: `original`, `patched` (a Gunkata build: the one recorded in the backup's `installed.json`, or one of `folder_builds` in `known_builds.json` with an intact backup), `unknown` or `missing`. With it: `files` (each file's sha256), `backup` (`folder`, `present`, `intact`, `files`), `game_running` (true or false on Windows, null where it cannot tell), `can_restore`, and for a build `kit_version`, `build_key`, `packs`, `features`, `options`, `gun_layout`, `older`.
- **`patch GAME_FOLDER --work DIR [--packs PACK …] [--legacy-pistol-swap]`** builds the patch into `DIR/gunkata-staged`, verifies it (deep check included), saves the originals beside the game folder in `Pistol Whip.gunkata-backup/`, then replaces the files and answers with the `status` of the folder after it (`previous` is what was there before). A folder that already holds a Gunkata build is updated: the build reads the originals from the backup.
- **`restore GAME_FOLDER`** puts every saved original back, checks each against the description and answers with the `status` after it (`restored`: the files put back). The backup stays.

The rules (`kit/platforms/loose.py`, `test_steam.py`):

- A folder is patched only when every file to be replaced is the **original 1.6.0.3 file** (by sha256), or a **Gunkata build whose original is in an intact backup**. Anything else (a Steam update, a file changed by hand, a build without its backup) is refused with `not_original` before anything is written, and the answer is Steam's "Verify integrity of game files".
- The **backup is written and hashed before any game file changes**. It is never overwritten and never deleted by the tool; a saved file that no longer has its recorded hash stops patch and restore with `backup_damaged` and is not touched either.
- Each file is replaced **atomically**: copied to a temporary name beside it and renamed over it. After replacing, every file is hashed again; on any failure the originals are put back before the error is reported.
- **While `Pistol Whip.exe` runs**, patch and restore refuse with `game_running`. The caller checks first (the app does); the kit checks again on Windows (the task list). On Windows a file the game holds open cannot be replaced anyway, and the originals are then put back.
- The work folder may not be inside the game folder (`bad_work`). Paths may not leave the game folder and may not go through links.

## How it works

The game file is a ZIP. Two entries in it are replaced and everything else is copied byte for byte:

- `assets/bin/Data/data.unity3d`, the Unity data. The kit loads it with UnityPy, clones existing prefabs (the "Rocks" obstacles with their renderers off; for each pack the henchman, robot, turret, rider and other enemy prefabs it names, with the pack's meshes on the game's own skeletons; projectiles and ragdolls), builds the new meshes, appends the new sets to the game's tables of obstacle sets, enemy sets, ragdolls and materials, and saves.
- `…/Global.bnk`, the Wwise sound bank. Each of the kit's guns gets sixteen synthesised PCM samples and a branch of its own under the pistol switch; the default pistol's sound objects are left alone. (With `--legacy-pistol-swap` the default pistol's sound objects are pointed at the bolter samples instead.) No stock sample is overwritten.

The kit's modules are in `kit/`: `platforms/` (the build descriptions), `pw_modkit.py` (obstacles, materials, sound bank, the ZIP rewrite, the build and verify commands), `packs.py` (the one reader of asset packs: strict, data only), `pack_bases.py` (the allow-list of stock objects a pack may build on), `pw_packs.py` (applies packs: the one path that adds enemy sets), `pw_marine.py` and `pw_fx.py` (the cloning machinery that path uses: prefab clones, script layouts, projectiles, flashes, deaths), `pw_gun.py` (the gun list, the gun-case entries, their sound sets and the Magnum's synthesiser), `pw_meshpatch.py` (mesh replacement), and the two gun meshes: `boltgun.obj`, the Gunkata boltgun exported by `bolter_export.py`, and `magnum.obj`, written by `magnum_export.py`. `pw_marine.py`, `pw_models.py` and `kit/pinned_models/` also hold the model code the kit's own two packs were generated from; a build does not run it.

### Packs are applied in one order

Whatever order packs are named in, the kit's own are applied first and together, then every other pack in the order of its id, each in one block of object ids of its own. So one set of packs gives one file, and adding a pack moves nothing that was there: every object of the smaller build is in the larger one with the same id and bytes, apart from the game's lists that grow and the kit's guns, which are written after every pack and so move up by the pack's block. (Measured on the pre-0.9 build: with the example pack as well, it kept 128 509 of its 128 511 objects byte for byte and gained 519.)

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
| `steam-windows-1.6.0.3` | supported (experimental) | `status`, `patch` and `restore` work on the game folder in place (above). `build GAME_FOLDER OUT_FOLDER` still writes the three files that change, with `gunkata-manifest.json` (each file's sha256 and size before and after), into a folder outside it, and `verify` checks them. A patched game was seen to boot, list and run a custom level in a Windows VM; **not yet played in a headset**. |

When a build starts, every object the description names is looked up again in the player's file **by class and name** (a mesh or material by its own name, a component by the name of its GameObject, its script and its size). Where a name is unique, the recorded id has to be the object found; where several objects share a name, the recorded id has to be one of them. A disagreement stops the build before anything is changed.

A PC build is a folder Steam owns, so a patch has to replace files in place. `kit/platforms/loose.py` does that with a backup folder beside the game folder, hashes before and after, and a restore; it runs only for a description of that kind whose status is "supported" (the Steam one, marked experimental, since 0.9.0).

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

## The guns

The owner's decision: **guns belong in the gun case**, "the bolter and Magnum need to be at the end of the briefcase". Since kit 0.9.0 that is the default build for everyone, on Quest and Steam: the default pistol is the game's own again (mesh and sound), and the Boltgun and the Magnum are entries of their own that the player picks, each with its own sound and icon. Desktop-verified; nothing of it has been played in a headset yet. `--legacy-pistol-swap` builds what 0.7 and 0.8 built by default, the boltgun on the default pistol, so the builds players installed can be reproduced and recognised.

**What changes for players** (0.8 to 0.9): *Boltgun and Magnum are now in the gun case; the default pistol is stock again; patch once more to get them.* Every level starts with the gun the player has selected, the stock pistol unless they pick another. Levels are unaffected: no level names a gun, and the features a level can require are the same.

| Gun | In the case as | Model | Sound | Icon | Muzzle |
|---|---|---|---|---|---|
| Boltgun | "Boltgun", key `gun_boltgun`, pistol 23 | `kit/boltgun.obj`: the boltgun the pre-0.9 builds put on the pistol, 0.28 m | the bolter shot of those builds, as sound set SFX_07 | its own, drawn from its OBJ | where the default pistol has it (6 cm short of the barrel end) |
| Magnum | "Magnum", key `gun_magnum`, pistol 24 | `kit/magnum.obj`: a big front-heavy scoped sidearm of our own design, 0.27 m (1.33 times the stock pistol), 440 triangles (`kit/magnum_export.py`): a long slab of an upper, a deep frame block under the barrel, a hand guard that closes a loop from that block to the foot of the grip, a boxy sight built onto the rear of the upper | its own three-part report (crack, low thump, short tail), synthesised in `kit/pw_gun.py`, as sound set SFX_08 | its own, drawn from its OBJ | moved to its own barrel end, 4.6 cm in front of the stock pistol's, on the stock barrel axis |

`python modkit/tools/preview_gun.py OUT_FOLDER [--game ORIGINAL.obb]` draws every gun from its OBJ with the kit's rasteriser: side on as in the case, from the player's eye, from above, and one sheet of all of them at one scale with the hand, the stock muzzle and the ammunition counter marked (with `--game`, the stock pistol's silhouette too, read from your own file), and each gun side on as a black shape.

**A gun's colours are the player's gun skin, not the mesh's.** Guns do not get the tint treatment enemies get: they have one real material (`GunMat`) with a frame tint, a base tint and a pattern texture, all set by the skin chosen in the case. A mesh only says which faces take which, through its uv: uv (0, 1) is the frame tint (nine tenths of the default pistol), any other uv takes the base tint through the pattern. The Boltgun is nearly all frame zone with small pattern accents. The Magnum puts its upper, frame block, hand guard and lenses in the pattern zone and its grip, sight housing and magazine in the frame zone, so a two-colour skin gives it two finishes; under a plain skin it is one colour. The pictures draw it as it is meant to be worn, light steel over a dark frame. Nothing on a gun glows by itself: the glow near the sight is the game's own ammunition counter.

### How a gun gets into the case

The gun case is filled from thirteen `GunSkinDatabase` objects, in order; the last is "Fantasy Pack". Each holds a list of `GunSkinUnlockData` objects (the key the save file uses, the title, the gun type, the prefab the player holds, the prefab the case displays, a default skin, an optional sprite) and the serialized lists the case actually reads (`guns`, `unlockData`). For each gun of the list the kit adds, in one block of new object ids:

- a mesh: the default pistol's mesh object with the gun's OBJ in it, on the pistol's four bones (the `magazine` group on the magazine bone, so it drops on a reload; everything else on the body);
- a copy of "Player Gun (Glock 22)" (124 objects, 24 scripts) and of "Display Glock (Inert)" (15 objects) under the gun's names. Only the mesh and bounds of the renderer differ, and, where the gun gives a muzzle point, the position of the two muzzle nodes (`BulletSpawn`, `TrueMuzzle`). So the gun handles, reloads and aims as the default pistol does;
- an icon: a `Texture2D` "Gunkata_Icon_NAME" (256 × 256 RGBA32, pixels inline, no stream file) and a `Sprite` of it built like the default pistol's icon sprite. It is drawn from the gun's OBJ in the stock icons' flat style: a white side-on silhouette, muzzle to the right, on an opaque dark square (the two grey levels of the stock icons, nothing else of theirs);
- a `GunSkinUnlockData` copied from the default pistol's: type Pistol, not unlockable (so it shows unlocked, as 59 of the 61 stock guns), tied to no achievement, the default pistol's default skin, its own icon.

It then grows two stock objects: the last database gets the gun after its last gun (no stock gun changes its place in any list), and `GunParameters.defaultGunSounds` gets "this gun starts on this sound set". With 22 stock pistols and six to a page, the Boltgun is pistol 23 (page 4, slot 5) and the Magnum pistol 24 (page 4, slot 6).

The sound: both hands' shot events go to one switch container, which picks a branch by the state of `PlayerWeaponSoundSet`. Six branches exist (SFX_01 to SFX_06), each some stock gun's default. The container also names SFX_07 to SFX_24 with no branch behind them. For each gun the kit creates one: a copy of the 47 items of the SFX_01 branch under new ids, playing sixteen new PCM samples (one trigger, five kicks, five booms, five tails: the game's own layering, 20 ms and 100 ms apart). The Boltgun takes SFX_07 and the Magnum SFX_08. Nothing a stock gun plays is changed.

The selected gun is a saved choice keyed by the gun's key; no level names a gun.

**What a gun-case entry is, read from the game's data and code** (`GunCase.PopulateFromGunDatabase`, `GunCategoryDisplays`, `DisplayGun`, `GunSkinManager.GetUnlockableTooltipInfo`, `UnlockableDisplay.ConfigureAsGunIcon`, `PlayerGunManager.SetGun`, in the Quest build's code):

- **Order.** The case walks the thirteen databases in order and their `guns` lists in order, and groups the guns by `GunType` (Pistol, Revolver, Burstfire, Boomstick, Brawler, Musical), six to a page. A kit gun is appended after the last gun of the last database, so it is the last of its type: the Boltgun is pistol 23 (page 4, slot 5) and the Magnum pistol 24 (page 4, slot 6). They are not after the revolvers or the melee weapons: a gun's type decides how it handles, and both are pistols.
- **Unlock state.** `DisplayGun.Start` shows a gun unlocked when `isUnlockableGun` is 0; the save holds no entry for a gun nobody has unlocked or selected. There is no DLC or progression check in the data: the databases carry no entitlement, and the game's only entitlement check is for the game itself. 59 of the 61 stock guns are not unlockable; ours are the same, and tied to no achievement.
- **Name.** The case's tooltip shows `customizationTitle` ("Boltgun", "Magnum") with no achievement line.
- **Preview.** The case shows an instance of the gun's display prefab ("Display Boltgun (Inert)"), which carries the gun's own mesh, painted with its default skin.
- **Icon.** `unlockableSprite` is shown only by the board that lists what an achievement just unlocked (`QueuedUnlocksUIController` → `UnlockableDisplay.ConfigureAsGunIcon`); the case itself shows the 3D display. 16 of the 61 stock guns carry one (the older pistols: `PW_Icons_BackGround_*`, 205 px cells of a 2048 atlas), 45 none. Ours carry their own, so they are complete where any stock pistol is, although that board will not list them (no achievement unlocks them).
- **Skin.** Selecting a gun applies the player's chosen skin through the frame and base tints and the pattern; the mesh only says which faces take which (uv (0, 1) frame, anything else base through the pattern).
- **Sound.** On every gun change the game sets `PlayerWeaponSoundSet` to the new gun's own saved or default state (`PlayerGunManager.SetGun` → `SetGunSound`). So picking the Boltgun sets SFX_07 and picking the stock pistol again sets its own SFX_01. The kit never changes a stock gun's row of `defaultGunSounds` and never changes a stock sound object: `verify` checks that every stock HIRC item is byte-identical and SFX_01 untouched. (Before 0.9.0 the default build pointed SFX_01's sound objects at the bolter samples; the 0.9.0 default leaves them stock.)

### The Magnum's shot

Synthesised from nothing but arithmetic (`synth_magnum`, seeded, numpy only): the boom layer is the crack (a sub-millisecond pulse, a broadband burst gone in 5 ms, a 500 to 2600 Hz bark, four quiet inharmonic steel partials), the kick layer the thump (150 to 50 Hz with a strong second harmonic), the tail layer one slap and a 60 ms wash. Five takes of each. Numbers, with the bolter (the one kit sound that has been played) beside them:

| | Magnum | Bolter |
|---|---|---|
| Whole shot, from the trigger | 0.34 s | 0.35 s |
| Peak of each sample (trigger / kick / boom / tail), full scale 1.0 | 0.70 / 0.72 / 0.92 / 0.30 | 0.70 / 0.71 / 0.92 / 0.30 |
| Level of the layers summed as the game times them, five takes | −10.9 to −12.2 dBFS RMS | −11.0 to −12.5 dBFS RMS |
| The same, A-weighted | −16.3 to −17.5 dB | −15.7 to −17.1 dB |
| Spectral centroid | 1.0 to 1.3 kHz | 1.9 to 2.5 kHz |

No sample clips, none has DC, each ends in silence, and `verify` checks all of that on the file. The stock pistol's own samples are Wwise Vorbis and were not decoded here, so "as loud as the stock shot" rests on the bolter having the stock samples' places and levels, not on a measurement of the stock shot. Nobody has listened to the Magnum: the synthesis was judged by numbers only.

### Adding a gun

1. Model it in the default pistol's mesh space (metres, +Z muzzle, +Y up; `kit/magnum_export.py` is the worked example and says where the hand, the barrel axis and the ammunition counter are). Keep it under 2.2 cm from the centre line, or it reaches the HUD beside the gun. Write the OBJ beside the kit's modules with groups `body`, `magazine`, `lumen`.
2. Append an entry to `GUNS` in `kit/pw_gun.py`: the next `slot`, a new `key`, names, the OBJ, the muzzle point, the icon (`'render'`: its own, drawn from the OBJ; `'pistol'` or `None` are also understood), and a sound: a `PlayerWeaponSoundSet` state with no branch, a node id for it (the switch's parameter list has one spare, 558452882; after that the kit would have to add a parameter entry, which it does not do yet), and a synthesiser registered in `SYNTHS`.
3. Add the OBJ to `KIT_SOURCES` in `gunkata_modkit.py`, to the frozen helper's data files (`app/helper/gunkata-modkit.spec`) and to the OBJ checks of `app/helper/build.sh` and `build.ps1`.
4. `python modkit/tools/preview_gun.py OUT` and look at it. Build (the default), run `verify`, and record the new hashes in `known_builds.json`: `reference_builds.default` and `by_packs`, a `files` entry for the new default with its `kit_version` and `gun_layout`, and for Steam a `folder_builds` entry. Raise `KIT_VERSION`: a player's build without the new gun is then `older` and the app offers the update. `test_guns.py` checks the list, the fit in the hand, the icons and the hashes.

A gun's object ids and sound-bank ids depend on its `slot` alone, so adding a gun moves nothing of the guns before it. A gun is always a Pistol: the gun type is an enum in the game's code.

### What a headset has to settle

None of this can be decided on a desk:

- **New sound-bank items.** The played 0.7/0.8 build (now `--legacy-pistol-swap`) only repointed existing sound objects; the 0.9.0 default adds 47 items per gun and children to the pistol switch. If the engine rejects the bank, all sound effects may be missing.
- **The state entry of SFX_08.** For SFX_07 the switch already named a node; for SFX_08 the kit writes the node into an empty state entry. One more kind of edit than the Boltgun needs.
- **SFX_07 and SFX_08 are not free states.** They are the default sounds of two melee weapons and the selectable "Gun Sound 07" and "08". Anything that fires a pistol shot in those states now plays the bolter or the Magnum where the game was silent.
- **Choosing another sound.** A pistol may select six sounds. Once another is chosen for a kit gun, its own cannot be picked again in the case.
- **An existing save** has no record of the new keys. Expected to be cosmetic (no "new" marker).
- **The cloned player prefab.** Its 24 scripts are the default pistol's with same-prefab references remapped by a pinned scan, not field by field.
- **The Magnum's moved muzzle points.** The Boltgun's are where the pistol's are; the Magnum's are 4.6 cm further forward. Whether shots, flash and aim still line up is seen only in the headset.
- **The icons.** A `Texture2D` and `Sprite` of the kit's own are new kinds of object for the kit (written with the stock types' layouts and read back on the desktop). The achievement board that shows such a sprite will not list our guns, so they may never be seen.
- **Skins** on a kit gun, and other menus that list guns.
- **The model in the hand:** size, whether the sight housing is in the way, whether the ammunition counter behind the upper is clear, how the hand guard sits round the controller, and what the two colour zones look like under real skins.

### Older builds and the update

`known_builds.json` lists every build players may have installed, each with its `kit_version` and `gun_layout`; `reference_builds.legacy_pistol_swap` holds the hashes `--legacy-pistol-swap` reproduces (checked for the default, the Ring Assault level's Covenant pack and both Sentinels packs). `status`, `packs list` and the Steam `status` say `older: true` for any build made by a kit before 0.9.0 or without the gun case. **Everyone repatches once**: the app offers it, builds the new default with the same packs, and copies it as it does any build. A player who wants the boltgun on the default pistol back can still build `--legacy-pistol-swap` by hand.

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
                      make_sentinels.py (the example pack), preview_pack.py (draw a pack without a game file),
                      preview_gun.py (draw the kit's guns)
test_cli.py           python3 -m unittest discover -s modkit -p 'test_*.py'. test_packs.py breaks a good pack in every
test_packs.py         way the format forbids and needs no game file. With GUNKATA_ORIGINAL_OBB set, test_cli.py also
test_guns.py          builds: the default build's hash, and the base with the example pack, built and verified;
test_steam.py         test_guns.py checks the gun list, the fit of each gun in the hand, the icons and the Magnum's shot,
                      and with the game file builds the default (the gun case) and --legacy-pistol-swap to their hashes
                      and verifies the gun case; test_steam.py checks status, patch and restore of a game folder and
                      their safety rules on a made-up folder
```

`app/helper/` freezes this folder into the program the app ships (`build.sh`, `gunkata-modkit.spec`). The frozen helper carries `packs/` as data and the modules `packs`, `pack_bases` and `pw_packs` (`build.sh` checks that it does; without the folder `build` stops with `missing_builtin_packs`). Packs add no dependency: the reader needs numpy and the standard library.

## Tested, and not

Tested on a desktop, from source (kit 0.9.0): the default build (the gun case) on the original 1.6.0.2 file builds to `reference_builds.default` three times over and passes `verify`, the deep check included; so does the default with the Ring Assault level's Covenant pack. The base alone, each built-in pack alone, the example pack alone and with the built-in packs build to the hashes in `reference_builds.by_packs`. `--legacy-pistol-swap` reproduces, byte for byte, the builds players installed before 0.9.0: the old default `57a87be0…`, and the old default with the Covenant pack, with the Sentinels test level's pack and with the example pack (`reference_builds.legacy_pistol_swap`). For `steam-windows-1.6.0.3` the default builds and verifies into an output folder, and on a copy of the Steam files `status`, `patch` (the old build, then the update to the default from the saved originals) and `restore` give the files and hashes recorded in `folder_builds` and put the originals back.

The frozen helper (`app/helper/build.sh`) carries the packs, both gun models and the build descriptions, and gives the same bytes: its default build is `reference_builds.default`, and with `--legacy-pistol-swap` it gives `57a87be0…`.

Not tested in a headset: the gun case (the Boltgun and the Magnum as guns of their own, their sounds, their icons, their place in the case), the base alone, a single pack, and any build with a third pack. The 0.7 and 0.8 default (`--legacy-pistol-swap` now) is the only build that has been played on Quest. Steam has been run in a Windows VM, not played in a headset. Nobody has heard the Magnum's shot or held the Magnum.
