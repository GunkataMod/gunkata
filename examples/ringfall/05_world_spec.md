# 5. The world build spec

The spec the builder worked from: version 2's places, with version 3's changed stands and props at the head. It stands
alone with two files that are not reproduced here: the bars file (every enemy, obstacle and set-piece cue, with time,
position and anchor) and the anchor list (the same rows as world coordinates, grouped by place: **the list of things
to cut or build**). The anchors as built are in the repository: `gunkata/levels/halo_ringfall_anchors.json`
([06_places.md](06_places.md) describes it).

For every place the spec names the two or three built-in places it resembles (the matcher read all 495 editor
sections of 4 s or more in the 43 built-in levels, by the distance to the first solid at body height on each side), what
kind of section each is, roughly where it falls in its level, and how ours differs. The rest is ours: the geometry, the
anchors, the colours, the checks.

## Version 3: what the builder must know. Rows changed; places did not.

No place was moved, added or removed, and no place's geometry rule in section 3 changed. Where a row's beat moved, its
distance ahead moved by the same amount, so its stand has the same world position. New row kind: `reload` (a seam of
1.2 s or more with nothing due; nothing to build).

| place | change | where |
|---|---|---|
| Pass under the spans | **The stacks of bars 29 and 31 are mirrored**: bay, wall top and span man of bar 29 are now on the LEFT (x -2.2, -1.6, -1.0), of bar 31 on the RIGHT. Buttress pillars: 30.3 is now right, 32.3 left | z 121-140 |
| | The last strut (the duck of 36.1) and its man are cut: remove the strut or raise it above 2.6 m as scenery | z 145 |
| Landing zone | The rows' ground marks are unchanged (four at one depth, x -5.5, -3, +3, +5.5). A second rider track at x -4.5 (43.1). One case stack unused | |
| Avenue | The stump for the near man of 50.4 is unused (the man on the broken base at y 4 stays) | |
| Corridor | The men of the nearest door of each wall (53.1, 57.1) and of each file's nearest gap now STAND in the door. The wall top above the third right door is unused | |
| Bridge | No pane in the arch of piers 2 (the bow of 67.3 is cut) | |
| Crossing | No pane in the arch of piers 3. **New pane (deep duck, underside 1.375 m) in the arch at z 308.5** (75.3). Sentinel beams only at 79.2 (left half) and 79.4 (right half). The far gate's brute is due 83.4: same stand | |
| Gallery hall | The aisle column of the first wide lean is at z 355.1 (86.4); the second aisle column is cut. One pane only, z 378.9 (92.3). A stand on the LEFT balcony at x -3.8, y 4, z 399.8 (95.3) | |
| Control room | The exit door is open from 107.1; the figure in it is the brute | |
| Snowfield | THE HIT (115.1) is a shield man: same run from between the forelegs | |
| Pylon field | Three more stumps 1.8 m tall beside the lane for near standers | |
| Last drop | **Two new groups of standing 4 m pylons** (groups 9 and 12). Two stumps for near standers. Group 10 unused: rider tracks at x ±4.5 instead. The walker's beam: wide (dead centre, with a sheared stump as the off-side piece) twice, half-lane twice | |
| The run | Slabs at z 618.9 (dead centre, no off-side piece) and 635.4 (with its piece on the left). Half-lane shards at z 624.0 (left half) and 645.1 (right half). Four near standers' shards (1.6 m). One more up-tilted plate top. Rider tracks at x ±4.5 round z 640-660. The gate and the last pair unchanged; the harmless man due a beat later (163.1) | |

**Set pieces:** the walker's first footfall lights the first pylon (109.1) and again as it steps over (131.3). After
the ramp lifts there are two seconds with nothing to do, then black (`ends = 228.0`).

**Near men are standers** (35 of them): each stands in a door or bay, or stands up beside cover 1.6 m tall, with the
pop-in sequence. No passage is needed behind them; the cover or door must be at the stand point.

