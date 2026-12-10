# From the music to the chart: what the built-in levels do

> **Reference, partly superseded.** The measurements stand as evidence; their conclusions for design, corrected by the rules audit, are in [lessons/music.md](lessons/music.md) and [lessons/rules.md](lessons/rules.md). The charting advice drawn from them belongs to the old chart-first workflow; [CLAUDE.md](../CLAUDE.md) has the workflow that replaces it.

This is a decision guide for charting a new song. It was measured by laying every built-in Hard chart of Pistol Whip 1.6.0.2 on its own recording and counting what the chart does when the music does something.

**Audio was decoded for all 43 playable scenes** (42 recordings; *Download the Future* and its remix share one). The music is streamed Wwise Vorbis. It was converted to ordinary Ogg Vorbis with `tools/official_study/wem2ogg.py`, which rebuilds the stripped codebooks from the table inside the game's own `libAkSoundEngine.so`. Every file decodes without a warning and is exactly as long as the chart's `songLength`. Strong kicks sit a median 11 ms after the chart's beat grid (per song −3 to +34 ms), so chart and audio are aligned.

Every statement below is marked **[measured]**, with the number of cases, or **[interpretation]**. "k of n songs" counts the songs in which the finding holds on its own, among songs with at least three cases. All of it is desktop analysis. None of it says how a chart feels in a headset.

## How the music was heard

`tools/listen.py` hears the full mix (no separated drums). Per bar it gives a level and a 16-step pattern of kick, snare and melody onsets. Kick and level are reliable. Snares under a loud melody are weaker, so every finding about fills and snares is less certain than the ones about level and kick.

| Term | Definition used here |
| --- | --- |
| level | bar loudness in dB below the song's loud level (95th percentile of short frames) |
| level jump | a bar 3.5 dB or more louder than the bar before; "big" is 6 dB or more |
| drop | a level jump that lands at −6 dB or louder; the pre-drop bar is the bar before it |
| drop-out | a bar 4 dB or more quieter than the bar before |
| quiet | a bar under −14 dB |
| kick out, kick back | three or more kick steps in one bar and at most one in the next, and the reverse |
| drums stop | three or more drum steps in one bar and none in the next |
| fill | three or more snare steps in the second half of a bar, more than in the first half |
| half time, double time | a loud bar with at most half, or at least 1.5 times, the song's usual number of drum steps |
| rest | a bar with no enemy cue (it may still hold obstacles) |
| strike | a shield guard whose run ends a metre in front of the player on its cue (250 of the 456 guards) |
| pop-in, runner | an enemy on a `BeatSpawn_` sequence, whose cue is the moment it appears; any other enemy, whose cue is its arrival |
| wall | three or more enemies on one cue |

Bars and phrases are counted from the start of each Koreographer tempo section stored with the chart. That count is musically right: half of all level jumps fall on bar 1 of 4 and 35% on bar 1 of 8 (n=196).

Baseline, for comparison: of the 4,680 bars between a chart's first and last event, 21% are rests, 12% hold a wall, 12% a heavy, 20% a dodge, 5% a strike, 25% a pop-in.

## The decisions, most important first

### 1. Density follows loudness; body moves do not

**[measured, 4,935 full bars]** Enemies per bar rise steadily with the bar's level:

| Bar level | Bars | Enemies per bar | Share of the song's mean | Rest bars |
| --- | --- | --- | --- | --- |
| under −18 dB | 132 | 0.3 | 0.14 | 88% |
| −18 to −14 | 110 | 0.7 | 0.31 | 63% |
| −14 to −10 | 252 | 1.0 | 0.48 | 49% |
| −10 to −7 | 442 | 1.5 | 0.70 | 34% |
| −7 to −4 | 979 | 1.9 | 0.86 | 26% |
| −4 to −2 | 2,133 | 2.4 | 1.07 | 18% |
| above −2 | 887 | 2.7 | 1.20 | 18% |

Per song, the rank correlation between level and four-bar density has a median of 0.46 and is 0.2 or more in 34 of 43 songs. The exceptions include *Sword of Truth*, *The Heat Seeker*, *Good News* and *Shred*.

**[measured]** Bars with no kick at all average 0.47 of the song's density and 54% of them are rests (n=716). Once there is any kick, the number of kicks hardly matters: 1 to 2 kicks gives 0.88, 10 or more gives 1.05.

