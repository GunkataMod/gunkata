# Every rule, audited against the built-in levels

The project wrote down 299 rules for making a level: in CLAUDE.md, in the docs, in the code that stops a build, in the tools that print warnings, and in the notes of the project's study and of its last level design. This file checks every one of them against what the 43 built-in levels actually do, and says what each rule should have said.

Two kinds of id. **R001-R229** are the rules written in this repository's docs and code. **S001-S084** (70 of them, with gaps in the numbering) come from the project's study of the built-in levels, from the Ringfall design, and from the project's owner's verdicts after playing our levels in the headset.

Read this file when a rule in another doc looks like a law and you want to know whether the built-in levels keep it. Read the corrected wording, not the old one.

## How the audit was measured

- **The set.** The 43 built-in Hard charts, read from the player's own game data on the project's computer. Nothing of that data is in the repository; only pooled numbers are given here.
- **The reference levels.** Twelve of the 43 are the built-in levels the project holds up as the best-feeling. Their median is given beside each measure as "reference". They are not listed here.
- **The body.** A body model plays every level with one pistol in the right hand. It whips every enemy that its reach model can reach, leans past pillars, ducks under bars and shoots the rest. "Punch" in this file means a whip by that model. "Guard" means a shield guard. "Strike" in the repository's own rules means a guard (a written punch target). "Dodge" means an obstacle row.
- **The music.** Each built-in song has a music map made by the study: sixteenth-note steps, with a kick, snare or note counted when its strength is 0.3 or more, and an event "on" a hit when it falls within 0.06 s of it. Loudness is measured per bar in dB below the loudest bar.
- **The repository's own definitions.** Where a rule is enforced in code, the audit re-implemented that code's definition on the built-in events, so the number is what our own check would say about a built-in level.
- **Places and threat.** Rules about where enemies stand and when they fire cite the study's place gates (codes P1 to P9 and W1 to W7 below), which were calibrated on all 43 levels before this audit, and the study's look at the built-in levels through the desk camera and a headset recording. Those rows were not re-measured.
- **Chance.** Where a rule claims a relationship (rest before a drop, a cue on the downbeat, heavies alone), the same measure was taken from random moments or from any bar. A habit that is no more common than chance is not a rule.
- **Percentiles.** min / p10 / median / p90 / max are over levels: one value per level, then the spread of those 43 values. "Pooled" means counted over every event of a set of levels together. A "share" is a fraction: 0.25 is 25%.

## How far to trust it