## 0. Conventions

- Metres and seconds. The player rides at x = 0, z = 3 t, eye 1.6 m.
  `t(bar, beat) = 0.077 + ((bar - 1) * 4 + beat - 1) * 0.34483`. A bar is 1.379 s and 4.138 m. Left is x < 0.
- **The anchor is made to the enemy**: stand point = (x, y, 3 t + ahead); a mover's start is where its 5 m run begins.
- "Due" is the beat the player deals with the enemy. Runners, shield men, riders and dropped men ARRIVE on it; a
  pop-in APPEARS two beats before it; dropped men are written half a beat before the drum they answer.
- Sequences (all stock; the short names of `SEQUENCES` in `gunkata/chartkit.py`): `def` (`__DefaultEnemySequence`),
  `nofire` (`__DefaultEnemySequence_NoFire`), `rfs` (`Run Forward_Shoot`, only on men he punches), `bs`
  (`BeatSpawn_Stationary`, the pop-in), `drop` (`__RobotLand`), `shield` (`__DefaultShieldRun`), `rideBeat`
  (`Gallop_Forward_BeatShoot`).
- Obstacles: `pillar` with `where` L / R (`Left` / `Right`, half-lane), C (`Center`, dead centre), EL / ER
  (`EvenMoreLeft` / `EvenMoreRight`, outer); `gate` (EL + ER); `duck`
  (deep bar), `bow` (shallow bar). **A wide lean is a C pillar with an EL or ER pillar on the same beat**: the prop is
  one object (a slab across the middle with its off-side piece), each part exactly on its collider.
- **Lane width is a per-place value.** The builder's lane half-width and clearance were constants, and the earlier
  Halo dressing kept everything below 3.5 m outside 2.3 m. Each place gives `lane_half`: the distance from the lane's
  middle to the nearest solid at body height between bays. The builder must take it from the place, check the widest
  lean (0.67 m to the head's far edge) against it, and **must not fake a tight place with ribs above head height**.
- Every stand in a dark place is backed by light. Obstacle shells are the place's own material, never wider than the
  collider, covering 85 % of its near face at contact, readable a second before.
- Every door and bay in a side wall is cut **in a face turned toward the approaching player**: the wall steps out over
  the 2 m before the door, and the stand point is on the lane side of the door plane, so the man is seen from where he
  appears, not through a jamb at a grazing angle. One shared builder, `door_bay(x, z, side)`.
- **A cover prop stands at every runner's start** that is not a door: 1.8 m tall, 0.9 m wide (a stump, a case stack,
  a shard), named in the anchor list by its start coordinates.

## 1. The first build milestone: the EMPTY-PLACES CHECK

The owner's test is whether the layouts feel like the game's own. So the places are built empty and judged before a
single enemy goes in. What is built: the fourteen places of section 3 with every door, bay, balcony, ledge, top, pier,
tower, column, stump and ground mark of the anchor list, their set pieces parked where they rest, the colours. No
enemies, no obstacle shells, no chart.

