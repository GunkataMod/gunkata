# 8. The gates

Every check of the workflow, run on the built level, with what each said and what was done about it. The numbers are
from the third take, the last build before this was written, unless a line says otherwise. Each gate is FIRM (the
owner's own complaints and physical impossibilities: it stops the level), BOUNDED (calibrated on the built-in levels:
inside their range passes, a few exceptions are normal, and the design wins when it fights one) or DESCRIPTIVE
(reported only).

**Never report a check as passed from its exit status.** On the first take the build summary reported the eyes
instrument (0 unseen) and left out that the repository's sightline check had failed with 31 enemies to fix. Both were
true; they measure different things. Read every output.

## The chart report (printed by the build)

243 enemies, 63 a minute; 58 obstacle beats over 232 s. The level ends at 231.54 s, the song cut there with a short
fade.

| place | seconds | enemies | a minute | moves |
|---|---|---|---|---|
| shore | 0.1-27.7 | 10 | 22 | 2 |
| pass | 27.7-38.7 | 11 | 60 | 4 |
| spans | 38.7-49.7 | 12 | 65 | 3 |
| landing zone | 49.7-60.8 | 15 | 82 | 3 |
| avenue | 60.8-71.8 | 14 | 76 | 3 |
| corridor | 71.8-82.8 | 15 | 82 | 4 |
| bridge | 82.8-93.9 | 12 | 65 | 2 |
| crossing | 93.9-115.9 | 31 | 84 | 3 |
| hall | 115.9-138.0 | 29 | 79 | 1 |
| control room | 138.0-149.0 | 1 | 5 | 1 |
| snow | 149.0-160.1 | 5 | 27 | 7 |
| pylon field | 160.1-182.1 | 26 | 71 | 11 |
| under the walker | 182.1-204.2 | 39 | 106 | 8 |
| the run | 204.2-231.5 | 23 | 51 | 6 |

Read against the music: 22 a minute in the quiet chant, 5 in the hush, the most under the walker (the last drop, the
top). The peak is 17 enemies in 8 s. No line starting `!` (a chart problem that stops the build).

## Accents

- **Strikes on a drum hit: 17 of 36.** The 19 without a drum are the horn's: the second and third shield men of every
  triple (beats 2.5 and 4.25), the two chant swells and the womp of bar 85, where the drums are silent. They follow the
  horn, which is the point ([02_hearing.md](02_hearing.md)). A strike check that reads only drums cannot judge a level
  whose punches answer a melodic motif; read the list, do not move the strikes.
- **Shots on a drum or a note: 180 of 207.** The 27 without are almost all in drumless passages (the chant, the
  strings, the theme of the hall's files on beat 3), timed to the map's bar heads, not to an ear. They are on the
  list of things to check by ear with the cue clip.

## Workout

1.8 squats a minute (4 deep, 3 shallow), 11.9 leans a minute. Strikes: 8 left hand, 8 right, 20 centre (9.3 a minute;
the shield men and the punch runners together). 19 spells of work (median 4.1 s, longest 35.9 s), 18 rests over 2 s
(longest 7.6 s, 50 s in all). Balance: leans 42 / 58 left and right, strikes 50 / 50, aim 46 / 54. No `?` line (no
side over 60 %).

## The two sight checks

**The repository's sightline check** (geometry, upright, at the moment each enemy appears and half a second later).

| take | MUST FIX | what they were |
|---|---|---|
| 1 | **31** | 8 behind opaque bow and duck shells; 9 behind the walker's beam lances or the walker; 9 behind centre-pillar shells; 7 behind scenery (a hull part, the corridor's bulkhead frames, pier parts) |
| 3 | **0** | 13 "acceptable" (on the open side of a pillar the lean uncovers) and 13 run-ins looked at: each starts behind the cover the design put at his start, which is the figure |

**The eyes** (an honest player's continuous sight with a leaning head, before each action): 0 unseen, 3 late (seen
0.25-0.3 s before they must be dealt with: two corridor door men at 52.2 and 56.2, and one rider at 152.3). With every
pane treated as opaque, 1 unseen. The late ones are on the list for the headset ask.

## Fire rules

All zero on the built level: no pop-in fires too soon at any range, no runner fires within half a second of spawning
inside 9 m, no standing shot from inside 2.5 m, no mover stops 1.2-4 m beside the player and fires. The runners that
fire on the run from 2.5-5 m are the men he punches, by the project's rule.

## Paths

0 MUST FIX (the first take had one: the guard of 59.1 passing through the bow of 60.3, fixed by moving the bow to
60.4). 4 warnings, each looked at: a runner grazing the great door's leaf by 6 cm for a tenth of a metre; two runners'
feet sinking into the walker's foot as it passes; a rider grazing a plate top by 10 cm.

## World

