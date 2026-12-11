# Figures: a catalogue of what the game's own levels do, and how to find it

Read this before you stage a body score ([body_score.md](body_score.md), section 5). It names the figures the
built-in levels use, in this project's words: what each is good for, how it feels in the body, its beat template, and
the query that finds real passages of it in your own copy of the game.

The numbers here are pooled over the 43 built-in Hard levels: medians and the 10th to 90th percentile, and in how
many levels a figure is found. No level is named, and nothing here rebuilds a passage. The same numbers are in
`gunkata/data/reference/figures.json`, which the search prints when it has no index.

## Two ways to use it

**With the game's data** (the real passages). Read your own game once, then index it:

```sh
.venv/bin/python -m gunkata study --game-file "/path/to/main.2105.com.cloudheadgames.pistolwhip.obb" --only charts
.venv/bin/python -m gunkata study --game-file "/path/to/Pistol Whip" --only charts        # or the Steam game folder
python3 -m gunkata study patterns index
```

The charts step takes seconds (the whole study about 10 minutes); the index under a second. Both write only to
`local-data/study/` ([../study.md](../study.md)). Then:

```sh
python3 -m gunkata study patterns search --figure duck_punch --gaps 1        # a named figure, ranked by its gaps
python3 -m gunkata study patterns search --moves "0 shot, 0.5 shot, 1 punch, 2 lean-left, 3 duck"
python3 -m gunkata study patterns search --score local-scenes/motion/song/moments.cues.txt \
  --bpm 120 --offset 0.17 --from 92 --to 99                                 # a stretch of a tap-out or a body score
python3 -m gunkata study patterns search --braid --tempo 128                 # the densest stretches mixing all three verbs
python3 -m gunkata study patterns search --tags --where above,below --min-moves 3
python3 -m gunkata study patterns remix --level LEVEL --at SECONDS --moves "0 shot, 1 punch, 2 duck" --bpm 120 \
  --csv local-scenes/KEY.remix.csv
```

Every match prints its level, its time, its gaps, each cue's verb, enemy, arrival and stand, its rhythm cost, and how
many matches there are in how many levels (the line a written allowance can cite: "found in 15 of 43 levels").
What the search prints is the game's chart data: keep it in `local-scenes/`, write lifts in your own words, and never
put a level's name or rows in the repository.

**Without the game.** The search says there is no index and prints the templates below. Use them as the shape of a
figure (verb order, gaps, where the men stand); you will not have a concrete passage to copy staging from.

## How the library reads a chart

- An enemy is a **punch** when it is a shield guard or stands within reach at its cue (5.5 m ahead or less, 2 m or
  less to the side, not raised); every other enemy is a **shot**.
- Obstacles at one instant are one **dodge**: a **duck** (a bar or a tunnel), or a **lean** with the side the body goes.
  A post on the left sends the body right (`leanR`); a post in the middle, or posts on both sides, leave it free (`lean`).
- A dodge of the same kind 0.6 beats or less after another is **held**, not a new move: a run of bars half a beat apart
  is one long duck. Held dodges count in the figures, not in the rhythm search or the braid numbers.
- A stand is where the enemy is at its cue: side (x), height above the track (y), distance ahead (z), in metres.
  Arrival comes from the behaviour's name: run, pop (appears in place), drop, fly, ride, fixed (a turret).
- **Moves a bar** counts instants that ask for something, not enemies: three men due together are one move.

## The figures

Each figure: what it is, what it is good for, how it feels, its template, and its query. A template line reads
"median (p10 to p90)". Gaps are in beats unless the entry says seconds.

### Dodge, then strike

**duck_punch**: a duck, then a punch as the body comes up. Found in 15 of 43 levels. Template: duck, punch 1 beat
later (1 to 2); the man ends about 1.4 m ahead in the middle of the lane, and comes on a run four times in five.
Good for: answering a drop or a stop in the music with a squat and a release. Feel: the strongest single move in the
game; the punch rewards standing up. `--figure duck_punch`

**duck_punch_punch**: the same, then a second punch 2 to 4 beats later. Found in 5 of 43 levels. Template: duck,
punch 1 beat later, punch 3.25 beats after that (2 to 4); both men end 1 m ahead in the lane. Good for: the last
statement of a duck-and-punch ladder. Feel: a squat and two blows; a workout. `--figure duck_punch_punch`