| # | check | how | pass | fail means |
|---|---|---|---|---|
| 1 | **The lane table**, by the same code the project's study runs on the built-in levels: every 4 m the first solid at 0.75-2.5 m on each side, roof share, class; per place its measured kind, nearer and further wall, length | an adapter from our ZIP to the study's grid | each place measures as its declared kind, with the nearer wall inside that kind's built-in range (tight 1.0-2.0, hall 2.4-5.7, street or side 2.5-10, open 11.8 or more) and within 0.3 m of its `lane_half`; the pass and the corridor measure tight on the wall face | **re-lay that place** |
| 2 | **Every stand exists**: a surface under the feet within 5 cm of the declared kind, 0.6 m of clear floor, nothing in the body's volume; opening widths 1.25-2.75 m (median 1.75); every mover's 5 m run clear and its start hidden where declared | the anchor list against the built geometry | all of them | fix the anchor, not the enemy |
| 3 | **Every stand is seen**: dummies in a saturated colour on all stands; from the eye (upright and leaning 0.4 m) at the moment the enemy would appear, 0.5 s before its beat and on its beat; chest and head against EVERY wall, jamb, lip, pier, balcony floor, hull and column ahead, not only against obstacles | the sightline check, extended to take stands with no chart | no stand under half visible; every firing stand in view 0.5 s before its first shot | turn the door face, lower the lip, move the column; if it cannot be made to pass, change the figure in that place |
| 4 | **How far he sees**: every half second, the distance to the first solid ahead at eye height, the share of the frame within 4 m, whether an opening or the next place is in view; the ring, cruiser and dropship in view where the page says | desk camera | never a full frame of wall for more than 5 s, always an opening ahead; the pass's mouth in view from bar 29 | open the place up |
| 5 | **Pitch and count**: doors, bays, piers and columns per side and their spacing; walls across the route | count | pitch 4.1 or 8.3 m; cross-walls: the three gates, two bulkheads and nothing else | remove what is extra |
| 6 | **What the fog leaves**: which walls and set pieces of each place come inside 9 m to the side and 14 m ahead | list | everything a place's name depends on comes inside (the gallery's balconies, the piers, the pylons; NOT the control room's dome or the snowfield's rim: those are named as not seen) | bring it nearer or stop naming it |
| 7 | **Side-by-side stills, same camera**: each place at its first second and every 2 s, 800 px or wider, grey shading, beside built-in places of the same kind rendered the same way, on the person's own screen only | the desktop renderer, and the study's renderer of the person's own game | the owner answers one line per place: "is this one of theirs?" | re-lay the places he says no to |
| 8 | **Moving clips for what has no counterpart**: the dropship overhead for six bars (does the hull read as a roof, does it hide the sky, is it seen at all from under it); the walker astride the lane (do its legs read as pillars to dodge); the two towers after it | 10 s clips | the owner says they read | keep the set piece, change the lane under it, or move it off the lane |
| 9 | **The obstacles as bare colliders** in red: each inside its prop's footprint, none inside a door, a passage or a stand, none between the eye and a stand in the 2.5 s before it | desk camera with encounters | clean | move the obstacle's beat |

**"Go on"** means checks 1-3 pass by number and the owner has said yes to 7 and 8. Only then is the chart loaded.
**"Re-lay this place"** means it measures as another kind, or a stand cannot be seen, or the owner says it is not one
of theirs. What happened when this was run is in [06_places.md](06_places.md).

## 2. What the builder could not do, and the smallest change that keeps the design

| # | needed | where | change |
|---|---|---|---|
| C1 | a wall at 1.2 m | pass, corridor | lane width and clearance become per-place values; the dressing reads the place's `lane_half`. **No ribs-above-head fallback**: it measures tight and reads as a street |
| C2 | door bays on demand, turned to the player | everywhere | one shared `door_bay(x, z, side, facing)`; about fifty small props, each under the loading limits (about 450 nodes, depth 25) |
| C3 | starts inside geometry | every door man | a real passage 1.2 x 2.4 x 5 m behind each door: the path check is then clean with no exemption |
| C4 | a door that opens on someone | the three gates, two bulkheads, the exit | the existing gate set piece, **no open-door fallback**. One timing for all: a slit of light two beats before the gatekeeper appears; fully open, with a flash, two beats before the player reaches the plane. The great door: slit from 50.3, brute appears against it and is due 51.3, fully open on 52.1 (the snare fill) |
| C5 | the dropship holding over the lane while he runs under it | bars 37-42 | the dropship set piece gets a `hold_until` argument that overrides its "leave before the player is under it" clamp; the rows placed in metres at x -5.5, -3.0, +3.0, +5.5 |
| C6 | piers and towers as claimed footholds | bars 61-82, 141-142 | the foothold builder gets a claimed list; each pier is one model |
| C7 | see-through panes | indoor bars | static; not load-bearing (no shot target is seen through one before he passes it); thin frames if they fail |
| C8 | hulls that stay purple | the walker | keep the act colour violet while a hull is on stage; the run may be red (the walker is behind him) |
| C9 | a beam that plants an obstacle | sentinels, walker | the beam set pieces as they are; the walker's wide lean is a beam dead centre plus a sheared stump on the off side |
| C10 | ground that breaks | the run | **three moving plates** (`plate_drop`, on the pattern of the rockfall): beside the causeway at x 5 or more, nobody on them, dropping on the kicks of 149, 153 and 157 |
| C11 | a build with no chart, and the checks of section 1 | all | this is the first milestone, not optional |
| C12 | sight lines tested against every wall ahead, with stands and no chart | all | extend the sightline check (check 3 above): it is the check that missed the first version's hall |

