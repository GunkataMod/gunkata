<!-- Every address in this file is defined once, in the link block at the end. The release's version and download
     links there point at the latest release (v0.4.2); set them with the next release. -->

<p align="center">
  <img src="branding/build/readme-banner.png" alt="Gunkata: levels choreographed to the beat" width="1280">
</p>

<h1 align="center">Gunkata</h1>

<p align="center">
  <b>Custom levels for Pistol Whip, choreographed to the music: nine journeys through worlds of their own, with their own enemies and posters, new weapons in the gun case, and a way to make your own with your AI assistant. On Meta Quest, or Steam.</b>
</p>

<p align="center">
  <a href="#the-website"><img src="site/assets/trailer-poster.jpg" alt="The trailer's poster frame, captured in the headset: a bolt knocked back by the laser sword streaking at a battle robot on a grey walkway under an orange sky. The trailer plays at the top of the website." width="720"></a>
  <br><sub><b>Watch the trailer</b> at the top of the <a href="#the-website">website</a> (about a minute; the sound is off until you turn it on).</sub>
</p>

<p align="center">
  <a href="#download"><b>Download for Mac</b></a> ·
  <a href="#download"><b>Download for Windows</b></a> ·
  <a href="#the-nine-levels">The levels</a> ·
  <a href="#the-gun-case">The gun case</a> ·
  <a href="#make-your-own">Make your own</a> ·
  <a href="#what-to-know">What to know</a>
</p>

<p align="center">
  <a href="LICENSE"><img src="https://img.shields.io/badge/licence-MIT-2BE4FF?labelColor=12161F" alt="MIT licence"></a>
  <img src="https://img.shields.io/badge/app-Mac%20%2B%20Windows-14B4DA?labelColor=12161F" alt="App: Mac and Windows">
  <img src="https://img.shields.io/badge/Pistol%20Whip-Quest%201.6.0.2%20%C2%B7%20Steam%201.6.0.3-0C86AA?labelColor=12161F" alt="Game version: Quest 1.6.0.2, Steam 1.6.0.3">
  <img src="https://img.shields.io/badge/unofficial-fan%20project-8A96A6?labelColor=12161F" alt="Unofficial fan project">
</p>

Gunkata is three things: a desktop app that installs levels on your Quest or your Steam copy of the game; a kit of enemies, materials, effects and weapons it adds to your own copy of the game; and a level builder your AI assistant can drive. It is free and open source (MIT). You need to own the game, and nothing of the game's and no music is included. It is an unofficial fan project: see [the notice](#unofficial-no-game-files-no-music).

## Download

**[Download for Mac][download-mac]** (Apple silicon, signed and notarized) or **[Download for Windows][download-windows]** (64-bit), from the [latest release][releases-latest]. Version 0.4.2.

The project lives at [GunkataMod/gunkata][repo] from this release on; this release is also published at the old address, so an installed app updates itself either way.

## Play the levels

| Meta Quest, over USB (Mac or Windows) | Pistol Whip on Steam (Windows app, same PC) |
|---|---|
| 1. Plug in your Quest (developer mode on). | 1. Open the app. It finds your Steam copy. |
| 2. Set up once. | 2. Set up in one click. |
| 3. Pick a level and send it. | 3. Pick a level and install it. |

Setting up adds Gunkata's kit to your own copy of the game and keeps a backup; every level then just works. A level is a small file: it brings its own chart, scenery, set pieces, lighting and poster, and, when it has them, its own enemies as a data-only pack that the app adds to your game the first time you install the level. The app gets each song from the link to the recording the level was made to (with the optional song helper), or from your own file, and lines it up. Play under **Remixes > Local**.

**Developer mode on the Quest.** In the Meta Horizon app on your phone: Menu, Devices, your headset, Headset settings, Developer mode. Meta asks you to register as a developer first; it is free. Restart the headset, plug it in, and allow USB debugging when it asks. The app's first-run guide covers it; [Meta's guide][meta-dev-mode] has the details.

**Windows warnings.** The installer is not signed with a Windows certificate. Edge says the file "isn't commonly downloaded": choose **Keep**. Then "Windows protected your PC": choose **More info**, then **Run anyway**.

**Set up with an earlier version?** When a level needs something newer, the app offers "Update Gunkata on your game". Press it once.

