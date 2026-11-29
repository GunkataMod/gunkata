# Pistol Whip Remix format notes

> The first sections are observations from five downloaded community levels, made before the game's loader was read. The last section, [How the game reads a scene](#how-the-game-reads-a-scene), is authoritative and replaces any earlier estimate on this page.

These findings come from inspecting five ZIPs obtained through the creators' manual download links on mod.io. They describe the files as downloaded. Pistol Whip 1.6.0.2 on Quest 3 imported the generated Practice Circuit ZIP and reached the results screen. Downloaded scenes, artwork, and music remain with their respective creators and are kept outside this repository.

## Observed file layout

| File | What the samples contain |
| --- | --- |
| `level.pw` | Manifest with title, mapper, duration, BPM, theme sets and references to maps, audio, artwork and enemy sequences. Read `maps` as archive paths without extensions. |
| `<map>.pw_beat` | Timed groups in `beatData`. Each group has `time`, `targets`, `obstacles` and `dynamicObstacles`. Version 0.4 samples also have `sample` and `label`; the older official 0.3 file does without them. |
| `<map>.pw_event` | `tempoSections` in sample positions and named event tracks, including `NoBeat`, `Event` and, in the 0.4 samples, `GameplayProp`. |
| `<map>.pw_geo` | Baked geometry in `chunkData` and `chunkSlices`. *Seven Nation Army* has a 149-byte geometry file with empty vertex and triangle arrays. Other releases have much larger geometry. |
| `*.pw_art` | Scene colors and prop data. The official export contains separate shared and per-difficulty files. |
| `*.pw_seq` | Named enemy sequences referenced by targets. In a built level: the definitions, copied from the player's own game. In a level shared without audio: the names only (see "How the game reads a scene"). |
| `do_not_ship.pw_meta` | Editor information such as world sections, decor and volumes. All five samples include it. |
| Audio and artwork | Four 0.4 community examples have Ogg Vorbis audio. Their art may be blank or point to a PNG. The official *The Fall* 0.3 export supplies `remixTarget` instead of a song file. |

The community samples each point to one root-level map. *The Fall* lists three maps with directories for Easy, Normal and Hard. Preserve filename case and nested map paths. Large geometry and art can be skipped when the task only needs a timeline.

Three of four version 0.4 community beat files include trailing commas before closing braces. Some editor data has them too. A reader can accept this punctuation outside strings. Numeric fields can be JSON numbers or numeric strings. Preserve unknown fields and files when editing an existing ZIP.

The observed `time` values are in seconds. In the 0.4 samples, `sample / time` matches the audio header at either 44,100 or 48,000 Hz. Tempo entries use `startSample`, `samplesPerBeat` and `beatsPerMeasure`. Encode the audio and calculate the sample fields against the same rate. The 0.4 maps include nonzero tempo offsets, so BPM alone does not fix the phase of a beat grid. The 0.3 export omits the per-row `sample` field. The v0.4 art files also have `secondsStart` and `secondsEnd`. Their integer `start` and `end` values in the reference archives are consistent with world coordinates at roughly three units per second, unlike the sample positions in beat and tempo files.