## 3. The places, each with the built-in places it resembles

The section types in backticks are the editor's (`Ground`, `Rooftop`, `SplitRooftop`, `Alley`, `Office`, `Hallway`,
`Empty`). `lane_half` is the nearer wall at body height. Colours are `Look(main, fog, glow)` of our own lighting families.

### 3.1 The shore: bars 1-20, z 0-83. Open. Teal dawn. lane_half: none (a furrow's lips 0.3 m high at ±2.4)
- **Resembles:** The Heat Seeker's open `Ground` section about half a minute in (open ground with the men far out
  on the flanks); Religion's `Rooftop` near its end; the closing `Ground` stretch of Nobody Wants You. **Differs:** a
  drawn path (the furrow) and wrecks with men in hatches, nearer than the built-in open stage's flank.
- First second: the torn mouth of his own lifeboat for two metres; then sand, sea left, the ring ahead and overhead, a
  burning pod, cliff right at 11.6.
- Anchors: wrecks A, B, E with a blown hatch (1.75 x 2.2 m, dark inside, facing the player diagonally) at each stand;
  wrecks C, D with a flat tail top 1.2 m square at y 4; hull rings 1 and 4 (inner clear 3 m: the shield men walk out
  of them) and 2, 3 (the shells of two gates: sides on the outer pillars, closing over at 4 m).
- Set pieces: 3.1 the lifeboat falls; 9.1 the cruiser passes; 18.1 the dropship crosses toward the cliffs.
- `Look('35626B', '5E9198', 'FFE2B0')`.

