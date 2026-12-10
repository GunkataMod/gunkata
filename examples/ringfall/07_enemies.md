# 7. Every enemy on its anchor

Only when the places passed their check did the enemies go in. The chart is not written by hand at this stage: it is
built from the design's rows. `chart()` in `gunkata/levels/halo_ringfall_dress.py` reads every enemy of the anchors
file and places it in metres on its anchor, with its arrival, tier and sequence; every obstacle goes on its beat with
the prop that is its shell.

The rule of this stage: **where an anchor fails in the real world, move the enemy to the nearest placement that keeps
the figure (same side, same beat, a real anchor), and write down why. Do not invent a figure to fit, and do not move
an enemy off its anchor into the open.** The reason is the whole method: an enemy that stands nowhere is the fault the
method exists to remove.

## How a row becomes an enemy

Each enemy of the anchors file becomes one call to the chart's placement in metres: the nearest stock column and row,
and the offset from it (`dx`, `dy`, `dz`) to the exact stand. A runner faces along its run, from its start to its
stand. A pop-in's row is written its lead time before the beat, so it appears two beats early and is due on the beat.
No perch is added: the place itself is what the enemy stands on, and the build fails on a raised enemy with nothing
under it. Every sequence is stock: ordinary shooters (`__DefaultEnemySequence`), harmless runners
(`__DefaultEnemySequence_NoFire`), runners that fire on the run (`Run Forward_Shoot`, only for men he punches), pop-ins
(`BeatSpawn_Stationary`), dropped men (`__RobotLand`), shield guards (`__DefaultShieldRun`), riders
(`Gallop_Forward_BeatShoot`).

## An excerpt of the bars table: the gallery hall, bars 85-100

The design's table has one row per bar: the music, the place, the figure, everything due with its anchor, and what the
body does. This is the hall, the second break, in short form (the per-bar drum and loudness readings are left out).
x is metres right, "ahead" is metres ahead of the player on the beat.

| bar | s | music | figure | due (beat: who, where, anchor) | body |
|---|---|---|---|---|---|
| 85 | 115.9 | the drums stop for a bar; **horn, lone womp** | HORN GUARD | 1: the hall appears: dark, cold green, a balcony along each wall, lit doors under it, one figure with a shield under the arch ahead. 1: shield man, dead centre, from arch 1 | punch |
| 86 | 117.3 | the break again, thinner | FILE, LEAN, PUNCH | 4: a column standing in the aisle (a lean as the drums come back) | lean |
| 87 | 118.7 | | | 1: runt in the near door of the right wall, 5.6 m ahead, appears two beats early and waits a second before firing. 2: runt on the balcony above the next door, 4 m up, 9.5 m. 3: runt in the door after it, 12 m. Near, up, far, down one wall | aim |
| 88 | 120.1 | **horn, triple** | HORN GUARD | 1, 2.5, 4.25: three shield men from arch 2: left, right, centre; one punch per womp | 3 punches |
| 89 | 121.5 | | FILE, LEAN, PUNCH | 3: runt in the near door of the left wall, 3.6 m (a near man). 4: runt on the left balcony, 4 m up | aim |
| 90 | 122.8 | | | 1: runt in the far left door. 3.5: runt runs 5 m from cover in the right wall's door, 40 degrees across, ends in the path at x 0.5, 1 m ahead, firing on the run: on the kick | punch |
| 91 | 124.2 | | | 2: near runt, right door, 4.6 m. 3: champion on the right balcony, 8.5 m. 4: runt in the far right door, 11 m | aim |
| 92 | 125.6 | | | 2: runt in the left door, close (a near man). 3: a deep duck under a beam of hard light across the aisle | duck |
| 93 | 127.0 | **horn, lone womp** | HORN GUARD | 1: shield man from arch 3. A reload seam after it | punch |
| 94 | 128.4 | | FILE, LEAN, PUNCH | 1: runt, near left door, 5.6 m. 2: champion on the left balcony, 9.5 m. 3: runt, far left door, 12 m | aim |
| 95 | 129.7 | | | 1: runt from the right wall's door to the path, on the kick: he ends the file and turns the player right. 3: runt up on the left balcony, where the punch turned him from | punch |
| 96 | 131.1 | **horn, triple** | HORN GUARD | 1, 2.5, 4.25: three shield men from arch 4: right, left, centre | 3 punches |
| 97 | 132.5 | | FILE, LEAN, PUNCH | 3: near runt, right door, 3.6 m. 4: champion on the right balcony, 7.5 m | aim |
| 98 | 133.9 | | | 1: runt, far right door. 3.5: a heavier man, a champion, from the left wall's door to the path, on the kick. A reload seam | punch |
| 99 | 135.2 | the break falls away | GATEKEEPER | 3: brute alone on the threshold of the control room gate, against its gold slit of light | aim |
| 100 | 136.6 | | | rest; the control room gate opens | - |

Read it as the player: a file down one wall, always near, up, far; the horn's men down the open aisle, never in a
file's line of fire; the punch from the other wall that turns him to the next file; the file after each triple
starting late (beat 3), two beats clear of the last shield man; and the heavy alone in the gate with nothing else due
for a second either side.

