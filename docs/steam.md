# Steam (PC VR): where it stands

**Steam is not supported yet.** The desktop app does not patch a Steam copy, and nobody has played a Gunkata level on a PC. What exists is desktop evidence that the kit fits the Steam build, and everything needed for someone with a PC to find out whether it really works.

This page says what is known, what is only believed, and how to help.

## Why it is not just "the same thing on PC"

The mod kit changes the game's own data: it adds enemy sets, materials and obstacle sets to the tables the game reads. To do that it parses several of the game's structures by hand and starts from objects it knows by id. All of that was derived for one build: **Meta Quest, game version 1.6.0.2**, where the data is one file (an OBB) that the kit recognises by its sha256.

The Steam build is another build:

| | Quest | Steam (Windows) |
|---|---|---|
| Game version | 1.6.0.2 | **1.6.0.3** |
| Unity | 2022.3.62f2 | 2022.3.62f2 |
| Scripting backend | IL2CPP | IL2CPP |
| How the data is packaged | one OBB holding `data.unity3d` | a folder of loose files (`sharedassets1.assets`, `level1`, `resources.assets`, ...) |
| Sound bank | `…/GeneratedSoundBanks/Android/English(US)/Global.bnk` in the OBB | `Pistol Whip_Data/StreamingAssets/Audio/GeneratedSoundBanks/Windows/English(US)/Global.bnk` |
| Custom levels | `/sdcard/Android/data/com.cloudheadgames.pistolwhip/files/CustomLevels/zip` | believed: `C:\Users\Public\PistolWhip\Sideloads\zip` (see below) |

So the kit needed to learn a second build, and a second way of delivering a patch (a folder Steam owns, not a file the app copies to a headset).

## What has been done

All of it on a Mac, from a Steam copy of the game downloaded for inspection. **The game cannot run on that Mac. Nothing below has been played.**

1. **A read-only probe**, `tools/probe_game.py`, that writes facts about an installed copy: file names, sizes, sha256 hashes, object counts, and for every object the kit depends on whether an object of the same class and name exists, where, and how large. No game content, nothing personal.
2. **A comparison**, `tools/compare_probe.py`, of the Quest report and the Steam report. The two reports are in `docs/platforms/`, and so is the result, [quest-vs-steam-1.6.0.3.txt](platforms/quest-vs-steam-1.6.0.3.txt).
3. **Build descriptions**, `modkit/kit/platforms/`. Everything the kit knew about the Quest build (file names, object ids, byte offsets, hashes, where the sound bank is) moved out of the code into one description per build. There are two: `quest-1.6.0.2` (supported) and `steam-windows-1.6.0.3` (desktop-verified).
4. **A build for Steam.** `gunkata_modkit.py --platform steam-windows-1.6.0.3 build` reads a Steam game folder and writes the three files that change into a separate folder, with a manifest. `verify` then passes every check the kit runs on a Quest build.
5. **A "loose files" installer**, `modkit/kit/platforms/loose.py`: patch a game folder in place with a backup folder beside it, check every hash, restore. It is tested against a made-up folder and **switched off**: it only runs for a build whose description says "supported", and Steam's says "desktop-verified".

### What the comparison found

Quest 1.6.0.2 against Steam 1.6.0.3:

- `sharedassets1.assets` and `level1`, the two files the kit changes, have the **same number of objects of every class** (45 713 and 17 887), and every one of the 136 objects the kit starts from is there **under the same id**, with the same size. 45 of them (meshes, mostly) are byte for byte the same; the rest differ only in the ids they hold.
- All 49 script classes the kit and the sequence reader depend on exist, each with the **same serialized sizes and the same number of instances**. Those sizes are what the hand-parsed offsets rest on. The enemy sequence database is the same shape.
- What differs: the ids of script classes and shaders (they live in `globalgamemanagers.assets`, which shifted), `resources.assets` (12 objects fewer), and the sound bank's audio (encoded for Windows). The bank has the same structure: version 140, the same 8 188 objects of the same kinds, the pistol events and the sound set the kit patches are present with the same sizes.

