# Ringfall: a level made the new way, from brief to desk review

This folder is the project's worked example. It follows one level, **Ringfall**, from the first conversation to the
last desk review, and keeps the documents each stage produced. Read it before you design your first level: it shows
what each step of the workflow looks like when it is done properly, what went wrong at each step, and why each change
was made.

Ringfall is a level for a drum and bass version of the Halo theme (174 BPM, 164 bars, about 3 min 46 s). It is
written to replace the project's earlier Halo level, *Ring Assault*, and it is meant to be **the project's reference
level**: the first one made place first, from a written design, with every check run before anyone put on a headset.

**Status at the time of writing: desk-checked only. Ringfall has NOT been played in a headset.** Everything in this
folder that says "works" or "reads" was judged from measurements, desktop renders and a desk video. Whether it is fun,
fair and readable on the body is still unknown. [09_review.md](09_review.md) ends with a section for the owner's
headset verdict, to be filled in after he plays it. Ringfall replaces Ring Assault only after that verdict.

The level code is in the repository: `gunkata/levels/halo_ringfall.py` (the places, the anchors and the fixes that
moved them), `gunkata/levels/halo_ringfall_dress.py` (the dressing, the obstacle shells and the chart built from the
design's rows) and `gunkata/levels/halo_ringfall_anchors.json` (every enemy, obstacle, set piece and reload seam of
the design, as world coordinates). The song is not in the repository and never will be.

## Why the old workflow was replaced

The project made nine levels with the old workflow: an automatic first draft of the chart, a world built round it,
then rounds of fixing rows one by one and sending each round to the headset. **It produced subpar results**, in the
owner's words, and it is superseded. Its faults showed up in every level:

- Enemies stood beside the lane in mid-floor, with scenery merely nearby. The game's own levels put an enemy IN
  something (a doorway, a gap, under an arch) or ON something (a wall top, a balcony, a plinth), or in a plain
  formation on an empty stage. A chart written first has nowhere for its enemies to come from.
- Every level sat at the same middle width of street. The built-in levels commit to a kind of place: tight
  corridors, halls, or open stages, and change between them on the music's biggest moments.
- Fixing rows one by one "kept inching closer" and never arrived. The owner's diagnosis after a day of row fixes:
  the core issue is "level design and enemy placement inside that design".
- Headset rounds were the test loop. Each one costs the owner an hour, and he said so: "I really can't keep putting
  on the headset all the time just to be disappointed."

The new order is: **hear the song, ask the person, design on paper, critique the paper, build the places empty,
dress them, put every enemy on a named anchor, run the gates, review the whole built level at the desk, and only then
ask for one headset run.** Ringfall is the first level made in that order. Every stage below exists because skipping
it cost a headset round on an earlier level.

## The story, stage by stage

### 1. The brief ([01_brief.md](01_brief.md))

