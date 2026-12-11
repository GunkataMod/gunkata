# The lessons: read this before your first level

These pages hold what this project learned making Pistol Whip levels: from a study of the game's 43 built-in levels,
from the project's own mistakes, and from the project's owner playing every build in a headset. They are written for
an AI assistant that has been asked to make a level and has no game data, no study folder and no way to hear the song
or see the headset. Everything here is readable without running anything.

**The publishing line.** These pages describe the built-in levels in prose and in pooled numbers over all of them (or
over the reference levels: the built-in levels the project holds up as the best-feeling). They hold no built-in level's
chart, geometry, props, colours or timeline, no per-level tables, and nothing a reader could rebuild a level from. A
level is named only where a finding is about that level. `tests/test_publish_line.py` checks every page for the line.

## The old workflow is superseded

The workflow this project first used (draft a chart with the autochart, write the chart first and fit the world round
it, fix what a playtest found row by row, and send headset rounds as the test loop) is superseded. In the owner's
words, "it produced subpar results": nine levels that felt alike, charts inside every statistical range that were no
fun to play, enemies standing beside the lane in empty floor with scenery merely nearby, and rounds of fixes that made
each level tamer. [mistakes.md](mistakes.md) tells each of those stories and what it cost.

The order that replaces it, and why each step is where it is:

1. **Hear the song** and have the person confirm the sounds that matter by ear, because you cannot hear and analysis
   misses slow sounds like horns and swells ([music.md](music.md)). Cut it into its audible parts.
   Then **the person taps the song once**, and the taps and the analysis become a choice map and a body score that the
   person's ear checks before anything is placed ([body_score.md](body_score.md)): a person hears a level as what their
   body does to the music.
2. **Ask the person what kind of level, and what each part should do**, because the level's identity is not in the
   song or the place ([what_data_cannot_decide.md](what_data_cannot_decide.md)), and "what would you do on this part?"
   is the question a player answers best ([mapping.md](mapping.md)).
3. **Design on paper**: identity, places, one figure per part with a variety of figure types, every bar; the body
   score staged with ideas lifted one at a time from the game's own levels. Choices are
   cheapest to change here. Send the person a spoken cue track of the whole song before building.
4. **Critique on paper** by readers not anchored on yours, every one with the same rule book, because the one who designed it, or fixed it, does not see
   its faults ([mistakes.md](mistakes.md), items 9 and 11).
5. **Build the places first, empty**, because in a built place the anchor is made to the enemy; footholds fitted under a
   finished chart made enemies stand in mid-floor ([built_in_levels.md](built_in_levels.md)).
6. **Dress the places**, then **put every enemy on its anchor**.
7. **The gates**: firm rules never bend, rules measured on the built-in levels bound, descriptive numbers are reported
   ([rules.md](rules.md)).
8. **Review the whole level at the desk** (both sight checks, the body model, the dodge window, doors and lane, frame
   strips you look at yourself, a desk video with kill marks and spoken cues) before any headset ask.
9. **One headset ask, at the end**, on a level the desk has already proven.

The project's reference level made this way, from brief to review, is [examples/ringfall](../../examples/ringfall/README.md).

## Findings to carry into every level

1. **You are the designer.** The song fixes how much and where the level rests; the rules fix what is fair. Identity,
   places, figures and where each enemy stands are choices. A generator that learned everything the data offers chose
   a passage's figure 23 % of the time, below always answering "a line" (25 %), and given the real designer's choices
   it placed enemies no better than random anchors (45 % against 43 %)
   ([what_data_cannot_decide.md](what_data_cannot_decide.md)).
2. **Statistics in range are not fun.** A chart inside every built-in range "genuinely sucked" in the headset. The
   averages ask for little body work; the reference levels are about twice as physical. Ranges bound; they do not
   design ([what_data_cannot_decide.md](what_data_cannot_decide.md), [mistakes.md](mistakes.md)).
3. **Enemies come from somewhere.** In the built-in levels an enemy stands in a doorway or gap, on architecture, or in a
   plain formation on an open stage; almost never on bare floor having walked there in view (4 % in a typical level,
   2 % in the reference levels) ([built_in_levels.md](built_in_levels.md)).
4. **The place comes first**: about fourteen places a level, about eleven seconds each, with at least two changes of
   scale, one hue each ([built_in_levels.md](built_in_levels.md)).
5. **Density follows loudness first**: about 22 / 51 / 74 enemies a minute in quiet / mid / loud bars, empty bars
   67 / 33 / 14 %; held out, drum busyness adds only a little and the rest is the designer's choice. Body moves go on
   whole beats (obstacles 96.5 %), punches on the kick or snare (78 %) ([music.md](music.md),
   [what_holds.md](what_holds.md)).