**[measured]** Dodges and strikes per bar stay between 0.4 and 0.55 at every level above −18 dB (median per-song correlation with level 0.09). **[interpretation]** Choose how much shooting from how loud the bar is. Choose where the footwork goes by section and by phrase, not by loudness.

### 2. Thin the bar before a big jump in level

Before a jump of 6 dB or more, use at most one action or a dodge with no enemy; an empty bar is one choice ([audit](lessons/rules.md)).

**[measured]** The bar before a level jump has no enemy 52% of the time (n=196; baseline 21%), and nothing at all in it 40% of the time. Before a big jump it is 66% (n=59). This holds in 30 of 31 songs. It is the strongest single response in the data.

**[measured]** The thinning starts three bars early. Density relative to the song's mean, from four bars before a drop to two after: 1.03, 0.74, 0.62, 0.40, then **1.19** on the drop, 0.92, 1.03 (n=133).

**[measured]** Otherwise (48%): thin shooting carries on, or the bar holds only obstacles (19% of pre-drop bars hold a dodge, the same as any bar).

**[measured, melee levels]** No pre-drop bar holds a strike (0 of 28), against 17% of bars in those levels.

### 3. On the jump, a downbeat entry, wall or heavy is optional

The downbeat claim (R064) is not supported by the audit; it is a preference ([audit](lessons/rules.md)).

**[measured, n=196]** In the bar of a level jump, the first enemy cue is exactly on the downbeat 53% of the time, on beat 2 or 3 in 20%, up to a beat early in 7%, later in the bar in 5%, and 16% of those bars have no enemy at all.

**[measured, n=133 drops]** The drop bar holds a wall 21% of the time (baseline 12%) and a heavy 17% (12%). On the downbeat itself: nothing 41%, a single enemy 19%, a heavy 13%, a wall 10%, a pair 8%, an obstacle 5%, a strike 5%. The loudest bar of each song holds a heavy 24% of the time (n=41).

**Counter-example.** The lift comes from about half the songs: the drop bar holds a wall more often than usual in only 13 of 25 songs, a heavy in 10 of 25. **[interpretation]** A set piece on the drop is a style choice. A thin bar before a big jump is useful; a downbeat entry is a preference, not supported by the audit (R089; [audit](lessons/rules.md)).

**[measured]** Range changes on a jump bar 58% of the time (baseline 41%).

### 4. When the music falls away, rest half the time and thin out the rest

**[measured]**

| Music | Bars | Rest in that bar | Density that bar, next bar | Holds in |
| --- | --- | --- | --- | --- |
| drop-out (4 dB+ quieter) | 115 | 49% | 0.41, 0.59 | 18 of 19 songs |
| drums stop dead | 48 | 50% | 0.46, 0.53 | — |
| kick drops out | 182 | 37% | 0.63, 0.82 | 23 of 28 songs |
| baseline | 4,680 | 21% | 1.0 | |

After a drop-out, density is still 0.74 four bars later. After the drums stop, the next bar is a rest half the time as well.

**[measured]** No duck appears in a bar where the drums stop (0 of 48; baseline 7%).

**[measured]** In quiet bars inside the chart (n=106, 21 songs) there is no strike at all (0; baseline 5%), walls are rare (3%), and pop-ins are more common (34%; baseline 25%). **[interpretation]** A quiet passage is charted with sparse enemies that appear in place, as in bars 37 to 44 of the worked example.

### 5. The return of the kick is an ordinary re-entry

**[measured, n=184]** The bar before the kick returns is a rest 44% of the time. The bar of the return holds a wall 14% (baseline 12%) and a heavy 12% (12%). Only 10 of 31 songs put walls there more often than elsewhere. The current guide's "put the wall or the heavy on its return" is not what the built-in charts do.

### 6. Most rests are phrasing, not an answer to the music

**[measured, 613 gaps of six beats or more between enemy cues]** In 83% the music neither got 3 dB quieter nor lost half its kicks. Only 11% are quieter and 12% have no kick. Six, seven or eight beats long: 61%. Counted by bars, 73% of rests are exactly one bar. 38% hold a dodge and 23% hold three or more.

**[measured]** Rests sit on bar 2 or bar 4 of a four-bar phrase (27% and 30% of rest bars; 21% and 22% on bars 1 and 3) and most often on bar 8 of 8 (17%; chance 12.5%). Activity restarts on bar 1 (36%) or bar 3 (27%).