### 3.2 The pass: bars 21-28, z 83-116. Tight, unroofed. Amber. lane_half 1.2
- **Resembles:** R U Afraid's opening seconds (walls at arm's length, men raised and standing in openings: the nearest
  thing in the game); The High Priestess's tight stretch past the minute mark; The Fall's slot a little past two
  minutes, most of its men in openings; and the slalom corridor in Shred (walls at arm's length, men on the wall tops
  at 4 m, obstacles of the wall's own stuff). **Differs:** open to the sky at 1.2 m. Unroofed slots this narrow are
  rarer (twenty sections in six levels, the nearest Full Throttle's `Office` slot and Dark Skies' `Rooftop` slot), and
  in those the men stand further out.
- First second (bar 21): rock closes to 1.2 m either side and 4 m tall; a slot of sky with the ring across it; two
  flyers over the slot; a lit mouth far ahead.
- Geometry: wall faces at x = ±1.2 in 4.14 m segments. **A bay every 8.28 m a side** (bars 21, 25 left; 23, 27
  right): over 2 m the wall steps out to x 3.0 and returns; the bay's back face is turned to the player and holds a
  door 1.75 m wide, lit amber; the man stands at x 2.2 in front of it. **Wall top at 4.0 m** above each bay, flat, 1 m
  deep (stand x 1.6): he looks up 21 degrees. At the bays of bars 26 and 28 the wall is **8 m tall** and the man
  stands on its lip.
- Shells: four rock ribs, each on the far side from the bay just passed (a rib on the bay's side hides it).
- `Look('8A5A2B', 'A8743A', 'FFE9A8')`.

### 3.3 The pass under the spans: bars 29-36, z 116-149. Tight. Amber turning magenta. lane_half 1.2
- **Resembles:** as 3.2; with spans overhead, Requiem's `Alley` a little past two minutes (a third of its men raised,
  to 5.5 m) and the Dark Skies `Rooftop` slot just before two minutes. **Differs:** the spans carry men over a slot
  that, with 3.2, lasts 22 s: the longest a built-in tight stretch runs.
- First second (bar 29): the dropship passes straight overhead down the slot; the builders' metal faces the rock; the
  first span crosses 8 m up; **the magenta mouth is in view from here to the end** (the two halves are 22 s of one
  slot: at the built-in limit for a tight stretch).
- Anchors: bays and wall tops as 3.2; three spans with their top at y 8, 2.5 m deep, no parapet on his side: two carry
  one man (x ±1.0), the last carries three (x -2.5, 0, +2.5); a wall top at y 4 for the champion of bar 35.
- Shells: buttresses; one strut (duck 34.3), underside 1.375 m, wall to wall; the man of 35.1 starts 6 m beyond it and
  is hidden by it (he never fires).
- `Look('8A4A3A', 'A85A6A', 'FFC8E8')`.

### 3.4 The landing zone: bars 37-44, z 149-182. Open. Purple and magenta. lane_half: none
- **Resembles:** Another Day's open `SplitRooftop` past the minute and a half (nearly half its men raised);
  Revelations' open `Rooftop` past the three-minute mark; The Way Home's `Empty` stretch about two minutes in.
  **Differs:** the hull overhead (below).
- A flat formation across both sides on open ground is the open stage's own figure. A hull overhead for six bars has
  no built-in counterpart: it is the theme's set piece and is kept; the lane under it is plain open ground; check 8
  decides whether the hull stays at 6.5 m or goes up to 9.
- First second (bar 37): the walls end; the dropship hangs along the lane, prongs at x ±4, doors falling open; four
  figures in the air.
- Anchors: three rows of ground marks under the prongs; case stacks 1.6 m tall at the near men's starts (x ±6.5);
  scored tracks for the riders.
- Shells: plasma batteries, collider-sized, alone.
- Set pieces: the dropship holds over the lane (C5) and climbs away at 43; the hover bikes fall from it; bar 44 the
  scout car passes left. **The car's jump is cut.**
- `Look('5E2F8C', '8A3F92', 'F29CFF')`.

### 3.5 The avenue of spires: bars 45-52, z 182-215. A street of columns. Purple, the door white. lane_half 3.5
- **Resembles:** Requiem's alley at about a minute and a quarter (walls about 3.5 m off); Religion's unroofed street
  at about the same point in its level; the street of Death under a minute in; and, for the colonnade form, the rows
  between arches in Shred. **Differs:** the side is a row of spire bases the men step out from behind, and the street
  ends on a door twelve metres tall.
- The first version's three-door screens are gone: the same figure now stands in a **colonnade**, a form the
  built-in levels use (rows between arches; the column field of docs/layout.md).
- Geometry: the bases of the beam spires, 1.5 m thick and 3 m tall, in a row at x = ±3.5 on a 4.14 m pitch both sides,
  the spires' prongs joining 9 m up; the great door 12 m tall closing the view.
- Anchors: per file, three consecutive gaps on one side: the men stand at x 3.5, 3.5 and 2.6, 4.6, 7.7 and 10.8 m
  ahead on beats 2, 3, 4, each having stepped out from behind his base. A cover stump at each punch runner's start;
  a broken base with a flat top at y 4 for the man above him.
- Shells: wide leans: a fallen prong across the middle of the avenue with its off-side piece.
- The brute of 51.3 on the threshold (x 0, z 214.0; door plane 214.6); the door as C4.
- `Look('4F3A9E', '7A52B8', 'E8F0FF')`.

### 3.6 The corridor: bars 53-60, z 215-248. Tight, roofed. Steel blue. lane_half 1.2
- **Resembles:** Shred's roofed tight corridor past the three-minute mark (most of its enemies inside 6 m, a quarter
  raised to 4 m); Revelations' corridor just before two minutes (men standing in doors 5.5 m ahead); Replicants'
  `Office` corridor about twenty seconds in (runners arriving from the side through the walls: this figure).
  **Differs:** the doors are bays turned toward the player, and two bulkheads open across the lane.