Verdict per feature, from the data's shape:

| Feature | Verdict |
|---|---|
| Obstacle set "Hidden" | likely works as is |
| Prop materials (Flat, Paint) | likely works as is |
| Enemy packs (Marines, Programs, your own) | likely works as is |
| Projectiles, muzzle flashes, deaths | likely works as is |
| Bolter sound | likely works as is |
| Boltgun mesh, gun-case entry | likely works as is |

"Likely works as is" means: the same code, with the Steam description, builds and verifies. It does not mean the game loads the result.

### What the Steam build produces

From an untouched Steam 1.6.0.3 folder, base kit plus the two built-in packs:

| File (under the game folder) | Before | After |
|---|---|---|
| `Pistol Whip_Data/sharedassets1.assets` | 87 085 048 bytes | 93 393 136 bytes |
| `Pistol Whip_Data/level1` | 2 850 596 bytes | 2 850 936 bytes |
| `Pistol Whip_Data/StreamingAssets/Audio/GeneratedSoundBanks/Windows/English(US)/Global.bnk` | 39 936 823 bytes | 40 591 803 bytes |

Every other file of the game is left alone, including the `.resS` and `.resource` files beside them. Two builds give the same bytes. `verify` reloads the three files and confirms: no object of the game is lost; the only stock objects that differ are the lists that grow (and the pistol mesh); 7 322 objects are added and each belongs to the base or to one pack; every reference resolves; the result equals an independent rebuild.

## What cannot be known from a Mac

- **Whether the game starts with the patched files.** The patched files are written by the same serializer as on Quest, where the game loads them. On PC they are standalone files rather than entries of a bundle, and no patched standalone file has been loaded by the game yet.
- **Whether the PC game checks its files.** No sign of it was found, but nothing was run.
- **Where the PC game reads custom levels**, for certain. The game's program names a folder `/PistolWhip/Sideloads` with sub-folders `/zip` and `/mix`, a fallback `C:/Users/Public/PistolWhip/Sideloads`, and a method `GetRemixSideloadPathForPC`; the Quest folder name `CustomLevels` does not appear in the PC program at all. So the belief is `C:\Users\Public\PistolWhip\Sideloads\zip`. That is read from names, not from a running game.
- **Whether the PC level loader accepts a Gunkata level as the Quest one does.** The same loader classes are there (`CustomLevelLoader`, `RemixDataJson0p4`, `level.pw`, the sequence and prop dictionaries) and the data they read is the same shape. Whether culling, timing and materials look the same in a PC headset is for a player to say.
- **How it plays.** That is always a headset question.

## How you can help

You need to own Pistol Whip on Steam. Nothing here shares or distributes game files.

### In five minutes: run the probe

This tells us whether your copy is the build described here (Steam updates games; yours may be newer), and where your game keeps custom levels.

