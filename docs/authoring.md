Superseded: an earlier workflow that produced weaker levels; see [CLAUDE.md](../CLAUDE.md).

# Authoring player actions from local audio

> Older route: a JSON plan compiled by `python3 -m gunkata chart`. It still works, but the example levels and the workflow in [CLAUDE.md](../CLAUDE.md) use the phrase notation of `gunkata/chartkit.py` instead ([charting.md](charting.md)).

Gunkata separates three decisions. Audio analysis finds attacks and changes in intensity. You and your authoring model choose which sounds deserve a shot, punch, duck, or sidestep. The compiler validates spacing and places targets early enough for their intended beat.

## Try the built-in recording

Install Python 3.9 or newer, FFmpeg, and NumPy. Run the commands from the project directory.

```sh
python3 -m pip install numpy
python3 -c 'from gunkata.audio import make_demo; make_demo("practice.wav")'
python3 -m gunkata rhythm practice.wav --bpm 120 --offset 0 -o rhythm.json
python3 -m gunkata chart examples/practice-chart.json "After the Signal.zip" --audio practice.wav --rhythm rhythm.json
```

For your own song, substitute its local path. Send the rhythm JSON and the example chart to ChatGPT or another model and save its revised plan as JSON. Gunkata reads both files locally and needs no model credentials. A compiled plan uses the included open route and also works as a timing prototype before a world is built. Music stays in the game ZIP that you build locally. [Quest 3 install guide](quest.md)

## Prompt to adapt

> Write a Gunkata action chart using the attached rhythm analysis and example plan. Use exact seconds from this recording for `actions[].at`. These are times for the player to act. Describe which audible signal tells the player when to move in each section. Use tight shots for fast attacks. Give bigger movements enough time to shift weight, stand back up, or bring a hand back. Group lateral moves and ducks where the phrase can carry them, with simpler gunplay between groups. When the rhythm gets sparse, let the player hold a stance or ride through a reveal. Give each motion a readable approach. Return the plan JSON.

## Plan fields

| Field | Values |
| --- | --- |
| `title`, `artist` | Title required, artist optional |
| `bpm`, `offset` | Main tempo and first beat in seconds. Offset defaults to zero |
| `tempo_sections` | Optional list of `{start, bpm}` changes. First entry matches the main tempo and offset |
| `sections` | Consecutive `{name, start, end}` sections spanning the recording |
| `actions` | Items with `at` in seconds, `kind`, and `lane` |
| Shot | `kind: "shoot"`, lane `left`, `center`, or `right`. Optional `lead` from 0–3 s, `distance` near/middle/far, or `enemy` normal/armored |
| Punch | `kind: "punch"`, lane `left`, `center`, or `right`. Optional `hand` left/right or `enemy` normal/armored/shield |
| Movement | `kind: "duck"` with center lane, or `kind: "sidestep"` with left/right lane indicating the open side |

The compiler reports the specific input rows when actions conflict. Same-hand punches require at least 650 ms. Alternating hands have a shorter minimum. Aiming across the player’s field of view gets more time than firing twice into the same lane. These are authoring checks. Actual melee reach and obstacle timing still need a headset pass.

The compiler reports each section's shots, close-range strikes, and movement cues. It also reports the peak in any eight-second window and how much gunplay continues during the longest gap between movement cues. The optional `--rhythm rhythm.json` check reports how many intended actions are within 55 ms of a detected attack. The report is a review aid. Targets can be shot early in-game, and Brawler applies to the whole run. [Cloudhead’s game guide](https://www.cloudheadgames.com/post/how-to-play-pistol-whip-everything-you-ve-ever-wanted-to-know)

## Choreography from first-party charts

Gunkata compared 123 charts across the 41 playable scenes in one Quest installation. The serialized cues agreed with the game's separate music timing tracks within 1 ms. In the Normal charts, the median scene has 9.5 distinct static movement cues per minute and peaks at 9 in eight seconds. The median longest internal gap between movement cues is 34.2 seconds. There are about 41 target spawns in that gap in a typical scene. Counts of distinct static timings exclude moving hazards and combine multiple objects at the same timestamp.

The audio check used the recordings from that installation. Across the 41 Normal charts, 1,207 of 1,593 placed static movement cues land within 50 ms of an independently detected acoustic attack. Moving every cue 0.31 beat earlier and later gives a 29.1% match, compared with 75.8% at the original times. This measures a link between the chart and the soundtrack. Collision and the player's response can occur at different times.

For a second comparison, a burst is three or more distinct static obstacle times with at most two local beats between adjacent cues. The Normal charts put 70% of their static cues in these bursts. Within clear adjacent lateral cues, 84% reverse direction. After 89% of the bursts with a following obstacle, the next obstacle is at least four beats away. When an unambiguous lateral target spawns within one beat of a burst sidestep, 42 of 48 are on the open side. Use this qualified sample as a direction for staging nearby gunplay. The player can take the shot early or late.

