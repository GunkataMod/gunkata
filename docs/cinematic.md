Superseded: an earlier workflow that produced weaker levels; see [CLAUDE.md](../CLAUDE.md).

# Cinematic scenes

> Older notes: the brief and the first staging of the example levels, written before `gunkata/chartkit.py` and the measured study. The method now in use is [charting.md](charting.md) and [worlds.md](worlds.md); where this page disagrees with them, they are right.

Give each scene a recognisable opening, a movement pattern the player learns, a moment of quiet, and a payoff. Pick the musical landmarks by ear against the exact audio file. Use the beat grid for individual placements and tie each change in lighting or movement to a phrase the player can hear.

## Soundtrack shortlist

These are references for private, locally authored scenes. **Derezzed** is the short electric-bike chase. **Genesis** suits a slower entrance and a big reveal. **Blood Code** gives a sustained chase. The play ideas below are original and can also work against another track with a similar structure.

| Track | Scene idea |
| --- | --- |
| Justice · **Genesis** | **Hotel After Hours.** Give the opening brass room in the lobby. Let the full groove bring in cross-floor and catwalk encounters, then leave space for the service corridor. [Justice and Ed Banger](https://etjusticepourtous.bandcamp.com/track/genesis-1) |
| Le Castle Vania · **Blood Code** | **After Hours.** Open with pairs across two lit lanes. Alternate four-bar bursts with a bar of space and reserve the first duck for a clear drum accent. Let the last return call back the opening pair at a higher pace. [Artist and Lakeshore Records](https://lecastlevania.bandcamp.com/track/blood-code) |
| Le Castle Vania · **LED Spirals (Extended Version)** | **Signal Sweep.** Put successive targets in adjacent lanes so they sweep across the player's view. Reverse the sweep when the phrase returns and give each reversal a clean sidestep. Choose the extended recording before marking timestamps. [Artist's official extended version](https://www.youtube.com/watch?v=7Pv0u7uMn-g) |
| Gesaffelstein · **PURSUIT** | **Foundry.** Use tight groups with a beat of space after each group. Repeat an alternating sidestep route through short, readable sections. Use a single amber change to mark the arrival of the full beat. [Official artist video](https://www.youtube.com/watch?v=oRSijEW_cDM) |
| Carpenter Brut · **Turbo Killer** | **Redline.** Establish a repeated duck and sidestep motif, then add target variety when the big synth line returns. Leave some subdivisions empty so players hear the lead and have time to move. [Artist and No Quarter Prod](https://carpenterbrut.bandcamp.com/track/turbo-killer) |
| Daft Punk · **Derezzed** | **Grid Pursuit.** Use quick pairs and lane swaps through the arena, then make room for riders on both sides of the course. [Daft Punk soundtrack page](https://www.daftpunk.com/tron/) |
| Nerdburglars · **For The Emperor** | **Scrap Basilica.** A trench approach gives way to a fortified junkyard. The drums return as a carrier crosses overhead. [Artist recording](https://www.youtube.com/watch?v=WNZiPMfCppU) |
| Danger · **1789 Records** | **Relay.** Use a sparse horizontal pattern for the opening, graduate to a three-lane sequence, then bring back the sparse pattern in a new palette. Use the contrast to make the last section feel like a second location. [Artist release](https://2emedanger.bandcamp.com/track/1789-records) |

Import the exact recording the player supplies, then confirm the first downbeat and mark the transitions in that recording. The album, film, and extended edits can have different timelines. Keep commercial audio and artwork in the local project. For a distributable Gunkata starter scene, compose and render an original track with original or cleared sounds. Credit the author and record the audio’s license separately from the code license. CC0 is one option if the contributors want to dedicate their original score to the public domain. [Creative Commons CC0](https://creativecommons.org/publicdomain/zero/1.0/)

## Night Run · an original 96-second scene

At 120 BPM in 4/4, each bar lasts two seconds. Use a four-bar motif with a low synth pulse, an identifiable snare, and a short melodic answer. Bring that figure back across four acts, changing its sound and the player's movement each time.

| Time and bars | Music and lighting | Choreography |
| --- | --- | --- |
| 0–16 s · **Arrival** · 1–8 | Start with a filtered bass pulse and a distant metallic accent. Use indigo and a cyan guide line. | Give the opening two bars air. Introduce separated targets across the three lanes, with room to see the route before the first movement cue. |
| 16–48 s · **Pursuit** · 9–24 | Bring in the full kick and bass at 16 s. Shift the stage from indigo to violet. | Introduce an eight-second phrase with a short target group, a duck or a sidestep, and space to recover. Repeat the phrase mirrored. Use 24, 32, and 40 s as landmarks and thin the pattern approaching 48 s. |
| 48–64 s · **Blackout** · 25–32 | Pull out the full kick at 48 s. Deepen the background to blue-black while keeping the floor, targets, and obstacles visible in teal. Bring back a rising pulse just before 64 s. | Leave 48–56 s clear for recovery. Reintroduce one or two visible targets, then clear the final beats before the reveal. |
| 64–96 s · **Finale** · 33–48 | Reintroduce the bass, drums, and original motif together at 64 s. Open into warm white and gold. Resolve the chord near the end. | Start the reveal with space to see the new stage. Return to the pursuit phrase with a mirrored variation and a duck on a clear accent. Put the last target phrase near 88 s, then let the player ride out the resolution. |

Keep targets readable through colour changes. Pair the reveal with one deliberate transition, leave room between movement cues, and use target lanes already proven in Practice Circuit. Treat the time markers as landmarks for what the player should experience, then adjust exported placement times after watching the target sequence and obstacles in the headset. Art and geometry can advance in separate playtests.

Play the first cut with the default Style and again with Vengeance. At 16, 48, and 64 seconds, log whether the music, colour, and movement feel like one cue. Compare each mirrored phrase for readability, note any duck or sidestep that arrives too soon, and check if return fire obscures the next cue. A strong first cut has a visible route through Blackout, a recognisable change at the Finale, and a clean run to the results screen. See the [Quest playtest guide](quest.md).


## Build the scenes

**Night Run** pairs its original score with ion bikes and relay towers. Use `--motion` to add a moving bike at the 64-second finale. **Iron Siege** uses a separate original 96-second score and an armored-wave chart. Use `--battlefield` to build it.

```sh
python3 -m gunkata cinematic "Night Run.zip" --motion
python3 -m gunkata cinematic "Iron Siege.zip" --battlefield
python3 -m gunkata cinematic "Derezzed - Grid Pursuit v12.zip" --track derezzed --audio "/path/to/Derezzed.mp3"
python3 -m gunkata cinematic "Genesis - Hotel After Hours v8.zip" --track genesis --audio "/path/to/Genesis.mp3"
python3 -m gunkata cinematic "For The Emperor - Scrap Basilica v11.zip" --track emperor --audio "/path/to/For The Emperor.mp3"
```

The private builds embed your supplied recording and enable their scripted set pieces by default. Match the recording lengths and landmarks below when selecting an edit.

| Private scene | Recording | Route and musical entrances |
| --- | --- | --- |
| **Derezzed - Grid Pursuit v12** | 105.047 s, 120 BPM, first pulse at 0.170 s | Riders enter at 37.170 and 69.170 s. The launch locks rise at 11.170 s, and the relay opens during the drum break at 79.170 s. The carrier enters at 92.170 s and breaks apart at 99.170 s. Its falling panel leads into a right sidestep at 100.307 s and a final duck. |
| **Genesis - Hotel After Hours v8** | 235.009 s, main grid at 117 BPM, first pulse at 0.230 s | Brass leads through the lobby. The chandelier opens at the ballroom drop at 38.692 s. A gallery mirrorball breaks apart at 160.874 s. The lift opens at 184.845 s. The getaway car moves on the kick at 227.254 s and hits the security gate at 232.127 s with the route clear of attack cues. |
| **For The Emperor - Scrap Basilica v11** | 259.738 s, 150 BPM, first grid at 0.070 s | Cross the shelled trench, a ruined foundry, and a nave with a pierced rose window. A tracked engine advances on the skyline at 160.435 s. The carrier crosses in front of the breach and breaks apart at 202.405 s. Two sentries arrive at 204.815 s before the gate opens at 205.613 s. Duck the falling lintel at 208.910 s. |

Scrap Basilica uses the stock Castle preset for its obstacle visuals and world materials. The tested Castle duck bars and sidestep pillars share the Normal preset's collision planes. The scene's original scenery draws on the pointed stonework of Sector Imperialis, shrines built into industrial sites, and the mismatched plates and barricades of Octarius. [Sector Imperialis and the Manufactorum](https://www.warhammer-community.com/en-gb/articles/lv57psru/sunday-preview-build-a-massive-battlefield-with-made-to-order-terrain/) · [Octarius scrap terrain](https://www.warhammer-community.com/en-gb/articles/lPYTpJNV/bring-an-ork-scrap-town-to-life-with-the-terrain-in-kill-team-octarius/)

Grid Pursuit runs seven dodges and two whips on the viaduct. The ships bank into the center at 58.327 and 62.174 seconds. Duck under the first and rise into a left-side guard at 59.176. The second leads to a right-side guard at 63.171. After the rider, alternate the dodge and whip left, right, and left from 72.176 to 77.180 seconds. In the finale, moving fins arrive on the blocked sides at 95.670 and 97.170. Native bars and pillars handle contact and scoring. Hotel After Hours repeats a sidestep and duck every 8.2 seconds in the gallery, switching sides on each round. Grid Pursuit Hard adds 24 enemies across the arena and the carrier approach, reaching 21 target spawns in eight seconds. Scrap Basilica stages seven body cues in its busiest eight seconds. Its carrier fracture gets a clear viewing window.

## Close-range sequences

The charts place shooting targets ahead of their intended notes. A close guard moves toward the rail and holds its relative position through the intended strike. The six new Grid counters use 0.55-second windows. The route is at world y=0, where the native dodge barriers start. The Grid riders approach on their bikes.

| Scene | First passage | Second passage |
| --- | --- | --- |
| **Grid Pursuit** | Right, left, right whips at 49.189, 49.940, and 50.692 s, then alternating shots and right whips | The figure returns as left, right, left whips at 66.429, 67.182, and 67.936 s ahead of the rider |
| **Hotel After Hours** | Two shots and a whip from 48.809 to 49.847 s, mirrored from 52.910 to 53.952 s | Three gallery rounds from 2:18 combine a shot, sidestep, duck, another shot, and a diagonal whip |
| **Scrap Basilica** | The walker forces ducks and a sidestep, then sends shield guards at 66.449, 69.672, and 72.470 s | Dodge the rig’s plate at 249.653 s, counter right at 250.446 s, and duck the yoke at 251.668 s before the final shield at 253.055 s |

Use **Pistol** to combine shooting with pistol whips, or choose **Styles → Weapon Type → Brawler** for punches throughout the scene. Desktop checks verify the approach and estimated range. A headset run is needed to verify the contact timing. [Cloudhead’s weapon guide](https://pistolwhip.zendesk.com/hc/en-us/articles/6107471651220-Modifier-List) · [Cloudhead’s enemy guide](https://pistolwhip.zendesk.com/hc/en-us/articles/9188949835412-Enemy-List)

Pistol Mix exposes Decor Sets and imports OBJ props. Published scene packages contain mesh data for their placed props, including props with stock-looking names. Stock enemy sets and decor are separate. The exporter can place original models with optional transform cues, while enemy meshes use the game's supported sets. [Official Pistol Mix guide](https://mod.io/g/pistol-whip/r/official-pistol-mix-how-to-guide) · [Pistol Mix FAQ](https://mod.io/g/pistol-whip/r/pistol-mix-faqs)

## Verify before a gameplay pass

Inspect the ZIP, decode the soundtrack, and check that placed objects resolve to embedded meshes. Check that each scenery cue is paired with the intended event receiver. Use local import for a headset visual pass. **Bulletproof** lets you observe the route with the controllers idle after starting the scene. XR Operator's Pose and Touch automation requires integration inside a development build. [Cloudhead on Bulletproof](https://www.cloudheadgames.com/post/how-to-play-pistol-whip-everything-you-ve-ever-wanted-to-know) · [Meta XR Operator requirements](https://developers.meta.com/vr/documentation/unity/meta-xr-operator/quest/)

## Desktop geometry preview

Install NumPy and Pillow 10.1 or newer to run the desktop preview. MP4 export uses FFmpeg with the `libx264` encoder.

```sh
python3 -m pip install numpy 'Pillow>=10.1'
python3 tools/preview_scene.py "Derezzed - Grid Pursuit v12.zip" preview.png --times 36.17 37.17 38.17 --stereo 38.17 --encounters --motion-event GunkataGridOncoming1 --report preview.json
```

Use `--motion-event EVENT_ID` to add frames before and after a scripted cue. Use `--encounters` for estimated target markers, and add `--clip preview.mp4 --clip-range 35 41 --fps 10` for a silent moving-camera clip. The JSON report records camera positions, event times, and potential camera contacts with scenery. Pass `--overwrite` when refreshing existing outputs.

The preview projects exported props and world meshes from a desktop camera and interpolates supported position, rotation, and scale cues. The game supplies the final shaders, enemy rig, and behavior. In Grid Pursuit, each rider uses a game enemy sequence synchronized with a separate animated bike model. Desktop checks can compare the seat and target's estimated position. Confirm the pose, aim, shot response, and behavior when the rider is defeated in the headset.

## Desktop sightlines and footing

```sh
python3 tools/check_sightlines.py "Genesis - Hotel After Hours v8.zip" --lean 0.3
```

The checker traces both eyes to each target's estimated torso and head against the exported geometry, at spawn and one second later by default. It also probes the geometry directly under the target's feet. Use `--marked-only` to check named encounters or `--json` for ray hits and support details. The exporter adds native ground collision beneath authored raised targets where a visible static platform supports them.

| Scene | Targets | Movement cues | Clear desktop snapshots |
| --- | ---: | ---: | ---: |
| **Grid Pursuit v12 Normal** | 88 | 24 | See strike-window checks |
| **Grid Pursuit v12 Hard** | 112 | 24 | See strike-window checks |
| **Hotel After Hours v8** | 182 | 23 | 364 of 364 |
| **Scrap Basilica v11** | 203 | 49 | Clear at the intended actions |

Hotel counts use the default centered camera at a Y position of 1.65 world units, with two snapshots per target. Scrap Basilica was checked at each intended action and sampled on approach from three eye heights. A Grid ship can briefly hide a guard on approach. Its six counter windows were separately checked at three heights and from the intended lean as well as the centerline. Headset playtesting checks actual positions, incoming fire, movement timing, and performance. See the [Quest 3 playtest guide](quest.md).