**[measured]** The last cue before a rest is a wall 23% of the time and a heavy 19% (walls and heavies are 8% and 9% of all cues). The first cue after it is a single enemy 47%, a wall 20%, a heavy 17%, and a pop-in 31%. It is on a downbeat 30% of the time. The kick is already running at 74% of re-entries and the level rises at only 15%.

**[interpretation]** Write a one-bar breath at the end of most two-bar or four-bar units even when the music carries on. End the unit on something heavy and restart on bar 1. Longest stretch with no rest bar: median 40 s per chart, 65 s at the 90th percentile.

### 7. Walls and heavies on beat 1 or 5 of an eight-beat phrase

This claim (R071) is not supported by the audit; it is a preference ([audit](lessons/rules.md)).

**[measured]** Walls: 28% on beat 1 and 17% on beat 5 (n=599; chance 12.5% each); 23 of 28 songs. Heavies: 23% and 19% (n=695); 28 of 35 songs. Pairs: 20% and 19% (n=589). Single enemies are spread almost evenly (16% and 16%). In a 16-beat phrase walls favour beats 1 and 9 equally (14% each).

**[measured]** Ducks have no reliable place in the phrase. Pooled, 35% sit in bar 1 of 4, but that holds in only 13 of 25 songs. Pillars lean slightly to bar 4 (29%). The current guide's "a body move usually closes the phrase" is not supported.

### 8. Everything lands on the grid; drums under a cue are close to chance

**[measured]** Whole-beat share: runners 87%, pop-ins 85%, pillars 83%, strikes 81%, ducks 74%. Half-beat: 9 to 15%.

**[measured]** A drum onset is under 83% of runner cues (n=6,830) and 80% of pop-in cues (n=2,986), against 78% of all whole beats in the same bars and 56% of half beats. So enemies are on beats, and beats mostly have drums. Charters are not picking out individual drum hits within a groove.

**[measured]** Strikes: a drum is under 78% (n=250), nothing under 17%. In melee levels 61% of strikes have a snare under them (46% of whole beats do). Song by song the snare preference is clear in *The Way Home* (97% against 50%), *Say Más* (69% against 41%), *Majesty* (50% against 39%) and *Halloween Party* (67% against 55%), absent in *Shred* (88% against 92%), and *Work* has strikes with no drums at all. Strikes fall a little late in the bar: 20% on beat 4 and 8% on the half beat after it (runners 15% and 3%).

### 9. A pop-in appears on the beat, like any other enemy

**[measured]** This tests the idea that a pop-in is cued a beat before the accent it is shot on. It is not. A drum is under 80% of pop-in cues and under 72% of the moments one beat later (n=2,986). The later moment is the likelier drum hit in only 6 of 33 songs. Around level jumps, a pop-in sits on the downbeat in 39 of 196 cases and one beat before it in 10. Pop-ins and runners have the same position in the bar in half the songs each way (pooled: downbeat 41% against 30%).

**[measured]** The first shot fired at the player is not on the grid (pop-ins 13% on a beat, runners 25%).

**[interpretation]** In the built-in charts the appearance is the musical event and the player shoots after it. `chartkit` currently moves a pop-in a beat early so that the shot lands on the beat. That is a deliberate departure from the built-in practice, not a copy of it.

### 10. Dodges stand apart from enemies and almost never touch strikes

**[measured, 1,962 dodge cues]** 77% carry no enemy cue on the same moment. 37% have no enemy within a second either side. 33% have an enemy cue within the second after and 34% within the second before, so there is no preferred order between dodging and shooting.

**[measured, 423 strikes]** A dodge falls within a second before 8% of strikes, within a second after 9%, and on the strike 2%. A shot cue is on the same moment as 4% of strikes and within 0.3 s of 13%. Within two beats, a strike is followed by another strike 136 times, by a shot cue 53 times and by a dodge 13 times; it is preceded by a shot cue 41 times and by a dodge 10 times. **[interpretation]** Strikes come in runs with shots either side. "Dodge, then strike" and "strike, then dodge" are equally rare (10 and 13), so the built-in charts show no order rule; they mostly keep the two apart.

**[measured]** Strike runs: 43 singles, 34 pairs, 12 triples, 10 of five or more. Gaps inside runs: one beat 23%, half a beat 13%, two beats 12%. 8% of gaps are under 0.3 s and 19% under 0.4 s.