## The nine levels

<p align="center">
  <img src="site/assets/posters/fates-288.webp" width="15%" alt="Poster: Fall to Darkness">
  <img src="site/assets/posters/saga-288.webp" width="15%" alt="Poster: Rebel Run">
  <img src="site/assets/posters/matrix-288.webp" width="15%" alt="Poster: System Failure">
  <img src="site/assets/posters/pirates-288.webp" width="15%" alt="Poster: Black Tide">
  <img src="site/assets/posters/rapture-288.webp" width="15%" alt="Poster: Sunken City">
  <br>
  <img src="site/assets/posters/derezzed-288.webp" width="15%" alt="Poster: Grid Pursuit">
  <img src="site/assets/posters/genesis-288.webp" width="15%" alt="Poster: Hotel After Hours">
  <img src="site/assets/posters/emperor-288.webp" width="15%" alt="Poster: Scrap Basilica">
  <img src="site/assets/posters/halo-288.webp" width="15%" alt="Poster: Ring Assault">
</p>

Five new and four rebuilt for app 0.4.0, each with real architecture for enemies to stand on and come out of, and a character of its own. Two have since been rebuilt from the ground up by the current method ([Make your own](#make-your-own)): **Ring Assault 4.0.0**, built place by place, and **Grid Pursuit 4.0.0**, set move by move on the song's stresses as a player tapped them. The library carries both. You supply the song; none is included.

| Level | Charted to | Length | What it is |
|---|---|---|---|
| **Fall to Darkness** *(new)* | "Duel Of The Fates", Apashe | 3:18 | A reactor of laser gates, a city on the sea floor and a works over rivers of lava, against battle robots. The sword-duel level. To play it in Jedi mode: turn on Brawler, pick the Laser Sword, and turn on Deflector. |
| **Rebel Run** *(new)* | "Main Theme", Waves Grey | 3:14 | A desert under two suns, trenches on an ice world under a four-legged walker, a hover-bike chase through giant trees. The dodge level. |
| **System Failure** *(new)* | "Mona Lisa Overdrive", Juno Reactor | 4:04 | A marble lobby, a rooftop under a helicopter, a freeway chase on a trailer deck, until the world turns to falling green code. Bullet time. |
| **Black Tide** *(new)* | "He's A Pirate", Blasterjaxx | 3:03 | A port under the guns of a black ship, a cave of cursed gold, a battle at sea and the beast from the deep. Broadsides. |
| **Sunken City** *(new)* | "Clash", Caravan Palace | 3:49 | Down past a bronze giant into a sunken art-deco city: neon halls, a diving-suit guardian, a giant rising from the core. One of the hardest. |
| **Grid Pursuit** *(4.0.0)* | "Derezzed", Daft Punk | 1:45 | A ground-level chase across the grid, from the launch deck to the arcade. Light cycles ride by on the riff, flyers set down on the drops, and the ending braids punches, shots and dodges. |
| **Hotel After Hours** | "Genesis", Justice | 3:55 | An action film in a grand hotel: a limousine through the ballroom wall, a helicopter at the window, the getaway through the garage. |
| **Scrap Basilica** | "For The Emperor", Nerdburglars | 4:15 | A gothic trench siege under a striding war machine, as a gunship comes down over the breach. One of the hardest workouts. |
| **Ring Assault** *(4.0.0)* | "Halo Theme (Drum & Bass Version)", John B | 3:52 | Under the ring, place by place: a beach of wrecked lifeboats, a landing zone, a vault and its bridge of light, a walker in the snow. Enemies come out of doors and gates and drop from a dropship; every horn hit is answered with a punch. |

Each level's card on the [website][site] has its intensity, its enemies, a silent clip and stills from the headset, and the link to the recording it was charted to. The [level library][library-site] lists them, and the levels players submit.

## The gun case

Setting up adds six weapons to the end of the game's gun case. Pick one there, for any level; the default pistol stays as the game ships it.

| | |
|---|---|
| **Blaster** | A heavy space-opera blaster with a long scope, its own shot and reload. |
| **Flintlock** | A sea-service flintlock in walnut and brass; the hammer falls and the pan opens on every shot. |
| **Revolver** | A top-break service revolver; the hammer cocks and the cylinder turns. |
| **Laser Sword** | A glowing blue blade for the melee hand, with its own sounds. |
| **Boltgun** | A short, square gothic pistol. |
| **Magnum** | A big-bore service pistol whose slide kicks back. |

<p>
  <img src="site/assets/stills/gun-blaster-480.webp" width="32%" alt="The blaster firing at armoured troopers on a sandy base, captured in the headset">
  <img src="site/assets/stills/gun-flintlock-480.webp" width="32%" alt="The flintlock fired along a ship rail at a cloaked captain, captured in the headset">
  <img src="site/assets/stills/gun-revolver-480.webp" width="32%" alt="The revolver firing down a blue and grey hall, captured in the headset">
</p>

## Make your own

Point your AI assistant at this repository and say: *make me a level for this song in this theme.*

You need an AI coding assistant that can run commands (Claude Code, Codex or similar), a computer with Python 3.9 or newer and ffmpeg, an audio file of a song you own and a link to where that exact recording can be found, and your own copy of Pistol Whip to play it on. Paste this, with the blanks filled in:

```text
Clone https://github.com/GunkataMod/gunkata and read CLAUDE.md. Make me a Gunkata level for this song: <path to the audio file>, recording at <link>. Theme: <describe the world>. Follow the workflow in the repository; I play on <Quest, headset connected / Quest, not connected / Steam, game folder at ...>.
```

The assistant follows [CLAUDE.md](CLAUDE.md) (other assistants are pointed there by [AGENTS.md](AGENTS.md)). It reads the enemy sequence definitions out of your own copy of the game (the Quest game file, or your Steam game folder: no Quest needed). Then, in order:

1. **You tap out the song.** A page in your browser plays your copy of the song and you tap where your body feels a stress, at full speed; loose is fine. It has been used on a laptop; tapping in a Quest's browser has not been tried yet ([docs/motion_capture.md](docs/motion_capture.md)).
2. **The music analysis.** The assistant maps the recording bar by bar (beat grid, drums, notes, loudness, sections) and puts your taps beside it. You confirm by ear, from short click clips, the sounds that matter.
3. **The body score.** Before any enemy is placed, it chooses which stresses become moves (a lean, a duck, a punch, a shot) and which are travel, and sends you a track that speaks each move on the music. You move to it and correct it.
4. **Lifting from your own game.** For each passage it searches the game's own levels, read from your copy (Quest or Steam), for staging whose rhythm fits, and takes one idea at a time, fitted to your score. A catalogue of 22 move patterns with pooled timing ships in the repository, so the search works from that without the game's data ([docs/lessons/figures.md](docs/lessons/figures.md)).
5. **Places, then enemies.** It designs the level on paper for you to correct, builds the places first and stands every enemy in them, and checks it all at a desk.
6. **Reviews against one rule book.** Several AI models attack the design, and then the build, each given the same written rules; the assistant answers every point in writing.
7. **One headset run.** It sends you a desk video and builds the level; with a Quest connected it sends it there, and on Steam it tells you where the level goes on your PC ([docs/steam.md](docs/steam.md)). You play it once and say what felt great and what fell flat, with times.

It cannot hear the song or wear the headset: your taps and your notes make the level. The app's **Make a level** page fills in the prompt for you. When it plays well, submit it from the app's **Submit a level** page.

The method behind the nine levels is written down:

| Guide | What it covers |
|---|---|
| [CLAUDE.md](CLAUDE.md) | The workflow, step by step, from the song to the headset, on Quest or Steam. |
| [docs/lessons/](docs/lessons/README.md) | What this project learned: what the game's own levels do, its rules for a good level, the mistakes not to repeat. [body_score.md](docs/lessons/body_score.md) is the order of work from the tap-out to the review. |
| [docs/motion_capture.md](docs/motion_capture.md) | The tap page: tapping out a song in the browser. |
| [docs/lessons/figures.md](docs/lessons/figures.md), [docs/study.md](docs/study.md) | The catalogue of move patterns, and the pattern search over your own copy of the game, Quest or Steam. |
| [examples/ringfall](examples/ringfall/README.md) | One level made the new way, from brief to desk review. |
| [docs/hearing.md](docs/hearing.md), [docs/gates.md](docs/gates.md), [docs/body.md](docs/body.md) | Hearing a song you cannot hear; the desk gates and checks; the body model. |
| [docs/layout.md](docs/layout.md) | Building places: where enemies stand and where they come from. |
| [docs/charting.md](docs/charting.md), [docs/patterns.md](docs/patterns.md) | The earlier chart-first method, superseded; kept for its phrase notation, stock sequences and measurements. |
| [docs/worlds.md](docs/worlds.md) | Scenery, set pieces, lighting, the game's enemy and obstacle sets. |
| [docs/packs.md](docs/packs.md) | A level's own enemies, as an asset pack. |
| [docs/sharing.md](docs/sharing.md) | Sharing a level without its audio, and the curated library. |

## What is in the repository

- **The level builder** (`gunkata/`, `tools/`): Python that writes a level the game imports. Enemies and obstacles on the beat, low-polygon architecture that enemies stand on and come out of (the builder puts raised enemies on it and cuts doorways for runners), set pieces timed to the music and built to reset on a restart, and lighting cues that follow the drums. Tools stand in for ears and eyes at a desk: a bar-by-bar drum and loudness map, the tap page and a track that speaks the body score's moves on the music, a pattern search over the charts of your own copy of the game, a simulator that renders what a dodging player sees, checks for hidden enemies, for scenery the player cannot see coming, for punch targets that end out of reach, for shots blocked by other enemies or by obstacles, and for stretches with nothing to do, and a comparison with the game's own charts.
- **The kit** (`modkit/`): one patch to your own copy of the game that adds what the game does not ship: enemy sets and the asset packs levels bring, an invisible obstacle set so a prop can be the obstacle, painted, flat and see-through (glass, additive) materials, effects, and the six weapons. Details and what has been tested: [modkit/README.md](modkit/README.md).
- **The desktop app** (`app/`): sets the kit up on your game in one guided step, keeps the original, installs levels and their packs, fetches songs, submits your levels, and keeps itself up to date. Building it: [app/README.md](app/README.md).
- **The website** (`site/`): see [site/README.md](site/README.md).

## How levels are shared

A built level contains its song and the game's enemy sequence definitions, so it is never shared as it is. `tools/share_level.py pack` removes the audio and writes a fingerprint (no sound can be rebuilt from it) so the installer can recognise the other player's own copy of the recording and line it up; it replaces the sequence definitions with their names, which the installer fills back in from the installing player's own game. Every shared level names the exact recording it was charted to, and carries its own enemy packs.

The [level library][library-repo] is curated: you submit from the app, and every level is played in a headset before it is listed. Allow up to five days; you get a reply either way. Details: [docs/sharing.md](docs/sharing.md).

## What to know

- **You need to own Pistol Whip**: 1.6.0.2 from the Meta Quest Store (Quest in developer mode, USB cable), or 1.6.0.3 on Steam. The app checks for exactly those copies and does not work with others (sideloaded, repackaged or modified). This project gives no help obtaining the game any other way.
- **Nothing of the game's, and no music.** The repository and the app contain no game files, no data copied from the game and no songs.
- **Steam (PC VR) is supported, in the Windows app.** It finds Pistol Whip on Steam, sets it up, installs levels and restores the original, and a player has reported that it works. Since 0.4.1 the two levels that would not install on Steam do, and a level's see-through materials (glass, glows) are made there as they are on Quest. That is checked against the Steam game's own files; a report from a PC headset on those two levels and on how the glass and glows look is still wanted. If glass or a glow looks wrong, turn on Settings > "Draw see-through materials solid". If you play it, please [open an issue][issues] and say what you saw. Details: [docs/steam.md](docs/steam.md).
- **It changes your copy of the game.** "Restore original game" in the app puts your backup back; reinstalling the game on Quest, or "Verify integrity of game files" on Steam, also undoes it. Modifying the game may be against its terms; we do not know whether it puts an account at risk. You use it at your own risk.

## Status

Early, and honest about it:

- **Tested by one player on one Quest 3** with Pistol Whip 1.6.0.2. The levels have been through several rounds of headset feedback; each round's newest changes have desktop checks only until the next headset session.
- **Grid Pursuit 4.0.0** was played in the headset and accepted, with known issues: the ending is a little uneven, two shots are partly blocked by a post, and there is one short gap around 65 s.
- **The weapons** have been played in the headset.
- **The kit** builds and verifies on a desktop for Quest and for Steam, and has been played on the Quest with everything in it. On Steam a player has reported that it works; there is no report yet on the see-through materials or on every weapon.
- **The app** runs on macOS (Apple silicon) and Windows (checked on a real Windows 11 machine). It has been driven against a real Quest 3. Linux has not been built, and Intel Macs are not supported.
- **The automatic first draft** of a chart has been compared with the built-in charts at a desk and has never been played.
- A game update will stop the kit and the sequence extraction until they are re-derived for the new version.

## Why this exists

I made this because I play this game almost every day for my health. On hard, in a weighted vest, it is a brutal workout, and after five years I wanted new levels to sweat through.

Making a great level by hand is hard, much harder than in rhythm games built from blocks, so there have never been as many as the game deserves. Gunkata lets you point your own AI assistant at a song and a theme and get a level that moves you: shoot, dodge, punch, all on the beat.

I love this game and I am grateful to the people who made it. I hope this gives it a longer life.

It is free and open source, and it will stay that way. Fork it, change it, contribute. If it gets you moving, a star helps other players find it.

Mike

## Help wanted

- **Playtests**: headset reports on the levels, with the game version and what felt off and where. Steam players especially.
- **The app on Linux**: it has never been built there.
- **More worlds and enemies**: a world travels inside its level, and so can its enemies ([docs/worlds.md](docs/worlds.md), [docs/packs.md](docs/packs.md)).

## Contributing

- Run `python3 -m unittest discover -s tests` (and `python3 -m unittest discover -s modkit -p 'test_*.py'`, `cd app && npm test` if you touched those). The tests need no game file.
- Never commit game files, data taken from the game, audio, or built levels. `local-scenes/` and `local-data/` are ignored for that reason.
- Say what you tested and how: at a desk, or in a headset, and on which game version.
- A lesson learned in a headset belongs in [docs/lessons/mistakes.md](docs/lessons/mistakes.md) or [docs/lessons/verdicts.md](docs/lessons/verdicts.md).
- Levels go to the library by submission from the app, not by pull request.

## Unofficial; no game files, no music

- Gunkata is not affiliated with, endorsed by or supported by Cloudhead Games, the developer of Pistol Whip, or Meta, or any rights holder of the songs the levels were charted to or of the worlds they evoke. "Pistol Whip" belongs to its owner.
- This repository contains no game files, no data copied from the game and no music. The game's enemy sequence definitions are read from your own copy at setup. You need to own the game and the songs you use.
- The kit modifies your own installed copy of the game, at your own risk. It is pinned to game version 1.6.0.2 on Quest and 1.6.0.3 on Steam.

The full text is in [NOTICE](NOTICE).

## The website

The project's page, with the trailer and the level cards: [gunkatamod.github.io/gunkata][site]. Its source is [site/](site/).

## Credits and licence

- Code, levels, models, posters and the kit: the Gunkata project, [MIT](LICENSE).
- Songs belong to their artists; the levels name each recording and include none of them.
- Gun sounds are synthesised here or cut from public-domain (CC0) recordings, credited in `modkit/kit/gun_sounds.py`.
- Third-party components the app bundles are listed in [app/THIRD_PARTY.md](app/THIRD_PARTY.md).

<!-- The addresses, defined once. The download links point at the latest release, v0.4.2. -->
[repo]: https://github.com/GunkataMod/gunkata
[releases-latest]: https://github.com/GunkataMod/gunkata/releases/latest
[download-mac]: https://github.com/GunkataMod/gunkata/releases/download/v0.4.2/Gunkata-0.4.2-macos-aarch64.dmg
[download-windows]: https://github.com/GunkataMod/gunkata/releases/download/v0.4.2/Gunkata-0.4.2-windows-x64-setup.exe
[issues]: https://github.com/GunkataMod/gunkata/issues
[site]: https://gunkatamod.github.io/gunkata/
[library-repo]: https://github.com/GunkataMod/gunkata-levels
[library-site]: https://gunkatamod.github.io/gunkata-levels/
[meta-dev-mode]: https://developers.meta.com/horizon/documentation/native/android/mobile-device-setup
