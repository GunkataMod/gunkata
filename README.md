![Gunkata](branding/build/readme-banner.png)

# Gunkata

Gunkata is a level builder, a mod kit and a desktop installer for the VR rhythm shooter Pistol Whip on Quest. It is built to be used with an AI coding assistant: point your own Claude, Codex or similar at this repository, give it a song you own and a theme, and it works through listening to the song, charting it, building a world around it and putting the level on your headset. Then it asks you how it played.

It is free and open source (MIT). It is an unofficial fan project: see [the notice](#unofficial-no-game-files-no-music) below.

## Who this is for

Owners of the Meta Quest Store version of Pistol Whip (1.6.0.2), on a Meta Quest headset. The released desktop app checks for exactly that and does not work with other platforms or with other copies of the game: sideloaded, repackaged or modified. This project gives no help obtaining the game any other way. Contributions that add other legitimate platforms, such as the Steam version, are welcome.

## What you get

- **A level builder** (`gunkata/`, `tools/`). Python that writes a level the game imports: enemies and obstacles on the beat, low-polygon scenery, animated set pieces timed to the music, colour cues that follow the drums. It includes tools that stand in for ears and eyes at a desk: a bar-by-bar drum and loudness map of a recording, a simulator that renders what a dodging player sees, and a check for enemies hidden behind scenery.
- **A charting method** ([docs/charting.md](docs/charting.md), [docs/music_to_chart.md](docs/music_to_chart.md)). How the game's own Hard charts answer their music, measured, and what a handful of headset playtests taught on top of that.
- **A mod kit** (`modkit/`). The point of Gunkata: it adds things the game does not ship (new enemies, colours, invisible rising obstacles, effects) to your own copy of it. The builder's default build uses it.
- **A desktop app** (`app/`). Sets the mod kit up on your game in one guided step, then installs shared levels on a headset with your own copy of the song, for people who do not use a terminal. The app and the public level index carry mod-kit levels only.

## The three example levels

Each is a full level built with this code and a worked example for the assistant. You supply the recording; none is included.

- **Grid Pursuit** (`derezzed`). A neon grid chase: a slalom through the drumless intro into a guard for each hand on the drop, light cycles racing past each time the kick returns, a viaduct under two landing ships, and a carrier that breaks apart overhead.
- **Hotel After Hours** (`genesis`). An action film in a grand hotel: a limousine through the lobby wall on the drop, a falling chandelier, a motorbike through a window, a helicopter that strafes the gallery and then comes through the glass, sprinklers and a corridor blast.
- **Scrap Basilica** (`emperor`). A gothic far-future trench siege: shellfire on the band's dead stops, a walker that wades across the road in time with the half-time snare, a gunship your shot brings down on the biggest hit of the song.

## Use it with an assistant

You need:

- a computer with Python 3.9 or newer and ffmpeg (and Python 3.12 for the one-time setup);
- an audio file of a song you own;
- your own copy of Pistol Whip **1.6.0.2** for Quest. To build a level the assistant needs the game's data file, `main.2105.com.cloudheadgames.pistolwhip.obb`. If you already have that file on the computer, no headset is needed to build;
- to copy that file off the headset, and to play the level: the Quest with developer mode on, a USB cable and adb.

1. Clone this repository and open it with your assistant.
2. Say what you want: *"Make me a level for `~/Music/song.mp3`. Theme: a storm at sea, lighthouses, a kraken on the biggest drop."*
3. The assistant follows [CLAUDE.md](CLAUDE.md) (other assistants are pointed there by [AGENTS.md](AGENTS.md)): it sets up, reads the enemy sequence definitions out of your own copy of the game, listens to the song, drafts and designs the chart and the world, checks them at the desk, builds the level and, when a headset is connected, pushes it there. Without a headset it hands you the ZIP.
4. Play it under **Remixes > Local** and tell the assistant what felt great, what felt flat and where. It cannot hear the song or wear the headset. Your feedback is what makes the level good.

To build an example level yourself, after the one-time setup in CLAUDE.md:

```sh
python3 -m gunkata cinematic "local-scenes/Derezzed - Grid Pursuit.zip" --track derezzed --audio "/path/to/your/recording.mp3"
```

That is the Gunkata build, the default: it plays on a game patched with the mod kit. Add `--stock` (and name the file `… (stock).zip`) for the version that plays on the unmodified game.

## The mod kit and what it changes

Some things a level might want are not in the game. The mod kit adds them to the game data file of **your own installed copy**, on your computer, from your file: an obstacle set that collides but draws nothing (so a prop can be the obstacle), flat and painted prop materials, two enemy sets (*Marines* and *Programs*) with their own projectiles and effects, and a bolter that replaces the default pistol's mesh and sound. Nothing a stock level uses is changed, the kit refuses any file but the original 1.6.0.2 one, and putting your saved original back (or reinstalling the game) undoes it. Details, and what has and has not been tested: [modkit/README.md](modkit/README.md).

**The app and the public index are for mod-kit levels only.** A plain stock-game remix is something players can already make and share with the game's own tools; what Gunkata adds is the kit. So `python3 -m gunkata cinematic` builds the Gunkata (mod-kit) version by default, with the plain title and file name, and that is the version the app installs and the index lists. The builder can still make a stock-game version of any level for whoever wants one: `--stock`, which keeps the game's own enemies and obstacles and adds ` (stock)` to the title. Those are passed around by hand; the app's Submit page and the index refuse them. (`--modkit` is still accepted and changes nothing.)

## The desktop app

`app/` is a Tauri app (Rust and plain HTML) for players: plug in the headset, set Gunkata up on your game once, pick a level, press Send. Its first run is one guide: connect the headset, check the game, then "Patch my game", which adds the mod kit to your own copy with the original backed up on your computer. After that it shows a level library you can search, sort and filter, gets the song (from the level itself when its audio is cleared for sharing, from your own file, or from the link the level was built with if you install the optional song helper), checks it is the right recording, lines it up and pushes the level. "Restore original game" in its Settings puts your own file back at any time, and it packs a mod-kit level you built for submission. It works only with a copy of the game bought from the Meta Quest Store ([Who this is for](#who-this-is-for)), and it keeps itself up to date from this repository's releases. It bundles adb and the mod kit. The song helper (yt-dlp, a third-party program) is not bundled: the app offers to install it and works without it. Building it: [app/README.md](app/README.md).

## Sharing levels

A built level contains the song and the definitions of the game's enemy sequences it uses, so levels are shared without either. `tools/share_level.py pack` removes the audio and writes a fingerprint (two small tables of numbers; no sound can be rebuilt from them) that lets the installer recognise the other player's own copy of the recording and line it up. It replaces the sequence definitions with their names; the installer puts them back from the installing player's own copy of the game, and `validate` rejects a shared level that carries one. Every shared level also records a link to the exact recording it was charted to. A level carries its audio only when its submitter declares the right to share it.

## How levels get into the index

The public index is a separate repository, `gunkata-levels`. It is curated: nothing is listed until the maintainer has played it.

1. You build a level and play it to the end in your headset.
2. In the desktop app, **Submit a level** packs it without the song and without game data, asks for the link to the recording, checks it, and makes one file.
3. **Open submission page** opens a filled-in form on the index repository. You attach the file and submit it under your own GitHub account.
4. The maintainer fetches the submission, plays it on a headset as a test level, and accepts or rejects it with a reason.
5. Accepted levels appear in everyone's library. Each has a thread where players rate it from 1 to 5.

The format, the checks, the rules for audio and the maintainer's tools are in [docs/sharing.md](docs/sharing.md); the index repository's own files are kept in [docs/index-repo/](docs/index-repo/).

## Unofficial; no game files, no music

- Gunkata is not affiliated with, endorsed by or supported by Cloudhead Games, the developer of Pistol Whip, or by any rights holder of the songs the example levels were charted to or of the worlds they evoke.
- This repository contains no game files, no data copied from the game and no music. The game's enemy sequence definitions are read from your own copy at setup. You need to own the game and the songs you use.
- The mod kit modifies your own installed copy of the game, at your own risk. It is pinned to game version 1.6.0.2.

The full text is in [NOTICE](NOTICE).

## Status

Early, and honest about it:

- **Tested on one Quest 3 with Pistol Whip 1.6.0.2, by one player.** The example levels have been played there through several rounds of feedback. The newest changes to each have desktop checks only.
- **The mod kit** builds and verifies byte for byte on a desktop. An earlier build (enemy sets and effects) was played in the headset; the latest additions and the separate gun-case entry have not been.
- **The desktop app** was built on macOS (Apple silicon) and tested against a fake headset. It has not yet driven a real one, and Windows and Linux builds have not been made. Its automatic updates are tested against a local stand-in server only: no release exists yet, so no installed copy has updated itself. Its ownership check uses values read from one purchased copy on one Quest 3 and has not been run by the app against a real headset.
- **The automatic first draft** has been compared with the built-in charts at a desk and has never been played.
- A game update will stop the mod kit and the sequence extraction until they are re-derived for the new version, and with them the app. Stock-game builds (`--stock`) already on a headset should keep working.
- **The guided setup in the app** (patching as the last step of the first run, and "Send to headset" leading into it) is tested against a fake headset only.

## Contributing

- Run `python3 -m unittest discover -s tests` (and `python3 -m unittest discover -s modkit -p 'test_*.py'`, `cd app && npm test` if you touched those). The tests need no game file.
- Never commit game files, data taken from the game, audio, or built levels. `local-scenes/` and `local-data/` are ignored for that reason.
- Say what you tested and how: at a desk, or in a headset, and on which game version.
- A lesson learned in a headset belongs in "Things that cost a playtest to learn" in [docs/charting.md](docs/charting.md), so the next assistant does not repeat it.
- Levels go to the level index, not here, and by submission, not pull request: see [How levels get into the index](#how-levels-get-into-the-index).

## Licence

[MIT](LICENSE). Third-party components the desktop app bundles are listed in [app/THIRD_PARTY.md](app/THIRD_PARTY.md).