**[measured, Left and Right pillars only, n=295 in 32 songs]** Leans to opposite sides are one beat apart 45% of the time and two beats apart 42%. They are never half a beat apart and never closer than 0.46 s. Same-side pillars repeat at half a beat or a beat (82%).

### 11. Fills, half time and double time get no special treatment

**[measured]** Fill bars (n=617): strike 5.0% (baseline 5.3%), dodge 25% (20%, but in only 11 of 30 songs), density 1.11. In melee levels a fill bar holds a strike 17.5% of the time against 17.2% for any bar (n=126). Half-time bars (n=354): density 0.86, heavy 15% (12%); in melee levels strike 26% against 17% (n=46). Double-time bars (n=256): density 1.18, otherwise like any loud bar.

**[interpretation]** Either the built-in charts do not answer fills, or the full-mix snare detector misses what the charters heard. Charting strikes onto a fill is a reasonable idea of ours. It is not a habit of theirs.

### 12. Peaks arrive at once and sit mid-song

**[measured, 43 songs]** Around each chart's densest four bars, density in the twelve bars before is 0.8 to 1.1 of the mean, then 1.5 to 2.9 in the peak, then 0.8 to 1.4 after it. There is no ramp in or out. The peak sits at a median 50% of the way through (quartiles 33% and 77%) and at the 61st percentile of loudness: it is usually not the loudest passage.

### 13. Passages are short

**[measured]** A run of bars with dodges (one-bar gaps allowed) lasts a median 3 bars, 7 at the upper quartile, 9 at the 90th percentile (n=254). A run of bars with strikes: median 2, upper quartile 4, 90th percentile 6 (n=122). Stretches without any dodge: median 3 bars, 23 at the 90th percentile. At 120 BPM seven bars is 14 s, so the current guide's "one idea per twelve to eighteen seconds" is the long end. Passages start within a bar of a level or kick change 30% of the time against a base rate of 25%: they mostly follow the phrase count, not the events.

## Openings and endings

**[measured, 43 songs]**

- First enemy at a median 5.3 s, which is 3.0 bars (10th to 90th percentile: 0.9 to 4.0 bars). It is a single enemy in 35 songs and a pop-in in 17. It comes before the kick enters in 18 songs, in that bar in 9, after it in 16.
- Five enemies in the first 16 beats (3 to 11). The first eight charted bars run at 0.67 of the song's density.
- First dodge at a median 28 s, 24 s after the first enemy (10th percentile 4 s). First strike, in the 16 songs that have one, at a median 27 s, 10% of the way in; never before 6 s.
- Last enemy a median 7.6 s before the audio ends, which is 3.8 bars (4.5 to 13.6 s; shortest 1.6 s).
- The last cue is a heavy in 15 songs, a guard in 9, a single Normal in 7, a wall in 6.
- No fade: the last eight charted bars run at 1.06 of the song's density and hold no dodge in more than half the songs. The last enemy is within a bar of the last loud bar in 22 songs, before it in 12, after it in 9.

## Easy, Normal and Hard on the same music

**[measured, 43 songs, 7,694 Hard cues]** Normal keeps 82% of Hard's cue moments and Easy keeps 69%. What goes first:

| | Kept in Normal | Kept in Easy |
| --- | --- | --- |
| cue half a beat or less after the previous one | 74% | 58% |
| cue off the beat | 72% | 59% |
| cue in a bar of seven or more enemies | 74% | 60% |
| cue on a whole beat | 83% | 71% |
| cue on a downbeat | 90% | 79% |
| wall cue | 84% | 80% |
| heavy cue | 87% | 78% |
| guard cue | 86% | 82% |
| pillar cue | 77% | 65% |
| duck cue | 87% | 68% |

Kept cues are softened: a Hard heavy is still a heavy in 45% of Normal cues and 22% of Easy cues; a Tough stays Tough in 60% and 28%; a multi-enemy cue keeps its head count in 73% and 53%. Median counts relative to Hard, Normal then Easy: enemies 0.89, 0.71; heavies 0.45, 0.20; Toughs 0.73, 0.30; walls 0.86, 0.47; column ±2 and wider 0.89, 0.60; Far 0.97, 0.63; pillars 0.95, 0.81; guards 1.0, 1.0; rest bars 1.04, 1.23. Easy drops off-beat cues faster than on-beat ones in 18 of 27 songs.