6. **One figure with a ladder.** Each passage states a figure, restates it, and escalates it on one axis (tier, firing,
   an added obstacle). Busier with more figures felt random; one-off figures read as "hectic without reason"
   ([verdicts.md](verdicts.md), [grammar.md](grammar.md)).
7. **Close enemies threaten.** A punch target comes at the player, keeps coming, fires on the run and ends in his
   path; nothing stops just out of reach beside the player and fires. A punch the design depends on is a shield guard,
   or a four-hit who appears close; one punch target approaches at a time outside a declared guard figure
   ([verdicts.md](verdicts.md)).
8. **Every sound the ear follows is answered.** The data says the built-in levels answer motifs at chance; play says a
   horn with nothing on it is "super weird". Pin the sound with the person by ear; do not guess
   ([music.md](music.md), [verdicts.md](verdicts.md)).
9. **Many of the project's old rules were never measured, and some were wrong.** Of 299 rules audited against the
   built-in levels, 60 hold and 55 hold as a range, but 36 were too strict, 13 unsupported and 97 cannot be measured
   from data at all; "never punch then dodge" blocked the very figure the owner praised
   ([rules.md](rules.md)).
10. **Each level has its own identity.** Nine levels that mixed every verb in every bar felt like one level
    ([../patterns.md](../patterns.md), [verdicts.md](verdicts.md)).
11. **Map by parts.** Cut the song into its audible parts; give each part one body figure bound to named hits; make
    every return of a layer a hit. The lead melody owns the big events and the punches, the bass the weight, the snare
    the steady shots. A drop-out is a rest or a build. "When the bass drops out and the bass comes back, there's no
    real visible difference" was the fault ([mapping.md](mapping.md)).
12. **Prove every cue, and pin the lead by ear.** Each cue sits on a measured onset of a named layer (a proof table).
    The map's automatic lead column pointed at nothing audible; find the lead with the person
    ([mapping.md](mapping.md)).
13. **Variety of figure type, cover to cover.** "Mostly just guys running in from the sides to the middle" is sameness.
    Count figure types per part (none over about 40 %); enemies start behind something, end beside structure, face the
    player, stand on something visible and stay inside the view ([staging.md](staging.md)).
14. **Which built-in habits hold.** About half of built-in enemies share an instant, about a quarter are multi-hit, nine
    in ten fire, diagonal runners are rare, obstacles replace enemies; gates and many other habits belong to one family
    of levels, and the family is your choice, not the song's ([what_holds.md](what_holds.md)).
15. **Lift one idea at a time.** Whole passages from the game's own levels read as confusion; "inspired by" with
    nothing recognisable changes nothing. One idea (a dropped floor, a way of entering, a group figure) fitted into
    your design worked. Fix by moving men, never by deleting them ([staging.md](staging.md)).
16. **The desk cannot see everything.** A level that passed every gate froze on load; pale surfaces turned white; men
    landed above a ducking player; a set piece took the place's walls; twin pillars were called a lean. Each now has a
    gate, a tool or a rule ([mistakes.md](mistakes.md), items 19 to 25).
17. **Look before you send, and ship what clearly beats the release.** Watch every video and frame strip yourself; never
    let the designer grade its own design or a worker loosen the test it failed; stop polishing once a level clearly
    beats its released version and plays through in the headset ([mistakes.md](mistakes.md), items 26 to 31).

## What to read at each step

