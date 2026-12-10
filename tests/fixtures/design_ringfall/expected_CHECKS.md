# Checks run by compose.py on the plan (paper checks: nothing was built)

## Problems (0)

none

## Notes (3)

- magazine down to 1 at 51.3
- magazine down to 1 at 82.4
- magazine down to 2 at 123.3

## Identity numbers of the plan

```
{
 "enemies": 243,
 "per_minute": 64.4,
 "obstacles": 62,
 "obstacles_per_minute": 16.4,
 "in_reach_pct": 25.1,
 "guards": 36,
 "punch_runners": 25,
 "movers_pct": 46.5,
 "crossing_pct_of_runs": 46.0,
 "hidden_or_door_pct": 70.8,
 "near_band_pct_of_shot": 19.2,
 "raised_pct": 30.0,
 "grouped_pct": 0.0,
 "tiers_pct_1_2_4": [
  85.5,
  10.6,
  3.9
 ],
 "punches_per_minute": 16.2,
 "smallest_shot_to_punch_s": 0.69,
 "smallest_punch_gap_outside_triples": [
  1.38,
  "140.1",
  "141.1"
 ],
 "reload_seams": 45,
 "fewest_rounds_left_before_a_seam": 1,
 "trigger_pulls": 215,
 "body_moves_per_minute": 32.6,
 "air_s_per_minute": 7.8,
 "gaps_over_4s": 3
}
```

## Per section

| section | bars | loudness | enemies | a minute | punches | obstacles |
|---|---|---|---|---|---|---|
| chant | 1-20 | quiet | 10 | 22 | 4 | 2 |
| strings | 21-36 | mid | 21 | 57 | 1 | 7 |
| break1 | 37-52 | loud | 30 | 82 | 3 | 9 |
| theme | 53-60 | loud | 13 | 71 | 2 | 2 |
| bridge | 61-68 | loud | 13 | 71 | 1 | 2 |
| drop1 | 69-84 | loud | 33 | 90 | 8 | 3 |
| break2 | 85-100 | loud | 29 | 79 | 11 | 3 |
| hush | 101-108 | mid | 1 | 5 | 0 | 1 |
| walker | 109-116 | mid | 5 | 27 | 1 | 7 |
| stomp | 117-132 | loud | 26 | 71 | 7 | 14 |
| drop2 | 133-148 | loud | 37 | 101 | 10 | 6 |
| escape | 149-164 | loud | 25 | 68 | 13 | 6 |

## The critic's tools on the bars file, v1 / v2 / v3 (run in `check2/`; 2026-12-07)

`check2/measure.py` runs the critic's converter, the body model and the scorer (`check2/measure_v3.txt`);
`check2/paper_rules.md` is the critic's rule table for v3. `to_pack.py` has two additions: a centre pillar and the
late-firing rider are passed through. Nothing was built.

