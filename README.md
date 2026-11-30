<p align="center">
  <img src="branding/build/readme-banner.png" alt="Gunkata: levels choreographed to the beat" width="1280">
</p>

<h1 align="center">Gunkata</h1>

<p align="center">
  <b>Pistol Whip levels choreographed to the music, with their own enemies, set pieces and lighting, on Meta Quest or Steam. Play the ones that exist, or give your own AI assistant a song and a theme and make one.</b>
</p>

<p align="center">
  <img src="docs/media/gameplay.gif" alt="Sixteen seconds of play captured in the headset, without sound: a hotel lobby, a ship flying in over a neon grid, a limousine through a ballroom wall, light cycles on a red road, a helicopter at the lobby window, and the red Warhound striding overhead" width="560">
</p>

<p align="center"><sub>Captured in a Quest 3 headset, with the sound removed, like the level pictures below. Pictures drawn by the project's own simulator and model viewer are labelled as such.</sub></p>

<p align="center">
  <a href="https://github.com/mikecerisano/gunkata/releases/latest"><img src="https://img.shields.io/github/v/release/mikecerisano/gunkata?label=release&color=2BE4FF&labelColor=12161F" alt="Latest release"></a>
  <a href="https://github.com/mikecerisano/gunkata/releases"><img src="https://img.shields.io/github/downloads/mikecerisano/gunkata/total?label=downloads&color=14B4DA&labelColor=12161F" alt="Downloads"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/licence-MIT-2BE4FF?labelColor=12161F" alt="MIT licence"></a>
  <img src="https://img.shields.io/badge/app-Mac%20%2B%20Windows-14B4DA?labelColor=12161F" alt="App: Mac and Windows">
  <img src="https://img.shields.io/badge/Pistol%20Whip-Quest%201.6.0.2%20%C2%B7%20Steam%201.6.0.3-0C86AA?labelColor=12161F" alt="Game version: Quest 1.6.0.2, Steam 1.6.0.3">
  <img src="https://img.shields.io/badge/unofficial-fan%20project-8A96A6?labelColor=12161F" alt="Unofficial fan project">
</p>

<p align="center">
  <a href="https://github.com/mikecerisano/gunkata/releases/download/v0.3.1/Gunkata-0.3.1-macos-aarch64.dmg"><b>Download for Mac</b></a> ·
  <a href="https://github.com/mikecerisano/gunkata/releases/download/v0.3.1/Gunkata-0.3.1-windows-x64-setup.exe"><b>Download for Windows</b></a> ·
  <a href="https://mikecerisano.github.io/gunkata/">Website</a> ·
  <a href="#play-the-levels">Play the levels</a> ·
  <a href="#make-your-own">Make your own</a> ·
  <a href="https://github.com/mikecerisano/gunkata-levels">Level library</a> ·
  <a href="https://github.com/mikecerisano/gunkata/issues">Report a problem</a>
</p>

<p align="center">
  <b>Version 0.3.1.</b> Tested on Quest 3 with game version 1.6.0.2. <b>Steam support is experimental</b>: not yet played in a headset on a PC (<a href="#steam-experimental--tell-us-how-it-goes">how it was tested</a>).
</p>

