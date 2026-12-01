# Figures, identity and variety: how the built-in charts are put together

This guide is the layer above [charting.md](charting.md). That guide says how dense a bar should be and where the air goes. This one says what a passage is made of, why the built-in levels each feel like themselves, and why ours, measured the same way, came out alike. It ends with a method for choosing a different identity for each level and two tools that measure a chart and advise on a song.

Everything here was measured on the 43 playable built-in Hard charts of Pistol Whip 1.6.0.2 (Easy and Normal checked too), each laid on a stem-separated analysis of its own recording, and on the nine levels of this project as their code stood on 1 December 2026. Statements are marked **[measured]** with the number of cases, or **[interpretation]**. "k of n songs" counts songs where a finding holds on its own. None of it says how a chart feels in a headset; that still needs a playtest.

## The short version

- **A built-in passage is given to one verb.** [measured] Cut each chart into four-bar blocks: in the median built-in chart 60% of blocks are 85% or more one verb (shoot, strike or dodge), and blocks that mix all three are 0% (90th percentile 5%). In our nine levels one-verb blocks are 0 to 11% and all-three blocks 8 to 41%. This is the main reason ours feel alike: every passage of every level is the same mixture.
- **Punch sequences and dodge sequences are blocks, not sprinkles.** [measured] In the seven melee charts 50 to 80% of strikes come in runs of four or more (*Shred* has a run of 18, *Majesty* two of 11), and strikes cluster (a bar with a strike is followed by another 2 to 3 times as often as chance). Ours have 0 to 54% of strikes in runs of four (median 5%) and 18 to 50% lone strikes, one per bar, each handed to a shot.
- **Each built-in level has an identity on one to three axes**, and the axes differ from level to level: Near range, gates, walls, Toughs, pop-ins, rests, heavies, strikes. Ours all have the same identity: 17 to 25 strikes a minute, strike share about 29%, four to six sequences, no Near and no Far enemies, few Toughs. Pairwise, our levels are more alike than 90% of pairs of built-in levels.
- **The music decides density, rests and the rhythm inside a passage. It does not decide the verb.** [measured] From the music of a bar, models fitted on the built-in charts predict a rest well (within-song AUC 0.66, 30 of 43 songs) and a strike, dodge or mixed bar hardly at all (AUC 0.50 to 0.62). Retrieving the most similar music in other built-in songs predicts what a four-bar block is given to no better than guessing "shooting" (55% against 60%). Which verb a passage gets is the charter's decision, made for the level's identity.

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

A guard for each hand on one cue (`s-&s+`) occurs 32 times in 9 charts; three at once (`s0&s--&s++`) in *Say Más*. A shot follows the last strike of a run on the same side 19 times and on the other side 21: [measured] there is no rule that the shots continue the strikes' direction.

### Dodge passages

[measured] Slaloms are short (three to five leans, 4.5 beats median) and come in blocks: a bar with a dodge is followed by another twice as often as chance (median lift 2.2, 42 charts). A quarter of dodges carry an enemy on the same cue (478 in 37 charts), and lean-shots put that enemy, often at Near range, on the side the lean takes the body to: `nN-2v:stE&|R . nN+2v:stE&|L` (*Nobody Wants You*; `v` there stands on lower ground, which our worlds do not have, so write it on the floor). Squats come in runs (`- - -` on the half beat in *Pretty Waste*, with pillars either side: `c0:stE&-&|EL -&|L - - -&|ER -&|R`).

### Shooting figures

