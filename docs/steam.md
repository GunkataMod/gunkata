# Steam (PC VR): supported in the Windows app

The Windows app sets Gunkata up on a Steam copy of Pistol Whip and installs levels into it, the same way it does for a Quest, with no command line: it finds the game in Steam, checks it, sets Gunkata up with one button, installs library levels (with the song fetched from the level's link, and levels that bring their own enemies), removes them, and puts the original files back with one button. On macOS the app works with a Quest only. To make a level of your own on Steam, see "Making your own level on Steam" below.

Steam is a supported platform, and a player has reported that it works. What is and is not established: the kit is built and verified against the real Steam game's files, the whole route has run end to end on Windows in a virtual machine, and a player set the game up with app 0.4.0, installed levels and played them (two levels, *Rebel Run* and *Fall to Darkness*, would not install then: fixed in 0.4.1). What is still wanted is a report from a PC VR headset on those two levels and on how the see-through materials look. What was tested, and how, is below.

## What you need

- Pistol Whip bought on Steam and installed by Steam, **version 1.6.0.3** (Steam build 26254672). Other versions are refused with the reason; Steam keeps the game up to date by itself.
- The Gunkata app for Windows. Nothing else: no Python, no command line.
- A PC VR headset to play on. The app does not need it.

## How it goes

1. Open the app. If it finds both a Quest and the Steam game, it asks once where you play ("Quest headset" / "Steam on this PC"); otherwise it uses the one it finds. If Steam keeps the game somewhere unusual, "Choose folder…" (in Steam: right-click Pistol Whip, Manage, Browse local files).
2. **Set up Gunkata**: one button. Close Pistol Whip first; the app never closes it. It takes a minute or two.
3. **Library**: pick a level, press **Install in Pistol Whip**. Start the game from Steam (the app offers "Start Pistol Whip"); the level is under **Remixes > Local**.

### While Gunkata is set up

- **Play local custom levels only.** Do not play the game's own scenes on a patched game: their scores go to the game's online leaderboards, and a modified game should not post there. To play them, restore the original files first (below), then set Gunkata up again.
- **Remixes needs the mod.io consent once** (next section). Until it is accepted, no local level is listed, Gunkata's included.

### The mod.io screen

The first time you open REMIXES on Steam, the game asks whether you agree to mod.io (the game's mod service) creating an account for you from your Steam display name, avatar and ID, and to Cloudhead Games' EULA and Privacy Policy, with NO THANKS and I AGREE. Local levels are listed only after I AGREE. That choice is between you and the game. The app says this after setup and after your first level, and does nothing about it.

## What the app changes on your PC

| What | Where |
|---|---|
| Three game files, replaced by Gunkata's | `Pistol Whip_Data\sharedassets1.assets`, `Pistol Whip_Data\level1`, `Pistol Whip_Data\StreamingAssets\Audio\GeneratedSoundBanks\Windows\English(US)\Global.bnk` |
| Your originals of those three, saved before anything changes | `Pistol Whip.gunkata-backup\` beside the game folder (never inside it, never overwritten, never deleted by the app) |
| Levels | `%PUBLIC%\PistolWhip\Sideloads\zip\` (the game imports each into `…\Sideloads\mix\<name>\` at its next start and removes the ZIP) |
| The app's own files | `%APPDATA%\Gunkata` |

Every other file of the game is left alone. Each file is replaced in one step (written beside it, then renamed) and hashed afterwards; on any failure the originals go back. Nothing is uploaded or shared, and nothing of the game is downloaded.

## Undoing it

- In the app: Settings, **Restore original game**.
- Or in Steam: right-click Pistol Whip, Properties, Installed Files, **Verify integrity of game files**. Steam puts its own files back. A game update does the same. The app notices and says "Steam restored your game files — set up again".

Your levels stay in the levels folder either way and work again once Gunkata is set up.

## What looks different on Steam

- **See-through scenery: see-through on Steam too; no report yet on how it looks in a PC headset.** A level's own pack may add see-through materials (`glass`, a tinted sheet; `additive`, a glow added to what is behind: the laser walls of *Fall to Darkness*, the blasts and rings of fire of *Rebel Run*). Since app 0.4.1 the Steam build description names their two stock source materials, so the kit builds them on Steam exactly as on Quest: clones of `OvershieldGunDisplay` and `WFX_M_StretchPalet` in `sharedassets1.assets`. Both materials are byte for byte the Quest ones in the Steam files, under the same ids; their shaders (`Unlit/TransparentColor`, `WFX/Additive Alpha8`) have the same properties, keywords, blending, depth and culling, and differ only in being compiled for Direct3D 11 with single-pass instanced stereo (`STEREO_INSTANCING_ON`) where Quest's are Vulkan with multiview. Built and verified against the Steam files; **nobody has looked at them in a PC headset yet**. What to check in a PC headset: the red glass on every obstacle of the *Fall to Darkness* corridor is visible and see-through (the enemies and the corridor show through it, tinted red); the blast glows and rings of fire of *Rebel Run* draw as light added to the scene, not as black or white boxes; the Laser Sword's blade sleeve (the stock `OvershieldGunDisplay` material, which the kit clones on Steam as on Quest) looks as on Quest.
  - **The fallback.** See-through materials are on by default. If they look wrong on PC, turn on Settings > "Draw see-through materials solid" in the app and set Gunkata up again; your levels stay. That passes the kit option `--opaque-see-through` (of `build`, `verify` and `patch`, off by default), which builds each as an **opaque stand-in**: a flat, unlit material of the same name in the same colour, so the level still installs and plays, but a pane is a solid sheet and a glow a solid shape. The record beside the build says so (`"options": {"opaque_see_through": true}`, `"see_through_opaque": N`).
  - History: app 0.4.0 (kit 0.10.0) refused such a level on Steam (`The patcher refused: PackError: the build steam-windows-1.6.0.3 has no see-through prop materials …`); app 0.4.1 builds them see-through, or as opaque stand-ins with Settings > "Draw see-through materials solid".

## Making your own level on Steam

You do not need a Quest to make a level. The AI-assistant workflow in [CLAUDE.md](../CLAUDE.md) covers Steam; the parts that differ are:

- **The game's data** (step 1, route C). The builder needs the game's enemy sequence definitions, read once from your own game. On Steam the mod kit reads them from the game folder, which it only reads: `.venv\Scripts\python modkit\gunkata_modkit.py --platform steam-windows-1.6.0.3 sequences "GAME_FOLDER" local-data\sequences.json` on Windows, or the same with `.venv/bin/python` on a Mac or Linux computer reading a copy of the game folder. It accepts only Steam 1.6.0.3 (or a Gunkata build of it) and gives the same 115 definitions as the Quest file. If the app has already installed a level on the PC, it has read them for you (`sequences\steam-sequences.json` in its data folder).
- **Setting the game up** (step 10). A Gunkata level plays on a game set up with the kit: the app's **Set up Gunkata**, or the kit's `patch` command. A `--stock` build needs no setup.
- **Playing it** (step 11). The first route is the Windows app's **My levels** (app 0.4.3 or newer): **Add a level I built** and choose the ZIP, or have your assistant run `python3 tools/add_to_app.py "local-scenes\Song - World.zip"`; then press **Install**. It takes the same checks as a library level (a Gunkata build needs Gunkata set up; a `--stock` build does not), and the level, song and all, is never uploaded or sent to anyone: it goes only to your game ([app/README.md](../app/README.md), "My levels"). My levels has been tested with the app's stand-ins only, not yet on a real Steam game. The fallback, and the way with an older app: close the game, copy the built ZIP into `%PUBLIC%\PistolWhip\Sideloads\zip\`, start the game. Either way the level is under **Remixes > Local**, after the mod.io screen above.
- **Studying the built-in levels, and the pattern library** (step 1, optional; step 4). `.venv/bin/python -m gunkata study --game-file "GAME_FOLDER"` reads the charts of the 43 built-in levels from the game folder into `local-data/study/charts/`, and `python3 -m gunkata study patterns index` turns them into the passage library step 4 searches for staging to lift ([lessons/figures.md](lessons/figures.md)). The folder is only read; it is checked by sha256 against Steam 1.6.0.3, as `sequences` checks it, a folder Gunkata has set up is read through the originals saved beside it, and anything else is refused. The charts read from Steam are the same as the Quest file's ([study.md](study.md), "How it was checked").
- **What Steam alone cannot do yet.** A level's own enemies are fitted to the game's skeletons, which are read only from the Quest game file, so with Steam alone a level uses the game's enemy sets and the kit's. The rest of the study (the built-in levels' worlds and the measures made on them) and the songs' table are read from the Quest file only; the checks then use the shipped aggregates.
- **What is tested.** The reading of the Steam files is tested on a Mac against a copy of them, and the levels folder in the Windows virtual machine below. Nobody has yet reported playing a level made with the workflow and copied in by hand in a PC headset; reports are welcome.

## Ownership

The app works only on a copy Steam installed in a Steam library and finished installing: Steam's install record for the game (app 1079800) beside the folder, the game's own program and Steam's part of it (`steam_api64.dll`), and the three files matching the 1.6.0.3 originals or a Gunkata build. Of Steam's record it keeps four fields (app id, install folder, build id, install state). It never keeps, stores, logs or shows your Steam account name or id. It distributes nothing of the game.

## What was tested, and how

**The kit on the real Steam build** (on a Mac, from a Steam copy of the files): the patch builds and verifies, byte for byte the same each time; the enemy movements read from the Steam files are the same 115 definitions as the Quest 1.6.0.2 file, so a level charted on either plays on both; the study's charts read from the Steam files are the same 153 charts as the Quest file's, beat for beat (`tests/test_study_patterns.py` with `GUNKATA_STEAM_FOLDER`); the in-place installer backs up, patches, restores and refuses what it should (`modkit/test_*.py`, `tests/test_platforms.py`).

**The game on Windows**: a Windows 11 virtual machine with the real Steam game installed and signed in, and a scripted virtual headset and controllers. The patched game boots, plays stock scenes, and lists and runs a custom level from the Sideloads folder. The game showed the mod.io screen the first time REMIXES was opened.

**The app**: its Steam logic is tested against a made-up Steam library (every state on the Setup page, setup and restore cut off and finished, Steam restoring the files, another version, the game running, installing and removing levels, levels with their own enemies) and against the real Steam files through the frozen helper; it type-checks for Windows. The installed Windows app has also been run end to end on that virtual machine against the real Steam game; that run found two failures of setup the tests on fakes had not ("For developers" below), since fixed in the kit.

**The kit 0.10.0 default and the two levels with see-through materials** (2026-12-02, on a Mac, from a Steam 1.6.0.3 copy of the files, only read): `build` and `verify` (deep check included) of the default with the Rebel Run and Fall to Darkness packs pass: the six kit guns with the moving hammers and cylinder, the Laser Sword with its own sound set, the enemy packs, and five see-through materials, first as opaque stand-ins (a first fix, not released) and, since the Steam description names their sources, as real see-through clones that `verify` compares field by field with the Steam files' own materials; with `--opaque-see-through` the five stand-ins again. `patch` of a copy of the game folder with the same packs passes both ways, and `restore` puts the originals back. The Steam default build (no see-through packs) is byte for byte the same files as before (`sharedassets1.assets` `d6bcfcb0…`, `level1` `ecec0181…`, `Global.bnk` `a321a4e8…`). Before the first fix the same build stopped with the player's error. Every level's own pack is checked on both platforms by `modkit/test_level_packs.py` (built and verified when the game files are present).

**Still wanted**: more reports from PC VR headsets. A player has reported that Gunkata works on Steam, but nobody has yet told us how the see-through materials look there, or gone through every new gun. Reports are welcome as issues on the repository, with the game's log if something went wrong: `%USERPROFILE%\AppData\LocalLow\Cloudhead Games, Ltd_\Pistol Whip\Player.log`.

## For developers

- The build description is `modkit/kit/platforms/steam_windows_1_6_0_3.py` (status "supported"; kit 0.10.0 still carries its `experimental` flag, which the app shows as a line on the Setup page: both go with the next app release); the in-place installer is `modkit/kit/platforms/loose.py`. The helper commands, all with `--platform steam-windows-1.6.0.3`: `status GAME_DIR`, `patch GAME_DIR --work DIR [--packs …] [--legacy-pistol-swap] [--opaque-see-through]`, `restore GAME_DIR`, `sequences GAME_DIR OUT`.
- The app's side is `app/core/src/steam.rs` and `app/core/src/target.rs`; `app/README.md`, "Steam on this PC", has the details and the tests.
- `tools/probe_game.py` and `tools/compare_probe.py` still describe any copy of the game you point them at. A new game version needs a new description, made from a probe report (`tools/compare_probe.py quest.json yours.json --draft FILE`). The Meta PC and Viveport copies are not supported.
- **Never require float data to be byte-identical across machines, and close every handle before replacing a file.** Both failed one-click setup on the first run on Windows; unit tests on fakes found neither. [modkit/README.md](../modkit/README.md) has the rules ("The same input gives the same output", and the rules of "A game folder"), and [app/RELEASING.md](../app/RELEASING.md) the end-to-end run that found them ("Before a release that touches setup").
- Under Proton on Linux the levels folder would be inside the game's compatibility prefix; the app does not offer Steam there.