Gunkata is a desktop app that puts levels on your headset, a kit of enemies and effects it adds to your own copy of the game, and a level builder your AI assistant can drive. It is free and open source (MIT). It is an unofficial fan project: see [the notice](#unofficial-no-game-files-no-music) below.

## Play the levels

Download the app: **[Mac](https://github.com/mikecerisano/gunkata/releases/download/v0.3.1/Gunkata-0.3.1-macos-aarch64.dmg)** (Apple silicon, signed and notarized) or **[Windows](https://github.com/mikecerisano/gunkata/releases/download/v0.3.1/Gunkata-0.3.1-windows-x64-setup.exe)** (64-bit). Then:

| Meta Quest, over USB (Mac or Windows) | Pistol Whip on Steam (Windows app, same PC) |
|---|---|
| 1. Plug in your Quest. | 1. Open the app. It finds your Steam copy. |
| 2. Set up once. | 2. Set up in one click. |
| 3. Pick a level and send it. | 3. Pick a level and install it. |

Setting up adds Gunkata's enemies, colours, effects and two guns to your own copy of the game, and keeps a backup. Every level then just works. On Steam, the game shows a mod.io consent screen the first time you open Remixes; your local levels appear after you answer it.

You need to own Pistol Whip: 1.6.0.2 from the Meta Quest Store, with the Quest in developer mode and a USB cable, or 1.6.0.3 on Steam. The app gets each song from the link to the recording the level was made to, from the level itself when its audio is cleared for sharing, or from your own file.

**Windows warnings.** The installer is not signed with a Windows certificate. Edge says the file "isn't commonly downloaded": choose **Keep**. When you open it, "Windows protected your PC" appears: choose **More info**, then **Run anyway**. Then Next, Next, Next, Finish.

**Turning on developer mode (Quest).** In the Meta Horizon app on your phone: Menu, Devices, your headset, Headset settings, Developer mode. Meta asks you to register as a developer first; it is free. Restart the headset, plug it in, and allow USB debugging when it asks. The app's first-run guide covers this, and [Meta's own guide](https://developers.meta.com/horizon/documentation/native/android/mobile-device-setup) has the details.

How it fits together:

- **Setting up patches your own copy of the game once.** That one patch adds everything in Gunkata's kit: its own enemy sets (the Space-Marine-style *Marines* and the neon *Programs*), the paint colours, the invisible rising obstacles, the projectile and death effects, and two guns, a Boltgun and a Magnum, at the end of the gun case. The default pistol stays as the game ships it.
- **A level is a small file**, about half a megabyte without its song. It carries its own chart, scenery, set pieces and lighting, and names the enemy set and obstacles it uses. Sending one is quick and, for a level on the built-in enemies, changes nothing in the game itself.
- **A level can bring its own enemies.** They come with the level as a data-only pack: models, colours and options, nothing that runs. The app adds them to your game when you install the level, the first time: Gunkata rebuilds your game file from the backup and, on Quest, copies it to the headset (about 1.5 GB), which usually takes one to two minutes. After that it takes no extra time. The built-in sets are already there.
- **Your original game is backed up on your computer**, and "Restore original game" puts it back. On Steam, "Verify integrity of game files" also undoes it.
- **If you set up with an earlier version**, press "Update Gunkata on your game" once to get the two guns.

### The four levels

<p align="center">
  <img src="docs/media/three-worlds.jpg" alt="Three headset captures side by side: a black ship over a blue neon grid with three enemies running under it, a black helicopter outside the windows of a hotel lobby, and the red Warhound with a skull and eagle banner standing over a grey battlefield" width="1280">
</p>

Each was built with this code and is a worked example for the assistant that builds yours. You supply the recording; none is included.

### Grid Pursuit

A neon grid chase (`derezzed`): a slalom through the drumless intro into a guard for each hand on the drop, light cycles racing past each time the kick returns, a viaduct under two landing ships, and a carrier that breaks apart overhead.

<p>
  <img src="docs/media/capture-grid-1.jpg" width="32%" alt="A black ship over a blue neon grid, three enemies running under it, a score of 1536 and the pistol in the corner">
  <img src="docs/media/capture-grid-2.jpg" width="32%" alt="Two Programs behind orange shields on a dark road, a three-legged walker beside them">
  <img src="docs/media/capture-grid-3.jpg" width="32%" alt="A light cycle on a red road, the pistol aimed at it">
</p>
<p>
  <img src="docs/media/capture-grid-4.jpg" width="32%" alt="Enemies standing on the wings of a landed ship">
  <img src="docs/media/capture-grid-5.jpg" width="32%" alt="A light cycle passing close on the right as the pistol turns to it">
  <img src="docs/media/capture-grid-6.jpg" width="32%" alt="A ship under the dark carrier deck, debris in the air">
</p>

### Hotel After Hours

An action film in a grand hotel (`genesis`): a limousine through the lobby wall on the drop, a falling chandelier, a motorbike through a window, a helicopter that strafes the gallery and then comes through the glass, sprinklers and a corridor blast.

<p>
  <img src="docs/media/capture-hotel-1.jpg" width="32%" alt="A black helicopter outside the windows of a hotel lobby, red armchairs and a red carpet inside">
  <img src="docs/media/capture-hotel-2.jpg" width="32%" alt="A black limousine sliding across a purple ballroom, a guard with a red shield beyond it">
  <img src="docs/media/capture-hotel-3.jpg" width="32%" alt="A guard behind a red shield, a grand piano behind him">
</p>
<p>
  <img src="docs/media/capture-hotel-4.jpg" width="32%" alt="A black helicopter outside a gallery window, a guard on a ledge above it">
  <img src="docs/media/capture-hotel-5.jpg" width="32%" alt="A guard in white and red armour running up a red carpet towards the pistol">
  <img src="docs/media/capture-hotel-6.jpg" width="32%" alt="Three guards with red shields in a pink gallery hung with paintings">
</p>

### Scrap Basilica

A gothic far-future trench siege (`emperor`): shellfire on the band's dead stops, a Warhound that wades across the road in time with the half-time snare, a Thunderhawk your shot brings down on the biggest hit of the song.

<p>
  <img src="docs/media/capture-basilica-1.jpg" width="32%" alt="The red Warhound with its skull and eagle banner, two purple Marines at its feet, the score and the pistol in front">
  <img src="docs/media/capture-basilica-2.jpg" width="32%" alt="Two purple armoured Marines behind tall shields marked with white crosses">
  <img src="docs/media/capture-basilica-3.jpg" width="32%" alt="Marines on raised platforms, the pistol firing at one">
</p>
<p>
  <img src="docs/media/capture-basilica-4.jpg" width="32%" alt="A Marine standing between the Warhound's red legs">
  <img src="docs/media/capture-basilica-5.jpg" width="32%" alt="Close under the Warhound: its skull and eagle banner">
</p>

### Ring Assault

The Halo theme in drum and bass (`halo`, John B's "Halo Theme (Drum & Bass Version)"): from a crash-site beach through a Covenant landing zone, a Forerunner gate, a light bridge over a shaft and a control room, out to a snow canyon under a walker, then an escape beneath a Covenant cruiser to a dropship that lands and takes you aboard. The ring hangs in the sky, and twice a Warthog's gunner clears a crowd off the road. It brings its own enemy pack: Grunt, Elite, Brute, Jackal with shield, a Ghost rider and a floating monitor, with plasma shots.

<p>
  <img src="docs/media/capture-halo-walker.jpg" width="100%" alt="A pink four-legged walker standing over the road in a snow canyon under an orange sky, with enemies on hovering pads round its legs">
</p>
<p>
  <img src="docs/media/capture-halo-canyon.jpg" width="32%" alt="The escape: a cruiser overhead, a rider on a hover bike, two enemies on the road and a green armed car with its gunner">
  <img src="docs/media/capture-halo-bridge.jpg" width="32%" alt="A bridge of blue light through a tall shaft, enemies on pads firing green plasma shots, and a floating monitor with a blue eye">
  <img src="docs/media/capture-halo-1.jpg" width="32%" alt="The crash site: a grey cruiser's hull overhead, pale cliffs and green bulkhead sections stood in the sand">
</p>

All of the pictures above were captured in a Quest 3 headset. The Scrap Basilica recording is eleven seconds long, so its Thunderhawk, drop pods and trench are not shown yet.

How the pictures are made: the scripts in [docs/media/src/](docs/media/src/).

## Make your own

You need: your own AI coding assistant that can run commands (Claude Code, Codex or similar); this repository; a song as a file, and a link to where that exact recording can be found; a Quest with your copy of Pistol Whip to test on.

1. Install the Gunkata app and set up once, so your game has Gunkata's kit on it.
2. Open your assistant in an empty folder and paste this, with the three blanks filled in:

   ```text
   Clone https://github.com/mikecerisano/gunkata and read CLAUDE.md. Make me a Gunkata level for this song: <path or link>. Theme: <describe the world>. Follow the workflow in the repository; my headset is <connected / not connected>.
   ```

3. Play what it sends to your headset and tell it what to change. Repeat until you like it.

<p align="center">
  <img src="docs/media/how-it-works.svg" alt="Six steps in a row: song, listen, chart, world, check, headset. A dotted line runs back from the headset to the chart: your notes go back in and the next build answers them." width="1280">
</p>

What happens next: the assistant listens to the song, drafts a chart and a world, builds the level, runs the repository's checks, sends it to your headset, then asks how it played. When you are happy, offer it to the library from the app's "Submit a level" page. The app's "Make a level" page has the same steps and fills in the prompt for you.

### Use it with an assistant: the details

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

That is the Gunkata build, the default: it plays on a game that has been set up with Gunkata's kit. Add `--stock` (and name the file `… (stock).zip`) for a version that plays on the unmodified game; the app and the public library deal only in Gunkata levels.

## How levels are shared

Submissions are reviewed by hand: each one is played before it is accepted. This can take up to five days, and you get a reply either way.

A level names the kit enemy set and obstacles it uses; it does not contain them. A built level does contain the song and the definitions of the game's enemy sequences it uses, so levels are shared without either. `tools/share_level.py pack` removes the audio and writes a fingerprint (two small tables of numbers; no sound can be rebuilt from them) that lets the installer recognise the other player's own copy of the recording and line it up. It replaces the sequence definitions with their names; the installer puts them back from the installing player's own copy of the game, and `validate` rejects a shared level that carries one. Every shared level also records a link to the exact recording it was charted to. A level carries its audio only when its submitter declares the right to share it.

## How levels get into the index

The public index is a separate repository, [gunkata-levels](https://github.com/mikecerisano/gunkata-levels). It is curated: nothing is listed until the maintainer has played it.

1. You build a level and play it to the end in your headset.
2. In the desktop app, **Submit a level** packs it without the song and without game data, asks for the link to the recording, checks it, and makes one file.
3. **Open submission page** opens a filled-in form on the index repository. You attach the file and submit it under your own GitHub account.
4. The maintainer fetches the submission, plays it on a headset as a test level, and accepts or rejects it with a reason.
5. Accepted levels appear in everyone's library. Each has a thread where players rate it from 1 to 5.

The format, the checks, the rules for audio and the maintainer's tools are in [docs/sharing.md](docs/sharing.md); the index repository's own files are kept in [docs/index-repo/](docs/index-repo/).

## What is in the repository

<table>
  <tr>
    <td width="33%" valign="top">
      <img src="docs/media/listen.png" alt="Terminal output of the listening tool: one row per bar, with a sixteen-step pattern of kick, snare and melody and notes where the drums drop out and come back">
      <p><b>It listens.</b> A bar-by-bar map of the kick, the snare and the loudness of your recording. Every strike and shot in the chart is checked against something audible.</p>
    </td>
    <td width="33%" valign="top">
      <img src="docs/media/sim-basilica-3.jpg" alt="Drawn by the project's simulator, not the game: two drop pods open under gothic arches, Marines stepping out">
      <p><b>It builds a world.</b> Low-polygon scenery, animated set pieces timed to the music and colour cues that follow the drums. A simulator shows what a dodging player sees before you put the headset on (this picture is one of its frames).</p>
    </td>
    <td width="33%" valign="top">
      <img src="docs/media/app-send.png" alt="The Gunkata app sending a level to a Quest 3, part way through its list of steps">
      <p><b>It lands on your headset.</b> The assistant pushes its build over USB. The desktop app does the same for levels other people have shared.</p>
    </td>
  </tr>
</table>


- **A level builder** (`gunkata/`, `tools/`). Python that writes a level the game imports: enemies and obstacles on the beat, low-polygon scenery, animated set pieces timed to the music, colour cues that follow the drums. It includes tools that stand in for ears and eyes at a desk: a bar-by-bar drum and loudness map of a recording, a simulator that renders what a dodging player sees, and a check for enemies hidden behind scenery.
- **A charting method** ([docs/charting.md](docs/charting.md), [docs/music_to_chart.md](docs/music_to_chart.md)). How the game's own Hard charts answer their music, measured, and what a handful of headset playtests taught on top of that.
- **The kit** (`modkit/`). The point of Gunkata: one patch that adds things the game does not ship (enemy sets, paint colours, invisible rising obstacles, effects, a boltgun) to your own copy of it. Levels name what they use from it; the builder's default build is such a level.
- **A desktop app** (`app/`). Patches your game with the kit once, in one guided step, then sends levels to the headset, for people who do not use a terminal. The app and the public level library carry Gunkata (kit) levels only.

### What the simulator draws

The builder checks a level at a desk before anyone puts a headset on. These are drawn by the project's desktop simulator (`tools/preview_scene.py`) and model viewer, not by the game: the level's own meshes and movement, flat colours, none of the game's lighting or art. Where a level uses the game's own enemies, which are not in this repository, the simulator draws a plain grey figure.

<p>
  <img src="docs/media/sim-grid-1.jpg" width="32%" alt="Simulator render: a light cycle trailing a red wall across a teal neon road, a ship coming in over the city">
  <img src="docs/media/sim-hotel-1.jpg" width="32%" alt="Simulator render: a black helicopter coming through the window of a white gallery">
  <img src="docs/media/sim-basilica-3.jpg" width="32%" alt="Simulator render: two drop pods open under gothic arches, Marines stepping out">
</p>

<p align="center">
  <img src="docs/media/models-setpieces.png" alt="Model viewer render of five low-polygon set pieces: the two-legged Warhound, the blue Thunderhawk, a dark landing ship with red lights, a black helicopter and a stretch limousine" width="900">
</p>

## The desktop app

`app/` is a Tauri app (Rust and plain HTML) for players: plug in the headset, set Gunkata up on your game once, pick a level, press Send. Its first run is one guide: connect the headset, check the game, then "Patch my game", which adds the whole kit to your own copy and backs the original up on your computer. When a level needs something a newer kit added, the app says so and offers "Update Gunkata on your game", which patches again from that backup. After that it shows a level library you can search, sort and filter, gets the song (from the level itself when its audio is cleared for sharing, from your own file, or from the link the level was built with if you install the optional song helper), checks it is the right recording, lines it up and pushes the level. "Restore original game" in its Settings puts your own file back at any time, and it packs a level you built for submission. It works with a copy of the game bought from the Meta Quest Store and, in the Windows app, with the Steam copy on the same PC (experimental) ([Who this is for](#who-this-is-for)). It keeps itself up to date from this repository's releases. It bundles adb and the kit. The song helper (yt-dlp, a third-party program) is not bundled: the app offers to install it and works without it. Building it: [app/README.md](app/README.md).

<p align="center">
  <img src="docs/media/app-library.png" alt="The app's library page with three levels, a search box and filters" width="49%">
  <img src="docs/media/app-make.png" alt="The app's Make a level page, with the steps and a starter prompt filled in from two fields" width="49%">
</p>

**Download:** [Mac](https://github.com/mikecerisano/gunkata/releases/download/v0.3.1/Gunkata-0.3.1-macos-aarch64.dmg) (Apple silicon) or [Windows](https://github.com/mikecerisano/gunkata/releases/download/v0.3.1/Gunkata-0.3.1-windows-x64-setup.exe) (64-bit), from the [latest release](https://github.com/mikecerisano/gunkata/releases/latest). A Linux build has not been made yet ([Status](#status)). The screenshots here are the app's real pages running against a stand-in backend, not a headset session.

## The mod kit and what it changes

Some things a level might want are not in the game. The kit (`modkit/`) adds them, in one patch, to the game data file of **your own installed copy**, on your computer, from your file:

- two enemy sets, *Marines* and *Programs*, with their own projectiles, muzzle flashes and deaths;
- an obstacle set that collides but draws nothing, so a prop can be the obstacle;
- flat and painted prop materials;
- two guns, a Boltgun and a Magnum, added at the end of the gun case, each with its own shot and reload (the reloads and the Magnum's shot use public-domain recordings, credited in `modkit/kit/gun_sounds.py`); the default pistol stays as the game ships it.

The patch is made once per game, not once per level: a level names the enemy set and obstacles it uses, and installing a level on the built-in sets changes nothing in the game. A level with enemies of its own carries them as an asset pack, plain data that the kit reads and checks ([docs/packs.md](docs/packs.md)); the app then builds the game file again from your backup with that pack added, once per pack. Only what a pack cannot express (a new mechanism, player guns, sounds) is added to the kit here in the repository and reaches players with an app update.

Nothing a stock level uses is changed, the kit refuses any file but the original (Quest 1.6.0.2, Steam 1.6.0.3), and putting your saved original back ("Restore original game"; reinstalling the game on Quest; "Verify integrity of game files" on Steam) undoes it. Details, and what has and has not been tested: [modkit/README.md](modkit/README.md).

<p align="center">
  <img src="docs/media/modkit.svg" alt="Your game's data file goes through the kit on your computer and comes out with two enemy sets, an invisible obstacle set, new materials and a bolter added. Your original file is kept, and Restore puts it back." width="1280">
</p>

<p>
  <img src="docs/media/capture-basilica-2.jpg" width="49%" alt="Marines in the headset: purple armour and tall shields marked with white crosses">
  <img src="docs/media/capture-grid-2.jpg" width="49%" alt="Programs in the headset: two figures behind orange shields on a dark neon road">
</p>

The two enemy sets in the headset (above), and as model sheets drawn by the project's model viewer (below). The sheets are desk renders: enemy bodies are drawn as an approximation of the tinted silhouettes the headset shows, and their colours differ from the game's.

<p align="center">
  <img src="docs/media/models-marines.png" alt="Model viewer render of the Marines set: trooper, shield bearer, sergeant with a banner, warlord with a cape, a jump-pack trooper, a skull drone, a sentry gun and a heavy gun, all in armour tinted blue-violet" width="1280">
  <img src="docs/media/models-programs.png" alt="Model viewer render of the Programs set: slim dark figures with orange, red and pale yellow light lines, one behind an orange shield, one on a light cycle, a small flying bit, a pylon and a spire" width="1280">
</p>

**The app and the public library deal only in Gunkata (kit) levels.** A plain stock-game remix is something players can already make and share with the game's own tools; what Gunkata adds is the kit. So `python3 -m gunkata cinematic` builds the Gunkata version by default, with the plain title and file name, and that is the version the app installs and the index lists. The builder can still make a stock-game version of any level for whoever wants one: `--stock`, which keeps the game's own enemies and obstacles and adds ` (stock)` to the title. Those are passed around by hand; the app's Submit page and the index refuse them. (`--modkit` is still accepted and changes nothing.)

## Why this exists

I made this because I play this game almost every day for my health. On hard, in a weighted vest, it is a brutal workout, and after five years I wanted new levels to sweat through.

Making a great level by hand is hard, much harder than in rhythm games built from blocks, so there have never been as many as the game deserves. Gunkata lets you point your own AI assistant at a song and a theme and get a level that moves you: shoot, dodge, punch, all on the beat.

I love this game and I am grateful to the people who made it. I hope this gives it a longer life.

It is free and open source, and it will stay that way. Fork it, change it, contribute. If it gets you moving, a star helps other players find it.

Mike

## Who this is for

Owners of Pistol Whip: the Meta Quest Store version (1.6.0.2) on a Meta Quest headset, or the Steam version (1.6.0.3) on a Windows PC. The released app checks for exactly those and does not work with other copies of the game: sideloaded, repackaged or modified. This project gives no help obtaining the game any other way.

## Steam: experimental — tell us how it goes

The Windows app finds Pistol Whip on Steam, sets it up in one click, installs and removes levels, and restores the original game. It was tested on the real Steam game in a Windows virtual machine with a simulated headset: through the installed app, setup, a level with its own enemy pack, restore, update and the "Steam restored your files" case all work, and the patched game starts, lists custom levels, plays them and shows the kit's enemies, guns and colours. It has not yet been played by a person in a headset on a PC. If you play it, please [open an issue](https://github.com/mikecerisano/gunkata/issues) and say what worked and what did not. Details: [docs/steam.md](docs/steam.md).

## Help wanted

- **Other platforms.** The app's checks are written for the Quest and Steam builds only.
- **The app on Linux.** It has never been built there.
- **More worlds and enemy sets.** How the worlds are built is in [docs/worlds.md](docs/worlds.md). A world travels inside its level, and so can its enemies, as an asset pack made with `python3 -m gunkata pack` ([docs/packs.md](docs/packs.md)).
- **Playtests.** Headset reports on the example levels, with the game version and what felt off and where.

## Status

Early, and honest about it:

- **Tested on one Quest 3 with Pistol Whip 1.6.0.2, by one player.** The example levels have been played there through several rounds of feedback. The newest changes to each have desktop checks only.
- **The mod kit** builds and verifies on a desktop. On the Quest it has been played with everything in it: the enemy sets and effects, a level's own enemy pack, and the Boltgun and Magnum in the gun case with their own shots and reloads. On Steam the same build has only the virtual-machine test above.
- **The desktop app** runs on macOS (Apple silicon). It has been driven against one real Quest 3: finding the headset, the store-copy check, patch, restore, recovery from an interrupted transfer, fetching a song from its link and sending a level. Version 0.1.0 updated itself to 0.1.1 on that Mac. The Windows build installs on Windows 11 (checked on a real machine); with Steam it was tested in a virtual machine as above. Linux has not been built, and Intel Macs are not supported.
- **The automatic first draft** has been compared with the built-in charts at a desk and has never been played.
- A game update will stop the mod kit and the sequence extraction until they are re-derived for the new version, and with them the app. Stock-game builds (`--stock`) already on a headset should keep working.
- **The guided setup in the app** (patching as the last step of the first run, and "Send to headset" leading into it) is tested against a fake headset only.

## Contributing

- Run `python3 -m unittest discover -s tests` (and `python3 -m unittest discover -s modkit -p 'test_*.py'`, `cd app && npm test` if you touched those). The tests need no game file.
- Never commit game files, data taken from the game, audio, or built levels. `local-scenes/` and `local-data/` are ignored for that reason.
- Say what you tested and how: at a desk, or in a headset, and on which game version.
- A lesson learned in a headset belongs in "Things that cost a playtest to learn" in [docs/charting.md](docs/charting.md), so the next assistant does not repeat it.
- Levels go to the level index, not here, and by submission, not pull request: see [How levels get into the index](#how-levels-get-into-the-index).

## Unofficial; no game files, no music

- Gunkata is not affiliated with, endorsed by or supported by Cloudhead Games, the developer of Pistol Whip, or by any rights holder of the songs the example levels were charted to or of the worlds they evoke.
- This repository contains no game files, no data copied from the game and no music. The game's enemy sequence definitions are read from your own copy at setup. You need to own the game and the songs you use.
- The mod kit modifies your own installed copy of the game, at your own risk. It is pinned to game version 1.6.0.2 on Quest and 1.6.0.3 on Steam.

The full text is in [NOTICE](NOTICE).

## Licence

[MIT](LICENSE). Third-party components the desktop app bundles are listed in [app/THIRD_PARTY.md](app/THIRD_PARTY.md).