**[interpretation]** To derive an easier chart: keep downbeats, walls' positions, heavies' positions and every guard; remove the half-beat fills and the busiest bars' extras; turn heavies and Toughs into Normals; thin walls; pull wide and far enemies in.

## Target numbers by tempo

**[measured, medians per band, Hard]**

| | under 100 | 100–119 | 120–134 | 135–155 | over 155 |
| --- | --- | --- | --- | --- | --- |
| Songs | 5 | 11 | 15 | 8 | 4 |
| Enemies per minute | 57 | 64 | 63 | 63 | 88 |
| Enemies per charted bar | 2.8 | 2.5 | 2.2 | 1.8 | 2.0 |
| Busiest bar | 9 | 8 | 8 | 7.5 | 7 |
| Rest bars | 18% | 12% | 27% | 22% | 19% |
| Cue gaps of half a beat or less | 34% | 11% | 5% | 2% | 0% |
| Cue gaps of one beat | 17% | 34% | 27% | 28% | 36% |
| Cue gaps of two beats | 11% | 21% | 22% | 26% | 29% |
| Fastest streams (5th percentile gap) | 0.19 s | 0.29 s | 0.45 s | 0.40 s | 0.33 s |
| Dodge cues per minute | 18 | 11 | 11 | 16 | 7 |
| Opposite leans: one beat apart | 89% | 55% | 29% | 0% | 0% |
| Opposite leans: closest | 0.62 s | 0.50 s | 0.46 s | 0.80 s | 0.69 s |

Density is constant per minute, about 63, across every tempo up to 155 BPM, so enemies per bar fall as tempo rises. *Soulbound* is charted on a 100 BPM grid although the recording is at 200.

By style (**[measured]**; the split is ours: melee is 10% or more guards, dodge is 14 or more dodge cues a minute):

| | Melee (7) | Dodge (15) | Shooting (21) |
| --- | --- | --- | --- |
| Enemies per minute | 68 | 57 | 67 |
| Dodge cues per minute | 8 | 20 | 7 |
| Ducks per minute | 1.4 | 6.0 | 0.8 |
| Strikes per minute | 7.8 | 0 | 0 |
| Cue gaps of half a beat or less | 8% | 20% | 0% |
| Pop-in share of enemies | 49% | 16% | 17% |

Melee levels: *Good News*, *Halloween Party*, *Majesty*, *Say Más*, *Shred*, *Soulbound*, *The Way Home*. In them a bar holds a strike 17% of the time; jump bars 10% (n=40), drop-out bars 4% (n=28), pre-drop bars 0% (n=28), quiet bars 0% (n=17), top-decile loud bars 18% with more strikes per bar (0.45 against 0.32). **[interpretation]** Strikes belong to the body of a loud section, not to its edges.

## Things the built-in charts do not do

**[measured]**

- A strike in a quiet bar: 0 of 107.
- A strike in the bar before a drop: 0 of 28 in the melee levels.
- A duck in a bar where the drums stop: 0 of 48.
- Opposite leans half a beat apart, or closer than 0.46 s: 0 of 295. No one-beat alternation at 135 BPM or above (0 of 39).
- A strike before 6 s. An enemy cue in the last 1.6 s.
- A density ramp into the peak.
- More than about one cue in forty closer than 0.15 s to the last (2.5%); 4 or more enemies on a cue is 3.5% of cues, 6 or more is 1.1%.
- Rare but present, so not rules: a shot cue on a strike (4%), a dodge on a strike (2%), an enemy on a dodge (23%).

## Worked example: *Akuma* (110 BPM, Hard)

Produced with `measure.py --song Akuma`. Level is dB below the song's loud level. In the pattern, `K` is kick, `S` snare, `B` both, `m` melody only. Chart tokens: `n` Normal, `t` Tough, `H` heavy, `*` pop-in, `N`/`F` Near/Far, the number is the column, `^` a row up, `|C` centre pillar, `|G` gate, `|L` `|R` lean left or right, `_` duck; the prefix is the beat in the bar.

