# 6. The places, built empty, and then dressed

The first thing built was not a chart. It was the fourteen places of the design with nobody in them: every door, bay,
balcony, ledge, wall top, pier, tower, column, stump and ground mark the figures need, carved or raised as real
geometry, the set pieces parked where they rest, the colours. No enemies, no obstacles, no obstacle shells. Then the
places were measured and looked at, and fixed, before a single enemy went in.

This page has no images. The renders of our own places were looked at by the designer and the reviewers on the
maintainer's machine; renders of built-in places, which a check of this kind sets beside ours, never leave the
machine of the person whose game they come from.

## Why places first

On every earlier level of this project the chart was written first and a world was built round it. The enemies then
stood beside the lane in mid-floor, with scenery merely nearby, and nothing hid them when they appeared. The project's
study of the 43 built-in levels found the opposite in the game's own levels: an enemy stands IN a doorway or a gap,
ON a wall top, gantry, balcony or plinth, or in a plain centred formation on an empty stage, and the figure is a
sentence about the place ("one in each gap"). It repeats because the architecture repeats. The owner, when he saw
this: "this is the missing piece".

A figure that has no anchor cannot be fixed by moving its enemy. It can only be fixed by building the anchor. So the
anchors come first, and they are checked while they are still empty, when changing a wall costs nothing.

## How the places are made

`gunkata/levels/halo_ringfall.py` builds them. Every wall, pier, tower and pylon is a set of axis-aligned solids;
every bay, door, passage and niche is carved out of them (a box minus a box), so a door is a real opening with a real
passage behind it. The solids are cut into chunks of 8.28 m along the route and each chunk is one static model. The
set pieces are the level's own, given the arguments the spec asks for: the dropship holds over the landing zone, the
gates part with a slit of light first, three plates of the run drop away.

Each place declares its kind and its lane half-width, which the builder reads (spec C1): the pass, the spans and the
corridor are tight at 1.2 m; the avenue is a street at 3.5; the bridge and the crossing are "side" at 3.6; the hall is
a hall at 4.5; the shore, the landing zone, the control room and the snow are open.

At the time of writing the Ringfall build is switched on by an environment variable that `halo_ringfall.py` reads;
one value of it builds the places only. The default build of the `halo` key is unchanged until the owner's headset
verdict.

## The anchors file

`gunkata/levels/halo_ringfall_anchors.json` is the design, as world coordinates. It is ours: no data of the built-in
levels is in it. It holds:

| key | count | each entry |
|---|---|---|
| `places` | 14 | name, first bar, last bar, kind |
| `enemies` | 243 | bar, beat, time, place, how it arrives (`pop` 126, `run` 55, `guard` 36, `drop` 18, `rider` 8), what it is and its tier, its sequence, where it stands on its beat (x, y, z), where its run starts, when it appears, when it fires, **the kind of anchor and the named anchor**, its role (shoot or punch) and its figure |
| `obstacles` | 66 | bar, beat, time, place, kind and side, depth, the prop that is its shell, whether it is see-through |
| `setpieces` | 28 | bar, beat, time, place, what happens |
| `reloads` | 45 | where a seam of 1.2 s or more with nothing due begins |

A typical enemy entry names its anchor in words, so a reader can see the sentence the figure makes: "wreck A: blown
hatch of the pod that just fell", kind "doorway (hatch 1.75 m)". The commonest anchor kinds: cover at a runner's start
46, the centre line out of a lit arch or door 37, a balcony 37, a doorway 30, the top of a structure 18, a ground mark
under a ship or the walker 18, then wall tops, ledges, gaps, scored tracks, the space behind an obstacle just passed,
bridges.

A `note` in the file records one decision: it is revision 3, with the peak runs of bars 139-140 and 147-148 in their
revision-2 form. The lead designer kept the three-punch peak (the owner had played and approved that shape in slice
H) over version 3's single heavy punch; the one-hand rule on punch gaps treats the peak runs as a named run on the
drums. This is a question for the headset ask.

## The empty-places check, and what it found

The nine checks are in [05_world_spec.md](05_world_spec.md), section 1. The project's place gates could not be run on
the empty build at first: they assume a chart, and with no enemies they stopped on an empty list. A small measuring
script took the same lane table and the anchor list instead. Lesson: a check that needs enemies cannot judge places
alone; give the places their own measure.

The places were measured seven times. Between laps the builder changed the places, never the enemies.

### Check 1: the lane table (does each place measure as its declared kind?)

| place | declared | first lap | last lap |
|---|---|---|---|
| shore | open | **side** (nearer solid 11.8 m; a cliff too close) | open (nearer 12.2 m) |
| pass | tight, 1.2 | tight, 1.2 | tight, 1.2 |
| spans | tight, 1.2 | tight, 1.2 | tight, 1.2 |
| landing zone | open | open | open |
| avenue | street, 3.5 | street, 3.2 | street, 3.2 |
| corridor | tight, 1.2 | tight, 1.2 | tight, 1.2 (a quarter of its length measures hall: the bays) |
| bridge | side, 3.6 | **fail** (median 6.1: the gaps between piers) | pass, judged on the 10th percentile (3.6 at the piers) |
| crossing | side, 3.6 | side, 3.8 | side, 3.8 |
| hall | hall, 4.5 | hall, 4.2 | hall, 4.2 |
| control room | open | **street** (walls at 9 m) | open (walls moved out) |
| snow | open | open | open |
| pylon field | open | **side** | **relabelled side** |
| under the walker | open | **fail** (open by class, but the nearer solid at 7.6 m) | **relabelled side** |
| the run | open | **street** (causeway props at 5.2 m) | side |