**lean_punch_follow**: a lean, then a punch on the side the body went to (or straight ahead). Found in 14 of 43
levels. Template: lean, punch 1 beat later; the man stands in the lane about 3.8 m ahead, popping in about half the
time. Good for: the project's rule that the punch after a dodge arrives where the dodge leaves the body. Feel: the
lean loads the swing. `--figure lean_punch_follow`

**shot_lean_punch**: a lean, a shot, then a punch before the next dodge. Found in 13 of 43 levels (too varied for a
shipped template). Good for: a three-verb cell on a call-and-answer phrase. `--figure shot_lean_punch`

### People inside the dodge runs

**duck_in_lean_run**: lean, duck, lean. Found in 17 of 43 levels. Template: 1 beat (0.75 to 2) between each. Good
for: breaking a run of leans so the legs work; the squat is the effort players ask for. Feel: side, down, side.
`--figure duck_in_lean_run`

**duck_lean**: a duck, then a lean. Found in 23 of 43 levels. Template: lean 1 beat (1 to 2) after the duck. Good for
the end of a duck figure. `--figure duck_lean`

**shots_in_lean_run**: a lean, a shot, the next dodge. Found in 9 of 43 levels. Template: lean, shot 1 beat later
(0.5 to 1), lean 1 beat after that (0.5 to 1); the man stands 3 m to the side, about 9 m ahead, running in three times
in five. Good for: the loudest passages, which a run of dodges with nobody in it wastes. `--figure shots_in_lean_run`

**pingpong**: lean one way and shoot on that side, lean back and shoot on the other. Found in 6 of 43 levels.
Template: lean, shot half a beat later (0.5 to 1), lean 2 beats after that (1 to 3), shot half a beat later; the men
stand 3.5 to 4 m to the side and close, 3 m ahead, often turrets. Good for: a dodge-turn-shoot exchange on a riff
that answers itself. Feel: the torso turns with each lean. `--figure pingpong`

**shot_before_lean**: a shot due 0.25 to 0.5 s before a lean, on the side the lean goes to. Found in 19 of 43 levels.
Template: 0.43 s (0.27 to 0.48) before the lean; the man 5 m to the side, 12 m ahead, running in two times in three.
Good for: aiming into the lean; the shot points the body where it is about to go. `--figure shot_before_lean`

**shot_before_duck** and **lean_shot_duck**: a shot just before a duck, the man low and far (7 and 1 of 43 levels:
no template). Good for: a shot on the beat before the bar, seen over it. `--figure shot_before_duck`

### Rows and what ends them

**sweep_then_rusher**: a sweep of four or more shots moving one way, then a close runner. Found in 14 of 43 levels.
Template: the sweep spans 4 beats (2.5 to 4.5), the runner 2 beats (0 to 2) after its last man; the row stands raised
about 4 m, 4.5 to 6 m to the side, 12 m ahead; the runner always runs and ends 1 m ahead. Good for: a long phrase
that ends on a hit. Feel: the aim travels across, then the arm comes back for the blow. `--figure sweep_then_rusher`

**row_then_guard**: a raised row of four or more shots, then a shield guard by its end. Found in 9 of 43 levels.
Template: the row spans 2.6 beats (0 to 5); the guard is due about a beat before its last man (2 before to 3.25
after) and ends 1 m ahead, running in. Good for: closing a row with a punch the design depends on (it must be a shield
guard). `--figure row_then_guard`

**drop_after_row**: a raised row of three or more, then a man dropping in (7 of 43 levels: no template).
**drop_sweep**: four or more drop-ins 0.5 to 1.1 s apart (3 of 43). **row_rusher_duck** and
**low_row_raised_heavy** (1 of 43 each). Rare: one idea for one passage, not a habit.

### Groups

**volley**: three or more shots due inside half a beat. Found in 39 of 43 levels. Template: all on one instant; men 3 m
to the side, 12 m ahead, a fifth of them flying. Good for: a hit that lands on everything at once (a stab, a cymbal).
`--figure volley`