- The best-supported interior in the design: tight roofed corridors with men in doors are common in the built-in
  levels (twenty such sections in thirteen levels).
- Geometry: **plumb** walls at x = ±1.2 (the first version's leaning walls are gone: they have no counterpart and
  take light from the door men), ceiling 5 m, strips of white light. **Door bays** on one wall per half: the corridor
  opens to x 3.4 over 2 m before each door; the door is in the face turned to him; the man stands at x 3.0. Doors of
  bars 53-54 on the left at 5.0, 7.5, 10.0 m ahead on their beats; 57-58 on the right. Two bulkheads: walls with a
  door 2.4 m wide whose leaves part at 54.3 and 58.3 (C4), white light behind; a ledge at y 4 either side of each
  door for the pairs of 55.3 and 59.3; the bows of 56.3 and 60.3 are their lintels.
- `Look('4C5E78', '27364F', 'DDF2FF')`.

### 3.7 The bridge of light: bars 61-68, z 248-282. Piers both sides. Indigo and cyan. lane_half 3.6 at a pier, none between
- **Resembles:** Letting Go's raised side at about a minute and twenty (two thirds of its men raised, to 8 m); Fist
  Fight's `SplitRooftop` past the three-minute mark; R U Afraid's `Ground` stretch under a minute in (men raised to
  10 m). **Differs:** the built-in raised men stand 6-9 m out; ours at 4.5 m (below), over a void.
- The lane table will call this "side", not "void": said plainly. Built-in raised men in places like this stand
  further out; ours at 4.5, so the look up is steeper (32 degrees at 8 m): check 3 and the owner's eye decide whether
  the piers move out.
- Piers (C6): one model, 3.5 m square, lane face at x 3.6, from far below to 14 m above the bridge; three balconies on
  the lane face at y 0, 4, 8 (1.6 m wide, 1.2 m deep, no parapet), each with a dark door and cyan light behind; stand
  x 4.5. A pier pair is joined by an arch at y 5 with a lit underside. Bows: panes in the arches.
- `Look('2B3F8A', '16224F', '7FE8FF')`.

### 3.8 The crossing: bars 69-84, z 282-348. Piers both sides. Electric blue. lane_half 3.6 at a pier
- **Resembles:** Fist Fight as 3.7; Shred's `Ground` stretch past four minutes (two in five of its men raised);
  Death's `Rooftop` near the five-minute mark (men up to 8 m). **Differs:** piers single and in pairs every 8.3 m, and
  the drop staged by light, as Nobody Wants You's drops are.
- The drop (69): the shaft wakes, sentinels rise, and **a colour storm: five palette changes in bars 69-70**.
- Piers L3, R3, L4, R4, pair 5, pair 6; a lit arch on the bridge 6 m beyond each shield man's end point. Sentinel
  beams as half-lane pillars (opaque glow). The far gate with its brute (z 346.8; plane 347.4).
- The storm, then `Look('2F5FB8', '1B3A7A', 'B8F6FF')`; from 77 `Look('2F7FB0', '1B4F7A', 'FFFFFF')`.

### 3.9 The gallery hall: bars 85-100, z 348-414. Hall, roofed. Cold green. lane_half 4.5 (re-laid; the hall of partitions is gone)
- **Resembles:** Religion's roofed hallway past three minutes (walls about 4.4 m off); The Grave's hall about a minute
  and a half in; Black Magic's hall soon after the minute and a half (nearly every enemy inside 6 m); and the gold
  halls in Requiem. **Differs:** a balcony along each wall with a door under it every 8.3 m, open arches for the
  shield men, and no wall across the hall.
