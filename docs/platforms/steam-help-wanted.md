<!-- Text of the GitHub issue. Title: Steam (PC VR) support: help wanted — run a 5-minute read-only probe -->

# Steam (PC VR) support: help wanted — run a 5-minute read-only probe

Several people asked for Steam support on day one. Here is where it stands and how you can move it, if you own Pistol Whip on Steam.

## Where it stands

Gunkata is **not supported on Steam yet**. The mod kit was written for the Meta Quest build (game 1.6.0.2). The Steam build is another build (game 1.6.0.3, loose data files instead of one OBB), and nobody on the project can run it: the maintainer is on a Mac.

What has been done, on a desktop, from a Steam copy:

- The Quest and Steam builds were compared object by object. Every object the kit depends on exists in the Steam build with the same size, and every hand-parsed structure has the same shape.
- The kit now builds a patched set of files for Steam 1.6.0.3 (three files) and its own verification passes.
- **None of it has been run.** Whether the game starts with those files is unknown.

Details, numbers and the open questions: [docs/steam.md](https://github.com/mikecerisano/gunkata/blob/main/docs/steam.md).

## Help 1: the probe (5 minutes, read-only)

Steam updates games, so your copy may not be the one described. The probe tells us.

1. Install Python 3.9 or newer (python.org; on Windows tick "Add python.exe to PATH").
2. `pip install UnityPy`
3. Download [`tools/probe_game.py`](https://github.com/mikecerisano/gunkata/blob/main/tools/probe_game.py) and run `python probe_game.py`. If it cannot find the game: `python probe_game.py --path "<the folder with Pistol Whip.exe>"`.
4. Attach `gunkata-probe.json` to this issue.

**It contains facts only:** version strings, file names and sizes, sha256 hashes of the data files, object counts, and for each object the kit depends on its id, size and hash; the sound bank's structure; which custom-level folders exist. From Steam's install record: app id, build id, depot ids.

**It does not contain:** game data of any kind, your Steam account id, your user name, or any path above the game folder. It is a text file; read it before you attach it.

**It does not:** change, create or delete anything in the game folder, copy game files, or use the network.

## Help 2: try the patch (about 30 minutes, at your own risk)

This is the test that decides it. Full steps are in [docs/steam.md](https://github.com/mikecerisano/gunkata/blob/main/docs/steam.md#in-half-an-hour-try-the-patch). In short:

1. Build the patched files into a separate folder (`gunkata_modkit.py --platform steam-windows-1.6.0.3 build …`). The game folder is only read.
2. Back up the three files the manifest lists, then copy the patched ones over them.
3. Start the game and tell us:
   - Does it reach the menu?
   - Does a stock scene play exactly as before, apart from the default pistol being a boltgun with a bolter sound?
   - If you try a Gunkata level: does it appear under Remixes → Local when its zip is in `C:\Users\Public\PistolWhip\Sideloads\zip`, and do its enemies and colours show?
4. To undo: copy the three files back, or let Steam "Verify integrity of game files".

Please include your headset, the game version the probe reported, and `Player.log` if it crashed.

## What we do not need

Game files. Please do not attach or link any: the project works on each player's own copy and distributes nothing of the game.

## What happens after

A report that the patched game starts and stock scenes are unchanged turns the Steam build from "desktop-verified" into "supported", which switches on the in-place installer (backup, patch, verify, restore) for the desktop app. A report from a different game version becomes a new build description. No dates: it moves when someone with a PC has tried it.