| Normal chart | Static movement cues | Peak in eight seconds | Median spacing | Longest movement gap | Targets spawned during that gap |
| --- | ---: | ---: | ---: | ---: | ---: |
| The Fall | 19 | 4 | 2.857 s | 41.714 s | 43 |
| Shred | 81 | 9 | 0.938 s | 64.219 s | 45 |
| Religion | 62 | 8 | 0.923 s | 62.308 s | 70 |
| Majesty | 60 | 11 | 0.750 s | 90.750 s | 57 |
| Work | 65 | 12 | 0.698 s | 43.953 s | 58 |

Cloudhead’s editable sample *The Fall* places Normal movement cues on whole beats at 105 BPM, with a median of five beats between cues and a most common interval of four beats. Hard doubles the density across sections and reaches seven distinct cues in an eight-second window. Normal also commonly schedules conditional enemy return fire 0.25 seconds after a target appears. The cue timestamp tells you when the editor places the obstacle or spawns the target. Enemy travel, time to aim, and the player’s choice of when to shoot still affect when the action happens.
[The Fall sample](https://mod.io/g/pistol-whip/m/the-fall) · [Pistol Mix editor guide](https://mod.io/g/pistol-whip/r/official-pistol-mix-how-to-guide)

Review a scene in four passes.

1. **Music.** Find the recording's pulse, phase changes, and phrase accents. Mark what the player can hear, such as an isolated snare, the bass disappearing, or the drums coming back. Choose the accent and the intended response before deciding when to show the target.
2. **Player motion.** Track aiming, close contact, and whole-body movement separately. Reserve a sequence with enough consecutive accents for ducking and shifting weight. Let aimed shots carry some of the rest between movement sequences. Choose a local eight-second peak that fits the phrase and the desired exertion.
3. **Space and contact.** Follow the camera at the game's 3 m/s rail speed. Review the exported mesh, collider, and target sequence together. The stock sidestep pillar starts at world y=0. A close guard needs visible footing, a clear approach, and enough time within reach to get a genuine swing. Sample around the musical accent and test the landing in the headset. [Cloudhead on movement speed](https://www.reddit.com/r/OculusQuest/comments/kalkt5/were_cloudhead_games_the_vr_studio_behind_pistol/)
4. **Cinematic attention.** Build pressure ahead of a reveal. Inspect any four-second gap in play and decide what the player should be looking at. Test the view on the exact recording with Bulletproof, then play with full input to confirm approach, reach, timing and recovery. Cloudhead’s Play & Place editor allows cues to be placed in real time. [Cloudhead on Play & Place](https://www.cloudheadgames.com/post/calling-all-modders-new-update-for-pistol-mix-makes-modding-easier-than-ever)

Show the obstacle or building movement early enough to read the opening. Use the musical accent for the body's arrival in the intended position. The amount of lead time matters more for a duck or full reversal than for a shot already in the player's line of aim. Studies of rhythmic action distinguish preparation from the stroke itself, and a VR study found stronger urge to move when audio and visual motion shared a stable rhythm. [Movement preparation study](https://pmc.ncbi.nlm.nih.gov/articles/PMC4507973/) · [VR synchrony study](https://link.springer.com/article/10.1007/s10055-026-01356-9)

Run the aggregate comparison on editable Remix ZIPs you already have. Its counts describe authored spawns and obstacle cues. The CLI plan summary above describes intended player actions.

```sh
python3 tools/compare_charts.py "The Fall.zip" "My Remix.zip"
python3 tools/review_choreography.py --track derezzed --duration 105.047 --rhythm rhythm.json --strict-focus
python3 tools/review_choreography.py --plan examples/practice-chart.json --duration 32
python3 tools/check_contacts.py "Derezzed - Grid Pursuit v12.zip" --track derezzed --difficulty Hard
```

Review reports flag long gaps without any play or scenery cue and check whether named set pieces have enough lead-in and a viewing window clear of scheduled return fire. The onset check uses movement cues and explicit intended contacts. An attack count uses the intended input time when specified and falls back to the enemy's reveal time otherwise. The contact tool independently checks the exported poses and terrain around the track's intended strikes.

## Audio and movement references

- `rhythm` computes rises in three frequency bands and two-second energy windows. A bass attack can mark the kick while a bright attack catches a staccato synth accent. Compare attack positions with the energy windows before assigning a movement. The estimated beat grid is a separate annotation. [librosa’s onset detection guide](https://librosa.org/doc/main/auto_tutorials/01-intro/05-onsets.html)
- For live drums, tempo changes, or uncertain downbeats, optionally run `beat_this song.mp3 -o song.beats` and pass `--beat-file song.beats` to `rhythm`. This adds an independently tracked pulse and downbeats. Beat This! runs on your computer and has its own Python and PyTorch requirements. [Beat This! source and setup](https://github.com/CPJKU/beat_this)
- Dance Dance Convolution separates step timing from step selection. The same split is useful here because a musical attack can support a different motion depending on what the player's hands and body just did. [Dance Dance Convolution paper](https://proceedings.mlr.press/v70/donahue17a.html)
