# The gates: `python3 -m gunkata gates`

One command runs every desk gate on a built level and prints them in three tiers. It reads the ZIP; it builds and
changes nothing.

```sh
python3 -m gunkata gates "local-scenes/Song - World.zip" --motifs local-scenes/song.motifs.csv [--kind built|open|punch]
python3 -m gunkata gates "local-scenes/Song - World.zip" --design KEY        # the design folder's motifs.csv
```

About two minutes a level (the sight checks are half of it; `--skip-sight` leaves them out while iterating). The
measurements are cached in `local-scenes/.gates-cache/` by the ZIP's path, size and time. `--json OUT` writes every
gate with its offenders. The exit status is 1 while a FIRM gate fails. The first line says which bounds were used:
the shipped aggregates (`gunkata/data/reference/gates.json`, its `after_build` block) or your own study's
([study.md](study.md)).

## Tiers

**FIRM: never bends.** Fix the level.

| gate | what | bound |
|---|---|---|
| S1 | sight lines: `tools/check_sightlines.py --lean 0.4` MUST FIX lines (hidden at its beat; floating) | 0 |
| S2 | the eyes (`gunkata/body/eyes.py`): targets an honest player cannot see in time (UNSEEN) | 0 |
| S3 | the body share: an enemy with under half of his body visible when he is due (`check_sightlines.py`'s MUST FIX `body`; the eyes report the same share) | 0 |
| W5 | median width of the openings enemies appear in | 0.75-2.75 m (after-build 1.0-2.0) |
| P7c | shot targets more than 60 degrees off the view at their beat | at most a few % |
| P9a-P9f | the fire rules: pop-ins firing within 0.25 s inside 4 m or 0.5 s inside 7.5 m; firing pop-ins appearing inside 5 m; runners firing within 0.5 s of spawning inside 9 m; standing or moving shots from inside 2.5 m | the built-in levels essentially never do these |
| R1a | single pistol: two punches under 0.35 s apart, outside a declared one-swing group (two or three shield guards in reach, within 0.30 s, side by side within 0.7 m and 0.3 m in depth, nothing else struck within 0.35 s of the group: declared by a shared `run_tag` in the design's `bars.csv` or `--one-swing T0,T1[,T2]`) | 0 |
| R1b | single pistol: a punch under 0.30 s after a shot | 0 |
| R2 | a punch the level depends on (a motif statement the design answers with a punch) is a shield guard | all |
| R3 | a 4-hit enemy that is shot stands alone: nobody else due within 0.6 s | 0 |
| R4 | close runners keep coming: movers that stop 1.2-4 m from the player, off the centre line, and fire from there | at most 6 (the built-in levels' 0-6) |
| R5 | every confirmed motif statement has an answer within half a beat (a punch, a dodge or anything, as the table says) | all |
| R6 | the first tempo section starts within the first beat of the song (a level whose first section started 2.4 beats in froze on load in the headset; every built-in chart starts at the very start: [lessons/mistakes.md](lessons/mistakes.md), 19) | 1 beat at most |

The R gates are this project's rules for a good level, from a player's verdicts in the headset (lessons/verdicts.md).
The built-in levels do not all keep them: many have no shield guards at all, half their 4-hit enemies have company,
few of their runners end in the player's path, and their favourites answer motifs only by chance. They are firm here
because breaking them is what made levels feel wrong in this project's playtests, not because the game requires it.
R2 and R5 need a motif table (`--motifs` or `--design`): without one they print N/A. R6 is not a play rule: it guards
whether the level loads at all, and it reads only the ZIP's chart file.

**BOUNDED: inside the built-in range.** Calibrated on the 43 built-in Hard levels (pooled; the shipped
`after_build` bounds). A failure is fixed, or kept with its design reason in the level's `checks_allow`.

- W2a, W2b: street-width share; a wall within 2 m over the non-open route.
- P1a-P1c: out of nothing (appears with nothing 1 m tall within 2 m), in built stretches and in open ones.
- P2a, P2b: hidden when it appears; runners that start hidden or at structure.
- P3a-P3c: runners crossing the lane, where they end.
- P4a-P4c: groups on one beat: both sides, width, one depth.
- P5, P6a, P6b, P7a, P7b: width of the stage, the near band of shot targets, angles.
- P8a, P8b: air (seconds a minute with no readable enemy) and gaps over 4 s.
- P9g-P9i: pairs, files and towers on one sight line.
- C1-C6: obstacles on whole beats (95 % or more); the longest stretch with nothing to do (17 s or less); stretches
  over 8 s (4 or fewer); enemies that threaten (85 % or more); a gentle opening (at most 4 due on one beat in the
  first 8 bars); bars with 3 or more dodges and 4 or more enemies (6 or fewer).

**DESCRIPTIVE: reported only.** W1 (the route as places), W3 (changes of scale), W4/W6/W7 (checklists a human
answers), D1 (the raw fire detectors of `gunkata/gates/fire.py`), D2 (enemies due in arm's reach that are not
shield guards: optional punches), D3 (the body share under 70 % when due, or under half at appearance:
`check_sightlines.py`'s WARN `body` lines; its offenders are in `--json`).

## The body share (S3, D3)

A visible head is not a visible enemy. S1 and S2 count an enemy as seen when its torso or head is, so a raised
man standing back from his ledge's edge, who shows only the top of his head over the lip, passed both; the player
found him in the headset ([lessons/mistakes.md](lessons/mistakes.md), 18). The body share is measured on 15 points
(3 across his width by 5 heights, from 0.1 m above his feet to 0.2 m under the top of his head), each a ray from one
upright eye 1.65 m up on the lane's centre line, at a pop-in's appearance and when he is due. See-through
materials let rays through; a share stopped only by one of the game's pillars or bars is judged at a 0.4 m lean
past it, as S1 judges the torso and head. One function computes it for both checks
(`tools/check_sightlines.body_measure`).

- **S3 (FIRM)**: under 50 % when due. Nobody you are meant to shoot shows only his head.
- **D3 (DESCRIPTIVE)**: under 70 % when due, or under 50 % at appearance (partly hidden at appearance is normal in
  the built-in levels, so appearance alone never fails). `gunkata/data/reference` has no pooled built-in range for
  the share, so D3 is reported, not bounded. A range should be derived later from a local study
  ([study.md](study.md)) by measuring the built-in levels' enemies the same way; do not invent one.

The fix is in the place: stand a raised enemy at the front edge of his foothold with no lip in front of him
([layout.md](layout.md)), widen the doorway or move the pier that clips a side-stander.

## How it measures

- `gunkata/gates/place_gates.py`: the study's place gates (W1-W7, P1-P9) on the ZIP voxelised on the study's 0.5 m
  grid (`gunkata/study/layout/grids.OursGrid`), the staging of every enemy (`gunkata/study/layout/analyze`), the event
  chart on the ZIP's own tempo grid (`gunkata/study/pack`), the reviewers' desk camera (`measure_look.py`) and the fire
  detectors (`fire.py`). It is the private study's code, ported; on the Ringfall take-4 build it gives the same value,
  status and offenders for all 36 of its gates as the original, and `fire.py` the same A, B and C lists.
- `gunkata/gates/rules.py`: R1-R5, C1-C6 and D2 on the same event chart.
- The sight checks call `tools/check_sightlines.py` and `gunkata/body/eyes.py` as they are.

## Desk tools beside the gates

Each of these was written after a fault the gates passed and the person found ([lessons/mistakes.md](lessons/mistakes.md),
items 19 to 41). They are not in the gate command yet; run them on every ZIP you send, read their output, and report it.
The exit status is 1 while any MUST FIX line (or rule breach) remains, unless the line says otherwise.

| tool | what it catches | command |
|---|---|---|
| `tools/check_lane.py` | the player's body passing through solid scenery (a table, a counter, a tiny gap) | `python3 tools/check_lane.py ZIP` |
| `tools/check_doors.py` | an enemy's body and shoulders through a door, gate leaf or hatch that has not been open for half a second | `python3 tools/check_doors.py ZIP` |
| `tools/check_duck_window.py` | anyone due from 0.7 s before to 1.0 s after a duck's or lean pillar's contact who is not the punch right after it | `python3 tools/check_duck_window.py --zip ZIP` |
| `tools/check_multihit_view.py` | a two-hit (four-hit) enemy to be shot with under 0.9 s (1.3 s) in view before he is due, or a four-hit with company | `python3 tools/check_multihit_view.py --zip ZIP` |
| `tools/check_punch_end.py` | a punch target whose run crosses the lane centre before he is due, ends more than 0.3 m off the centre (0.6 m on the side a dodge beside him leaves the body) or more than 1.5 m ahead | `python3 tools/check_punch_end.py ZIP [--centre 0.3] [--side 0.6] [--reach 1.5]` |
| `tools/check_runner_blocks.py` | a man to be shot hidden behind another enemy's body at his due time or for 0.1 s or more in view, or run through by one | `python3 tools/check_runner_blocks.py ZIP [--all]` |
| `tools/check_pillar_gap.py` | opposite-side lean posts under 0.45 s apart, or a lane that closes to under 0.5 m as a body passes them | `python3 tools/check_pillar_gap.py ZIP [--min-gap 0.45]` |
| `tools/check_obstacle_warning.py` | an obstacle (and the prop over it) in view, in place and unhidden for under 1.0 s before contact (1.3 s for the first of a group), or one that moved in from more than 50 degrees overhead | `python3 tools/check_obstacle_warning.py ZIP [--all]` |
| `tools/check_fire_through_obstacles.py` | a shot line through an obstacle collider, present whether or not its prop has arrived, at the man's due time or for 0.3 s of the 0.9 s he is shot in; `--final START` lists aim steps over 35 degrees (REACH) | `python3 tools/check_fire_through_obstacles.py ZIP [--all] [--final 95]` |
| `tools/check_eager.py` | for a player who shoots each man as soon as he is in clear view, punches on the beat and dodges at contact: every stretch of 1.9 s or more with nothing to do in mid or loud music (a rest in quiet music is kept). Zero here, and in every check above, means fair, not intense. | `python3 tools/check_eager.py ZIP --design KEY [--eyes EYES.json]` |
| `tools/frame_colour_audit.py` | as-headset frames: gold share over about 15 %, one flat face over about 30 % of the view, large areas brighter than 0.8 | `python3 tools/frame_colour_audit.py ZIP [--step 2]` (descriptive) |
| `tools/variety.py` | figure types per part on paper: one type over about 40 %, neighbouring parts alike, one distance band over a third | `python3 tools/variety.py KEY` (descriptive) |
| `tools/frame_strip.py` | one as-headset frame a second with the enemies on screen counted, for you to look at | `python3 tools/frame_strip.py VIDEO ZIP --honest HONEST.json --start 0 --stop 60 --out strip.png` |
| `tools/lift_fidelity.py` | whether a lifted part still resembles its built-in source, against random passages | `python3 tools/lift_fidelity.py ZIP --at SECONDS --beats N --source PACK.json --source-beat B0 [--baseline-dir DIR]` |

Draw desk frames as the headset shows them: `--as-headset` on `tools/preview_scene.py` and `tools/review_level.py`
leaves out the red collider boxes of the kit's hidden obstacle set, so you see only shells and props.

## What the gates cannot see

Fun, whether a figure suits its music, whether a place reads as itself, colours in the headset, motion that looks
like a glitch: those need the desk video, the cue clip and, at the end, one headset run (CLAUDE.md).

`--design KEY` reads the design’s motifs and places; W1 lists the declared places.