## Every anchor that moved, and why

Sixteen enemies moved one by one, each in the `FIXES` table at the head of `halo_ringfall.py`, which keeps the old
value beside the new so the build report can list each before and after.

| bar.beat, side | moved | why |
|---|---|---|
| 49.4, right | his start moved out of the gap from the side (x 7.6) | his 5 m run began inside the great door's frame (the empty-places check, stands exist) |
| 50.4, left | the man on the broken base moved in front of the door's frame (z 212.5) | the same frame stood across his run |
| 82.1, 82.2, 82.3, 82.4 | the four men of the climb's top moved along the route to z 344.3 and 345.0, clear of the gate | the balconies of pier 6 were behind the far gate's frame |
| 43.1 left, 43.3 right | the riders moved inside the colonnade (x ±2.9) | their tracks ran through the spire bases |
| 54.3, left | the wall-top man stepped out 0.3 m (x -1.5) | his ledge hid the window man behind him (second take) |
| 110.3, both sides | off the walker's beam line (x -9.0 and 7.5) and half a beat earlier (110.2.5) | they appeared behind a beam lance; a beam is a wall (second take) |
| 143.1 left, 143.2 right | the riders moved past the towers (x ±2.9) | their tracks ran through the towers |
| 153.3, left | the rider moved outside the plate tops (x -6.0) and a beat later (153.4) | clear of the standers' cover, and clear of the triple: he fired 0.5 s after the triple's last punch (second take) |
| 153.4, right | the rider moved out (x 6.5) and to 154.2 | the same; the pair stays a pair, left then right |
| 154.1, right | the man on the plate top moved to the plate he stands on, beyond the rider (x 7.5) | the rider ended below him and hid him |

Four moves were rules applied to whole groups, each written as a comment where it is applied:

- **The dropship's rain.** Version 3 had each row land one a beat across the lane. In the first fix lap each row lands
  together on its kick as one line across the lane, 9.5 m ahead, and is then dealt with one a beat in the design's
  order, outside in (left, right, inner left, inner right; the second row mirrored). The third row has one champion,
  the first inner man; the other inner man is a runt. This keeps the image of four men falling on the 0:50 kick and the
  one-hand rule that nothing is due two at a time.
- **The corridor's window men** stand in niches cut into the side walls at 4 m (x ±3.7), not on ledges beside the
  bulkheads, where the bulkheads' own frames hid them (second take).
- **Every raised man on a pier's or a tower's balcony** stands 0.3 m inside its lip, an 8 m man 0.15 m, not 0.9: seen
  from the bridge, the lip hid his body (the eyes check).
- **The riders** fire on their beat, not 0.28 s before it (second take). The design asked for a late-firing rider; the
  stock sequence it chose (`Gallop_Forward_ShootLate`) was found in the build to fire before its beat, from the edge of the fog. The design had
  said what to do if that happened.

## Obstacles that moved, went, or came back

Obstacles move only within their bar, or go, or come back; the moves are in `MOVED`, `DROPPED` and `EXTRA` in
`halo_ringfall_dress.py`.

- **Moved:** 75.3 to 75.4, and 60.3 to 60.4. Each prop stood between the eye and a stand; 60.4 puts the bow 1.2 m
  beyond the start of the guard of 59.1, whose path it crossed (second take).
- **Dropped:** the two wide leans just before the peak runs (138.4, 146.4) give way to the peak runs' own leans, since
  the peak runs were kept in their version-2 form. In the first fix lap the lane at the landing zone and the avenue
  was varied by the figure, and the bridge's two bow panes became lean panes on the side away from the pier whose men
  are due. In the second take, after the built review: **no centre monolith with a man due behind it within two
  beats** (45.1, 49.1, 86.4, 150.3, 154.3), and none of the walker's centre beams in the pylon field whose men on the
  pylons are due two beats later (121.1, 123.1, 125.1, 127.1).
- **Came back, as half-lane pillars on the side away from the man due next:** each dropped centre pillar returned as
  a lean that points the player toward the file he is about to shoot ("a slab of plating in the left half: the man
  behind it comes from the right"). In the third take, more half-lane leans went back into the two weakest loud
  windows (the theme, 57-58) and into the last drop (the walker's beam in one half, a beat or more after a punch and
  off the punched man's path).

One rule changed at this stage, by the lead designer: **a dodge may follow a punch from two beats on.** Version 3 had
cut bows and shards to keep three beats clear after every punch; with the correction, the bow and the shard it cut
came back, and the run alternates dodge and punch on its kicks and snares, building to the last kick. The older,
stricter rule had removed body work the music asked for.

## What this stage teaches

- **The world finds what paper cannot.** Every move above was invisible on paper: frames of doors, lips of balconies,
  tracks through columns, a ledge that hides the man behind it. They were found by checking stands in built geometry,
  first empty and then full.
- **Move to the nearest anchor that keeps the figure.** None of the sixteen moves changed what a passage says. A rider
  pair is still a pair, left then right; the top of the climb is still four men a beat apart at the top of a pier.
- **Write the reason beside the move.** The table above is taken from the comments beside each move in the code. A later reviser who
  wants to undo a move can see what it fixed.
