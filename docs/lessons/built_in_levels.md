# What the built-in levels do

What the 43 built-in Hard levels of Pistol Whip do with place, enemies, music, colour and threat, measured, and what each finding means for a designer building a level in this repository. Read it before you design a level's places and before you put an enemy anywhere.

**Publishing line.** This document holds prose and pooled numbers over the 43 built-in Hard levels: medians, percentiles across levels, and shares pooled over every enemy. A level is named only where a sentence describes it. It holds no per-level tables, no coordinates, no timelines, no colours of a built-in level, no chart passages and nothing a reader could use to rebuild a built-in place or passage. Where a finding came from watching the project's owner play built-in levels in a headset, only the conclusion is here; the recordings, their timings and their frames are not.

## How this was measured, and how far to trust it

- **The worlds.** Every built-in level's baked world and every static prop's mesh were laid on a grid of 0.25 m across and up and 0.5 m along the route. Moving props, particles, crowds, paint and kerbs are not in it. An earlier pass on a coarser 0.5 m grid is the basis of [layout.md](../layout.md); where the two differ, this one is on exact geometry and is the later reading.
- **The enemies.** Each enemy was read where it stands on its beat (its *stand*) and, for an enemy that runs 2 m or more (a *mover*), where it starts (its *entrance*). Each spot was classed into one of twelve anchor kinds ([the five kinds in detail](#places-the-five-kinds-in-detail), T5).
- **The places.** The route was cut every 4 m into five measured kinds by the walls at body height on each side and the roof (definitions in T2). Stretches of one kind were merged into *places*.
- **The figures.** A fixed classifier sorted enemies into sixteen figure kinds by their due times and positions (T6). It is coarser than reading a chart by hand: a stream of singles two beats apart counts as a "line".
- **Checks.** The measures agree with the earlier study's hand-staged readings at r 0.62 to 0.93 and with a camera-based checker at r 0.87 to 1.00 on the levels both read. The headset recordings confirmed the desk camera's field of view to within 5 % and the size of an enemy on screen exactly.
- **Blind spots.** Enemies standing on moving props (rising pillars), what a prop looks like, colour, and the spawn flare are not in the geometry. The grid calls an open causeway with a crowd on both sides "open" because nothing stands beside the lane at body height (see [finding 10](#10-open-stages)).

**The reference levels.** Twelve built-in levels are the ones this project holds up as the best-feeling. Where a finding gives a second number for "the reference levels", it is pooled or a median over those twelve. Only six of 31 tested measures separate them from the rest ([finding 7](#7-what-the-reference-levels-do-more-of)).

**The old order of work is superseded.** This project used to chart first on an abstract grid (an automatic draft, then hand edits), then fit footholds and carve the world round the finished chart, and then fix rows one by one through headset rounds. It produced subpar results: enemies that stood beside the lane in mid-floor with scenery merely nearby, places that were all the same middle width, nothing that came out of hiding. The findings below are why the order is now: hear the song, ask the person, design on paper, critique it, build the places empty, dress them, put every enemy on an anchor, run the gates, review the whole level at the desk, and only then one headset ask.

---

## 1. Where an enemy stands

**What the built-in levels do.** An enemy nearly always stands *in* something (a doorway, a gap between panels, under an arch), *on* something that is part of the building (a wall top, a gantry, a balcony, a terrace, a plinth, a tower), or in a plain, usually symmetric formation on an otherwise empty stage (a row across a hall floor, a pair on a runway, a file down a tunnel). What they almost never do is stand an enemy beside the lane on bare floor, having walked there in plain view, with scenery merely somewhere behind it.

**The numbers.** Where enemies stand on their beat, pooled over all 43 (the reference levels in brackets): open floor 24 % (23 %), beside a wall or column 13 % (14 %), on a ledge 12 % (10 %), in a door 10 % (11 %), within reach of the player 7.5 % (10.5 %), beside cover a metre or more tall 7 % (10 %), on the centre line 6.5 % (6 %), on a slab 6 % (3 %), on top of a mass 5 % (5 %), on a bridge over the lane 4 % (2 %), on a terrace below the lane 3 % (3 %), in a gap 2.5 % (3 %).

The open-floor quarter is mostly members of rows, pairs and lines. The enemies that stand on open floor, came from open floor in view, and belong to no formation (*unanchored*) are 4 % of a typical level (10th to 90th percentile 0.1 to 9 %) and 2 % in the reference levels. No reference level exceeds 9 %. This is one of the few things the built-in levels essentially never do, and it was this project's commonest case before the place study.

- **Openings are door-width.** Where an enemy appears in an opening (structure within 2.5 m on both sides), the opening is a median 1.75 m wide (per-level medians 1.25 to 2.75 m). This project's builds used to put enemies in openings 2.5 to 3.5 m wide: a bay, not a slot.
- **Enemies spawn inside geometry.** 17 % of enemies in the median level (reference levels 27 %; 4 to 44 % across levels) appear with their body inside a wall, a prop or a carved slot and walk out of it. It is a normal entrance, not a fault.
- **Hidden entrances.** In the median level 29 % of enemies are hidden from the player when they appear (10th to 90th percentile 7 to 63 %; the reference levels 41 %). The built interiors hide the most: Replicants, The Grave and Black Magic hide about three quarters of their enemies when they appear; Another Day, an open stage of rising pillars and slabs, hides none. Of movers, 43 % start hidden. 6 % start more than 26 m away, inside the fog.
- **Raised enemies.** About 30 % of enemies stand a metre or more up; nearly all of them on world geometry at their beat (98 %), and 43 % of raised movers run along structure rather than through the air. Most stand 4 m up ([layout.md, "What was measured"](../layout.md#what-was-measured)).

**What it means for a designer here.** Give every enemy a named anchor before it gets a beat: a door, a gap, a ledge, a wall top, a plinth, a bridge, a mark on the ground, a slab in a set, or a place in a formation on the centre line. An enemy that only has a column and a row has no anchor. Cut openings to the enemy (about 1.75 m, never a 3 m bay), let enemies start inside a slot and walk out, and hide a share of entrances that suits the kind of place ([finding 3](#3-five-kinds-of-place-and-what-each-offers)). The building recipes for ledges, bridges and doorways are in [layout.md](../layout.md); the anchor kinds and their shares by place are in T5 below.

## 2. The kind of place comes first, and the anchor is made to the enemy

**What the built-in levels do.** The game's own level editor builds a level in this order. The designer chooses world sections (generated geometry of a type with a seed: the types in the game data are Ground, Rooftop, SplitRooftop, Filled, Alley, Hallway, Room, Office and Empty), places enemies on the music against that geometry, lets the baker build floor under each enemy (the default; the editor's Skip Ground Build turns it off) and cut paths and sight lines for its sequence, and then corrects by hand with *volumes* (the editor's Volume tool: boxes that add or subtract geometry) and decor. Colour is laid separately, in Colour Sections that set the main, fog, glow and enemy colours with a blend time. The official Pistol Mix guide describes this order ("World Sections are randomised geo with a seed"). The data shows every step of it:

- The Hard and Normal worlds of one level differ only near the enemies that differ: 57 to 98 % of the cells the Hard world adds lie within 3 m of a Hard enemy.
- The levels hold 5,245 hand-placed volumes. A median 40 % of a level's enemies appear or stand within 2 m of one, and 53 % of all volumes lie within 3 m of an enemy. The hand edits of the world are made at the enemies.
- The kind of place predicts the kind of entrance across levels: the share hidden at appearance rises with the share of tight route (r 0.76), and the share that appears out of nothing rises with the share of open route (r 0.83).

So a built-in anchor is partly offered by the generated section and partly made to order, enemy by enemy, after the place exists. The figures the owner saw in the headset are sentences about the architecture ("one on each wall top", "one in each gap", "a file down the tunnel", "a row across the empty runway"), and none of them can be composed before the bays, gaps, tunnel and runway exist.

**A test that settles who places.** A place-first procedure written in code was given the real designer's choices for eight levels it had never seen (the identity, the figure of each passage) and asked only to place the enemies. It put 45 % of them on the kind of anchor the real level used, against 43 % for anchors drawn at random from the same place; the ceiling, given the same choices, is 67 %. Where an enemy stands inside a place is not a lookup from what the place happens to offer. [what_data_cannot_decide.md](what_data_cannot_decide.md) has the whole test.

**What it means for a designer here.** This repository has no baker. Its equivalent is: declare the places and their anchors before any chart; when a figure needs an anchor the place does not offer (a slot, a ledge, a slab), add it to the declaration and build it. Never chart first and leave the anchors to a foothold pass afterwards: that is the superseded order, and it is what produced enemies in mid-floor with scenery merely nearby. The foothold builder ([layout.md, "Footholds and carving"](../layout.md#footholds-and-carving-the-builder-does-it)) remains a fallback for spots the declared architecture does not reach, not the way anchors are made.

## 3. Five kinds of place, and what each offers

**What the built-in levels do.** Measured per 4 m of route, the places come in five kinds, and the kind decides where enemies can stand.

- **Tight** (walls within 4 m on both sides, one within 2 m): the corridor, the tunnel, the slot. 43 % of enemies stand in a door or gap (2 % in open places); 18 % on a ledge; 47 % of movers start in a door. Out of nothing 4 %, hidden at appearance 53 %. Near singles and lone heavies are commoner here than anywhere (near singles 18 % of figures, heavies 13 %); rows are rare (4 %). Most built-in ledges are 4 m up.
- **Hall** (both sides within 8 m, roofed): beside a wall or column 25 %, on a ledge or balcony 19 %, at cover 8.5 %, in a door 8 %; a quarter of movers start in a door. The halls the owner played in a headset offered a lit door or exit at the far end, and runners came out of it straight at him, a dark figure against the bright opening.
- **Street** (both sides within 8 m, no roof): a mix. Beside a wall 21 %, open floor 18 %, ledges 13 %, doors 7 %, tops 7 %.
- **Side** (a wall on one side only, or mid width): open floor 32 %, beside a wall 11 %, ledges 10 %, slabs 7 %.
- **Open** (nothing within 12 m): open floor 44 %, slabs 13 %, the centre line 11 %; 59 % of movers start on open floor and 2.5 % in a door. Out of nothing 45 %, hidden 8 %. Rows are three times as common as in tight places (12 % of figures).

Levels that live in one kind show it plainly. Dark Skies, mostly tight Filled and Office interior, puts about two in five of its enemies in a door. Pretty Waste, nearly all Room, stands 43 % of its enemies beside a wall. The Heat Seeker, all Ground, is mostly rows on open floor (61 % of its figures). Revelations, a run of dense interiors, fills its near row with runners who walk in from the side out of the architecture.

The game's section types map onto these: Filled and Office sections are the tight interiors (66 and 62 % of their route tight, 94 and 83 % roofed; a third and a quarter of their enemies in door slots); Hallway and Room are the halls; Ground and Empty are the open ground; Rooftop, SplitRooftop and Alley are the streets (T1).

**Anchors repeat on a pitch.** Between successive enemies on the same kind of anchor on the same side, the median distance along the route is 10 to 14 m, most often 6, 8 or 12 m (2, 2.7 and 4 seconds at the player's 3 m a second). Terraces below the lane repeat at 7 m. The figure is restated because the architecture repeats: one wall-top enemy per pillar bay down a corridor, one enemy per opening in a partition wall, a row restated every two bars on the same marked floor.

**Figures by anchor.** Rows and mirrored pairs stand on open floor (45 and 38 % of them); towers and volleys on ledges (35 and 24 %); near singles in doors and beside walls (41 %); a lone heavy most often on the centre line (24 %) or in a door or gap; guards and close runners end in reach by definition. Quiet bars are isolated singles (37 % of quiet figures against 22 % of loud); loud bars add rows, volleys, clusters and close runners. A level uses 11 of the 16 figure kinds (9 to 13), and two to five of them carry a tenth or more of its enemies each.

**What it means for a designer here.** Choose the kind of each place first, then the figures its anchors allow. A corridor offers door slots and ledges on a pitch; a hall, its walls, columns, balconies and a lit end door; an open stretch, floor columns at x 0, ±3 and ±6, the centre line beyond a gate, slabs in sets. If a passage's figure needs anchors its place does not offer, change the place or change the figure; do not put the figure on bare floor. Build the anchors on a 6, 8 or 12 m pitch so a restated figure lands in the next bay. [layout.md, "Places: a vocabulary"](../layout.md#places-a-vocabulary) has build recipes for each kind.

## 4. About fourteen places a level, eleven seconds each, with changes of scale

**What the built-in levels do.** A level is a median 14 places (7 to 19), each a median 11 seconds long (every kind 9 to 13 s; single places run from 4 to 46 s). The place changes 3.7 times a minute. The longest unbroken stretch of each kind per level runs a median 13 to 19 s. The game's own generated sections are 5 s long at the median for the tight interiors, 10 to 11 s for halls and alleys, 14 s for open ground and 21 s for rooms.

Built-in levels go to the extremes and alternate. A change of *scale* (two kinds apart: tight or hall straight to side or open, or tight to street) happens a median 5 times a level (2 to 10; the reference levels 5 to 10); Religion, a nave and plazas between tall slabs, changes scale 17 times, far more than any other. The commonest step is between side and open (129 of 537 changes); tight goes to hall or side, seldom straight to open (16). Levels open on every kind and end on open or side ground 25 times in 43. In the owner's headset sessions the scale changes were the events: a corridor bursting into a hall, a tunnel opening onto an airfield, a doorway into the next room.

How this project's levels differed: they lived in the middle width. A wall within 2 m of the lane for 0 to 11 % of the route (built-in median 18 %, reference levels 25 %); nothing within 12 m for 1 to 10 % (built-in median 29 %); both sides 4 to 8 m off for 27 to 71 % (built-in median 13 % on the same measure).

[layout.md](../layout.md) counts 9 places a level at 18 s each: that is the earlier, coarser classification on the 0.5 m grid, which joined short stretches. Both readings say the same thing: places change on their own rhythm.

**What it means for a designer here.** Plan ten to eighteen places, a median of about 6 to 18 s each, and at least two changes of scale. Commit to the extremes: a built level needs a wall within 2 m of the lane for at least about 11 % of its route; a level should not spend more than about half its route at street width. Where the two or three scale changes go on the song is a choice (next two findings); the levels studied closest put them on the biggest moments, and that is the usual choice here: state it as a choice in the design.

## 5. Density follows loudness, and only loudness

**What the built-in levels do.** Enemies a minute, median of levels: **22 in quiet bars, 51 in mid bars, 74 in loud bars** (quiet = more than 9 dB under the song's loud level; loud = within 4 dB of it). At equal loudness the five kinds of place are within a few enemies a minute of each other (loud bars: 71 to 78 in every kind). Bars with no enemy at all: **67 % of quiet bars, 33 % of mid, 14 % of loud**. Over whole levels, 44 to 115 enemies a minute (median 68); the reference levels are sparser (median 60 against 71 for the rest).

The music predicts rests well. Bars where the drums stop or the level falls 5 dB rest (one event or none) 64 % of the time against 24 % for any bar, in 10 of the 12 reference levels. The bar before a breakdown, a drop or the drums' return rests 40 to 47 % of the time against 25 %. Body moves, punches and shots go on the quarter beat (91 to 92 % in the reference levels' body passages).

**What it means for a designer here.** The amount per passage is deterministic: take it from the loudness of each bar, empty the bars the table says to empty, and leave the bar before a 4 dB jump empty. Do not raise density because a place is tight or lower it because a place is open. Put every enemy, obstacle and punch on a beat. [music.md](music.md) carries the music findings in full, including what the music does *not* decide (which bars carry the body, which figure a passage gets).

## 6. What the place owes the music, and what it does not

**What the built-in levels do.** Across the 43, the places are not laid on the song's sections. Within 0.75 s of a music section boundary (chance in brackets):

- the start of one of the game's generated sections: 33 % (19 %), a weak link;
- a measured change of place: 23 % (20 %), no link;
- a change of scale: 24 % (19 %), hardly any;
- a colour change: 34 % (20 %); a colour change of 60 degrees of hue or more: 39 % (20 %), the clearest link;
- a moving set piece firing: 21 % (19 %), no link.

Loud and quiet bars are spread over the kinds of place in proportion to the route (tight places hold 20 % of all bars, 18 % of loud bars, 21 % of quiet). The first bar after a 4 dB step up falls in a tight place a little more often (27 % against 20 %). The designers' published account says quieter zones became alleyways with long-range engagements; over the 43 the data does not show it.

**Set pieces are not kept for the rests.** 25 of 43 levels have props that move on an event (4 of the 12 reference levels). Moving set pieces fire with no enemy due within a second 23 % of the time, the same as any moment. The commonest by far are structures that rise or fall with an enemy on them or as an obstacle (rising pillars, single platforms, falling pillars: 331 firings), then explosions and fireworks (290), doors (115), and vehicles and creatures (106). A median of 8 moving firings in a level that has them (1 to 39); The Way Home and Another Day are built round them, with 93 and 82 moving firings. The set pieces that do sit in a rest, such as Shred's wreck and Work's emptied arena, are particular choices of those levels, not a rule of the game.

**Colour follows the music a little.** Colour changes come 6.7 times a minute in the median level (3.5 to 13.1; the reference levels 4.8), a median 4 s apart; 3.8 a minute in quiet bars, 8.6 in mid, 6.4 in loud.

What the levels studied closest did, by choice: their big scale changes sat on the two or three largest moments of the song; the emptiest place held the quietest passage or the biggest formation; a set piece filled an empty bar between restatements. Work stages its big moment by emptying its arena to floor and black, then sending three shield guards in a row with three heavies behind them straight at the player. Religion's clearest quiet passage is one mirrored pair on a low dais against a black hall, restated, then the same pair as two-hit enemies, then three across. A drop can be staged by colour alone, with one simple formation on the centre line.

**What it means for a designer here.** Tie colour to the music: a hue change with each new place and at the start of each loud section, at least three a minute. Put the two or three scale changes and any set piece on the song's biggest moments because you choose to, and say in the design that it is a choice: the data does not require it. Make the commonest built-in set piece, a structure that rises or falls with an enemy on it, part of an anchor, not decoration.

## 7. What the reference levels do more of

**What the built-in levels do.** Against all 43, the twelve reference levels have:

- **more enemies near**: a third of their shot targets are due inside 6 m (median 33 %, against 9 % for all 43); 16 % of their enemies are in near figures, against 3 %;
- **more runners**: 71 % of their enemies are movers, against 55 %. (The share of movers that cross the lane, 25 degrees or more off its axis, is the same in both: about 60 %.)
- **more hidden entrances**: 41 % hidden at appearance, against 29 %; 27 % spawn inside geometry, against 17 %;
- **fewer enemies stacked on one sight line**: 1.2 pairs a minute under 6 degrees apart with both on screen, against 2.0;
- **fewer enemies a minute** (60 against 71), **fewer raised** (19 % against 29 %), **fewer on slabs** (3 % against 6 %), and **fewer colour changes** (4.8 a minute against 6.7);
- **not more enclosure**: tight route 20 % against 13 %, inside the spread.

Six of 31 tested measures separate them at p < 0.05, uncorrected; one or two would by luck. Nothing separates them at the level of a passage: share in reach, tiers, restatement, the number of distinct figures and the rest of the figure mix do not.

**Identity is the large term.** What differs most is level against level, not reference against the rest. The share of enemies in reach runs 0 to 39 % across levels: Majesty (39 %) and Shred (26 %) punch the most, with Nobody Wants You and Work about a fifth, while Revelations and Replicants put nobody in reach. Movers run 12 to 96 % (The Grave and Replicants nearly all runners, Another Day few); raised 9 to 46 %; hidden at appearance 0 to 77 %. The leading figure differs from level to level: Majesty is a third guard runs, Religion lines and rows, Requiem rows, Revelations lines and near singles out of hiding. These were not predictable from the song or the place in the blind test ([what_data_cannot_decide.md](what_data_cannot_decide.md)). A level declares them.

**What it means for a designer here.** The reference levels give a leaning, not a recipe: closer, more runners, more hiding, fewer and plainer, fewer colour shifts. Use their medians as the starting point for any identity number the person does not choose. Then choose the identity: one to three axes the level pushes, written at the top of the design ([patterns.md, "Choosing an identity"](../patterns.md#choosing-an-identity-for-a-level)).

## 8. The arc

**What the built-in levels do.** The peak of a level may come anywhere from about a third of the way in: only 33 % of levels (the reference levels 42 %) peak at 70 to 90 % through; the median peak is at 65 % and the 10th percentile at 34 %. A late peak is one style, not the rule. Openings are gentle: in the first eight bars, 90 % of levels put at most four enemies on one beat, and only 11 % of those enemies fire on their beat.

An arc can be a single idea: every verb stated alone and gently in the opening, the stage widening in the middle with the drops and a breath between them, and the opening's simplest figure grown into a gauntlet near the end, then a few seconds of scenery and silence.

**What it means for a designer here.** Place the peak where the song's biggest moment is, not at a fixed fraction. Teach each figure gently before it carries a passage, and let the ending spend what the opening taught. The fade is part of the arc ([finding 11](#11-threat-timing-and-the-end)).

## 9. Readability

**What the built-in levels do.**

- **Size on screen.** An enemy 11 m ahead is about 13 % of the frame's height, in the headset recordings and in the desk camera alike (the camera shows 94 × 62 degrees, the recording 91 × 60). In the headset that figure subtends about 9 degrees, a fist at arm's length. Far singles at 15 to 20 m are about 5 to 6 % of the frame and are still shot without trouble; ledge and doorway enemies at 3 to 7 m are a quarter to a third of it; runners and guards at arm's length fill it. Enemies at 10 to 13 m are the built-in standard, not specks: they look like specks only in small contact sheets.
- **Two things the desk frame does not draw** make a 13 % figure easy to see in the headset: the spawn flare (for about half a second a column of bright blocks rises above a pop-in to about twice its height) and colour.
- **One hue per place, enemies never in it.** Each place is drawn in one hue with three or four values: dark wall, mid pillar, pale floor, a white lit opening. The enemy's hue is within 20 degrees of the place's main hue in 6 % of colour looks (reference levels 5 %). The one stretch the owner found hard to read was small pale figures in front of pale walls of a near hue. Incoming shots are the most saturated thing on screen.
- **Obstacles are made of the place.** Obstacles are built from the place's own structural material. They are in the place's hue, a step darker than the walls, never a separate object with its own colour. In open yards an obstacle is in view 12 m and more ahead; in a corridor about 1.5 to 2 s ahead.
- **A full frame of wall is not a fault.** In the levels measured through the desk camera, the obstacle is the largest thing on screen in 30 to 71 % of the frames that hold an enemy, at the same frame cover and rate as this project's builds. What keeps a full frame of wall reading as a place: there is always a brighter opening ahead to move toward; structure flashes white on the beat, so the walls are the light show; obstacles are made of the walls' stuff; and it does not last: the longest wall-only stretch the owner saw was about 5 s, and each corridor ended in a burst into a bigger space.
- **Angles.** When a shot target first appears it is within 45 degrees of straight ahead (beyond 45: median 1.5 % of shot targets, 90th percentile 8 %, more in built interiors). At its beat it may have drifted further as the player closes: beyond 45 degrees for a median 2 % (90th percentile about 11 %), beyond 60 degrees for a median 0.5 % and essentially never more than 5 % (Dark Skies, a tight interior, is the one level past it). More than 20 degrees above the horizon at the beat: 3.5 to 16 % in the levels read through the camera.
- **Two due together are separable.** See [finding 11](#11-threat-timing-and-the-end) for stacking on a sight line.

**What it means for a designer here.** Judge size as a share of frame height, never in pixels, and review desk frames at 800 px wide or more with enemies drawn in saturated colour: a 320 px contact sheet makes every built-in enemy a speck too. Give each place one hue and keep the enemy colour more than 20 degrees away from it; on a dark palette read [worlds.md, "Colours that read in the headset"](../worlds.md#colours-that-read-in-the-headset), because enemies of this repository show only as a tint under the game's shimmer. Build obstacle shells from the place's own material a step darker than its walls. A corridor that fills the frame is fine for about five seconds when a lit opening is in view ahead. Keep a shot target inside 45 degrees when it appears.

## 10. Open stages

**What the built-in levels do.** By the geometry, eleven of the 43 are open-stage levels (tight and hall under 20 % of the route, open and side 60 % or more): Another Day, Embers, Ever Burning Flame, Good News, Letting Go, Nobody Wants You, Not Dead Yet, Soulbound, Sword Of Truth, The Heat Seeker and The Way Home. Two of them, Nobody Wants You and Not Dead Yet, are reference levels. They differ among themselves as much as any: Embers is lines over open floor and slabs, The Heat Seeker rows, Another Day volleys on slabs and rising pillars, Not Dead Yet rows and lines of riders that barely cross the lane. Looked at closely, "open" does not mean an empty plain. It is **a raised path with something always on it and a busy world beyond it**: walkways and causeways, bridges and decks over a city or a desert, rooftops of block pillars, grounds lined with crowds. The grid calls it open because nothing rises beside the lane at body height: path edges, ground stripes, crowds, floating slabs and a far skyline are not walls. The grid's "out of nothing" therefore misreads open stages (it reads 55 to 77 % on Another Day, The Way Home, My Mind and The Other Son Of Odin, none of them checked against footage), and on the open stages looked at closely no enemy stood beside the path on bare ground with nothing under, round or behind it.

The anchors of an open stage:

1. **The centre line through a gate.** The commonest: an enemy stands or walks on the path's centre line beyond the next gate obstacle, framed by the gate and by the vanishing point of every line in the picture. On an open stage it can hold close to half of all enemies.
2. **A marked spot on the ground**: converging stripes, rings and crosswalks on the plains, with far pairs standing on them.
3. **A floating slab or a block top** for everything off the path: one enemy on each block of a set, slabs hanging at 4 m to the sides of a ramp or causeway, block stacks below a causeway's edge. A slab or block is an anchor only when it is drawn as part of a set (three or more alike in view).
4. **Terraces below a raised path**, alternating left and right.
5. **Behind the slab just dodged** (the near threat, below).
6. **Among a crowd**, standing in front of it in a different colour.

**Readability with nothing near.** The path's edge lines do the work walls do in a corridor; the gate is drawn first and the enemy appears inside it; enemies are dark figures with one bright accent on pale saturated ground, with the sky a third colour; far singles and pairs come one or two at a time, never in a mix; groups are pairs symmetric about the centre line or files through the gates, never scattered.

**The near threat on an open stage** is not a side-standing shooter: it is **dodge a slab, and the enemy is standing right behind it on the centre line at arm's length; punch**. In-reach enemies are due within a second after an obstacle in 19 % of cases over all 43 (25 % in the reference levels). Where an open stage makes this its figure, it is taught early with a single enemy, kept alive through the middle and spent late. Those near enemies do not shoot from there: none fires before its beat from inside 2.5 m. Such a stage carries many obstacles, all in the place's own colour, and changes hue and place often, resting briefly at the place changes.

**What it means for a designer here.** An open stage commits to a drawn path with visible edges for its whole route, ground marks or converging lines on every plain, a populated middle distance (a crowd, towers, a skyline) for most of the route, and at least eight distinct places. Its anchors are the centre line beyond each gate, ground marks, slabs and block tops in sets, terraces below the path and the spot behind each slab; off-path enemies never stand on the ground plane beside the path. Runners come straight down the path; crossing runners come along slabs and terraces. Gate the symmetry of groups about the path, not their width. Choose one near figure, teach it in the first twenty seconds and spend it late, or have no near band at all. Do not use the "out of nothing" measure to judge an open stage.

## 11. Threat, timing and the end

**What the built-in levels do.** Some things the built-in levels do essentially always; a breach of these is felt as unfair or wrong in play, and they are the hard limits of this project's gates.

- **Almost every enemy threatens.** 89 % of enemies have a firing sequence (reference levels 94 %).
- **On the beat.** Obstacles land on whole beats: 96.5 % of obstacle rows in the median level (reference levels 97 %). Punch targets are due on whole beats in the median level without exception. Every enemy is due on the eighth-note grid (the lowest level 92.5 %). Dodges are barely more on a drum than on any beat (lift 1.14): the whole beat is the habit, the drum a weak preference.
- **The empty fade.** After the last event a level runs 2 to 7 bars empty (median 4), and the last cue comes 3.9 to 12.3 s before the end of the audio.
- **No long silence.** The longest stretch with neither an enemy nor an obstacle is under about 17 s in every level, and gaps over 8 s number at most four a level. Air in gaps over 2 s with no enemy in view: a median 13 s a minute (5 to 24), a range a level chooses: the dense interiors of Black Magic, Replicants and The Grave, and Not Dead Yet, rest far less than the rest.
- **Never three or more dodges and four or more enemies in one bar** (median 0 such bars; at most 6 in a level).

**Fire from close.** Measured over the twelve reference levels with the game's own stored fire times:

- A **standing** enemy firing before its beat from inside 2.5 m of the player's head: 2 shots in 1,748. A running enemy firing from inside 2.5 m: none outside Majesty (six shots). A runner's first shot before its beat from 2.5 to 5 m: essentially none.
- A **pop-in** that fires 0.25 s after appearing is normal from 6 m out and almost never nearer (none inside 4 m). One that fires 0.5 s after appearing is never inside 7.5 m. A pop-in that fires from inside 5 m gives the player a second or more first, and is rare: 18 in twelve levels, 12 of them in Religion's close crossfire, and nine of the twelve have none. Firing pop-ins that appear inside 5 m: none in ten of the twelve (RU Afraid has three, Not Dead Yet two).
- A **runner** firing under 0.5 s after it spawns does so only with the two early-fire sequences, EarlyFire and ShootEarly (in Work and Not Dead Yet), and never nearer than 9 m.
- Standing armed 4 to 5 m away beside the lane after the beat (the game's Near row) is routine; a standing enemy firing before its beat from 2.5 to 5 m is allowed up to about five a minute.
- A mover that **stops 1.2 to 4 m away, off the centre line, and then fires** happens 0 to 6 times in 41 of the 43 levels, never as a figure; Requiem (7) and Replicants (10) are the two above. Standing armed in the spot just beside and ahead of the player (|x| 0.8 to 2 m, 1.5 to 2.5 m ahead) without having fired on the way in: essentially never (Religion stands enemies there, but every one has already fired on the way in).
- Being **hidden at the first shot** (behind a pillar or duck bar as it fires) is normal, at 1 to 10 times a minute.

**Stacking on a sight line.** Two enemies under 6 degrees apart while both are on screen: a median 2.0 a minute (90th percentile 9.4); the reference levels a median 1.2 and a 90th percentile of 4.3, with Not Dead Yet, built on riders in column, far above. Of those, files (one behind the other, a metre or more apart in depth): a median 4 a level (90th percentile 15; no reference level over 7). One above the other on the same bearing is normal when they are 14 degrees or more apart in pitch (a floor enemy and a 4 m enemy at 12 m are 17 degrees apart); under 8 degrees: a median 1 a level, and at most 2 in the reference levels. Two that share a spot one after the other (the second appears after the first is due) are a restatement, not a stack.

**The near band and the runners.** Shot targets due inside 6 m stand beside the lane at |x| 2 to 4 m, 3.5 m or more ahead, in built levels (the game's Near row: most of the near band of Revelations, Replicants, The Grave and Black Magic stands there); in open levels the near band is the punch target behind the slab ([finding 10](#10-open-stages)). Crossing runners end at a median |x| of 3 m (0.5 to 1 m in the punch-led levels, Majesty and Shred). Movers ending in the lane within 2 m: median 6 % (90th percentile 43 %; Shred 54 % and Majesty 80 %, levels whose identity is the punch).

**Where this project's rules differ.** The project's owner has set rules from play that go past built-in practice; they are this project's rules for a good level, and [verdicts.md](verdicts.md) gives each in full. Where they touch these findings:

- *Close runners come at the player on a 30 to 45 degree diagonal, keep coming, fire on the run after a harmless first statement, and end in the path (x 0 or ±0.5 m, 1 m ahead).* Built-in: 7 % of runners approach in that band, 8 % of punch targets end 1 to 1.5 m ahead, and movers essentially never fire before their beat from inside 5 m. The rule comes from play; the fire limits above still bind every enemy that is not such a runner, and nothing stands still beside the player and fires.
- *A punch the design depends on is a shield guard.* Built-in: 28 of 43 levels have no guards.
- *A brute to be shot stands alone; a shot line is two-hit at most.* Built-in: half of four-hit enemies have company (28 % stand alone, against 20 % for any enemy).
- *No two-hit or four-hit within 0.6 s of a dodge.* Built-in: 11 % (reference levels 20 %).
- *Single pistol: one gun hand for every shot and punch.* Built-in charts are written for two guns.
- *Every confirmed statement of the motif the ear follows is answered.* Built-in: the reference levels answer melodic figures at chance.

**What it means for a designer here.** Treat the fire limits as hard: nothing standing still fires from inside 2.5 m before its beat; no pop-in fires within 0.3 s inside 4 m; nothing stops beside the player and fires as a figure. Put obstacles and punch targets on whole beats. End with two to seven empty bars, and never leave the player more than about 17 s with nothing. Keep two enemies due together side by side or 14 degrees apart in height. Follow the project's rules where they differ from built-in practice, knowing which ones come from play and which from measurement. [rules.md](rules.md) lists every rule this project enforces with its audit against the 43.

---

## Places: the five kinds in detail

Pooled tables over the 43 built-in Hard levels. "Reference" is the twelve reference levels, pooled or as a median of their values. No table holds a value for a single level.

### T1. The game's own section types

Seconds are inside the song. Enclosure is measured on the exact geometry per 4 m of route (first solid at 0.75 to 2.5 m height on each side). Enemies are counted by where they stand when due. "Runs / pops / stands" is the share of enemies that are movers, pop-ins and standers.

| type | sections | levels | share of all route % | length s p10 / med / p90 | lane-width setting m (med) | measured nearer wall m (med) | tight / hall / street / side / open % of its route | roofed % | enemies / min | runs / pops / stands % | hidden % | out of nothing % | commonest stands % | commonest figures % |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Ground | 159 | 31 | 32 | 3 / 14 / 48 | 1.0 | 10.0 | 8 / 9 / 8 / 34 / 42 | 25 | 62 | 36 / 32 / 18 | 13 | 40 | open floor 38, slab 10, in reach 9, centre 8 | single 27, row 11, line 11, near single 8 |
| Rooftop | 136 | 24 | 20 | 4 / 11 / 26 | 2.0 | 5.0 | 12 / 9 / 36 / 27 / 16 | 24 | 66 | 63 / 27 / 7 | 39 | 19 | open floor 21, beside wall 17, ledge 12, at cover 9 | single 24, near single 14, mirrored pair 12, row 10 |
| Filled | 116 | 29 | 11 | 1 / 5 / 20 | - | 1.0 | 66 / 23 / 2 / 7 / 3 | 94 | 60 | 45 / 33 / 20 | 44 | 6 | door 33, ledge 24, in reach 12, beside wall 11 | single 20, near single 18, heavy 10, cluster 10 |
| SplitRooftop | 60 | 11 | 9 | 3 / 9 / 30 | 3.2 | 4.8 | 12 / 12 / 32 / 30 / 14 | 22 | 58 | 60 / 32 / 5 | 35 | 24 | open floor 19, beside wall 15, ledge 12, door 10 | single 23, line 15, near single 13, heavy 11 |
| Empty | 33 | 14 | 8 | 6 / 18 / 38 | 1.0 | 16.0 | 5 / 6 / 2 / 23 / 65 | 24 | 67 | 36 / 41 / 11 | 15 | 39 | open floor 29, ledge 13, slab 11, centre 9 | single 29, line 12, cluster 10, guard 10 |
| Alley | 39 | 13 | 8 | 5 / 11 / 41 | 8.0 | 4.8 | 14 / 11 / 47 / 23 / 5 | 22 | 71 | 54 / 29 / 9 | 35 | 21 | open floor 22, beside wall 16, ledge 15, door 9 | single 22, row 12, heavy 8, close runner 8 |
| Room | 27 | 14 | 6 | 9 / 21 / 41 | - | 3.5 | 25 / 51 / 3 / 15 / 6 | 93 | 67 | 42 / 24 / 24 | 52 | 16 | beside wall 26, door 16, at cover 15, open floor 13 | single 25, near single 19, heavy 13, side pair 8 |
| Hallway | 36 | 10 | 4 | 4 / 10 / 16 | - | 3.9 | 16 / 58 / 1 / 11 / 15 | 99 | 59 | 75 / 20 / 6 | 50 | 10 | ledge 22, beside wall 22, at cover 17, door 14 | near single 22, single 18, line 10, heavy 10 |
| Office | 20 | 8 | 2 | 4 / 8 / 16 | - | 2.0 | 62 / 33 / 0 / 3 / 1 | 83 | 61 | 56 / 37 / 7 | 49 | 3 | door 25, beside wall 24, ledge 19, at cover 14 | single 22, near single 20, heavy 13, close runner 10 |

### T2. The measured kinds of place

**tight** = walls within 4 m on both sides and one within 2 m; **hall** = both within 8 m and roofed; **open** = nothing within 12 m; **street** = both within 8 m, no roof; **side** = the rest (one side only, or mid width).

| kind | share of route %, 43: p10 / med / p90 | reference: p10 / med / p90 | merged stretch length s, p10 / med / p90 | longest per level s, p10 / med / p90 | enemies / min (median of levels) | runners % | hidden % | out of nothing % | raised % |
|---|---|---|---|---|---|---|---|---|---|
| tight | 1 / 13 / 53 | 5 / 20 / 43 | 4 / 12 / 46 | 0 / 15 / 57 | 51 | 66 | 53 | 4 | 20 |
| hall | 1 / 13 / 33 | 4 / 14 / 34 | 5 / 13 / 29 | 0 / 13 / 39 | 67 | 50 | 36 | 15 | 33 |
| street | 1 / 14 / 32 | 3 / 20 / 29 | 4 / 11 / 35 | 0 / 17 / 45 | 58 | 55 | 29 | 18 | 28 |
| side | 6 / 23 / 47 | 10 / 20 / 30 | 4 / 9 / 25 | 5 / 16 / 41 | 65 | 57 | 20 | 25 | 28 |
| open | 3 / 21 / 55 | 3 / 18 / 37 | 4 / 11 / 43 | 0 / 19 / 67 | 63 | 44 | 8 | 45 | 22 |

The levels sort into three kinds by their route: **built** (tight and hall at least 35 %: 18 levels, among them Requiem, Dark Skies, Arbiter and Full Throttle), **open** (tight and hall under 20 %, open and side at least 60 %: 11 levels, named in [finding 10](#10-open-stages)) and **mixed** (the rest: 14 levels, among them Religion, Work, Uprising and Halloween Party). Eight of the reference levels are built, two mixed and two open.

### T3. How places are sequenced

- Places (merged stretches) per level: 7 / 14 / 19 (p10 / median / p90); changes of place a minute 1.8 / 3.7 / 4.8; reference levels 9 / 14 / 19 places.
- The game's generated sections per level: 6 / 12 / 27; reference levels 11 / 14 / 29.
- Changes of scale (a jump of two kinds or more: tight or hall to side or open, tight to street) per level: 2 / 5 / 10; reference levels 5 / 6 / 10.
- Levels open on: street 10, tight 10, hall 8, side 8, open 7. They end on: open 13, side 12, tight 7, street 6, hall 5.

Changes between places, counted over the 43 (row = from, column = to):

| from \ to | tight | hall | street | side | open |
|---|---|---|---|---|---|
| tight | - | 26 | 18 | 28 | 16 |
| hall | 24 | - | 18 | 29 | 18 |
| street | 22 | 16 | - | 39 | 17 |
| side | 25 | 26 | 38 | - | 66 |
| open | 14 | 18 | 16 | 63 | - |

The commonest changes of the game's section type: Filled to Rooftop 25, Rooftop to Filled 24, Rooftop to Ground 21, Hallway to Filled 18, Ground to Rooftop 17, Filled to Hallway 16, Ground to Filled 14.

### T4. How the sequence follows the music

Over the 36 levels with a music table. *Music boundary* = a section boundary found in the separated stems; *loudness step* = a bar 4 dB or more louder or quieter than the bar before; *impact* = an impact event in the music table. *Chance* = the share of the timeline within the tolerance of such a moment.

| what | near | levels | within 2 s % | chance % | within 0.75 s % | chance % |
|---|---|---|---|---|---|---|
| generated section starts (n 518) | music boundary | 36 | 64 | 50 | 33 | 19 |
| generated section starts | loudness step up | 36 | 12 | 8 | 8 | 3 |
| generated section starts | loudness step down | 36 | 12 | 9 | 5 | 4 |
| generated section starts | impact | 36 | 20 | 14 | 12 | 6 |
| generated section starts | any of these | 36 | 72 | 59 | 43 | 27 |
| measured place changes (n 453) | music boundary | 36 | 54 | 51 | 23 | 20 |
| measured place changes | loudness step up | 36 | 8 | 7 | 5 | 3 |
| measured place changes | loudness step down | 36 | 9 | 8 | 4 | 4 |
| measured place changes | impact | 36 | 15 | 12 | 8 | 5 |
| measured place changes | any of these | 36 | 62 | 59 | 30 | 27 |
| changes of scale (n 217) | music boundary | 34 | 57 | 49 | 24 | 19 |
| changes of scale | loudness step up | 34 | 8 | 7 | 6 | 3 |
| changes of scale | loudness step down | 34 | 12 | 8 | 5 | 4 |
| changes of scale | impact | 34 | 17 | 12 | 10 | 6 |
| changes of scale | any of these | 34 | 65 | 58 | 32 | 26 |
| hue changes (n 1,017) | music boundary | 36 | 61 | 51 | 34 | 20 |
| hue changes | loudness step up | 36 | 10 | 7 | 7 | 3 |
| hue changes | loudness step down | 36 | 8 | 8 | 4 | 4 |
| hue changes | impact | 36 | 14 | 10 | 8 | 5 |
| hue changes | any of these | 36 | 67 | 59 | 41 | 26 |
| hue changes of 60 degrees or more (n 360) | music boundary | 33 | 66 | 52 | 39 | 20 |
| hue changes of 60 degrees or more | loudness step up | 33 | 12 | 7 | 7 | 3 |
| hue changes of 60 degrees or more | loudness step down | 33 | 8 | 8 | 4 | 4 |
| hue changes of 60 degrees or more | impact | 33 | 17 | 10 | 9 | 4 |
| hue changes of 60 degrees or more | any of these | 33 | 72 | 60 | 45 | 26 |
| set-piece firings (n 616) | music boundary | 24 | 62 | 52 | 24 | 20 |
| set-piece firings | loudness step up | 24 | 9 | 6 | 5 | 2 |
| set-piece firings | loudness step down | 24 | 9 | 7 | 3 | 3 |
| set-piece firings | impact | 24 | 12 | 10 | 6 | 4 |
| set-piece firings | any of these | 24 | 69 | 61 | 30 | 26 |
| set-piece firings that move something (n 318) | music boundary | 22 | 59 | 50 | 21 | 19 |
| set-piece firings that move something | loudness step up | 22 | 8 | 7 | 3 | 3 |
| set-piece firings that move something | loudness step down | 22 | 8 | 7 | 3 | 3 |
| set-piece firings that move something | impact | 22 | 11 | 12 | 6 | 5 |
| set-piece firings that move something | any of these | 22 | 65 | 59 | 27 | 25 |

- Hue changes a minute, median of levels: 3.8 in quiet bars (21 levels), 8.6 in mid bars (33), 6.4 in loud bars (36).
- Moving set-piece firings with no enemy due within 1 s: median 23 % over 22 levels; any moment: 23 %.

Enemies a minute by the loudness of the bar (median of levels; the number of levels in brackets) and by kind of place:

| loudness | all places | tight | hall | street | side | open | bars with no enemy % |
|---|---|---|---|---|---|---|---|
| quiet | 22 (28) | 16 (8) | 41 (3) | 35 (5) | 33 (5) | 21 (4) | 67 |
| mid | 51 (35) | 48 (14) | 45 (4) | 54 (10) | 56 (14) | 69 (15) | 33 |
| loud | 74 (36) | 72 (21) | 73 (25) | 71 (22) | 73 (26) | 78 (23) | 14 |

The quiet-bar figures per kind rest on three to eight levels each; read the loud row for the comparison between kinds.

Share of loud and quiet bars spent in each kind of place, pooled, beside the kind's share of all bars:

| kind | all bars % | loud bars % | quiet bars % | first bar after a step up of 4 dB or more % |
|---|---|---|---|---|
| tight | 20 | 18 | 21 | 27 |
| hall | 17 | 19 | 18 | 21 |
| street | 17 | 16 | 17 | 16 |
| side | 24 | 25 | 22 | 21 |
| open | 23 | 23 | 22 | 15 |

### T5. Anchors: where an enemy stands when due, and where movers come from

The anchor kinds, measured on the exact grid with prop meshes:

- **door**: in a doorway or under an arch (an opening of 2.5 m or less with a lintel);
- **gap**: in a gap between panels, columns or props (2.5 m or less, no lintel);
- **beside wall**: on the floor against a wall, column or prop (one side within 2 m);
- **at cover**: on the floor beside something 1 m tall or more within 2 m (a statue, crate, plinth, pillar);
- **centre**: on the centre line of the lane (|x| 0.75 m or less), nothing beside it;
- **open floor**: on open floor off the centre line, nothing 1 m tall within 2 m;
- **top**: on top of a mass (a wall top, roof edge, block top) 1.5 m or more above the lane;
- **ledge**: on a ledge, balcony or terrace against a taller structure;
- **bridge**: on a deck or gantry over the lane (|x| 2.5 m or less, raised);
- **slab**: on a thin raised slab, pad or floating platform with nothing rising beside it;
- **below**: on a terrace 1.5 m or more below the lane;
- **in reach**: on the floor within 1.5 m of the centre line and 2.5 m ahead when due (a punch target at the end of its run, or one standing behind the obstacle just passed).

Where enemies stand when due, % of enemies:

| kind | all 43 | reference |
|---|---|---|
| in reach | 7.5 | 10.5 |
| door | 9.6 | 10.7 |
| gap | 2.5 | 2.8 |
| beside wall | 13.4 | 14.3 |
| at cover | 6.7 | 9.8 |
| centre | 6.5 | 6.1 |
| open floor | 23.8 | 22.5 |
| top | 5.4 | 4.6 |
| ledge | 11.8 | 10.3 |
| bridge | 3.9 | 2.3 |
| slab | 5.9 | 2.8 |
| below | 2.9 | 3.4 |
| enemies | 9,974 | 2,745 |

Where movers (a run of 2 m or more) start, %:

| kind | all 43 | reference |
|---|---|---|
| door | 20.0 | 22.6 |
| gap | 3.2 | 2.4 |
| beside wall | 14.8 | 16.6 |
| at cover | 7.1 | 8.2 |
| centre | 7.2 | 6.1 |
| open floor | 24.6 | 24.3 |
| top | 3.0 | 2.5 |
| ledge | 12.8 | 11.7 |
| bridge | 1.5 | 1.1 |
| slab | 3.1 | 2.1 |
| below | 2.6 | 2.3 |
| movers | 5,288 | 1,922 |

Movers hidden from the player at their start: 43 % (reference 48 %). Starting more than 26 m away, in the fog: 6 % (reference 5 %).

Where enemies stand, by kind of place (all 43), %:

| kind | tight | hall | street | side | open |
|---|---|---|---|---|---|
| in reach | 8.3 | 6.4 | 5.6 | 8.3 | 8.2 |
| door | 36.0 | 7.7 | 7.4 | 3.5 | 1.4 |
| gap | 6.5 | 2.2 | 3.5 | 1.1 | 0.8 |
| beside wall | 12.5 | 24.9 | 21.0 | 11.3 | 3.0 |
| at cover | 6.1 | 8.5 | 6.3 | 8.2 | 4.5 |
| centre | 0.7 | 5.6 | 7.9 | 5.7 | 11.3 |
| open floor | 2.0 | 9.2 | 17.8 | 31.7 | 44.4 |
| top | 5.9 | 5.2 | 6.9 | 7.0 | 2.1 |
| ledge | 18.4 | 19.2 | 13.3 | 9.9 | 3.3 |
| bridge | 1.0 | 4.9 | 4.1 | 4.3 | 4.5 |
| slab | 0.2 | 1.5 | 4.2 | 6.6 | 13.4 |
| below | 2.4 | 4.6 | 1.9 | 2.6 | 3.1 |
| enemies | 1,627 | 1,638 | 1,644 | 2,732 | 2,333 |

Where movers start, by kind of place, %:

| kind | tight | hall | street | side | open |
|---|---|---|---|---|---|
| door | 47.4 | 24.4 | 21.3 | 12.0 | 2.5 |
| gap | 5.2 | 2.6 | 3.1 | 3.3 | 1.9 |
| beside wall | 12.6 | 18.6 | 19.6 | 16.9 | 6.5 |
| at cover | 6.8 | 7.0 | 7.7 | 8.1 | 5.8 |
| centre | 1.6 | 6.5 | 8.4 | 7.8 | 10.7 |
| open floor | 1.8 | 6.6 | 14.9 | 30.4 | 59.0 |
| top | 3.6 | 2.6 | 4.2 | 3.3 | 1.3 |
| ledge | 18.6 | 20.3 | 16.1 | 10.6 | 2.2 |
| bridge | 0.3 | 2.6 | 1.4 | 1.4 | 2.0 |
| slab | 0.3 | 2.4 | 1.2 | 4.1 | 6.5 |
| below | 1.8 | 6.2 | 2.1 | 2.1 | 1.7 |
| movers | 932 | 832 | 1,004 | 1,420 | 1,100 |

Where enemies stand, by the game's section type, %:

| kind | Ground | Rooftop | SplitRooftop | Filled | Alley | Hallway | Room | Office | Empty |
|---|---|---|---|---|---|---|---|---|---|
| in reach | 8.6 | 4.7 | 8.0 | 11.5 | 8.8 | 10.8 | 1.2 | 4.1 | 8.2 |
| door | 2.7 | 8.4 | 10.0 | 32.6 | 9.2 | 14.4 | 16.5 | 24.6 | 0.9 |
| gap | 2.7 | 2.6 | 5.1 | 1.9 | 2.0 | 1.1 | 1.0 | 3.6 | 1.6 |
| beside wall | 7.8 | 16.5 | 15.3 | 11.3 | 16.3 | 21.7 | 26.3 | 23.6 | 7.7 |
| at cover | 3.1 | 9.5 | 6.9 | 4.8 | 5.9 | 17.3 | 15.1 | 13.8 | 3.6 |
| centre | 8.0 | 7.1 | 4.9 | 2.8 | 6.6 | 2.7 | 5.4 | 2.6 | 9.0 |
| open floor | 38.4 | 20.5 | 18.6 | 4.8 | 21.7 | 5.1 | 12.6 | 5.6 | 28.7 |
| top | 6.0 | 6.5 | 5.9 | 3.3 | 4.0 | 1.1 | 4.0 | 0.0 | 7.5 |
| ledge | 5.8 | 11.5 | 11.7 | 24.5 | 14.9 | 21.7 | 9.3 | 19.0 | 12.8 |
| bridge | 4.6 | 4.5 | 3.5 | 0.7 | 4.6 | 0.5 | 2.8 | 1.5 | 5.7 |
| slab | 9.6 | 4.5 | 6.0 | 0.1 | 5.5 | 0.3 | 0.4 | 0.0 | 10.6 |
| below | 2.6 | 3.6 | 4.0 | 1.7 | 0.5 | 3.3 | 5.2 | 1.5 | 3.6 |
| enemies | 3,112 | 2,048 | 778 | 989 | 933 | 369 | 668 | 195 | 878 |

In-reach enemies due within 1 s after the player passes an obstacle ("behind the obstacle just dodged"): 19 % of in-reach enemies (reference 25 %).

**The props at each anchor.** The game's own prefabs most often within 2 m of an enemy standing on each kind of anchor, over all 43 (the share of such enemies with any named prop that near in brackets). They say what the designers built anchors out of:

- **door** (43 %): PF_Glowbox_2x2m, PF_pipes_long_straight, PF_cables_hangingBundle, PF_cables_floorSingle, PF_GothicArch_Ceiling, PF_Candelabra;
- **gap** (44 %): PF_Open_Grave, PF_Ground_Plane, PF_squarishRock, PF_Derezzed_Cubes, PF_artRibbon, PF_Glowstick_4m;
- **beside wall** (63 %): PF_Glowbox_2x2m, PF_TrainSimpleArch, PF_catacombs_archTop, PF_window_square_shade_up, PF_rubbish_pile, PF_Door_Ajar;
- **at cover** (51 %): PF_Glowbox_2x2m, PF_MineTracks_Straight, PF_Gantry_Frame, PF_Catwalk_Solid, PF_overhang_4m, PF_Safety_Railing, PF_History_Column;
- **ledge** (52 %): PF_GN_stairs_block, PF_Framework_Square, PF_praying_hands, PF_pipe_straight, PF_Wall_Generic, PF_Framework_Triangular;
- **top** (53 %): PF_GN_stairs_block, PF_GN_balcony_railing_long, PF_roof_rounder_dip1m, PF_Glowstick_4m, PF_WH_VerticalSupport, PF_Rock_Tower_Half;
- **bridge** (32 %): PF_Derezzed_Cubes, PF_SingleFloatingPlat_Dissolve, PF_SidePath, PF_wall_post, PF_roof_rounder_pipes4m, PF_Woodworks_4m;
- **slab** (17 %): PF_SingleFloatingPlat_Dissolve, PF_wall_post, PF_SciFi_Tunnel, PF_DabinHeart_Diamond_Float, PF_Woodworks_4m, PF_Platform;
- **below** (38 %): PF_MineTracks_Straight, PF_ModernArt_Cube, PF_Safety_Railing, PF_arena_wall_bottom, PF_Platform, PF_HullPlates_lower;
- **centre** (29 %): PF_checkerWall, PF_Catwalk_Solid_noDistortion, PF_groundLump, PF_moon_crater, PF_Tower_Walkway_Support, PF_desert_rock_formation;
- **open floor** (32 %): PF_groundLump, PF_catacombs_archTop, PF_StageLight, PF_squarishRock_scatter, PF_moon_crater, PF_Gantry_Frame, PF_Floor_Broken.

**Opening width** (structure within 2.5 m on both sides; enemies whose body is inside geometry left out). Where an enemy *appears* in an opening: median per level 1.25 / 1.75 / 2.75 m (p10 / median / p90), pooled 0.75 / 1.75 / 3.25 m. Where it *stands* in one when due: per level 1.40 / 1.75 / 2.75 m, pooled 0.75 / 1.75 / 3.50 m.

**Spawning inside geometry** (within 0.3 m of a surface at body height when it appears: inside a wall, a prop or a carved slot, then walks out): 4 / 17 / 44 % per level; reference levels 9 / 27 / 58 %.

**Repeating pitch**: the distance along the route between successive enemies on the same kind of anchor on the same side (2.5 to 30 m apart; enemies due on the same beat left out), m:

| stand kind | p25 | median | p75 | most common (to the nearest metre) |
|---|---|---|---|---|
| door | 5.5 | 11.0 | 16.5 | 6, 4, 3, 12 |
| gap | 5.9 | 10.5 | 14.9 | 6, 10, 4, 12 |
| beside wall | 7.0 | 11.5 | 17.8 | 8, 7, 6, 13 |
| at cover | 8.0 | 12.4 | 18.8 | 11, 6, 10, 13 |
| ledge | 7.9 | 13.0 | 20.6 | 12, 6, 3, 11 |
| top | 8.5 | 13.0 | 18.1 | 12, 14, 18, 8 |
| bridge | 9.9 | 14.0 | 19.1 | 14, 15, 11, 12 |
| slab | 9.0 | 12.8 | 20.0 | 12, 9, 14, 6 |
| below | 4.0 | 7.0 | 16.5 | 6, 3, 4, 23 |
| centre | 6.8 | 12.0 | 20.2 | 6, 11, 24, 18 |
| open floor | 6.0 | 9.5 | 15.5 | 6, 4, 3, 9 |

### T6. Figures: which occur in which kind of place, and on which anchors

The figure kinds, from a fixed classifier on due times and positions:

- **row**: three or more across, one height, one depth; **volley**: four or more on one beat at mixed heights;
- **mirrored pair**: a pair mirrored about the lane; **side pair**: a pair side by side on one side;
- **tower**: one above the other; **file**: one behind the other; **cluster**: two or three on one beat, mixed;
- **guard**: a shield guard alone; **guard run**: three or more guards two beats apart or less;
- **close runner**: a close runner or punch target alone; **close run**: two or more;
- **line**: three or more singles at shooting distance, two beats apart or less; **near line**: the same with singles standing 2.5 to 6 m away;
- **heavy**: a four-hit alone; **single**: a single at shooting distance; **near single**: a single standing 2.5 to 6 m away.

Share of figure instances, %:

| figure | all 43 | reference |
|---|---|---|
| single | 24.3 | 24.6 |
| near single | 11.8 | 20.4 |
| line | 9.5 | 8.7 |
| near line | 1.5 | 2.7 |
| mirrored pair | 7.6 | 7.1 |
| side pair | 5.3 | 3.7 |
| row | 9.0 | 7.3 |
| volley | 3.1 | 1.8 |
| tower | 1.7 | 1.1 |
| file | 0.3 | 0.4 |
| cluster | 6.2 | 5.1 |
| close runner | 4.4 | 5.7 |
| close run | 1.5 | 1.4 |
| guard | 4.3 | 2.0 |
| guard run | 1.0 | 0.7 |
| heavy | 8.5 | 7.4 |
| figure instances | 4,591 | 1,418 |

Share of *enemies* in each figure kind, all 43, %: line 25, row 15, single 11, volley 8, mirrored pair 7, cluster 7, near single 5, side pair 5, heavy 4, near line 3, tower 2, close runner 2, close run 2, guard 2, guard run 2, file under 1.

Figure kind by kind of place, %:

| figure | tight | hall | street | side | open |
|---|---|---|---|---|---|
| single | 23.7 | 25.0 | 26.2 | 23.6 | 23.7 |
| near single | 17.8 | 15.8 | 10.8 | 9.5 | 7.4 |
| line | 7.1 | 9.8 | 8.9 | 10.7 | 10.1 |
| near line | 2.4 | 3.4 | 1.4 | 0.7 | 0.3 |
| mirrored pair | 6.7 | 6.9 | 9.1 | 6.5 | 9.0 |
| side pair | 3.9 | 6.2 | 6.8 | 5.6 | 4.2 |
| row | 3.7 | 8.7 | 8.6 | 10.6 | 11.7 |
| volley | 2.5 | 2.8 | 3.3 | 2.9 | 4.0 |
| tower | 0.9 | 0.6 | 1.6 | 2.8 | 1.9 |
| file | 0.5 | 0.3 | 0.4 | 0.2 | 0.1 |
| cluster | 8.4 | 4.7 | 5.5 | 5.4 | 7.3 |
| close runner | 6.7 | 3.7 | 4.2 | 3.5 | 4.6 |
| close run | 1.0 | 1.1 | 0.9 | 2.3 | 1.5 |
| guard | 1.4 | 2.9 | 3.8 | 6.5 | 5.3 |
| guard run | 0.5 | 0.9 | 0.6 | 0.8 | 2.0 |
| heavy | 13.0 | 7.3 | 7.9 | 8.2 | 6.8 |
| figure instances | 794 | 793 | 794 | 1,241 | 969 |

Figure kind by the loudness of the bar, %:

| figure | quiet | mid | loud |
|---|---|---|---|
| single | 37.3 | 26.1 | 22.1 |
| near single | 16.8 | 11.9 | 13.0 |
| line | 9.0 | 8.8 | 10.6 |
| near line | 0.0 | 0.7 | 2.1 |
| mirrored pair | 8.2 | 10.0 | 6.5 |
| side pair | 4.1 | 6.2 | 6.1 |
| row | 3.7 | 7.3 | 9.7 |
| volley | 0.8 | 1.4 | 3.4 |
| tower | 2.5 | 2.2 | 1.2 |
| file | 0.4 | 0.0 | 0.3 |
| cluster | 3.3 | 4.1 | 6.6 |
| close runner | 0.8 | 3.8 | 5.4 |
| close run | 1.6 | 1.5 | 1.4 |
| guard | 4.1 | 3.8 | 3.0 |
| guard run | 0.0 | 1.6 | 0.9 |
| heavy | 7.4 | 10.6 | 7.6 |
| figure instances | 244 | 809 | 2,811 |

Figure kind by where its members stand (rows = figure; % of that figure's instances):

| figure | n | in reach | door | gap | beside wall | at cover | centre | open floor | top | ledge | bridge | slab | below |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| single | 1,117 | 0 | 9 | 3 | 17 | 6 | 6 | 22 | 7 | 13 | 6 | 6 | 5 |
| near single | 542 | 0 | 20 | 3 | 21 | 14 | 12 | 18 | 3 | 4 | 1 | 1 | 4 |
| line | 436 | 0 | 6 | 1 | 16 | 8 | 3 | 31 | 6 | 15 | 3 | 9 | 3 |
| near line | 69 | 0 | 25 | 1 | 30 | 10 | 7 | 10 | 3 | 7 | 0 | 0 | 6 |
| mirrored pair | 348 | 1 | 10 | 2 | 15 | 10 | 0 | 38 | 5 | 8 | 2 | 7 | 2 |
| side pair | 245 | 2 | 14 | 1 | 20 | 5 | 7 | 21 | 5 | 12 | 3 | 6 | 4 |
| row | 411 | 1 | 4 | 1 | 11 | 7 | 1 | 45 | 5 | 13 | 4 | 7 | 1 |
| volley | 143 | 0 | 16 | 1 | 8 | 3 | 1 | 27 | 6 | 24 | 3 | 6 | 3 |
| tower | 78 | 1 | 5 | 0 | 14 | 5 | 1 | 14 | 9 | 35 | 6 | 8 | 1 |
| file | 12 | 33 | 8 | 0 | 33 | 0 | 0 | 8 | 0 | 0 | 0 | 0 | 17 |
| cluster | 286 | 2 | 14 | 3 | 12 | 5 | 1 | 16 | 9 | 19 | 5 | 11 | 3 |
| close runner | 204 | 100 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| close run | 67 | 100 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| guard | 196 | 55 | 1 | 4 | 4 | 3 | 29 | 3 | 1 | 2 | 0 | 0 | 0 |
| guard run | 45 | 49 | 4 | 4 | 2 | 0 | 29 | 9 | 0 | 2 | 0 | 0 | 0 |
| heavy | 392 | 0 | 15 | 9 | 13 | 8 | 24 | 16 | 2 | 10 | 2 | 2 | 0 |

**Restatement on the anchor.** A figure instance counts as restated when the same figure kind on the same kind of anchor occurs again within the next four bars: 20 / 31 / 50 % of figure instances per level (p10 / median / p90); reference levels 20 / 34 / 48 %. Distinct figure kinds used per level (of 16): 9 / 11 / 13. Kinds that carry 10 % or more of a level's enemies: 2 / 3 / 5.

### T7. Set pieces and colour changes

The designers' named events, grouped by what their names say:

| kind of named event | firings | levels | commonest event names |
|---|---|---|---|
| colour change or flash | 456 | 22 | Color, COLOR, Color Change, LightningFlash, shift |
| a structure rises or falls (pillars, platforms, rocks) | 331 | 18 | RisePillarSlow, RisePillar, PillarDrop, SinglePlat, RockRise, Tumble01, FallGuy, SlowRiseGiant |
| other (tests, walls, effects) | 308 | 27 | test, Wall, VFXOn, BreaksApartToVoid, POP |
| explosion, fireworks or fire | 290 | 18 | Fireworks, Star, BarrelFire, bouquet, BarrelShot, Explosion, TriggerExplosion |
| a word from the music (beat, chorus, horns, a solo, a drop) | 133 | 19 | BPM_sync, Beat, Horns, Chorus, pianoSolo, build up drops, OPEN IT UP |
| a door or wall opens or closes | 115 | 19 | DoorOpen, DoorTop, Open_Door, CrusherClose, CrusherOpen, Doors_Open |
| a vehicle, creature or fly-by | 106 | 14 | chargingKnights, Car_01, SmallEye, Zeplin_01, Jet_01, Fly, BossShoot |
| sound only | 71 | 20 | Ding, SFX_TeleportIntro, SFX_Teleport, voice lines |
| an enemy entrance | 37 | 3 | MoveCover, EnemySpawn, EnemySpawns, brawlers |

The prefabs that move on an event, commonest first: PF_RisingPillarVerticalSlow, PF_RisingPillarVertical, the PF_BPM_Tetris blocks and PF_BPM_BentBlocks, DoorAnimator_Train, PF_bouquetThrown, PF_SingleFloatingPlat_Dissolve, RisingPillarTall, PF_SpireLarge_Rise, PF_TumbleWeed_Animated, MoveableCover and MoveableCoverLarge, DoorAnimator_VertDoor, WorldPillars, BarrelCart_Animator, PF_DoorAnimator_doorVert_doorDouble, Car Anim, PF_GN_FallingMan.

- Colour changes a minute: 3.5 / 6.7 / 13.1 per level (p10 / median / p90); reference levels 3.5 / 4.8 / 6.3. Of 60 degrees of hue or more: 0.0 / 2.1 / 5.7 a minute.
- Seconds between colour changes, pooled: 0.8 / 4.0 / 15.3.
- Levels with props that move on an event: 25 of 43 (4 of the 12 reference levels). Moving firings per level, where present: 1 / 8 / 39.
