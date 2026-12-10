# Figures, identity and variety: how the built-in charts are put together

> **Superseded as a method.** The identity method and passage advice here belong to the old chart-first workflow, which produced subpar results. The workflow that replaces it is in [CLAUDE.md](../CLAUDE.md): the identity, the places and a figure with a ladder for each passage are chosen on paper after hearing the song and talking to the person ([lessons/grammar.md](lessons/grammar.md), [lessons/verdicts.md](lessons/verdicts.md), [examples/ringfall](../examples/ringfall/README.md)). The measurements below stay as evidence; where they and [lessons/rules.md](lessons/rules.md) disagree, the lessons are right.

This guide is the layer above [charting.md](charting.md). That guide says how dense a bar should be and where the air goes. This one says what a passage is made of, why the built-in levels each feel like themselves, and why ours, measured the same way, came out alike. It ends with a method for choosing a different identity for each level and two tools that measure a chart and advise on a song.

Everything here was measured on the 43 playable built-in Hard charts of Pistol Whip 1.6.0.2 (Easy and Normal checked too), each laid on a stem-separated analysis of its own recording, and on the nine levels of this project as their code stood on 1 December 2026. Statements are marked **[measured]** with the number of cases, or **[interpretation]**. "k of n songs" counts songs where a finding holds on its own. None of it says how a chart feels in a headset; that still needs a playtest.

## The short version

- **A built-in passage is given to one verb.** [measured] Cut each chart into four-bar blocks: in the median built-in chart 60% of blocks are 85% or more one verb (shoot, strike or dodge), and blocks that mix all three are 0% (90th percentile 5%). In our nine levels one-verb blocks are 0 to 11% and all-three blocks 8 to 41%. This is the main reason ours feel alike: every passage of every level is the same mixture.
- **Punch sequences and dodge sequences are blocks, not sprinkles.** [measured] In the seven melee charts 50 to 80% of strikes come in runs of four or more (*Shred* has a run of 18, *Majesty* two of 11), and strikes cluster (a bar with a strike is followed by another 2 to 3 times as often as chance). Ours have 0 to 54% of strikes in runs of four (median 5%) and 18 to 50% lone strikes, one per bar, each handed to a shot.
- **Each built-in level has an identity on one to three axes**, and the axes differ from level to level: Near range, gates, walls, Toughs, pop-ins, rests, heavies, strikes. Ours all have the same identity: 17 to 25 strikes a minute, strike share about 29%, four to six sequences, no Near and no Far enemies, few Toughs. Pairwise, our levels are more alike than 90% of pairs of built-in levels.
- **One verb is a passage's spine, not all of it.** [measured, 1 December 2026, after the recharts were played] The one-verb rechart overshot. In the seven melee charts a median 29% of strikes (16 to 54%) have a shot as the moment just before or after them; our recharts left 10 to 19%, and the drops lost their beat-by-beat pulse (one-beat steps fell from 41 to 63% to 9 to 42%). The player called the result "a little bit of a downgrade in fun". [Feel](#feel-what-the-one-verb-rechart-lost) has the numbers and the corrected rule.
- **What the player's tens do is in the body, locked to the music.** [measured, 1 December 2026, exploratory] The five built-in charts he calls tens for physicality ask two things at once (a target on a dodge, a duck under a wall, compound dodges: 9% of moments against 3% unrated and 2% ours), put the body's moves on the drummer's hits, rest the body in the quiet bars (ours keep working there) and build every passage from a cell that repeats and grows. Our levels already move the body as much; they move it emptily and evenly. [What the tens do](#what-the-tens-do-the-body-locked-to-the-music).
- **The music decides density, rests and the rhythm inside a passage. It does not decide the verb.** [measured] From the music of a bar, models fitted on the built-in charts predict a rest well (within-song AUC 0.66, 30 of 43 songs) and a strike, dodge or mixed bar hardly at all (AUC 0.50 to 0.62). Retrieving the most similar music in other built-in songs predicts what a four-bar block is given to no better than guessing "shooting" (55% against 60%). Which verb a passage gets is the charter's decision, made for the level's identity.

## Feel: what the one-verb rechart lost

The nine levels were recharted to the rules of this guide and played. The verdict: "overall an upgrade", but "a little bit of a downgrade in fun", "some of the stuff that felt really on beat before now doesn't, especially some of the punching parts", "some of the punching parts felt a little bit uninspired, maybe the directionality or the layout", "enemy placement still isn't quite up to snuff in creativity" and "most enemies are just coming out of nothing". The charts before the rechart (OLD: a strike handed to a shot in nearly every bar) and after it (NEW) were measured beat by beat against the 43 built-in Hard charts. [measured unless marked; the audio and the beat grids are identical in OLD and NEW, so every difference is in the charts]

| Feel number (`tools/chart_patterns.py`) | Built-in 10th / median / 90th | Melee median | OLD, our nine (range) | NEW, our nine (range) |
| --- | --- | --- | --- | --- |
| strikes handed to a shot % | 0 / 0 / 49 | 29 (16 to 54) | 62 to 97 | 10 to 19 |
| one-beat steps % (gaps between moments) | 18 / 34 / 52 | 34 | 40 to 63 | 9 to 42 |
| two-beat steps % | 6 / 21 / 34 | 18 | 20 to 47 | 29 to 54 |
| half-beat steps % (flurries) | 0 / 9 / 41 | 8 | 0 to 9 | 0 to 14 |
| time in gaps over 2 s % (air) | 16 / 30 / 54 | 45 | 3 to 37 | 2 to 38 |
| trigger pulls a minute (hits needed) | 73 / 96 / 126 | 91 | 47 to 66 | 49 to 78 |
| strikes beside a lean % | 0 / 0 / 9 | 0 (Majesty 14, Shred 16) | 2 to 23 | 0 to 4 (derezzed 50) |
| strikes off the beat % | 0 / 0 / 84 | 24 | 0 to 24 | 0 to 25 |
| aim stays % (same column and height) | 8 / 14 / 43 | 14 | 4 to 10 | 1 to 9 |
| aim crosses centre % | 12 / 24 / 41 | 30 | 36 to 64 | 25 to 50 |
| enemies off the grid % | 56 / 74 / 88 | 70 | 0 to 7 | 0 to 7 |
| spots used | 22 / 30 / 41 | 34 | 9 to 25 | 11 to 28 |

What each says, in the order it explains the lost fun (confidence is a judgement from the size and consistency of the difference, not a measurement of fun):

1. **The hand-offs went.** (high) A built-in melee level brackets its strikes with shots: *Good News* hands 67% of its strikes to a shot, *Halloween Party* 61%, *The Way Home* 41%, *Shred* 37%, *Soulbound* 33%, *Say Más* 22%; only *Majesty* runs its strikes bare (2%). OLD handed every strike to a shot on both sides (77 to 156 hand-offs per 100 strikes: more than any built-in level); NEW hands 8 to 17 per 100, fewer than every melee level but *Majesty*. Measured as consecutive moments of different verbs a beat or less apart, OLD made 24 such links a minute, NEW 3, the built-in median 5. The gun kata the player asked for was the OLD excess; the built-in charts sit between.
2. **The loud passages lost their pulse.** (high) In bars within 4 dB of a song's loudest, the share of one-beat steps fell in every level (fates 53 to 7%, halo 57 to 25%, emperor 48 to 22%, pirates 68 to 38%, matrix 43 to 23%, rapture 68 to 37%, saga 78 to 49%, genesis 50 to 39%; built-in median 38%) and gaps of two beats or more rose to 50 to 75% (built-in median 37%). The drops now move every other beat. Strike runs at two-beat spacing, guard spacing rules and shooting passages written two beats apart all add up to it. The built-in charts also flurry: 9% of their steps are half a beat or less (*Majesty* 37%, *Soulbound* 39%); ours almost never.
3. **The punching drifted off the drums and lost its shape.** (moderate to high) NEW strikes off a whole beat rose from 0 to 5% to 13 to 25% in fates, halo, emperor and rapture, and strikes with no kick or snare under the moment of contact (or a hit twice as strong within half a beat) doubled there (fates 8 to 16%, halo 5 to 11%, rapture 2 to 14%). The causes are runs at 1.5-beat spacing (fates 29-32, 45-47, 93-96, 105-110: every other strike on an off-beat eighth), runs whose gaps wander (rapture 81-84 and 105-108: 2, 1, 1.5, 1.25, 1.25, 1, 1.5...; emperor 133-136; halo 109-110: 1.75, 1.75, 1.5, 1.5), and 0.75/1.25 hops with no drum under them (emperor 154). Every built-in melee run of four or more is a repeated rhythmic cell of one to three gaps, with at most one change of pace and a cadence at its end (*Majesty*: 0.75, 0.75, 0.5 three times, then 1; *Shred*: 2 beats eleven times, then 1 beat); 13 of NEW's 45 runs of four or more are not (1 of OLD's 22). And of NEW's runs of three or more, 75% use one width and 60% strict left-right alternation, every guard straight down the lane.
The earlier off-grid figures below are superseded: aim for 15–45% off grid ([audit](lessons/rules.md)).

