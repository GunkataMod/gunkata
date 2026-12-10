# 4. The critiques, and what was done with each point

Ringfall was read by three critics before anything was built: a fresh reviewer agent on version 1, and two outside
reviewers (other AI models) on version 2. None of them had built it or written it. Each was asked to read it as a
one-handed player would experience it, bar by bar, and to say exactly which rows to change. The designer adopted or
rejected every point in writing. This page holds the critiques, cut down, and the adoptions.

Why critique on paper at all: on earlier levels the first reader who was not the author was the owner, in the
headset, an hour per round. Every fault below that was caught on paper is a headset round saved. The critics also
caught things the author's own checks passed: the author's script said "0 problems" on version 1, and the critic
found four things that would have been found in the headset on the first run.

---

## Part 1: the paper critique of version 1

An independent review by a fresh agent, given the design folder and the project's tools. It wrote its own small
scripts: one turning the bars file into a chart the body model takes, one running the hard rules that need no world,
one putting each declared place beside the built-in levels' places, and a patched copy of the design with its chart
changes applied and re-scored. What it could not check: whether a man in a door is seen (no world existed), paths,
anchors under feet, colour, sound. It cannot hear the song.

### The verdict

> Built faithfully, this would not embarrass us in its first half and would in four places in its second. The first
> 84 bars are the best-composed Halo yet: the opening shows the world, the 0:50 complaint is answered by scale,
> colour, ship and a row in the air on one kick, the climb on the piers makes the first drop the fullest and most
> physical passage of the level, and all 34 horn hits, THE HIT and the last kick have exactly one answer with nothing
> else due on them. From bar 85 the design leans on one figure in one geometry: seventeen statements of three men at
> floor height, 10-12 m off, 9 degrees apart, alternating sides. ... The top of the level (the last drop) scores below
> the first drop on the body model. And four things would be found in the headset on the first run: the hall's
> partitions hide the hall's own lines; the last drop's lines fire the moment they come out of the fog, twice
> straight after a horn triple; a brute stands in the lane the last triple runs down; and the "gauntlet" that ends
> the level asks the body to stand still.

Its bar-by-bar marks for version 1: works 119, unclear 18, thin 18, same-as-before 4, unfair 3, crowded 2.

### Where the music changes and nothing answers it

- **Bars 53-60**, the theme at full level, the loudest music so far: ten enemies, two punches, two bows in eight bars.
  On the body model those windows were under the reference levels' 10th percentile for loud bars.
- **Bars 92 and 94**: empty bars inside a loud drummed break. The owner's rule is that a rest starts when the music
  is calm. From 91.4 to 95.2 the player throws one punch in 5.2 s.
- **Bars 134-135**, the second and third bars of the last drop: one pair, then nothing until the triple.
- **The stab figure of the drops**: in the last drop the gun has almost nothing to do with it (35 shots a minute).

### The horn, and what else is happening on it

Every horn statement had exactly one punch target and nothing else due within 0.33 s. What the designer's check did
not look at is what else was on screen or firing on those beats:

| horn | what else is happening |
|---|---|
| 80.1 (first of the triple, left) | he leaned right round the left beam two beats before; the left guard comes in behind that beam |
| 96.1 | the line's inner man on the same side is due a beat earlier; if alive he fires just after the punch |
| 136.4.25, 144.4.25 | the next line spawns during the triple; its first man fires 0.20 s after the last punch |
| 144.1 | a two-hit champion on the same side is due a beat earlier |
| 160.1, 160.2.5, 160.4.25 | the brute of 159.1 stands on the centre line 11 m ahead; the guards spawn at his feet and run through him |

### Left-right at one height