The theme was given (a ring world: crash landing, the builders' halls, the escape) and the song was the existing Halo
level's. The seven questions of the conversation were mostly already answered by the owner's verdicts on earlier
Halo takes and test slices: punching is more fun than shooting a close enemy; close enemies must come at you on a
diagonal, threaten, and end in your path; a punch the design depends on is a shield guard; one figure restated and
grown beats a busy plan; the horn must be answered every time. Where nobody had said, the designer decided and wrote
the decision on the page.

### 2. Hearing ([02_hearing.md](02_hearing.md))

The song was mapped bar by bar from separated stems: twelve sections, the loudness of each, where the drums enter and
leave, two drops, three hits, five swells. **The one sound the level is built on, a deep horn in the lead layer, was
missed by the analysis entirely.** The owner found it by ear from a desk video of an earlier take ("those horn-sounding
thumps should almost certainly be punches"). It was pinned with layer clips and click tracks in about five exchanges
and no headset: a lone womp on beat 1 of eight bars, a triple three bars later on beats 1, 2.5 and 4.25, sixteen
places in all. That motif table is what the design answers exactly, every time.

### 3. Design on paper, version 1 ([03_design_v1.md](03_design_v1.md))

The designer chose the level's identity before any chart: every horn is a shield man you hit on the horn, and between
horns the level is about one idea, *they come out of doors*: three step out on one side and are shot, you lean round
what is in your way, and the man from the other side arrives in your path and is punched, which turns you to the next
three. Fourteen places in three acts, seven changes of scale on the song's seams, ten named figures, every enemy on a
named anchor. A composing script (not in the repository) wrote every bar from the figures
and checked the hard rules on paper: 0 problems. The owner read a one-page summary.

### 4. The paper critique ([04_critique.md](04_critique.md), first half)

A fresh reviewer agent, given only the design and the project's tools, read version 1 as a one-handed player bar by
bar, ran the body model on it and put each place beside the built-in levels' places. Its verdict: the first half was
the best Halo design yet; the second half leaned on one figure in one geometry (68 bars, 41 % of the level, every shot
at floor height, alternating sides); **the last drop, meant to be the top, scored below the first drop**; the gun did
too little (40 shots and 1,049 degrees of aim a minute against the reference levels' 49 and 1,676); and three places
resembled nothing the game builds. It named twelve required changes and nine suggestions, each with the exact rows.

### 5. Version 2 ([03_design_v2.md](03_design_v2.md))

The design took the critique: more shooting (none of the punches removed), near targets beside the lane in every
place after the first minute, the carrier figure given a different shape in each kind of place, the hall rebuilt as a
gallery, the last drop made the top, the ending made to move the body, the tight places made tight. On the owner's
instruction ("the proof will be whether the layouts feel like the real levels'"), the plan gained a first build
milestone: **the places built empty and checked before any enemy goes in.**

### 6. The outside critiques ([04_critique.md](04_critique.md), second half)

Two outside reviewers (other AI models), each given only copies of the one-page summary, the bars file and the
project's grammar, read version 2 independently. Both called the structure built-in quality. Both named the same risk:
**the paper treated one pistol hand as if it could clear four targets at once and punch four times in 2.4 seconds.**
Two independent readers that agree are a finding. Every point was adopted or rejected in writing, with a reason.

### 7. Version 3 ([03_design_v3.md](03_design_v3.md))

Version 3 changed rows, not places. Nothing is due two at a time anywhere; a shot and a punch are at least two beats
apart; punches for the one hand at least 1.38 s apart outside the horn's triples; close men stand in a door or beside
cover instead of running up and stopping; nobody fires from behind an obstacle; the riders became a figure of four
pairs that fire after their beat; a fifteen-round magazine was simulated and 45 reload seams marked. THE HIT became a
shield man, as the owner's own rule says. The world build spec ([05_world_spec.md](05_world_spec.md)) went to the
builder with it.

### 8. The places, empty ([06_places.md](06_places.md))

The fourteen places were built with no enemies, no obstacles and no shells, every anchor of the design carved or
raised as a real door, bay, balcony, ledge, pier, tower or stump. Then they were measured: by the same lane table the
project's study uses on the built-in levels, by whether every stand exists and is seen from where its enemy appears,
by how far the player sees. The first build failed on several counts (the shore measured as a side street, two of
ten shore stands did not exist, 66 of 252 stands were less than half visible on their beat). Seven laps later every
declared kind matched or was relabelled honestly, and 242 of 252 stands were seen.

### 9. Dressing

Scenery, shells in each place's own material, colour, the ring in the sky, the set pieces. Dressing must not close an
anchor, and the places check was rerun after it. The dressing is described in [06_places.md](06_places.md) and in
`halo_ringfall_dress.py`.

### 10. Enemies on anchors ([07_enemies.md](07_enemies.md))

The chart was built from the design's rows: every enemy refers to an anchor and stands on it. Where an anchor failed
in the real world (a start inside the great door's frame, a balcony behind the far gate's frame, a rider's track
through a colonnade), the enemy moved to the nearest placement that keeps the figure (same side, same beat), and each
move is written in the code with its reason. Nothing was invented to fit.

### 11. The gates ([08_gates.md](08_gates.md))

Every check of the workflow on the built level, and the two sight checks: the repository's geometric sightline check
and "the eyes", which plays the level with an honest player's leaning head. On the first build the summary reported
the eyes (0 unseen) and **left out that the repository's own sightline check failed with 31 enemies to fix**. The desk
review caught it. On the third take: 0 sightline faults, 0 path faults, 36 of 36 horn answers exact, the magazine
never empty.

### 12. The built review and the fix laps ([09_review.md](09_review.md))

A fresh reviewer looked at all 457 frames of a whole-level desk video and the gate outputs, and marked every bar beside
its paper mark. The unfair and samey bars of the paper were gone; the unclear ones had doubled, and nearly all of them
were sight lines: opaque shells, a beam that is a wall, centre pillars with a man due behind them. Two fix laps
followed. The owner watched the desk clips of the second take: "all this pretty much looks sick ...", and called it the
project's first top-tier level. He had not yet played it.

## What changed at each stage, in one table

| stage | the biggest change | why |
|---|---|---|
| brief | the horn is a shield man, every time | the owner heard it and nothing answered it |
| v1 | places first: fourteen places, seven scale changes | built-in levels commit to a kind of place; ours never did |
| critique of v1 | more gun, near targets after bar 85, a different shape per place, the last drop the top | the body model and the bar-by-bar read |
| v2 | the hall of partitions became a gallery; the empty-places check added | it resembled nothing in the game and hid its own enemies |
| outside critiques of v2 | one-hand rules on every row | two independent readers named the same risk |
| v3 | nothing due two at once; near men stand; reload seams | one pistol hand cannot do what the paper asked |
| empty places | the shore re-laid; stands made real; 186 to 242 of 252 seen | a stand that does not exist or cannot be seen is a broken figure |
| enemies on anchors | sixteen anchors moved, each with a reason | the real world put frames and lips where the paper had air |
| gates and review | shells made thin, centre pillars moved off men, riders fire on their beat | thirty-one enemies could not be seen |

## Files

| file | what it holds |
|---|---|
| [01_brief.md](01_brief.md) | the theme, the song, the seven questions and their answers, the sources and departures |
| [02_hearing.md](02_hearing.md) | the sections, the motif table, how the horn was pinned by ear |
| [03_design_v1.md](03_design_v1.md) | version 1: the owner's page, identity, places, figures, hard rules, the questions for a human |
| [03_design_v2.md](03_design_v2.md) | version 2: the owner's page, what changed and why, identity, places, figures |
| [03_design_v3.md](03_design_v3.md) | version 3: the owner's page, the one-hand rules, the numbers, the checks |
| [04_critique.md](04_critique.md) | the paper critique of v1, the two outside critiques of v2, and what was adopted or rejected |
| [05_world_spec.md](05_world_spec.md) | the world build spec, place by place, and the empty-places check |
| [06_places.md](06_places.md) | the empty build, its check, the laps that fixed it, the anchors file |
| [07_enemies.md](07_enemies.md) | how the chart stands on the anchors, a bars-table excerpt, every anchor that moved and why |
| [08_gates.md](08_gates.md) | every gate's output on the built level, and what each failure meant |
| [09_review.md](09_review.md) | the built review, the fix laps, the owner's desk verdict, and the headset verdict to come |

## A note on the documents

They are kept as they were written, with three kinds of change. Paths, dates and the names of tools that live outside
the repository are removed. Built-in levels are named in prose where the finding is clearer with the level it comes
from (the slalom corridor in Shred, the gold halls in Requiem, Nobody Wants You's ending), and the world spec names,
for each of our places, the built-in places it resembles, roughly where they fall in their levels and how ours
differs; their per-level tables of measures are left out. The game's own vocabulary (section types, stock sequence
names, enemy and obstacle names) is used as the game and its editor use it. And "the favourites", the built-in
levels the owner holds up as the best-feeling, are called **the reference levels**, with pooled numbers only. The numbers of Ringfall itself are all ours and are left in.