4. **Placement is a grid and enemies come from nowhere.** (high for the "creativity" remark; it was as true of OLD) 74% of built-in enemies stand off their 3 m grid point (59% moved in depth, 39% sideways), so a line of enemies is staggered and arrives at different distances; ours: 0 to 7%. Built-in charts use 30 spots a level and four heights; ours 11 to 28 and two. 17% of built-in shots are pop-ins (90th percentile 64%) and 47% runners; NEW is 61% pop-ins (pirates 96%) and 33% runners. Built-in guards come from five sequences, 46% of them running in at 15 to 45 degrees from their own side, 12% dropping from above (`__RobotLand_Shield`) and 8% on the long run (`__Long_Shield_Run`, 3.7 s in view); ours all run straight down the lane.
5. **The aim zigzags.** (moderate) Consecutive shots cross the centre 25 to 50% of the time in NEW (built-in 24%) and stay on a spot 1 to 9% (built-in 14%). Built-in shooting holds a spot or steps to a neighbour; ours ping-pongs across the body, which reads as busy without building.
6. **Less shooting, less air.** (moderate; OLD was the same) The built-in charts give the gun 96 trigger pulls a minute (melee 91) and still leave 30% of the chart in gaps of over two seconds (melee 45%); ours give it 49 to 78 and leave 2 to 38%. Strikes and dodges took the place of shots instead of being added between them, and the air went into steady two-beat spacing instead of breaths between bursts. The old crowding rule capped bursts at five shooters in 1.5 s; the current limit is eight ([audit](lessons/rules.md)).

