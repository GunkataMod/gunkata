# Building places: where enemies stand and where they come from

> **Read with the place-first workflow.** The measurements here are current. Fitting footholds and carving under a finished chart ("Footholds and carving") is the old way, which left enemies standing in mid-floor with scenery merely nearby; in the workflow that replaces it ([CLAUDE.md](../CLAUDE.md), steps 4 and 6) the places are designed and built first and each anchor is made to its enemy ([lessons/built_in_levels.md](lessons/built_in_levels.md)).

How the built-in levels build the space round the lane and put their enemies in it, measured, and how to do the same with `gunkata/modelkit.py` and the level kit. [worlds.md](worlds.md) is the guide to the scenery kit itself; this document is about what to build with it. `tools/check_staging.py` measures a built level against the numbers here.

## Why this exists

A round of nine levels came back from the headset as "a lot of stick, line up, and then a platform where they're standing: it doesn't feel like a real level", and of a lava stage: "very barren, and most enemies are just coming out of nothing". Measured, those levels stood most of their raised enemies (54-100 % per level) on a bare pad, usually a deck on a thin pole, which the built-in levels almost never do (1 %), and had 43-79 % of their enemies appear in plain view with nothing beside them (built-in median 28 %, and 1-10 % in the built-in city and interior levels). The rules that produced the pole perch ("a rail or a box hides the enemy from below, so platforms are bare decks; supports are thin poles set to the side", [charting.md](charting.md#things-that-cost-a-playtest-to-learn)) still hold. The answer is not a different perch but architecture: a balcony on a building whose wall rises behind the enemy, a bridge over the lane, a rooftop, a doorway to come out of.

## What was measured

Each built-in level streams its world from a baked mesh, one per difficulty, in the same chunked format a custom level's `.pw_geo` carries (16 m slices along the route, built from 0.5 m voxels), plus static prop prefabs (windows, doors, signs, rooftop machinery). All 43 playable levels' Hard worlds were laid on a 0.5 m grid round the lane and joined with every Hard enemy: where it stands when it acts (its grid point and offset), where it appears and the path it runs (the stock sequence's moves). The same code (`tools/check_staging.py`) measures our levels; `tools/official_study/layout_study.py` and `tools/official_study/geosets.py` rebuild the reference from the player's own game file, and `tools/official_study/layout_reference.json` keeps only the spreads. Numbers below are "10th percentile / median / 90th percentile over the 43 levels" unless they say otherwise. They are desk measurements of the game's data, not of play.

What the data shows about how those worlds are made:

- **The world is rebuilt round each chart.** The Normal and Hard worlds of a level differ only near the enemies that differ: 57-98 % of the cells the Hard world adds lie within 3 m of a Hard enemy. The game's own level tool adds a support block under an enemy (a 1.5 × 1.5 m slab where nothing else is there) unless the enemy is marked `noGround`, and cuts the scenery away round it unless it is marked `noCarve`. That happens when their level is baked. A custom `.pw_geo` is loaded as it is, so a custom level builds its own supports and its own openings; the `noGround` and `noCarve` fields in our `.pw_beat` have no effect anyone has observed.
- 15 % of the built-in raised enemies are `noGround`: they stand on architecture the designers built.
- Raised enemies stand 4 m up (66 %), 8 m up (12 %), and 1 to 3 m up (16 %: crates, steps, low roofs, written with an offset).

## The numbers

`python3 tools/check_staging.py "local-scenes/Name.zip"` prints these for a built level beside the built-in spread.

| Number | Built-in 10th / median / 90th | What it means |
| --- | --- | --- |
| raised share | 0.15 / 0.30 / 0.40 | enemies 1 m or more above the floor |
| raised on bare pad share | 0 / 0.12 / 0.45 | of the raised, on a small body of their own (under 6 m² in plan or 3 m across) more than a metre from anything bigger. The levels above 0.3 are floating-block dream worlds (The Fall, Embers, Letting Go) where every structure floats |
| raised on a pole share | 0 / 0 / 0.04 | of the raised, on such a body that stands on a pole to the ground |
| raised on architecture share | 0.42 / 0.80 / 0.98 | of the raised, on a ledge, a top, a bridge or a slab against something bigger |
| out of nothing share | 0.05 / 0.28 / 0.62 | of all enemies, seen as they appear, within 18 m, not dropping, with nothing 1 m tall within 2 m. City and interior levels: 0.01 to 0.10 |
| hidden when appearing share | 0.04 / 0.20 / 0.62 | of all enemies, behind scenery from the player's eye when they appear (two of three sight lines blocked). City and interior levels: 0.22 to 0.78 |
| structure within 2 m of appearance share | 0.15 / 0.50 / 0.90 | something 1 m tall within 2 m of where they appear |
| nothing within 4 m of action point share | 0.06 / 0.33 / 0.79 | standing in empty space when they act |
| side fill within 9 m median | 0.02 / 0.34 / 0.74 | share of the ground within 9 m either side with something over 0.75 m on it |
| nearest wall median m | 1.75 / 5.75 / 16 | metres from the lane's middle to the nearest thing at body height |
| narrow share | 0.03 / 0.31 / 0.72 | share of the route with something at body height within 3.5 m: corridors, alleys, gates, trenches |
| roofed share | 0.06 / 0.36 / 0.76 | share of the route with something over the lane |
| obstacles in a gate share | 0 / 0.29 / 0.70 | obstacles with structure within 3 m on both sides. City and interior levels: 0.5 to 1.0 |
| lonely stretch share | 0 / 0.14 / 0.68 | of the 13 s spans with three or more enemies, those where three quarters of them have nothing within 4 m |

Other measured figures:

- **Where the raised stand** (pooled over all 43): a ledge, balcony, window or rim on a wall that rises past them 31 %; a bridge, beam or catwalk over the lane 18 %; the top of a roof, wall or tower 16 %; a slab against a bigger structure 2 %; an isolated floating slab 18 % (nearly all in the floating-block levels); a pad on a pole 1 %; nothing that was decoded 13 % (dream levels where enemies hover, and art the decoder does not reach).
- **How they appear** (pooled, share of all enemies): run out from behind cover (a door, an alley, a corner: hidden when it appears, then runs) 17 %, in 38 of 43 levels; pop up or be uncovered behind cover 7 % (30 levels); appear framed in a doorway or opening 3 % (31 levels); charge down the lane out of a gate or tunnel mouth 4 %; charge down the lane in the open 12 %; appear beside cover in view 5 %; cross in view 5 %; appear in the open 12 %; drop from above 3 % (12 levels).
- A hidden enemy has run a median **2.5 m** (0.9 / 2.5 / 4.3 per level) before the player first sees it. A runner runs 5 m (90th percentile 6 m), and the median runner passes 1.0 to 1.3 m from the nearest wall.
- **Places**: 4 / 9 / 14 per level, 1.2 / 2.3 / 3.7 a minute, each 10 / 18 / 36 s long. A new place does **not** reliably come with a new musical section: 50 % of section changes (by loudness and kick) have a change of place within 6.7 s, against 44 % by chance. Places change on their own rhythm, about every 18 s.
- **Kinds of place**, share of the route: open ground 25 %, hall or interior 19 %, corridor or tunnel 15 %, street or canyon 15 %, bridge or causeway over a void 11 %, a wall on one side only 7 %, alley, slot or trench 5 %.
- **Height**: the tallest thing within 12 m to the side is 2 / 8 / 20 m (per 10 m of travel); one to four distinct roof heights on the sides (median 2): terraced, not one wall height.
- **Horizon**: something 8 m or taller beyond 16 m to the side in 22 / 72 / 100 % of the route.

How our nine levels measured before this document (`tools/check_staging.py`, December 2026): raised on bare pads 54-100 % (a perch from `gunkata/perches.py` counts as a pad whatever stands near it; on a pole in all but the Grid and the Ring, whose pads float); out of nothing 43-79 %; hidden when appearing 2-23 %; nearest wall 6.25-14.25 m; narrow share 0 in all nine; obstacles in a gate 0-14 %; lonely stretches 12-62 % of spans (the lava works at the end of Fall to Darkness: 78 of 89 enemies with nothing within 4 m from 117 s to the end).

## Places: a vocabulary

Ten kinds of place recur in the built-in levels. Each line says what it is, how the built-in levels use it, and how to build it here. Sizes are in metres; x is across the lane (columns 3 m apart), y up (rows 4 m apart), z along the lane (3 m a second).

1. **Corridor or tunnel with ribs.** Walls 1.5 to 3 m either side, a ceiling or repeated frames (arches, doorways, girders) every 4 to 8 m. Obstacles sit in the frames; few enemies, ahead in the lane or stepping out of side openings. Build: two wall boxes at x = ±2.25 to ±3, frames as two posts and a lintel at the same spacing, the obstacle's shell inside a frame. Write the chart with `Chart(..., side_entry=False)` there ([charting.md](charting.md#choosing-your-lane-width)). Keep the ceiling above 4 m wherever a raised enemy is written, or write none.
2. **Gallery.** An interior with a ledge or balcony along both walls at 4 m (sometimes a second at 8 m), shooters on the ledges, runners from alcoves below. Build: walls at x = ±6 rising to 9-10 m; a ledge 1.5 to 2 m deep at y = 4 along x = ±4.5 to ±6; doorways under it every 6 to 8 m. The ledge edge carries a lit strip, not a solid rail (a rail hides the feet from below: at most thin posts or a see-through pane, [worlds.md](worlds.md#see-through-materials)).
3. **Street of facades.** Buildings either side 5 to 6 m off the lane, 3 to 8 m tall, broken into frontages 4 to 8 m wide of different heights. Runners step diagonally out of doorways; shooters on porch roofs, balconies, in windows, on rooftops. Build: one facade model per frontage width with doors at the ground and windows or a balcony at 4 m, placed at x = ±5.5 facing the lane (worlds.md, "Which way a model faces"), a doorway where each runner starts.
4. **Causeway between blocks.** The lane runs past massive blocks or towers at a regular beat (block 6 m, gap 5 m), sometimes over a void. Enemies stand in the gaps and on ledges on the block faces. Build: blocks at x = ±4.5 and beyond, 8 to 20 m tall, a ledge slab on the lane face at 4 m wherever a shooter stands.
5. **Pillared hall or column field.** A roofed hall or plaza with a grid of columns 1 m or more thick (thin posts read as nothing). Enemies stand among the columns, runners cross between them, the columns hide and reveal. Build: columns on a 4.5 to 6 m grid outside |x| = 2, a roof at 6 to 10 m.
6. **Trench or slot with rims.** The lane cut 3 to 4 m below the ground on either side, 2 to 3 m wide at the bottom. Shooters on the rims look down. Build: two blocks whose tops are at y = 4 with their faces at x = ±1.5 to ±2.5: a rim enemy at column ±1 row 1 stands on the block top.
7. **Bridge, overpass or catwalk over the lane.** A deck crossing the lane 4 m up (or 8 m), the player passes under it, shooters stand on it facing the player. In 35 of 43 levels. Build: a deck 12 m wide (x -6 to 6), 2 to 3 m along the lane, 0.3 to 0.4 m thick, with its top at y = 4, on piers or walls at |x| ≥ 5; enemies at columns -1, 0, +1 row 1. No parapet in front of the feet. Run `tools/check_sightlines.py`: a deck hides a raised enemy beyond it in the same column.
8. **Towers over a void with ledges.** The lane is a bridge through tall blocks; shooters stand on slabs against the tower faces. Where every structure floats (a dream, a digital world) a floating slab is in keeping; in a built world the slab joins the tower.
9. **Low cover field.** Crates, barricades, exhibits, furniture, rubble 1 to 1.5 m tall and 1.5 to 3 m wide, scattered 3 to 9 m from the lane. Runners come out from behind them; others are uncovered as the player passes. Build: small props in the strips the chart leaves free (`hotel_dressing.Dresser.put` refuses the lane and the columns enemies run down).
10. **Open ground with a far skyline.** Rest stretches, charges down the lane out of the fog, flyers. Keep something on the horizon (a skyline, mountains, a ship) and keep it short: open ground is a quarter of the built-in routes, and the enemies in it come from the distance or from the far side of something.

Rules of thumb for the route:

- **Change the place about every 18 s** (10 to 36 s), and give each its own outline ([worlds.md](worlds.md#a-theme-is-a-journey)). Time the big ones to the music where it matters, but a change need not wait for a section.
- **Go narrow.** About a third of a built-in route has a wall within 3.5 m; none of our nine did. A corridor, a gate, a trench or an alley between two open places is the cheapest way to make a route feel built.
- **Put the obstacles in the architecture.** A pillar in a doorway, a duck bar that is the lintel of a gate or a pipe across a corridor: a median 29 % of built-in obstacles have structure within 3 m on both sides, and half to all of them in the city and interior levels. Build the gate round the shell ([worlds.md](worlds.md#building-a-prop-round-an-obstacle)): its posts outside |x| = 2.25, its lintel above 2.5 m (or the bar's own shell as the lintel).
- **Terrace the heights.** Two or more roof heights along each side, a tall landmark every few places (8 to 20 m within 12 m of the lane).
- **Roof about a third of the route** (halls, tunnels, bridges, overhanging upper floors).
- Walls more than 9 m from the lane are not seen ([worlds.md](worlds.md#fog-and-distance)): fill within 9 m.

## Raised enemies stand on architecture

- **A wall rises behind or beside the enemy, never in front of its feet.** A balcony or ledge on a building's lane face, a window sill set into a wall, a rim, a rooftop edge: the player sees the enemy against the building. A rail or a box in front of the feet hides the enemy from below (that rule still binds); a ledge's front edge is open or carries thin posts or glass.
- **Aim for 80 % on architecture**, the built-in median: ledge or balcony about a third, bridges about a fifth, tops about a sixth.
- **Stand him at the front edge of his foothold, with no lip in front of him.** From the player's eye 1.65 m up on the lane, a man standing back from his ledge's edge, or behind a raised kerb, parapet or deck edge, shows only his head over it. Both torso-and-head sight rays pass him; in the headset he was "only the tops of their heads ... kinda hard to know they're there" ([lessons/mistakes.md](lessons/mistakes.md), 18). Put his feet within about 0.3 m of the edge he faces the lane from, and keep the ledge's top flush with nothing rising in front of his feet. A side-stander in a doorway or between piers needs the opening wide enough that its jamb does not clip his shoulder from the lane. `tools/check_sightlines.py` measures the share of his body seen (MUST FIX `body` under half when due, WARN under 70 %).
- **Size the ledge for the figure.** 1.5 to 2 m deep, at least 2 m long; the wall behind it rises at least 2.5 m above the ledge (the measurement counts a wall that rises 1 m past the feet).
- **Put the support behind, not beside, a floor enemy.** A pier or bracket under a balcony stands against the wall, so it cannot hide a runner arriving beside it.
- **Low raised enemies** (1 to 3 m) stand on crates, steps, a low roof or a vehicle: write them with an offset and build the thing under them.
- **When a bare pad is acceptable**: in a world where everything floats (the Grid's data space, a dream), a floating slab is in keeping (the built-in floating-block levels stand up to 60 % of their raised enemies on one). A pad on a pole is not in any built-in level's vocabulary: if one is unavoidable, make it a thing of the place (a lamp post's platform, a mast's crow's nest, a crane's cab), not a generic deck.
- **Every raised enemy still needs a surface at its feet**: the build fails without one ([charting.md](charting.md#things-that-cost-a-playtest-to-learn)). A perch style keeps working as the fallback for enemies the architecture does not reach; the goal is that it reaches almost all of them.
- **Let the builder do it**: `footholds='masonry'` (or another style) in the level's `Level` builds ledges, bridges, terraces and towers under the raised spots by these rules and tests each against sight lines and paths ([Footholds and carving](#footholds-and-carving-the-builder-does-it)). Build the special places by hand; the builder claims what you built and fills in the rest.

How to build a ledge with modelkit, as a building on the left of the lane (front on +x, [worlds.md](worlds.md#which-way-a-model-faces-and-the-view-angles)):

```python
from gunkata.modelkit import BODY, GLOW, Node


def balcony_front(width=6.0, height=9.0, ledge_y=4.0, depth=1.8):
    """A facade with a balcony at ledge_y: the wall rises behind the figure, the front edge is open and lit."""
    root = Node('DemoBalconyFront')
    wall, lit = root.shape(BODY), root.shape(GLOW)
    wall.box((-1.0, height / 2, 0), (2.0, height, width))               # the building's face, 2 m thick
    wall.box((depth / 2, ledge_y - .15, 0), (depth, .3, width))         # the ledge, top at ledge_y
    for z in (-width / 2 + .3, width / 2 - .3):                          # brackets against the wall, not under the feet
        wall.box((.35, ledge_y - 1.0, z), (.7, 1.4, .3))
    lit.box((depth - .03, ledge_y - .32, 0), (.06, .06, width))         # lit strip under the lip
    wall.box((.05, 1.2, 0), (.1, 2.4, 1.2))                              # a door frame under it for a runner
    return root
```

Place it with its face at x = -4.5 so that the ledge's front edge is at x = -2.7 and an enemy at column -1 row 1 (x -3, y 4) stands on it; check it with `python3 tools/model_view.py balcony_front out.png --module ... --views 0 315 270`, and run `tools/check_sightlines.py` and `tools/check_staging.py` after the build. (A sketch, not in any level.)

## How enemies enter

How enemies enter depends on the kind of place: built, mixed or open ([audit](lessons/rules.md)). Built-in enemies stand in doorways or gaps, on architecture, and in plain formations on empty stages. See [built-in levels](lessons/built_in_levels.md) for where they stand. A vocabulary:

- **A. Door or alley run-out.** The runner starts inside a doorway, behind a corner or in an alley mouth, hidden, and runs 2 to 5 m into view. Build the doorway where the run starts: the default run starts 5 m out to the enemy's own side 1.25 s before its cue ([charting.md](charting.md#choosing-your-lane-width)), so a column ±1 runner starts at x = ±8 and a door there, in a facade at x = ±8, is its source. A door that opens is a tweened leaf 0.3 to 0.5 s before the enemy appears (`hotel_stunts._room_door`); a dark open doorway is static (`hotel_dressing._service_bay`). `tools/check_sightlines.py`'s `RUN-IN` line names a runner whose start is inside scenery: that is right when the scenery is its door.
- **B. Step-out on a ledge.** A raised shooter steps from the wall to the ledge edge. The stock pop-ins appear in place, so stage the step as a door or window in the wall behind the ledge, opening as it appears.
- **C. Uncovered as the player passes.** The enemy stands in an alcove, behind a column or a corner, and comes into view as the angle opens. Nothing to build but the corner; put the enemy 0.5 to 1 m behind its edge.
- **D. Framed.** It appears in a window or doorway (sides and a lintel round it).
- **E. Overwatch.** On a bridge or rim over the lane, above the player.
- **F. Charge from a mouth.** Runs down the lane out of a gate, a tunnel mouth or a breach.
- **G. Converging fan.** Several runners at once from both sides of a hall or street, each from its own door or gap.
- **H. Drop.** Lands from a roof or catwalk that is there to drop from (`:drop`, [worlds.md](worlds.md#enemies-arriving-through-events)).
- **I. Out of the fog.** Appears 18 m or more away and charges: the distance is its cover.

Rules of thumb: at least half of all enemies should appear within 2 m of something at least 1 m tall (built-in median 50 %); keep "out of nothing" under 38% in built places, 45% in mixed places and 70% in open places ([audit](lessons/rules.md)); hide about a fifth when they appear, and let them run 2 to 3 m before they are seen; a stretch of open ground with a crowd in it is the "lonely stretch" the check flags.

## Avoiding barren stretches

A barren stretch is not only an empty one. The built-in levels have open stretches too (open ground is a quarter of their route); what they rarely have is a crowd of enemies standing about in that emptiness. `tools/check_staging.py` flags both:

- `barren`: side fill within 9 m averaged over 13 s under the built-in 10th percentile, with no roof, for longer than 10 s.
- `lonely`: for longer than 10 s, three quarters or more of the enemies acting in each 13 s have nothing 1 m tall within 4 m of where they stand. A bare pad and a thin post do not count as something.

Fix a lonely stretch by building what the enemies stand by and come out of (a gate, a gantry with its stairs, a wall end, crates), not by adding distant scenery: something beyond 9 m does not change what the player sees round an enemy.

## Footholds and carving: the builder does it

The game's own level tool builds a support under each enemy and cuts the scenery away round it when a level is baked; a custom level gets neither. `gunkata/footholds.py` does that work at build time, for any level that asks for it with one field of its `Level`:

```python
LEVEL = Level(..., footholds='masonry')          # a style: masonry, scaffold, timber, rock, crates, neon
LEVEL = Level(..., footholds=Footholds('rock', no_carve=('PiratesShip*',), keep_clear=((96, 104),)))
```

A level made with `python3 -m gunkata new-level` has `footholds='masonry'` from the start. Without the field the build is as before: every raised enemy on a perch from `gunkata/perches.py`.

### What it builds under raised enemies

For every raised spot in `chart.perches`, in this order of preference:

1. **Existing structure.** A static prop of the level already has an upward surface under the feet (within 0.25 m below to 0.05 m above, 0.35 m round): the spot is claimed, nothing is built.
2. **Ledge.** A static prop of the level rises past the figure within 4 m beside it (on its own side of the lane): a deck from that wall to half a metre in front of the figure, on brackets against the wall. Nothing stands in front of the feet; the lit strip is under the edge.
3. **Bridge.** Spots over the lane, or facing each other across it at one height (4 m or more up) and within 4 m along it: one deck across the lane on two piers outside it, stepped so the deck stands no more than half a metre in front of each figure, with a screen wall along its back and a door in it behind each figure when that hides nobody.
4. **Support.** Otherwise a building of the style beside the spots: a terrace 2.6 m deep whose wall rises 2.8 m past the figures (then 1.2 m, then flush), with a dark doorway in its face behind each figure and a deck tongue to each one; or, where a nearer figure's deck would hide a further one, a walk along the back of the group with a narrow tongue forward to each figure on a pier. Failing that, a tower 2.6 m wide under the single spot. Spots over the lane that no bridge carries get a deck reaching out from a building on one side.
5. **Pad.** Only as the last resort: a small pad of the style, named `PerchFoothold...` so `tools/check_staging.py` counts it as a pad, tried at three sizes and with its post behind or out to the side until it hides nobody. Every pad is reported with the reason each structure failed.

Neighbouring spots on one side at one height (less than 4.5 m apart along the lane, at most 14 m in all) become one structure: a gallery, a terrace. Wherever a runner crosses the ground floor of a structure, the structure gets a passage (1.7 m wide, 2.7 m high, framed in the style) at that point, so the runner comes out of a door, not through a wall.

Every candidate is tested before it is kept, and the next candidate is tried if it fails:

- it hides no enemy: two eyes (1.65 m up, 64 mm apart) to the torso and head of every enemy at its row time, half a second later and at its beat, against the triangles actually drawn (the test `tools/check_sightlines.py` makes on the built level);
- it touches no enemy's body along its path from spawn to rest (the path model of `tools/check_paths.py`: the stock sequence's moves, a body of spheres), against both its boxes and its drawn triangles;
- nothing below 3.5 m inside |x| < 2.3 (the player leans), nothing within 1.5 m along the lane of an obstacle inside |x| < 3 below 3.5 m, nothing over a pillar below 4.6 m;
- nothing within 1 m of a moving set piece at rest, nor in a `keep_clear` span;
- it does not overlap another generated structure, and does not sit inside a prop of the level unless that prop is a repeated one that may be carved (a lamp post, a crate): that prop makes way and is counted as cleared;
- the whole lot stays within `budget` triangles (60 000 by default). Identical structures share one model; everything is static, so a replay starts as the first run did. The same chart always gives the same world.

### What carving opens

Every enemy path that passes through the level's own static scenery while the enemy is in front of the player (0.5 to 47 m ahead) is opened. Contacts of the legs with the ground or a kerb under the feet are not counted (`tools/check_paths.py` calls those `feet`). The prop in the way, if it is one the level places at least twice, is:

1. swapped for its opening variant, if `openings` names one (`openings=(('HarbourWall', 'HarbourWallGate'),)`: both models in the level's `propsDictionary`, the variant at the same place);
2. else moved: 0.8, 1.6 or 2.4 m along the lane, or away from it, to the first place where it touches no path, hides no one it did not hide already, and stays out of the lane and out of every generated structure;
3. else removed, and where it was a wall segment (2.4 m tall or more, longer along the lane than across it) a doorway frame of the style is put in the gap if that passes the tests.

A repeated prop that hides an enemy at its row time, half a second later or at its beat is moved or removed the same way (`sight lines opened` in the report).

Never carved, and reported for the author instead, in `tools/check_paths.py`'s words (`left for the author: MUST FIX runs through ...`): an obstacle's shell; a prop the level places only once (a hand-modelled set piece); anything with a tween; a prop that carries a raised enemy or a generated ledge; anything matching `no_carve`; and the level's ground mesh.

### Entrances

An enemy on the floor that appears in view, 0.5 to 18 m ahead, not dropping, with nothing 1 m tall within 2 m of where it appears (the "out of nothing" of `tools/check_staging.py`) gets an entrance of the style, if one passes the tests:

- a side runner: a wall across its run with a doorway it runs out of, and a dark back wall behind its spawn point;
- an enemy that appears where it stands, beside the lane: a wall behind it with a dark door, framing it;
- a shield guard, or anything that appears in the lane: a gate over the lane behind it (posts at |x| 2.45 to 3.15, a lintel from 3.7 to 4.4 m).

`tools/check_sightlines.py` lists the runners that start behind these as `RUN-IN`: that is the doorway doing its job.

### The report line

```
  footholds (masonry): 34 raised spots: 0 on existing structure, 0 on ledges, 5 on bridges, 27 on supports, 2 on bare pads; carving: 5 paths opened (8 parts moved, 0 removed, 0 swapped), 2 sight lines opened, 0 left for the author, 4 props cleared for structures; 9 entrances
    bare pad: 79.00s n-1^ (Normal, x -3 m) at x -3, 4 m up, z 247.5 (bridge would hide 81.00s n-2^ ...). Build architecture there (docs/layout.md).
    left for the author: MUST FIX runs through  10.00s n-2 (Normal, x -6 m): it runs through World 2 (the level's ground mesh (.pw_geo), which is not cut). ...
```

A bare pad line names the spot and why each structure failed: usually two raised enemies close together in depth, where any support of the nearer one stands in the sight line to the further one. Move one of them (another column, a beat later, another height) or build that place by hand.

### The settings

| `Footholds(...)` field | Meaning | Default |
| --- | --- | --- |
| `style` | a name in `footholds.STYLES` or a `Style` instance of your own | `'masonry'` |
| `carve` | open paths and sight lines through the level's repeated scenery | `True` |
| `entrances` | give enemies that appear out of nothing an entrance | `True` |
| `no_carve` | fnmatch patterns of prop keys never moved or removed | `()` |
| `openings` | `(prop key, opening variant key)` pairs | `()` |
| `keep_clear` | `(seconds from, seconds to)` spans of the ride where nothing is generated: a set piece's sweep the build cannot see | `()` |
| `budget` | triangles the generated parts may add in all | `60000` |
| `materials` | `(role, material)` pairs that override the style's palette (roles `mass`, `deck`, `trim`, `dark`, `metal`), e.g. `(('mass', PAINT_BONE),)` for a mod-kit build | `()` |

### The styles

| Style | What it builds |
| --- | --- |
| `masonry` | dressed stone: plinths, string courses, battlements, arched dark doors, stepped corbels |
| `scaffold` | steel scaffold: stanchions, cross-bracing, a clad back wall, grated decks, a ladder, lit top rails |
| `timber` | timber framing: posts, plank walls, knee braces, board decks, framed doors |
| `rock` | rock: uneven leaning courses with broken crowns, cave-mouth doors, slab shelves |
| `crates` | cargo: stacks of strapped crates of uneven height, pallet decks |
| `neon` | data space: dark monoliths outlined in light, lit deck edges, lit door frames |

They paint with `BODY` (the level's main colour), `GLOW` and, in a mod-kit build, `PAINT_BLACK` for doorways and `PAINT_GUNMETAL` for steel. Frames of every style on a test level are the evidence they read as architecture; none has been seen in a headset.

### Writing a style of your own

A style only draws. The shared code decides every volume (where the terrace, the deck, the pier, the doorway go, and how big), tests it, and hands the style boxes in world coordinates to fill. Subclass `footholds.Style` and override what you want; the rest falls back to plain blocks:

```python
from gunkata import footholds
from gunkata.modelkit import PAINT_BONE


class Adobe(footholds.Style):
    name, describe = 'adobe', 'mud brick with timber beam ends'

    def palette(self, modkit):
        return {**super().palette(modkit), 'mass': PAINT_BONE if modkit else footholds.BODY}

    def mass(self, s, lo, hi, role, face):          # role: terrace, tower, pier, jamb, lintel, back
        s.box('mass', lo, hi)                       # the wall itself, filling the box
        axis, sign = face                           # the face toward the lane: ('x', -1) is the face at lo[0]
        if role == 'terrace' and axis == 'x':
            x = lo[0] if sign < 0 else hi[0]
            for z in footholds.np.arange(lo[2] + .6, hi[2], 1.2):      # beam ends under the roof line
                s.box('deck', (x - .15, hi[1] - .6, z - .1), (x + .15, hi[1] - .4, z + .1))

    def door(self, s, face, centre, width, height, passage=False):
        if not passage:                             # a passage is open: frame it, never close it
            footholds._panel(s, 'dark', face, centre, width, height, .1)


LEVEL = Level(..., footholds=footholds.Footholds(Adobe()))
```

The methods: `mass(s, lo, hi, role, face)` a solid volume; `deck(s, lo, hi)` a slab whose top is `hi[1]`; `bracket(s, face_x, x_edge, top, z)` a support under a deck against its wall; `door(s, face, centre, width, height, passage)` a doorway on a face (`face` is `(axis, coordinate, sign)`, `centre` is `(along, bottom)`); `lip(s, lo, hi)` the lit strip under a deck edge; `pad(s, x, top, z, size, post)` the last resort. Draw with `s.box(role, lo, hi)` or `s.shape(role).<primitive>(...)` (local z is world z minus `s.zc`). Keep every shape within the box you are given plus 0.15 m of trim, never draw across a `passage`, and never put anything above a deck's top where a figure stands. The tests use the boxes for paths and the drawn triangles for sight lines and paths, so a style that strays is caught and the candidate dropped, but it then falls back to a pad.

### What it cannot do

- **The ground mesh is not cut.** A custom level's `.pw_geo` is one triangle mesh per 16 m slice, not voxels: there are no cells to remove, and a slice's faces are often 16 m long. A path through it is reported. Raise or move the ground in the level's own terrain code (for the scaffold's road: a half width that keeps the column-2 runners, who start 11 m out, off the bank).
- **Moving set pieces are only avoided at rest.** The build keeps 1 m from each animated prop's resting box; where its tween sweeps, give the seconds in `keep_clear`.
- **A hand-modelled prop placed once is never carved**, nor a prop whose model is one piece across many metres (a whole street front as one model): it can only be moved or removed whole. Build long walls from repeated segments, or name an opening variant.
- **It does not judge the look.** The structures follow the spots, not a plan of places; they make a route read as built, not as a designed journey ([A theme is a journey](worlds.md#a-theme-is-a-journey)). Hand-built places still come first: a level's own architecture under a spot is claimed before anything is generated.
- **Two raised enemies close together in depth** (3 to 6 m) on the same side, or alternating sides a beat apart, can leave a pad: any support of the nearer one stands in the sight line to the further.
- It knows the obstacles from the chart and keeps clear of them; it does not build gates round them ([Put the obstacles in the architecture](#places-a-vocabulary) stays the author's).
- All of this is a desk estimate from the sequences' straight moves. Only the headset says whether it reads.

### An existing level adopts it

Add `footholds='masonry'` (or the style that fits) to its `Level` and build. Hand-built works keep their spots (a structure under the feet is claimed first), any spot the level already moved to `chart.on_scenery` is left alone, and the rest get footholds. Then run the checks below and look at frames of every place that changed. If a level's repeated props must not move (a ship's rail, a fence that is part of a set piece), list them in `no_carve`.

## Checking

```sh
python3 tools/check_staging.py "local-scenes/Name.zip"            # WARN lines, the signature beside the built-in spread
python3 tools/check_staging.py "local-scenes/Name.zip" --json     # every enemy's measurements
```

| Line | Means | Do |
| --- | --- | --- |
| `WARN perch` | a raised enemy on a bare pad: the prop under it and its size (a footholds pad is named `PerchFoothold...`) | stand it on architecture (above, or `footholds`), or make the pad a thing of the place |
| `WARN nothing` | an enemy appears in view, within 18 m, with nothing 1 m tall within 2 m | a door, an alley, a parapet, crates, a column, a wall end where it appears |
| `WARN barren` | 13 s averages of side fill under the built-in 10th percentile for longer than `--barren-seconds` | build within 9 m of the lane |
| `WARN lonely` | a stretch where most of the enemies stand in empty space | build round them |
| `note signature` | the level's numbers; `?` marks one outside the built-in 10th to 90th percentile | outside is unusual, not wrong |

It reads only the ZIP and takes about 15 s. The exit status is 0; with `--strict` it is 1 when the share on bare pads or out of nothing is above the built-in 90th percentile. Obstacle shells are left out (the built-in measurements have no obstacles either); see-through materials do not count as solid. It does not check runs through scenery or flying bombs: that is `tools/check_paths.py`.

What the measurement cannot see: the built-in levels' animated set pieces and a few art prefabs are not in the baked world (some floating enemies in the dream levels stand on them), the paths are the sequences' straight moves, and the grid is 0.5 m. Whether a structure reads as belonging to the place is for the person in the headset to say: send frames from `tools/preview_scene.py` first ([worlds.md](worlds.md#working-from-a-reference)).
