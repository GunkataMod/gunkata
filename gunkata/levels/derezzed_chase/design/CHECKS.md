# Checks on the plan (paper checks: nothing was built)

## Problems (0)

none

## Notes (41)

- bars.csv row 23: beat is not a quarter beat.
- bars.csv row 24: beat is not a quarter beat.
- bars.csv row 25: beat is not a quarter beat.
- bars.csv row 26: beat is not a quarter beat.
- bars.csv row 27: beat is not a quarter beat.
- bars.csv row 28: beat is not a quarter beat.
- bars.csv row 30: beat is not a quarter beat.
- bars.csv row 31: beat is not a quarter beat.
- bars.csv row 32: beat is not a quarter beat.
- bars.csv row 33: beat is not a quarter beat.
- bars.csv row 34: beat is not a quarter beat.
- bars.csv row 35: beat is not a quarter beat.
- bars.csv row 38: beat is not a quarter beat.
- bars.csv row 39: beat is not a quarter beat.
- bars.csv row 40: beat is not a quarter beat.
- bars.csv row 41: beat is not a quarter beat.
- bars.csv row 42: beat is not a quarter beat.
- bars.csv row 43: beat is not a quarter beat.
- bars.csv row 44: beat is not a quarter beat.
- bars.csv row 45: beat is not a quarter beat.
- bars.csv row 46: beat is not a quarter beat.
- bars.csv row 47: beat is not a quarter beat.
- bars.csv row 48: beat is not a quarter beat.
- bars.csv row 49: beat is not a quarter beat.
- bars.csv row 51: beat is not a quarter beat.
- bars.csv row 52: beat is not a quarter beat.
- bars.csv row 53: beat is not a quarter beat.
- bars.csv row 56: beat is not a quarter beat.
- bars.csv row 57: beat is not a quarter beat.
- bars.csv row 58: beat is not a quarter beat.
- bars.csv row 60: beat is not a quarter beat.
- bars.csv row 61: beat is not a quarter beat.
- magazine down to 2 at 24.3
- magazine down to 2 at 29.2.5
- magazine down to 2 at 39.2
- magazine down to 1 at 40.1
- magazine down to 0 at 40.2
- P5 outside bounds: 0.0 (bounds 1.0 to None)
- P8a outside bounds: 1.4 (bounds 2.5 to None)
- 13 figures in bars.csv are not in the palette: DODGE AND WHIP; FLYER IN THE ARENA; FLYERS ON THE CUT; NEAR AND FAR IN THE GALLERY; PUNCH PUNCH SHOOT; RIDERS AND THE FAR BACKBEAT; THE BREAK; THE PINCER; THE POWER DROPS; THE RECOGNIZER LANDS; THE SWING; THREE THROUGH THE WALL; TOWER DOORS ON THE 3-AND
- 10 palette figures are never used: CUT TO GUARD; RIB; RIDER RETURN; THE CROSSER; THE GATE AND THE GALLERY; THE PINCER FROM THE STANDS; THE REZ ON THE RIM; THE SERVICE GATES; THE START; THE TOWER DOORS

## Identity numbers of the plan

```
{
 "enemies": 124,
 "per_minute": 72.1,
 "obstacles": 14,
 "obstacles_per_minute": 8.1,
 "in_reach_pct": 33.9,
 "guards": 42,
 "punch_runners": 0,
 "movers_pct": 71.8,
 "crossing_pct_of_runs": 82.5,
 "hidden_or_door_pct": 41.1,
 "near_band_pct_of_shot": 12.2,
 "raised_pct": 0.0,
 "grouped_pct": 4.8,
 "tiers_pct_1_2_4": [
  96.3,
  2.4,
  1.2
 ],
 "punches_per_minute": 24.4,
 "smallest_shot_to_punch_s": 0.38,
 "smallest_punch_gap_outside_triples": [
  0.5,
  "17.1",
  "17.2"
 ],
 "reload_seams": 21,
 "fewest_rounds_left_before_a_seam": 0,
 "trigger_pulls": 87,
 "body_moves_per_minute": 32.6,
 "air_s_per_minute": 1.4,
 "gaps_over_4s": 0
}
```