Static obstacles observed in the files use a `type` and a `placement`. Types include `Sidestep`, `LimboTall` and `LimboShort`. Placements include `Center`, `Left`, `Right`, `FarLeft`, `FarRight`, `EvenMoreLeft` and `EvenMoreRight`. Both limbo types appear at `Center`. A headset playtest is needed to judge clearance, readability and movement for the player. [Geomancer source](https://github.com/K-Klear/Geomancer/blob/main/modules/memory.lua)

## Reference scenes

The table counts authored objects in beat data. Limbo counts combine both limbo types. These are placement counts. Each player's shooting and settings affect their movement.

| Scene | Format | Duration | Targets | Sidesteps | Limbos |
| --- | --- | ---: | ---: | ---: | ---: |
| [The Fall, Easy](https://mod.io/g/pistol-whip/m/the-fall) | 0.3 | 2:32 | 113 | 12 | 0 |
| The Fall, Normal | 0.3 | 2:32 | 127 | 20 | 0 |
| The Fall, Hard | 0.3 | 2:32 | 160 | 39 | 0 |
| [Seven Nation Army](https://mod.io/g/pistol-whip/m/seven-nation-army) | 0.4 | 3:49 | 230 | 0 | 0 |
| [Everything Black](https://mod.io/g/pistol-whip/m/everything-black) | 0.4 | 3:49 | 193 | 6 | 2 |
| [John Wick Mode](https://mod.io/g/pistol-whip/m/na32451) | 0.4 | 3:06 | 202 | 17 | 3 |
| [Focus](https://mod.io/g/pistol-whip/m/focus) | 0.4 | 2:42 | 234 | 17 | 6 |

*The Fall* has roughly 3.3 times as many sidestep objects on Hard as on Easy. Target count increases from 113 to 160 over the same difficulty range. *Focus* places its 23 static obstacles between about 3.8 and 42.5 seconds, in a scene that lasts over two and a half minutes. To compare movement pacing across maps, chart when patterns occur and where the player gets a break. Whole-song counts mask those differences.

The requested playtest references are listed below. Cloudhead publishes their total enemy counts and BPM. [Cloudhead's scene list](https://pistolwhip.zendesk.com/hc/en-us/articles/6539617055764-Scene-List)

| Arcade scene | Length | BPM | Easy / Normal / Hard |
| --- | ---: | ---: | ---: |
| Shred | 4:53 | 128 | 168 / 225 / 228 |
| Religion | 5:36 | 130 | 229 / 284 / 387 |
| Majesty | 4:26 | 110 | 143 / 167 / 173 |

Cloudhead highlights ducking and weaving in *Shred*. Compare the prototype against that experience using the same settings, then repeat with Vengeance. Log where movement is clear or awkward and which sections should breathe. [Cloudhead's Shred launch post](https://www.cloudheadgames.com/post/new-scene-shred-marks-the-start-of-pistol-whip-s-overdrive-season) · [Cloudhead's modifier guide](https://pistolwhip.zendesk.com/hc/en-us/articles/6107471651220-Modifier-List)

## Reproducing the comparison

Open a listing above, find **Download Files Manually** on the scene page, and save the ZIP outside the repository or in the ignored `local-scenes/` directory. The analyzed downloads were `thefall-c5rv.zip`, `7nat-3yhw.zip`, `eb_ad-bavb.zip`, `johnwick-chw3.zip` and `focus-gyo3.zip`. Inspect them with `python3 -m gunkata path/to/scene.zip --json`. To judge the new exporter, verify a generated ZIP appears in **Remixes → Local**, starts with audio, follows the expected beat and contains the intended obstacles. [Cloudhead's local install guide](https://mod.io/g/pistol-whip/r/how-to-install-custom-scenes)


## Designing a world around the chart

Inspection of Cloudhead's Normal *The Fall* map shows 127 targets spread over seven columns and three height rows. Twelve beat groups carry multiple targets. The opening walks upward through rows −1, 0 and +1 on the same side before shifting sides. Its shared art contains twelve color sections and zero placed props. The visible level comes from the geometry file. The two city cuts use continuous native terrain and place high and low enemies to frame the entrances to named city landmarks. [The Fall](https://mod.io/g/pistol-whip/m/the-fall)

On the Quest build inspected in November 2026, four more official scene geometry sets were available in the installed game data. The counts below describe normal-difficulty geometry. A slice is a section of the scene along the direction of travel.

| Official scene | Geometry slices | Static prop instances | Observed design |
| --- | ---: | ---: | --- |
| Shred | 57 | 145 | Windows, doors, rooftop air conditioners and shop signs establish the scale of the street. |
| Religion | 65 | 0 | The route and its varying enclosure are built into the terrain. |
| Majesty | 52 | 398 | Groups of trees, window details and wall-mounted swords distinguish locations. |
| The High Priestess | 33 | 338 | Trees dominate the route, with eleven cemetery lamps among the landmarks. |

The revised worlds use original geometry at three distances. The central travel surface and raised shoulders establish the road, buildings and gates frame the encounters, and a second row of silhouettes extends to the horizon. Covered passages alternate solid supports and open bays. These features are serialized into the scene. Cloudhead describes designing the musical cues and climactic action of its 2089 campaign together. [Cloudhead on creating 2089](https://blog.playstation.com/2021/01/26/inside-the-creation-of-pistol-whips-cinematic-ps-vr-campaign-2089/)

The community charts offer several ways to stage a landmark. *Everything Black* uses 78 Far targets out of 193 and places pairs or larger groups at 23 timestamps. *John Wick Mode* uses 42 Near targets out of 202 and groups multiple targets at 36 timestamps. *Focus* packs its static dodges into the opening section. A city encounter can use that contrast in depth or a deliberate rest to direct the player's gaze toward a bridge or passing vehicle. [Everything Black](https://mod.io/g/pistol-whip/m/everything-black) · [John Wick Mode](https://mod.io/g/pistol-whip/m/na32451) · [Focus](https://mod.io/g/pistol-whip/m/focus)

Both first-generation song builds contained 46 emissive rail props with five perpendicular crossbars apiece. The lit mesh used `LiveMat_Glow` and emitted both windings with identical normals. Reference city prop meshes use `(DoNotEdit)LiveMat_Glow` with outward-facing triangles. The revised scenes remove the crossbars, use the reference material name, and check that triangle normals agree with face winding. The precise cause of the two-eye artifact still requires an in-game comparison.


## How the game reads a scene

These points come from the game's level loader and from decoding the built-in charts on one Quest installation of 1.6.0.2. They replace earlier estimates in this document.

- **Grid.** A target stands at x = column × 3 m and y = row × 4 m. Near, Middle and Far are 4, 12 and 24 m ahead of where the player is at the cue time. The player moves at 3 m/s. `enemyOffset` is a local position and rotation applied on top.
- **Cue time.** A cue is the moment the enemy reaches its action point. It spawns earlier by `playerActionLerp` × the sequence's duration. `__DefaultEnemySequence` arrives on the cue and first fires half a second later.
- **Sequences.** The game keeps its own sequence dictionary and skips any sequence in a scene whose name it already has. A sequence with a new name loads without timing or movement, so the enemy simply appears at its action point. Use the stock names. The definitions are the game's data and are not in this repository: `python3 -m gunkata setup --game-file main.2105.com.cloudheadgames.pistolwhip.obb` reads the 115 sequences in the game's sequence database out of your own copy (1.6.0.2) into `local-data/sequences.json`, which is git-ignored, and a build fails with that instruction when the file is missing. A level's `.pw_seq` file then carries only the definitions its targets name (five in *Grid Pursuit*), copied from that cache. The game ignores them, since it knows those names; the desktop tools (`tools/preview_scene.py`, `tools/check_sightlines.py`, `tools/check_contacts.py`) read run-in distance and lead time from them. A community level exported from the developer's level editor carries an 80-entry dictionary; the extraction reproduces those 80 value for value (same names, order, numbers), and the other 35 are sequences the game has and that export did not list. Not tried in a headset: a level whose `.pw_seq` leaves out a stock name its targets use, or lists it with no actions.
- **Sequences in a shared level.** The definitions are the game's data, so a level shared without audio carries none: `tools/share_level.py pack` replaces the `.pw_seq` file with a stub, `{"version":"0.4","sequences":[{"name":"__DefaultEnemySequence"},…]}`, and `validate` rejects a share whose level files hold any object with an `enemyAction` or `playerActionLerp` key, or an `enemySequence` that is not text (a target's `enemySequence` is the name, as text, and is allowed). `install` and the desktop app put the definitions back from the player's own cache before the level goes to a headset, so what the game is given is the built level, byte for byte in the dictionary. A stub is never sent to a headset: whether the game accepts one is the untried case above. If a headset test shows it does, installing would no longer need the game file. [docs/sharing.md](sharing.md), "No game data in sequences", has the exact rule.
- **Shield guards.** The built-in charts place them in column 0 at Middle range with `__DefaultShieldRun` and an offset of −11 m, so the guard finishes its run a metre in front of the rail on the cue. `shielded: True` is different: a bubble of extra hit points on an enemy that can still be shot.
- **Obstacles.** Pillars are 0.75 m wide at x = ±0.375 (Left, Right), ±0.6 (FarLeft, FarRight), ±0.7 (EvenMoreLeft, EvenMoreRight) or 0 (Center). The tall and short duck bars have their undersides at 1.525 m and 1.375 m.
- **Scripted tweens.** Steps run one after another on one object: `T` and `S` are linear on local position and scale, `R` is the shortest arc between local Euler angles. Nothing is applied until the event fires. Two motions at once need two objects.
- **Events.** Each firing of an event goes to a single listening part, which then stops listening. A prop with several moving parts, or several placed copies, needs the event once for each. The exporter writes those repeats on consecutive samples.
- **Culling.** A range `lo,hi` is in 16 m slices and is active while the player is between them, extended by the camera's draw distance. A part that is culled when its event fires never moves, so animated props get a range that starts before their first cue.
- **Shootable props.** The loader has a `TweenOnKill` component but ignores its target list in this build. Enemy models come only from the built-in enemy sets.
- **Rising obstacles.** A `dynamicObstacles` entry takes strings: `type`, `localOffset` "x,y,z", `rotation` "x,y,z,w", `count`, `spacing`, `startPoint`, `duration` and `isStatic`. It only rises if the obstacle set's prefab carries the game's `DynamicObstacleRise` component; otherwise it is placed as an ordinary obstacle. Read from the game data: every Sidestep, LimboTall, LimboShort and Wall in the **Rocks** set has it (colliders identical to Normal's); EarthCracker and Train have it on limbo bars only; Normal, Castle, Vaporwave, ShredPipes and the rest do not. With duration 0 the obstacle is buried 4.5 m down, starts rising 2 s before its cue on a curve that keeps it underground until the last 0.4 s (pillar) or 0.2 s (bar), and is fully up on the cue. Nothing marks the lane beforehand.
- **Raised enemies.** Rows are 4 m apart and nothing is built under a raised enemy in a custom scene, so the scene has to supply a perch.
- **Empty groups.** Leave out any culling range that has no members.
- **The level list.** The Local list is built by deserialising each `mix/<name>/level.pw` into a typed record, inside a catch-all that silently skips a level on any error. Nothing else is read until the level is played. Every field is a string or list except `previewTime`, which is a 32-bit integer: `197.5` there removes the level from the list.
- **Colour cues.** An entry of `colors` in the art file has `start` and `end` in world units (three a second), `secondsStart` and `secondsEnd`, the four colours and `transitionTime`, the seconds the fade into it takes. The 0.4 parser reads both the units and the seconds. A published community level (*Everything Black*) carries 53 cues, some a third of a second long with a fade of 0 or 0.1 s and unit fields that do not match their seconds, so the seconds are what times a cue and short hard cuts play. `gunkata/lighting.py` stays inside that: at most 44 cues, none under half a second. Not yet confirmed in a headset for these levels: forty cues in one song, and a per-cue `enemyColor` that changes during play.
- **A file the game does not name.** A level built with enemies of its own carries one more entry, `gunkata.pw_meta`: the asset packs it needs, by id, version and sha256 ([packs.md](packs.md)). `level.pw` names no such file, as it names no `do_not_ship.pw_meta`, so the loader has no reason to open it; the share tool and the desktop app read it. Not yet confirmed in a headset: that a level with this extra entry imports like any other.
- **One chart per scene.** The 0.4 loader takes the first entry of `maps`, and loads that one `.pw_beat`, `.pw_event` and `.pw_geo` for Easy, Normal and Hard alike; it does not read a `difficulty` key. (Read from the decompiled loader, `Version0p4JsonParser.ImportLevelDataMultiThreaded`; the three-map layout of *The Fall* belongs to the 0.3 format, which plays a built-in song.) A scene therefore cannot carry three charts. `python3 -m gunkata cinematic ... --difficulty Easy` builds the thinned chart as a scene of its own, titled with the difficulty.