No part that rides with the player reaches past the draw depth. **39 `replay` lines** marked MUST FIX: tweened parts
(the falling lifeboat, the great door's leaves, the gates, the walker) that end the run away from their authored
place. In a headset test on a probe level (not Ringfall), props in their culling range were put back at rest on every kind of restart; these lines are
prompts, not faults (docs/worlds.md, "Set pieces must survive a restart"). They are on the headset list: play it,
restart from the pause menu, Replay from the results screen, quit and reload. One warning: 23 tween scripts run longer
than 2.5 s (the walker's walk is 58 s).

## Staging

9 raised men stand on a bare pad on a pole (bars 126-149, on the standing pylons of the pylon field and the last
drop). The design asked for broken pylons with a flat top; the build stood those men on a pad on a pole, and the
built review asked for real pylons under all nine. A handful of `nothing` warnings: men on the shore's wreck tails and on the
spans appear with nothing 1 m tall within 2 m of them (they stand on the tail or the span itself; the check looks for
something beside them). Both are known and listed for the next lap.

## The place gates on the built level

Run on the second take (the route measured as 13 stretches: side, tight, open, street, side, open, side, hall, open,
side, street, side, open).

| gate | value | range | reading |
|---|---|---|---|
| a wall within 2 m, share of the non-open route | 16.4 % | 14 % or more | pass |
| street-width share | 16.2 % | 53 % or less | pass: the level is not one long street |
| median opening an enemy appears in | 2.0 m | 1.0-2.0 | pass |
| out of nothing, tight and hall stretches | 16.0 % | 23 % or less | pass |
| runners starting hidden or at structure | 61.2 % | 55 % or more | pass |
| runners crossing (25 degrees or more) | 44.0 % | 8 % or more | pass |
| shot targets due inside 6 m | 19.7 % | 2-40 % | pass; 94 % of them beside the lane |
| beyond 45 degrees when first seen | 0 % | 3 % or less | pass |
| **hidden when it appears, outside open stretches** | **28.3 %** | **30 % or more** | **fail, just.** BOUNDED: the near men now appear in their doors in view by design (a second to see them before they fire) |
| **groups on one beat spanning both sides; their width; at one depth** | 0 % (one group of two) | 37 % or more | **fail, on purpose**: nothing in this level is due two at a time, the one-hand rule from the outside critiques. The rain lands together and is due one a beat |
| **gaps over 4 s** | 2 | 3 or more | **fail.** BOUNDED: 102 s from 14 to 116 s with no gap over 2 s without a readable enemy. The hush is the level's one long rest, as the music asks |
| air, seconds a minute in gaps over 2 s | 6.7 | 6 or more | pass |

Two of the three fails are the design winning over a bounded rule, written down as such. The third (gaps) is a
question for the headset: is the first half too long without a breath?

## Flow, beside the built-in Hard charts

| measure | Ringfall | built-in Hard: 10th / median / 90th |
|---|---|---|
| enemies a minute | 63.0 | 53.3 / 64.5 / 77.7 |
| strike share | 14.8 % | 0 / 0 / 12.5 % |
| body moves a minute | 13.7 | 3.0 / 11.4 / 25.4 |
| raised share | 36.7 % | 15.8 / 28.8 / 43.5 % |
| aim swing, degrees (median) | 26.1 | 11.8 / 19.4 / 30.1 |
| big swings (over 40 degrees) | 28.2 % | 4.9 / 16.4 / 40.4 % |
| strikes handed to a shot | 63.2 % | 0 / 0 / 50 % |
| rest bars (no enemy) | 26.4 % | 8.3 / 20.7 / 32.3 % |
| distinct bar shapes a minute | 23.3 | 13.2 / 18.8 / 23.1 |
| longest gap | 8.3 s | 4.6 / 6.4 / 16.6 s |

Above the built-in range on strikes: most built-in charts have no shield guards, so a punch-led level sits above them
on purpose. Every other figure is inside the range.

## The body model on the built chart (third take)

| measure | built | target or paper v3 |
|---|---|---|
| shots a minute | 47.0 | 46-54 |
| aim, degrees a minute | 1,584 | 1,500 or more |
| loud exertion | **1.12** | 1.15 or more (missed, by a little) |
| first drop / last drop | 1.31 / 1.43 | the last above the first: yes |
| worst body slack | -0.07 s | the sways, as in slice H |
| more than one due at an instant beyond declared pairs | none | none |
| punches; same-hand punches too close | 65; none under the floor | |
| a shot then a punch too close | none | |
| reload | never empty; fewest rounds left 0, once | the owner, of a magazine that ends a run at exactly zero: "kinda ok ... takes every bullet" |
| opposite wide leans under two beats | none | |
| **the horn** | **36 pinned, 36 shield men built; none off its beat; nothing else due on one** | 36 of 36 |
| sections that open with nobody on screen | the shore at 0.1 s, the control room at 138.0 s | both by design: the opening shows the world; the hush is empty |

The torso in loud bars fell from the paper's 0.92 to 0.72 of the reference levels', because centre pillars that hid
men were replaced by half-lane ones. The third take put half-lane leans back into the weakest windows to recover
some of it. The body evaluator's flags on the third take: stretches where the body could stand still and only the gun
works (the longest 30 s at the start, the chant, by design; then 10-15 s stretches in the landing zone, the bridge,
the hall's files and the start of the pylon field), and four places where the aim swings back and forth across the
lane three to five times running. Neither is a gate; both are passages to watch in the desk video.

## Tests

The repository's test suite was run on the third take; its log shows no failures or errors.

## What this stage teaches

- **Two sight checks, both read.** The geometric check finds what is behind something at a moment; the eyes find
  whether an honest player had time to see. A level must pass both, and the summary must name both.
- **A bounded gate that fails is a question, not a verdict.** Write down which design choice made it fail, and ask
  the headset if the choice is in doubt.
- **A FIRM gate never bends.** The horn (36 of 36), nobody firing unseen, nobody stopping beside the player and firing,
  one hand able to do it: these were never traded for anything else.