## Per section

| section | bars | loudness | enemies | a minute | punches | obstacles |
|---|---|---|---|---|---|---|
| opening | 1-5 | loud | 7 | 42 | 3 | 3 |
| drumless | 6-18 | mid | 41 | 95 | 25 | 0 |
| break_a | 19-20 | loud | 3 | 45 | 0 | 1 |
| drive_a | 21-25 | loud | 13 | 78 | 1 | 3 |
| drive_b | 26-29 | loud | 14 | 105 | 2 | 1 |
| crest | 30-32 | loud | 8 | 80 | 0 | 1 |
| cut | 33-34 | loud | 1 | 15 | 0 | 2 |
| return | 35-36 | loud | 9 | 135 | 3 | 0 |
| rush | 37-38 | loud | 8 | 120 | 2 | 0 |
| thin | 39-40 | loud | 4 | 60 | 1 | 2 |
| drumless_b | 41-45 | mid | 7 | 42 | 0 | 0 |
| restart | 46-47 | loud | 5 | 75 | 3 | 0 |
| final | 48-51 | loud | 4 | 30 | 2 | 1 |

## Bounded

bounds: shipped aggregates (run python3 -m gunkata study for your own)

| gate | measure | this design | bounds for mixed | built-in p10 / median / p90 | reference levels p10 / median / p90 | |
|---|---|---|---|---|---|---|
| P3a | movers crossing (25 deg or more off the lane axis) % | 82.5 | 8.0–None | 32.53 / 59.71 / 87.7 | 36.14 / 61.33 / 94.89 | ok |
| P5 | enemies at |x| >= 7.5 m % | 0.0 | 1.0–None | 2.09 / 7.89 / 14.62 | 2.98 / 5.18 / 10.82 | outside |
| P6a | shot targets due inside 6 m % | 12.2 | 4.0–36.0 | 2.53 / 8.61 / 44.94 | 3.51 / 33.22 / 48.01 | ok |
| P6c | enemies in reach when due (punch targets) % | 33.9 | 0.0–40.0 | 0.0 / 3.7 / 21.92 | 0.0 / 4.28 / 25.5 | ok |
| P7a | shot targets beyond 45 deg when first seen % | 0.0 | None–3.0 | 0.0 / 1.49 / 8.15 | 1.01 / 4.57 / 13.64 | ok |
| P7b | beyond 45 deg at the beat % | 1.2 | None–12.0 | 0.05 / 2.15 / 10.81 | 2.0 / 5.26 / 11.63 | ok |
| P7c | beyond 60 deg at the beat % | 0.0 | None–5.0 | 0.0 / 0.55 / 2.49 | 0.02 / 0.9 / 2.47 | ok |
| P8a | air: s a minute in gaps over 2 s with no enemy in view | 1.4 | 2.5–None | 5.07 / 12.65 / 24.36 | 4.11 / 12.14 / 23.18 | outside |
| P8b | gaps over 4 s | 0 | 0.0–None | 1.0 / 3.0 / 7.8 | 1.0 / 3.5 / 5.9 | ok |
| P9e | B: standing enemy firing by its beat from inside 2.5 m (count) | 0 | None–0.0 | 0.0 / 0.0 / 0.0 | 0.0 / 0.0 / 0.0 | ok |
| P9f | B: mover firing before its beat from inside 2.5 m (count) | 0 | None–0.0 | 0.0 / 0.0 / 0.0 | 0.0 / 0.0 / 0.0 | ok |
| P9f' | B: mover firing before its beat from 2.5-5 m (count) | 0 | None–0.0 | 0.0 / 0.0 / 0.0 | 0.0 / 0.0 / 0.0 | ok |
| P9j | B: mover that stops 1.2-4 m away, off the centre line, and first fires at or after its beat (count) | 0 | None–6.0 | 0.0 / 0.0 / 3.0 | 0.0 / 0.5 / 5.7 | ok |
