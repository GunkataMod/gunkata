# Charting a scene that plays like a built-in one

> **Superseded as a method.** This guide was the core of the old workflow: write the chart first, from an automatic draft, and fit the world round it. That workflow produced subpar results and is replaced by the place-first workflow in [CLAUDE.md](../CLAUDE.md) (hear, talk, design on paper, critique, places first, enemies on anchors, gates, desk review, one headset run). Several of its rules were wrong when measured against the built-in levels; [lessons/rules.md](lessons/rules.md) has each verdict and corrected wording, and [lessons/](lessons/README.md) carries the conclusions that hold. What is still current here: the phrase notation, "Stock sequences" and "Things that cost a playtest to learn", which step 7 of the new workflow uses to write a chart from the design.

This guide is the working method behind the three song scenes in `gunkata/scenes.py`. It is written so that a person, or an assistant such as Claude pointed at this repository, can chart a new song and get something that flows. The numbers come from decoding every built-in chart on one Quest installation of Pistol Whip 1.6.0.2 (153 charts) and from the game's level loader. [How the game reads a scene](format.md#how-the-game-reads-a-scene) lists the loader rules.

[From the music to the chart](music_to_chart.md) is the measured study behind every statement here about *when* the built-in charts do something: all 43 Hard charts laid on their own recordings. Where this guide gives a percentage with a count, it is from that study and `tools/official_study/rules.json` holds it. Three habits of this project are not what the built-in charts do. They are kept on purpose and listed under [Where this project departs on purpose](#where-this-project-departs-on-purpose).

[Figures, identity and variety](patterns.md) is the layer above this guide: the figures a passage is made of, what makes each built-in level feel like itself, and how this project's first nine levels came out alike. Read it before choosing what a level's passages are. Where it and this guide differ on what a passage should contain, it is the later measurement.

## What makes a chart flow

A good chart is a sequence of body positions, each of which sets up the next. The built-in charts do this with a small set of habits.

- **A passage is given to one verb.** In the median built-in chart 60% of four-bar blocks are 85% or more shooting, striking or dodging alone, and blocks that mix all three are rare (90th percentile 5%). Punch sequences are runs of four to eighteen strikes, dodge sequences a bar to seven of leans and squats, and a shooting passage can run twenty to forty shots. Contrast comes from changing the verb or the figure between passages, not inside every bar ([patterns.md](patterns.md#the-short-version)). The verb is the passage's spine, not all of it: taken literally the rule cost the fun ([patterns.md, "Feel"](patterns.md#feel-what-the-one-verb-rechart-lost)). Inside a passage, strikes still hand over to shots, the loud bars keep a one-beat pulse, and a punch run is a rhythmic cell.
- **Make the moves full, and rest them.** The built-in charts the player calls tens for physicality ask two things at once (the Near enemy on the beat the lean opens, a duck under a wall, a pillar with a bar: compound dodges), put leans, ducks and strikes on the drummer's hits, rest the body in the quiet bars and build each passage from a cell that repeats and grows. Our levels move the body as often but one thing at a time, evenly, quiet bars included ([patterns.md, "What the tens do"](patterns.md#what-the-tens-do-the-body-locked-to-the-music)). Write against the note-level sheet (`tools/score_sheet.py`) and check with `tools/feel_check.py`.
- **A level has an identity of its own.** Each built-in level stands out on one to three axes, a different set for each level. Choose the level's identity before you chart ([patterns.md, "Choosing an identity"](patterns.md#choosing-an-identity-for-a-level)) and keep its workout up ([patterns.md, "Keep the body working"](patterns.md#keep-the-body-working)).
- **Strikes hand over to shots.** The close-quarters passages are groups of two to four shield guards, a beat or half a beat apart, often centred (half of all built-in guards are `s0`), followed by shots. In the melee levels a median 29% of strikes (16 to 54%; *Good News* 67%) have a shot as the moment just before or after; a bare run of eight or more is one level's signature (*Majesty*, *Shred*), not the way every punch passage is written. *Good News* repeats "strike, strike, strike, shot, shot, shot" with the shots stepping out to one side, then mirrors it. Across all the built-in charts the shot after a run lands on the last strike's side as often as on the other (19 and 21 times): there is no rule about its direction.
- **Strikes belong to the body of a loud section, not to its edges.** In the seven melee levels a bar holds a strike 17% of the time, a bar of a level jump 10%, a bar where the music falls away 4%, and the bar before a drop never (0 of 28). No built-in chart has a strike in a quiet bar (0 of 107). Strikes come in short runs (43 singles, 34 pairs, 12 triples) with shots either side. Do not build strikes into a drop.
- **Leans carry strikes.** *Majesty* puts a guard on the open side of each pillar in a slalom, so the lean and the strike are one motion.
- **Aim moves a little, not a lot.** From one enemy to the next, the built-in charts stay put 30% of the time, move to a neighbouring column 35%, cross the body 25% and jump further 9%. Sweeps rarely run past four enemies.
- **Height is part of the sweep.** A fifth of enemies are one row up (4 m) and Far enemies are usually raised. A sweep that ends up and out reads as one gesture.
- **Phrases are eight beats and they repeat.** A phrase comes back mirrored or with one element changed. Three quarters of obstacle beats carry no enemy. Ducks and leans have no reliable place in the phrase: do not close every phrase on one.
- **Walls and heavies on beat 1 or 5 are a preference, not borne out by the built-in levels** ([audit](lessons/rules.md)). Walls (three or more enemies on one cue): 28% on beat 1 and 17% on beat 5, against 12.5% by chance. Heavies: 23% and 19%. Single enemies are spread evenly. A wall or a heavy is also the usual last cue before a rest (23% and 19% of them). A heavy stands alone near the centre and gets room to be finished.
- **Rest is phrasing.** One bar in five has no enemy. Most rests are exactly one bar (73%), on bar 2 or bar 4 of a four-bar unit and most often bar 8 of 8, and in 83% of them the music has not changed at all. Write a one-bar breath at the end of most two-bar or four-bar units, end the unit on something heavy, and restart on bar 1. A chart runs a median 40 s at most without a rest bar. Set pieces go in the rests.

## What the music decides

Measured on the built-in Hard charts. "Level" is a bar's loudness in dB below the song's loud level, as `tools/listen.py` prints it. A "jump" is a bar 3.5 dB or more louder than the one before, "big" at 6 dB; a "quiet" bar is under −14 dB.

- **Density follows loudness.** Choose how much shooting from how loud the bar is:

  | Bar level | Enemies per bar | Share of the song's mean | Rest bars |
  | --- | --- | --- | --- |
  | under −18 dB | 0.3 | 0.14 | 88% |
  | −18 to −14 | 0.7 | 0.31 | 63% |
  | −14 to −10 | 1.0 | 0.48 | 49% |
  | −10 to −7 | 1.5 | 0.70 | 34% |
  | −7 to −4 | 1.9 | 0.86 | 26% |
  | −4 to −2 | 2.4 | 1.07 | 18% |
  | above −2 | 2.7 | 1.20 | 18% |

  A bar with no kick at all runs at 0.47 of the song's density. Footwork does not follow loudness: dodges and strikes stay at 0.4 to 0.55 a bar at every level, so place them by section and phrase.
- **Thin the bar before a jump of 6 dB or more: at most one action, or a dodge with no enemy.** ([audit](lessons/rules.md)) No enemy in 66% of them (52% before any jump; 21% of all bars), and the thinning starts three bars out: 0.74, 0.62, then 0.40 of the song's density, then 1.19 on the drop. This is the strongest response in the data. An empty bar is one choice.
- **A jump’s first cue on the downbeat is a preference, not borne out by the built-in levels** ([audit](lessons/rules.md)) (53%; on beat 2 or 3 in 20%). A wall or a heavy on the drop is a style choice: about half the songs do it.
- **When the drums drop out, rest about half the time.** The bar is a rest in 49% of drop-outs and 50% of dead stops, and otherwise runs at about half density, for that bar and the next. No duck in a bar where the drums stop (0 of 48). The return of the kick is an ordinary re-entry: no more walls or heavies than any other bar.
- **No strikes in quiet bars** (0 of 107), and few walls. A quiet passage is sparse enemies that appear in place.
- **Opposite leans are never under 0.46 s apart** (0 of 295), and never half a beat apart. At 120 to 134 BPM they are one beat apart 29% of the time; at 135 BPM and above never. Same-side pillars repeat at half a beat or a beat.
- **Peaks arrive at once.** There is no ramp of density into the busiest four bars or out of them, and the peak sits mid-song, usually not on the loudest passage.
- **Easy and Normal remove the busy parts first.** Normal keeps 82% of Hard's cues and Easy 69%. Half-beat fills, off-beat cues and the extras in a bar of seven or more go first; downbeats, walls' and heavies' positions and every guard stay. What stays is softened: a heavy is still a heavy in 45% of Normal cues and 22% of Easy ones, a Tough stays Tough in 60% and 28%, and wide and far enemies are pulled in.

`tools/official_study/rules.json` has these as rules (when, then, probability, count, baseline), with target numbers by tempo band.

## Where this project departs on purpose

These come from headset playtests of this project's own levels. The built-in charts do otherwise, and the difference is deliberate.

Used in every level, two of them became a signature that made nine levels feel like one ([patterns.md, "How ours are samey"](patterns.md#how-ours-are-samey-in-numbers)): the drumless intro as a slalom and the drop as dodge, dodge, dodge, punch, shoot. Keep each for the level whose identity it fits, and open and drop the others differently: the built-in charts open a drumless intro with single shots or call and response (59% of such bars are shooting, 3% a slalom) and land a big jump on shooting (65%), a wall or pair, or nothing (18%). The first rule below, about pop-ins, is not a style and stays everywhere.

- **A pop-in is cued a beat before the beat it is shot on.** In the built-in charts the appearance is on the beat and the shot comes after it. Here `chartkit` moves every `BeatSpawn_` enemy a beat early (never less than half a second), so the player sees it and then shoots it on the beat. Write the token on the beat it should be shot on.
- **Within one beat of a punch, put no obstacle on the punched enemy's path (two beats above 170 BPM); within half a second, put the dodge first; from the limit on, a punch may lead into a dodge run.** The report stops on the shorter window and notes later obstacles up to 1.9 s ([audit](lessons/rules.md)).
- **A drumless intro is footwork, and the drop lands on a guard for each hand.** The built-in charts place their first dodge at a median 28 s and put a strike on a drop's downbeat only 5% of the time. The player asked for exactly this opening and liked it: a slalom on the pulse with nobody to shoot, an empty bar, then both hands on the drop.

Two smaller habits are also ours and not theirs. They are allowed, not required: a strike on each hit of a snare fill (the built-in charts treat a fill bar like any other: a strike in 5.0% of them against 5.3% of all bars), and a strike on each snare of a half-time passage (weak support: 26% of half-time bars against 17% in the melee levels, from 46 bars). Use either only where the strike has a drum under it and the bar is loud.

## Numbers to aim for

| | Built-in Hard charts |
| --- | --- |
| Enemies per minute | 66 on average, 39 to 112 |
| Busiest 8 seconds | 21 enemies on average, 14 to 37 |
| Enemy mix | Normal 57%, Tough 20%, Heavy 8%, Mounted 5%, Shield 4%, Flying 3% |
| Range | Middle 75%, Near 18%, Far 8% |
| Columns | 0: 42%, ±1: 36%, ±2: 15%, ±3: 6% |
| Timing | 85% on the beat, 11% on the half beat |
| Obstacles per minute | pillars 12, shallow bars 2, deep bars 1 |

The scenes here use more shield guards than the average built-in chart (about one enemy in four) because the brief was a punching workout. `Chart.report()` prints density by section and refuses obviously broken combinations.

## Method

0. **Listen first.** `python3 tools/listen.py song.mp3 --bpm 120 --offset 0.17 --stems stems/song --json song.accents.json` prints one line per bar: its loudness and a sixteen-step pattern of kick (K), snare (S), both (B) and melody-only (m) hits, with notes where the kick drops out or returns, fills, dead stops and the biggest jumps in level. Read all of it before writing a phrase. It is the nearest thing to hearing the song, and it corrects what you assume: one recording turned out to have no drums at all for its first 38 seconds, a snare that comes and goes bar by bar in the middle, and closing claps every *two* beats on the half beat, not every beat. Separate the drums first (`python3 -m demucs song.mp3`) if you can; without stems the tool falls back to frequency bands of the full mix. Then build with `--accents song.accents.json`: the report counts the strikes that land on a drum hit and the shots that land on a drum or a note, then lists each strike with no drum under it and each shot with nothing under it, as time, bar and beat (as `Chart.bar` counts them) and token. Aim for 70% or more of strikes on a drum and 75% or more of shots on a drum or note; consider moving the rest ([audit](lessons/rules.md)).
1. **Find the grid.** Confirm tempo and first beat against the recording, then check for drift. A played recording wanders by tens of milliseconds, which is enough to feel wrong at 150 BPM. Track the kick alone when you measure it, so the estimate does not jump between instruments. `Chart(bpm, offset, duration, drift=...)` takes corrections as `(beat, seconds)` pairs.
2. **Find the real downbeats.** The first sound is often a pickup. In *Derezzed* every entry (the riff, the drop, each return of the kick) falls two beats after the bar line a naive count gives, and phrases written to the wrong bar line start on nothing.
3. **Map the events, not only the sections.** Separate the drums if you can and list: the level of every bar, each jump in level and how big it is, where the kick enters and leaves, dead stops, the quiet bars. [What the music decides](#what-the-music-decides) says what the chart does with each:
   - **each bar's level** sets how many enemies it holds
   - a **jump in level** of 6 dB or more gets a thin preceding bar: at most one action, or a dodge with no enemy; a downbeat entry is a preference ([audit](lessons/rules.md))
   - a bar where the **kick drops out** or the **drums stop** is a rest about half the time and thin otherwise; the return of the kick is an ordinary re-entry
   - a **quiet bar** takes sparse pop-ins, no strike and no wall
   - a **snare fill**, a **roll** and **half time** get no special treatment in the built-in charts. A roll may take the densest bar of shooting in the song (*Akuma* does this), and the bar after it is a rest
   - the **biggest hit** may have a downbeat cue or a set piece as a preference; neither is required ([audit](lessons/rules.md))
4. **Give each idea two to seven bars, and each passage one verb.** Choose the level's identity and its palette of figures first ([patterns.md, "Choosing an identity"](patterns.md#choosing-an-identity-for-a-level)); then a passage is a shooting figure, a punch sequence, a dodge sequence or air. In the built-in charts a run of bars with dodges lasts a median three bars and seven at the upper quartile; a run with strikes two and four. At 120 BPM seven bars is fourteen seconds, and that is the long end. Between neighbours, change one thing: range (near, middle, far), verb (shoot, dodge, strike), rhythm, enemy weight or height. Range changes on a jump bar 58% of the time. Obstacles belong to particular passages; half the stretches without any are three bars or shorter, and one in ten runs past twenty.
5. **Bring ideas back with one thing added.** A returning section brings its chart back: mirrored, with Toughs, with a pillar on the last beat, a row higher, or note for note.
6. **Write the air in.** Before a jump of 6 dB or more, use at most one action or a dodge with no enemy. Prefer one to three clear beats after a heavy; one is required ([audit](lessons/rules.md)). A one-bar rest at the end of most units. Do not ramp density up into the peak or down out of it: the built-in peaks arrive at once. Open with about five enemies in sixteen beats (three to eleven), the first of them at about three bars in, and stop charting several seconds before the audio ends (a median 7.6 s), often on a lone heavy. A level runs as long as its audio: to end it before a long fade-out, set `ends` on the `Level` ([worlds.md, "Ending the level"](worlds.md#ending-the-level)).
7. **Write eight-beat phrases** in the notation below. At half-beat pace keep row, range and enemy type fixed and move two or three metres a note. Keep strikes at least 0.3 s apart: at 150 BPM that is one a beat.
8. **Stage the set pieces in the rests.** Clear the lane for anything the player should watch. If a prop is the thing to dodge, the game's own bar is still what collides, and it stands in the lane from far away. So land the prop on the bar four seconds or more before the player arrives, while the bar is still small in the distance, and build the prop to reach a metre or two out in front of the bar. Keep every other frame, gate or arch out of the lane near it. In the four seconds before it, put nobody on the floor in the middle columns: at Middle range they would be standing inside or beyond the prop. (Bars only rise at the last second in obstacle sets whose prefabs carry the game's rising behaviour; in the Normal set a `dynamicObstacles` entry just stands there.)
9. **Watch it in the simulator.** `python3 tools/preview_scene.py scene.zip out.png --encounters --times 54 55 56 57` renders what a dodging player sees: the game's own obstacles in red at collider size, enemies from the moment they appear, and fog fitted to playtest reports (about 17 m). Pick times a second *before* each event. Anything red showing outside a shell, a prop wider than the red inside it, an enemy you cannot find, or a set piece that is already grey with fog is a defect to fix before anyone puts a headset on.
10. **Build, read the report, measure, preview, then play it.** `tools/flow_metrics.py` puts a scene beside the built-in charts on density, rests, height, aim swing and hand-offs: each row has the 10th percentile, median and 90th percentile of 43 built-in Hard charts next to it (kept as numbers in `tools/official_study/flow_reference.json`), and the output ends with what each row means. Its `rest bars % (no enemy)` row is the "one bar in five" of this guide; `long gaps % (2+ bars)` is a different thing, the share of the song in gaps of two bars or more with nothing at all. `tools/preview_scene.py` renders frames from the packaged scene. Desktop checks cannot tell you whether it is fun.

## Lighting that follows the music

`gunkata/lighting.py` writes a level's colour cues from the accent map (`--accents song.accents.json`, the file `tools/listen.py --json` saves) and a palette family. A family is the base look of each act (main, fog and glow colour from a time in seconds), one contrasting accent, the enemy colour, and optionally a hot look for the peaks and an enemy colour to go with it. `FAMILIES` in `gunkata/productions.py` holds the three used here; a new level needs only its own entry.

```python
from gunkata.lighting import Family, Look, accent_cues

family = Family(acts=((0.0, Look('192E4A', '3B607A', '88D8FF')), (33.2, Look('234A59', '347789', 'C7FFF9'))),
                accent=Look('5A1622', '4A1A2A', 'FF6A4A'), enemy='000000', hot_enemy='FF3B2A', peak=92.17)
cues = accent_cues('song.accents.json', family, duration)      # (start, end, main, fog, glow, fade, enemy)
```

- **Kick out:** main and fog drop to about two thirds of their brightness and the glow to half, over one beat. No darker: the player still has to see the pillars of a drumless slalom. A drumless introduction keeps its act's look; only a hush of 4.5 dB or more before the drop dims.
- **Build:** the last bars of a drop-out of four bars or more (up to four of them) are one cue that fades back to the act's look over its whole length.
- **Return of the kick and every HIT:** the brightest look with no fade, held one bar, then half a bar back down. `hits` in the family names moments the map cannot hear: the band's entry after a dead stop, the last blow of a boss passage.
- **The biggest hit:** one bar of the accent with no fade. `peak` names it when the level knows better than the map (the set piece is staged there).
- **Pulse:** a quarter-bar lift, halfway to the bright look, on the downbeats of bars within 2.5 dB of the loudest: every second bar if the budget allows, else every fourth, eighth or sixteenth.
- **Enemy colour** is checked against main and fog on every cue and replaced by black or white if it is close to either. A pulse never changes it.
- **Budget:** at most 44 cues and none under half a second ([format notes](format.md#how-the-game-reads-a-scene) say why).

The accent maps derive from the recordings and are not in the repository, so the cues for the three stock levels are baked into `gunkata/data/lighting.json` and an ordinary build uses those. After changing a family or a map, bake again: `python3 -m gunkata.lighting derezzed=derezzed.json genesis=genesis.json emperor=emperor.json`. A test fails while the file is stale. With no baked cues and no map, a level falls back to its hand-written `PALETTE_CUES`.

## The workout summary and the easier charts

The build report ends with what the chart asks of the body: squats and leans a minute, strikes for each hand, the longest run of squats, shots above head height, spells of work and rests over two seconds, and the left/right balance of leans, strikes and aim. A `?` flags aim beyond 60% or leans beyond 85% on one side; strike-hand balance is not flagged ([audit](lessons/rules.md)). When you rechart a level, keep the summary of the old chart and compare: strikes, leans and squats a minute together should not fall unless the level's identity says so ([patterns.md, "Keep the body working"](patterns.md#keep-the-body-working)). A bar of dodges with no enemy counts as a rest bar in the flow and pattern tools, so more dodge passages raise the rest share without the chart being emptier. A `texture:` line follows: the share of four-bar blocks given to one verb (built-in median 60%) and the share that mix shooting, striking and dodging (built-in 90th percentile 5%), with a `?` line when a chart is mostly mixture ([patterns.md](patterns.md#the-method)).

`Chart.thinned('Normal')` and `Chart.thinned('Easy')` derive the easier charts by what the built-in ones remove ([the study](music_to_chart.md#easy-normal-and-hard-on-the-same-music)): cues half a beat after another and cues off the beat go first, then the extras of a bar of seven or more, other whole beats, and downbeats last, until 82% or 69% of the cue moments are left. Every guard, every wall's and heavy's moment, the first cue of each section and the last cue of the chart stay. Then one heavy in two (Normal) or three in four (Easy) becomes a Tough, some Toughs become Normals, and cues of two or more lose their widest enemy. Nobody is moved, and in these levels no obstacle is removed, because each has a shell, a prop or a perch in art that all difficulties share. The game loads one chart per scene ([format notes](format.md#how-the-game-reads-a-scene)), so `--difficulty Normal` or `--difficulty Easy` builds a separate scene. Every single-chart ZIP says `"difficulty":"Normal"` in `level.pw`, the Hard chart included: the exporter's default is written whatever `--difficulty` was, and the game's loader does not read that key, so the one chart plays on all three of the game's difficulty settings.

## Phrase notation

Tokens are separated by spaces, one per step. `.` rests and `&` joins things on the same step.

| Token | Meaning |
| --- | --- |
| `n-1` | Normal enemy in column −1 (columns −3 to 3, 3 m apart, 0 dead ahead). `t` is Tough (two hits), `c` Heavy (four hits) |
| `u-2^` `g+2^` | Sentry turret (`Stationary_ShootOnce` by default); minigun turret (`BeatSpawn_Stationary`). Neither runs in. The example levels do not use them, so they are untried in a headset here |
| `nF+2^` | Far range (24 m ahead at the cue), column +2, on a perch 4 m up. `N` is Near (4 m); no letter is Middle (12 m). `^^` is 8 m up, `v` one row down. A trailing `!` leaves the perch out (only where the simulator shows scenery under the feet) |
| `s0` `s-` `s+` | Shield guard that finishes its run in striking range, centred or half a metre left or right |
| `s--` `s++` `s-&s+` | A guard 0.8 m out, for beside a pillar so the lean carries the strike; a guard for each hand at once |
| `b0` `b-1` `b+1^` | Flying bomb that flies at the player, 1 m up. Its number is a lane half a metre wide, not a grid column: `b-1` is 0.5 m left of the head, `b+1` 0.5 m right; `v` puts it at 0.5 m, `^` at 1.5 m. See [Flying bombs](#flying-bombs) |
| `m-` `m+` `m-:rideBeat` | A rider galloping past 4.5 m out on the left or right. `:rideBeat` fires on the cue, the default three quarters of a second before it |
| `n+1:bsE` | Choose a stock sequence by short name (`SEQUENCES` in `gunkata/chartkit.py`; [Stock sequences](#stock-sequences) below) |
| `\|L` `\|R` `\|C` | Pillar on the left half, the right half or the centre of the lane. Lean away from it |
| `\|FL` `\|FR` `\|EL` `\|ER` | The outer pillars: centred 0.6 m (`F`) and 0.7 m (`E`) left or right of the lane's centre, where `\|L` and `\|R` are centred 0.375 m out. Every pillar is 0.75 m wide |
| `\|G` | A narrow gate: `\|EL` and `\|ER` together |
| `_` `-` `~` | Deep duck bar, shallow duck bar, deep bar that rises at the last second (Rocks obstacle set only) |

### Stock sequences

`:name` after a token picks one of the game's own enemy sequences by its short name. Use only these: an invented sequence loads without movement. What each does is read from its name and, where marked, from the comment in `SEQUENCES`; the timings of the unmarked ones were not measured here.

| Short name | Sequence | Does | In a headset |
| --- | --- | --- | --- |
| (none), `def` | `__DefaultEnemySequence` | runs in, arrives on the beat, fires half a second later | played in every level |
| `bs` | `BeatSpawn_Stationary` | appears in place (`chartkit` shows it a beat or two early), fires a second after appearing | played |
| `shield` | `__DefaultShieldRun` | the guard's run; written as `s0`, `s-`, `s+` | played |
| `drop` | `__RobotLand` | drops in from 4 m up, lands a beat ahead, fires a second later | played in the example levels (hotel skylights, Grid pods) |
| `ride`, `rideBeat`, `rideLate`, `bomb` | `Gallop_Forward_*` | riders (`m-`, `m+`) and the flying bomb's gallop | `ride` and `rideBeat` played |
| `rfs`, `rss`, `rbs`, `brss`, `walk`, `stE` | `Run Forward_Shoot`, `Run_Shoot_Stop`, `Run_BeatShoot_Stop`, `BeatSpawn_Run_Shoot_Stop`, `Walk_Shoot_Stop`, `Stationary_Early` | run (or walk) in shooting, then stop; `brss` pops in first; `stE` stands and fires early | used in the example levels, which were played; no report on these enemies singly |
| `bsE` | `BeatSpawn_Stationary_Early` | fires a quarter second after appearing: before the beat it is written on | used in a build, **not yet confirmed in a headset** |
| `bsN`, `aim` | `BeatSpawn_Stationary_NoFire`, `BeatSpawn_Stationary_AimOnly` | appears in place and never fires; `aim` raises its gun | used in a build, **not yet confirmed in a headset** |
| `early`, `nofire`, `long`, `once`, `dance` | `__DefaultEnemySequence_EarlyFire`, `…_NoFire`, `__Long Run`, `Stationary_ShootOnce`, `Dance_01` | the default run firing early or never; a longer run; a sentry's single shot (the turret default); a dance | `early` used in a build, **not yet confirmed in a headset**; the others are in no chart here |

The recharts of the nine levels also use `rss`, `brss`, `rfs` and `drop` in new places and numbers: until the next headset run, treat what those enemies look like in a passage as unconfirmed, and ask (step 11 of CLAUDE.md).

The game's names for the bars read backwards: `LimboShort` is the deep bar (`_`, underside at 1.375 m) and `LimboTall` the shallow one (`-`, underside at 1.525 m). `Chart.duck(beat, deep=True)` writes `LimboShort`.

`mirror=True` on a phrase swaps left and right for every token. What a token cannot say, `Chart.foe` can: `c.foe(beat, col, row, kind, dist, seq, dx=, dy=, dz=)` places one enemy with an offset in metres from its grid point (`dx` to the right, `dy` up, `dz` further down the lane), which is how the examples stand an enemy beside a prop. `c.shield(beat, dx=)`, `c.bomb(beat, lane, height=)` (lane in half metres) and `c.rider(beat, side, lane=4.5, seq=)` are the same for guards, bombs and riders, and `c.duck_at(seconds)`, `c.pillar_at(seconds, where)` and `c.rising(beat, kind, x=)` place the obstacles a prop is built around.

**Range and time.** The player moves 3 m a second. A Near enemy is 4 m ahead on its cue, so the player is level with it 1.3 s later; Middle is 12 m and 4 s; Far is 24 m and 8 s. A runner is in view for 1.25 s before its cue, so a heavy at Near (`cN0`) can be shot for about two and a half seconds in all. The examples keep the beats around one clear. Nothing in the tools checks that four hits fit: that has only been judged by playing the examples.

```python
from gunkata.chartkit import Chart

c = Chart(120, 0.170, duration)
c.section('Drop', c.bar(17))
c.phrase(c.bar(17), 't0 n-1 n-2 nF-2^ s+ s- s+ .')                # shots out to the left and up, then three strikes
c.phrase(c.bar(19), 't0 n-1 n-2 nF-2^ s+ s- s+ .', mirror=True)   # the answer, mirrored
c.phrase(c.bar(21), '|R&s- . |L&s+ . |R&s- . _ .')                # lean into each guard, then duck
c.phrase(c.bar(23), 's0 . s0 . s- s+ s- s+')                      # a run of strikes inside a loud section, never in the bar before a jump
```

Enemies on a perch appear in place on the beat and the scene adds something for them to stand on (`gunkata/perches.py`). Runners enter from their own side and arrive on the beat.

## Choosing your lane width

Three facts decide how wide the space between your walls has to be. They only bite together.

- **Columns are 3 m apart.** An enemy in column ±1 stands at x = ±3 m, ±2 at ±6 m, ±3 at ±9 m.
- **A runner starts five metres from where it arrives, 1.25 s before its cue.** That is the default sequence; the other run-in sequences cover four to six metres. With `side_entry=True` (the default) a floor runner outside column 0 comes in from its own side, so it starts five metres further out. A runner in column 0, and every runner with `side_entry=False`, starts five metres further down the lane instead.
- **Walls more than nine metres from the lane are not seen** (the fog). So a street that reads as a street has its walls inside 9 m.

| Column | Stands at x | Side-entry runner starts at x | With `side_entry=False` |
| --- | --- | --- | --- |
| 0 | 0 | 0, five metres further down the lane | the same |
| ±1 | ±3 m | ±8 m | ±3 m, five metres further down the lane |
| ±2 | ±6 m | ±11 m | ±6 m, five metres further down the lane |
| ±3 | ±9 m | ±14 m | ±9 m, five metres further down the lane |

What follows from the table:

- With walls a little over 8 m and under 9 m out, runners in column ±1 start in the open and the walls are still seen. This is the width to build a street to.
- A side-entry runner in column ±2 starts at 11 m, which is inside or behind any wall the player can see. It seems to appear on arrival. In a walled space write column ±2 as a pop-in (`n+2:bs`), put it on a perch (`n+2^`, which appears in place anyway), or stage a door, an alley or a breach where it starts.
- `side_entry` belongs to the whole chart (`Chart(..., side_entry=False)`), not to one enemy. Use it for a corridor, where even column ±1 would start inside the wall. Every runner then comes straight down the lane.
- Column ±3 stands on the 9 m line itself. Keep it for open ground.
- Guards, riders, bombs, turrets and every pop-in are not affected: they do not run in from the side.

`tools/check_sightlines.py` prints a `RUN-IN` line for each runner whose start is hidden by scenery. Look at each one. It is a fault unless the scenery is the door or breach you staged for that entrance.

A start in the open is not enough: the whole run has to be. `tools/check_paths.py` follows every enemy that moves along its whole path (a runner's five metres, a rider's forty, a drop, a bomb's flight) and prints `MUST FIX runs through` where its body passes through solid scenery while the player can see it: a crate beside the lane, a boulder, a trench wall, the pillar a runner crosses on its way to column 0. A rider at ±4.5 m gallops forty metres along whatever stands at that distance; keep that strip clear or leave riders out of that place.

## Flying bombs

Measured from the game's data and the built-in Hard charts (298 bombs in five scenes):

- **A bomb flies a straight line along its facing and does not home in.** `Gallop_Forward_NoShoot`, the sequence 253 of the 298 use and the one `b` writes, moves it 40 m in 4 s (10 m/s) and despawns it. It spawns about a second before its cue, 10 m beyond its grid point, and on the cue is at its grid point; with the player riding at 3 m/s it reaches the player about 0.9 s after its cue. Its sideways place never changes.
- **So where it is written is where it passes you.** The built-in charts put 285 of 298 in grid column 0, offset at most 0.5 m sideways and 0.5 to 1.5 m up. The few in other columns are turned 15 to 45 degrees toward the rail so that they still arrive. Every one of their gallop bombs passes within 0.61 m of the player's body (median 0.5 m).
- **Their figures:** one bomb alone (66 times), or three on one cue (76 times): a row across the head (`b-1&b0&b+1`), a diagonal (`b-1^&b0&b+1v`), or a column (`b0v&b0&b0^`). Runs of them come 0.24 to 0.48 s apart.
- **A bomb written in grid column ±1 passes three metres to the side.** It never comes at the player and can be ignored: bonus points. That is what the first rechart of four levels did (21 bombs, 20 of them three metres out), and the headset said so. `b-1` once meant grid column -1; it now means half a metre left of the head, so those charts come at the player when rebuilt.
- The chart report stops the build on a gallop bomb whose straight path never comes within 0.75 m of the player's body, and `tools/check_paths.py` prints `MUST FIX never reaches` for any bomb in a built level. To bring one in from the side, turn it toward the rail with `Chart.foe(..., yaw=)`; the check measures the turned path.
- Whether a bomb damages the player only when it reaches them is not read from the game's code here; that it is meant to be shot before it arrives is how the built-in charts use it, every one of them aimed at the body.

## Timing margins

Every margin a check enforces, with its number as the code has it. "Report" is the chart report the build prints (`Chart.report` in `gunkata/chartkit.py`): a line starting `!` stops the build. "Sightlines" is `tools/check_sightlines.py` on the built ZIP. Times are between cues unless it says otherwise.

| Rule | Number | Enforced by |
| --- | --- | --- |
| Shooters on one beat | at most 6 (cues within 0.02 s); 4–6 as one shape and weight, with more than 3 about once a minute at most | report; notes for 4–6 and frequency ([audit](lessons/rules.md)) |
| Shooters in a burst | at most 8 inside 1.5 s | report ([audit](lessons/rules.md)) |
| A shot beside a strike | none from 0.28 s before a strike to 0.2 s after it | report |
| Shooters arriving before a strike | at most 2 between 1.0 s and 0.28 s before it | report |
| A floor shooter in column ±2 or wider, or a rider, beside a strike | none within 0.6 s either side (a raised shooter is allowed) | report |
| A shot beside a guard for each hand (`s-&s+`) | none within 0.7 s either side | report |
| Two guard cues | at least 0.28 s apart, unless on the same cue | report |
| An obstacle after a strike | none on the guard’s path from 0.1 s to one beat after its cue (two beats above 170 BPM); later up to 1.9 s is a note | report ([audit](lessons/rules.md)) |
| A floor enemy where an obstacle will be | no obstacle within 0.3 s of the moment the player reaches the enemy's spot (its row's time plus 3.8 s at Middle, 1.2 s at Near, 7.8 s at Far), within 0.3 m sideways | report |
| Two rows of obstacles | at least 0.2 s apart | report |
| `\|L` and `\|R` on one beat | never | report |
| A guard on the beat of a duck bar | never | report |
| First and last cue | not before 0.3 s, not in the last 0.4 s of the audio | the chart refuses the token |
| A pop-in's appearance | a whole number of beats before its beat and about half a second or more: one beat up to 126 BPM, two above that | applied by `chartkit`, nothing to check |
| A raised enemy's perch | within 0.3 m sideways, 0.2 m in height and 0.6 m along the lane | the build (`Enemies floating in mid-air`) |
| One side’s share of aim or leans | aim 40–60%; leans flagged beyond 85% | workout summary, a `?` line; does not stop the build ([audit](lessons/rules.md)) |
| A strike on a drum, a shot on a drum or a note | within 0.07 s of a sixteenth-note step whose strength is 0.3 or more | accent lines of the report; does not stop the build |
| An enemy in view | at its row's time and 0.5 s later, from both eyes, head and torso | sightlines |
| A floor enemy before a bar | check visibility at the due beat | sightlines ([audit](lessons/rules.md)) |
| Opposite leans | 0.46 s or more apart (built-in charts) | nothing |
| A prop on its obstacle before the player arrives | 4 s | nothing in the tools; the examples' own tests |
| Rest after a heavy | one clear beat required; prefer one to three | autochart; preference in [audit](lessons/rules.md) |

## Shapes for the parts of a song

- **Intro or build with no drums:** in the built-in charts, single shots, pop-ins in place and call and response, or nothing (59% shooting, 28% empty, 3% a slalom). Our footwork opening (a slalom of pillars on the pulse, a squat to close each phrase, no one to shoot or one enemy between leans on the side the lean carried you to) is one level's idea, not every level's: see [Where this project departs on purpose](#where-this-project-departs-on-purpose).
- **Before a big jump:** Thin the bar before a jump of 6 dB or more: at most one action, or a dodge with no enemy. An empty bar is one choice ([audit](lessons/rules.md)).
- **The drop:** a downbeat entry is a preference, not borne out by the built-in levels ([audit](lessons/rules.md)). The built-in charts land it on shooting (65% of drop bars), often a wall or a pair, and 18% leave it empty. Our formula (a guard for each hand on the downbeat, then the shooting: dodge, dodge, dodge, punch, shoot) is one level's signature; give each level its own drop, from its palette.
- **A return of the kick inside the song:** an ordinary re-entry. Any enemy on the downbeat will do. A wall or a heavy there is a choice, not a rule.
- **Loud groove:** two to three enemies a bar on the beats. In a melee level the strikes lean to the snare (61% of them have one underneath, against 46% of whole beats) and to beat 4. A punch sequence goes best where the band plays without the singer and the kick is on every beat (weak but consistent: 11 of 13 songs); a dodge sequence under a vocal line; call and response over a busy backbeat ([patterns.md, "What the music decides"](patterns.md#what-the-music-decides)).
- **Break with no drums in the middle:** half the usual density or a rest: far enemies or pop-ins two beats apart, no strikes if it is quiet. No duck in the bar where the drums stop.
- **Final hit:** a heavy (15 of 43 songs), a guard (9), one Normal (7) or a wall (6), several seconds before the audio ends.

## Seeing and reaching what you chart

- **Shoot on the beat, not appear on the beat.** (Ours, on purpose: the built-in charts put the appearance on the beat.) A cue is when the enemy arrives. Runners (the default sequence) are visible for a second and a quarter before it. A pop-in (any `BeatSpawn_` sequence) appears *on* its cue, so the player can only react late. `chartkit` therefore places a pop-in one beat early (two at fast tempos, never less than half a second): you write the token on the beat it should be shot on. Use `bs`, which fires a second after appearing; `bsE` would fire before the beat.
- **Two hands.** The report stops above six shooters on one beat or eight inside a second and a half; four to six on one beat are noted ([audit](lessons/rules.md)). It also flags, a shot due in the quarter second before a strike, a shooter out wide (column ±2 or a rider) within 0.6 s of a strike, and any shot within 0.7 s of a guard for each hand. Hard should be fast, not simultaneous. Sweep in from wide to centre *before* a strike and step out from centre after it.
- **Platforms hide people.** Run `python3 tools/check_sightlines.py scene.zip --lean 0.4` after every build. Each line names the enemy by the time it was written on, its token, kind, column, height, range and sequence (the ZIP holds no section names). Fix every `MUST FIX` line: `hidden` (the upright player sees none of it, even if a lean would uncover it), `partly hidden` at the due time or with no lean that clears it, and `floating` (no surface at feet). An `emerges` line is a pop-in partly hidden by scenery at appearance; check it is visible when due ([audit](lessons/rules.md)). An `acceptable` line is the lean idiom of this guide working: the enemy is partly behind a pillar or bar and the lean away from that obstacle shows all of it, or it is behind the pillar the player is leaning past at that moment. Leave those. Look at each `RUN-IN` line ([Choosing your lane width](#choosing-your-lane-width)). The command exits with status 1 while any `MUST FIX` line is left. What it has caught: a rail or a box around a platform hides the enemy standing on it from below, so platforms are bare decks; a platform hides the next platform behind it at the same height in the same column; a support column hides the floor enemy who arrives beside it, so supports are thin poles set to the side; a raised enemy can be above a ceiling. Check ceilings before using `^`, and `^^` only outdoors.
- **Corridors.** Runners enter from five metres out to the side by default. Between walls that is inside the wall, and they seem to appear on arrival. Build the chart with `Chart(..., side_entry=False)` and they run straight down the lane instead. [Choosing your lane width](#choosing-your-lane-width) has the numbers.

### Figures that hide their own enemies

A pop-in appears one beat before the beat it is written on (two beats above 126 BPM, never under half a second), and it stands there, at its range ahead, while the player passes whatever comes before it. A runner is in view for 1.25 s before its cue. So an enemy is hidden by obstacles the player meets one or two beats **before** its beat, not only by the one on its beat. Nine recharts proposed these figures and `tools/check_sightlines.py` refused them; do not write them:

- **Alternating Near pop-ins on a two-beat slalom.** At fast tempo the pop-in on the side of a pillar the player passes two beats earlier is behind that pillar the whole time it is shown.
- **Lean-shots inside a slalom at fast tempo** (they failed at 174 BPM): the enemy for the lean is hidden by the pillar before it.
- **Centre columns before a duck bar.** A bar can hide enemies; the sightline check at the due beat decides whether they are visible ([audit](lessons/rules.md)).
- **A pad one column from another pad at the same height**, three or four beats apart: the nearer hides the later.
- **Riders past alternating pillars**: the pillars hide the rider on each side in turn.

What worked instead, and passed the check:

- **Dodge passages kept dodge-only.** A slalom with nobody to shoot is a passage of its own (patterns.md: a passage is one verb).
- **Pillars a bar apart with the shooters between them.**
- **A lean held across two pillars on the same side**, shooting past them on the open side.
- **Duck, then a Near runner coming up one beat after the duck.**
- **Enemies on the open side of the pillar still ahead**, even when the lean took the body the other way ([Things that cost a playtest to learn](#things-that-cost-a-playtest-to-learn)).
- **Outer pillars (`|EL`, `|ER`) before a backbeat guard**: lean, then punch on the snare.

### Guards

A guard is a body a metre wide that runs the last five metres at the player, on screen for 1.25 s before its cue. Besides the margins in [Timing margins](#timing-margins):

- **Guard spacing.** Same-hand guards (every guard with one pistol) need at least one beat and 0.35 s; same-side guards need at least one beat, or two at 170 BPM and above. Alternate sides in one-beat runs. Check visibility ([audit](lessons/rules.md)).
- **At fast tempo the grid is narrow.** At 174 BPM the only spacing that worked was a hand every two beats with the same hand at least 3.5 beats apart. Runs then differ by width (`s0`, `s-`, `s--`), hand pattern and length, not by rhythm.
- **Centred guards two beats apart can hide the next one.** That is allowed inside a pure strike block, where nobody stands behind the guards to be shot; it is not yet proven in a headset.
- **Give a long run two or three beats of air after it**, then something easy.
- **A run is a rhythmic cell on the drums.** Pick one to three gaps the drums play (two beats on the backbeat, one beat on four-on-the-floor kicks, 0.75, 0.75, 0.5 where the riff gallops), repeat them, change pace at most once, and end on a cadence: a longer gap, a guard for each hand, or the shot it hands to. A run at 1.5-beat spacing puts every other strike on an off-beat eighth; a run whose gaps wander (2, 1, 1.5, 1.25...) has no beat at all. Both were felt as "not on beat" in the headset ([patterns.md, "Feel"](patterns.md#feel-what-the-one-verb-rechart-lost)).
- **Give a run a shape.** Widen it as it goes (`s0`, `s-`, `s+`, then `s--`, `s++`), break the strict left-right alternation (`s- s- s+`, `s0 s- s+`), finish with both hands or a hand-off shot on the side of the last strike, and once or twice a passage put a guard on the open side of a pillar (`|R&s--`). Built-in guards also come in at 15 to 45 degrees from their own side, drop from above or take the long run ([patterns.md, "Strike passages"](patterns.md#strike-passages)); ours all run straight, and an angled guard (`Chart.foe(..., 's', 'M', 'shield', dx=0.5, dz=-11, yaw=210)`) is untested in our headset.
- **A guard's run must start in the open.** It runs straight down the lane in front of its spot: a set piece in the lane ahead (a phone booth, a tentacle, a plate) hides it until it is on top of the player. Look at a simulator frame 1.5 s before the guard's cue.

## Reviewing a chart you cannot play

Dump the chart as a timeline and walk through it beat by beat with the body in mind: where each hand is, which way the head is leaning, what is about to fire. A second reader who has not seen the chart finds more than its author does. The questions that found real problems here:

- Is the bar before each jump of 6 dB or more thin: at most one action, or a dodge with no enemy? A downbeat entry is a preference ([audit](lessons/rules.md)).
- Is any bar far busier or emptier than its loudness asks for? Is there a strike in a quiet bar or in the bar before a drop?
- Would walls or heavies on beat 1 or 5 suit the phrase? This is a preference, not borne out by the built-in levels ([audit](lessons/rules.md)).
- After each group of strikes, is the next shot on the side of the last strike?
- Does anything pop in and fire while the player is committed to a duck, a lean or a strike?
- Is a wide wall arriving straight after strikes? The built-in charts put a tight cluster overhead there instead.
- Does the densest passage change only one thing per note?
- Do two charts for different songs use the same phrases in the same order? Do they use the same figures in the same proportions? `python3 tools/chart_patterns.py --compare --track ...` puts a number on it.
- Is there an intensity arc of at least three tiers, peaking anywhere from a third of the way on? A late peak is one style ([audit](lessons/rules.md)). Is the climax figure introduced earlier in a simpler form? Is there air after each long strike run, and do the runs' hand patterns differ?
- Does the workout summary hold up against the chart it replaces (strikes, leans and squats a minute together)?
- Is any pop-in or runner hidden by the obstacle one or two beats before its beat ([Figures that hide their own enemies](#figures-that-hide-their-own-enemies))?

## Things that cost a playtest to learn

- A rider on the default sequence fires three quarters of a second before its cue. Beside a strike or a duck, use `m-:rideBeat`, which fires on the cue.
- Enemies left alive fire again every 1.5 s.
- A guard for each hand is two punches. The built-in charts leave most of a second clear on either side of one and never pair it with a shot on the same cue.
- A scene with an empty culling range did not appear in the game's list at all.
- **A restart puts props back; one fault after a restart is still unexplained.** In round 3 (*Duel of the Fates*) the laser corridor was right on the first run and wrong after an in-level restart: panes missing over colliders, curtains shut with nothing behind them; quitting and reloading fixed it. Two readings followed (the game does not put props back; waits inside a script land at the wrong time after a restart) and the levels were rebuilt on them. A probe level played in the headset (four runs: fresh load, restart from the pause menu, Replay from the results screen, quit and reload) refuted both for props in their culling range: every prop stood at its authored rest on every kind of restart, no script carried over, waits landed within 0.1 s, and events from 0.05 s on all fired (the picture fades in over the first 0.3-0.5 s). Also seen: a receiver acts once a run, a node runs only its first tween, and a script moves only its own node and its children. The corridor fault is still open; the untested hypothesis is that an in-level restart, which reuses the loaded level, resets only the props loaded at that moment. Rest every prop in the state that is true if its event never comes, and ask for a restart from the pause menu, a Replay from results and a reload in a playtest: a single run proves nothing here ([worlds.md, "Set pieces must survive a restart"](worlds.md#set-pieces-must-survive-a-restart)).
- **A very large level does not load.** About 2,350 events with a prop depth of 210 took minutes to load and hung in the headset; up to about 1,000 events, a prop depth of about 25 and about 450 nodes a prop loaded normally ([worlds.md, "Loading limits"](worlds.md#loading-limits)).
- A set piece with several moving parts needs its event fired once per part. The exporter does this.
- Custom enemy sequences load without movement. Use the stock names.
- Columns are 3 m apart. Check that ±2 is inside your scenery before using it, and keep ±3 for open ground.
- A column under a perch must not stand on the rail. `perches()` bridges the lane instead.
- The game lists a level by reading `level.pw` alone, as typed JSON. `previewTime` must be a whole number; a fraction makes the level vanish from the list with no error. The exporter rounds it.
- A lane frame, gate or arch left over from an earlier chart reads as an obstacle and hides what lands behind it. When the chart changes, take the old dressing out.
- Without `--encounters` the desktop preview does not draw the game's own pillars and bars. With it they are red boxes at collider size; the stone or rock the game draws round them is a little larger (see `docs/format.md`).
- **Punch and dodge.** Within one beat of a punch, put no obstacle on the punched enemy's path (two beats above 170 BPM); within half a second, put the dodge first; from the limit on, a punch may lead into a dodge run. The report stops or notes the obstacle according to its timing; it also flags an enemy standing where an obstacle will be ([audit](lessons/rules.md)).
- **The fog is close.** Anything much past fifteen metres is lost in it. A set piece that arrives from the distance is not seen arriving, and a walker thirty metres off is a smudge. Bring things in from behind or beside the player and stage what must be read within about fourteen metres; further set pieces are scenery ([audit](lessons/rules.md)). A vehicle that overtakes at six metres a second relative to the player is in view for five seconds; one that passes head-on is a blink.
- Small fast repeated motion (a gun recoiling four degrees several times a second) reads as a glitch. One big recoil per shot, a slow return, and stillness between.
- An enemy standing on a prop that then moves or breaks is left floating. Do not stand anyone on animated scenery.
- `:drop` (`__RobotLand`) brings an enemy down from four metres up: pair it with something overhead that opens.
- **A prop the player dodges needs the Rocks obstacle set.** It is the only set whose pillars and bars can stay buried and rise in the last half second (`~`, `Chart.rising`). The prop lands on an empty lane and the obstacle comes up inside it, so build the prop to swallow a pillar 0.84 m wide and 4 m tall or a bar whose top is at 2.4 m. Rocks obstacles are boulders, so `gunkata/obstacle_shells.py` stands a shell in the scene's style around every ordinary one.
- **A pillar hides what is behind it.** With the game's obstacles drawn (the shells make the sightline check see them), an enemy on the same side as the pillar you are about to pass cannot be seen even with a lean. Put the enemy on the open side of the pillar still ahead. Run `tools/check_sightlines.py --lean 0.4`: an enemy on the open side comes out as `acceptable` (clear with the lean away from the pillar), one on the pillar's own side as `MUST FIX`.
- Opposite leans are never closer than 0.46 s in the built-in charts, and at 135 BPM and above never one beat apart. At 120 BPM one beat (0.5 s) is therefore the limit: use it for a single pair, and give a run of alternating leans two beats each, which is what played well here. The narrow gate (`|G`) leaves 0.65 m between colliders. An early note here said a body does not fit through it; the built-in charts use gates constantly, and played in the headset in December 2026 (a gate on a riser and gates alternating with centre pillars on every beat) they were "fine... it made me move a lot". Use them.
- Anything drawn around an obstacle must be no wider than its collider, or the player leans further than they need to and still seems to clip it.
- **A bar hides the floor behind it.** Its beam is at eye height and its posts stand at 1.25 to 2 m either side. For about two and a half seconds before a duck, a floor enemy at Middle range in column 0 or ±1 is behind the beam or a post, and a pillar hides the centre column and its own side the same way. Put that enemy on a perch, out at column ±2, at Near range (if the bar is more than a second and a half away) or after the obstacle. In the last half second before a bar nothing shows, not even a perch. `tools/check_sightlines.py` now counts the game's own obstacles in a scene with no shells, which is how some twenty hidden enemies in the Castle level were found.
- **A prop on an obstacle that cannot rise is in place early and stays.** In the Castle set the stone bar stands in the lane the whole time. A yoke that swings onto it on the cue leaves the player watching a bare bar for four seconds, so the prop is down while the bar is still thirteen metres off and leaves as the player passes. Centre it on the obstacle: a plate beside a pillar reads as an obstacle twice as wide.
- **A raised enemy with no perch floats.** Three knights written `n0^^!` to stand "under the Warhound" were in fact twelve metres past it, eight metres up, on nothing. A pop-in stands 12 m ahead of where the player is when it appears, not beside the scenery the comment names. The build now fails if anyone above the floor has no perch, unless the token ends in `!`; use that only after `tools/check_sightlines.py` shows no `floating: no surface at feet` line for it.
- **A gun that recoils has to fire something.** Give each shot a muzzle flash and a tracer on the same clock as the recoil. Hang them from the body beside the gun, not from the recoiling barrel, or the kick swings the bolt down toward the lane.
- **An invisible bar still has end posts.** In a mod-kit build a prop that is only a beam gets two piers under it where the bar's posts collide. Warning stripes go on the lip the player ducks under.
- **A room wider than the fog is an empty room.** Walls more than nine metres from the lane are not seen. Line the route with bays that repeat every six to eight metres (a column, a door, a light: their passing is the sense of speed) and furnish the strips the chart leaves free: beside the lane under a metre high, between columns 1 and 2, and against the wall. `gunkata/hotel_dressing.py` refuses any prop in the lane, in a column an enemy runs down, or between the eye and an enemy.
- **A moving prop is on stage from the moment its culling range wakes, not from its cue.** One that waits at its start position is seen parked on the road ahead. Rest it far off to the side, jump it to its start in the first step of the tween and send it back in the last. Keep the last frame of a flash or a thrown piece out of the lane too: `tools/preview_scene.py` frames a second after each event show what is left lying there.
- **An arrival effect stands behind the figure, never around it.** A column of light or a pod around an enemy hides it, and the sightline check says so. For a runner, put the arrival prop where the run starts (five metres out to the side, a second and a quarter before the cue): the chart does not change.
- **A finale beyond the fog needs its last beat inside it.** The Grid's carrier is 37 m off when it breaks up, so the core blast that ends the fight is a ring and shards 17 m ahead.
- **A glow beam is opaque.** A searchlight across the floor from a prop that keeps pace with the player hid the columns on its side. Aim a beam along the wall or the ceiling.
- **A limb that leans leaves air where the collider is.** When a walker's leg is the pillar, put a collider-sized piece on the part that stays upright (a stanchion on the planted foot), and make a duck out of something that lands level (a bar under the hull), not a gun that swings.
- **A boss is a set piece the chart is written against, not a new enemy.** Give it one action per bar on the same beats every bar (a gun on beat 1, another on beat 3), one dodge per phrase with a real obstacle inside the prop, its crew as ordinary enemies beside it, and its end on a strike that was already in the chart. Nothing can stand on it while it moves.
- **Lighting changes are cues too.** Forty colour cues a song is the budget, a pulse must not change the enemy colour, and the dim look of a drumless passage must still show its pillars: look at a simulator frame of each look.
- **An easier difficulty is a separate scene.** The game loads the first chart of a scene for all three difficulties, and art is shared, so `Chart.thinned` removes and softens enemies but moves nobody and keeps every obstacle.
- **A prop figure becomes an enemy at a stop, on the pop-in's own second.** The hotel's motorbike arrives with a rider built into the prop. The bike is at a standstill and upright on the second the chart's enemy appears on that spot (a beat before the note he is shot on), the prop rider is scaled to nothing in one 0.02 s step on the same second, and the bike slides on and falls without him. Take the spot from one function that both the chart and the prop call, and move the prop's cue to fit the beat, not the enemy onto no note.
- **A break-up needs a cause the player can see coming.** The Thunderhawk came apart on the biggest hit with nothing hitting it. A missile now leaves the flank on the first snare of the roll and flies three beats, inside the fog and inside the view, to a point on the hull: aim it at where the hull will be on the hit, lay its trail as a ribbon that grows from the launch point at the missile's own speed, and put a flash on the skin where it goes in. An object that only waits for its cue rests underground and jumps to its start.
- **A lean can carry a strike.** Check the next obstacle against the guard’s path and the tempo-dependent window above ([audit](lessons/rules.md)).
- **Where to find more strikes in a finished chart:** the empty beat of a sweep before its strikes (three become a bar of four), the snare between a pair of pop-ins and the Tough that answers them, the last kick before the drums drop out, and extra hits of a stutter. A raised shooter out wide does not crowd a strike; one on the floor does.
- **What the best-feeling level does, in numbers.** The hotel was the favourite on the body. From its drop on it runs 26 strikes a minute, changes verb (shoot, strike, dodge) on half of all consecutive actions, never shoots more than nine times without a strike or a dodge (2.3 on average), keeps a run of strikes to four (six on its last stutter), and gives 70% of its eight-beat phrases two verbs. The Basilica as first charted changed verb 35% of the time, had a run of 27 shots and a block of eight strikes. Measure a chart against these before a playtest: count verb changes, the longest run of each verb, and the longest spell with no lean or squat. (Later measurement, [patterns.md](patterns.md#how-ours-are-samey-in-numbers): these are the hotel's numbers, not targets for every level. Made rules for all nine levels they gave every bar the same mixture, and the levels felt alike. The built-in charts change verb on 21% of actions and run 38 shots at most in the median chart; what the hotel had that the others lacked was concentration, 54% of its strikes in runs of four or more.)
- **A guard fixes where the next obstacle may go briefly.** Within one beat of a punch, put no obstacle on the punched enemy's path (two beats above 170 BPM); within half a second, put the dodge first; from the limit on, a punch may lead into a dodge run. The report notes later obstacles on its path up to 1.9 s ([audit](lessons/rules.md)).
- **Out of a squat into a strike takes two beats at 150 BPM**, one at 120. Write the guard on the second beat after the bar and the shot on its side straight after.
- **The enemy after a lean stands on the open side of the pillar still ahead**, even when that is not the side the lean carried you to, and a pad hides the pad behind it one column out at the same height three or four beats later. `tools/check_sightlines.py --lean 0.4` finds both; change the column or the height, not the lean.
- **A wall of light is solid.** A runner comes in from five metres out to its own side, so anything laid along the road inside eight metres (a light cycle's trail) is crossed by whoever runs in to column 1, and column 2 stands at six. Put the trail a metre outside column 2 and turn the runners that would cross it to come straight down their column (`gunkata/grid_setpieces.py`: `straighten`, and `wall_crossings`, which stops the build).
- **Whoever gets out of a wreck is shot while the wreck is still ahead.** The helicopter stops thirteen metres ahead and the player is level with it four seconds later. The recording is silent for seven, so its crew are on the three beats after it stops, not on the next drum: by then they would be behind the player.
- **A guard is a wall a metre wide that runs at you, and the crowding check counts cues, not bodies.** The report passed a level whose first headset run came back "a few too many enemies bunched up on top of each other". Every case was a shooter and a guard on neighbouring beats: at 174 BPM a beat is 0.345 s, the report's quarter second, so `t0 s-` is legal, and the guard, on screen for 1.25 s before its cue, runs the whole way in front of the Tough the player is meant to shoot first. Measured from the eye with the bodies' real widths (a pack's guard and Tough are a metre across, the stock figures half that), thirty shooters were a quarter or more covered on the moment they were due, against none in the Grid, one in the hotel and seventeen in the Basilica, the densest level that had been liked. The rules that would have caught it: (1) a floor shooter due in the beat before a guard stands on the other side from that guard, never in the centre and never on the guard's own side; (2) a shooter between two guards on consecutive beats goes on the side of the first (it is hidden until that guard is struck, then clear), or up on a pad, where no guard covers it; (3) guards in one-beat runs alternate sides; at 170 BPM and above same-side guards need two beats ([audit](lessons/rules.md)); (4) nobody arrives on a spot where a pop-in is standing or about to appear. A guard forced to one side by a pillar (`|R&s--`) keeps it. None of this lowers a count: every change is a column, a height or a hand.
- **Something in the sky must look far away, and nothing is drawn past about 47 m.** A ring world's band drawn 24 m off, 30° wide and running down into the lane read as a flat slab standing on the road and sliding along it; moved to 55 m, the middle of it was not drawn at all, because the game cuts everything deeper than about 47 m along the line of sight; at 32 m with its foot behind riding clouds, the cliffs and towers the player approached cut through the band and the clouds. A sky object rides with the player, within about 32 m, wholly above the elevation the tallest scenery reaches at that distance (about 30° for 20 m scenery at 32 m), with nothing low riding with it, and is sized in angles ([worlds.md, "Sky objects"](worlds.md#sky-objects); `gunkata/levels/halo_finale.py`).
- **Everything added to a shell is rooted in it, and can hide what is behind it.** A dish on a mast that started beyond the beam's end floated; a taller dish hid an enemy 4 m up. Rerun the sightline check after any change to a shell or a set piece ([worlds.md, "Obstacle shells"](worlds.md#obstacle-shells)).
- **A level ends when its audio does.** A recording's long fade-out left the player standing in a finished world. Set `ends` on the `Level`, 2–8 s after the last event ([audit](lessons/rules.md)), and close the picture: a vehicle that lands, waits with its door open, takes the player in, and the lights go to black ([worlds.md, "Ending the level"](worlds.md#ending-the-level)).
- **In a mod-kit build the obstacle is invisible: the prop is the obstacle.** Three levels shipped a pillar or a bar with nothing over it at the moment of contact, a set piece that had not arrived yet or stood beside the collider; it showed only as bare red boxes in simulator frames. A prop must stand over the collider at contact and be readable two beats (1 s) before it. It may be slightly larger than the collider (round limbs round a square one, within about 12 cm), never beside it, and never leave it bare. `tools/check_world.py` says so: `MUST FIX bare`, `WARN late`, `note oversize` ([worlds.md, "Checking the world"](worlds.md#checking-the-world)).
- **A themed level is a journey, not a corridor with themed textures.** A level whose numbers were all in range was "barren" in the headset. Plan distinct places with recognisable set pieces, and get renders approved against a reference before building ([worlds.md, "A theme is a journey"](worlds.md#a-theme-is-a-journey)).
- **Nine levels that each mixed every verb in every bar felt like one level.** They looked great and felt "samey". The fix is one verb per passage and an identity per level, different from every other level's ([patterns.md](patterns.md#choosing-an-identity-for-a-level)); check it with `tools/chart_patterns.py --compare` against all the levels already in `gunkata/levels/`.
- **A rechart into one-verb blocks can quietly take the workout away.** Five of nine first recharts halved their strikes while leans and squats stayed flat. Compare the workout summary before and after: strikes, leans and squats a minute together must not fall unless the identity names the trade ([patterns.md, "Keep the body working"](patterns.md#keep-the-body-working)).
- **One verb per passage, taken literally, cost the fun.** After the rechart the player found the levels "an upgrade" and "a little bit of a downgrade in fun", the punching "not on beat" and "uninspired". Measured: strikes handed to a shot fell from 62-97% to 10-19% (built-in melee 16-54%), one-beat steps in the loud bars fell in every level, to 7-53% (built-in median 38%), a third of the strike runs were written at 1.5-beat or wandering spacing, and every guard still ran straight down the lane. Keep the one-verb spine; restore the hand-offs and the pulse; write runs as cells on the drums; place enemies off the grid ([patterns.md, "Feel"](patterns.md#feel-what-the-one-verb-rechart-lost)).
- **An enemy is hidden by the obstacle one or two beats before its beat**, because a pop-in stands in the world that long first. Slaloms with alternating pop-ins and lean-shots inside a fast slalom failed the sightline check; check centre-column enemies before a duck at their due beat ([audit](lessons/rules.md)) ([Figures that hide their own enemies](#figures-that-hide-their-own-enemies)).
- **Same-hand guards (every guard with one pistol) need at least one beat and 0.35 s; same-side guards need at least one beat, or two at 170 BPM and above. Alternate sides in one-beat runs**; check visibility ([audit](lessons/rules.md)) ([Guards](#guards)).
- **Pale colours read as white in the headset.** A desert at main `E0C49A` and fog `F6E8D2` looked like snow. Keep main and fog at about 0.8 brightness or less; for pale colours above 0.5 value, keep saturation at 0.4 or more ([audit](lessons/rules.md)) ([worlds.md, "Colours that read in the headset"](worlds.md#colours-that-read-in-the-headset)).
- **A face painted on an enemy does not exist in the game.** Enemy paint is a faint tint over a silhouette, so features have to be sculpted and eyes made of glow ([packs.md, "Rules that keep enemies readable"](packs.md#rules-that-keep-enemies-readable)).
- **Enemies ran through walls, and bombs flew past.** The first rechart was played with "enemies clipping through walls running at you" and "bomb skulls that never come at you, just bonus points". The run-in check looked only at where a runner starts; nothing looked at the run, a rider's forty-metre gallop or a bomb's line. Run `tools/check_paths.py` after any change to the chart or the scenery beside the lane, and write bombs in the lane ([Flying bombs](#flying-bombs)).
- **A set piece outside the glass must stay outside it.** A great fish and a sea monster swimming beside an underwater gallery at x 10.6 m and 15 to 18 m were each more than half their own width across, so a fin, a jaw and a row of teeth came through the ribs and the floor at x 7 to 9 m: "it clips through the wall". Size every part that moves beside a wall by its widest pose (an open jaw, a fin), not by where its centre goes.
- **A lattice of thin beams reads as lines, not as a wall.** For an energy wall or glass use a see-through pane ([worlds.md, "See-through materials"](worlds.md#see-through-materials)).
- **Nobody below the floor.** A pair written two metres below a bridge's edge could not be shot: "the bullet didn't get down there, it hit the floor below me, but there was no floor there". The game's floor collider runs six metres either side of the lane at y = 0 whatever the scenery shows, and it stops the player's shots. Write nobody below row 0 within six metres of the lane; show depth with scenery, not with enemies standing in it.