**mirrored_pair**: two shots due together, mirror images across the lane. Found in 41 of 43 levels. Template: one
instant, 3 m either side, 12 m ahead. Good for: a downbeat; the simplest synchronized group. `--figure mirrored_pair`

**standing_guard**: a shield guard that pops in to stand, with another punch beside it. Found in 7 of 43 levels.
Template: the other punch about a beat before (3 before to together); the guard stands about 12 m out and is seen
long before it is due. Good for: a heavy in the path, seen from far off. `--figure standing_guard`

**punch_chain**: three punches 2 beats apart. Found in 17 of 43 levels. Template: 2 and 2 beats; each man ends 1 m
ahead, within half a metre of the middle, running in four times in five. Good for: the top of a level, one blow a
half bar. Keep one punch target approaching at a time. `--figure punch_chain`

### Endings

**last_duck**: the level's last dodge is a duck, with a shot or punch before it. Found in 9 of 43 levels (no
template). `--figure last_duck`

## Braids: every note a move

At the loudest, most driving passages the project wants every tapped note to be a move, with the verbs braided
(shot shot, punch, dodge shot, punch, dodge, dodge), not a run of dodges. The built-in levels do this rarely, so a
braid is a choice, not something to copy wholesale. Pooled over the built-in levels, one-bar stretches sliding by
half a bar:

| tempo | levels | peak bars: moves a bar | peak bars with all three verbs | one-bar stretches with all three verbs | their moves a bar |
|---|---|---|---|---|---|
| under 110 BPM | 9 | 6 (5 to 8) | 4 % | 5 % | 4 (3 to 5) |
| 110 to 130 BPM | 17 | 4 (4 to 8) | 15 % | 4 % | 3 (2 to 4) |
| 130 to 150 BPM | 8 | 4 (4 to 4) | 3 % | 1 % | 2 (1 to 3) |
| 150 BPM and over | 9 | 4 (4 to 6) | 7 % | 4 % | 3 (2 to 4) |

"Peak bars" are each level's densest twentieth of bars. Read it this way: the built-in peaks reach four to eight
moves a bar, but they are mostly one verb (a volley, a run of posts); bars that braid all three verbs carry two to five
moves. A braid of eight moves a bar is denser than anything the built-in levels do with three verbs; the firm limit is
what one right hand and one torso can do (CLAUDE.md, the project's rules), checked by the body model.

To find the densest braids at your tempo: `search --braid --tempo 128` (one-bar stretches, all three verbs, densest
first; `--bars 2` for two). To fit them to your taps: `search --score TAPS --bpm ... --from ... --to ... --braid`,
which keeps windows that put a cue on every note and ranks them by how mixed they are.

## The remix step

`patterns remix --level LEVEL --at SECONDS` takes the passage a search found and fits it onto your score's notes. The
notes and the source's cues are aligned in order; each note takes its cue's enemy or obstacle and stand, and every
change is written beside it:

- **kept**: the source does what the note asks (with every man due together on it).
- **shot turned punch**: the man becomes a shield guard coming on a diagonal from his side, ending 1 m ahead in the
  path. **punch turned shot**: pushed back to 9 m or more, on his side.
- **lean turned duck**, a lean's side swapped: the obstacle changes; check the dodge rules again.
- **borrowed**: no cue of the right verb there; the stand of the nearest one in the passage is reused.
- **invented**: the passage has nothing of that verb. Find another source, or stage it yourself and say so.
- **dropped**: a source cue no note takes.

`--mirror` mirrors the source left to right. `--csv` writes the table under `local-scenes/`. The table is a
suggestion: the designer puts each man on an anchor of the place (CLAUDE.md, step 4) and writes the lift down in
words, with what is different on screen.

## What does not work

- Whole passages transplanted with their own timing fought the music; lifts in name only changed nothing on screen
  ([body_score.md](body_score.md), section 5). Fix the rhythm first, then lift one idea a passage.
- A high rhythm cost is no reason to keep a passage, and a low one is no reason to use it: the search ranks fit, not
  fun. Read the top few as ideas.
- Matches near the start of a level, or in a level whose grid is off its music, can be misplaced by a beat.