| Bars | Heard | Chart | Decision |
| --- | --- | --- | --- |
| 1–2 | −13 to −15 dB, stray snares | nothing | Quiet opening: wait. |
| 3–4 | still quiet | `0:n*+0`, then `0:t*-1 2:n*+1` | First enemy at 4.4 s, a single pop-in; three enemies before the music starts (§ Openings). |
| 5 | **jump +7 dB**, kick enters | nothing | A jump bar with no enemy (16% of them). |
| 6–14 | steady groove, −8 to −6 dB | two or three cues a bar on beats 1, 2, 3, alternating sides, Tough on beat 3 | Level around −7 dB gives about two enemies a bar (§1). The same two-bar unit, mirrored. |
| 15 | kick on every beat | `0:tN-1 1:tN+1 2:tN-1 3:tN+1` | The music builds, so the chart moves to Near Toughs on every beat. |
| 16 | kick every half beat | `0:HN-1 2:HN+1` | Two Near heavies. |
| 17 | kick roll on every sixteenth, −2 dB | two Far raised enemies on every half beat, 16 in the bar | The densest bar, on the roll. |
| 18–19 | **drums stop, −8 then −6 dB** | nothing | Drums stop: rest, and the next bar too (§4). |
| 20 | −16 dB, silence | `0:\|C 0.5:\|C 1:\|C 2:\|G 2.5:\|G 3:\|G` | Pre-drop bar with obstacles only (§2). |
| 21 | **drop, +14 dB** | `0:_` then eight pop-ins on beat 2 | A duck on the downbeat, the wall one beat later. |
| 22–35 | loud groove, −3 to −2 dB | four-bar units: `_` on bar 1, shots on beats 3 and 4, the eight-enemy wall again in bars 25 and 29; then a second unit with pillars and ducks, repeated mirrored | Walls on beat 1 or 2 of a phrase (§7); units repeat mirrored. |
| 36 | last loud bar | nothing | One-bar rest closing the section (§6). |
| 37–44 | **−12 dB drop-out**, quiet, no drums | pop-ins only, two to four a bar, in a two-bar unit played four times; a lone Near heavy on beat 3 of bar 44 | Quiet passage: sparse pop-ins, no strikes, no walls (§4). A heavy before the rest. |
| 45–51 | **jump +12 dB**, kick back | nothing on beats 1 and 2 of any bar; pillars with enemies on beats 3 and 4, a heavy every second bar, sweeps of seven raised pop-ins | A new idea for the new section; range and height change (§3). |
| 52 | fill | nothing | One-bar rest on bar 8 of the phrase (§6). No answer to the fill (§11). |
| 53–56 | drop-out to −11 dB | one or three enemies every other bar | Thinned to under half density (§4). |
| 57–65 | the build of bars 13–21 again | the same chart again, note for note | A returning section brings its chart back. |
| 66–84 | loud | diagonal sweeps of raised pop-ins on the half beats, then lean, lean, lean bars one beat apart alternating with shooting bars, ending on two heavies together | Opposite leans one beat apart at 110 BPM, 0.55 s (§10). Ends the section on a heavy pair. |
| 85–92 | quiet outro | bars 37–44 again, ending on the lone Near heavy | The last cue is a heavy, 4.4 s before the end; nothing in the last two bars (§ Openings and endings). |

## What this study could not measure

- Whether any of this is why the charts feel good. That needs a headset.
- Snares, fills, half time and double time with confidence: no source separation was run, so drums come from frequency bands of the full mix.
- Melody, vocals and lyrics as causes. Only the count of melody onsets was heard.
- The true moment of contact for the 206 guards that do not arrive on their cue. Their later contact is modelled and was left out of the strike statistics.
- Koreographer event tracks and the per-chart prop events, which were not decoded. Only tempo sections and their names were used.
- How scenery and set pieces line up with the music.

## Reproducing it

Nothing from the game is in the repository: no charts, no audio, and no decoder for either. The study was run once on one player's own installed copy. Its scripts read two folders that you would have to produce yourself from your own copy: `CHARTS`, the built-in charts decoded to JSON, and `ogg`, the game's music decoded to Ogg or WAV files named by sound id (the game stores it as Wwise audio; a decoder is deliberately not included here).

```sh
python3 tools/official_study/song_map.py CHARTS SoundbanksInfo.xml scene_wem.json
python3 tools/official_study/listen_official.py CHARTS ogg scene_wem.json heard
python3 tools/official_study/measure.py heard CHARTS --rules tools/official_study/rules.json
python3 tools/official_study/measure.py heard CHARTS --song Akuma
```

You do not need any of this to chart a level. The results are what matter, and they are in this document and in `rules.json`.

`tools/official_study/rules.json` holds every number above in machine-readable form: `rules` (when, then, probability, n, baseline), `tempo_bands`, `limits`, and the full `measurements`.