- **Walls** sit on beat 1 or 5 of the phrase (charting.md) and are mostly lines across the lane: `n-1:bsE&n0:bsE&n+1:bsE`, four wide, or a stack in one column on each side (`nF-3^^&nF-3^&nF-3` and the mirror, *Good News*).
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
6. **Plan an intensity arc** with at least three tiers (for example: single shots and air, then the palette's main figure, then the climax figure) and put the top tier late. Introduce the climax figure early in a simpler form (two guards where the climax has eight, one pillar where it has a slalom) and develop it, so the end is a payoff rather than a surprise.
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

At fast tempo the guard spacing rules leave little room: at 174 BPM the only workable grid was a hand every two beats with the same hand at least 3.5 beats apart. Runs then differ by width (`s0`, `s-`, `s--`), hand pattern and length rather than by rhythm. The rules are in [charting.md, "Guards"](charting.md#guards).

### Identity in the tests

A shared house rule such as "strikes are more than 12% of enemies" made every level the same; it became a rule per level. Each level's test (`tests/test_level_KEY.py`) states its own identity as numbers a rechart cannot drift from: the strike range a minute, the bars where the punch blocks are and that strikes stay inside them, the length of its runs, the footwork floor (leans and squats a minute), the share of Near, Far or raised enemies the identity promises, and the timing of its set pieces against the chart. `tests/test_level_halo.py`, `test_it_is_high_and_far_and_punches_only_in_its_blocks`, is the worked example.

### Numbers are a prompt to look

Two levels can measure alike (one-verb blocks of 78 and 87%) while being built on different moves: the block measure counts ducks and leans as the same verb, and a marksman's lean-shots and a trench run's ducks both read as "dodge". Use `--compare` and the identity table to find what to look at, then read the bars. A close pair is a reason to read both charts side by side, not a verdict.

### Second opinions

A reader who had not seen a chart, given only the chart and this guide, found things its author did not. What the second opinions added, worth checking on any chart:

- An intensity arc with at least three tiers, the top one late (step 6 above). Several recharts were one level of intensity from the first drop to the end.
- The climax figure introduced early in a simpler form and developed.
- Recovery after long strike runs: two or three beats of air, then something easy (single shots near the centre), not a wide wall.
- Hand patterns that vary between runs (left-right, left-left-right, both hands on one cue), not the same alternation every time.
- Aim travel is a felt axis: a passage that keeps the aim in one small area and one that sweeps across the body feel as different as a shooting passage and a dodge passage.

## The method

1. **Map the song** (CLAUDE.md step 2), and if you can, make its features file (`tools/song_features.py`, below).
2. **Choose the identity** (above). Check it against the other levels.
3. **Cut the song into passages.** `python3 tools/pattern_advisor.py FEATURES.json` prints sections: structure segments split where the level jumps or the drums stop or return, four to sixteen bars each, with what the music does and which earlier section each one returns.
4. **Give each passage one verb, or a deliberate two-verb weave**, from the palette: a shooting figure, a punch sequence, a dodge sequence, or air. Change the verb or the figure from one passage to the next. Mix all three verbs inside four bars only for a climax, once or twice a song (the built-in 90th percentile is 5% of blocks).
5. **Place inside the passage with the music**: density from loudness (charting.md), the cues on the drum that carries that section, rests where the drums go, the empty bar before a big jump. Use the weak cues as tie-breakers: a punch sequence where the band plays without the singer and the kick is on the beat, a dodge sequence under a vocal line, gates in a build, call and response over a busy backbeat.
6. **When a section returns, keep its verb and change the figure**: mirror it, add a row or a Tough, swap the rhythm (63% of the built-in returns keep the verbs; 8% copy the bar).
7. **Let passages run.** A shooting passage can be twenty or forty shots (built-in median longest run 38). A punch sequence is four to eighteen strikes. A dodge passage is a bar to seven.
8. **Measure**: the build report prints a `texture:` line (`Chart.texture`) with the share of four-bar blocks given to one verb and the share that mix all three, and a `?` line when the first is under 30% or the second over 15%. `python3 tools/chart_patterns.py --track KEY --reference` should show one-verb blocks of 40% or more, all-three blocks under 10% (the climax), and the identity axes you chose outside the built-in median. `python3 tools/chart_patterns.py --compare --track KEY` plus every key already in `gunkata/levels/` (and `derezzed genesis emperor`) shows whether the new level is its own.
9. **Check the body.** Strikes, leans and squats a minute together must not be lower than before a rechart, or than the level's identity promises ([Keep the body working](#keep-the-body-working)).

The safety rules still hold: every margin in charting.md's "Timing margins", its figures that hide their own enemies and its guard spacing, and every entry of "Things that cost a playtest to learn". A punch sequence of centred guards a beat apart (*Shred*) breaks our rule that guards two beats apart or less take turns by hand, which came from guards hiding the shooter behind them; with no shooter in the passage that reason is gone, but it is untested in our headset. A gate (`|G`) is used 243 times by the built-in charts (*Lilith* 28 a minute), and one of our playtests found the 0.65 m between its colliders too narrow: test it in a headset before relying on it.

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

### tools/official_study/pattern_study.py

Remakes every number in this guide from a study folder, and with `--write-reference` the two aggregate files the tools read (`pattern_reference.json`, `pattern_model.json`). It needs the study venv (numpy, scikit-learn) and the study folder, which is built from the player's own game as its `tools/README.md` says.

## What this study could not determine

- Whether any of it is why a level feels good. The block structure is what separates the built-in charts from ours on paper; only a playtest of a rechart says whether it fixes the feel.
- What does make a built-in charter choose a punch sequence for a passage. The music features measured here (stems, onsets, notes, chords, structure, events) do not predict it beyond the weak cues above. It may be the scene's story, the set dressing or the charter's plan for the level, none of which was measured.
- Lyrics and the meaning of a vocal line; how a passage reads visually (enemy models, scenery); the moment a built-in guard that stops short is actually struck (modelled as the player reaching it).
- Whether pitch is traced in ways other than column and height (range, enemy type).
- An independent second analysis of the same data (another model, kept in the study folder) agrees on the main points: loudness and drums decide density and rests, the verb is not predicted by the music, strike chains sit away from the vocals, melody is not traced. It did not measure block structure.