| step of the workflow | read |
|---|---|
| before anything | this page; [mistakes.md](mistakes.md) |
| hearing the song | [music.md](music.md); [mapping.md](mapping.md) (sections 1 to 6); [mistakes.md](mistakes.md) (items 12 and 16) |
| asking the person | [verdicts.md](verdicts.md) (the project's rules from play, so you know what not to ask); [mapping.md](mapping.md) (section 7) |
| designing on paper | [built_in_levels.md](built_in_levels.md), [what_holds.md](what_holds.md), [what_data_cannot_decide.md](what_data_cannot_decide.md), [grammar.md](grammar.md), [verdicts.md](verdicts.md), [staging.md](staging.md), [examples/ringfall](../../examples/ringfall/README.md) |
| critique on paper | [mistakes.md](mistakes.md) (items 9 and 11) |
| building places, dressing, enemies | [built_in_levels.md](built_in_levels.md) (sections 1-4, 9 and 10) |
| the gates | [rules.md](rules.md) |
| the desk review | [mistakes.md](mistakes.md) (items 1, 7, 8, 10, 17 and 19 to 29) |
| the headset ask | [mistakes.md](mistakes.md) (items 15, 30 and 31) |

## The game's own words

The lessons use the game's vocabulary: the names the official level editor and the level files use. Use the same words
when you plan a level, so that a finding about a `Hallway` or a `BeatSpawn_Stationary` enemy carries straight into your
design.

| term | what it is |
|---|---|
| **World section** | A stretch of the route the editor generates from a type and a seed, with a lane width, building distances and floor heights; designers then add or subtract geometry with **volumes** and dress it with **decor**. In the built-in levels about 40 % of enemies stand within 2 m of a volume: the hand edits are made at the enemies. |
| `Ground` | Open ground: the commonest section type (about a third of all route), mostly open or one-sided; enemies on the floor, on slabs and on the centre line. |
| `Rooftop`, `SplitRooftop` | Roofs at street width or wider, with drops to the lane; enemies beside walls, on ledges and on the next roof. |
| `Filled` | Short, enclosed connectors (a median 5 s), nearly always roofed and tight; the type with the most doors and ledges. |
| `Hallway`, `Room`, `Office` | Interiors: hall-width (`Hallway`, `Room`) or tight (`Office`); enemies at ledges, beside walls, at cover, in doors. |
| `Alley` | A street between buildings, about street width. |
| `Empty` | Open space with nothing generated beside the lane: the open stages. |
| **Colour section** | Main, fog, glow and enemy colour with a blend time (in this repository: a `Look` in a lighting `Family`). |
| **Enemy types** | Normal (one hit), Tough (two hits), Heavy (four hits), Shield (a guard to punch), FlyingBomb, Minigun Turret, Normal Turret, Mounted, Boss, Trap. |
| **Enemy sets** | The models a level uses: `Normal`, `Robots`, `Fantasy` and others ([../worlds.md, "Enemy sets"](../worlds.md#enemy-sets)). |
| **Sequences** | What an enemy does after it is spawned: the stock names in `SEQUENCES` (`gunkata/chartkit.py`), e.g. `BeatSpawn_Stationary` (a pop-in that appears a beat ahead), `__DefaultEnemySequence` (runs in, arrives on the beat), `__DefaultShieldRun` (the shield guard), `__RobotLand` (drops in from above), `Gallop_Forward_*` (riders and bombs). |
| **Obstacles** | Pillars (`Left`, `Right`, `Center`, `FarLeft`, `FarRight`, `EvenMoreLeft`, `EvenMoreRight`), duck bars and walls, drawn from an **obstacle set** (`Normal`, `Rocks`, `Castle` and others: [../worlds.md, "Obstacle sets"](../worlds.md#obstacle-sets)). |
| **Pop-in, runner** | An enemy on a `BeatSpawn_` sequence, which appears where it stands; any other enemy, which runs in to arrive on its beat. |
| **The reference levels** | The built-in levels this project holds up as the best-feeling, compared as a group with the rest. |

## The pages

| page | what it holds |
|---|---|
| [built_in_levels.md](built_in_levels.md) | What the built-in levels do: where enemies stand, kinds of place, pitches, density, readability, open stages, the arc. Pooled numbers. |
| [rules.md](rules.md) | Every rule the project wrote, 299 of them, audited against the built-in levels: verdict, real range, corrected wording, where enforced; the rules enforced wrongly and what each cost. |
| [what_data_cannot_decide.md](what_data_cannot_decide.md) | The two reproduction tests and what they mean: where the designer's judgement is required. |
| [mistakes.md](mistakes.md) | Forty-one mistakes a newcomer would repeat: what happened, what it cost, how it was caught, the rule now. |
| [mapping.md](mapping.md) | Mapping a song by its parts: one figure per part bound to named hits, three drivers, rests and builds, the proof table, and the order of work with the person that got two levels accepted. |
| [staging.md](staging.md) | Variety of figure type, cover to cover, groups and who fires; lifting staging from the game's own levels, and what worked. |
| [what_holds.md](what_holds.md) | What holds across all 43 built-in levels and what is one family's habit; the attempts that failed. |
| [body_score.md](body_score.md) | The tap-out, the choice map and the body score; staging a score by lifting from the game's own levels; the one-rule-book review. |
| [figures.md](figures.md) | The figures the game's own levels use, in this project's words: what each is good for, its beat template (pooled numbers), and the pattern-library query that finds real passages of it in your own game. |
| [verdicts.md](verdicts.md) | The project's rules for a good level learned from play, each beside what the built-in levels do. |
| [music.md](music.md) | What the music decides and what it does not; hearing a song you cannot hear. |
| [grammar.md](grammar.md) | The one-page grammar of a Pistol Whip level, with the audit's corrections. |
| [../../examples/ringfall](../../examples/ringfall/README.md) | The worked example: one level from brief to review. |