**[interpretation] The corrected rule.** A four-bar block is still given to one verb (keep 40% or more one-verb blocks and all-three blocks under 10%: NEW's 40 to 86% and 0 to 10% are right), but inside it:

- **Hand the strikes over.** In a level with punching, 25 to 55% of strikes have a shot as the moment just before or after them (the built-in melee range). The usual unit is a run of two to four strikes framed by shots: shots stepping in, the strikes, then shots stepping out on the side of the last strike (*Good News*: `s0 s0 s0` then `n-1 n-2`, mirrored the next time). A bare run of eight or more is the level's signature, used once or twice (*Shred*, *Majesty*), not every punch passage.
- **Keep the pulse in the loud bars.** In bars within 4 dB of the loudest, 30 to 50% of the gaps between moments are one beat, no more than half are two beats or longer, and a level with a reason to has flurries (5 to 15% half-beat steps: a stream of single pop-ins, a Tough's double tap, a strike pair). A punch passage keeps the pulse by adding a shot or a Tough on the beats between its guards, not by spacing guards further apart.
- **A punch run is a rhythmic cell.** Choose one to three gaps the drums actually play, repeat them, and end with a cadence (a longer gap, a guard for each hand, or the hand-off shot). No 1.5-beat runs unless the music plays dotted quarters; no run whose gaps wander.
- **Give a run a shape and a direction.** Change the width across the run (`s0` to `s-`/`s+` to `s--`/`s++`), break the alternation (`s- s- s+`, `s0 s- s+`, both hands on the cadence), bring guards in at an angle from their own side (`Chart.foe(beat, 0, 0, 's', 'M', 'shield', dx=±0.5, dz=-11, yaw=150 or 210)`; untested in our headset) or down from above (`__RobotLand_Shield`, not yet in chartkit's short names), and let a strike follow a lean on its open side (`|R&s--`) once or twice a passage: built-in melee levels put 11 to 16% of strikes beside a lean (*Majesty*, *Say Más*, *Shred*).
- **Place like a crowd, not a chessboard.** Offset 15–45% of enemies from the grid point ([audit](lessons/rules.md)): a metre or two in depth (`dz`) so a line arrives as a ragged volley, half a metre to a metre and a half sideways so two enemies in one column are not stacked; use column 0 (built-in 26% of enemies) and a third height. Bring a pop-in out of something (a door, a pad, a hatch) or replace it by a runner with a clear run-in; keep pop-ins under about 40% of shots unless the world stages every one.
- **Let the aim travel.** Hold a spot for two or three shots or step to the neighbouring column; cross the body on purpose (a call and response, a sweep) rather than on every shot. Aim for fewer than 35% centre crossings and 8% or more stays ([audit](lessons/rules.md)).
- **Keep the gun busy and breathe between.** 75 or more trigger pulls a minute in a level that is not a pure melee level (built-in 10th percentile 73), more Toughs in loud bars as a preference, not borne out by the built-in levels ([audit](lessons/rules.md)), and air in whole bars after a peak rather than spread as two-beat gaps.

`python3 tools/chart_patterns.py --track KEY --reference --no-bars` prints these numbers beside the built-in spread and the melee median (the reference is `tools/official_study/feel_reference.json`). None of the corrected rule has yet been played; it is the hypothesis the next headset round tests.

## What the tens do: the body, locked to the music

After the round-3 levels the player put it this way: "our maps are good. They just don't necessarily hit incredible feel ... how can they feel more rhythmic, more fun, more dynamic?" He named the built-in charts that are tens for him "in terms of physicality": *Shred*, *Majesty*, *Work*, *Religion* and *Revelations*; and as "pretty goddamn good" *Black Magic*, *Replicants*, *Nobody Wants You*, *R U Afraid*, *The Grave*, *Lilith* and *Not Dead Yet* (the dual-wield "Last Ride" of the Smoke and Thunder campaign). The other 31 he did not rate; they are not weak ("they all have something special"). So this section asks what the five (and the twelve) do that the unrated charts and our nine do not, measured on the 43 Hard charts, our nine as they stood on 1 December 2026, and a note-level transcription of the songs ([Hearing a song at note level](#hearing-a-song-at-note-level)).

**How sure.** Five tens and twelve rated charts, one player's memory, many numbers tried: every effect here is exploratory. An AUC is the chance that a ten scores higher than an unrated chart (0.5 is nothing; one ten moving from top to bottom changes it by about 0.2). Two independent re-analyses (one by another model working from the raw data) reproduced the numbers marked [measured]; a third model's critique is answered in the text. Predicting the player's ratings from the chart numbers alone, leave-one-chart-out, gives AUC 0.75 for the tens (0.65 for the twelve); from the song alone (tempo, loudness range, quiet bars, accents) 0.61 (0.58). The chart carries more than the song, and neither much. Nothing here has been played; the pilot below is the test.

### The numbers

[measured] Medians: tens / the twelve rated / the 31 unrated / our nine. `tools/feel_check.py` prints each beside the built-in spread.

| | Tens | Rated | Unrated | Ours | AUC tens vs unrated | What it says |
| --- | --- | --- | --- | --- | --- | --- |
| body moves (strikes, leans, squats, gates) per 100 beats | 25.5 | 21.1 | 10.3 | 24.3 | 0.82 | the tens work the body twice as hard as the unrated; **ours already do**, mostly with strikes |
| dodges a minute | 20 | 21 | 11 | 18 | 0.80 | |
| moments with two verbs at once (a target on a dodge, a duck under a shot) | 9% | 8% | 3% | 2% | 0.88 | the best single separator |
| compound dodges (a pillar and a bar, two pillars, a centre pillar with a gate) | 10% (2 to 28) | 6% | 1% | **0 in all nine** | 0.76 | |
| dodges carrying an enemy on the same moment | 28% | 31% | 16% | 10% | 0.71 | chance, from the densities, is about 11% in every group: ours are at chance |
| the shot after a lean: on the body's side / centre / the pillar's side | 35 / 27 / 38% | | 45 / 28 / 27% (all built-in) | 87 / 2 / 11% | | *Revelations* leans one way and shoots the other on every beat |
| body moves per loud bar (within 3 dB of the loudest) | 1.11 | 0.84 | 0.41 | 1.04 | 0.88 | |
| body moves per quiet bar (8 dB or more below) | 0.33 | 0.18 | 0.37 | **1.13** | | ours keep working in the quiet bars |
| gaps of 2 s or more between moments | 9% | 9% | 10% | **3%** | | ours never breathe |
| bar-to-bar density spread (coefficient of variation) | 0.64 | 0.61 | 0.74 | **0.49** | | ours simmer at one level |
| runners (seen running in for 1.25 s) / pop-ins, of shots | 54 / 44% | 56 / 11% | 34 / 25% | 30 / 66% | | |
| centre pillars, of leans | 10% | 10% | 20% | 0% | | |
| main verb changes from bar to bar | 24% | 19% | 20% | 34% | | ours churn |
| dodges on a drum hit, as a lift over chance (note-level drums) | 1.25 | 1.16 | 1.06 | 0.99 | 0.75 | ours float: our strikes are on the drums, our leans and ducks are not |
| when the music repeats a bar, the chart repeats its rhythm | 47% | 40% | 41% | 26% | 0.57 | a built-in habit, not a tens one; the gap to ours survives a density-matched baseline (21-27 points against 6) |
| enemies off the grid point | 50% | 67% | 73% | 65% | 0.20 | **not** a tens trait: the tens are more on the grid |
| strikes a bar | Shred 0.26, Work 0.22, Majesty 0.84 | 9 of 12 have none | | 0.45 (genesis 0.78) | | physicality does not need strikes |

What does **not** separate the tens from the unrated: one verb per four-bar block (unrated 0.85 purity, tens 0.79), strikes handed to a shot (*Majesty* 2%, *Shred* 37%), leans alternating sides (0.53), cue-on-onset locking of all cues heard with band-split drums (everything is "on the drums" at quarter resolution), the songs' groove regularity.

### The principles, ranked

1. **Fuller moves, not more moves.** [measured] A ten asks two things at once: the Near enemy on the beat the lean opens (`|FR&nN+1`: the body goes left, the gun right), a duck under a wall (`n-3^&n-2^&n-1^&-` then the mirror, one level's finale), a guard on the open side of each pillar (`s++&|L s-&|R s+&|L s--&|R`, one level bar 44), a heavy on a centre pillar (`cN0&|C`, one level's altar: shoot the big one while choosing a side), a pillar with a shallow bar (`-&|C`, one level). Aim for 10 to 20% compound dodge moments and a quarter or more of dodges carrying a target, and put the shot after a lean on the body's side, the centre or across it in about equal parts (across the body: after the lean, not on its beat, or the pillar hides the enemy; at 135 BPM and above the pop-in lead makes that two beats after). A duck bar spans the lane: within one beat of a punch, put no obstacle on the punched enemy's path (two beats above 170 BPM); within half a second, put the dodge first; from the limit on, a punch may lead into a dodge run ([audit](lessons/rules.md)). In our notation a compound dodge is `|L&-`, `|C&|ER`, `-&|C`; none of our levels has ever written one, so the first ones need a headset check (`|G`, the narrow gate, was once too narrow).
2. **Rest the body in the quiet, work it in the loud.** [measured] Body moves in the quiet bars a third of those in the loud bars or fewer; whole bars of air after peaks; one gap of two seconds or more in ten. A song without quiet bars (emperor: 3.9 dB from quietest to loudest bar) needs the chart to make them: an empty bar at a section turn reads bigger than any accent there.
3. **Each passage one cell, repeated and grown, changed where the music changes.** [reading, supported by repetition and churn numbers] Every ten is built of one- or two-bar cells played three to eight times: *Shred*'s two-bar slalom `. . n0 |C` / `|G |C |G .` four times, then centred guards on 2 and 4 six bars, then every beat, then release; *Majesty*'s Tough cell `t0^ . t+1 . . . . . . . . . . . t+2 t+1` (step 0.25) six bars, sides turning; *Religion*'s accordion `n-1 . n+1 .` / `n-2 . n+2 .` / `n-1 n+1 n-2 n+2` / `n-3 n+3 . .`, then with Toughs. A later statement grows one thing (wider, a duck added, Toughs, a row up); the cell changes at the music's section boundary; when that music returns, the cell returns.
4. **Lock the body to what the drummer plays.** Dodges on drum hits are a weak preference: lift about 1.1, with chance at 1 ([audit](lessons/rules.md)). [measured on all 52 songs, transcribed] Measured as a lift over random moments at the same places in the beat, the tens' dodges land on a kick, snare, tom or cymbal hit 1.16 to 1.35 times as often as chance (median 1.25; all twelve rated 1.16, unrated 1.06, AUC tens against unrated 0.75); ours median 0.99 (halo 0.51, derezzed 0.73, rapture 0.88, saga 0.90; about half of derezzed's dodges are in drumless bars). Our strikes are on the drums already (90 to 100%): it is our leans and ducks that float. In one level and one level 93 to 100% of dodges sit on a hit; where the drums stop, the body follows the riff (one level's breakdown, bars 17 to 22 (bar numbers as `tools/chart_patterns.py` counts them): `_ |R |L |R` with no drums at all, 62% of its dodges on synth notes). The sharpest case: one level's punch combo (bars 31 and 32) strikes on sixteenth steps 0, 3, 6, 8, 11 and 14, which is exactly where its drum stem hits (`S..BhhB.BhhBhhBh`): the run is the drummer's figure. Use `tools/score_sheet.py` to see the drum line and put leans, ducks and strikes on its hits; let the aim take the subdivisions.
5. **Strikes are one route, rationed into cells.** [measured that 9 of 12 rated charts have no guards; the rate is a prescription] A melee identity keeps its punch passages, but about 0.3 to 0.45 strikes a bar, each run a cell with one or two gap values the drums play, and the rest of the body work done by dodges. *Majesty* is the exception that is about guards; even there, punches have their own passages.
6. **Runners and Near anchors.** [measured] A runner gives the aim 1.25 s to track; rated charts shoot runners over half the time, ours a third. Near enemies (4 m) are a quarter of the tens' shots (*Revelations* half), ours a tenth: a Near target on a lean is the cheapest way to make a dodge carry something.
7. **Hold a verb per passage** (ours change their main verb bar to bar a third of the time; every built-in group a fifth) and **repeat when the music repeats** (built-in 40%, ours 25%). These fix our own habits; they are not what makes a ten.

### Each ten's special thing

Every rated chart pushes one idea far and ties it to its song ([measured] passages, [reading] what they ride):

- *Shred*: a two-bar slalom you can groove without aiming (`|G |C |G` on beats 1 to 3 over a chattering snare), answered by a punch ostinato you can groove without moving your feet (centred guards on the kicks of 2 and 4 for six bars, then every beat).
- *Majesty* (80 BPM, half-time bass music, a beat is 0.75 s): body-only choreography in the drumless breakdown, the brss Tough cell, and punch combos that trace the drum stem step for step.
- *Work* (86 BPM): the every-beat stack: a lean or duck on every beat for four bars with Near Toughs on the open beats and ducks under shots; and the widest staging palette (riders, drops, early-firing heavies).
- *Religion*: the accordion (columns widening as the arrangement builds) and the altar (one Near heavy on a centre pillar a bar, six times, over four-on-the-floor, after a long busy stretch).
- *Revelations*: the lean bolted to a Near target across the body, every beat, over a tom roll; then a burst of four and a whole empty bar.
- *Black Magic*: almost no dodging; wide sweeps and high Far trios, every rare dodge carrying a target.
- *Replicants* (150 BPM): Near targets swapping sides every two beats (a torso rock), then a corridor of same-side pillars (a held lean).
- *Nobody Wants You*: one two-beat body riff (`- n0` / `|C&|L n0`) returned at every chorus.
- *R U Afraid* (95 BPM): streams of same-side pillars every half beat, the body living tilted.
- *The Grave*: Near staircases out and back (`nN+1 nN+2 nN+3`, then the mirror).
- *Lilith*: gates every half beat, a bounce in place.
- *Not Dead Yet* (168 BPM, dual-wield, the clearest groove of all 52 songs): riders in exact six-bar cells, one per hand every two beats.

### The song factor

[measured] The tens' songs are slower (median 120 BPM; ours 135), have more quiet bars (17%; ours 9%) and sharper accents; they are not more regular. Two tens are at 80 and 86 BPM, where a beat lasts 0.7 s and an every-beat stack is playable; at 150 BPM and above the rated charts move the body on half bars (*Replicants*) or as a pulse in place (*Lilith*). So: a slow song is a budget for compound moves; a fast one takes body moves every two beats and leaves subdivisions to the aim; a flat one needs the chart to make its valleys. Our hardest songs for this are emperor (no quiet bars), halo (174 BPM) and genesis (a drumless fifth at each end); pirates has the most native contrast and its chart uses the least of it.

### Our nine against the tens

Every one of our levels has no compound dodge, shoots across the body after a lean almost never, keeps working through its quiet bars and almost never leaves two seconds of air. Beyond that (`python3 tools/feel_check.py --track KEY --accents local-scenes/KEY.accents.json --notes local-scenes/KEY.notes.json` flags each number outside the tens' range): derezzed's 50 dodges never carry an enemy and none chain; genesis has 0.78 strikes a bar and 21 dodges in the whole level; pirates has no Near enemy, six runners and the most quiet music; saga has the most body work but returns its pillar riff unchanged; emperor's flat song is charted flat; halo's 20-bar intro is pillars with nothing at stake.

### The pilot

genesis changes most under these principles on the song that rewards them best (117 BPM, a silent head, a loud funk loop that returns), and it is the level the player has liked most on the body, so it is the fair test. `gunkata/levels/genesis_pilot_chart.py` is a complete rechart that keeps every set piece and staging hook; `python3 tools/build_pilot.py genesis "local-scenes/Genesis - Hotel After Hours (pilot).zip" --audio local-scenes/genesis.48k.wav --accents local-scenes/genesis.accents.json` builds it beside the registered level, which is untouched. On the desk it moves the numbers the tens separate on (registered to pilot): dodges a minute 5.5 to 17.1, compound dodges 0 to 14%, two verbs on one moment 1.7 to 9.2%, dodges carrying an enemy 19 to 32%, shots across the body after a lean 0 to 25%, the dodges' drum-hit lift 1.03 to 1.43, strikes 87 to 46, with the workout (strikes, leans and squats a minute) 27.5 to 28.3. Two numbers did not move: verb changes bar to bar (a target carried on a dodge counts as a second verb) and the shot on the body's side after a lean (an enemy on the pillar's side on the lean's own beat is hidden by the pillar, so the shot across the body comes after the lean: a beat after up to 126 BPM, two beats after above it, where a pop-in is shown two beats early and would otherwise stand behind the pillar). If the pilot does not feel better in the headset, these principles are wrong and are revised before any other level is touched.

## Passages: what leads, one cell, and the ear before the headset

Round 4 applied everything above and one level was played with these words: "kind of easy... I don't feel like I'm moving my body too much... everything feels kind of random, not like I'm building to something... samey all the way through, not like there's intentional things to do... almost happenstance", and of a drumless intro, "there's a synth sound that's like a sway. It would be nice if there was things to dodge to that. You need to do a better job somehow of knowing what's in the music." Its whole-chart numbers matched the tens. This section is what was wrong and the method that replaced it. Where it disagrees with an earlier section, this one is right.

### What was wrong

- **The numbers were at the wrong scale.** A built-in chart is predictable inside a passage and contrasted between passages: one cell of a bar or two is stated, repeated and grown, and the next passage does something else. Ours was the reverse: a new figure nearly every bar, all at one size, so it felt random and samey in the same minute. A count of body moves a minute cannot see that.
- **A held-out test says the same.** Hide a built-in chart, predict each sixteenth from the music alone, and the prediction is modest (average precision 0.47 for "a moment here"; for which verb, no better than the position in the bar). Add what the chart itself did one, two and four bars earlier and it jumps (0.65; leans from 0.07 to 0.39). What a first-party charter writes next is mostly what they wrote a bar or four ago. The same test did not separate our chart from theirs: no score learned from 43 charts certifies a chart. A person's ear and body do.
- **"Rest the body in quiet bars" was wrong as a rule.** Loudness does not decide it. A figure that repeats for three bars or more is played, with the body, however quiet it is (Majesty 16-21, Work 1-3 and 45, Replicants 46-53); a pad or a vocalise that does not repeat is rested (Revelations 0-6). When the built-in charts rest they rest for a whole passage, not for a bar inside a busy one.
- **The hearing was blind to anything slower than a note.** A filter that opens once a bar has no hit and no clean note: the transcription showed scattered notes. `tools/song_gestures.py` reads sweeps, swells and pans from the stems.
- **The vocabulary was small.** Columns -1 to +1, pillars `|L` and `|R` only, guards within half a metre, mostly pop-ins: no move was big. The tens use columns 2 and 3, the centre pillar and the gate, wide guards, and runners the eye can follow.
- **Every check ran from the chart to the music** ("is this cue on a sound?"). Nothing asked what the music does that the chart leaves unanswered.

### What reading all 43 charts corrected

Every built-in Hard chart was then read passage by passage (684 spans; the catalogue holds the game's chart data and stays outside the repository). It corrected the rules above in these ways:

- **Shooting carries a chart; the body is concentrated.** About half of all bars are shooting only (tens 48%, all charts 59%), and the busiest quarter of bars holds 77% of all body moves in the tens and 97% across the library; the tens go 25 bars at a stretch with no body move. Ours spread the body over every bar (47 to 70% in the busiest quarter, 10 to 41% shooting-only bars). Plan where the body works: a few passages of chained, big movement, and long passages where the gun does the work.
- **The arc and loudness both shape where the body works.** Reference levels work the body about 5.5 times more in loud bars ([audit](lessons/rules.md)). The tens rest the body through loud bars (one level 88-99, one level 28-51) and work it in quiet, drumless ones (one level 16-21, one level 45-47). Across the library the drumless breakdown is very often where the feet work: the body keeps the pulse when the drums stop.
- **The cell is the size the music repeats**: one bar, two, a four-bar phrase, an eight-bar block, a whole chorus. Mostly the rhythm repeats and its contents vary; literal repeats are 2 to 30% of bars. One ten (*Work*) repeats a kind of bar rather than a bar. "State it twice exactly" is too strict: keep the rhythm, change one thing.
- **Close each section with the same gesture**, grown by one thing each time it returns. **When a figure returns, keep its rhythm and change the verb.**
- **Strike runs are short**: one to three, sometimes four to six, alternating or centred, then a bar or more of shooting or air; they mark seams and endings. The tens put them on kick or snare; other charts put them on a riff stab. Seven of the twelve rated charts have no strikes at all: a level can be aim-led.
- **Same-side pillars on every half beat are a hold**, gates on every half beat a squeeze: efforts ours never use.
- **Place a dodge against a shot**: the dodge on the beat before it, or a Near enemy arriving inside the lean.

### The method

1. **Hear three layers**: hits (`tools/listen.py`, the score sheet's drum line), notes (`tools/song_notes.py`), and gestures (`python3 tools/song_gestures.py --stems DIR --bpm B --offset O --sheet`). A layer that reads empty where the mix is loud is a failed reading, not empty music.
2. **Decide what leads, passage by passage** (4 to 16 bars): a drum figure, the kick's pulse, a riff, a vocal phrase, a fast line, a gesture that recurs, a held texture, or silence. Something that repeats in the same place for three bars or more leads over a generic pulse. The lead changes at a phrase boundary or where a stem enters or leaves, not bar by bar.
3. **Give each passage one cell** that answers its lead, and write down four things above it in the chart: the LEAD, the CELL (one or two bars), the one AXIS it grows on (side, width, height, kind, what a dodge carries), and the ENDING (a truncation, a payoff, a burst and a breath, or a hand-off). State the cell and repeat its rhythm before changing it, one thing at a time; the cell is as long as the music's own repeat (a bar, a phrase, a chorus). When the music returns, the cell returns.
   - A pulse under a voice: an ostinato on the pulse; the voice is answered at its phrase boundaries, never syllable by syllable.
   - A loop that does not build: build in space instead (wider, higher, heavier, more at once).
   - A drum fill or a tom run: fists on its hits, or dodges on its accents.
   - A recurring sweep or swell: one dodge each, the body deepest at its peak, and sometimes a shot after it ("sway, shoot, sway, shoot").
   - A pad that does not repeat, a tail, silence: rest, for the whole passage.
4. **Make the moves big and continuous**: dodges in chains or a steady two-beat alternation rather than singles, the gun crossing the lane, wide guards. Then make neighbours differ in verb or in rate, with at least one real valley.
5. **Find out where enemies can stand before promising a figure.** The world limits the vocabulary (a hall's columns, a roof's screens, a road only cars can stand on), and a duck bar or a pillar hides what is beyond it for about two beats either side. A two-bar "dodge bar, then shoot bar" cell survives where a dodge that carries an enemy does not.
6. **The ear before the headset.** `python3 tools/cue_listen.py --track KEY --audio "song.wav" -o local-scenes/KEY.cues.m4a` writes the song with a sound on every cue (whoosh: lean, travelling to the side the body goes; falling tone: duck; tick: shot; thump: strike). Send it to the person, with the old chart's beside it on a rechart. Ask: does it move with the music; what in the music has no answer; by the third time round, can you tell what comes next? It takes the length of the song; a headset round takes an hour. The file contains the song: it stays in `local-scenes/` and goes to nobody else.
7. Then the desk checks and the headset, which now test only what the ear cannot: what can be seen, what is comfortable, how tired you are at the end.

## The vocabulary

`tools/chart_patterns.py` reads a chart into what the body does (a shot with its aim, a strike with its hand, a lean with its side, a squat) and finds the figures below. The table counts them in the 43 built-in Hard charts and in our nine levels. "Charts" is the share of built-in charts that use the figure at all; "rate" is the median a minute where used.

| Family | Built-in: count, charts | Rate | Ours (9 levels) | What it is |
| --- | --- | --- | --- | --- |
| pair | 642, 98% | 4.3/min | 17 | two enemies on one cue; 59% symmetric (`n-1&n+1`), most often a column either side |
| wall | 661, 93% | 4.2/min | 7 | three or more on one cue: 61% three, 20% four; 81% a line at one height, 15% an arc or stack of heights |
| call-response | 398, 93% | 2.2/min | 18 | a group on one side answered within four beats by the same count on the other (`n-1 n-2 n-3 .` then `n+1 n+2 n+3 .`) |
| sweep | 221, 84% | 1.2/min | 28 | three or more single shots stepping one way, a beat apart; crossing the centre 42%, outward 39%, inward 19% |
| lone-heavy | 208, 84% | 1.3/min | 21 | a heavy with nobody within two beats (`cN0`, `c0`), 43% at Near range |
| near-rush | 281, 79% | 2.0/min | 3 | three or more Near enemies inside two bars (`tN-1 tN+1 tN-1 tN+1`) |
| slalom | 98, 79% | 0.6/min | 19 | three or more leans alternating sides; one beat apart 55%, two beats 28% |
| popburst | 211, 77% | 1.1/min | 3 | four or more pop-ins inside two beats, often a stacked column (`n-2&n-2^&n-2^^`) |
| far-perch | 497, 74% | 3.9/min | 22 | Far enemies a row up (`nF-1^:bsE`) |
| duck-shot | 235, 70% | | 9 | an enemy cue within a beat of a squat |
| lean-shot | 347, 65% | | 108 | an enemy within a beat of a lean, on the side the lean takes the body |
| lean-duck | 162, 65% | | 38 | leans and squats mixed, three to eleven dodges inside two bars (`\|EL \|L . . \|ER \|R . . _ _`) |
| gate | 243, 58% | | 0 | the narrow gate `\|G`, often in streams (*Lilith* 28 a minute) |
| stream | 113, 44% | 1.3/min | 0 | four to nine shot cues half a beat apart or closer |
| zigzag | 73, 42% | 0.8/min | 8 | single shots alternating sides (`n-1 n+1 n-2 n+2`) |
| lean-run | 61, 40% | | 0 | three or more leans to one side in a row (`\|EL \|FL \|L`, a squeeze) |
| strike-chain | 102, 35% | | 178 | two or more strikes two beats apart or less |
| lone-strike | 114, 37% | | 228 | a strike with no other within two beats |
| strike-handoff | 130 | | 494 | a strike followed within two beats by a shot |
| strike-shot-weave | 20, 26% | | 177 | three or more switches between shooting and striking inside two bars |
| lean-strike | 16, 12% | | 76 | a strike within a beat of a lean, on the lean side |

[measured] The built-in charts use about 16 families each (10th to 90th percentile 11 to 24). The families used least by us and most by them: pairs, walls, near rushes, pop-in bursts, far perches, streams, duck-shots and gates. The families used most by us and least by them: weaves, hand-offs and lone strikes. Easy and Normal keep every family (strike chains 89 and 83 against 102 on Hard; slaloms 64 and 80 against 98).

### Strike passages

[measured, 456 guards in 15 charts] Half the built-in guards are centred (`s0`, 51%); 34% are half a metre out (`s-`, `s+`); the rest wider. Runs come in a few rhythms:

| Rhythm | Example | Where |
| --- | --- | --- |
| backbeat, then every beat | `. s0 . s0` for six bars, then `s0 s0 s0 s0` | *Shred* bars 66 to 73: 18 guards, no shots |
| a syncopated combo | `s0 . . s0 . . s0 . s+ . . s- . . s+ .` (step 0.25: gaps of 0.75, 0.75 and 0.5 beats) | *Majesty* bars 31 to 32 and 39 to 40: 11 guards, alternating hands |
| a pair on the half beat after two pop-ins | `t-2:bsE . . . t+2:bsE . s- s+` (step 0.5), bar after bar | *Good News* bars 18 to 24 |
| both hands after a wall | a wall of four, then `. s-&s+ .` the next bar | *The Way Home* |
| strikes woven with leans | `s--&t-2 . \|EL . t-3 s++ \|FL s--` (step 0.25) | *Say Más* bar 41 |

[measured, 456 guards, 1 December 2026] How the guards come at the player differs as much as where they stop: 303 run the default 5 m run, 53 drop from above (`__RobotLand_Shield`, *Say Más* 16, *Soulbound* 10), 63 appear in place (`BeatSpawn_` shield sequences) and 35 take the long run (`__Long_Shield_Run`, 15 m over 3.7 s: *Majesty* 15). 46% of them run in at 15 to 45 degrees off straight, and a guard right of centre comes in from the right 81% of the time (112 of 138). *Majesty*'s guards stop half a metre from the player, not one; its runs widen as they go (0.2 m out, then 0.3, 0.4, 0.5). Every one of our guards runs straight down the lane on the default run, mostly at one width.

A guard for each hand on one cue (`s-&s+`) occurs 32 times in 9 charts; three at once (`s0&s--&s++`) in *Say Más*. A shot follows the last strike of a run on the same side 19 times and on the other side 21: [measured] there is no rule that the shots continue the strikes' direction.

### Dodge passages

[measured] Slaloms are short (three to five leans, 4.5 beats median) and come in blocks: a bar with a dodge is followed by another twice as often as chance (median lift 2.2, 42 charts). A quarter of dodges carry an enemy on the same cue (478 in 37 charts), and lean-shots put that enemy, often at Near range, on the side the lean takes the body to: `nN-2v:stE&|R . nN+2v:stE&|L` (*Nobody Wants You*; `v` there stands on lower ground, which our worlds do not have, so write it on the floor). Squats come in runs (`- - -` on the half beat in *Pretty Waste*, with pillars either side: `c0:stE&-&|EL -&|L - - -&|ER -&|R`).

### Shooting figures

- **Walls and heavies** on beat 1 or 5 are a preference, not borne out by the built-in levels ([audit](lessons/rules.md)); walls are mostly lines across the lane: `n-1:bsE&n0:bsE&n+1:bsE`, four wide, or a stack in one column on each side (`nF-3^^&nF-3^&nF-3` and the mirror, one level).
- **Call and response** is the commonest way to move the aim across the body: a group of two or three on one side, then the same on the other, a bar apart (`n-1 n-2 n-3 .` / `n+1 n+2 n+3 .`). It is also how riders and bombs are used (`m-&m-&m- . . . m+&m+&m+`).
- **Streams** are runs of half-beat cues with one thing held fixed (row, range or type): `t-2:brss t-1:brss t+1:brss . t+2:brss` on the sixteenth.
- **Near rushes** bring runners to four metres, Toughs alternating sides on every beat (`tN-1 tN+1 tN-1 tN+1`), often ending on a Near heavy.

### Sequences

[measured] The built-in charts use 8 to 19 different enemy sequences each (median 12); ours use 4 to 6. Beyond the default runner and `bs`, the built-in favourites are `BeatSpawn_Stationary_Early` (1,282 enemies, 35 charts; ours 0), `Run Forward_Shoot` (568, 24 charts), `Stationary_Early` (405, 20), `Run_Shoot_Stop` (344, 18), `Run_BeatShoot_Stop` (255), `BeatSpawn___DefaultEnemySequence` (234), `BeatSpawn_Run_Shoot_Stop` (214) and `__RobotLand` (203). Every one of these has a short name in chartkit (`bsE`, `rfs`, `stE`, `rss`, `rbs`, `brss`, `drop`) except the beat-spawned runner. `bsE` fires a quarter second after appearing; with this project's early pop-ins (charting.md, "Where this project departs on purpose") that is before the beat it is written on, so use it only where a fast answer is the point. Which sequences have been seen in a headset is in [charting.md, "Stock sequences"](charting.md#stock-sequences).

## What the music decides

[measured unless marked] For each family and each kind of bar, the bars that hold it were compared with the same song's other bars (music standardised within the song). Effects are in standard deviations; "k of n" counts the songs that agree.

| Finding | Strength |
| --- | --- |
| A bar with no drums, a drop-out, the bar before a big jump and quiet bars are rests (rest rate 38 to 56% against 23%; 24 of 30 to 14 of 16 songs). Already in charting.md. | strong |
| Shot cues sit on the kick (59% against 49% of the same positions, 33 of 43 songs) and the snare (63% against 56%, 30 of 43). Strikes on the kick (42% against 29%) and snare (44% against 35%). Leans on the hats (47% against 39%, 25 of 37). Squats on nothing in particular. | moderate |
| Which drum the cues follow changes from section to section in 35 of 36 songs: kick in 127 sections, snare 77, hats 39, bass 26, vocals 17, lead 15. | moderate (the winner can flip on noise) |
| When the music of a bar returns eight or more bars later, the chart keeps the same verbs 63% of the time against 46% for any two bars of the song, but repeats the bar exactly only 8% and mirrored 1%. The rest is the same verbs with a different figure (40%) or different verbs (34%). | moderate, 649 bars |
| Strike runs sit in instrumental bars (vocals −0.44 SD, 11 of 13 songs; fewer vocal onsets 11 of 13) with the kick on more beats (+0.36, 9 of 13). An independent second analysis of the same data found the same (vocals 7.5 dB lower in strike-chain windows, 12 of 15 songs). | weak to moderate, 109 bars in 15 songs |
| Squats and lean-duck figures lean the other way, to sung bars (vocals +0.16 to +0.17 SD, 18 of 26 and 23 of 31). | weak |
| Call and response goes with a busy backbeat (hats +0.44 SD, 29 of 40; snare on 2 and 4, 31 of 40). Walls and near rushes with more kicks (23 of 33, 22 of 32). | weak to moderate |
| Gates come in builds: a riser ends at the next bar line (+0.35 SD, 10 of 16). | weak |
| Slaloms come in less syncopated, later parts of the song (−0.29 SD, 19 of 27). | weak |
| A bar's music predicts whether it holds a strike, a dodge or two verbs: no (leave-one-song-out AUC 0.50, 0.50, 0.54; within-song 0.50 to 0.54). Strike runs a little (0.62). | measured null |
| Similar music elsewhere predicts what a four-bar block is given to: no (55% right against 60% for always guessing "shooting", 1,162 blocks). | measured null |
| Pitch traced by positions (melody up, aim up or out): no. Consecutive shots move with the lead's pitch 244 times and against it 227; 7 songs lean one way, 6 the other. A second analysis found 278 of 547 for columns and 126 of 275 for height. | noise |
| Snare fills, rolls, half time and syncopated melody: no figure is more likely in them than elsewhere (fills: 63% plain shooting, as any bar). Already in music_to_chart.md. | noise |
| Passages start on bar 1 of 4 no more often than chance (strike passages 24% against 25%, dodge passages 31%). | weak at most |

**[interpretation]** The built-in charters chose each passage's verb for the level, then placed it with the music: density from loudness, air where the drums go, the cues on whichever drum carries the section, and a returning section given the same kind of action in a new shape. The few music cues that do lean one way are worth using as tie-breakers: strike runs where the band plays without the singer and the kick is on the beat, dodges under a vocal line, gates in a build, call and response over a busy backbeat.

**What the built-in charts put where our guide had a formula** [measured, bars of that kind across the 43 charts]:

| Music | What the built-in charts do there |
| --- | --- |
| drumless intro, level above −14 dB (175 bars, 26 songs) | shooting 59%, nothing 28%, dodges 12%. Mostly single shots and call and response; a slalom in 3% |
| first bar of a big jump (55 bars, 27 songs) | shooting 65%, nothing 18%, shooting with a dodge 13%, a strike 4% |
| drumless bar inside the song (194 bars, 30 songs) | nothing 27%, shooting 41%, dodges 24%, strikes 9% (strike chains 7%) |
| snare fill (770 bars) | as any bar: shooting 63%, walls 12%, rests 9% |
| loud groove, kick on three or more beats (170 bars, 13 songs) | shooting 64% (near rushes 19%, walls 12%, call and response 11%), shooting with dodges 18% |

So "the drumless intro is a slalom" and "the drop is dodge, dodge, dodge, punch, shoot" are this project's inventions. They are good ideas for one level each. Used in every level they are a signature that makes nine levels one level.

## Identity

### What makes a built-in level itself

[measured] Each built-in chart stands out from the median on one to three axes, and different charts pick different axes:

| Axis | Built-in range (10th to 90th percentile) | Levels known for it |
| --- | --- | --- |
| strikes a minute | 0 to 9 (melee median 9.7) | *Majesty* 17, *Good News* 11, *Say Más* 11 |
| leans a minute | 2.5 to 22 | *Lilith* 32, *Arbiter* 29, *Requiem* 22 |
| squats a minute | 0 to 8 | *Pretty Waste* 15, *Arbiter* 14 |
| Near share | 2 to 42% | *Arbiter* 65%, *The High Priestess* 57%, *Replicants* 52% |
| Far share | 0 to 19% | *Soulbound* 28%, *Embers* 26% |
| raised share | 15 to 37% | *My Mind* 54%, *Another Day* 46% |
| Tough share | 9 to 32% | *Fist Fight* 94%, *Majesty* 45%, *Uprising* 41% |
| heavy share | 2 to 18% | *The High Priestess* 35%, *R U Afraid* 31% |
| pop-in share | 3 to 59% | *Sword of Truth* 88%, *Dark Skies* 84%, *Another Day* 79% |
| rest bars | 9 to 32% | *Sword of Truth* 53%, *The Heat Seeker* 47% |
| walls a minute | | *Destiny Is Calling* 17, *Not Dead Yet* 12, *Sword of Truth* 11 |
| pairs a minute | | *Download the Future* 17, *Replicants* 8 |
| gates a minute | | *Lilith* 28, *Requiem* 11 |
| lean-shots a minute | | *Arbiter* 17, *Nobody Wants You* 12 |
| enemies a minute | 56 to 82 | *Not Dead Yet* 115, *Destiny Is Calling* 104 |

Inside a chart, the built-in levels change their leading idea between consecutive four-bar blocks 72% of the time (ours 54%) and use about nine distinct block ideas (ours 4 to 9). Bar by bar they repeat a lot (56% of bars repeat an earlier bar exactly, mirrored, shifted or in rhythm), and an idea comes back a median seven bars later (ours 4 to 42). So a built-in level is a few strong ideas in distinct blocks that come back with variations, not a constant mixture.

### How ours are samey, in numbers

| | Built-in median (10th to 90th) | Ours (derezzed, genesis, emperor, halo, fates, saga, matrix, pirates, rapture) |
| --- | --- | --- |
| one-verb blocks | 60% (40 to 89) | 0, 12, 11, 9, 4, 8, 0, 4, 0 |
| all-three blocks | 0% (0 to 5) | 40, 12, 41, 23, 8, 13, 41, 22, 24 |
| verb changes | 21% (5 to 31) | 49, 46, 57, 51, 67, 54, 66, 68, 70 |
| longest run of shots | 38 (20 to 73) | 5, 11, 7, 8, 8, 8, 6, 4, 4 |
| strike share | 0% (melee 10 to 28) | 21, 31, 29, 27, 31, 21, 29, 29, 31 |
| strike bars | 0% (0 to 16) | 44, 43, 48, 40, 48, 40, 49, 49, 46 |
| lone strikes, of strikes | | 23, 8, 47, 18, 30, 50, 42, 48, 40 |
| centre guards | melee 59% | 0, 6, 1, 0, 0, 0, 0, 0, 0 |
| Near share | 13% (2 to 42) | 2, 5, 5, 2, 1, 1, 3, 1, 2 |
| Far share | 6% (0 to 19) | 4, 3, 4, 0, 0, 0, 0, 0, 0 |
| Tough share | 18% (9 to 32) | 5, 10, 8, 13, 6, 3, 5, 7, 3 |
| sequences used | 12 (8 to 19) | 5, 4, 6, 6, 6, 6, 5, 5, 4 |
| aim swing | 14° (9 to 27) | 28, 16, 16, 30, 30, 28, 28, 30, 28 |
| pairwise figure-mix similarity | 44% (20 to 71) | median 95% (85 to 98) |
| pairwise identity distance | 1.54 (1.10 to 2.16) | median 0.85 (0.59 to 1.14) |

[interpretation] The house rules made this. "Alternate strikes and shots so each move sets up the next", "never shoot more than nine times without a strike or a dodge", "change verb on half of all actions" (the hotel's numbers, charting.md), the drop formula, the drumless-intro slalom, guards always half a metre out and taking turns by hand, and the crowding rules that push every shot off a strike all pull every bar toward the same mixture of a strike, a few single pop-ins and a lean. Each rule was right for the moment it came from; applied everywhere they removed the contrast that gives a level its shape. The hotel was the favourite because its blocks of strikes were the most concentrated of the nine (54% of its strikes in runs of four, the only one of ours near the melee levels), not because it mixed most.

### Choosing an identity for a level

1. **Pick one to three axes from the table above and push them past the built-in 90th percentile**, and keep the others near the median. A level is remembered for what it does more than anyone else.
2. **Choose a palette of three to five families** for the body of the level and one or two for its climax. Leave most other families out. Write them down at the top of the chart module.
3. **Make it different from every other level of ours.** Run `python3 tools/chart_patterns.py --compare --track ...` with all registered levels: a new level should be under 70% figure-mix similarity and over 1.1 identity distance against each of the others (a rule of thumb: the built-in 90th and 10th percentiles of pairs).
4. **Decide the strike budget per level, not per bar.** A melee level has 8 to 17 strikes a minute in runs; a shooting or dodge level may have one or two strike passages, or none.
5. **Write the identity's two or three signature passages first**, in notation, and place them on the song's biggest moments; then fill the rest with the palette.
6. **Plan an intensity arc** with at least three tiers (for example: single shots and air, then the palette's main figure, then the climax figure) and let the peak come anywhere from a third of the way on; a late peak is one style ([audit](lessons/rules.md)). Introduce the climax figure early in a simpler form (two guards where the climax has eight, one pillar where it has a slalom) and develop it, so the end is a payoff rather than a surprise.
7. **Write the identity down at the top of the chart module** (`# The identity: …`, as every chart in `gunkata/levels/*_chart.py` does) **and encode it in the level's test** ([below](#identity-in-the-tests)).

## What recharting nine levels taught

After a headset session in which the nine levels looked great but felt alike, they were recharted to these rules by nine separate assistants, each to its own identity. These are the things that had to be sent back or fixed afterwards. None of the recharts has yet been judged in a headset as a set.

### Keep the body working

Moving to one-verb blocks tends to **remove** body work. Five of the nine first recharts cut their strikes by half or more while leans and squats stayed where they were, and had to be redone: the playtester had asked for levels that are more physically engaging, not less. A punch passage taken out of the mixture has to come back as a run of strikes somewhere, not disappear.

- **Compare the workout summary before and after** (the build prints it: charting.md, "The workout summary"). Strikes, leans and squats a minute added together must not fall, unless the identity says so and names the trade (a marksman level gives up strikes for leans and height). The halo test holds its strikes to a range a minute and its leans and squats to a floor set above the chart it replaced (`test_it_is_high_and_far_and_punches_only_in_its_blocks` in `tests/test_level_halo.py`).
- **Strikes go into runs and blocks; they are not deleted.** Where a lone strike was handed to a shot, gather it with its neighbours into a punch sequence in a loud instrumental passage.
- **A dodge-only bar is a rest bar to the tools.** `tools/flow_metrics.py` and `tools/chart_patterns.py` count a bar with no enemy as rest, whatever obstacles it holds. So adding dodge passages raises "rest bars" and lowers enemies a minute, and on its own that is not a sign of an empty chart: read the workout lines beside it.

### Figures the sightline check refuses

Many proposed figures were legal in the chart report and then failed `tools/check_sightlines.py`, because a pop-in stands in the world for one or two beats before its beat and obstacles hide it there. They are listed in [charting.md, "Figures that hide their own enemies"](charting.md#figures-that-hide-their-own-enemies), with what worked instead. Read them before writing a dodge or lean figure, not after the check.

### Guards at speed

At fast tempo, same-hand guards (every guard with one pistol) need at least one beat and 0.35 s; same-side guards need at least one beat, or two at 170 BPM and above. Alternate sides in one-beat runs. Runs can differ by width, side pattern and length ([audit](lessons/rules.md)). The rules are in [charting.md, "Guards"](charting.md#guards).

### Identity in the tests

A shared house rule such as "strikes are more than 12% of enemies" made every level the same; it became a rule per level. Each level's test (`tests/test_level_KEY.py`) states its own identity as numbers a rechart cannot drift from: the strike range a minute, the bars where the punch blocks are and that strikes stay inside them, the length of its runs, the footwork floor (leans and squats a minute), the share of Near, Far or raised enemies the identity promises, and the timing of its set pieces against the chart. `tests/test_level_halo.py`, `test_it_is_high_and_far_and_punches_only_in_its_blocks`, is the worked example.

### Numbers are a prompt to look

Two levels can measure alike (one-verb blocks of 78 and 87%) while being built on different moves: the block measure counts ducks and leans as the same verb, and a marksman's lean-shots and a trench run's ducks both read as "dodge". Use `--compare` and the identity table to find what to look at, then read the bars. A close pair is a reason to read both charts side by side, not a verdict.

### Second opinions

A reader who had not seen a chart, given only the chart and this guide, found things its author did not. What the second opinions added, worth checking on any chart:

- An intensity arc with at least three tiers, the peak anywhere from a third of the way on (step 6 above; [audit](lessons/rules.md)). Several recharts were one level of intensity from the first drop to the end.
- The climax figure introduced early in a simpler form and developed.
- Recovery after long strike runs: two or three beats of air, then something easy (single shots near the centre), not a wide wall.
- Hand patterns that vary between runs (left-right, left-left-right, both hands on one cue), not the same alternation every time.
- Aim travel is a felt axis: a passage that keeps the aim in one small area and one that sweeps across the body feel as different as a shooting passage and a dodge passage.

## The method

1. **Map the song** (CLAUDE.md step 2), and if you can, make its features file (`tools/song_features.py`, below).
2. **Choose the identity** (above). Check it against the other levels.
3. **Cut the song into passages.** `python3 tools/pattern_advisor.py FEATURES.json` prints sections: structure segments split where the level jumps or the drums stop or return, four to sixteen bars each, with what the music does and which earlier section each one returns.
4. **Give each passage one verb, or a deliberate two-verb weave**, from the palette: a shooting figure, a punch sequence, a dodge sequence, or air. Change the verb or the figure from one passage to the next. Mix all three verbs inside four bars only for a climax, once or twice a song (the built-in 90th percentile is 5% of blocks). The verb is the passage's spine, not all of it: hand strikes over to shots (25 to 55% of strikes in a punching level), keep a one-beat pulse in the loud bars, write punch runs as rhythmic cells, and place off the grid ([Feel](#feel-what-the-one-verb-rechart-lost)).
5. **Place inside the passage with the music**: density from loudness (charting.md), the cues on the drum that carries that section, rests where the drums go, the thin bar before a jump of 6 dB or more: at most one action or a dodge with no enemy ([audit](lessons/rules.md)). Use the weak cues as tie-breakers: a punch sequence where the band plays without the singer and the kick is on the beat, a dodge sequence under a vocal line, gates in a build, call and response over a busy backbeat.
6. **When a section returns, keep its verb and change the figure**: mirror it, add a row or a Tough, swap the rhythm (63% of the built-in returns keep the verbs; 8% copy the bar).
7. **Let passages run.** A shooting passage can be twenty or forty shots (built-in median longest run 38). A punch sequence is four to eighteen strikes. A dodge passage is a bar to seven.
8. **Measure**: the build report prints a `texture:` line (`Chart.texture`) with the share of four-bar blocks given to one verb and the share that mix all three, and a `?` line when the first is under 30% or the second over 15%. `python3 tools/chart_patterns.py --track KEY --reference` should show one-verb blocks of 40% or more, all-three blocks under 10% (the climax), and the identity axes you chose outside the built-in median. `python3 tools/chart_patterns.py --compare --track KEY` plus every key already in `gunkata/levels/` (and `derezzed genesis emperor`) shows whether the new level is its own.
9. **Check the body.** Strikes, leans and squats a minute together must not be lower than before a rechart, or than the level's identity promises ([Keep the body working](#keep-the-body-working)).
10. **Check the feel.** The same `--reference` output prints the feel numbers ([Feel](#feel-what-the-one-verb-rechart-lost)). Before a playtest: strikes handed to a shot 25 to 55% (a level with punching), one-beat steps 30% or more, two-beat steps under 35%, aim crossing the centre under 35%, enemies off the grid 15–45%, aim stays 8% or more ([audit](lessons/rules.md)), trigger pulls 75 a minute or more unless the level is a melee level. A number outside these is a passage to read, not a verdict.
11. **Check it against the tens.** `python3 tools/feel_check.py --track KEY --accents local-scenes/song.accents.json --notes local-scenes/song.notes.json`: compound dodges and two-verb moments present, body work resting in the quiet bars, some two-second breaths, the body's moves on the drum hits ([What the tens do](#what-the-tens-do-the-body-locked-to-the-music)). Write the passages against `tools/score_sheet.py`, not against the bar's loudness alone.

The safety rules still hold: every margin in charting.md's "Timing margins", its figures that hide their own enemies and its guard spacing, and every entry of "Things that cost a playtest to learn". For one-beat guard runs alternate sides, and check visibility ([audit](lessons/rules.md)). A gate (`|G`) is used 243 times by the built-in charts (one level 28 a minute), and one of our playtests found the 0.65 m between its colliders too narrow: test it in a headset before relying on it.

## The tools

### tools/chart_patterns.py: what a chart is made of

```sh
python3 tools/chart_patterns.py --track KEY                     # a registered level, built from its code (no audio needed)
python3 tools/chart_patterns.py --track KEY --reference --no-bars   # numbers only, beside the built-in spread
python3 tools/chart_patterns.py "local-scenes/Song - World.zip" --accents local-scenes/song.accents.json
python3 tools/chart_patterns.py --compare --track derezzed genesis emperor halo fates saga matrix pirates rapture
```

- **Bar by bar**: each bar's enemy count, verbs (`S` shoot, `K` strike, `D` dodge), whether it repeats an earlier bar (`same`, `mirror`, `shifted`, `rhythm`, and how many bars back) and the figures in it. Section names come from the chart with `--track`.
- **Identity and variety**: the numbers of the tables above, each beside the built-in 10th percentile, median and 90th percentile and the median of the seven melee charts, flagged `low` or `HIGH` outside the range. The legend is printed under them.
- **Feel**: the twelve numbers of [Feel](#feel-what-the-one-verb-rechart-lost) (`FEEL_LEGEND`), printed with the identity numbers. Their built-in spread is `tools/official_study/feel_reference.json` (aggregates only), remade from a study folder with `python3 tools/chart_patterns.py --write-feel-reference ~/.gunkata/tmp/study`.
- **Figures a minute**: each family's rate beside the share of built-in charts that use it and their median rate. `never here` marks a family 60% or more of built-in charts use that this chart never does.
- **`--compare`**: figure-mix similarity and identity distance for every pair, with the built-in spread and a warning when the charts given are closer than 90% of built-in pairs.

A ZIP has no bar lines; give `--accents` (the map from `tools/listen.py --json`) or `--downbeat` for the bars to fall where the chart's do. Without either, bars count from the first enemy. Pop-ins are read on the beat they were written (the ZIP's appearance plus chartkit's lead, `pop_lead_beats`, which asks chartkit for it: one beat up to 126 BPM, two above), on a drifting grid too. A cue exactly on a bar line belongs to that bar (a ZIP's rounded row times once put about half of them in the bar before at 117, 150 and 174 BPM). Bar 1 starts on the level's first downbeat; with a non-zero downbeat the beats before it are a pickup, printed as bar 0, and `pattern_advisor.py` numbers bars the same way (it once printed them one higher). The figures are found from rules in the code (`FAMILIES` lists them); they are proxies for what a charter meant and will miss or mislabel a few.

### tools/pattern_advisor.py: what to do where

```sh
python3 tools/pattern_advisor.py local-scenes/song.features.json                       # sections, with the music and the model hints
python3 tools/pattern_advisor.py local-scenes/song.features.json --track KEY           # and what the level's chart does in each
python3 tools/pattern_advisor.py local-scenes/song.features.json --track KEY --similar # and the nearest built-in passages
```

For each section it prints what the music does (level, drums, kick on the beats, backbeat, singing or instrumental, fills, a riser or roll into the next section, a jump at its start or after it), which earlier section it returns, the model's hints (how much likelier than an average bar of the song a built-in charter is to put a strike, a run of strikes, a dodge, a squat, a rest, a wall, a height change or a side switch there), and with `--track` what the chart does there now. With `--similar` it lists the built-in passages whose music is most like the section's, what each was given to (block kind and leading figure) and the passage itself in phrase notation, to adapt. `--bars` adds the bar-by-bar model table. The model coefficients are in `tools/official_study/pattern_model.json` (statistics only). The hints are weak except for rests; the retrieved passages are a source of shapes and rhythms at the right density, not a verdict on the verb. Built-in pop-ins in that notation are written on their appearance beat, the built-in way; written into a chart of ours, chartkit shows them a beat early.

`--similar` reads the decoded built-in charts and their features from a study folder (`--study`, default `~/.gunkata/tmp/study`), which holds game data and is never put in the repository. Its output contains passages of built-in charts: use it, do not commit it.

### tools/song_features.py: the features file

```sh
~/.gunkata/study-venv/bin/python tools/song_features.py "song.mp3" --stems local-scenes/separated/htdemucs/song \
    --track KEY -o local-scenes/song.features.json          # or --bpm 128 --offset 0.023 --downbeat 0 [--drift 40:-0.003,...]
```

It needs the demucs stems of step 2 and its own Python: 3.12 with librosa, essentia and basic-pitch (the commands are in the script's help). It takes about 25 seconds a song. The output derives from the recording: keep it in `local-scenes/`. Its fields: per bar the loudness of the mix and of each stem and the change from the bar before, onset counts and sixteen-step patterns for kick, snare, hats, crash, bass, other and vocals, syncopation, the share of the bar that is sung, chord changes, lead, bass and vocal notes, flags (level jumps, drop-outs, quiet, kick out and back, drums stop, fill, a stem entering or leaving, half or double time); events (silences, dead stops, cuts, crashes, impacts, risers, falling sweeps, snare rolls, each with the bar line it ends at); and structure (segments with labels, novelty, the earlier bar each bar repeats). The same program measured the built-in songs, so a new song is read the way they were. Reliability, from how the method works: loudness, stem levels and the kick are good; snare, hats, risers, rolls and chords moderate to weak; lead notes weak.

### Hearing a song at note level

The band-split hearing of `tools/listen.py` and `tools/song_features.py` puts every chart "on the drums" at quarter resolution and cannot tell a kick from a tom or say which riff a cue sits on. Three tools add the note-level picture:

```sh
python3 -m demucs -n htdemucs_6s -o local-scenes/separated "song.mp3"          # six stems: drums, bass, guitar, piano, other, vocals
~/.gunkata/hear-venv/bin/python tools/song_notes.py "song.mp3" --stems local-scenes/separated/htdemucs_6s/song -o local-scenes/song.notes.json
python3 tools/score_sheet.py local-scenes/song.notes.json --track KEY [--bars 40 56]      # the song bar by bar, the chart beside it
python3 tools/feel_check.py --track KEY --accents local-scenes/song.accents.json --notes local-scenes/song.notes.json
```

- **`tools/song_notes.py`** (its own venv; the install lines are in its help, about two minutes a song on a laptop, five with the vocal recogniser) writes drum hits by class with velocity (kick, snare, hi-hat, tom, cymbal: ADTOF, a drum-transcription network, on the drum stem), notes per instrument (basic-pitch on each stem: onset, offset, pitch, amplitude), onsets per stem, sung syllables with times (faster-whisper; the words themselves are not kept), beats and downbeats (beat_this) and loudness every 0.1 s. Each layer falls back to a plain detector when its tool is missing, and says so. The output derives from the recording: keep it in `local-scenes/`.
- **`tools/score_sheet.py`** prints the sheet to chart against: per bar its level, a tension figure 0-9 (loudness, drum hits and notes, ranked in the song), a section letter that changes where the music does, the drum line (`K...S...K.K.S...`), the bass and the busiest other instrument as onsets with a motif letter (the same letter when a riff comes back), sung syllables, and with `--track` or `--chart` the chart's cues on the same sixteen steps. Read it like the listen map: the drum line says where the body's moves go, the letters say where a cell should change and where it should come back.
- **`tools/feel_check.py`** prints the numbers of [What the tens do](#what-the-tens-do-the-body-locked-to-the-music) beside the built-in spread and the tens' range (`tools/official_study/tens_reference.json`, aggregates only, remade with `--write-reference STUDY --reference-notes DIR`), with `<` or `>` where a number is outside every ten.
- **`tools/build_pilot.py`** builds a level with a pilot chart (`gunkata/levels/KEY_pilot_chart.py`, `pilot_chart(duration)`) in place of its own, under the title "<Title> (pilot)", so a rechart can be played straight after the registered level without touching it.

What each layer was found to be good for, on the 43 built-in songs [measured where marked]:

| Layer | Tool | Good for | Reliability |
| --- | --- | --- | --- |
| drum hits by class | ADTOF on the htdemucs_6s drum stem | which drum a move is on; the drum pattern a punch run can trace (*Majesty*); kick against tom in fills | good for kick and hi-hat (a median 88% of its kicks match the band-split kicks within 30 ms once their latency is removed); it calls fewer snares than the band split; toms weakest. Its hits sit within a few ms of the grid's sixteenths |
| notes per stem | basic-pitch | riffs as rhythm and intervals (motif letters); the bass figure under a drumless passage | onsets good, pitches noisy on distorted synths; motif letters are a prompt, not a transcription |
| six stems | htdemucs_6s | guitar and piano apart from the synths | piano and guitar stems leak on electronic songs |
| syllables | faster-whisper (small) | whether cues sit on sung syllables | good on clearly sung songs (30 of 52); its voice filter rejects chanted or effected vocals, and the unfiltered fallback invents words: treat those as syllable hints at most |
| beats and downbeats | beat_this | checking a level's grid | beats agree with the study grid (median 10 ms, 98% within 70 ms); downbeats disagree with the grid's bar line in eight songs (*Shred* by one beat), and it tracks half or double tempo in six: check a level's bar line with it |
| structure labels | all-in-one (allin1) | verse, chorus, break, drop | needs its own venv (natten built from source); 5 to 18 minutes a song on a CPU; boundaries land on bar lines 83% of the time, labels less stable; used in the study, not in the repository tools |

### tools/official_study/pattern_study.py

Remakes every number in this guide from a study folder, and with `--write-reference` the two aggregate files the tools read (`pattern_reference.json`, `pattern_model.json`). It needs the study venv (numpy, scikit-learn) and the study folder, which is built from the player's own game as its `tools/README.md` says.

## What this study could not determine

- Whether the tens are tens because of what was measured. Five charts, one player's memory, and many numbers tried; the twelve rated charts and the 31 unrated are not a controlled comparison, and the unrated surely hold tens he forgot. Only a headset A/B (the pilot) tests a principle.
- How big a move is. A shallow duck, a squat, a lean past an outer pillar and a strike count as one "body move" each; reach, speed and effort are not in a chart.

- Whether any of it is why a level feels good. The block structure is what separates the built-in charts from ours on paper; only a playtest of a rechart says whether it fixes the feel.
- What does make a built-in charter choose a punch sequence for a passage. The music features measured here (stems, onsets, notes, chords, structure, events) do not predict it beyond the weak cues above. It may be the scene's story, the set dressing or the charter's plan for the level, none of which was measured.
- Lyrics and the meaning of a vocal line; how a passage reads visually (enemy models, scenery); the moment a built-in guard that stops short is actually struck (modelled as the player reaching it).
- Whether pitch is traced in ways other than column and height (range, enemy type).
- An independent second analysis of the same data (another model, kept in the study folder) agrees on the main points: loudness and drums decide density and rests, the verb is not predicted by the music, strike chains sit away from the vocals, melody is not traced. It did not measure block structure.