- Geometry: side walls at x = ±4.5, roof 8 m. **A balcony along each wall**, floor at y 4, lip at x 3.6, no parapet,
  lit from behind. **Under it a door every 8.28 m per side** in a face turned to the player (stand x 3.4). **No wall
  crosses the hall** between the far gate and the control room gate. Four **open arches** at the horn's places: each
  shield man starts under one, 6 m beyond his end point.
- Anchors per file: a door 4.6 m ahead (near), the balcony above the next door 8.5 m ahead (x 3.8, y 4), the door
  after it 11 m ahead. Near men in doors; one man on the left balcony. The punch runners come out of a door on the
  other wall (a passage angled 40 degrees to the lane).
- The control room gate with its brute (z 413.3; plane 413.9).
- `Look('3F6A68', '21403F', 'C4FFEC')`.

### 3.10 The control room: bars 101-108, z 414-447. Open and dark. Gold. lane_half: a walkway's lit edges at 2.4
- **Resembles:** Religion's roofed `Hallway` room past three and a half minutes; Revelations' `Hallway` room at about
  a minute and twenty; Download The Future's `Hallway` room at about a minute and a half. **Differs:** empty (below).
- Built-in roofed open rooms with a path exist; none of them is empty. This one is, for the music. Its walls at 12.5 m
  are beyond the fog and are **not** what the place is: the walkway's edges and the hologram are.
- The hologram builds from 138.0 s; the bow of 105.1 is the ring's lower arc (see-through, static). The brute in the
  exit door (z 445.9; plane 446.5).
- `Look('5C4B2C', '3A2F1B', 'FFC850')`.

### 3.11 The snowfield and the walker: bars 109-116, z 447-480. Open. Violet snow, orange sky. lane_half: none
- **Resembles:** Another Day as 3.4; Ever Burning Flame's open `Ground` field near its end; Lilith's `Rooftop` at
  about a minute and twenty. **Differs:** the walker is the place.
- An open field, not a canyon (the far wall at 12 m is not seen); the walker is the place.
- Tracks at x ±4.5 for the riders; the first two pylon stumps at x ±6 (the pair of 110.3 starts behind them). The
  walker's beam: six half-lane lances and the swept bar of 114.1 (as slice H). The shield man of THE HIT from between
  the forelegs.
- `Look('6B3F92', 'B8643C', 'FFB866')`.

### 3.12 The field of broken pylons: bars 117-132, z 480-546. Open, with standing columns. lane_half 2.8 at a stump
- **Resembles:** Letting Go's open stretch at about two minutes forty (nearly half its men inside 6 m); The Fall's
  open stretch at about forty seconds; the rooftop of block pillars in Nobody Wants You just past the minute, with one
  man on top of each; and the yard in Shred (runners from beside a pipe pillar). **Differs:** broken pylons of three
  heights, the walker pacing beside them, and a line that comes down at him from 8 m to the near floor.
- The screens of the first version are gone: this is a **column field**, a form the built-in levels use (block tops
  with one man on each; runners from beside a pipe pillar).
- Geometry: the builders' pylons broken off in the snow, 0.9-1.2 m thick: **stumps** 1.8 m tall (cover), **standing
  pylons** with a flat top at 4.0 m, and three at 8.0 m. Nothing in x -1.9..+1.9. Two to four in view at any moment.
- Anchors per line: a stump at each floor man's start (he comes out on a 30 degree diagonal to x 7.5, 5.0, 2.8 at one
  depth, as slice H); from group 3 the middle man stands on a 4 m pylon (x 6.0); in groups 5 and 6 the line comes down
  at him: a man on an 8 m pylon (x 7.5, 12 m), one on a 4 m pylon (x 4.0, 9 m), and the last on the floor NEAR (x 3.0,
  5 m). A stump at each punch runner's start.