Two kinds of fix came out of this. Where the place was built wrong (the shore's cliff, the control room's walls, the
run's causeway props), the place was re-laid. Where the declaration was wrong, the declaration changed: the pylon
field, the space under the walker and the run are columns and plates beside an open lane, and the lane table calls
that "side", as it calls the built-in places of the same kind. They were relabelled honestly rather than stripped to
pass as open. The level's shares by length at the last lap: tight 13 %, hall 13 %, street 11 %, side 34 %, open 29 %.

### Check 2: does every stand exist?

On the first lap only 2 of the shore's 10 stands had a surface of the declared kind under the feet; on the last, all
10. At the last lap every place's stands existed except three runners whose 5 m runs passed through a gate's frame:
two in the avenue (49.4 and 50.4, through the great door's frame) and one in the hall (97.4, through the control room
gate's frame). The two in the avenue are anchor moves in [07_enemies.md](07_enemies.md); in the anchors as built,
the hall's man at 97.4 appears in place on the balcony and has no run to block. Opening widths where an enemy appears:
median 1.75 m on the last lap (1.5 on the first), inside the built-in 1.0-2.0 range.

### Check 3: is every stand seen?

Dummies on all 252 stands, seen from the eye at the moment each enemy would appear, half a second before its beat
and on its beat, upright and leaning, against every wall, jamb, lip, pier and balcony floor ahead.

| place | stands | half seen on the beat, lap 4 | lap 7 |
|---|---|---|---|
| shore | 10 | 8 | 10 |
| pass | 10 | 7 | 10 |
| spans | 12 | 9 | 12 |
| landing zone | 16 | 15 | 15 |
| avenue | 15 | 14 | 14 |
| corridor | 14 | 6 | 14 |
| bridge | 13 | 1 | 13 |
| crossing | 33 | 9 | 29 |
| hall | 30 | 29 | 29 |
| control room | 1 | 1 | 1 |
| snow | 5 | 5 | 5 |
| pylon field | 26 | 23 | 26 |
| under the walker | 40 | 33 | 37 |
| run | 27 | 26 | 27 |
| **all** | **252** | **186** | **242** |

The bridge and the crossing were the worst: 1 of 13 and 9 of 33 seen. Their men stood on balconies 0.9 m inside the
lip, and from the bridge the lip hid their bodies. Every raised man on a pier's or a tower's balcony now stands 0.3 m
inside the lip (an 8 m man 0.15 m), and the balconies have no parapet on the lane side. The corridor's door men were
behind the near jamb until the bays were cut in faces turned toward the player (the paper critic's R9, built). The
pass's men on the wall lip were behind the lip until they stood on it.

### Checks 4 to 6: how far he sees, pitch, what the fog leaves

No place shows a full frame of wall for more than 5 s; the pass's mouth is in view from bar 29. The share of the frame
taken by surfaces within 4 m is about 0.7 in the pass and the spans and about 0.5 in the corridor, and 0.14 in the
open places. Pitch: the avenue's gaps every 4.1-4.2 m both sides; the corridor's doors 4.5-4.6 m apart; the hall's
doors about 8.4-8.5 m apart. The three gates and two bulkheads are the only walls across the route.

### Check 9: the obstacles as bare colliders

The design's obstacle beats were laid in the empty places as red boxes and tested against the stands behind them. At
the last lap only 22 of 71 obstacle beats hid nobody. The centre pillars of the landing zone, the avenue, the hall and
the pylon field each hid the next man or the whole next line for a beat or two; the walker's beams hid the men on the
pylons beside the lane. **These were left for the chart stage and should not have been.** The built review found the
same obstacles as sightline failures a stage later ([09_review.md](09_review.md)), and the fix was the one check 9
pointed at: no centre pillar with a man due behind it within two beats. Act on check 9 while the places are empty.

### Checks 7 and 8: the owner's eye

Check 7 sets each place beside the built-in places named for it in [05_world_spec.md](05_world_spec.md) section 3
(the slalom corridor in Shred beside the pass, Replicants' corridor beside ours, and so on), rendered the same way in
grey; check 8 is a moving
clip of each thing with no counterpart (the hull overhead, the walker astride, the towers). Those renders were made
on the maintainer's machine from the owner's own game and stay there. The sources for this example do not record a
per-place answer from the owner on them; his verdict came on the desk clips of the built level
([09_review.md](09_review.md)).

## Dressing

`gunkata/levels/halo_ringfall_dress.py` makes each empty place read as itself and as the theme: strata and
overhangs on the canyon walls (all outside the lane's 1.2 m below 2.6 m, and kept clear in front of every bay and
every raised stand), the builders' detail, the obstacle shells in each place's own material, the ring in the sky,
the hologram. Its rule is the spec's: **dressing must not close an anchor**. In front of a bay the face stays clear
over the bay's splay; in front of a man up on the wall only the upper course and the overhangs give way. The places
check was rerun after dressing.

Three dressing changes came from the fix laps:

- **The ring.** On the first build it was a grey slanted slab in a dark sky. On the second it was a wide band leaving
  the horizon ahead and to the left. The owner, of the third: "clipping into buildings ... crazy close". It went back
  to the earlier Halo level's sky object: thin, pale, 32 m off, riding with the player, nothing of it lower than 22
  degrees, and only where the sky is open (the shore, the landing zone, and from the snow to the end).
- **The shore's light.** The first build's shore was the darkest place of the level: dark teal boxes, no sea or fire
  in frame. It became a daylit sea-and-beach teal with the sea lit and embers at each wreck.
- **The shells.** Bow and duck shells were opaque on the first build and hid the men beyond them; they were rebuilt
  so the men are seen (lintels or panes). Centre monoliths with a man due behind them within two beats became
  half-lane pillars on the side away from that man.