1. Install [Python](https://www.python.org/downloads/) 3.9 or newer. On Windows, tick "Add python.exe to PATH".
2. In a terminal: `pip install UnityPy`
3. Download [`tools/probe_game.py`](../tools/probe_game.py) (one file; you do not need the rest of the repository) and run it:

   ```sh
   python probe_game.py
   ```

   It looks for the game in your Steam libraries. If it does not find it: `python probe_game.py --path "D:\SteamLibrary\steamapps\common\Pistol Whip"` (in Steam: right-click the game, Manage, Browse local files).
4. Attach the file it writes, `gunkata-probe.json`, to the [Steam issue](https://github.com/mikecerisano/gunkata/issues).

**What the file contains:** the game's version and Unity version; names and sizes of the game's files and the sha256 of its data files; how many objects of each kind each data file holds; for each object the kit depends on, its id, size and sha256; the structure of the sound bank (counts and ids, no audio); which custom-level folders exist and the names of their sub-folders; from Steam's record of the install, the app id, build id and depot ids.

**What it does not contain:** any game data (no meshes, textures, audio, code or level content); your Steam account id (the field is never read into the report); your user name; any path above the game folder. It is plain text, about 400 kB. Open it before you send it.

**What the probe does not do:** change, create or delete anything in the game folder; copy game files anywhere; use the network.

### In half an hour: try the patch

This is the test that matters, and only someone with a PC and a headset can do it. It is unofficial and at your own risk. Steam can always put your game back (step 6).

1. Clone the repository and install the kit's Python packages (Python 3.12): `pip install -r modkit/requirements.txt`
2. With the game closed, build the patched files into a new folder. The game folder is only read:

   ```sh
   python modkit/gunkata_modkit.py --platform steam-windows-1.6.0.3 build "D:\SteamLibrary\steamapps\common\Pistol Whip" patched --work work
   python modkit/gunkata_modkit.py --platform steam-windows-1.6.0.3 verify "D:\SteamLibrary\steamapps\common\Pistol Whip" patched --work work
   ```

   If `build` says a file "is not the original file of steam-windows-1.6.0.3", your copy is another version: stop, and send the probe report instead.
3. `patched\gunkata-manifest.json` lists three files. **Copy your originals of those three somewhere safe first.** Then copy the three files from `patched\Pistol Whip_Data\…` over the ones in the game folder, keeping the folder layout.
4. Start the game from Steam and look for, in this order:
   - Does it reach the menu? If it crashes or hangs, that is the answer; go to step 6.
   - Play any stock scene. It should play exactly as before, except that the default pistol is a **boltgun** and its shot is a heavier **bolter** sound. Enemies, obstacles and colours of stock scenes must be unchanged.
   - Optional: put a Gunkata level zip (see the [README](../README.md)) in `C:\Users\Public\PistolWhip\Sideloads\zip`, start the game and look under **Remixes → Local**. In the level: do the Marines or Programs appear, in colour, with their own projectiles? Do invisible obstacles still knock you?
5. Tell us what happened in the Steam issue: what you saw at each point, your headset, and the game's log (`Player.log`, under `%USERPROFILE%\AppData\LocalLow\` in the Cloudhead Games folder) if it crashed.
6. **To undo:** copy your three originals back, or in Steam: right-click the game, Properties, Installed Files, **Verify integrity of game files**. Steam re-downloads the three files.

## What happens next

- A report that the patched game starts and stock scenes play unchanged moves the Steam description from "desktop-verified" to "supported". That switches on the in-place installer, which the desktop app can then use: back up, patch, verify, restore.
- A report from another game version means a new description. The probe report is what it is made from: `tools/compare_probe.py quest.json yours.json --draft FILE` fills in every id it can identify.
- The desktop app needs a Windows build and a Steam page in its setup. That work has not started; it waits for the first played report.

No dates. It depends on someone with a PC trying it.

## Open questions

- **Version.** Steam is 1.6.0.3 where Quest is 1.6.0.2. The data the kit touches is the same shape, but the two programs are not the same build, and Steam will update again. Each version needs its own description; the kit refuses files it does not know.
- **Steam's file verification.** "Verify integrity of game files" restores the originals. That is the uninstall route, and it also means a game update or a verification silently removes the patch. The app will have to notice and say so.
- **Anti-tamper.** None found by reading. Unknown until the patched game is started.
- **Custom levels folder.** Believed `C:\Users\Public\PistolWhip\Sideloads\zip`; unconfirmed. Under Proton on Linux that would be inside the game's compatibility prefix.
- **The level loader.** Same classes and same data shapes as on Quest. Unplayed.
- **Other PC stores.** The Meta PC and Viveport copies are different installs. Nothing is known about them; the probe works on any folder you point it at.

## Ownership

The same rule as on Quest: Gunkata works on **your own installed copy** and distributes nothing of the game. On PC that means the app will patch only a copy that Steam installed in a Steam library and that has the hashes of the original files, will keep your originals beside it, and will never download, upload or share game files. The build descriptions in this repository hold hashes, ids, names, sizes and offsets: identification, not content.