- Shells: the walker's beam planted dead centre with a sheared stump on the off side; a half-lane beam; the swept beam
  of 131.1 (a deep duck).
- The walker keeps pace 8 m to the right and turns in at 131.3.
- `Look('5F3F9A', 'A85A4A', '9CFF8A')`.

### 3.13 Under the walker, then the two towers: bars 133-148, z 546-613. Open, with standing columns. Blood violet
- **Resembles, for the ground:** The Fall's stretch at about a minute and ten (two in five of its men raised);
  Lilith's stretch past two minutes (men up to 8 m); the block pillars of Nobody Wants You as 3.12. **Differs:** the
  walker astride the lane (below) and the two towers.
- **A walker astride the lane has no built-in counterpart**: it is the theme's set piece and is kept; its legs stand at
  x 7 or more (outside every collider and every stand), the lane under it is the same open pylon field, and check 8
  decides.
- The walker astride z 552-572 from 131.3; hatch open from 132.3; men land from it a beat apart, then a row of four.
  From 137 it is behind him and its beam plants the lances of the two peak runs.
- **The two towers** (C6; the first drop's piers, out in the snow) at x ±4.5, with ledges at 0, 4, 8 m and dark doors;
  the shield man of 141.1 comes through the arch between them.
- Bar 145: the capital ship.
- A colour storm on 133-134; then `Look('6A2F6E', '8A3A4A', '9CFF8A')`; at 198.70 s `Look('7C3A5E', 'D2562C', 'FFE08A')`.

### 3.14 The run: bars 149-164, z 613-679. Open. Burning red-orange. lane_half: none (a causeway of plates 3 m either side)
- **Resembles:** The Way Home's `Empty` ending (most of its men inside 6 m, runners ending 1 m ahead: men running at
  him in the open); Another Day's open `Rooftop` near two minutes; the ending of Nobody Wants You (the head rolling
  between slabs). **Differs:** the ground breaks up under him, and the run has about half Nobody Wants You's obstacle
  rate.
- Built-in endings of this kind keep the head rolling between slabs, with men running at the player in the open.
- Anchors: plate edges and up-tilted plate tops at y 4 (x ±4.5); a shard 1.8 m tall at each near man's start; the slab
  he has just leaned round for each man "behind it"; a lit gap between plates 6 m beyond each shield man; the road for
  the brute of 158.1 (7 m ahead on his beat; passed before the triple's men start); the ramp for 164.1.
- Three moving plates (C10) on the kicks of 149, 153, 157; the scout car on the right at 154; the dropship waiting.
  Ramp at his feet 164.3.5; black at 227.2 s; `ends = 228.0`.
- `Look('8A3A2E', 'E0622A', 'FFE08A')`; at 216.63 s `Look('6A3A3A', 'B8643C', 'FFE08A')`.

## 4. Colour cues

0.0 shore; 27.66 pass; 38.70 spans; 49.73 landing zone; 60.77 avenue; 71.80 corridor; 82.84 shaft; 93.87-96.6 a storm
of five; 96.63 crossing; 104.90 island; 115.94 hall; 138.01 control; 149.04 snow; 160.08 pylons; 182.15-184.9 a storm
of five; 184.90 under the walker; 198.70 the sky burns; 204.21 the run; 216.63 the fade; black. 27 cues (budget 40).

## 5. Order of work

1. The composing script: its checks must say 0 problems.
2. **The empty-places check (section 1)**, with the builder changes C1-C6 and C10-C12. Stop for the owner at checks 7
   and 8.
3. Port the bars into a chart function; every enemy placed in metres on its anchor.
4. Every check of the workflow, then the body model on the BUILT chart beside the paper's numbers.
5. Desk video and cue-sound clip to the owner. Nothing to the headset unasked.