| measure | favourites | v1 | v2 | **v3** | target | met |
|---|---|---|---|---|---|---|
| shots a minute | 49 | 40.0 | 48.7 | **48.1** | 46-54 | yes |
| aim travel, degrees a minute | 1,676 | 1,049 | 1,596 | **1,526** | 1,500 or more | yes |
| loud-bar exertion (median window) | 1.23 | 1.05 | 1.27 | **1.21** | 1.15 or more | yes |
| gun / torso / arm in loud bars | 1 / 1 / 1 | 0.70 / 0.63 / 2.31 | 1.03 / 1.24 / 2.31 | **1.03 / 0.92 / 2.31** | torso 0.9 or more | yes, just |
| first drop windows (bars 65-72, 73-80) | | 1.27, 1.27 | 1.39, 1.27 | **1.21, 1.34** | | |
| last drop windows (bars 137-144, 145-152) | | 1.06, 1.11 | 1.63, 1.49 | **1.50, 1.56** | above the first drop | yes |
| loud windows under the favourites' 10th percentile | | 4 | 0 | **0** | 0 | yes |
| near band (shot targets due inside 6 m) | 33 % | 10 % | 23 % | **19 %** (35 of 182; 19 after bar 85) | about 20 % | yes |
| near men that RUN UP AND STOP | a handful | 15 | 32 | **0**: all 35 stand in a door, a bay or beside cover, appear two beats before their beat 6-7 m off, and first fire a second after appearing | none | yes |
| enemies a minute | 60 | 58 | 67 | **64** (243) | toward 60 | partly |
| punched share | | 31 % | 27 % | **25 %** (61: 36 shield men, 25 runners) | about 30 % | **no**: the peak runs and the firing gauntlet lost seven punches to the one-hand rules |
| punches and strikes a minute | 10.6 | 19.8 | 19.8 | **18.0** | | |
| most shot targets on one instant | | 4 (six pulls) | 4 | **1** (nothing in the level is due two at a time) | 2, within 25 degrees | yes |
| worst one-hand slack (shot, punch) | | -0.37 s | none under -0.2 | **none under -0.2** | | yes |
| worst body slack | | -0.07 | -0.10 | **-0.10** (155.3; the sways are -0.07 as in slice H) | | |
| smallest same-hand punch gap outside the horn triples | 1.2 s (grammar) | 0.69 s (peak runs) | 0.69 s | **1.38 s** (140.1 to 141.1, and five others) | 1.2 s | yes |
| smallest gap between a shot and a punch, either order | | 0.34 s | 0.34 s | **0.69 s** (two beats, everywhere) | 0.69 s | yes |
| punch, then a dodge | | 67.1 then 67.3 | 67, 156 | **never under 1.03 s** (three beats); shield men 1.9 s | dodge first | yes |
| firing from behind an obstacle | | | 3 in the run | **0**: every man behind a ring, strut, slab or gate is `nofire` and is in sight for 0.69 s or his whole run | 0 | yes |
| riders | | 3, firing on their beat, stated once | 3 | **8, firing 0.35 s after their beat** (43.1, 43.3; 109.3, 110.1; 143.1, 143.2; 153.3, 153.4) | grace; restated | yes, if the sequence does fire late (see below) |
| **reload** (15 rounds; a two-hit costs 2, a four-hit 4; a seam = 1.2 s or more with nothing due, enemy or obstacle) | | not run | 18 pulls with no seam, 141.3-146.4 | **45 seams, marked in bars.csv as `reload` rows; 215 pulls; the magazine never empties; fewest rounds left before a seam: 1 (at 51.3, the brute in the great door, and at 82.4), then 2 (123.3)** | never empty | yes, with a margin of one round twice |
| bars 109-152 beside slice H (43 shots / 73 pulls / 862 aim / 23.9 leans / 19.9 punches) | | 35 / 49 / 664 / 18.9 / 27.9 | 51 / 61 / 1,635 / 23.7 / 28.7 | **53 / 61 / 1,652 / 22.7 / 22.7** | | pulls still under H |

Windows, v3: `0-7:0.15 8-15:0.52 16-23:0.60 24-31:0.85 32-39:1.07 40-47:1.10 48-55:0.92 56-63:0.96 64-71:1.21 72-79:1.34
80-87:1.14 88-95:1.36 96-103:0.40 104-111:0.52 112-119:0.88 120-127:1.32 128-135:0.90 136-143:1.50 144-151:1.56
152-159:0.99 160-167:0.39`. The loudest five bars (136-140) rank 3rd of 34 (v2: 1st): the peak now has one heavy
punch where it had three.

Per section, v3: shots a minute / aim: chant 13 / 563; strings 54 / 1,721; break1 73 / 1,515; theme 54 / 1,518;
bridge 65 / 2,571; drop1 65 / 2,376; break2 46 / 1,629; hush 0; walker 22 / 983; stomp 52 / 1,087; drop2 73 / 2,421;
escape 30 / 1,269.

The calibrated rules (the critic's paper rules and the calibrated gates): P9a, P9a', P9b, P9c (a firing pop-in
appearing inside 5 m), P9d, P9e, P9f: all 0. P9j (a mover that stops 1.2-4 m off the centre line and fires): 0.
P9f' (a mover firing before its beat from 2.5-5 m): 16, every one a man he punches (the owner's ask). The rules12
detector B (stands still 1.2-5 m off in the second after its beat, armed): 33, of which 0 are runners: 28 near
standers and 5 gatekeepers on thresholds; it is the measure on which the built-in levels' own near men
(`BeatSpawn_Stationary`) are counted. Pairs on one sight line: 22, all one above the other on real structure.

Known and left: the last two men of the walker's row (135.2, 135.3) would fire around the first punch of the triple
at 136 if left alive (a dropped man fires a second after landing; no stock dropped man is harmless). The rider's
late fire is the stock `rideLate` sequence, whose fire time is not measured in this project: if it fires on or
before the beat, use the game's non-firing gallop for all eight. Magazine margins of one round at 51.3 and 82.4
assume no misses.