- **Punches are the body model's.** They say what a level asks of one hand when every close enemy in reach is whipped. The project's owner found the model's reach too generous in a headset session. The built-in charts were written for two guns; where a rule is about one hand, the evidence used is the reference levels as they play single-pistol, not two-gun habit.
- **The music map misses hits.** A miss counts as "off the drums", so the drum shares here are lower bounds.
- **Two measures are weak.** Set-piece distance (R147) uses each prop's box in a static frame with the player moving 3 m a second. The ending (R190) is measured to the end of the audio, which the built-in levels play out.
- **Holding is not the same as being good.** A rule that HOLDS is what the built-in levels do. It does not prove that the rule makes a level fun: the reference levels differ from the other built-in levels on only a few measures. [what_data_cannot_decide.md](what_data_cannot_decide.md) says where the numbers stop and the designer's judgement starts.
- **Counts.** 178 rules were measured on the data (here or in the study's earlier calibrations). 97 could not be measured from the data held. 24 are working rules about process, not properties of a level.

## The verdicts

| verdict | count | meaning |
|---|---|---|
| HOLDS | 60 | The built-in levels keep it, nearly without exception. Keep it as written. |
| RANGE | 55 | True as a description, but the built-in levels spread widely; use the range given, not one number. |
| TOO STRICT | 36 | The built-in levels routinely do what the rule forbids. Use the corrected wording. |
| TOO LOOSE | 1 | The real habit is tighter, or a different measure, than the rule says. |
| NOT SUPPORTED | 13 | The relationship the rule claims is no more common than chance. It may stay as a preference, never as a rule. |
| OWNER | 13 | A rule from play: the project's owner's verdicts in the headset. These are the project's rules for a good level. Each entry says what the built-in levels do where they differ. |
| CANNOT | 97 | Not measurable from the data held: a property of our builder, the mod kit or the engine, a matter of figures the data does not label, or something only a headset shows. |
| PROCESS | 24 | A working rule: what to run, send or ask. |

### Rules from play

Thirteen rules come from playing, not from measuring, and they stand as the project's rules for a good level: one pistol in the right hand for every shot and every punch; close enemies treated as punch targets; a punch the design depends on written as a shield guard; close runners that come at the player on a diagonal, keep coming, fire on the run and end in the path; a brute to be shot standing alone and a shot line of two hits at most; no heavy within 0.6 s of an obstacle; dead-ahead pop-ins once or twice a level; every motif the ear follows answered; strikes kept in runs and the body kept working on every rechart. Where the built-in levels do otherwise, the entry says so in one line, so you can tell a rule from play from a rule from measurement. They are not optional and not a style to switch off.

### Changed by the rework rounds

Later rework rounds (desk videos, spoken cue tracks and one headset run: [verdicts.md](verdicts.md), rules 25 to 37)
changed or added these. Where an entry below says otherwise, this list is right.

- **Diagonal close runners are for punch targets only** (S006, S044). Other runners go from cover to cover; "everyone
  runs in from the side" is sameness ([staging.md](staging.md)).
- **One punch target approaching at a time**, except a declared shoulder-to-shoulder guard figure (the FIRM gate R1a
  with `--one-swing` or a shared `run_tag`).
- **A punch target is a shield guard, or a four-hit who appears close**; a multi-hit enemy to be shot is in clear view
  about 0.9 s (two-hit) or 1.3 s (four-hit) before he is due.
- **Nobody due during a dodge** (0.7 s before to 1.0 s after a duck's or lean pillar's contact) except the punch right
  after it. This replaces the blanket "nobody in the centre before a duck" (R046), which stays dropped.
- **A pillar forces a real lean; no pillar pairs as a lean.** R226 ("use gates") describes four built-in levels more
  than the rest: gates are one family's habit ([what_holds.md](what_holds.md)).
- **Density follows loudness first**; drum busyness adds a little, held out; the rest is the designer's choice
  ([what_holds.md](what_holds.md)).
- **The first tempo section starts within the first beat** (new FIRM gate R6).

## How to read an entry

```
**R005** · TOO STRICT · the rule as it was written
- Measure: what was counted on each built-in level
- Built-in (min / p10 / median / p90 / max; reference median): the measure's spread over the 43 levels
- Breaks it most: the built-in levels furthest from the rule, one number each, only where it teaches something ("Highest" where the measure is a range, not a breach; "Closest to it" for a rule from play)
- Reading: what the numbers say
- Corrected: the wording to use now
- What it cost: what the old rule did to our levels (only where known)
- Enforced: where the repository (or a part of the project not yet in it) enforces the old rule
```

A set other than all 43 is named after the measure: "15 guard levels" are the levels that use shield guards at all; "12 levels ≥ 135 BPM" the fast ones. Line numbers are left out of the "Enforced" paths because they move; the function or constant is named instead.

### The code has not caught up yet

The corrected wording is what the project now holds. The code does not all say so yet: `gunkata/chartkit.py`, `gunkata/autochart.py` and some of the check tools still enforce the old numbers of several TOO STRICT rules, and a build can still stop on one of them. When it does, that is the old rule speaking, not evidence that a built-in level would pass it. The autochart in particular belongs to the old workflow (draft a chart first, fix it row by row, test by headset rounds), which is superseded because it produced subpar levels; its constants are listed here because they shaped the levels made with it.

## 1. Chart: timing and spacing

Gaps between obstacles, guards, shots and leans; what may come before and after a punch. 35 rules: TOO STRICT 13, HOLDS 11, RANGE 9, CANNOT 2.

**R002** · HOLDS · A guard on the beat of a duck bar: never ('shield guard under a duck bar')
- Measure: shield guards due within 0.02 s of a duck contact
- Built-in (min / p10 / median / p90 / max; reference median): guard on duck row: 0 / 0 / 0 / 0 / 2; reference 0
- Reading: None in 41 levels; three cases in all (Shred 2, My Mind 1).
- Enforced: `gunkata/chartkit.py` `Chart.report`

**R003** · RANGE · Two rows of obstacles at least 0.2 s apart
- Measure: obstacle rows (distinct contact times) under 0.2 s apart
- Built-in (min / p10 / median / p90 / max; reference median):
  - rows under 0.2: 0 / 0 / 0 / 3.2 / 42; reference 0
  - row gap min: 0.115 / 0.2 / 0.461 / 1.031 / 4.174; reference 0.461
- Reading: None in the median level, but Pretty Waste has 42 such pairs, and Death and Lilith (a reference level) 20 or more each; the shortest gap is 0.115 s.
- Corrected: Keep 0.2 s as the default; allow 0.11-0.2 s for a compound move written as one figure (a pillar then a bar), as Lilith does.
- Enforced: `gunkata/chartkit.py` `Chart.report`

**R004** · HOLDS · Two guard cues at least 0.28 s apart, unless on the same cue ('shield guards 0.20s apart')
- Measure: distinct shield-guard cue times under 0.28 s apart
- Built-in (min / p10 / median / p90 / max; reference median):
  - guard consecutive gap min (s) (15 guard levels): 0.154 / 0.195 / 0.375 / 0.505 / 1.875; reference 0.375
  - guard cues under 0.28: 0 / 0 / 0 / 0 / 8; reference 0
- Reading: The reference levels never do it (shortest 0.35 s); only Good News (8 times), Say Mas and Ever Burning Flame do.
- Enforced: `gunkata/chartkit.py` `Chart.report`

**R005** · TOO STRICT · Shooters on one beat: at most 3 (cues within 0.02 s); 'three is a wall'
- Measure: largest number of non-guard enemies due within 0.02 s; moments with more than 3
- Built-in (min / p10 / median / p90 / max; reference median):
  - max shooters one beat: 2 / 4 / 6 / 10.6 / 24; reference 4.5
  - beats over 3: 0 / 1 / 3 / 12.8 / 30; reference 2
  - beats over 3 a minute: 0 / 0.246 / 0.98 / 3.979 / 8.405; reference 0.705
- Breaks it most: Dark Skies (24 enemies due on one beat), The High Priestess (18), Death (14).
- Reading: The median level has 6 on its biggest beat (reference levels 4.5) and about one beat a minute holding more than 3 (reference levels 0.7).
- Corrected: At most 6 on one beat, as one shape (row, tower, fan) of one weight; more than 3 at most about once a minute (reference levels 0.7/min).
- What it cost: Rows and fans of 4-6 across the stage (built-in groups span both sides in 58% of cases, P4a) cannot be written; our groups became one-sided clusters of 2-3.
- Enforced: `gunkata/chartkit.py` `Chart._crowding`; `gunkata/autochart.py` `put_foe`

**R006** · TOO STRICT · Shooters in a burst: at most 5 inside 1.5 s
- Measure: most non-guard enemies due inside any 1.5 s window
- Built-in (min / p10 / median / p90 / max; reference median):
  - max shooters 1.5s: 5 / 5 / 8 / 12.6 / 24; reference 7
  - share of shots starting burst over 5: 0 / 0 / 0.096 / 0.279 / 0.451; reference 0.075
- Breaks it most: Sword of Truth (45% of shots start a 1.5 s window holding more than 5), Say Mas (42%), Not Dead Yet (41%).
- Reading: Median level peaks at 8 in 1.5 s (reference levels 7); 9.6% of shots start a window holding more than 5 (reference levels 7.5%).
- Corrected: At most 8 in 1.5 s (reference levels' 90th percentile about 10); over 5 only in a declared volley.
- What it cost: Caps the volleys and walls of a loud passage; with R005 it forced density to be smeared evenly.
- Enforced: `gunkata/chartkit.py` `Chart._crowding`; `gunkata/autochart.py` `put_foe`

**R007** · RANGE · A shot beside a strike: none from 0.28 s before a strike to 0.2 s after it ('a shot due in the quarter second before a strike')
- Measure: guards with a shot due from 0.28 s before to 0.2 s after them
- Built-in (min / p10 / median / p90 / max; reference median): share (15 guard levels): 0 / 0 / 0.056 / 0.133 / 0.196; reference 0.015
- Reading: Guard levels: median 5.6% of guards, at most 20% (Good News).
- Corrected: Keep as a warning (≤ ~12% of guards), not a build stop.
- Enforced: `gunkata/chartkit.py` `Chart._crowding`

**R008** · HOLDS · Shooters arriving before a strike: at most 2 between 1.0 s and 0.28 s before it
- Measure: guards with more than 2 shots due 0.28-1.0 s before them
- Built-in (min / p10 / median / p90 / max; reference median): share (15 guard levels): 0 / 0 / 0 / 0.094 / 0.133; reference 0
- Reading: Median 0; at most 13% of a level's guards (Kicking Up Dirt).
- Enforced: `gunkata/chartkit.py` `Chart._crowding`

**R009** · RANGE · A floor shooter in column +/-2 or wider, or a rider, beside a strike: none within 0.6 s either side (raised allowed)
- Measure: guards with a floor shooter beyond 3.6 m (or a rider) within 0.6 s
- Built-in (min / p10 / median / p90 / max; reference median): share (15 guard levels): 0 / 0 / 0.056 / 0.139 / 0.217; reference 0.026
- Reading: Median 5.6% of guards; at most 22% (Good News).
- Corrected: Warn above ~12% of guards; not a build stop.
- Enforced: `gunkata/chartkit.py` `Chart._crowding`; `gunkata/autochart.py` `put_foe`

**R010** · HOLDS · A shot beside a guard for each hand (s-&s+): none within 0.7 s either side
- Measure: double-guard cues with a shot within 0.7 s
- Built-in (min / p10 / median / p90 / max; reference median): double with shot 0.7: 0 / 0 / 0 / 0 / 1; reference 0
- Reading: At most 1 in any level.
- Enforced: `gunkata/chartkit.py` `Chart._crowding`

**R011** · TOO STRICT · An obstacle after a strike: none from 0.1 s to 1.9 s after the guard's cue within 0.3 m of the guard's path (dodge, then punch; never punch, then dodge)
- Measure: guards with an obstacle row 0.1-1.9 s after them whose span is within 0.3 m of the guard's x; chance = the same from random moments
- Built-in (min / p10 / median / p90 / max; reference median):
  - share (15 guard levels): 0 / 0 / 0 / 0.209 / 0.263; reference 0.167
  - chance (15 guard levels): 0.05 / 0.063 / 0.123 / 0.239 / 0.392; reference 0.265
  - guard to next obstacle min (15 guard levels): 0.159 / 0.317 / 1.546 / 20.2 / 22.3; reference 0.75
  - guard to next obstacle p10 (15 guard levels): 0.479 / 0.581 / 2.428 / 23.7 / 43.3; reference 0.75
- Reading: None in the median guard level, but Shred and Majesty, both reference levels, put an obstacle on the guard's path after a quarter (Shred, 26%) and a sixth (Majesty) of their guards (chance 12-39%). The shortest guard-to-next-obstacle gap is 0.16 s; 10th percentile 0.32 s.
- Corrected: No obstacle on the guard's path within one beat (about 0.45 s) after it; from one beat to 1.9 s allowed when it is the figure (punch leads into the walls).
- What it cost: Banned the figure the project's owner praised in Shred (a punch that leads straight into the walls); guards were pushed out of dodge passages, cutting compound body work.
- Enforced: `gunkata/chartkit.py` `Chart._clipping`; `gunkata/autochart.py` `put_move`

**R015** · HOLDS · First and last cue: not before 0.3 s, not in the last 0.4 s of the audio (the chart refuses the token)
- Measure: time from the last event to the end of the audio
- Built-in (min / p10 / median / p90 / max; reference median): tail (s): 1.6 / 3.858 / 7.008 / 12.3 / 26.1; reference 6.751
- Reading: Never under 1.6 s.
- Enforced: `gunkata/chartkit.py` `Chart._row`

**R016** · HOLDS · A pop-in (BeatSpawn_/__RobotLand) appears a whole number of beats before its written beat, ≥ ~0.5 s: one beat up to 126 BPM, two above; write the token on the beat it is shot on
- Measure: pop-in lead: t_due - t_appear, in beats and seconds
- Built-in (min / p10 / median / p90 / max; reference median): pop ≤ ad s median: 0.461 / 0.477 / 0.586 / 0.816 / 0.938; reference 0.651
- Reading: Built-in pop-ins appear 1 beat early (2 beats at fast tempi), whole beats in the median level, never under 0.45 s; chartkit's formula matches 94% of pop-ins in the median level.
- Enforced: `gunkata/chartkit.py` `Chart.__init__` pop_lead=max(1,ceil(.5/unit-.05)); `gunkata/chartkit.py` `Chart.foe`

**R021** · HOLDS · Opposite leans 0.46 s or more apart, never half a beat apart; at 135 BPM+ never one beat apart; at 120 BPM a run of alternating leans takes two beats each
- Measure: consecutive single-side lean rows on opposite sides: gaps under 0.46 s, at half a beat
- Built-in (min / p10 / median / p90 / max; reference median):
  - opp under 0.46: 0 / 0 / 0 / 3.4 / 11; reference 0
  - opp gap min (s): 0.28 / 0.338 / 0.521 / 1.049 / 2.182; reference 0.521
  - opp half beat: 0 / 0 / 0 / 0 / 11; reference 0
- Reading: The reference levels never put opposite leans under 0.46 s (shortest 0.47 s); a handful of levels do, down to 0.28 s, Soulbound most often (11 pairs). At 135 BPM or more, one-beat opposites appear in only two levels, Arbiter and Destiny Is Calling.
- Enforced: `gunkata/autochart.py` `put_move` (>=2 beats and >=0.46 s); `tests/test_autochart.py` `test_body_rules`

**R022** · RANGE · Same-side pillars repeat at half a beat or a beat (82% built-in); streams of same-side pillars every half beat are a hold
- Measure: same-side consecutive lean rows at 0.5 or 1 beat
- Built-in (min / p10 / median / p90 / max; reference median): same side half or one: 0 / 0 / 0.667 / 1 / 1; reference 0.333
- Reading: Median 67% (reference levels 33%); descriptive.
- Enforced: not enforced (written in the docs only)

**R024** · TOO STRICT · Rest after a heavy (a 4-hit, `ChuckNorris` in the game's enemy types): three or four beats
- Measure: 4-hit enemies with no other enemy due in the next 3 beats; the same for any enemy (chance)
- Built-in (min / p10 / median / p90 / max; reference median):
  - heavy then 3beats clear: 0.121 / 0.333 / 0.571 / 0.862 / 1; reference 0.638
  - any then 3beats clear: 0.186 / 0.203 / 0.365 / 0.616 / 0.668; reference 0.329
- Reading: Median 57% of heavies get 3 clear beats against 37% for any enemy: a tendency, not a rule (12-100% by level).
- Corrected: Prefer 1-3 beats of air after a 4-hit (100% of heavies get one clear beat); not an autochart constraint.
- Enforced: `gunkata/autochart.py` `put_foe` air=max(3 beats,1.2 s)

**R025** · HOLDS · Keep strikes at least 0.3 s apart: at 150 BPM that is one a beat
- Measure: shortest gap between consecutive guards
- Built-in (min / p10 / median / p90 / max; reference median): guard consecutive gap min (s) (15 guard levels): 0.154 / 0.195 / 0.375 / 0.505 / 1.875; reference 0.375
- Reading: Reference levels 0.35-0.47 s; 3 unrated levels go to 0.15-0.2 s.
- Enforced: `gunkata/chartkit.py` `Chart.report` (0.28 s)

**R026** · TOO STRICT · The same hand twice needs about three beats; guards two beats apart or less take turns, left and right
- Measure: consecutive guards on the same side (x sign): gap in beats
- Built-in (min / p10 / median / p90 / max; reference median):
  - sameside guard under 3beats share (15 guard levels): 0 / 0 / 0.1 / 0.667 / 0.694; reference 0.667
  - sameside guard gap min beats (15 guard levels): 0 / 0.499 / 1.997 / 7.494 / 33.5; reference 1
  - guard consecutive under 1.2s share (15 guard levels): 0 / 0.129 / 0.436 / 0.641 / 0.825; reference 0.639
- Breaks it most after Majesty: Work (67% of same-side guards under three beats), Say Mas (44%).
- Reading: In guard levels a median 10% of same-side guards come under 3 beats apart; Majesty, the reference level the project's owner plays single-pistol, has 69% under 3 beats, the shortest one beat (0.75 s).
- Corrected: Same hand (single pistol: every guard) at least 1 beat and 0.35 s apart; same side at least 1 beat; alternate sides for runs at one-beat spacing.
- What it cost: Guard runs were spaced out to 3+ beats per side: fewer punches a minute ("not that much punching").
- Enforced: not enforced (written in the docs only)

**R027** · TOO STRICT · At 174 BPM the only workable guard spacing: a hand every two beats, same hand at least 3.5 beats apart
- Measure: same-side guard gap at ≥ 150 BPM
- Built-in (min / p10 / median / p90 / max; reference median): sameside guard gap min beats (12 levels >= 135 BPM): 1.997 / 1.997 / 5.987 / 23.1 / 33.5
- Reading: The two fastest guard levels, Destiny Is Calling (188 BPM) and The Other Son of Odin (175 BPM), put same-side guards 2 beats apart (about 0.65 s).
- Corrected: At 170+ BPM same side ≥ 2 beats (about 0.65 s).
- Enforced: not enforced (written in the docs only)

**R037** · TOO STRICT · A guard fixes where the next obstacle may go for two seconds: after a strike on the right the next pillar may be on the left at once; lean-into-guard pairs are five beats apart at 150 BPM
- Measure: as R011
- Built-in (min / p10 / median / p90 / max; reference median): share (15 guard levels): 0 / 0 / 0 / 0.209 / 0.263; reference 0.167
- Reading: See R011.
- Corrected: See R011.
- Enforced: `gunkata/chartkit.py` `Chart._clipping`

**R038** · HOLDS · Out of a squat into a strike takes two beats at 150 BPM, one at 120: write the guard on the second beat after the bar
- Measure: duck contact to the next guard, beats
- Built-in (min / p10 / median / p90 / max; reference median):
  - duck to guard min beats: 0.5 / 0.85 / 2.623 / 3.498 / 3.499; reference 2.249
  - duck to guard under 1beat: 0 / 0 / 0 / 0 / 1; reference 0
- Reading: Under one beat once in 43 levels, in Kicking Up Dirt.
- Enforced: not enforced (written in the docs only)

**R039** · HOLDS · A guard for each hand is two punches: leave most of a second clear either side; never pair it with a shot on the same cue
- Measure: as R010
- Built-in (min / p10 / median / p90 / max; reference median): double with shot 0.7: 0 / 0 / 0 / 0 / 1; reference 0
- Reading: At most 1 a level.
- Enforced: `gunkata/chartkit.py` `Chart._crowding`

**R042** · CANNOT · Rider on the default sequence fires 0.75 s before its cue: beside a strike or a duck use m-:rideBeat
- A fact of the game's sequences, read from the sequence data; nothing to measure against the levels.
- Enforced: not enforced (written in the docs only)

**R043** · CANNOT · Enemies left alive fire again every 1.5 s
- A fact of the game's sequences, read from the sequence data; nothing to measure against the levels.
- Enforced: not enforced (written in the docs only)

**R050** · RANGE · A shot across the body after a lean comes after the lean, not on its beat: a beat after up to 126 BPM, two beats above
- Measure: shots due on a lean row's beat across the body (lean right, target left of -1.5 m, or the reverse)
- Built-in (min / p10 / median / p90 / max; reference median):
  - across on ≤ an beat: 0 / 0 / 0 / 3 / 12; reference 1
  - across share: 0 / 0 / 0.25 / 0.75 / 1; reference 0.286
- Reading: Median 0 a level; the reference levels do it now and then (Revelations 12 times, Majesty 7).
- Corrected: Rare, not forbidden.
- Enforced: not enforced (written in the docs only)

**R123** · RANGE · Place a dodge against a shot: the dodge on the beat before it, or a Near enemy arriving inside the lean
- Measure: shots due one beat after an obstacle row
- Built-in (min / p10 / median / p90 / max; reference median): shots one beat after row: 0 / 0.004 / 0.038 / 0.147 / 0.286; reference 0.109
- Highest: Nobody Wants You (29% of shots one beat after a row), Shred (23%), Majesty (20%).
- Reading: Median 4%; reference levels 11%.
- Enforced: not enforced (written in the docs only)

**R127** · TOO STRICT · A duck bar spans the lane, so no duck within 1.9 s after a guard; near strikes a compound is two pillars
- Measure: guards with a duck or wall 0.1-1.9 s after
- Built-in (min / p10 / median / p90 / max; reference median): share (15 guard levels): 0 / 0 / 0 / 0.139 / 0.237; reference 0.015
- Reading: The median guard level has none; at most about a quarter of a level's guards (Shred 24%, Destiny Is Calling 16%).
- Corrected: No duck within one beat after a guard.
- What it cost: As R011.
- Enforced: `gunkata/chartkit.py` `Chart._clipping`

**R223** · RANGE · Does anything pop in and fire while the player is committed to a duck, a lean or a strike?
- Measure: the study's early-threat detector on all 43 (the study's look at the built-in levels)
- Reading: Pop-ins that fire 0.25 s after appearing are normal from 6 m out (225 of 229 cases).
- Corrected: Ask it only inside 6 m.
- Enforced: not enforced (written in the docs only)

**S024** · TOO STRICT · The same hand at least ~1.2 s apart; punches under 1.2 s only inside a named run
- Measure: consecutive body-model punches (one hand) under 1.2 s
- Built-in (min / p10 / median / p90 / max; reference median):
  - punch gap under 1.2 share: 0 / 0 / 0.153 / 0.519 / 0.803; reference 0.149
  - punch gap p10: 0.02 / 0.304 / 0.837 / 3.045 / 6.53; reference 0.888
  - punch gap min: 0 / 0 / 0.357 / 2 / 3.743; reference 0.421
- Breaks it most after Majesty: The High Priestess (67% of consecutive punches under 1.2 s), Short Change Hero (60%).
- Reading: The reference levels, pooled: 31% of consecutive punches under 1.2 s, 10th percentile 0.47 s. Majesty, the reference level the project's owner plays single-pistol, has 80% under 1.2 s.
- Corrected: Consecutive punches ≥ 0.35 s (one beat up to ~170 BPM); runs at one-beat spacing alternate sides.
- What it cost: Punch runs spaced to 1.2 s or more halved the punch rate in runs; Ringfall's punched share fell to 27% against about 30%.
- Enforced: the Ringfall gates (not yet in the repo); the Ringfall design composer (not yet in the repo)

**S025** · TOO STRICT · A shot then a punch needs 0.69 s
- Measure: last body-model shot before each punch
- Built-in (min / p10 / median / p90 / max; reference median):
  - shot to punch under 0.69 share: 0 / 0.078 / 0.211 / 0.424 / 0.474; reference 0.27
  - shot to punch min: 0.003 / 0.009 / 0.086 / 0.384 / 1.239; reference 0.166
- Breaks it most: The Grave (47% of punches within 0.69 s of a shot), My Mind (46%), Akuma (45%).
- Reading: Reference levels pooled 20% under 0.69 s; 10th pct 0.34 s; 8% under 0.3 s.
- Corrected: Shot to punch ≥ 0.3 s; 0.3-0.69 s is normal (one in five reference level punches).
- What it cost: Cleared the beat before every punch of shots: punches became isolated events instead of hand-offs.
- Enforced: the Ringfall gates (not yet in the repo)

**S026** · RANGE · The body on the drums: leans, ducks and punches on whole beats, on a kick or snare, 1 and 3 first
- Measure: obstacle contacts / punch targets on whole beats; on beats 1 or 3 of the bar among whole beats (chance 50%)
- Built-in (min / p10 / median / p90 / max; reference median):
  - dodge on beat: 0.167 / 0.454 / 0.965 / 1 / 1; reference 0.969
  - punch target due on beat: 0.593 / 0.693 / 1 / 1 / 1; reference 0.954
  - dodge on 1or3 of whole: 0 / 0.297 / 0.532 / 0.77 / 1; reference 0.333
- Reading: Whole beats: dodges 96.5%, punch targets 100% (holds). On a drum: lift 1.14 (weak). Beats 1 and 3: 53% (reference levels 33%): not supported.
- Corrected: Whole beats, yes; "1 and 3 first", drop.
- Enforced: not enforced (from the study's notes, not in the repo)

**S027** · HOLDS · Pop-ins appear on its eighths and fall due on the beat
- Measure: pop-in appearance on the eighth grid; due on whole beats
- Built-in (min / p10 / median / p90 / max; reference median):
  - pop appear on 8th: 0.667 / 0.871 / 1 / 1 / 1; reference 1
  - pop due on beat: 1 / 1 / 1 / 1 / 1; reference 1
  - pop appear on beat: 0.102 / 0.5 / 1 / 1 / 1; reference 0.938
- Reading: Appear on eighths 100%, on beats 100% median (10th pct 50%); due on beats 100% in every level.
- Enforced: not enforced (from the study's notes, not in the repo)

**S028** · RANGE · Never a strike on an off-beat stab
- Measure: punch targets due on whole beats
- Built-in (min / p10 / median / p90 / max; reference median): punch target due on beat: 0.593 / 0.693 / 1 / 1 / 1; reference 0.954
- Reading: 100% median, 10th pct 69%.
- Enforced: not enforced (from the study's notes, not in the repo)

**S032** · TOO STRICT · Dodge then punch; never punch then dodge
- Measure: body-model punches with an obstacle contact within w s after / before (w = 1.0 and 0.5)
- Built-in (min / p10 / median / p90 / max; reference median):
  - punch then dodge 1: 0 / 0 / 0.08 / 0.305 / 0.579; reference 0.136
  - dodge then punch 1: 0 / 0 / 0.091 / 0.296 / 0.673; reference 0.199
  - punch then dodge 0.5: 0 / 0 / 0 / 0.092 / 0.148; reference 0.019
  - dodge then punch 0.5: 0 / 0 / 0.061 / 0.239 / 0.632; reference 0.071
- Breaks it most: Letting Go (58% of punches followed by a dodge within 1 s), The Fall (43%), Nobody Wants You (36%).
- Reading: Within 1 s: punch-then-dodge 14.1% of 1,699 punches pooled, dodge-then-punch 15.0% (Nobody Wants You 36% against 33%). Within 0.5 s: 3.5% against 9.3%.
- Corrected: A dodge inside half a second after a punch is rare (keep ≤ ~5% of punches; never within 0.15 s); from 0.5 s on, either order.
- What it cost: Removed the punch-into-dodge figure (Shred's guard before the walls) and every punch that a dodge follows; with R011 it made punches and dodges live in separate passages.
- Enforced: `gunkata/chartkit.py` `Chart._clipping`; `gunkata/autochart.py` `put_move`; the Ringfall design composer (not yet in the repo)

**S055** · TOO STRICT · Opposite wide leans need five beats
- Measure: consecutive body-model leans ≥ 0.4 m on opposite sides
- Built-in (min / p10 / median / p90 / max; reference median):
  - opposite wide ≤ an under 5beats share: 0 / 0 / 0 / 0.55 / 1; reference 0.375
  - opposite wide ≤ an gap min beats: 1.998 / 3.05 / 7 / 17.2 / 30.6; reference 4.004
  - opposite wide ≤ an gap min (s): 0.937 / 1.317 / 2.876 / 9.413 / 14.1; reference 2.087
- Breaks it most: Arbiter (every opposite wide-lean pair under five beats), Nobody Wants You (67%), The Fall (50%).
- Reading: Reference levels: 37.5% of such pairs under 5 beats; shortest 2 beats (0.94 s); 10th pct 1.32 s.
- Corrected: Opposite wide leans ≥ 2 beats and ≥ 0.9 s.
- What it cost: Wide-lean runs became one wide lean and a half-lean back: Ringfall asked 24 lean moves a minute, about half the 52 obstacles a minute of Nobody Wants You's ending.
- Enforced: the Ringfall design composer (not yet in the repo)

**S061** · TOO STRICT · A shield man's lane clear for 1.9 s
- Measure: as R011
- Built-in (min / p10 / median / p90 / max; reference median): share (15 guard levels): 0 / 0 / 0 / 0.209 / 0.263; reference 0.167
- Reading: See R011.
- Corrected: See R011.
- Enforced: the Ringfall design composer (not yet in the repo); `gunkata/chartkit.py` `Chart._clipping`

## 2. Chart: where enemies and obstacles stand

Columns, heights, the stage grid, pillars and what they hide. 38 rules: HOLDS 14, CANNOT 12, RANGE 6, TOO STRICT 5, NOT SUPPORTED 1.

**R001** · HOLDS · pillars on both halves leave no way through (|L and |R on one beat: never)
- Measure: rows (obstacles within 0.02 s) holding both a Left and a Right pillar; rows whose pillar spans leave no gap ≥ 0.6 m in x -1.6..1.6
- Built-in (min / p10 / median / p90 / max; reference median):
  - left right same row: 0 / 0 / 0 / 0 / 0; reference 0
  - rows no way through: 0 / 0 / 0 / 0 / 1; reference 0
- Reading: A Left and a Right pillar on one row: never in 43 levels. A row with no way through: once in all 43, in Shred.
- Enforced: `gunkata/chartkit.py` `Chart.report`

**R012** · HOLDS · A floor enemy where an obstacle will be: no obstacle within 0.3 s of the moment the player reaches the enemy's spot (row time + (reach+dz-0.5)/3: 3.8 s Middle, 1.2 s Near, 7.8 s Far), within 0.3 m sideways
- Measure: floor enemies standing where an obstacle passes within 0.3 s
- Built-in (min / p10 / median / p90 / max; reference median): enemy in obstacle: 0 / 0 / 0 / 1.8 / 4; reference 0
- Reading: Median 0; at most 4 in a level (Arbiter).
- Enforced: `gunkata/chartkit.py` `Chart._clipping`

**R013** · HOLDS · Gallop bomb whose straight path never comes within 0.75 m of the player's body stops the build; write bombs in the lane (b0, b-1, b+1)
- Measure: flying bombs due within 0.55 m of the lane centre
- Built-in (min / p10 / median / p90 / max; reference median): bombs in lane: 0.882 / 0.897 / 0.944 / 0.987 / 1
- Reading: 94% median (88-100%) of bombs in levels that use them.
- Enforced: `gunkata/chartkit.py` `Chart._bombs` (BOMB_REACH=0.75); `tools/check_paths.py` `REACH=.75` 'never reaches' MUST FIX

**R014** · HOLDS · Bombs: built-in put 285/298 in grid column 0, within 0.5 m sideways and 0.5-1.5 m up; figures are one alone or three on one cue (row, diagonal, column); runs 0.24-0.48 s apart
- Measure: as R013
- Built-in (min / p10 / median / p90 / max; reference median):
  - bombs in lane: 0.882 / 0.897 / 0.944 / 0.987 / 1
  - bomb absx max: 0.5 / 0.9 / 1.5 / 6.6 / 9
- Reading: Confirmed: bombs fly in the lane; Destiny Is Calling sends a few out to 9 m.
- Enforced: not enforced (written in the docs only)

**R028** · CANNOT · Centred guards two beats apart can hide the next one: allowed only inside a pure strike block (no shooter behind), untested in headset
- Not measured: needs the study's sight model run on built-in guard pairs.
- Enforced: not enforced (written in the docs only)

**R031** · CANNOT · Give a run a shape: widen it (s0, s-/s+, s--/s++), break strict alternation, finish with both hands or a hand-off shot; once or twice a passage a guard on the open side of a pillar (|R&s--)
- Not measured: the rule speaks of figures, phrases or feel that the event data does not label (needs a figure parser or a headset).
- Enforced: not enforced (written in the docs only)

**R033** · RANGE · A floor shooter due in the beat before a guard stands on the other side from that guard, never centre and never the guard's side
- Measure: floor shooters due in the beat before a guard that stand centre or on the guard's side
- Built-in (min / p10 / median / p90 / max; reference median): on guard side or centre share: 0 / 0 / 0.167 / 0.517 / 0.667; reference 0
- Reading: A median 17% of such shooters stand centre or on the guard's side; at most 67% (Soulbound).
- Corrected: Prefer the other side; not absolute.
- Enforced: not enforced (written in the docs only)

**R034** · CANNOT · A shooter between two guards on consecutive beats goes on the side of the first guard, or up on a pad
- Not measured: the rule speaks of figures, phrases or feel that the event data does not label (needs a figure parser or a headset).
- Enforced: not enforced (written in the docs only)

**R035** · CANNOT · Nobody arrives on a spot where a pop-in is standing or about to appear
- Not measured: the rule speaks of figures, phrases or feel that the event data does not label (needs a figure parser or a headset).
- Enforced: not enforced (written in the docs only)

**R036** · TOO STRICT · A lean carries a strike only if nothing follows on the guard's side: put the guard beside the last pillar of a run, or keep the next obstacle on the pillar's own side
- Measure: as R011
- Built-in (min / p10 / median / p90 / max; reference median): share (15 guard levels): 0 / 0 / 0 / 0.209 / 0.263; reference 0.167
- Reading: See R011.
- Corrected: See R011.
- Enforced: not enforced (written in the docs only)

**R040** · RANGE · Guard placement: column 0, Middle range, run ends 11 m closer (dz=-11), dx within 0.8 m
- Measure: guards due at |x| ≤ 0.05
- Built-in (min / p10 / median / p90 / max; reference median): guard centre share (15 guard levels): 0.03 / 0.148 / 0.586 / 1 / 1; reference 0.353
- Reading: Guard levels: median 59% centred (15-100%).
- Enforced: `tests/test_chartkit.py` `test_song_scenes_build_clean_charts_on_stock_sequences`; `gunkata/chartkit.py` `Chart.shield`

**R041** · CANNOT · A shooter and a guard on neighbouring beats crowd: the guard (on screen 1.25 s) runs in front of the shooter; measure from the eye with real widths
- Not measured: the rule speaks of figures, phrases or feel that the event data does not label (needs a figure parser or a headset).
- Enforced: not enforced (written in the docs only)

**R044** · HOLDS · No alternating Near pop-ins on a two-beat slalom (pop-in hidden behind the pillar passed two beats earlier)
- Measure: Near pop-ins alternating sides within 2 beats over 2+ lean rows
- Built-in (min / p10 / median / p90 / max; reference median): alt near pops in slalom: 0 / 0 / 0 / 0 / 11; reference 0
- Reading: Letting Go (11 times) and Nobody Wants You (twice) do it; every other level never.
- Enforced: `tools/check_sightlines.py` (catches it on the built level)

**R045** · HOLDS · No lean-shots inside a slalom at fast tempo (failed at 174 BPM)
- Measure: shots due inside alternating lean rows ≤ 1 beat apart, at ≥ 135 BPM
- Built-in (min / p10 / median / p90 / max; reference median):
  - shots inside fast alternating slalom (12 levels >= 135 BPM): 0 / 0 / 0 / 0 / 0; reference 0
  - shots inside fast alternating slalom: 0 / 0 / 0 / 5.8 / 33; reference 0
- Reading: None in any of the 12 levels at 135 BPM or more. At slow tempi the reference levels do it often (Majesty 33 times, Revelations 17): keep the rule for fast songs only.
- Enforced: `tools/check_sightlines.py`

**R046** · TOO STRICT · Nobody in the centre columns before a duck bar: a bar hides floor enemies in column 0 and +/-1 for up to about 4 s before it (about 2.5 s at Middle) and raised/Far pop-ins appearing 1.7-3.3 s before it; in the last 0.5 s before a bar nothing shows
- Measure: ducks with a floor enemy at |x| ≤ 3.5 m, > 2.5 m ahead, due in the 2.5 s before; chance = the same from random moments
- Built-in (min / p10 / median / p90 / max; reference median):
  - share: 0 / 0 / 0.25 / 0.767 / 1; reference 0.33
  - chance: 0.165 / 0.318 / 0.48 / 0.744 / 0.87; reference 0.574
- Breaks it most: The High Priestess and The Way Home have a centre floor enemy before every duck; Replicants before 86%.
- Reading: Median 25% of ducks against 48% by chance: avoided (half the chance rate), not banned; reference levels 33%.
- Corrected: Let the sightline check (at the due beat) decide; no blanket ban of centre columns before a duck.
- What it cost: Emptied the centre before every duck; enemies moved to the sides.
- Enforced: `tools/check_sightlines.py`

**R047** · CANNOT · A pad one column from another pad at the same height, three or four beats apart: the nearer hides the later
- Not measured: the rule speaks of figures, phrases or feel that the event data does not label (needs a figure parser or a headset).
- Enforced: `tools/check_sightlines.py`; `gunkata/footholds.py`

**R048** · CANNOT · No riders past alternating pillars
- Not measured: the rule speaks of figures, phrases or feel that the event data does not label (needs a figure parser or a headset).
- Enforced: not enforced (written in the docs only)

**R049** · CANNOT · A pillar hides what is behind it: an enemy on the pillar's own side cannot be seen even with a lean; put it on the open side of the pillar still ahead
- Not measured: the rule speaks of figures, phrases or feel that the event data does not label (needs a figure parser or a headset).
- Enforced: `tools/check_sightlines.py` (acceptable vs MUST FIX)

**R051** · CANNOT · Duck, then a Near runner coming up one beat after the duck; pillars a bar apart with shooters between them (what worked)
- Not measured: the rule speaks of figures, phrases or feel that the event data does not label (needs a figure parser or a headset).
- Enforced: not enforced (written in the docs only)

**R052** · RANGE · Columns are 3 m apart; check +/-2 is inside your scenery and keep +/-3 for open ground
- Measure: enemies whose x is a multiple of 3 m
- Built-in (min / p10 / median / p90 / max; reference median): x on 3m grid: 0.241 / 0.421 / 0.61 / 0.827 / 0.915; reference 0.727
- Reading: Median 61% (42-83%): the 3 m columns are the main grid.
- Enforced: not enforced (written in the docs only)

**R057** · RANGE · Nobody below the floor: write nobody below row 0 within 6 m of the lane (floor collider at y=0, x +/-6)
- Measure: enemies due below the floor (y < 0) within 6 m of the lane
- Built-in (min / p10 / median / p90 / max; reference median): below floor near: 0 / 0 / 3 / 13 / 38; reference 4.5
- Reading: Median 3 a level, up to 38 in Nobody Wants You: built-in worlds have pits beside the lane. True only for a world with a solid floor.
- Enforced: not enforced (written in the docs only)

**R058** · HOLDS · Raised enemies: ^ is 4 m up, ^^ 8 m (only outdoors); check ceilings before using ^
- Measure: enemy heights on the 4 m grid; share at 8 m
- Built-in (min / p10 / median / p90 / max; reference median):
  - y on 4m grid: 0.257 / 0.767 / 0.942 / 0.995 / 1; reference 0.963
  - raised 2rows share: 0 / 0 / 0.022 / 0.097 / 0.129; reference 0.013
- Reading: 94% of heights on 0/4/8 (m); 2% at 8 m.
- Enforced: not enforced (written in the docs only)

**R072** · RANGE · A heavy stands alone near the centre and gets room to be finished
- Measure: 4-hit enemies within 3 m of centre; heavies with no other enemy within 1 beat
- Built-in (min / p10 / median / p90 / max; reference median):
  - heavy4 absx ≤ 3: 0.091 / 0.571 / 0.952 / 1 / 1; reference 0.953
  - heavy alone 1beat: 0.011 / 0.071 / 0.281 / 0.5 / 0.875; reference 0.345
  - any alone 1beat: 0.025 / 0.049 / 0.2 / 0.303 / 0.439; reference 0.264
- Highest: The High Priestess leaves 88% of its heavies alone for a beat, Black Magic 78%.
- Reading: Near centre 95% (holds). Alone: 28% of heavies against 20% of any enemy (not supported).
- Corrected: Heavies stand near the centre; alone only when it is the punctuation.
- Enforced: not enforced (written in the docs only)

**R082** · CANNOT · At half-beat pace keep row, range and enemy type fixed and move two or three metres a note
- Not measured: the rule speaks of figures, phrases or feel that the event data does not label (needs a figure parser or a headset).
- Enforced: not enforced (written in the docs only)

**R084** · HOLDS · Height is part of the sweep: a fifth of enemies one row up; Far enemies usually raised
- Measure: enemies at 3-6 m height
- Built-in (min / p10 / median / p90 / max; reference median): row1 share: 0.04 / 0.113 / 0.239 / 0.335 / 0.445; reference 0.189
- Reading: Median 24% (11-34%).
- Enforced: not enforced (written in the docs only)

**R098** · TOO STRICT · Place like a crowd: offset most enemies 1-2 m in depth and 0.5-1.5 m sideways; use column 0 (built-in 26%) and a third height
- Measure: as R097 off-grid
- Built-in (min / p10 / median / p90 / max; reference median): off grid x/height: 0.085 / 0.174 / 0.412 / 0.725 / 0.907; reference 0.285
- Reading: Reference levels 28% off the grid, 10th pct 17%.
- Corrected: Offsets on 15-45% of enemies, not "most".
- Enforced: `tools/chart_patterns.py` `feel` 'enemies off the grid %'

**R099** · HOLDS · Keep pop-ins under about 40% of shots unless the world stages every one; bring a pop-in out of something
- Measure: pop-in share of non-guard enemies
- Built-in (min / p10 / median / p90 / max; reference median): popin share of shots: 0 / 0.034 / 0.18 / 0.749 / 0.882; reference 0.111
- Reading: Median 18%, reference levels 11%; Sword of Truth 88%.
- Enforced: not enforced (written in the docs only)

**R133** · HOLDS · Runners and Near anchors: rated charts shoot runners over half the time; Near enemies are a quarter of the reference levels' shots
- Measure: enemies written Near
- Built-in (min / p10 / median / p90 / max; reference median): near range share: 0 / 0.016 / 0.129 / 0.422 / 0.652; reference 0.329
- Highest: Arbiter (65% of enemies Near), The High Priestess (57%), Replicants (52%).
- Reading: Near: median 13%, reference levels 33%.
- Enforced: `tools/feel_check.py` 'runners %','Near enemies %'

**R134** · HOLDS · Centre pillars ~10% of leans
- Measure: rows that are a single Center pillar
- Built-in (min / p10 / median / p90 / max; reference median): centre pillar share: 0 / 0 / 0.128 / 0.578 / 1; reference 0.082
- Breaks it most: the remix of Download the Future and The Way Home dodge every lean round a centre pillar; The Heat Seeker 74%.
- Reading: Median 13%, reference levels 8%.
- Enforced: `tools/feel_check.py` 'centre pillars %'

**R143** · TOO STRICT · Raised enemies appear in place (perch -> bs); nobody runs along a perch
- Measure: raised enemies (y ≥ 1 m at their beat) whose arrival is a run
- Built-in (min / p10 / median / p90 / max; reference median): raised running share: 0 / 0 / 0.432 / 0.901 / 0.912; reference 0.737
- Breaks it most: Replicants, The Grave and Death each have about 91% of raised enemies running.
- Reading: Median 43% of raised enemies run in (10th-90th pct 0-90%): built-in levels run enemies along balconies, roofs and walkways.
- Corrected: Raised enemies may run along a structure that carries them (a walkway, roof edge, balcony); pop-in only where there is no surface to run on.
- What it cost: Every raised enemy became a pop-in standing still: raised enemies never come from anywhere (adds to "out of nothing").
- Enforced: `gunkata/chartkit.py` `Chart.foe`; `tests/test_chartkit.py` `test_song_scenes_build_clean_charts_on_stock_sequences`

**R144** · HOLDS · Columns -3..3, rows -2..2 (song scenes rows 0..2)
- Measure: columns -3..3
- Built-in (min / p10 / median / p90 / max; reference median): bomb absx max: 0.5 / 0.9 / 1.5 / 6.6 / 9
- Reading: Every enemy within |x| ≤ 9 m.
- Enforced: `gunkata/chartkit.py` `Chart.foe`

**R166** · NOT SUPPORTED · In the four seconds before a dodged prop, nobody on the floor in the middle columns
- Measure: obstacle rows with a floor enemy at |x| ≤ 3.5 m due in the 4 s before
- Built-in (min / p10 / median / p90 / max; reference median): rows with centre floor 4s: 0 / 0.079 / 0.522 / 0.884 / 1; reference 0.647
- Breaks it most: Black Magic (a centre floor enemy before every row), Pretty Waste (98%), Replicants (91%).
- Reading: 52% of rows (reference levels 65%).
- Corrected: Drop; use the sightline check at the beat.
- Enforced: not enforced (written in the docs only)

**R189** · CANNOT · Two raised enemies close together in depth (3-6 m) on the same side, or alternating sides a beat apart, can leave a pad: move one
- Not measured: the rule speaks of figures, phrases or feel that the event data does not label (needs a figure parser or a headset).
- Enforced: `gunkata/footholds.py`

**R222** · CANNOT · Is a wide wall arriving straight after strikes? The built-in charts put a tight cluster overhead there instead
- Not measured: the rule speaks of figures, phrases or feel that the event data does not label (needs a figure parser or a headset).
- Enforced: not enforced (written in the docs only)

**R226** · HOLDS · The gate |G leaves 0.65 m between colliders; built-in levels use it constantly and a playtest found it fine (an earlier test found it narrow): use gates
- Measure: gate rows (EvenMoreLeft + EvenMoreRight)
- Built-in (min / p10 / median / p90 / max; reference median): gates: 0 / 0 / 1 / 11.4 / 72; reference 3
- Reading: Median 1 gate a level, 90th percentile 11, up to 72 in Lilith (Requiem 36): built-in levels use gates freely.
- Enforced: not enforced (written in the docs only)

**R227** · HOLDS · Built-in guards: 51% centred s0, 34% half a metre out; 46% run in at 15-45°; some drop (__RobotLand_Shield) or long-run (__Long_Shield_Run); angled guard Chart.foe(..., dx=±0.5, dz=-11, yaw=150/210) untested
- Measure: guards centred
- Built-in (min / p10 / median / p90 / max; reference median): guard centre share (15 guard levels): 0.03 / 0.148 / 0.586 / 1 / 1; reference 0.353
- Reading: Median 59% in guard levels.
- Enforced: not enforced (written in the docs only)

**S002** · RANGE · A fixed stage grid: lanes x ±3/6/9, one main depth 10-12 m, heights 0/4/8
- Measure: enemies on 3 m x lanes; on whole metres; heights on 4 m; pop-ins/standers due 9-13 m ahead
- Built-in (min / p10 / median / p90 / max; reference median):
  - x on 3m grid: 0.241 / 0.421 / 0.61 / 0.827 / 0.915; reference 0.727
  - x on 1m grid: 0.533 / 0.626 / 0.822 / 0.988 / 1; reference 0.918
  - y on 4m grid: 0.257 / 0.767 / 0.942 / 0.995 / 1; reference 0.963
  - pop ahead 9-13 share: 0 / 0.129 / 0.606 / 0.839 / 0.914; reference 0.556
- Reading: x on 3 m lanes 61% (42-83%), whole metres 82%; heights 94%; depth 9-13 m 61% (13-84%).
- Corrected: "Fixed" is too strong: about 60% on the 3 m lanes, 40% offset; heights fixed.
- Enforced: not enforced (from the study's notes, not in the repo)

**S031** · TOO STRICT · Nothing more than 45°rees to the side
- Measure: the study's place gates P7a-c
- Reading: Holds at appearance (built places at most 9%, mixed 3%, open 2%); at the beat, 45-60° is normal (up to 12%); beyond 60° at most 5% is the hard limit.
- Corrected: P7a by kind at appearance; P7b ≤ 12% beyond 45 at the beat; P7c ≤ 5% beyond 60.
- Enforced: the place gates (not yet in the repo)

## 3. Threat: how close enemies arrive and fire

How enemies come at the player and when they may fire. Several of the rules from play are here. 17 rules: OWNER 6, TOO STRICT 6, HOLDS 4, CANNOT 1.

**S006** · OWNER (rule from play) · Close enemies come at the player: they arrive on a 30-45° diagonal, end in the lane and fire before they are punched; nothing close runs in sideways.
- Built-in (min / p10 / median / p90 / max; reference median):
  - punched sideways share: 0 / 0 / 0.053 / 0.333 / 0.688; reference 0.207
  - runner angle 30-45 share: 0 / 0 / 0.066 / 0.435 / 0.567; reference 0.055
  - punched fire before beat: 0 / 0.028 / 0.156 / 0.484 / 0.846; reference 0.168
  - punched |x| ≤ 0.5 m share: 0.75 / 0.85 / 1 / 1 / 1; reference 1
- Breaks it most: Replicants (69% of punched enemies come in sideways), The Grave (68%), Black Magic (65%).
- Where the built-in levels differ: only 7% of runners come in on a 30-45° diagonal, 16% of punched enemies fire first, and sideways approaches are a median 5% of punches but about two thirds in Replicants, The Grave and Black Magic.
- Narrowed after the rework rounds: for punch targets only; other runners go from cover to cover (see "Changed by the rework rounds" above).
- Enforced: the Ringfall design composer (not yet in the repo)

**S019** · OWNER (rule from play) · No 2-hit or 4-hit enemy within 0.6 s of an obstacle.
- Built-in (min / p10 / median / p90 / max; reference median):
  - heavy within 0.6 of dodge: 0 / 0.002 / 0.111 / 0.309 / 0.543; reference 0.205
  - chance within 0.6 of dodge: 0.029 / 0.063 / 0.157 / 0.31 / 0.498; reference 0.297
- Breaks it most: Arbiter (54% of heavies within 0.6 s of a dodge), Nobody Wants You (35%), RU Afraid (32%).
- Where the built-in levels differ: 11% of heavies stand that close to a dodge (reference levels 20%), at 0.7 times the chance rate.
- Enforced: the Ringfall design composer (not yet in the repo)

**S033** · HOLDS · P1x: every enemy on a named anchor (unanchored ≤ 17%)
- Measure: the study's place gates P1x
- Reading: Unanchored enemies in the built-in levels: 0.1 / 4 / 9% (10th percentile / median / 90th); the reference levels at most 9%.
- Enforced: the place gates (not yet in the repo)

**S034** · HOLDS · P9 A/B: no pop-in firing within 0.3 s inside 4 m; no standing enemy firing by its beat inside 2.5 m; no mover firing before its beat inside 5 m
- Measure: the study's place gates P9a-f
- Reading: One exception in 1,748 standing firers; none for movers.
- Enforced: the place gates (not yet in the repo); the study's twelve-rule threat detector (not in the repo)

**S035** · HOLDS · P9j: nothing stops 1.2-4 m beside the player and fires (from the project's owner's verdict on an early version of Genesis)
- Measure: the study's place gates P9j
- Reading: 41 of 43 levels have 0-6; Requiem has 7 and Replicants 10.
- Enforced: the place gates (not yet in the repo); the study's twelve-rule threat detector (not in the repo)

**S036** · TOO STRICT · Threat rule A (the first twelve-rule detector): an enemy fires before it is seen (it needs 0.5 s of sight before its first shot)
- Measure: the study's look at the built-in levels (the threat detector run on all 43)
- Reading: As written it fires on 12-72% of built-in firing enemies (7.7-63 a minute).
- Corrected: Pop-in firing 0.25 s after appearing: none inside 4 m; firing after 0.5 s: none inside 7.5 m; pop-ins appearing inside 5 m and firing ≤ 5 a level.
- Enforced: the study's twelve-rule threat detector (not in the repo)

**S037** · TOO STRICT · Threat rule B: nothing stops 1.2-5 m away and fires
- Measure: the study's look at the built-in levels
- Reading: As written it fires on 4-42% of built-in firing enemies; standing armed 4-5 m beside the lane is routine.
- Corrected: Zero inside 2.5 m before the beat; running shots 2.5-5 m ≤ 6 a level; P9j.
- Enforced: the study's twelve-rule threat detector (not in the repo)

**S038** · TOO STRICT · Threat rule C: no two enemies due within 0.6 s on one sight line
- Measure: the study's look at the built-in levels
- Reading: As written it fires on 4-24% of built-in enemies.
- Corrected: Pairs under 6° ≤ 2.5 a minute; files ≤ 8; towers under 8° pitch ≤ 2.
- Enforced: the study's twelve-rule threat detector (not in the repo)

**S042** · TOO STRICT · P3c: movers ending in the lane ≤ 35%; P3a movers crossing ≥ 30%
- Measure: the study's place gates
- Reading: Two reference levels, Shred and Majesty, end 54% and 80% of their movers in the lane; Not Dead Yet has movers crossing only 9% of the time.
- Corrected: P3c ≤ 80%; P3a ≥ 8%.
- Enforced: the place gates (not yet in the repo)

**S044** · TOO STRICT · Runners into the path (general rule)
- Measure: the project's place-first notes; P3c
- Built-in (min / p10 / median / p90 / max; reference median): punched runs in: 0 / 0.053 / 0.692 / 0.936 / 1; reference 0.846
- Reading: Holds only for punch passages; elsewhere runners cross from cover (built-in 41% vs ours 2%).
- Corrected: Only for punch targets.
- Enforced: reviewer briefs (not in the repo)

**S060** · TOO STRICT · No firing enemy to be shot nearer than 4 m on its beat
- Measure: the study's look at the built-in levels and place gate P9e
- Reading: Built-in firing enemies stand still at 2.5-5 m in 4-35% of cases; the hard limit is 2.5 m.
- Corrected: No standing firer inside 2.5 m by its beat.
- Enforced: the Ringfall design composer (not yet in the repo)

**S064** · CANNOT · Nobody hidden by an obstacle on its beat
- Not measured: needs the study's sight model run at the beat on built-in geometry. Not run at the beat on the 43.
- Enforced: the Ringfall design composer (not yet in the repo); `tools/check_sightlines.py`

**S072** · OWNER (rule from play) · Close runners end in the player's path (x 0 or ±0.5 m, about 1 m ahead) and fire on the run; never `def` (which fires only after it arrives) for a close target.
- Built-in (min / p10 / median / p90 / max; reference median):
  - punched ahead 1-1.5 share: 0 / 0 / 0.078 / 0.628 / 0.886; reference 0.056
  - punched fire before beat: 0 / 0.028 / 0.156 / 0.484 / 0.846; reference 0.168
  - punched |x| ≤ 0.5 m share: 0.75 / 0.85 / 1 / 1 / 1; reference 1
- Closest to it: Good News (89% of punch targets due 1-1.5 m ahead), The High Priestess (88%), Shred (71%).
- Where the built-in levels differ: only 8% of punch targets are due 1-1.5 m ahead (reference levels 6%; Shred 71%), and 16% fire before their beat.
- Enforced: not yet enforced in the repo

**S073** · OWNER (rule from play) · A punch the design depends on is a shield guard.
- Built-in (min / p10 / median / p90 / max; reference median): punched is guard: 0 / 0 / 0 / 0.657 / 0.889; reference 0
- Closest to it: Majesty (89% of punches are guards), Sword of Truth (85%), Destiny Is Calling (75%).
- Where the built-in levels differ: 28 of 43 levels have no guards; the reference levels' median share of punches that are guards is 0.
- Enforced: not yet enforced in the repo

**S074** · OWNER (rule from play) · Dead-ahead pop-ins once or twice a level.
- Built-in (min / p10 / median / p90 / max; reference median):
  - pop dead ahead a level: 0 / 0 / 5 / 11.8 / 37; reference 2.5
  - pop dead ahead a minute: 0 / 0 / 1.314 / 3.675 / 13.5; reference 0.689
- Breaks it most: Dark Skies (37 dead-ahead pop-ins), Fist Fight (28), The Way Home (14).
- Where the built-in levels differ: median 5 a level (1.3 a minute); the reference levels 2.5 (0.7 a minute), close to this rule.
- Enforced: not yet enforced in the repo

**S075** · OWNER (rule from play) · A shot line is two-hit at most; a brute to be shot stands alone.
- Built-in (min / p10 / median / p90 / max; reference median):
  - four hit with others 0.6: 0 / 0.125 / 0.5 / 0.938 / 1; reference 0.5
  - max hits one beat: 3 / 5.2 / 9 / 17 / 56; reference 8
- Breaks it most: Death (56 hits due on one beat), Uprising (44), Dark Skies (24).
- Where the built-in levels differ: half of 4-hit enemies have company within 0.6 s; the biggest beat holds 9 hits in the median level (reference levels 8).
- Enforced: not yet enforced in the repo

**S076** · HOLDS · Enemies must threaten (shoot unless dealt with)
- Measure: enemies whose sequence fires
- Built-in (min / p10 / median / p90 / max; reference median): ever fire share: 0.5 / 0.696 / 0.892 / 0.995 / 0.996; reference 0.944
- Reading: 89% of enemies fire (reference levels 94%).
- Enforced: not enforced (from the study's notes, not in the repo)

## 4. Chart: passages, density and texture

Verbs per passage, rest, the arc, the numbers a whole chart lands in. 47 rules: CANNOT 17, HOLDS 14, RANGE 11, NOT SUPPORTED 3, TOO STRICT 2.

**R070** · CANNOT · End each unit on something heavy (wall/heavy is the usual last cue before a rest) and restart on bar 1
- Not measured: the rule speaks of figures, phrases or feel that the event data does not label (needs a figure parser or a headset).
- Enforced: not enforced (written in the docs only)

**R073** · CANNOT · Ducks and leans have no reliable place in the phrase: do not close every phrase on one
- Not measured: the rule speaks of figures, phrases or feel that the event data does not label (needs a figure parser or a headset).
- Enforced: not enforced (written in the docs only)

**R074** · HOLDS · Phrases are eight beats and they repeat (mirrored or one element changed); three quarters of obstacle beats carry no enemy
- Measure: obstacle rows with an enemy due on them
- Built-in (min / p10 / median / p90 / max; reference median): rows carrying enemy: 0 / 0 / 0.164 / 0.321 / 0.889; reference 0.259
- Breaks it most: The Way Home (89% of obstacle rows carry an enemy), Black Magic (82%).
- Reading: Median 16%: about 84% carry no enemy.
- Enforced: not enforced (written in the docs only)

**R079** · CANNOT · Give each idea two to seven bars; dodge runs median 3 bars (7 upper quartile), strike runs 2-4 bars
- Not measured: the rule speaks of figures, phrases or feel that the event data does not label (needs a figure parser or a headset).
- Enforced: not enforced (written in the docs only)

**R080** · CANNOT · Between neighbouring passages change one thing: range, verb, rhythm, enemy weight or height
- Not measured: the rule speaks of figures, phrases or feel that the event data does not label (needs a figure parser or a headset).
- Enforced: not enforced (written in the docs only)

**R081** · CANNOT · Bring ideas back with one thing added: a returning section brings its chart back mirrored, with Toughs, a row higher, etc.; keep its verb and change the figure (63% keep verbs, 8% copy)
- Not measured: the rule speaks of figures, phrases or feel that the event data does not label (needs a figure parser or a headset).
- Enforced: not enforced (written in the docs only)

**R085** · HOLDS · Numbers to aim for: 66 enemies a minute (39-112), busiest 8 s 21 (14-37), mix Normal 57 / Tough 20 / Heavy 8 / Mounted 5 / Shield 4 / Flying 3%, range Middle 75 / Near 18 / Far 8%, columns 0: 42, ±1: 36, ±2: 15, ±3: 6%, timing 85% on the beat and 11% on the half beat; obstacles a minute: pillars 12, shallow 2, deep 1
- Measure: enemies a minute over the active span; most enemies due in 8 s
- Built-in (min / p10 / median / p90 / max; reference median):
  - enemies a minute: 44.1 / 56.2 / 70.9 / 81.8 / 115; reference 59.2
  - busiest 8s: 14 / 15 / 19 / 28 / 37; reference 16.5
  - near share: 0 / 0.016 / 0.129 / 0.422 / 0.652; reference 0.329
- Highest: Not Dead Yet (115 enemies a minute), Destiny Is Calling (102), Strange Creatures (98).
- Reading: 71/min (56-82, 44-115); busiest 8 s 19 (14-37).
- Enforced: `gunkata/chartkit.py` `Chart.report` (enemies/min, peak in 8s)

**R091** · CANNOT · Drumless-intro slalom and the 'dodge, dodge, dodge, punch, shoot' drop are one level's signature each, not every level's; built-in open drumless intros with single shots/call-response (59% shooting) and land drops on shooting (65%)
- Not measured: the rule speaks of figures, phrases or feel that the event data does not label (needs a figure parser or a headset).
- Enforced: not enforced (written in the docs only)

**R092** · RANGE · A passage is given to one verb: one-verb four-bar blocks 40% or more (built-in median 60%), all-three blocks under 10% (built-in p90 5%); '?' when one-verb < 30% or all-three > 15%
- Measure: Chart.texture exactly: 4-bar blocks from the first non-dodge act, ≥ 3 acts; one-verb = top verb ≥ 85%; all-three = each ≥ 15%. Strikes = guards. Second pair: strikes = every body-model punch (single pistol)
- Built-in (min / p10 / median / p90 / max; reference median):
  - one verb: 0.133 / 0.417 / 0.6 / 0.894 / 1; reference 0.5
  - all three: 0 / 0 / 0 / 0.056 / 0.105; reference 0
  - one verb (body model): 0 / 0.193 / 0.425 / 0.632 / 0.8; reference 0.292
  - all three (body model): 0 / 0 / 0.048 / 0.21 / 0.467; reference 0.101
- Reading: As coded (strikes = guards): one-verb 60% (42-89%), all-three 0% (at most 10.5%): holds. Counted as the project plays (every close enemy whipped): one-verb 42% (reference levels 29%), all-three 5% (reference levels 10%, Nobody Wants You 47%).
- Corrected: Keep the coded check for guard tokens. If Near punch targets count as strikes, reference levels sit at about 30% one-verb and 10% all-three: use 25% / 20% as the warning lines.
- Enforced: `gunkata/chartkit.py` `Chart.texture`; `tools/chart_patterns.py` `texture`,block_kind

**R093** · HOLDS · Mix all three verbs inside four bars only at a climax, once or twice a song
- Measure: all-three blocks a level (coded definition)
- Built-in (min / p10 / median / p90 / max; reference median): all three blocks: 0 / 0 / 0 / 2 / 3; reference 0
- Breaks it most: Kicking Up Dirt (3 all-three blocks), Destiny Is Calling (2), Ever Burning Flame (2).
- Reading: 0-3; 90th pct 2.
- Enforced: not enforced (written in the docs only)

**R094** · RANGE · Give each passage one verb: a shooting figure, a punch sequence (4-18 strikes), a dodge sequence (a bar to seven), or air; a shooting passage can run 20-40 shots
- Measure: 4-bar blocks where one verb has ≥ 75% of actions (body-model verbs)
- Built-in (min / p10 / median / p90 / max; reference median):
  - block ≤ d 75: 0.1 / 0.456 / 0.667 / 0.832 / 0.969; reference 0.579
  - strike runs 4-18: 0 / 0 / 0 / 2 / 6; reference 0
- Most strike runs of 4-18: Majesty and Soulbound (6 each), Say Mas (4).
- Reading: Median 67% (reference levels 58%). Strike runs of 4-18 exist only in 7 levels.
- Enforced: not enforced (written in the docs only)

**R100** · HOLDS · bsE (BeatSpawn_Stationary_Early) capped at 30% of shooters (built-in median 8%, p90 34%)
- Measure: BeatSpawn_Stationary_Early share of shooters
- Built-in (min / p10 / median / p90 / max; reference median): bsE share: 0 / 0 / 0.07 / 0.355 / 0.636; reference 0.034
- Breaks it most: Sword of Truth (64% of shooters on `BeatSpawn_Stationary_Early`), Another Day (48%), Embers (47%).
- Reading: Median 7%, reference levels 3%, 90th pct 36%.
- Enforced: `gunkata/levels/r5/__init__.py` `temper_early` cap=0.30; `tests/test_chartkit.py` `test_song_scenes_build_clean_charts_on_stock_sequences`

**R102** · NOT SUPPORTED · More Toughs in the loud bars (25-35% of shots there); air in whole bars after a peak rather than spread as two-beat gaps
- Measure: Tough share among enemies due in the loudest third of bars, against all bars
- Built-in (min / p10 / median / p90 / max; reference median):
  - tough share loud: 0 / 0.054 / 0.183 / 0.474 / 1; reference 0.144
  - tough share all: 0 / 0.103 / 0.203 / 0.39 / 1; reference 0.173
- Reading: Loud bars 18% against 20% overall: no more Toughs where it is loud.
- Enforced: not enforced (written in the docs only)

**R104** · CANNOT · Palette of three to five figure families for the body of the level and one or two for its climax
- Not measured: the rule speaks of figures, phrases or feel that the event data does not label (needs a figure parser or a headset).
- Enforced: not enforced (written in the docs only)

**R105** · RANGE · A new level under 70% figure-mix similarity and over 1.1 identity distance against every other level
- Derived from the built-in charts by the repo's own tools (music_to_chart.md and the feel and flow references): descriptive by construction, not re-measured.
- Enforced: `tools/chart_patterns.py` `compare`, distance (warns when closer than 90% of built-in pairs)

**R108** · CANNOT · Plan an intensity arc of at least three tiers with the top one late; introduce the climax figure early in a simpler form
- Not measured: the rule speaks of figures, phrases or feel that the event data does not label (needs a figure parser or a headset).
- Enforced: not enforced (written in the docs only)

**R113** · HOLDS · Hold a verb per passage: built-in change main verb bar-to-bar ~20% (ours 34%); built-in change verb on 21% of consecutive actions
- Measure: verb changes between consecutive moments; main verb changes bar to bar
- Built-in (min / p10 / median / p90 / max; reference median):
  - verb change share: 0 / 0.061 / 0.234 / 0.371 / 0.512; reference 0.237
  - bar main verb change: 0 / 0.039 / 0.233 / 0.33 / 0.484; reference 0.208
- Breaks it most: Nobody Wants You (51% of consecutive actions change verb), The Fall (43%), Shred (42%).
- Reading: 23% (6-37%); bar to bar 23% (4-33%).
- Enforced: `tools/feel_check.py` 'verb changes bar to bar %'; `tools/chart_patterns.py` `signature` 'verb changes %'

**R115** · CANNOT · Decide what leads each passage (4-16 bars); write LEAD, CELL (one or two bars), one AXIS it grows on and ENDING above it; state the cell and repeat its rhythm before changing it
- Not measured: the rule speaks of figures, phrases or feel that the event data does not label (needs a figure parser or a headset).
- Enforced: not enforced (written in the docs only)

**R116** · RANGE · Each reference level is built of one- or two-bar cells played three to eight times; a figure that recurs three bars or more is played however quiet
- Derived from the built-in charts by the repo's own tools (music_to_chart.md and the feel and flow references): descriptive by construction, not re-measured.
- Enforced: `tools/feel_check.py` 'bars in a repeated cell %'

**R117** · CANNOT · Close each section with the same gesture, grown by one thing each time it returns; when a figure returns, keep its rhythm and change the verb
- Not measured: the rule speaks of figures, phrases or feel that the event data does not label (needs a figure parser or a headset).
- Enforced: not enforced (written in the docs only)

**R119** · CANNOT · Neighbouring passages differ in verb or rate, with at least one real valley
- Not measured: the rule speaks of figures, phrases or feel that the event data does not label (needs a figure parser or a headset).
- Enforced: not enforced (written in the docs only)

**R130** · HOLDS · Bar-to-bar density spread (coefficient of variation): reference levels 0.64, ours 0.49 (ours simmer)
- Measure: coefficient of variation of actions per bar
- Built-in (min / p10 / median / p90 / max; reference median): bar density cv: 0.397 / 0.463 / 0.731 / 1.018 / 1.275; reference 0.651
- Reading: Median 0.73 (0.46-1.02).
- Enforced: `tools/feel_check.py` 'bar density spread'

**R131** · CANNOT · A song without quiet bars needs the chart to make them: an empty bar at a section turn
- Not measured: the rule speaks of figures, phrases or feel that the event data does not label (needs a figure parser or a headset).
- Enforced: not enforced (written in the docs only)

**R137** · RANGE · Flow metrics: density, rest bars, height, aim swing, hand-offs beside built-in p10/median/p90; outside the range is unusual, not wrong
- Derived from the built-in charts by the repo's own tools (music_to_chart.md and the feel and flow references): descriptive by construction, not re-measured.
- Enforced: `tools/flow_metrics.py` `metrics`; `tools/official_study/flow_reference.json`

**R139** · RANGE · Identity axes ranges (built-in p10-p90): strikes/min 0-9, leans/min 2.5-22, squats/min 0-8, Near 2-42%, Far 0-19%, raised 15-37%, Tough 9-32%, heavy 2-18%, pop-in 3-59%, rest bars 9-32%, enemies/min 56-82
- Derived from the built-in charts by the repo's own tools (music_to_chart.md and the feel and flow references): descriptive by construction, not re-measured.
- Enforced: `tools/chart_patterns.py` `signature`, IDENTITY_KEYS

**R140** · HOLDS · Sequences: built-in use 8-19 per chart (median 12); ours 4-6
- Measure: distinct sequences a level
- Built-in (min / p10 / median / p90 / max; reference median): sequences: 5 / 8.2 / 12 / 18.8 / 23; reference 11.5
- Most sequences: Kicking Up Dirt and My Mind (23 each), Destiny Is Calling (21).
- Reading: 12 (8-19).
- Enforced: `tools/chart_patterns.py` `signature` 'sequences used'

**R146** · CANNOT · Easier difficulties: Normal keeps 82% of cue moments, Easy 69%; every guard, wall/heavy moment, first cue of each section and last cue stay; obstacles stay; one heavy in two (Normal) or three in four (Easy) becomes Tough
- Not measured: the rule speaks of figures, phrases or feel that the event data does not label (needs a figure parser or a headset).
- Enforced: `gunkata/chartkit.py` `EASIER`, Chart.thinned; `tests/test_easier.py`

**R228** · CANNOT · The hotel's numbers are not targets for every level (26 strikes/min, verb change on half of actions, ≤ 9 shots without a strike or dodge); concentration (54% strikes in runs of 4+) was what it had
- Not measured: the rule speaks of figures, phrases or feel that the event data does not label (needs a figure parser or a headset).
- Enforced: `tools/chart_patterns.py` `texture` 'strikes in runs of 4+ %'

**S001** · RANGE · A small vocabulary: 6-13 named figures, each stated 2-19 times
- Measure: the study's reading of the figures of all 43
- Reading: From the study's reading of the figures of all 43 levels; not re-measured.
- Enforced: not enforced (from the study's notes, not in the repo)

**S003** · RANGE · Weight is a role; never a random 1/2/4 mix; the first heavy comes alone
- Measure: groups on one beat with mixed hit counts; first 2±hit enemy with no other enemy within 1 beat
- Built-in (min / p10 / median / p90 / max; reference median):
  - groups mixed tier share: 0 / 0.006 / 0.167 / 0.429 / 0.731; reference 0.14
  - first heavy alone: 0 / 0 / 1 / 1 / 1; reference 1
- Breaks it most: Letting Go (73% of groups mixed), Embers (73%), Nobody Wants You (44%).
- Reading: Mixed-weight groups 17% (1-43%). The first heavy comes alone in 63% of levels (reference levels 67%).
- Corrected: Mixed groups under ~40%; first heavy alone as a strong habit, not a law.
- Enforced: not enforced (from the study's notes, not in the repo)

**S004** · RANGE · A gentle opening: one target or formation at a time, harmless, late-firing
- Measure: first 8 active bars: most enemies due together; share firing by their beat
- Built-in (min / p10 / median / p90 / max; reference median):
  - opening max together: 1 / 1 / 2 / 4 / 13; reference 2
  - opening firing share: 0 / 0 / 0.111 / 0.561 / 0.762; reference 0.254
- Reading: Most enemies due together in the first 8 bars: 2 (1-4; The High Priestess 13). Share firing by their beat: 11% (0-56%).
- Enforced: not enforced (from the study's notes, not in the repo)

**S005** · RANGE · All three verbs in one bar only inside a fixed cell or at the climax
- Measure: bars with a shot, a punch and a dodge (body-model)
- Built-in (min / p10 / median / p90 / max; reference median): bar all three: 0 / 0 / 0.01 / 0.078 / 0.21; reference 0.041
- Reading: 1% of bars (0-8%; Nobody Wants You 21%).
- Enforced: not enforced (from the study's notes, not in the repo)

**S008** · CANNOT · A group on one beat is one shape (row, column, tower, V, block, fan)
- Evidence only from the study's reading of figures by eye.
- Enforced: not enforced (from the study's notes, not in the repo)

**S009** · NOT SUPPORTED · Rest is placed at seams; 6-30% of bars without a boss
- Measure: bars without enemy; bars before a section start with no enemy or obstacle against any bar
- Built-in (min / p10 / median / p90 / max; reference median):
  - rest bar share: 0.037 / 0.089 / 0.192 / 0.311 / 0.564; reference 0.145
  - bar before section empty: 0 / 0.035 / 0.136 / 0.302 / 0.412; reference 0.136
  - any bar empty: 0.01 / 0.042 / 0.121 / 0.206 / 0.479; reference 0.093
- Reading: Share holds (19%, 9-31%). Seams: the bar before a section is empty 14% against 12% for any bar: no relationship.
- Corrected: Keep 9-31% rest bars; drop "at seams".
- Enforced: not enforced (from the study's notes, not in the repo)

**S010** · CANNOT · The figure changes where the music changes
- Not measured: needs figure parsing.
- Enforced: not enforced (from the study's notes, not in the repo)

**S011** · HOLDS · The ending is deliberate; empty fade
- Measure: time and bars after the last event
- Built-in (min / p10 / median / p90 / max; reference median):
  - tail (s): 1.6 / 3.858 / 7.008 / 12.3 / 26.1; reference 6.751
  - bars after last event: 0 / 2 / 4 / 7 / 15; reference 4
- Reading: 7 s, 4 bars (2-7).
- Enforced: not enforced (from the study's notes, not in the repo)

**S012** · HOLDS · Bounds: enemies 39-115 a minute, obstacles 0-41, in-reach enemies 0-25
- Measure: over the active span
- Built-in (min / p10 / median / p90 / max; reference median):
  - enemies a minute: 44.1 / 56.2 / 70.9 / 81.8 / 115; reference 59.2
  - dodges a minute: 0 / 3.193 / 12.4 / 29.8 / 42; reference 20.8
  - punch a minute: 3.384 / 5.712 / 10.4 / 18.3 / 28.1; reference 11.8
- Most obstacles a minute: Arbiter (42), Lilith (41), Pretty Waste (36).
- Reading: Enemies 44-115; obstacle rows 0-42; body-model punches 3-28.
- Enforced: not enforced (from the study's notes, not in the repo)

**S013** · TOO STRICT · Peak on the last loud return, 70-90% through
- Measure: position of the busiest 8 bars
- Built-in (min / p10 / median / p90 / max; reference median):
  - peak density pos: 0.114 / 0.336 / 0.651 / 0.933 / 0.967; reference 0.713
  - peak in 70-90: 0 / 0 / 0 / 1 / 1; reference 0
- Reading: 33% of levels peak 70-90% of the way through (reference levels 42%); median 65%, 10th percentile 34%.
- Corrected: The peak may come anywhere from a third of the way on; a late peak is one style.
- Enforced: not enforced (from the study's notes, not in the repo)

**S014** · CANNOT · State each cell twice before varying it; ladder one axis
- Not measured: needs figure parsing. feel_check reports 40-47% repeats (R114).
- Enforced: not enforced (from the study's notes, not in the repo)

**S016** · HOLDS · No idle stretch over ~8 s outside designed rests
- Measure: gaps over 8 s between actions
- Built-in (min / p10 / median / p90 / max; reference median):
  - gaps over 8s: 0 / 0 / 0 / 1.8 / 4; reference 0
  - gap max (s): 3.5 / 4.489 / 6.4 / 15.9 / 17.3; reference 7.673
- Breaks it most: The Heat Seeker (4 gaps over 8 s), Majesty (3), Say Mas (2).
- Reading: 0 in the median level (max 4); longest gap 6.4 s median.
- Enforced: not enforced (from the study's notes, not in the repo)

**S018** · HOLDS · Never many enemies and many dodges in one bar
- Measure: bars with ≥ 3 obstacle rows and ≥ 4 enemies
- Built-in (min / p10 / median / p90 / max; reference median): bars 3dodges 4enemies: 0 / 0 / 0 / 1 / 6; reference 0
- Breaks it most: Arbiter (6 such bars), Majesty (4), Death (3).
- Reading: 0 in the median level; at most 6.
- Enforced: not enforced (from the study's notes, not in the repo)

**S020** · HOLDS · No one-side hold with only shooting over ~8 beats
- Measure: body-model leans held ≥ 8 beats with no punch inside
- Built-in (min / p10 / median / p90 / max; reference median): one side hold 8beats shoot only: 0 / 0 / 0 / 0 / 18; reference 0
- Reading: None in 41 levels; The Heat Seeker (18 times) and Destiny Is Calling (4) do it.
- Enforced: not enforced (from the study's notes, not in the repo)

**S021** · NOT SUPPORTED · Heavies alone; a heavy crowd only as a set piece
- Measure: heavies with no other enemy within a beat; 4-hits with others within 0.6 s
- Built-in (min / p10 / median / p90 / max; reference median):
  - heavy alone 1beat: 0.011 / 0.071 / 0.281 / 0.5 / 0.875; reference 0.345
  - any alone 1beat: 0.025 / 0.049 / 0.2 / 0.303 / 0.439; reference 0.264
  - four hit with others 0.6: 0 / 0.125 / 0.5 / 0.938 / 1; reference 0.5
- Reading: 28% alone against 20% for any enemy; half of 4-hits have company within 0.6 s.
- Enforced: the Ringfall design composer (not yet in the repo)

**S022** · HOLDS · Punch runs of 2-4 then air
- Measure: body-model punch runs
- Built-in (min / p10 / median / p90 / max; reference median):
  - punch run share 1-3: 0.3 / 0.63 / 0.952 / 1 / 1; reference 0.973
  - air after run4 beats median: 0.32 / 0.714 / 2.142 / 6.624 / 53; reference 2
- Reading: 95% of runs 1-3; about 2 beats of air after runs of 4+.
- Enforced: not enforced (from the study's notes, not in the repo)

**S062** · TOO STRICT · A section opens with someone on screen
- Measure: section starts (music segments) with an enemy visible within 0.5 s and due after it
- Built-in (min / p10 / median / p90 / max; reference median): section opens with enemy share: 0.471 / 0.604 / 0.714 / 0.864 / 0.959; reference 0.769
- Reading: 71% median (47-96%); reference levels 77%.
- Corrected: Most sections (about 3 in 4), not every one.
- Enforced: the Ringfall design composer (not yet in the repo); the Ringfall gates (not yet in the repo)

**S081** · RANGE · Escalate on one axis; never a random tier mix
- Measure: as S003
- Built-in (min / p10 / median / p90 / max; reference median): groups mixed tier share: 0 / 0.006 / 0.167 / 0.429 / 0.731; reference 0.14
- Reading: Mixed-weight groups 17%.
- Enforced: not enforced (from the study's notes, not in the repo)

**S083** · HOLDS · Drop and stacking: do not stack many enemies with many dodges
- Measure: as S018
- Built-in (min / p10 / median / p90 / max; reference median): bars 3dodges 4enemies: 0 / 0 / 0 / 1 / 6; reference 0
- Reading: Rare.
- Enforced: not enforced (from the study's notes, not in the repo)

## 5. Body and feel

What the chart asks of the body: leans, punches, aim, rest. The body model's own assumptions are here too. 34 rules: RANGE 11, CANNOT 10, OWNER 6, HOLDS 4, TOO STRICT 2, NOT SUPPORTED 1.

**R018** · TOO STRICT · One side's share of leans, strikes or aim 40% to 60% once there are ten or more ('?' unbalanced line)
- Measure: share of leans (and of enemies, of punch targets) on the bigger side
- Built-in (min / p10 / median / p90 / max; reference median):
  - lean side max share: 0.5 / 0.507 / 0.635 / 0.832 / 1; reference 0.6
  - target side max share: 0.5 / 0.502 / 0.509 / 0.54 / 0.558; reference 0.509
  - punch side max share: 0.5 / 0.5 / 0.542 / 1 / 1; reference 0.558
- Breaks it most: Lilith puts 91% of its leans on one side, after the two levels that put every lean there.
- Reading: Enemies: 50-56% on the bigger side in every level (holds). Leans: median 64% on one side, 90th percentile 83%, reference levels 60%; the remix of Download the Future and The Heat Seeker put every lean on one side.
- Corrected: Aim/enemy balance 40-60% stays. Leans: flag only beyond 85% on one side.
- What it cost: Forced mirrored lean runs; a passage that leans one way for its whole length (as many built-in levels do) printed a "?".
- Enforced: `gunkata/chartkit.py` `Chart.workout`

**R029** · RANGE · Give a long strike run two or three beats of air after it, then something easy (single shots near centre, not a wide wall)
- Measure: free beats after the last punch of a run of 4+ (body-model punches) before the next action
- Built-in (min / p10 / median / p90 / max; reference median):
  - air after run4 beats median: 0.32 / 0.714 / 2.142 / 6.624 / 53; reference 2
  - air after run4 under2 share: 0 / 0 / 0.375 / 1 / 1; reference 0.375
- Reading: Median 2.1 beats; 37% of such runs get under 2 beats.
- Corrected: About 2 beats; less is normal.
- Enforced: not enforced (written in the docs only)

**R083** · RANGE · Aim moves a little: stay 30%, neighbour column 35%, cross 25%, jump further 9%; sweeps rarely past four enemies
- Measure: consecutive shots ≤ 2 beats apart: same column/height; neighbour column; across the centre
- Built-in (min / p10 / median / p90 / max; reference median):
  - aim stays: 0.013 / 0.081 / 0.141 / 0.384 / 0.513; reference 0.148
  - aim neighbour: 0.012 / 0.302 / 0.367 / 0.466 / 0.529; reference 0.359
  - aim crosses: 0.034 / 0.138 / 0.246 / 0.405 / 0.544; reference 0.277
- Reading: Stay 14% (8-38%), neighbour 37%, cross 25% (14-41%). The "stay 30%" figure is high for most levels.
- Enforced: not enforced (written in the docs only)

**R095** · RANGE · The verb is the spine, not all of it: hand strikes to shots 25-55% (built-in melee median 29%, 16-54%); a bare run of 8+ strikes once or twice a level
- Measure: chart_patterns definition: strike moments with a shot moment within 2.01 beats before or after; bare runs of ≥ 8 strikes
- Built-in (min / p10 / median / p90 / max; reference median):
  - handed to shot (15 guard levels): 0.078 / 0.177 / 0.3 / 0.815 / 1; reference 0.243
  - bare runs ≥ 8: 0 / 0 / 0 / 0 / 4; reference 0
- Reading: Guard levels: handed to a shot 30% median (18-82%). Bare runs of 8 or more: none in 39 levels; Majesty has 4, Say Mas and Shred one each.
- Corrected: Handed to shots 15-85%; a bare run of 8 or more is an identity choice (Majesty's), not a target for every level.
- Enforced: `tools/chart_patterns.py` `feel` 'strikes handed to a shot %'; `tools/flow_metrics.py` 'strikes handed to a shot %' (group-based)

**R096** · RANGE · Keep a one-beat pulse in the loud bars: within 4 dB of the loudest, 30-50% of gaps one beat, no more than half two beats or longer; flurries 5-15% half-beat steps where there is a reason
- Measure: gaps between moments in bars within 4 dB of the loudest
- Built-in (min / p10 / median / p90 / max; reference median):
  - loud one beat: 0 / 0.191 / 0.416 / 0.576 / 0.833; reference 0.405
  - loud two plus: 0.125 / 0.256 / 0.434 / 0.661 / 1; reference 0.416
  - loud half: 0 / 0 / 0.069 / 0.277 / 0.495; reference 0.135
- Highest: RU Afraid (50% half-beat gaps in its loud bars), Lilith (38%).
- Reading: One-beat 42% (19-58%); two or more 43% (26-66%); half-beat 7% (0-28%).
- Corrected: One-beat 20-60%; two-plus up to ~65%.
- Enforced: not enforced (written in the docs only)

**R097** · TOO STRICT · Feel targets before a playtest: one-beat steps ≥ 30%, two-beat steps < 35%, aim crossing centre < 35%, aim stays ≥ 10%, enemies off the grid ≥ 40%, trigger pulls ≥ 75/min unless melee
- Measure: chart_patterns feel numbers on the built-in events
- Built-in (min / p10 / median / p90 / max; reference median):
  - one beat steps: 0.159 / 0.219 / 0.405 / 0.546 / 0.686; reference 0.387
  - two beat steps: 0.038 / 0.075 / 0.213 / 0.34 / 0.571; reference 0.258
  - aim crosses: 0.034 / 0.138 / 0.246 / 0.405 / 0.544; reference 0.277
  - aim stays: 0.013 / 0.081 / 0.141 / 0.384 / 0.513; reference 0.148
  - off grid x/height: 0.085 / 0.174 / 0.412 / 0.725 / 0.907; reference 0.285
- Highest off the grid: My Mind (91% of enemies), The Other Son of Odin (78%), Destiny Is Calling (78%).
- Reading: One-beat steps 40% (22-55%): holds. Two-beat 21% (8-34%): holds. Crossing 25%: holds. Aim stays 14% (10th percentile 8%): borderline. Enemies off the x/height grid: 41% median, but 28% in the reference levels.
- Corrected: Off the grid 15-45% (reference levels ~28%); stays ≥ 8%. The others stand.
- What it cost: The ≥ 40% off-grid target pushed enemies off the lanes into scattered offsets: what the project's owner heard as "random placement".
- Enforced: `tools/chart_patterns.py` `feel` (FEEL_LEGEND); `tools/official_study/feel_reference.json`

**R101** · CANNOT · Let the aim travel: hold a spot for two or three shots or step to the neighbour; cross the body on purpose
- Not measured: the rule speaks of figures, phrases or feel that the event data does not label (needs a figure parser or a headset).
- Enforced: not enforced (written in the docs only)

**R106** · RANGE · Strike budget per level, not per bar: a melee level 8-17 strikes a minute in runs; a shooting/dodge level one or two strike passages or none; about 0.3-0.45 strikes a bar
- Measure: body-model punches a minute; guards a minute in guard levels
- Built-in (min / p10 / median / p90 / max; reference median):
  - punches a minute (body model): 3.384 / 5.712 / 10.4 / 18.3 / 28.1; reference 11.8
  - strikes a minute (15 guard levels): 3.931 / 4.271 / 7.91 / 11.3 / 16.8; reference 8.175
- Highest (body model): The High Priestess (28 punches a minute), Nobody Wants You (26), Arbiter (21).
- Reading: Punches 10.4/min (5.7-18.3), reference levels 11.8; guards 7.9/min in guard levels (4-17).
- Enforced: not enforced (written in the docs only)

**R110** · OWNER (rule from play) · Keep the body working: on a rechart, strikes, leans and squats a minute together must not fall unless the level's identity names the trade.
- Where the built-in levels differ: A rule about revising our own charts; the built-in levels have no counterpart to measure.
- Enforced: `tests/test_level_halo.py` (example)

**R111** · OWNER (rule from play) · Strikes go into runs and blocks; they are not deleted.
- Where the built-in levels differ: In the built-in levels 95% of punch runs are 1-3 long; strikes there are short runs, not scattered singles.
- Enforced: not enforced (written in the docs only)

**R112** · OWNER (rule from play) · Under the single pistol there is one striking hand: vary a run by side, width and the direction the targets come from, not by hand order.
- Where the built-in levels differ: Built-in charts were written for two guns, so their runs alternate hands.
- Enforced: not enforced (written in the docs only)

**R118** · CANNOT · Make the moves big and continuous: dodges in chains or a steady two-beat alternation, columns 2 and 3, centre pillars and gates, wide guards, runners
- Not measured: the rule speaks of figures, phrases or feel that the event data does not label (needs a figure parser or a headset).
- Enforced: `tools/feel_check.py` 'dodges in chains %'

**R120** · HOLDS · Shooting carries a chart; the body is concentrated: about half of bars shooting only; the busiest quarter of bars holds 77% (reference levels) to 97% of body moves; plan a few passages of chained big movement
- Measure: bars with shots only; share of body moves in the busiest quarter of bars
- Built-in (min / p10 / median / p90 / max; reference median):
  - shooting only bars: 0.299 / 0.375 / 0.586 / 0.787 / 0.891; reference 0.477
  - body top quarter share: 0.482 / 0.796 / 1 / 1 / 1; reference 0.848
- Reading: Shooting-only bars 59% (reference levels 48%); busiest quarter holds 100% (reference levels 85%).
- Enforced: not enforced (written in the docs only)

**R121** · NOT SUPPORTED · The arc decides where the body works, not the loudness (the reference levels rest the body in loud bars and work it in drumless ones)
- Measure: body moves per quiet bar over per loud bar (feel_check bands)
- Built-in (min / p10 / median / p90 / max; reference median): ratio: 0 / 0 / 0.498 / 2.167 / 403; reference 0.179
- Reading: The reference levels put 0.18 times as many body moves in a quiet bar as in a loud one: they rest the body in quiet bars, not in loud ones.
- Enforced: not enforced (written in the docs only)

**R122** · HOLDS · Strike runs are short: one to three, sometimes four to six, then a bar or more of shooting or air; seven of twelve rated charts have no strikes
- Measure: body-model punch runs (≤ 4 beats apart), length
- Built-in (min / p10 / median / p90 / max; reference median):
  - punch run share 1-3: 0.3 / 0.63 / 0.952 / 1 / 1; reference 0.973
  - punch run max: 1 / 2 / 4 / 10 / 18; reference 3.5
- Next longest runs after Shred: Majesty and The High Priestess (14 each).
- Reading: 95% of runs are 1-3 long; the longest is 18, in Shred.
- Enforced: not enforced (written in the docs only)

**R124** · RANGE · Fuller moves: aim for 10-20% compound dodge moments (a pillar and a bar, two pillars, centre pillar with a gate) and a quarter or more of dodges carrying a target
- Measure: compound rows (2+ pillars, gate, pillar+bar); rows with an enemy due on them
- Built-in (min / p10 / median / p90 / max; reference median):
  - compound rows: 0 / 0 / 0.126 / 0.489 / 0.778; reference 0.156
  - rows carrying enemy: 0 / 0 / 0.164 / 0.321 / 0.889; reference 0.259
- Highest: Download the Future (78% compound rows), Lilith (73%), Death (70%).
- Reading: Compound 13% (0-49%), reference levels 16%; carrying 16%, reference levels 26%.
- Enforced: `tools/feel_check.py` 'compound dodges %', 'dodges carrying an enemy %'

**R125** · RANGE · Two verbs on one moment (a target on a dodge, a duck under a shot): reference levels 9%, ours 2%
- Measure: eighth-beat moments with more than one verb
- Built-in (min / p10 / median / p90 / max; reference median): two verbs one moment: 0 / 0 / 0.035 / 0.1 / 0.114; reference 0.071
- Reading: Median 3.5%; reference levels 7%.
- Enforced: `tools/feel_check.py` 'two verbs on one moment %'

**R126** · RANGE · The shot after a lean on the body's side, centre or across in about equal parts (reference levels 35 / 27 / 38%)
- Measure: shots due 0-1.05 beats after a single-side lean row: body side / centre / across
- Built-in (min / p10 / median / p90 / max; reference median):
  - body side: 0 / 0 / 0.411 / 0.764 / 1; reference 0.4
  - centre: 0 / 0 / 0.242 / 1 / 1; reference 0.211
  - across: 0 / 0 / 0.213 / 0.531 / 0.667; reference 0.286
- Reading: Body side 41%, centre 24%, across 21% (medians): body side leads; not equal thirds.
- Enforced: `tools/feel_check.py` 'lean-shots on the body side %','lean-shots across the body %'

**R128** · RANGE · Rest the body in the quiet, work it in the loud: body moves in quiet bars (-8 dB or quieter) a third of those in loud bars (above -3 dB) or fewer; reference levels 1.11 a loud bar, 0.33 a quiet bar
- Measure: body moves (rows + guards) per bar at ≤ -8 dB over per bar at > -3 dB
- Built-in (min / p10 / median / p90 / max; reference median): ratio: 0 / 0 / 0.498 / 2.167 / 403; reference 0.179
- Breaks it most: Well Wasted (403, with almost no body moves in its loud bars), Death (4.1), Work (2.7).
- Reading: All 43: median 0.50 (0-2.2); reference levels 0.18. Holds for the reference levels.
- Corrected: Quiet/loud ≤ 1/3 is the reference levels' habit; the all-43 range runs to 1.
- Enforced: `tools/feel_check.py` 'body moves per loud bar','body moves per quiet bar'

**R129** · HOLDS · One gap of two seconds or more in ten (breaths); whole bars of air after peaks
- Measure: gaps of 2 s or more among moment gaps
- Built-in (min / p10 / median / p90 / max; reference median): gaps ≥ 2s share: 0.027 / 0.042 / 0.105 / 0.208 / 0.358; reference 0.096
- Reading: Median 10.5% (4-21%).
- Enforced: `tools/feel_check.py` 'gaps of 2 s or more %'

**R135** · CANNOT · A slow song is a budget for compound moves; a fast one takes body moves every two beats and leaves subdivisions to the aim
- Not measured: the rule speaks of figures, phrases or feel that the event data does not label (needs a figure parser or a headset).
- Enforced: not enforced (written in the docs only)

**R136** · CANNOT · Workout summary: squats/min, leans/min, strikes per hand, longest run of squats, shots above head height, spells of work and rests over 2 s
- Not measured: the rule speaks of figures, phrases or feel that the event data does not label (needs a figure parser or a headset).
- Enforced: `gunkata/chartkit.py` `Chart.workout`

**R224** · CANNOT · A punch passage keeps the pulse by adding a shot or a Tough on the beats between its guards, not by spacing guards further apart
- Not measured: the rule speaks of figures, phrases or feel that the event data does not label (needs a figure parser or a headset).
- Enforced: not enforced (written in the docs only)

**R225** · CANNOT · Where to find more strikes: the empty beat of a sweep before its strikes, the snare between pop-ins and the answering Tough, the last kick before drums drop, extra hits of a stutter; a raised shooter out wide does not crowd a strike, a floor one does
- Not measured: the rule speaks of figures, phrases or feel that the event data does not label (needs a figure parser or a headset).
- Enforced: `gunkata/chartkit.py` `Chart._crowding` (raised exempt)

**S023** · OWNER (rule from play) · Every punch is thrown by the gun hand; there is no left-right hand alternation to write. Alternate sides, not hands.
- Where the built-in levels differ: Built-in charts were written for two guns.
- Enforced: not yet enforced in the repo

**S050** · CANNOT · Reach: a whip lands 0.3-1.5 m ahead, 0.40 m sideways from the shoulder (plus lean)
- Measure: body physiology; built-in punched targets for reference
- Built-in (min / p10 / median / p90 / max; reference median):
  - punched |x| ≤ 0.5 m share: 0.75 / 0.85 / 1 / 1 / 1; reference 1
  - punched ahead median: 0.51 / 1 / 4.645 / 11.5 / 12.7; reference 4.162
- Reading: Built-in punched targets are due within 0.5 m of the centre line (100% in the median level) and 4.6 m ahead at their beat. The project's owner found the model's reach too generous in a headset session; no data here can set it.
- Enforced: the study's body model (not yet in the repo)

**S051** · HOLDS · Head speed 1.5 m/s, shortest move 0.15 s; RUSHED = below the first-party 2nd percentile of slack
- Measure: body-model rushed leans
- Built-in (min / p10 / median / p90 / max; reference median): lean rushed share: 0 / 0 / 0 / 0.036 / 0.167; reference 0
- Reading: By construction about 2% of built-in leans are rushed (median 0%, at most 17%, in My Mind).
- Enforced: the study's body model (not yet in the repo)

**S052** · CANNOT · Lean: ≥ 0.12 m of head travel counts; LEAN_MAX 0.75 m; LEAN_EASY 0.38 m
- Not measured: physiology. Assumed and judge-calibrated; cannot be checked on chart data.
- Enforced: the study's body model (not yet in the repo)

**S053** · CANNOT · Aim: 300°/s, 0.10 s settle, 0.12 s between pulls
- Not measured: physiology. Assumed.
- Enforced: the study's body model (not yet in the repo)

**S054** · CANNOT · Reload: 0.40 s and a free beat when a third of the magazine is left
- Measure: body-model reloads with no free beat
- Built-in (min / p10 / median / p90 / max; reference median): reloads no beat: 0 / 0 / 3 / 9 / 13; reference 1
- Reading: Built-in levels force 3 (0-9, max 13) reloads with no free beat: the free-beat assumption is stricter than the levels; the real reload time is not in the data.
- Enforced: the study's body model (not yet in the repo); the Ringfall gates (not yet in the repo)

**S056** · RANGE · Demand (bodies) above 2.6 = overload
- Measure: bodies demand max
- Built-in (min / p10 / median / p90 / max; reference median): demand max: 0.897 / 1.244 / 1.738 / 3.811 / 7.208; reference 1.574
- Highest: Death (7.2), Dark Skies (6.0), Uprising (5.6).
- Reading: Reference levels at most 2.51 by construction; all 43: median 1.7, up to 7.2 in Death.
- Enforced: the study's body model (not yet in the repo)

**S070** · OWNER (rule from play) · Single pistol in the right hand; the empty hand does nothing. Model the body and write the chart for that.
- Where the built-in levels differ: Built-in charts were written for two guns (later levels also for burst and dual weapons).
- Enforced: the study's body model (not yet in the repo)

**S071** · OWNER (rule from play) · Punch close enemies: chart Near enemies as punch targets.
- Built-in (min / p10 / median / p90 / max; reference median):
  - punch a minute: 3.384 / 5.712 / 10.4 / 18.3 / 28.1; reference 11.8
  - near range share: 0 / 0.016 / 0.129 / 0.422 / 0.652; reference 0.329
- Where the built-in levels differ: Near enemies are 13% of the median level (reference levels 33%); 10.4 punches a minute (reference levels 11.8).
- Enforced: not yet enforced in the repo

**S084** · RANGE · Rest the body in quiet bars (a later note overturned this)
- Measure: as R128
- Built-in (min / p10 / median / p90 / max; reference median): ratio: 0 / 0 / 0.498 / 2.167 / 403; reference 0.179
- Reading: The reference levels do rest the body in quiet bars (0.18 times the loud-bar rate). A later note that reversed this is right only for figures that repeat for three bars or more.
- Enforced: not enforced (from the study's notes, not in the repo)

## 6. Music

What the chart owes the music: loudness, drums, drops, the ending. 33 rules: RANGE 15, HOLDS 6, NOT SUPPORTED 5, CANNOT 4, TOO STRICT 1, TOO LOOSE 1, OWNER 1.

**R019** · RANGE · A strike on a drum: within 0.07 s of a sixteenth step whose kick/snare strength ≥ 0.3; a shot on a drum or a note (≥ 0.3); move every one that is not
- Measure: punch targets due within 0.06 s of a kick/snare ≥ 0.3; shots on any instrument ≥ 0.3 (the study's music map)
- Built-in (min / p10 / median / p90 / max; reference median):
  - punch target due on drum: 0.386 / 0.462 / 0.778 / 0.926 / 1; reference 0.784
  - shot on drum or note: 0.56 / 0.651 / 0.846 / 0.93 / 0.971; reference 0.737
- Reading: Punch targets 78% median (10th pct 46%); shots 85% (65-93%). Built-in levels leave a fifth off the drums by this map.
- Corrected: Strikes: 70% or more on a drum; shots: 75% or more on a drum or note. Report the rest; do not "move every one".
- Enforced: `gunkata/chartkit.py` `Chart.against`; `gunkata/autochart.py` `DRUM=.4`,NOTE=.3

**R030** · HOLDS · A punch run is a rhythmic cell on the drums: one to three gaps the drums play, repeated, change pace at most once, end on a cadence; no 1.5-beat runs (unless dotted quarters) and no wandering gaps
- Measure: guard gaps (and body-model punch gaps inside runs) of 1.5 beats
- Built-in (min / p10 / median / p90 / max; reference median):
  - guard gaps 1.5beat share: 0 / 0 / 0 / 0 / 0.069; reference 0
  - punch gap in run 1.5beat share: 0 / 0 / 0 / 0.129 / 0.429; reference 0
- Breaks it most (body-model punch runs): Full Throttle (43% of gaps 1.5 beats), Arbiter (27%), The Other Son of Odin (18%).
- Reading: Guard gaps of 1.5 beats: at most 7% in any level (Good News). Body-model punch gaps of 1.5 beats inside runs: median 0, Full Throttle 43%.
- Enforced: not enforced (written in the docs only)

**R059** · RANGE · Density follows loudness: enemies per bar 0.3 (<-18 dB), 0.7 (-18..-14), 1.0 (-14..-10), 1.5 (-10..-7), 1.9 (-7..-4), 2.4 (-4..-2), 2.7 (>-2); rest-bar share 88/63/49/34/26/18/18%
- Measure: Spearman of actions per bar against bar loudness; quiet third over loud third
- Built-in (min / p10 / median / p90 / max; reference median):
  - rho density loudness: -0.051 / 0.018 / 0.214 / 0.494 / 0.652; reference 0.269
  - quiet over loud: 0.296 / 0.452 / 0.739 / 1.027 / 1.233; reference 0.644
- Breaks it most: Well Wasted (1.23 times as dense in quiet bars as in loud ones), Dark Skies (1.15), Pretty Waste (1.06).
- Reading: rho median 0.21 (0.02-0.49); quiet bars carry 74% of loud density. A weak link.
- Enforced: `gunkata/autochart.py` `LEVEL_CURVE`, REST_BY_LEVEL, set_budget

**R060** · RANGE · A bar with no kick runs at 0.47 of the song's density (54% rests)
- Measure: bars where the kick stops
- Built-in (min / p10 / median / p90 / max; reference median): stop bar empty: 0 / 0 / 0.4 / 1 / 1; reference 0.333
- Reading: See R065.
- Enforced: not enforced (written in the docs only)

**R061** · RANGE · Footwork does not follow loudness: dodges and strikes 0.4-0.55 a bar at every level; place by section and phrase
- Measure: obstacle rows + guards per active bar
- Built-in (min / p10 / median / p90 / max; reference median): footwork per bar: 0 / 0.154 / 0.45 / 1.038 / 1.608; reference 0.796
- Highest: Majesty (1.6 dodges and strikes a bar), Pretty Waste (1.3), Work (1.1).
- Reading: Median 0.45 (0.15-1.04); reference levels 0.80.
- Corrected: Reference levels work the body about 0.8 a bar; 0.4-0.55 is the all-43 median, not a target.
- Enforced: not enforced (written in the docs only)

**R062** · TOO STRICT · The bar before a big jump (≥ 6 dB) is empty (66%; 52% before any 3.5 dB jump); thinning starts three bars out (0.74, 0.62, 0.40 of mean, then 1.19 on the drop); obstacles alone are fine, a strike is not
- Measure: bars before a jump of ≥ 6 dB (and ≥ 3.5 dB) over the previous bar with no enemy; chance = any active bar empty
- Built-in (min / p10 / median / p90 / max; reference median):
  - before big empty: 0 / 0 / 0.5 / 1 / 1; reference 0.333
  - chance bar empty: 0.037 / 0.089 / 0.192 / 0.311 / 0.564; reference 0.145
  - before any empty: 0 / 0 / 0.367 / 0.833 / 1; reference 0.132
  - before big no obstacle either: 0 / 0 / 0 / 1 / 1; reference 0
- Reading: Before a big jump the bar is empty in 50% of cases (reference levels 33%) against 19% for any bar; the reference levels never leave it free of obstacles as well.
- Corrected: The bar before a big jump is thinner: at most one action, or a dodge with no enemy. Empty is one choice of several.
- What it cost: The autochart and the drop formula forced an empty bar before every jump, removing body work right before drops where the reference levels keep a dodge.
- Enforced: `gunkata/autochart.py` `set_budget`; `tests/test_autochart.py` `test_bar_before_a_big_jump_is_empty`

**R063** · HOLDS · No strike in the bar before a drop (0 of 28)
- Measure: guards in the bar before a ≥ 6 dB jump
- Built-in (min / p10 / median / p90 / max; reference median): strike before big: 0 / 0 / 0 / 0 / 1; reference 0
- Reading: At most one in any level (Ever Burning Flame and Kicking Up Dirt).
- Enforced: not enforced (written in the docs only)

**R064** · NOT SUPPORTED · The first cue of a jump is on its downbeat (53%); range changes on a jump bar 58%
- Measure: jump bars with an enemy due on beat 1; chance = any active bar
- Built-in (min / p10 / median / p90 / max; reference median):
  - cue on big downbeat: 0 / 0 / 0.333 / 1 / 1; reference 0.5
  - chance downbeat cue: 0.073 / 0.197 / 0.377 / 0.503 / 0.691; reference 0.303
- Reading: 33% median against 38% for any bar: no relationship.
- Enforced: `tests/test_autochart.py` `test_bar_before_a_big_jump_is_empty`

**R065** · RANGE · When the drums drop out, rest about half the time, otherwise half density, for that bar and the next
- Measure: bars where the kick stops (kick in the bar before, none in this one) with no enemy
- Built-in (min / p10 / median / p90 / max; reference median):
  - stop bar empty: 0 / 0 / 0.4 / 1 / 1; reference 0.333
  - chance bar empty: 0.037 / 0.089 / 0.192 / 0.311 / 0.564; reference 0.145
- Reading: 40% median against 19% chance: about twice as likely to rest.
- Enforced: `gunkata/autochart.py` `set_budget`

**R066** · HOLDS · No duck in a bar where the drums stop (0 of 48)
- Measure: ducks in a bar where the kick stops
- Built-in (min / p10 / median / p90 / max; reference median): duck in stop bar: 0 / 0 / 0 / 1 / 3; reference 0
- Reading: None in the median level; at most 3 (Pretty Waste).
- Enforced: not enforced (written in the docs only)

**R067** · HOLDS · No strikes in quiet bars (< -14 dB) (0 of 107) and few walls; a quiet passage is sparse pop-ins
- Measure: guards and body-model punches in bars quieter than -14 dB
- Built-in (min / p10 / median / p90 / max; reference median):
  - guards in quiet: 0 / 0 / 0 / 0 / 1; reference 0
  - punches in quiet: 0 / 0 / 0 / 1 / 3; reference 0
- Reading: Guards in quiet bars: one in all 43 levels, in The Way Home. Body-model punches: at most 3 in a level (Kicking Up Dirt).
- Enforced: `gunkata/autochart.py` `put_guard` (level < -14 refused)

**R068** · CANNOT · The return of the kick is an ordinary re-entry: no more walls or heavies than elsewhere
- Not measured: the rule speaks of figures, phrases or feel that the event data does not label (needs a figure parser or a headset).
- Enforced: not enforced (written in the docs only)

**R069** · RANGE · Rest is phrasing: one bar in five has no enemy; most rests exactly one bar, on bar 2/4 of a 4-bar unit, often bar 8 of 8; a chart runs a median 40 s at most without a rest bar (65 s p90)
- Measure: active bars with no enemy; longest stretch without one
- Built-in (min / p10 / median / p90 / max; reference median):
  - rest bar share: 0.037 / 0.089 / 0.192 / 0.311 / 0.564; reference 0.145
  - longest s without rest: 16 / 23.7 / 43.5 / 77.2 / 106; reference 51.1
- Longest stretch without a rest bar: Embers (106 s), Nobody Wants You (84 s), Download the Future (83 s).
- Reading: Median 19% (9-31%); longest stretch median 44 s (24-77 s).
- Enforced: not enforced (written in the docs only)

**R071** · NOT SUPPORTED · Walls and heavies go on beat 1 or 5 of the eight-beat phrase (walls 28%/17%, heavies 23%/19% vs 12.5% chance)
- Measure: 4-hit enemies due on beat 1 or 5 of the 8-beat phrase (chance 25%)
- Built-in (min / p10 / median / p90 / max; reference median): heavy on 1or5: 0 / 0 / 0.182 / 0.423 / 0.636; reference 0.13
- Reading: Median 18%: below chance.
- Enforced: not enforced (written in the docs only)

**R075** · RANGE · Peaks arrive at once: no density ramp into or out of the busiest four bars; peak mid-song (median 50%), usually not the loudest passage
- Measure: position of the busiest 8 bars in the active span
- Built-in (min / p10 / median / p90 / max; reference median): peak density pos: 0.114 / 0.336 / 0.651 / 0.933 / 0.967; reference 0.713
- Reading: Median 65% (34-93%).
- Enforced: not enforced (written in the docs only)

**R076** · HOLDS · Open with about five enemies in sixteen beats (3 to 11), first at about three bars in (median 5.3 s); first eight bars at 0.67 of density
- Measure: enemies in the first 16 beats; time of the first cue
- Built-in (min / p10 / median / p90 / max; reference median):
  - first16beats enemies: 1 / 3 / 5 / 11 / 14; reference 5
  - first cue (s): 0 / 1.635 / 5.66 / 9.144 / 19.7; reference 6.622
- Breaks it most: Embers and The High Priestess (14 enemies each in the first sixteen beats), My Mind (11).
- Reading: 5 (3-11); first cue 5.7 s (1.6-9.1).
- Enforced: `gunkata/autochart.py` `set_budget`

**R077** · HOLDS · Stop charting several seconds before the audio ends (median 7.6 s; never in last 1.6 s), often on a lone heavy
- Measure: last event to end of audio
- Built-in (min / p10 / median / p90 / max; reference median): tail (s): 1.6 / 3.858 / 7.008 / 12.3 / 26.1; reference 6.751
- Reading: Median 7.0 s (3.9-12.3), never under 1.6 s.
- Enforced: `gunkata/autochart.py` `playable` (< duration-1.6), set_budget (last 6.5 s empty); `tests/test_autochart.py` `test_body_rules`

**R078** · RANGE · No strike before 6 s
- Measure: time of the first body-model punch
- Built-in (min / p10 / median / p90 / max; reference median): first punch (s): 4.223 / 5.105 / 12.7 / 26.7 / 99.7; reference 12.8
- Reading: Median 12.7 s; earliest 4.2 s (10th pct 5.1).
- Corrected: No strike before about 4 s.
- Enforced: `gunkata/autochart.py` `put_guard`; `tests/test_autochart.py` `test_body_rules`

**R086** · RANGE · Target numbers by tempo band (enemies/min ~63 to 155 BPM, 88 above; cue gaps ≤0.5 beat 34/11/5/2/0%; opposite leans one beat apart 89/55/29/0/0%)
- Derived from the built-in charts by the repo's own tools (music_to_chart.md and the feel and flow references): descriptive by construction, not re-measured.
- Enforced: `gunkata/autochart.py` `BANDS`

**R087** · RANGE · Strikes lean to the snare (61% have one underneath) and to beat 4 in a melee level; punch sequences go where the band plays without the singer and the kick is on every beat; dodges under a vocal line; call and response over a busy backbeat; gates in a build
- Derived from the built-in charts by the repo's own tools (music_to_chart.md and the feel and flow references): descriptive by construction, not re-measured.
- Enforced: not enforced (written in the docs only)

**R088** · RANGE · Snare fill, roll and half time get no special treatment in the built-in charts; a strike on each hit of a fill or each snare of half time is allowed only where a drum is under it and the bar is loud
- Derived from the built-in charts by the repo's own tools (music_to_chart.md and the feel and flow references): descriptive by construction, not re-measured.
- Enforced: not enforced (written in the docs only)

**R089** · NOT SUPPORTED · The biggest hit needs the silence before it and a cue on its downbeat; a set piece on it is a style choice
- Measure: as R062 and R064
- Built-in (min / p10 / median / p90 / max; reference median):
  - before big empty: 0 / 0 / 0.5 / 1 / 1; reference 0.333
  - cue on big downbeat: 0 / 0 / 0.333 / 1 / 1; reference 0.5
- Reading: Silence before: half of big jumps. Cue on the downbeat: no more than chance.
- Enforced: not enforced (written in the docs only)

**R090** · RANGE · Final hit: a heavy, a guard, one Normal or a wall, several seconds before the audio ends
- Measure: last enemy: 2+ hits or a guard; alone on its beat
- Built-in (min / p10 / median / p90 / max; reference median):
  - last is heavy or guard: 0 / 0 / 1 / 1 / 1; reference 1
  - last alone: 0 / 0 / 1 / 1 / 1; reference 1
- Reading: 29 of 43 levels end on a heavy or guard; 29 of 43 on a lone enemy.
- Enforced: not enforced (written in the docs only)

**R114** · RANGE · Repeat when the music repeats: when a bar's music repeats, the chart repeats its rhythm (built-in 40%, reference levels 47%)
- Derived from the built-in charts by the repo's own tools (music_to_chart.md and the feel and flow references): descriptive by construction, not re-measured.
- Enforced: `tools/feel_check.py` 'rhythm repeats with the music %'

**R132** · TOO LOOSE · Lock the body to what the drummer plays: dodges land on kick/snare/tom/cymbal hits at a lift of 1.16-1.35 over chance (reference levels 1.25)
- Measure: obstacle contacts on a kick/snare (16th steps, 0.06 s) over the same rate on every beat of the level
- Built-in (min / p10 / median / p90 / max; reference median):
  - dodge on drum: 0.044 / 0.337 / 0.67 / 0.939 / 1; reference 0.769
  - chance beat on drum: 0.004 / 0.399 / 0.661 / 0.848 / 0.947; reference 0.707
- Reading: Lift 1.14 median (0.68-1.65), reference levels 1.14: dodges land on the drums barely more often than any beat does. The 1.16-1.35 claim is high for this map.
- Corrected: Treat drum-locking of dodges as a weak preference (lift about 1.1); whole beats are the real habit (96.5%).
- Enforced: `tools/feel_check.py` 'dodges on a drum hit, lift' (45 ms window)

**R208** · CANNOT · Grid check: kick lands N ms after grid within 10 ms of zero and middle-half band M under 45 ms; fix offset/tempo/drift; find the real downbeat
- Not measured: the rule speaks of figures, phrases or feel that the event data does not label (needs a figure parser or a headset).
- Enforced: `tools/listen.py`

**S007** · RANGE · Quiet music changes the verb or thins; never a crowd
- Measure: actions per bar, quiet third over loud third
- Built-in (min / p10 / median / p90 / max; reference median): quiet over loud: 0.296 / 0.452 / 0.739 / 1.027 / 1.233; reference 0.644
- Reading: Quiet bars carry 74% (45-103%) of loud density.
- Enforced: not enforced (from the study's notes, not in the repo)

**S015** · NOT SUPPORTED · The bar before a new passage or drop is empty or one move
- Measure: bars before a section start with ≤ 1 action, against any bar
- Built-in (min / p10 / median / p90 / max; reference median):
  - bar before section ≤ 1: 0.056 / 0.117 / 0.286 / 0.477 / 0.714; reference 0.273
  - any bar ≤ 1: 0.067 / 0.152 / 0.283 / 0.421 / 0.607; reference 0.264
  - before big empty: 0 / 0 / 0.5 / 1 / 1; reference 0.333
- Reading: 29% against 28%: no relationship at sections; before ≥ 6 dB jumps, 50% empty (see R062).
- Enforced: not enforced (from the study's notes, not in the repo)

**S017** · NOT SUPPORTED · Drops land the downbeat on ONE body event or shape; density one to three bars later
- Measure: as R064
- Built-in (min / p10 / median / p90 / max; reference median): cue on big downbeat: 0 / 0 / 0.333 / 1 / 1; reference 0.5
- Reading: No more downbeat cues on jumps than on any bar.
- Enforced: not enforced (from the study's notes, not in the repo)

**S063** · OWNER (rule from play) · Every horn hit the ear follows, the biggest hit and the last kick get one answer and nothing else.
- Where the built-in levels differ: The built-in levels cannot be tested on this: their music maps carry no horn class, and the reference levels answer motifs at about chance.
- Enforced: the Ringfall design composer (not yet in the repo)

**S078** · CANNOT · A rest starts when the music is calm, not early
- Not measured: needs calm-onset detection.
- Enforced: not enforced (from the study's notes, not in the repo)

**S079** · CANNOT · Every big melodic hit the ear follows gets an answer
- Not measured: needs a hit map beyond drums.
- Enforced: not enforced (from the study's notes, not in the repo)

**S082** · RANGE · Treat Near enemies as body choreography on a kick or snare
- Measure: as R019
- Built-in (min / p10 / median / p90 / max; reference median): punch target due on drum: 0.386 / 0.462 / 0.778 / 0.926 / 1; reference 0.784
- Reading: 78% on a drum.
- Enforced: not enforced (from the study's notes, not in the repo)

## 7. Places and world

Set pieces, props round obstacles, raised enemies' footing, the route and its walls. Most of these could not be measured. 61 rules: CANNOT 44, HOLDS 6, TOO STRICT 6, NOT SUPPORTED 3, RANGE 2.

**R017** · HOLDS · A raised enemy's perch within 0.3 m sideways, 0.2 m in height and 0.6 m along the lane, else the build fails 'Enemies floating in mid-air' (unless token ends in !)
- Measure: raised enemies (feet > 0.5 m) with no surface under them at their beat
- Built-in (min / p10 / median / p90 / max; reference median): raised on nothing share: 0 / 0 / 0 / 0.016 / 0.197; reference 0
- Reading: Median 0%; Another Day and The Way Home leave 15-20% of their raised enemies over nothing.
- Enforced: `gunkata/chartkit.py` `Chart.floating`

**R020** · TOO STRICT · An enemy in view at its row's time and 0.5 s later, from both eyes, head and torso (sightlines MUST FIX hidden / partly hidden / floating)
- Measure: share of body points of each pop-in hidden from the eye when it appears, all 43; and all enemies hidden at appearance
- Reading: Pop-ins fully hidden when they appear: median 1.8%, reference levels 0% (the "hidden" MUST FIX holds). Half or more hidden: median 13%, reference levels 31%, up to 54% in Dark Skies: "partly hidden by scenery" at the row time is routine. All enemies hidden at appearance: 22-48% (reference levels 41%), mostly runners, which are already only a RUN-IN note.
- Corrected: At the row time keep MUST FIX only for "hidden" (all rays blocked) on a pop-in; "partly hidden by scenery" at the row time is an emergence: report it. At row + 0.5 s (the beat) both stay MUST FIX.
- What it cost: Pop-ins could not half-emerge from a doorway, window or parapet edge; the builder carved openings wider or moved them into the open.
- Enforced: `tools/check_sightlines.py` `check`, _judge (BODY_POINTS torso 1.04 head 1.64, IPD .064, later=.5, --lean 0.4)

**R023** · CANNOT · A prop on its obstacle before the player arrives: 4 s (on a set that cannot rise)
- Not measured: a property of our builder, the mod kit or the engine; it would need our checks run on the built-in geometry, or a headset look.
- Enforced: per-level tests only

**R032** · CANNOT · A guard's run must start in the open: no set piece in the lane ahead; look at a frame 1.5 s before the guard's cue
- Not measured: a property of our builder, the mod kit or the engine; it would need our checks run on the built-in geometry, or a headset look.
- Enforced: not enforced (written in the docs only)

**R053** · CANNOT · A side-entry runner starts 5 m beyond its spot, 1.25 s before its cue; in a walled space write column +/-2 as a pop-in, on a perch, or stage a door; corridors use side_entry=False
- Not measured: a property of our builder, the mod kit or the engine; it would need our checks run on the built-in geometry, or a headset look.
- Enforced: `tools/check_sightlines.py` `RUN-IN` line; `gunkata/chartkit.py` `Chart.foe` yaw

**R054** · RANGE · Walls more than 9 m from the lane are not seen; build streets with walls a little over 8 m and under 9 m out; fill within 9 m
- Measure: as R167
- Built-in (min / p10 / median / p90 / max; reference median): route wall within 9m share: 0.022 / 0.374 / 0.738 / 0.951 / 0.988; reference 0.768
- Reading: See R167.
- Enforced: not enforced (written in the docs only)

**R055** · CANNOT · A runner's whole run must be clear: MUST FIX 'runs through' when a body centre crosses scenery or sinks ≥ 0.12 m while seen; WARN grazes 0.05-0.12 m, foliage, feet, after its beat
- Not measured: a property of our builder, the mod kit or the engine; it would need our checks run on the built-in geometry, or a headset look.
- Enforced: `tools/check_paths.py` `DEEP=.12`, GRAZE=.05, VIEW_HALF_ANGLE=55, NEAREST=.5

**R056** · CANNOT · A rider at +/-4.5 m gallops 40 m along whatever stands at that distance: keep that strip clear or leave riders out
- Not measured: a property of our builder, the mod kit or the engine; it would need our checks run on the built-in geometry, or a headset look.
- Enforced: `tools/check_paths.py`

**R145** · CANNOT · :drop (__RobotLand) brings an enemy down from 4 m up: pair it with something overhead that opens
- Not measured: a property of our builder, the mod kit or the engine; it would need our checks run on the built-in geometry, or a headset look.
- Enforced: not enforced (written in the docs only)

**R147** · TOO STRICT · Fog is close: anything much past 15 m is lost; stage set pieces within about 14 m of the player, bring them in from behind or beside
- Measure: nearest point of each animated set piece's box to the player when its event fires
- Built-in (min / p10 / median / p90 / max; reference median):
  - setpiece nearest point within 14 share: 0 / 0.05 / 0.187 / 0.569 / 0.872; reference 0.562
  - setpiece nearest point median: 0 / 11.3 / 38 / 152 / 208; reference 9.421
- Reading: Reference levels: 56% of firings within 14 m (median 9.4 m); all 43: 19%. Many built-in moving parts fire far off.
- Weak measure: treat the numbers as rough.
- Corrected: Stage what the player must read within ~14 m; set pieces further out are normal scenery.
- Enforced: `tools/preview_scene.py` `FOG_DISTANCE=17.0`

**R148** · CANNOT · Nothing deeper than about 47 m along the line of sight is drawn; keep everything (riding sky objects included) within about 32 m
- Not measured: engine draw depth. An engine limit, not a habit; not testable on chart data.
- Enforced: `tools/check_world.py` depth MUST FIX (DRAW_DEPTH 47 m); `tools/preview_scene.py` `DRAW_DEPTH=47.0`; `gunkata/footholds.py` `DRAW=47`

**R149** · CANNOT · A sky object rides with the player, within ~32 m, wholly above the elevation the tallest scenery reaches (about 30° for 20 m scenery at 32 m); nothing low rides; size in angles
- Not measured: a property of our builder, the mod kit or the engine; it would need our checks run on the built-in geometry, or a headset look.
- Enforced: `tools/check_world.py` WARN rides (RIDE_MIN_SECONDS=2, RIDE_TOLERANCE=.5 m/s)

**R150** · CANNOT · A finale beyond the fog needs its last beat inside it (e.g. 17 m ahead)
- Not measured: a property of our builder, the mod kit or the engine; it would need our checks run on the built-in geometry, or a headset look.
- Enforced: not enforced (written in the docs only)

**R151** · CANNOT · A moving prop is on stage from when its culling range wakes: rest it far off to the side, jump it to start in the first step (0.01 s), send it back in the last; nothing parked in the lane
- Not measured: a property of our builder, the mod kit or the engine; it would need our checks run on the built-in geometry, or a headset look.
- Enforced: not enforced (written in the docs only)

**R152** · CANNOT · Wake a prop one to eight seconds before its cue; a part culled when its event fires never moves
- Not measured: a property of our builder, the mod kit or the engine; it would need our checks run on the built-in geometry, or a headset look.
- Enforced: not enforced (written in the docs only)

**R153** · CANNOT · A range with no members removes the level from the game's list
- Not measured: a property of our builder, the mod kit or the engine; it would need our checks run on the built-in geometry, or a headset look.
- Enforced: `tests/test_chartkit.py` (all groups have members)

**R154** · CANNOT · A very large level does not load: keep under about 1,000 events, prop depth about 25, about 450 nodes a prop
- Not measured: a property of our builder, the mod kit or the engine; it would need our checks run on the built-in geometry, or a headset look.
- Enforced: not enforced (written in the docs only)

**R155** · CANNOT · Rest every prop in the state that is true if its event never comes; one tween per node; a script moves only its own node and children; list each event once
- Not measured: a property of our builder, the mod kit or the engine; it would need our checks run on the built-in geometry, or a headset look.
- Enforced: `tools/check_world.py` replay/restart (prompts)

**R156** · CANNOT · Never animate a see-through part (glass/additive): no tween, receiver or tweened parent
- Not measured: a property of our builder, the mod kit or the engine; it would need our checks run on the built-in geometry, or a headset look.
- Enforced: not enforced (written in the docs only)

**R157** · CANNOT · Anything to see through is a see-through pane (glass/additive), not a lattice of beams; glass needs thickness; additive stays near
- Not measured: a property of our builder, the mod kit or the engine; it would need our checks run on the built-in geometry, or a headset look.
- Enforced: not enforced (written in the docs only)

**R158** · HOLDS · The first second: events fire but the picture fades in for ~0.3-0.5 s; put nothing the player must see there
- Measure: enemies appearing in the first second
- Built-in (min / p10 / median / p90 / max; reference median): cues first second: 0 / 0 / 0 / 0.8 / 13; reference 0
- Breaks it most: The High Priestess (13 cues in the first second), Destiny Is Calling (2).
- Reading: 0 in the median level (max 13).
- Enforced: not enforced (written in the docs only)

**R159** · CANNOT · In a mod-kit build the prop is the obstacle: ≥ 85% of an obstacle's near face below 2.2 m covered by scenery at contact (MUST FIX bare), readable 1 s (two beats) before (WARN late)
- Not measured: a property of our builder, the mod kit or the engine; it would need our checks run on the built-in geometry, or a headset look.
- Enforced: `tools/check_world.py` `COVER_SHARE=.85`, COVER_TOP=2.2, COVER_FRONT=.15, COVER_LEAD=(1.0,.5)

**R160** · CANNOT · Anything drawn round an obstacle no wider than its collider (oversize note > 12 cm outside below 1.8 m); shells 0.75 m mod kit / 0.86 m stock; never lower than a bar's underside
- Not measured: a property of our builder, the mod kit or the engine; it would need our checks run on the built-in geometry, or a headset look.
- Enforced: `tools/check_world.py` `OVERSIZE=.12`, OVERSIZE_HEAD=1.8; `gunkata/obstacle_shells.py` `WIDE=.86`, UNDERSIDE

**R161** · CANNOT · A prop round an obstacle: everything below 2 m within 0.8 m in front of the obstacle centre (about 1.6 m deep at most); extra depth above 2 m or beyond x +/-2.25
- Not measured: a property of our builder, the mod kit or the engine; it would need our checks run on the built-in geometry, or a headset look.
- Enforced: not enforced (written in the docs only)

**R162** · CANNOT · A prop the player dodges needs the Rocks (or mod-kit Hidden) set, whose obstacles rise: pillar at last 0.4 s, bar 0.2 s, rising from 2 s before; build the prop to swallow a 0.84 m x 4 m pillar or a bar topped at 2.4 m
- Not measured: a property of our builder, the mod kit or the engine; it would need our checks run on the built-in geometry, or a headset look.
- Enforced: not enforced (written in the docs only)

**R163** · CANNOT · Centre a prop on its obstacle: a plate beside a pillar reads as an obstacle twice as wide
- Not measured: a property of our builder, the mod kit or the engine; it would need our checks run on the built-in geometry, or a headset look.
- Enforced: not enforced (written in the docs only)

**R164** · CANNOT · An invisible bar still has end posts (mod kit): a beam prop gets two piers where the posts collide; warning stripes on the lip
- Not measured: a property of our builder, the mod kit or the engine; it would need our checks run on the built-in geometry, or a headset look.
- Enforced: not enforced (written in the docs only)

**R165** · CANNOT · A lane frame, gate or arch left from an earlier chart reads as an obstacle: take old dressing out when the chart changes
- Not measured: a property of our builder, the mod kit or the engine; it would need our checks run on the built-in geometry, or a headset look.
- Enforced: not enforced (written in the docs only)

**R167** · RANGE · A room wider than the fog is empty: line the route with bays repeating every 6-8 m within 9 m; furnish the strips the chart leaves free; nothing in the lane, in a run column, or between eye and enemy
- Measure: route with a wall within 9 m
- Built-in (min / p10 / median / p90 / max; reference median): route wall within 9m share: 0.022 / 0.374 / 0.738 / 0.951 / 0.988; reference 0.768
- Reading: 74% median (37-95%): open levels go far below.
- Enforced: `gunkata/hotel_dressing.py` `Dresser.put`

**R168** · CANNOT · Small fast repeated motion reads as a glitch: one big recoil per shot, slow return, stillness; a gun that recoils fires a flash and tracer
- Not measured: a property of our builder, the mod kit or the engine; it would need our checks run on the built-in geometry, or a headset look.
- Enforced: `tests/test_chartkit.py` `test_warhound_guns_show_a_flash_and_a_tracer_with_each_recoil`

**R169** · CANNOT · Do not stand anyone on animated scenery
- Not measured: a property of our builder, the mod kit or the engine; it would need our checks run on the built-in geometry, or a headset look.
- Enforced: not enforced (written in the docs only)

**R170** · CANNOT · An arrival effect stands behind the figure, never around it; for a runner put the arrival prop where the run starts (5 m out, 1.25 s before cue)
- Not measured: a property of our builder, the mod kit or the engine; it would need our checks run on the built-in geometry, or a headset look.
- Enforced: `tools/check_sightlines.py`

**R171** · CANNOT · A glow beam is opaque: aim beams along wall or ceiling, never across the lane or between eye and enemy
- Not measured: a property of our builder, the mod kit or the engine; it would need our checks run on the built-in geometry, or a headset look.
- Enforced: not enforced (written in the docs only)

**R172** · CANNOT · A boss is a set piece the chart is written against: one action per bar on the same beats, one dodge per phrase with a real obstacle inside the prop, end on a strike already in the chart
- Not measured: a property of our builder, the mod kit or the engine; it would need our checks run on the built-in geometry, or a headset look.
- Enforced: not enforced (written in the docs only)

**R173** · CANNOT · A break-up needs a visible cause seen coming (e.g. a missile flying three beats)
- Not measured: a property of our builder, the mod kit or the engine; it would need our checks run on the built-in geometry, or a headset look.
- Enforced: not enforced (written in the docs only)

**R174** · CANNOT · Whoever gets out of a wreck is shot while the wreck is still ahead
- Not measured: a property of our builder, the mod kit or the engine; it would need our checks run on the built-in geometry, or a headset look.
- Enforced: not enforced (written in the docs only)

**R175** · CANNOT · A wall of light is solid: anything along the road inside 8 m is crossed by col-1 runners; put trails a metre outside column 2 or straighten runners
- Not measured: a property of our builder, the mod kit or the engine; it would need our checks run on the built-in geometry, or a headset look.
- Enforced: `gunkata/grid_setpieces.py` `wall_crossings` (stops the build)

**R176** · CANNOT · A set piece outside the glass must stay outside it: size moving parts by their widest pose
- Not measured: a property of our builder, the mod kit or the engine; it would need our checks run on the built-in geometry, or a headset look.
- Enforced: `tools/check_paths.py`

**R177** · CANNOT · Everything added to a shell is rooted in it (detached FLOATING ≥ 0.1 m) and can hide what is behind it; rerun sightlines after any shell or set-piece change
- Not measured: a property of our builder, the mod kit or the engine; it would need our checks run on the built-in geometry, or a headset look.
- Enforced: `tools/check_world.py` detached (VISIBLE_GAP=.10)

**R178** · CANNOT · A theme is a journey: distinct places, each with its own ground, scenery and a set piece recognisable from its outline; change place about every 18 s (10-36 s)
- Not measured: a property of our builder, the mod kit or the engine; it would need our checks run on the built-in geometry, or a headset look.
- Enforced: not enforced (written in the docs only)

**R179** · HOLDS · Raised enemies stand on architecture: aim for 80% on architecture (ledge/balcony ~1/3, bridges ~1/5, tops ~1/6); bare pads under 10% of raised; pad on a pole is not in built-in vocabulary
- Measure: raised enemies standing on world geometry at their beat
- Built-in (min / p10 / median / p90 / max; reference median): raised on world share: 0.041 / 0.824 / 0.981 / 1 / 1; reference 1
- Reading: 98% median, reference levels 100%.
- Enforced: `tools/check_staging.py` WARN perch (PAD_PLAN=6 m2, PAD_SPAN=3 m, PAD_GAP=1 m); `gunkata/footholds.py`

**R180** · CANNOT · A wall rises behind or beside the raised enemy, never in front of its feet; no rail or box in front of the feet; ledge 1.5-2 m deep, ≥ 2 m long, wall ≥ 2.5 m above ledge; support behind, not beside, a floor enemy
- Not measured: a property of our builder, the mod kit or the engine; it would need our checks run on the built-in geometry, or a headset look.
- Enforced: `gunkata/footholds.py` `EDGE=.55`, RISE=2.8

**R181** · CANNOT · Nothing generated below 3.5 m inside |x| < 2.3 (the player leans); nothing within 1.5 m of an obstacle inside |x|<3 below 3.5 m; nothing over a pillar below 4.6 m
- Not measured: a property of our builder, the mod kit or the engine; it would need our checks run on the built-in geometry, or a headset look.
- Enforced: `gunkata/footholds.py` `LANE=2.3`, CLEAR_Y=3.5

**R182** · CANNOT · A column under a perch must not stand on the rail; within 2.4 m of centre the pole is carried out to x +/-3.5
- Not measured: a property of our builder, the mod kit or the engine; it would need our checks run on the built-in geometry, or a headset look.
- Enforced: `gunkata/perches.py`

**R183** · TOO STRICT · How enemies enter: at least half within 2 m of something ≥ 1 m tall; 'out of nothing' under ~0.3 (city/interior under 0.1); hide about a fifth on appearing, run 2-3 m before seen
- Measure: the study's place gates P1b / P1x
- Reading: Out of nothing: built places at most 38%, mixed 45%, open 70% (built-in median 24%). Unanchored at most 17% is the hard limit.
- Corrected: Out-of-nothing bound by kind of level; the hard rule is P1x unanchored ≤ 17%.
- Enforced: `tools/check_staging.py` WARN nothing (NEAR=18 m, BESIDE=2 m)

**R184** · CANNOT · Barren/lonely: WARN barren when side fill within 9 m (13 s averages) is under the built-in p10 for > 10 s with no roof; WARN lonely when for > 10 s three quarters of enemies acting in each 13 s have nothing 1 m tall within 4 m
- Not measured: a property of our builder, the mod kit or the engine; it would need our checks run on the built-in geometry, or a headset look.
- Enforced: `tools/check_staging.py` `barren`, lonely_spans(span=4, least=3, share=.75), --barren-seconds 10

**R185** · HOLDS · Go narrow: about a third of the route with a wall within 3.5 m; roof about a third; terrace heights (two or more roof heights, landmark 8-20 m within 12 m); put obstacles in the architecture (gates, posts outside |x| 2.25, lintel above 2.5 m)
- Measure: route with a wall within 3.5 m; roofed share
- Built-in (min / p10 / median / p90 / max; reference median):
  - route wall within 3.5m share: 0.007 / 0.067 / 0.364 / 0.729 / 0.847; reference 0.429
  - route roof share: 0 / 0.064 / 0.368 / 0.789 / 0.981; reference 0.49
- Reading: Wall within 3.5 m 36% (7-73%); roof 37%.
- Enforced: `tools/check_staging.py` `signature` (narrow share, roofed share, obstacles in a gate share)

**R186** · CANNOT · Keep the ceiling above 4 m wherever a raised enemy is written in a corridor
- Not measured: a property of our builder, the mod kit or the engine; it would need our checks run on the built-in geometry, or a headset look.
- Enforced: not enforced (written in the docs only)

**R187** · CANNOT · Bridge over the lane: deck top y=4, 12 m wide, no parapet in front of the feet; a deck hides a raised enemy beyond it in the same column
- Not measured: a property of our builder, the mod kit or the engine; it would need our checks run on the built-in geometry, or a headset look.
- Enforced: `tools/check_sightlines.py`

**R188** · HOLDS · Footholds report: bare pads under 10% of raised; each 'left for the author' path opened by hand or the enemy moved
- Measure: as R179
- Built-in (min / p10 / median / p90 / max; reference median): raised on world share: 0.041 / 0.824 / 0.981 / 1 / 1; reference 1
- Reading: See R179.
- Enforced: `gunkata/footholds.py` (report line)

**R190** · TOO STRICT · End the level on purpose: set ends ~2 s after the last event; WARN ending if > 3 s from last row/event/tween/colour change to end; keep the cut within 45 s of the recording's end
- Measure: last event to end of the audio (built-in levels play to the end of the song)
- Built-in (min / p10 / median / p90 / max; reference median): tail (s): 1.6 / 3.858 / 7.008 / 12.3 / 26.1; reference 6.751
- Longest tails: The Heat Seeker (26 s), Majesty (21 s), Sword of Truth (17 s).
- Reading: Built-in levels leave 3.9-12.3 s (median 7.0) after the last event.
- Weak measure: treat the numbers as rough.
- Corrected: WARN ending beyond ~12 s; 2-8 s is normal.
- Enforced: `tools/check_world.py` `DEAD_AIR=3.0`; `tools/share_level.py` `GROSS_LENGTH_SECONDS=45.0`

**R191** · CANNOT · A prop figure becomes an enemy at a stop, on the pop-in's own second
- Not measured: a property of our builder, the mod kit or the engine; it would need our checks run on the built-in geometry, or a headset look.
- Enforced: not enforced (written in the docs only)

**R192** · CANNOT · A shell can hide the game's menu panel (~6.3 m ahead / modelled 3 m, 2 x 1.2 m): note menu
- Not measured: a property of our builder, the mod kit or the engine; it would need our checks run on the built-in geometry, or a headset look.
- Enforced: `tools/check_world.py` menu (MENU_AHEAD=3.0)

**R193** · CANNOT · A crowd the player watches stands off the lane (6.6-9.6 m) and 1.15 m clear of every charted spot; no figure between eye and a real enemy
- Not measured: a property of our builder, the mod kit or the engine; it would need our checks run on the built-in geometry, or a headset look.
- Enforced: `tools/check_sightlines.py`

**S030** · NOT SUPPORTED · Enemies at 10-12 m are specks; pull them in
- Measure: distance of shot targets at their beat; headset recording calibration (the study's look at the built-in levels)
- Built-in (min / p10 / median / p90 / max; reference median):
  - shot dist median: 5.382 / 10.5 / 12.2 / 12.8 / 13.4; reference 11.7
  - shot dist 10-12 share: 0.067 / 0.188 / 0.405 / 0.543 / 0.815; reference 0.296
- Reading: Shot targets stand 12.2 m away (median; 41% at 9.5-12.5 m); the same 13% of frame height in the headset as in the desk camera.
- Corrected: None: 10-13 m is the built-in standard distance.
- Enforced: reviewer briefs (not in the repo)

**S039** · NOT SUPPORTED · W7: set pieces fire in rests
- Measure: the study's place gates
- Reading: Moving set pieces fire with no enemy due within a second 23% of the time: as often as at any moment.
- Corrected: Descriptive only.
- Enforced: the place gates (not yet in the repo)

**S040** · TOO STRICT · P8a: at least 13 s of air a minute
- Measure: the study's place gates
- Reading: Black Magic, Replicants, The Grave and Not Dead Yet rest far less; air a minute runs about 5 / 13 / 24 s (10th percentile / median / 90th).
- Corrected: At least 2.5 s of air a minute.
- Enforced: the place gates (not yet in the repo)

**S041** · TOO STRICT · W1: each place lasts 15-45 s
- Measure: the study's place gates
- Reading: The built-in median place lasts 9-13 s.
- Corrected: Median place 6-18 s.
- Enforced: the place gates (not yet in the repo)

**S043** · NOT SUPPORTED · Thin obstacles / walls filling the frame are a fault
- Measure: the study's look at the built-in levels, the project's place-first notes
- Reading: Built-in levels cover obstacles the same way: not a fault.
- Enforced: reviewer briefs (not in the repo)

**S077** · HOLDS · Raised enemies on real structure, not pole pads
- Measure: as R179
- Built-in (min / p10 / median / p90 / max; reference median): raised on world share: 0.041 / 0.824 / 0.981 / 1 / 1; reference 1
- Reading: 98%.
- Enforced: `tools/check_staging.py` WARN perch; `gunkata/footholds.py`

**S080** · CANNOT · An opening must show the world
- Not measured: needs the desk camera on built-in openings.
- Enforced: not enforced (from the study's notes, not in the repo)

## 8. Colour and light

Lighting families, enemy contrast and cues. 10 rules: CANNOT 7, TOO STRICT 1, HOLDS 1, RANGE 1.

**R194** · TOO STRICT · Pale colours read as white: keep main and fog at value 0.8 or less and saturation 0.4 or more unless the place should be white
- Measure: colour looks: main and fog value > 0.8; saturation < 0.4
- Built-in (min / p10 / median / p90 / max; reference median):
  - main v gt 0.8 share: 0 / 0 / 0 / 0.038 / 0.143; reference 0
  - main s lt 0.4 share: 0 / 0 / 0.135 / 0.584 / 0.818; reference 0.214
  - fog s lt 0.4 share: 0 / 0 / 0.176 / 0.468 / 0.909; reference 0.234
- Lowest saturation of fog: RU Afraid (91% of looks under 0.4), Shred (79%), My Mind (77%).
- Reading: Value above 0.8: almost never (at most 14% of a level's looks): holds. Saturation under 0.4: main 13.5% of looks (reference levels 21%, RU Afraid 82%); fog 18%, much of it black.
- Corrected: Main/fog value ≤ 0.8 stays; saturation floor only for pale (value > 0.5) colours.
- Enforced: not enforced (written in the docs only)

**R195** · HOLDS · Enemy colour at least 0.13 RGB distance from main and fog on every cue (else swapped to black/white)
- Measure: looks whose enemy colour is under 0.13 RGB from main or fog
- Built-in (min / p10 / median / p90 / max; reference median):
  - enemy contrast under 0.13: 0 / 0 / 0 / 2 / 16; reference 0
  - enemy hue equals main hue share: 0 / 0 / 0.062 / 0.352 / 0.786; reference 0.053
- Reading: None in the median level; at most 16, in Good News. The enemy hue is within 20° of the main hue in 6% of looks (reference levels 5%).
- Enforced: `gunkata/lighting.py` `READABLE=.13`, check

**R196** · CANNOT · For black enemies keep main and fog at least 0.21 from black (dimmed look main x0.68, fog x0.62, glow x0.5)
- Not measured: needs a headset look or the lighting pipeline's own colour model.
- Enforced: `gunkata/lighting.py` `variant`

**R197** · RANGE · Lighting budget: at most 44 cues, none under half a second; a pulse never changes the enemy colour
- Measure: colour looks a level; looks shorter than 0.5 s
- Built-in (min / p10 / median / p90 / max; reference median):
  - colour cues: 2 / 14 / 30 / 47.6 / 87; reference 23.5
  - colour cues under 0.5s: 0 / 0 / 0 / 1 / 14; reference 0
- Reading: 30 looks a level (14-48, up to 87 in Halloween Party). Looks under 0.5 s: none in the median level, up to 14 in Sword of Truth.
- Corrected: The 44 cap is a budget, near the built-in 90th percentile.
- Enforced: `gunkata/lighting.py` `MAX_CUES=44`, MIN_CUE=.5, check

**R198** · CANNOT · Kick out dims main/fog to about two thirds and glow to half over one beat, no darker: the pillars of a drumless slalom must still show
- Not measured: needs a headset look or the lighting pipeline's own colour model.
- Enforced: `gunkata/lighting.py`

**R199** · CANNOT · Return of the kick and every HIT: the brightest look, no fade, held one bar; biggest hit one bar of the accent; pulses on downbeats of bars within 2.5 dB of loudest
- Not measured: needs a headset look or the lighting pipeline's own colour model.
- Enforced: `gunkata/lighting.py` `accent_cues`

**R200** · CANNOT · Exactly one cue in accent.main with fade 0 starting at family.peak; baked cues match the family fingerprint
- Not measured: needs a headset look or the lighting pipeline's own colour model.
- Enforced: `tests/test_lighting.py` `test_baked_cues_match_the_families_and_are_fit_to_export`

**R201** · CANNOT · Put colours in FAMILY and nowhere else; carry night with hue, not a near-black main
- Not measured: needs a headset look or the lighting pipeline's own colour model.
- Enforced: not enforced (written in the docs only)

**R202** · CANNOT · Fog matters most: everything past ~15 m fades to fog; FLAT_/PAINT_ materials stay crisp to 24-32 m, use them for what must read far off
- Not measured: needs a headset look or the lighting pipeline's own colour model.
- Enforced: not enforced (written in the docs only)

**R203** · CANNOT · Own enemies: one-, two-, four-hit tiers differ first in size and silhouette; one dominant colour per tier with a contrasting glow; no painted faces (sculpt, glow eyes)
- Not measured: needs a headset look or the lighting pipeline's own colour model.
- Enforced: `python3 -m gunkata pack validate` ('?' two tiers alike)

## 9. Process

Working rules: what to run, send or ask. Not properties of a level, so not measured. 24 rules: PROCESS 24.

**R103** · PROCESS · Each level has an identity: push one to three axes past the built-in 90th percentile, keep the others near the median
- Enforced: not enforced (written in the docs only)

**R107** · PROCESS · Write the identity's two or three signature passages first and place them on the song's biggest moments
- Enforced: not enforced (written in the docs only)

**R109** · PROCESS · Write the identity at the top of the chart module and encode it in tests/test_level_KEY.py (strike range, block bars, footwork floor, set-piece timing)
- Enforced: `tests/test_level_*.py` (per level)

**R138** · PROCESS · A dodge-only bar counts as a rest bar in flow and pattern tools; read the workout lines beside it
- Enforced: `tools/flow_metrics.py`; `tools/chart_patterns.py` `signature` 'rest bars %'

**R141** · PROCESS · Use stock sequence short names only (SEQUENCES); custom sequences load without movement
- Enforced: `gunkata/chartkit.py` `SEQUENCES`; `tests/test_chartkit.py` `test_every_sequence_a_chart_can_name_is_a_stock_sequence`

**R142** · PROCESS · Unconfirmed sequences (bsE, bsN, aim, early, nofire, long, once, dance; rss/brss/rfs/drop in new uses) go into the step 8 questions; bsE fires before the written beat: use only where a fast answer is the point
- Enforced: not enforced (written in the docs only)

**R204** · PROCESS · Run python3 -m unittest discover -s tests before calling anything finished
- Enforced: `tests/`

**R205** · PROCESS · Say which checks you ran: desktop checks prove well-formed; only a headset run shows it plays well
- Enforced: not enforced (written in the docs only)

**R206** · PROCESS · Send every sound as an audio file (with A/B against reference) and a render beside any reference before building
- Enforced: not enforced (written in the docs only)

**R207** · PROCESS · The ear before the headset: send the cue-listen file (song with a sound on every cue) before a headset round
- Enforced: `tools/cue_listen.py`

**R209** · PROCESS · Read the listen map bar by bar; note sections, kick entries/exits, dead stops, fills, quiet bars, every jump and the 3-4 biggest moments (they get the set pieces)
- Enforced: not enforced (written in the docs only)

**R210** · PROCESS · Read docs/charting.md and docs/patterns.md before writing a chart; read layout.md before building a world
- Enforced: not enforced (written in the docs only)

**R211** · PROCESS · Sightlines MUST FIX blocks: fix every hidden / partly hidden / floating; leave 'acceptable'; look at each RUN-IN
- Enforced: `tools/check_sightlines.py` exit 1

**R212** · PROCESS · Paths MUST FIX blocks (runs through, never reaches); exit status 1 while one remains
- Enforced: `tools/check_paths.py` exit 1

**R213** · PROCESS · World: MUST FIX depth and bare; findings made on purpose go in checks_allow with a reason
- Enforced: `tools/check_world.py` exit 1 only for MUST FIX

**R214** · PROCESS · Simulator: look at a frame a second before every set piece and in every dense passage; defects: red outside a shell, prop wider than red, enemy not findable, set piece grey with fog, moving prop parked in lane
- Enforced: `tools/preview_scene.py`

**R215** · PROCESS · Restart test in a playtest: play, restart from pause menu, Replay from results, quit and reload
- Enforced: not enforced (written in the docs only)

**R216** · PROCESS · An untested enemy set needs a --classic-targets fallback build; known to load: Normal, Robots, Fantasy (+ kit Marines, Programs)
- Enforced: not enforced (written in the docs only)

**R217** · PROCESS · Never commit audio, game files or anything derived from them; finished ZIPs stay in local-scenes/
- Enforced: not enforced (written in the docs only)

**R218** · PROCESS · A level is shared only via share_level pack with --source-url; validate --strict must pass; index takes mod-kit levels only
- Enforced: `tools/share_level.py`

**R219** · PROCESS · While playtesting, give each build its own working title (--title 'Song - World (take N)')
- Enforced: not enforced (written in the docs only)

**R220** · PROCESS · Write the cue on the beat it should be shot on; dodge then punch
- Enforced: not enforced (written in the docs only)

**R221** · PROCESS · Reviewing a chart you cannot play: walk it beat by beat with the body in mind; a second reader finds more; checklist (bar before jump empty, density vs loudness, walls on 1/5, shot after strikes, pop-ins during committed moves, wide wall after strikes, densest passage changes one thing per note, same phrases across songs, arc, workout)
- Enforced: not enforced (written in the docs only)

**R229** · PROCESS · Easy/Normal are separate scenes; the one chart plays on all three difficulty settings
- Enforced: not enforced (written in the docs only)

## Rules we enforced wrongly, and what each cost our levels

These are the rules the data says were wrong or too strict and that the project actually enforced, in code, in a gate or in the instructions an assistant followed. They are listed most damaging first. Each did something to the levels made under it, and most of what the project's owner disliked in those levels can be traced to one or more of them.

**1. "Dodge, then punch; never punch, then dodge", and the guard's 1.9 s clear lane** (S032, R011, R127, R036, R037, S061). `Chart._clipping` in `gunkata/chartkit.py` stopped the build when an obstacle came 0.1-1.9 s after a guard within 0.3 m of its path, or a duck within 1.9 s; `put_move` in `gunkata/autochart.py`, the Ringfall composer, CLAUDE.md step 4 and charting.md all said the same. The built-in levels do not keep it. Within one second, a dodge follows a punch as often as it comes before one: 14.1% against 15.0% of 1,699 punches pooled. Shred and Majesty, both reference levels, put an obstacle on a guard's path within 1.9 s after a quarter and a sixth of their guards. What does hold is short: inside half a second, punch-then-dodge is 3.5% against 9.3% the other way. The cost was a figure the project's owner praised in Shred, "the punch leads right into the walls", which could not be written at all. Guards and close runners were moved out of dodge passages, so punches and dodges lived in separate passages and the compound body work that makes a level physical went down. The corrected rule: no obstacle on a punch target's path within one beat after the punch (about 0.45 s, never under 0.15 s). From one beat on, a dodge may follow a punch: it is the lead-in to a dodge run. Within half a second, put the dodge first, as the built-in levels do three times in four.

**2. The same hand 1.2 s apart; same-side guards three beats apart; 3.5 beats at 174 BPM** (S024, R026, R027). Enforced by the Ringfall gates, the Ringfall composer, the study's grammar and charting.md's "Guards". Under the single pistol every punch is the same hand, so these rules spaced every punch. Pooled over the reference levels, 31% of consecutive punches come under 1.2 s, with a 10th percentile of 0.47 s. Majesty, the reference level the project's owner plays single-pistol, has 80% of its consecutive punches under 1.2 s and same-side guards one beat (0.75 s) apart. Above 170 BPM, Destiny Is Calling and The Other Son of Odin put same-side guards two beats apart (about 0.65 s). The cost was punch runs spread thin and fewer punches a minute; the owner's word on the result was "not that much punching", and Ringfall's share of enemies punched came out at 27% against about 30% for the built-in levels. The corrected rule: consecutive punches at least 0.35 s apart (one beat up to about 170 BPM); the same side at least one beat apart (two beats above 170 BPM); a run at one-beat spacing alternates sides or ends in a centred guard.

**3. At most 3 shooters on one beat, at most 5 in 1.5 s** (R005, R006). `Chart._crowding` stopped the build; `autochart.put_foe` would not write it. The median built-in level has 6 enemies due on its biggest beat (reference levels 4.5, 90th percentile 10.6) and about one beat a minute holding more than 3 (reference levels 0.7). Its busiest 1.5 s holds 8 (reference levels 7). The cost was the rows and fans of four to six across the stage, which is how built-in groups span both sides of the lane (58% of their groups do); ours became one-sided clusters of two or three, and loud passages had their density smeared evenly instead of landing in volleys. The corrected rule: at most 6 enemies due on one beat, as one shape of one weight; groups of more than 3 about once a minute; at most 8 in any 1.5 s outside a declared volley.

**4. Raised enemies never run** (R143). `Chart.foe` gives every raised enemy the standing pop-in sequence, and a test pins it. In the median built-in level 43% of raised enemies run in along the balconies, roofs and walkways that carry them (10th to 90th percentile 0-90%). The cost: every raised enemy of ours popped in and stood still, which added to enemies appearing "out of nothing" and to static figures. The corrected rule: a raised enemy may run along the structure that carries it, as a floor enemy runs along the floor; pop it in only where there is nothing to run on.

**5. "Partly hidden by scenery" at the moment a pop-in appears is MUST FIX** (R020). `tools/check_sightlines.py` samples a pop-in at its appearance and half a second later and treats both the same. In the reference levels, 31% of pop-ins are half or more hidden when they appear (13% in the median level, 54% in Dark Skies); fully hidden is rare (none in the reference levels), so that half of the check holds. The cost: a pop-in could not emerge from a doorway, a window or the edge of a parapet; openings were carved wider or the enemy moved into plain view. The corrected rule: at the appearance, MUST FIX only "hidden" (every ray blocked); "partly hidden by scenery" then is an emergence and is reported. At the beat (half a second later) both stay MUST FIX.

**6. The bar before a big jump, and before a new passage, is empty** (R062, S015, R089; the study's grammar; CLAUDE.md step 4). Enforced by `autochart.set_budget`, its test `test_bar_before_a_big_jump_is_empty`, and the drop formula. Before a jump of 6 dB or more the built-in bar is empty half the time (19% for any bar), but only a third of the time in the reference levels, and the reference levels never leave it free of obstacles as well. Before a section start the bar is no emptier than any bar (14% against 12%). The cost: forced empty bars before every drop and every passage, removing body work exactly where the reference levels keep a dodge. The corrected rule: before a jump of 6 dB or more, thin the bar to at most one action, or a dodge with no enemy; an empty bar is one of those choices. No rule for section starts.

**7. A shot, then a punch, needs 0.69 s** (S025). Enforced by the Ringfall gates. A fifth of the reference levels' punches come within 0.69 s of the last shot (10th percentile 0.34 s; 8% under 0.3 s). The cost: the beat before each punch was cleared of shots, so punches became isolated events instead of hand-offs from the gun, which is what the hand-off rule (R095) asks for. The corrected rule: at least 0.3 s from a shot to a punch.

**8. Opposite wide leans need five beats** (S055). Enforced by the Ringfall composer. The reference levels put 37.5% of their opposite wide-lean pairs (0.4 m or more of head travel) under five beats apart; the shortest is two beats (0.94 s), the 10th percentile 1.32 s. The cost: wide-lean runs became one wide lean and a half-lean back; Ringfall asked 24 lean moves a minute, about half the 52 obstacles a minute of Nobody Wants You's ending. The corrected rule: opposite wide leans at least two beats and 0.9 s apart.

**9. Enemies off the grid 40% or more; "offset most enemies 1-2 m"** (R097, R098). The feel targets of `tools/chart_patterns.py` and the method in patterns.md. The reference levels put 28% of enemies off the grid of columns and heights (10th percentile 17%); the 41% median comes from the other levels. The cost: enemies pushed off the lanes into scattered offsets, which the project's owner described as "random placement". The corrected rule: 15-45% of enemies off the grid points, the reference levels about 28%.

**10. Nobody in the centre columns before a duck, or for 4 s before a dodged prop** (R046, R166). In charting.md and worlds.md, and checked through the geometry by the sightline check. A quarter of built-in ducks have a centre floor enemy in the 2.5 s before them, against 48% by chance: the built-in levels avoid it, they do not ban it. 52% of built-in obstacle rows have a centre floor enemy in the 4 s before. The cost: the centre was emptied before every duck and enemies were pushed to the sides. The corrected rule: drop the blanket rule; the sightline check at the beat decides.

**11. Lean balance 40-60%** (R018). The "?" line of `Chart.workout`. Built-in leans are 64% on one side in the median level (90th percentile 83%, reference levels 60%); enemies are 50-56% on one side in every level, so that half holds. The cost: lean runs were mirrored for balance where a passage should lean one way for its whole length. The corrected rule: enemies 40-60% per side; leans flagged only beyond 85% on one side.

**12. Every section opens with someone on screen** (S062). The Ringfall composer and gates. 71% of built-in section starts do (47-96% by level; reference levels 77%). The corrected rule: most sections, about three in four.

**13. "Move every strike and shot that has no drum or note under it"** (R019). `Chart.against` and CLAUDE.md step 5. Built-in punch targets are 78% on a kick or snare (10th percentile 46%) and shots 85% on any instrument. The corrected rule: 70% or more of strikes on a drum, 75% or more of shots on a drum or a note; report the rest.

**14. The peak at 70-90% of the way through** (S013). The method's plans and the study's grammar. Only a third of built-in levels peak there (the reference levels 42%); the median peak is 65% of the way through and the 10th percentile 34%. The corrected rule: the peak may come anywhere from a third of the way on; a late peak is one style.

**15. Three or four beats of air after a heavy** (R024). `autochart.put_foe` reserved max(3 beats, 1.2 s). 57% of built-in 4-hit enemies get three clear beats after them (37% of any enemy), and every one gets one. The corrected rule: one clear beat after a 4-hit; more is a preference.

**16. Smaller ones.** Saturation 0.4 or more for main and fog (R194): the reference levels use 21% of their looks under 0.4; the value limit of 0.8 holds, so keep the floor only for pale colours. The `ending` warning at 3 s (R190): built-in tails run 3.9-12.3 s after the last cue; warn beyond about 12 s. Set pieces within 14 m (R147): the reference levels fire 44% of their moving parts further out (a weak measure); stage within 14 m only what the player must read. At most 44 colour cues (R197): near the built-in 90th percentile of 48, so a budget, not a law. The texture "?" lines (R092): counted as the project plays, with close enemies whipped, the reference levels score about 29% one-verb blocks and 10% all-three blocks, so the warning lines would be 25% and 20%.

**17. Already corrected by earlier measurement, and still worth knowing.** Enemies at 10-12 m are not specks (S030): built-in shot targets stand a median 12.2 m away and take the same 13% of frame height in the headset as in the desk camera. A flat 45° limit to the side (S031) holds only at appearance; at the beat 45-60° is normal. The first threat rules as written (S036-S038) fired on large shares of built-in enemies and were recalibrated. The early place gates (S039-S042: 13 s of air a minute, places of 15-45 s, at most 35% of movers ending in the lane, set pieces in rests) were all tighter than the built-in levels. "Runners into the path" as a general rule (S044) holds only for punch targets; elsewhere built-in runners cross from cover.

## What the built-in levels always do that we had no rule for

These are near-universal habits of the built-in levels that no rule in the repository named. Numbers are over all 43 unless stated.

- **Obstacles land on whole beats.** 96.5% of obstacle rows in the median level (reference levels 97%). Every enemy is due on the eighth-note grid (the lowest level 92.5%). Locking dodges to the drums (R132) matters much less than putting them on the beat.
- **Raised enemies run along structure** (43% in the median level, see R143), and they stand on the world's geometry at their beat (98%). The repository's perch rule (R179) is about our pads, not about running.
- **The enemy colour never takes the place's hue.** The enemy hue is within 20° of the main colour's hue in only 6% of looks (reference levels 5%). The repository checks only a distance in RGB (R195), which a dark enemy of the same hue passes.
- **Almost every enemy threatens.** 89% of enemies are on a sequence that fires (reference levels 94%).
- **Nothing fires from point-blank.** No firing enemy stands still inside 2.5 m before its beat (one case in 1,748); no pop-in fires within 0.3 s of appearing inside 4 m; nothing stops 1.2-4 m beside the player and fires more than about six times a level. These are measured and gated in the study's place gates, not yet in the repository's chart kit or check tools.
- **There is never a long stretch of nothing.** The longest stretch with no enemy and no obstacle is under about 17 s (the longest in all 43 is 17.3 s), and no level has more than four gaps over 8 s.
- **Never many dodges and many enemies in one bar.** A bar with three or more obstacle rows and four or more enemies: none in the median level, at most six in any level. This was in the project's notes, not in the repository.
- **A gentle opening.** In 90% of levels the first eight bars put at most four enemies on one beat, and only 11% of their enemies fire on their beat (median).
- **The fade is empty.** Two to seven bars after the last event (median four); the last cue comes 3.9-12.3 s before the end of the audio. The repository sets only a minimum (1.6 s) and a 3 s warning, which is too strict.

## Relationships the data does not support

Each of these was written as a rule. None is more common in the built-in levels than chance, so none is a rule. Any of them may stay as a preference where a design calls for it.

- **Heavies stand alone** (S021, R072). 28% of heavies have no other enemy within a beat, against 20% of any enemy; half of 4-hit enemies have company within 0.6 s. Heavies do stand near the centre (95%). (A brute to be shot standing alone is a rule from play, S075: that is a different matter from what the built-in levels do.)
- **The drop's first cue lands on its downbeat** (R064, S017, R089). 33% of jump bars have an enemy due on beat 1, against 38% for any bar: below chance.
- **Rest goes at the seams** (S009, S015). The bar before a section start is empty 14% of the time, against 12% for any bar, and holds one action or fewer 29% against 28%. The share of rest bars (9-31%) holds; their position at seams does not.
- **The body on beats 1 and 3 first** (S026). Among dodges on whole beats, 53% fall on beat 1 or 3 (chance 50%); the reference levels 33%, below chance. Whole beats hold; "1 and 3 first" does not.
- **Walls and heavies on beat 1 or 5 of the eight-beat phrase** (R071). 18% of heavies, against 25% by chance.
- **More Toughs in the loud bars** (R102). 18% of enemies in the loudest third of bars are Toughs, against 20% overall.
- **"The best levels rest the body in loud bars and work it in drumless ones"** (R121). The reverse: the reference levels put about 5.5 times as many body moves in a loud bar as in a quiet one (R128).
- **One rule is too loose rather than unsupported**: dodges locked to the drums (R132). The lift over any beat is 1.14, not 1.25; the real habit is whole beats (96.5%).
- **Set pieces fire in the rests** (S039). Moving set pieces fire with no enemy due within a second 23% of the time, as often as at any moment.

## What could not be measured

- **Everything about our own builder, the mod kit and the engine**: about 60 staging and world rules (props round obstacles, culling and restarts, see-through materials, sky objects, the carving distances of footholds, the thresholds of `check_paths` and `check_world`). Measuring them would need the repository's checks run on the built-in geometry, or a headset look.
- **What only a headset shows**: whether colours read as white, whether enemy tiers and faces read, whether a set piece reads as what it is, motion that looks like a glitch.
- **Figures**: vocabulary size, one shape per group, ladders, restatement, passages, a level's identity. The event data does not label them; it would need a figure parser. The study's reading of figures by eye and `tools/feel_check.py` hold the earlier evidence.
- **Music the map does not carry**: horn and melodic hits, slow gestures (sweeps, swells), when calm begins, the statements of a motif.
- **The body behind the model**: reach, head and aim speed, reload time. The charts show what is asked of a body, not what a body can do; only the project's owner's play of the reference levels bounds it.
- **Easy and Normal thinning** (R146): those charts were not loaded.
- **Sight at the beat on built-in geometry** (S064), and set-piece distance beyond a weak static estimate (R147).