Bars 85-152 were all floor: 68 bars, 94 seconds, 41 % of the level, every shot at one height and one depth,
alternating sides. All but one pair of the level's raised enemies were in bars 11-82. The designer's defence ("each
side is a three-step walk inward and a punch that turns him, not a swap") is true of one statement; it is not true of
seventeen.

### Figures stated once, or returned unchanged

- **Line, pillar, punch: 17 statements, a third of all shot targets, one geometry.** The built-in range for a
  figure's statements allows the count; the sameness is in the geometry.
- **"Six times, each one step harder" (117-128).** What a player can perceive is three steps, two of them one trigger
  pull each, and one that reads (the brute arriving in his face). An earlier slice's verdict was "didn't escalate
  enough". The ladder needs another axis: height.

### The effort, on the body model

| | shots a minute | aim, degrees a minute | leans a minute | squats and bows a minute | punches and strikes a minute | loud exertion | gun / torso / arm in loud bars (1 = the reference levels) |
|---|---|---|---|---|---|---|---|
| the reference levels, median | 49 | 1,676 | 8.2 | 2.8 | 10.6 | 1.23 | 1 / 1 / 1 |
| **Ringfall v1** | **40.0** | **1,049** | **12.0** | **3.0** | **19.8** | **1.05** | **0.70 / 0.63 / 2.31** |
| v1 with the required chart changes | 40.0 | 1,137 | 13.6 | 3.0 | 19.8 | 1.08 | 0.83 / 0.63 / 2.31 |
| the previous Halo build | 51.7 | 1,543 | 7.1 | 3.5 | 11.4 | 0.98 | 0.94 / 0.34 / 1.86 |

> The level is a punch-led one by its numbers: more punches a minute than Majesty, the gun at Shred's level. That is
> a legitimate identity and matches "punching is kinda more
> fun". Three things are not legitimate:
> 1. **The torso.** Loud-bar torso work is 0.63 of the reference levels'. The "57 things to lean round, squeeze
>    through or duck" on the owner's page are 39 half-lane pillars that each move the head 17 cm, 7 centred gates that
>    move it 0 cm, 5 deep bars and 6 bows. Shred leans 20 times a minute and squats 7; this does 12 and 3.
> 2. **The top is not the top.** Eight-bar windows: first drop 1.27 and 1.27; last drop 1.06 and 1.11; the loudest
>    five bars of the song rank 10th of 34 segments.
> 3. **Four loud windows under the reference levels' 10th percentile.**

### Where the one hand is rushed

| where | what | judgement |
|---|---|---|
| 37.1.5, 39.1.5 | four runts on one instant across 53 degrees | acceptable: nobody fires for 1.0 s |
| **41.1.5** | runt, champion, champion, runt on one instant: six pulls | **too much for one pistol**: about 1.07 s with reaction against the 1.0 s before all four fire |
| 82.3 | two champions 44 degrees apart on one beat, 32 degrees up | crowded |
| 136.4.69, 144.4.70 | the first man of a firing line has to be shot 0.15 s after the triple's last punch | **unfair** |
| opposite leans two beats apart | the sways and the peak runs | the same as slice H's sway, which the owner played and approved |

A shot and a punch too close: 87.4 then 88.1, 95.4 then 96.1, 143.4 then 144.1, each 0.34 s. The magazine (15 rounds)
never ran dry in the model, but bar 127 was fired with the last rounds if the player had not reloaded in the free beats
before it.

### Hard rules that need no world

| rule | result |
|---|---|
| pop-ins firing too soon at any range | 0 |
| a mover firing under 0.5 s after spawning inside 9 m | 0 |
| a standing enemy firing by its beat from inside 2.5 m | 0 |
| **a mover firing before its beat from 2.5-5 m** | **25**: every punch runner, from 3.8 m. Declared by the design, the owner's ask, played in slice H. Keep, and say so |
| a mover that stops 1.2-4 m off the centre line and fires | 0 |
| pairs due within 0.6 s on one sight line | 14, all one above the other on real structure: they read as a tower |
| a file the detector misses | 154.4, 155.2, 155.4: three on the centre line 0.69 s apart, each hidden by the one in front |
| heavy alone | **159.1 fails in substance**: nothing is due within a second, but the triple's first guard spawns 0.9 m in front of him |
| fires before seen for 0.5 s, by the fog | **fails for the nine firing line men of 137, 143, 145**: the outer man is seen for about 0.02 s before he fires |

### The design's choices, against the evidence

| choice | verdict | why |
|---|---|---|
| punching 31 % of enemies | **keep** | the owner's words; the horn is 35 of the 68. Above Shred and Work, below Majesty |
| near shot targets 10 % | **overturn: about 20 %, some after bar 85** | this is the measure that does separate the reference levels from the rest (near band about a third against under a tenth). From bar 85 the level was far lines and arm's length with nothing between: the band where an enemy is large on screen was empty |
| 58 enemies a minute | keep | the reference levels run about 60 |
| fourteen places, seven scale changes | keep | the built-in median is 14 places of about 11 s |
| one carrier figure on a three-door screen in three places | **keep the figure, change its geometry per place** | restating is what the owner rewarded; seventeen statements at one height, one depth and one spacing is the "samey" he punished |
| the first drop on a bridge with piers | keep | the level's best passage by every measure. Stage the drop as Nobody Wants You does (the palette changing every half second for two bars), not one bar of white |
| close runners fire on the run | keep for the men he punches; **overturn for the far lines** | a far line that fires out of the fog teaches shooting on sight, off the beat |
| the ending as a gauntlet of gates | **overturn the gates, keep the idea** | centred gates ask for no movement at all; Nobody Wants You's ending keeps the head rolling between slabs, at 52 obstacles a minute |
| rests | keep the hush and the seam rests; fill 92, 94 and 135 | rest when the music is calm |

### The required changes

| # | bars | what is wrong | the change |
|---|---|---|---|
| R1 | 137, 143, 145 | nine line men fire from the edge of the fog, two lines straight after a triple | they become ordinary shooters (fire half a second after their beat) |
| R2 | 159 | the last brute stands where the last triple runs | the brute moves to bar 158 beat 1, 7 m ahead; 159 becomes the empty bar before the last triple |
| R3 | 80, 144 (and 96) | the triple's first man is on the side the player just leaned away from, or beside the man just shot | the first horn man is on the open side of the last pillar and on the other side from the last shot target |
| R4 | 41 | six pulls on one instant | the two champions move to beat 3: small ones on the snare, big ones on the kick |
| R5 | 150-155 | centred gates ask nothing of the body; a file of three on the centre line | gates become single half-lane pillars, men end at x 0.5 on the open side, one gate and one man deleted; keep the last gate with the harmless man exactly |
| R6 | 87-97, 137-145 | 68 bars with every shot at floor height | the middle man of each hall line and last-drop line stands 4 m up on real structure |
| R7 | 133-135 | bars 2 and 3 of the last drop nearly empty; the climb never returns although the music does | a column on a standing pylon tower beside the lane |
| R8 | 92-95 | two empty bars in a loud break | the line and its pillar a bar earlier; a punch runner added |
| R9 | the pass, the corridor | a man 0.3 m behind the face of a wall that runs along the lane is seen at a grazing angle: the near jamb hides him | every door and niche in a side wall is cut in a face turned toward the player (the wall steps out over the 2 m before each door) |
| R10 | the hall | eleven walls across a 66 m hall, 1.9 to 12.4 m apart; on paper every line's outer and middle men are behind the wall in front at their beats | partitions become one-sided wings; two full cross-walls only |
| R11 | the pass | the rim men stand behind the wall's own lip | they stand on the lip; the wall is 8 m tall at those two bays |
| R12 | spec | the great door's timing disagreed between documents; punch runners' starts named a screen 11 m away; the beams marked see-through in one file and opaque in another | one rule for every gate (a slit of light first, fully open on the fill); a cover stump at each start; beams opaque |

Requiem, the model for the hall of R10, has one partition every 30-40 m with a 2 m door.

Suggested: fill the theme with a high pair after each lit-door punch (S1); the first crosser harmless (S2); the two
champions of 82 one after the other (S3); a near shot figure after bar 85 (S4); the drop as a colour storm (S5);
plates beside the causeway that drop on the kicks (S6); ask about squatting to punch in 0.69 s (S7); check four body
moves with no snare under them by ear (S8); on the owner's page, say what the body does in plain numbers, not "57
things to lean round" (S9).

### What must NOT be changed

- The horn answers: all 34, a shield man each, nothing else due on them; and the two taught on the chant's swells.
- Bar 37: walls end, colour, ship and a row in the air on the first kick.
- The climb and the rank on the piers (61-82): the top of the level on the body model.
- The gatekeeper: a heavy alone in a lit door (Requiem does exactly this four times in its first minute).
- Punch targets ending at x 0 or 0.5, 1 m ahead, harmless at first and firing after; the brute as the last man to punch.
- Bars 111-130 as slice H played them, and the peak run.
- The hush empty from 101, not before; the control room with nobody in it.
- The line capped at two-hit; a brute to shoot always alone.
- The last gate with a harmless man behind it, and the shield man on the last kick.

### The places, against the built-in levels

The owner's test for this level was whether the layouts feel like the game's own. The critic read all 495 editor
sections of 4 s or more in the 43 built-in levels (the distance to the first solid at body height on each side every
4 m, the roof, where enemies stand when due) and put each declared place beside the nearest. Pooled by kind:

| kind | sections | length, s: p10 / median / p90 | nearer wall, m: p10 / median / p90 | highest stand, median and p90 | enemies off the centre line, m: median, p90 |
|---|---|---|---|---|---|
| tight | 101 | 5 / 12 / 23 | 1.0 / 1.0 / 2.0 | 2 m, 8 m | 3.0, 4.0 |
| hall | 85 | 5 / 13 / 27 | 2.4 / 3.7 / 5.7 | 4 m, 7 m | 3.0, 6.0 |
| side or street | 217 | 6 / 14 / 42 | 2.5 / 5.0 / 10.0 | 4 m, 8 m | 3.0, 6.0 |
| open | 92 | 6 / 18 / 48 | 11.8 / 16 / 16 | 4 m, 8 m | 3.0, 6.0 |

Across all kinds the built-in stage is about 3 m off the centre line at the median and 6 at the 90th percentile, at
heights of 0, 4 and 8 m, 10-12 m ahead.

What it found, in words:

- **Inside practice:** the shore (an open stage with a drawn path, like The Heat Seeker's open `Ground` section about
  half a minute in; its wrecks with men in hatches are nearer than the built-in open stage's flank, which is good), the
  landing zone (a flat formation across both sides on open ground is the open stage's own figure: Another Day's open
  `SplitRooftop` past the minute and a half, The Way Home's `Empty` stretch about two minutes in), the bridge and the
  crossing (a path with tall structures 3.5-4 m off carrying raised men is common: Fist Fight's `SplitRooftop` past the
  three-minute mark, Letting Go's raised sides, R U Afraid's men high on the flanks; ours stand nearer and the look up
  is steeper, though Shred's wall-top men are looked up at as steeply), the control room (roofed open rooms with a path
  are built-in, Religion's and Revelations' `Hallway` rooms, though none is empty), the snow (an open field, not a
  canyon: the wall at 12 m is not seen; Ever Burning Flame and Lilith have fields like it), the run (The Way Home's
  ending, men running at him in the open; Nobody Wants You's ending).
- **Inside practice only at its edge:** the pass and the corridor, at 2.0 m. The built-in median tight place is 1.0 m
  either side. With the builder's fallback (walls at 2.3 m) they would be outside every built-in tight section and
  would read as two more streets. The nearest were Full Throttle's and Dark Skies' slots, and for the corridor
  Replicants' `Office` corridor early in the level, where runners arrive from the side through the walls: this figure.
  The corridor is the best-supported interior in the design: twenty such sections in thirteen levels.
- **No counterpart:** the three-door screen that carried the avenue, the colonnades and part of the last drop (a low
  screen across one side with three gaps and a wall of doors behind it, repeated on alternate sides; one built-in
  section in 495 has a low wall on one side and nothing on the other for that long); and the hall of partitions (a
  wide hall AND a cross-wall every 2-12 m AND a 3.8 m aisle door, where built-in partition halls, Requiem's above all,
  space their cross-walls far apart with door-width openings; the wide built-in halls, such as Shred's factory hall
  with rows on the open floor between arches, have no cross-walls at all). Also without counterpart, and kept as the theme's set pieces: a hull
  overhead for six bars and a walker astride the lane.

Those three must be judged empty, by eye, before any enemy goes in. This is where the **empty-places check** came
from: build the places with no enemies, measure them by the built-in levels' own lane table, check every stand exists
and is seen, render each beside the built-in places of its kind, and only then load a chart. The critic wrote its
nine checks; they are in [05_world_spec.md](05_world_spec.md) section 1.

### What the designer did with it

Every required change was taken, and the suggestions S1-S6 and S9. The carrier figure got three geometries (a file
down a colonnade, door-balcony-door down a gallery wall, a line out of a field of pylons that then climbs and comes
down). The hall of partitions and the three-door screens were removed. The tight places went to 1.2 m with a per-place
lane width for the builder (no ribs-above-head fallback). 32 shot targets were added and none of the punches removed.
The result is version 2 ([03_design_v2.md](03_design_v2.md)).

---

## Part 2: the two outside critiques of version 2

Version 2 was given to two outside reviewers (other AI models), each run from a folder that held only copies of the
owner's page, the bars file and the project's grammar of the built-in levels: no repository, no game data, no audio,
nothing personal. Both got the same prompt, in short:

> You are an experienced level designer for a VR rhythm shooter. The player runs forward on a rail at 3 m/s, shoots
> with ONE pistol hand (the same hand also punches close enemies), dodges by leaning or ducking, and everything is on
> the beat. ... Review it as the player would experience it, bar by bar. Report, most important first, at most 25
> findings, each with bar numbers and an exact proposed change to the rows: (1) where it would feel flat, repetitive,
> random or unintentional; (2) one-hand problems (too many targets at one instant, a shot and a punch too close,
> same-hand punches under about 1.2 s apart outside a drum-driven guard run, no room to reload a 15-round magazine);
> (3) unfair moments; (4) where the last third could be more exciting without breaking the rules; (5) the three best
> ideas that must be kept, and one idea you would add. Then a one-paragraph verdict.

The prompt also listed the targets the design already met and the rules it must obey (the horn beats, nothing firing
unseen, nobody stopping beside the player and firing, a heavy alone, dodge then punch).

### Their verdicts

Reviewer A:

> In its macro structure, musical phrasing, and spatial storytelling, Ringfall already reads like a built-in Hard
> chart ... Not yet as written, however: the single biggest risk is the late-added "close men beside the lane" plus
> over-packed Act 3 micro-timing (32 sideways runners firing at ±41-49° peripheral angles, firing enemies hidden
> behind opaque slabs, 0.345 s shoot-punch snaps, sub-1.2 s firing punch chains, and an 18-shot no-reload trap in
> bars 141-146), which will make the climax feel unfair and physically broken in a one-hand VR headset rather than
> exhilarating.

Reviewer B:

> This has the shape and musical identity of a built-in level: a taught file, meaningful architectural returns, a
> striking horn rule and a planned peak. The biggest risk is that the paper treats one pistol hand as if it could
> resolve simultaneous volleys and rapid alternating punches; actual hit windows, reloads, occlusion and recovery need
> a playable timing pass before target counts or the claimed peak can be trusted.

**Two independent readers who agree are a finding.** Neither saw the other's answer.

### What both found (taken as required)

| finding | reviewer A | reviewer B |
|---|---|---|
| four targets at once from the dropship and the walker (rows of four on one instant; six pulls at bar 41) | 8 | 1 |
| the peak runs: four punches for one hand in 2.4 s (0.69, 0.69, 1.03 s apart), firing runners, not a drum-driven guard run | 6 | 2 |
| a shot straight into a punch, 0.345 s apart, often across 45-60 degrees | 5 | 3 |
| reload: 18 shots with no gap over 0.69 s in bars 141-146; no reload window written anywhere | 4 | 4 |
| punch, then dodge (67.1 then 67.3; 156.1 then 156.3) | 7 | 5 |
| runners hidden behind a ring, strut or slab, some firing as they come round it | 2 | 6 |
| the line figure overused: six identical two-bar cycles in the pylon field, then three more in the last drop | 12 | 15, 16 |
| the hall's first bars: the drumless entrance becomes busy too fast | 5 | 10 |
| weight growing on two axes at once (height and tier together) | 12 | 15 |
| the towers of 141-142 an exact copy of the first drop's 81-82 | 15 | 18 |

Reviewer A also found a systemic fault that reviewer B did not: **32 close men ran in at 45-60 degrees, stopped 3-3.5 m
beside the player and fired** 0.5 s later at 41-49 degrees off his line of sight, which is exactly what the owner had
complained of ("stopped just short of being punchable and they shoot"). The design's own check had passed them because
they stood just outside its 4 m rule.

### Adopted from one reviewer

- **THE HIT (115.1) becomes a shield man** (reviewer A). Version 2 had a brute there; the owner's own rule is that a
  punch the design depends on is a shield guard. The brute moved to the exit door, alone, so each of the four great
  doors has its gatekeeper.
- **Near runners become standers** (reviewer A's finding; not its fix, see below): every close man now stands in a door
  or bay, or stands up beside cover, two beats before his beat, and waits a second before firing. That is what the
  built-in near men (`BeatSpawn_Stationary`) are.
- **Riders get grace and become a figure** (reviewer A): they fired on their beat and were stated once. Now eight, in
  four pairs, firing after their beat.
- A rest before bar 37 and the horn alone at 149 (A); the pass's cadence and a ten-beat hold on one side (A); the
  gauntlet's flat floor men (A); orphan rows at 98.4 and 128.4 and the last file's second champion (A and B); the
  first champion out of the snap (A); bars 50.4 and 82 (A, B); the exit door open before its man appears (B); the
  walker's footfall lighting the first pylon at 109.1 and 131.3 (B's "add"); a defined two-second tail after the
  ramp lifts (B).

### Rejected, with reasons

- **A mirrored lean at 89.1 and 97.1** (both). A shield man runs on through the lane for 1.9 s after he is struck, and
  89.1 and 97.1 are a quarter second after a triple's last man. The project's rule that a guard fixes where the next
  obstacle may go for two seconds forbids it. The files after a triple have no lean, on purpose.
- **Shots during the walker's sway, 111-114, and a wider lean at 113** (both). Those four bars are slice H as the owner
  played and approved it: the body alone under the beam, then THE HIT. The 9.3 s without a shot is that passage.
- **Targets on the underside of the dropship and the walker, and a three-tier rain off the walker's hull** (A). Nobody
  stands on a prop that moves: the project learned that he is left floating. The look-up is on the piers, the towers
  and the pylons instead.
- **Converging the towers into an inward V** (A). It moves six stands of a place being built; the same finding is
  answered by the order: up one tower, over the top, down the other.
- **Trimming the pylon field to four cycles with a new figure that has a duck** (A), as written: a deep duck outdoors
  hides the head of every man beyond it for two and a half bars (checked: it hid the line of 121). Taken in spirit:
  two of the six cycles became two-man answers.
- **Pushing every near man out to 7 m** (A's fix for its own finding). That deletes the near band, the one measure that
  separates the reference levels from the rest. They became standers instead.
- **Moving shots to half beats** (B). Whole beats are kept for the gun; the files move by whole beats instead.
- **The horn triples as a rules conflict** (B). Kept, as B also concludes: they are the protected exception.

### The best ideas, as the reviewers saw them

Both named the horn rule, taught on the chant's swells and paid off on the dropship's ramp. Reviewer B named the climb
from niche to span in the pass, and the horn on the lit piers of the first drop. Reviewer A named the architectural
file (the wide lean aims the gun into a three-target sweep, the punch from the other side pivots the player to the
next) and the bookends: the silent bow through the hologram and the level ending on its very first figure (a gate, a
harmless man) before the last shield man on the ramp.

### What the designer did with it

Version 3 ([03_design_v3.md](03_design_v3.md)) changed rows, not places. Every one-hand rule became a check the
composing script runs on every row, and the script reported 0 problems. The places were left as version 2 had them,
because the empty-places build was about to start and both reviewers called the structure sound.

## What this stage teaches

- **Give the critic the code, not your conclusion.** The paper critic was given the design and the tools, not the
  designer's summary of it, and it found that the author's "0 problems" hid a last drop weaker than the first.
- **Ask a fresh reader to play it as one hand, bar by bar.** Every serious finding in both rounds was about what one
  pistol hand can do in a given half second: totals and averages hid them.
- **Write down every rejection with its reason.** Several suggestions were good ideas that broke a rule learned in
  the headset (a lean after a guard, targets on a moving hull, a duck that hides the next line). Without the reason
  written down, the next reviser would put them back.
- **A rule check that passes is not a review.** Version 2 passed its own "nobody stops within 4 m and fires" check
  with 32 men stopping at 4.3-4.7 m. The owner's complaint was about the figure, not the number.
