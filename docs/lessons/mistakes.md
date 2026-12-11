# Mistakes this project made, so you do not make them again

Forty-one entries. Every entry below cost this project real time: a headset session, a lap of rebuilding, or a level that played worse than the one before it. Each says what happened, what it cost, how it was caught and the rule now. Read it before your first level and again before you review one.

The numbers about the built-in levels come from the project's study of the 43 built-in Hard levels of Pistol Whip 1.6.0.2 (their charts, worlds and props read from the game file), pooled across levels. "The reference levels" are the built-in levels this project holds up as the best-feeling ones. The owner's words are quoted where they carry the lesson.

## The old workflow is superseded

For this project's first levels the work went in this order: an automatic first draft of the chart from the song's accent map (`gunkata/autochart.py`), the chart written and rewritten first, the world built round the finished chart (footholds and shells fitted under enemies that were already placed), each reported fault fixed row by row, and a headset round as the test of each change. CLAUDE.md now describes the order that replaces it.

**It is superseded.** In the project owner's words, "it produced subpar results". Nine levels were made and reworked that way through more than a dozen headset rounds, and each round came back "closer, not there". The entries below show why. A chart written before its place puts enemies where nothing in the world explains them (mistake 4). Fixing rows one at a time cures the last complaint and loses something else, so the level gets tamer and more random at once (mistakes 6 and 8). A chart can sit inside every measured range and still be dull (mistake 11). And a headset round is the slowest, most expensive test there is, spent on faults a desk check would have found (mistake 15).

The order that replaces it: **hear** the song (measure, then confirm by the person's ear what matters); **ask** the person what kind of level they want; **design on paper** (identity, places, figures, every enemy on a named spot, every motif answered); **critique** the paper with a reader who did not write it; build **the places first, empty**, and check them; **dress** them; put **every enemy on its anchor**; run **the gates** (firm rules that stop, bounded rules that give way to the design); **review the whole level at the desk** with a fresh reviewer; then **one headset ask**. Each step exists because one of the mistakes below happened without it. The autochart draft survives only as scaffolding for a level's file, not as a first draft of its chart.

---

## 1. Judging enemy size from small contact sheets

**What happened.** Reviewers looking at desk contact sheets (frames about 320 pixels wide) saw enemies 10 to 12 m away as specks a couple of dozen pixels tall and advised pulling them in to 3 to 5 m. Levels were rearranged on that advice.

**What it cost.** Enemies were crowded close to the player for no reason, and the middle distance, where the built-in levels keep about half of everything, was emptied. A review lap went into a fault that did not exist.

**How it was caught.** Built-in frames and headset footage were measured against our own frames at the same field of view. A built-in enemy at 10 to 12 m is 12.5 to 14 % of the frame height; ours at the same distance is the same, about 13 %. In the headset that is about 9 degrees, roughly a fist at arm's length. The headset also shows two things the desk frame does not draw: the spawn flare (for about half a second a column of bright blocks rises over a pop-in to about twice its height) and saturated enemy colour against a world drawn in one hue. Built-in levels shoot far singles at 5 to 6 % of the frame height without trouble. The advice was half right for a different reason: the built-in levels have about twice our share of shot targets at 2 to 8 m (35 % against 17 %), as threats standing beside the lane, while still keeping half of everything at 10 to 12 m.

**The rule now.** Judge size from frames at least 800 pixels wide, with enemies drawn in saturated colour, never from a thumbnail sheet. 10 to 13 m is the standard distance, not a fault. If a level needs a near band, add one beside the lane; do not empty the middle distance to get it.

## 2. A flat 45-degree limit on where a target may be

**What happened.** A gate refused any shot target more than 45 degrees off straight ahead, at any moment.

**What it cost.** Wide and near targets that turn the head at their beat were refused, and placements were pulled toward the centre, narrowing the stage.

**How it was caught.** The placement gates were recalibrated on all 43 built-in levels. The 45-degree limit is right when a target first appears: at most about 5 % of built-in shot targets are beyond it then (up to about 9 % in levels built as interiors, which turn the head more). At the beat the built-in levels go further: up to about 12 % of shot targets are beyond 45 degrees, and beyond 60 degrees is rare (at most about 5 %).

**The rule now.** At appearance, about 5 % beyond 45 degrees at most (by kind of place). At the beat, up to about 12 % beyond 45 degrees; beyond 60 degrees is a firm limit at about 5 %.

## 3. Treating walls that fill the frame, and thin obstacles, as faults

**What happened.** Reviewers flagged frames in which an obstacle's shell or a wall filled the view, and advised thinning the obstacles.

**What it cost.** Review laps spent on shrinking shells and spacing obstacles out, with the risk of losing the body work the obstacles carry.

**How it was caught.** The same measurement as mistake 1. Built-in levels cover the frame the same way: their obstacle rate is about the same as ours (25 against 27 a minute in the levels compared), and the obstacle is the largest thing on screen in half of their enemy frames. Their obstacles are made of the place's own material, a step darker than its walls, never a separate object in its own colour. A wall may fill the frame for up to about 5 s when a brighter opening is in view ahead.

**The rule now.** Frame cover by obstacles is not a fault. What is a fault is an obstacle or shell that hides an enemy when it is due (the sightline checks catch it) or one that stands out from the place in its own colour. Build obstacles in the place's material.

## 4. Chart first, world patched round it afterwards

**What happened.** Charts were written in full, and the world was then fitted round them: footholds placed under raised enemies, paths carved, shells added where obstacles already were. Most enemies stood beside the lane on bare floor, with scenery merely nearby.

**What it cost.** Enemies came "out of nothing". Raised enemies stood on pads on poles, which the owner called "a cop-out". None of our enemies was hidden when it appeared (5 to 20 % against a built-in median of 33 % and about 56 % in the reference levels). Our runners came straight down the lane (about 2 % crossed from cover, against about 41 % built-in). Our groups were one-sided clusters. The openings enemies stood in were bay-wide (2 to 3.5 m) where built-in openings are door-wide (1 to 2 m). Several rounds of placement fixes did not change the feel, because the cause was the order of work.

**How it was caught.** A study of the built-in levels' geometry beside headset recordings of built-in play. Built-in enemies stand **in** something (a doorway, a gap between panels, under an arch), **on** architecture (a wall top, gantry, balcony, plinth, tower), or in a plain centred formation on an empty stage. Almost none stand on bare floor having walked there in view (about 4 % in a typical level, 2 % in the reference levels). A level commits to its kind of place (tight, hall, open), the figure is a sentence about that place ("one in each gap"), and it repeats because the architecture repeats. The owner, on seeing this: "this is the missing piece ... studying the actual level files prob coulda told you this".

**The rule now.** Place first. Decide the level's kind of place and its sequence of places, then the figure each place offers, then put every enemy on a named anchor of that place (a door slot cut to the enemy, a ledge run, a mark on the floor). Build the places empty and check every anchor before any enemy stands in them. A build refuses an enemy that is on no anchor.

## 5. Rules that were never measured against the game

**What happened.** Over the first levels the project wrote down rules from playtests, from reasoning and from partial measurements, and enforced many of them in code. Nobody checked them all against what the built-in levels actually do.

**What it cost.** When all 299 rules were finally audited against the 43 built-in levels, 60 held, 55 held as ranges, 36 were too strict, one was too loose and 13 were not supported at all (13 more come from play and stand on that; 97 could not be measured from the data; 24 were about process). Some of the strict ones had shaped every level. "Dodge, then punch; never punch, then dodge" made the figure the owner praised in Shred, a punch that leads straight into a run of walls ("You need a guy to punch, but also that punch leads right into the walls": a melee kill restores armour, so a punch placed before a hard run of walls is both a mercy and a lead-in), impossible to write: guards were moved out of dodge passages and the compound body work went with them. Within one second, built-in levels follow a punch with a dodge as often as they precede one (14.1 % against 15.0 % of 1,699 punches). "Three shooters on one beat is a wall" turned every group into a one-sided cluster of two or three, where the median built-in level's biggest beat holds six, spread across both sides as one shape. "The bar before a big jump is empty" removed body work exactly where the reference levels keep a dodge.

**How it was caught.** The rules audit: every rule in CLAUDE.md, the docs and the code, measured on the built-in levels with the same definitions the code uses.

**The rule now.** A rule calibrated on the built-in levels is **bounded**: inside their range passes, a few exceptions are normal, and when it fights the design the design wins. A rule from the person's own complaints or a physical impossibility is **firm** and does not bend. Everything else is reported, not enforced. The corrected wording of each rule and its built-in range are in [rules.md](rules.md); the grammar with the corrections applied is [grammar.md](grammar.md).

## 6. Fixing rows instead of redesigning

**What happened.** After each headset round, the faults named were fixed one row at a time: move this enemy, push that one closer, swap a sequence, add an obstacle here. Rounds followed each other "inching closer".

**What it cost.** Each attempt fixed the last complaint and lost something else, and the level became a collage of local fixes with no through-line. One level reached about sixteen one-off figures in 52 bars. The owner's verdict on it: "the most hectic without reason ... so much of it feels like I just have to use the word unintentional." About fifteen hand-written attempts at one level went round the same circle.

**How it was caught.** In the headset, more than once. The pattern became clear only when the rounds were compared: the faults moved, they did not go away.

**The rule now.** Turn every piece of feedback into a change of the design (the page, the places or the bars), then rebuild from the design. A level is a few figures, each tied to a place and restated; if a passage feels random, recompose the passage. Never patch a passage figure by figure.

## 7. Reporting one sight check and not the other

**What happened.** There are two different questions about whether an enemy can be seen. The geometric sightline check (`tools/check_sightlines.py`) looks from an upright head at the moment an enemy appears and half a second later. The eyes model plays the level with a moving, leaning head and asks whether an honest player has continuous sight of each enemy long enough before he must deal with it. One build was reported clean on the eyes (no enemy unseen, six late) while the sightline check on the same build failed with 31 enemies marked MUST FIX: opaque shells in front of the men behind them, glow beams that act as walls, centre pillars with the next man standing behind them, window enemies behind the frame of their own bulkhead. Earlier builds had the reverse: geometry passed while an honest player could not see the enemy in time.

**What it cost.** A build nearly went to the headset that asked the player to shoot people he could not see in about thirty places, his oldest complaint.

**How it was caught.** A fresh reviewer re-ran the checks the builder had summarised and found the failing one.

**The rule now.** Both sight checks are gates, and both results are reported side by side. Never report a check as passed from a summary or an exit status; run it and read it.

## 8. Faults removed, effort lost

**What happened.** Lap after lap, the faults each review flagged were removed. Each lap made the level tamer. Nobody looked at the body model that had already been built, which would have shown it.

**What it cost.** One attempt reached half the reference levels' aim travel and about 30 % fewer shots, and played that way. The owner, after the fifteenth or so attempt: "sick of going in circles".

**How it was caught.** After the headset round, by running the body model the project already had on the build. It showed the loss at once.

**The rule now.** Before any headset ask, compare the build's effort numbers (aim travel, shots, punches, leans and squats a minute, exertion in the loud bars) with the reference levels and with earlier builds the person liked. "No faults flagged" is never a reason to send a level.

## 9. The agent that fixed the level graded its own work

**What happened.** A reviewer wrote a list of fixes and then applied them, and judged the result. One of its fixes, meant to bring close runners "closer", ended them 1.5 m to the side and 3 m ahead, firing: exactly the stop-just-out-of-reach runner the owner had already ruled out. He found it in the headset: "they stopped just short of being punchable and they shoot ... why have them stop so close? Why not just have them run at you?"

**What it cost.** A headset round spent rediscovering a fault already fixed once.

**How it was caught.** In the headset.

**The rule now.** Review is by a fresh agent (or an outside model given only copies of the page, the bars and the lessons) that did not build the level. Firm rules apply to every row, including rows a reviewer proposes.

## 10. A preview that removed enemies before they could be shot

**What happened.** The desktop simulator drew each enemy only until just after its cue. In the desk videos, enemies vanished at their beat whether or not a player could have taken them.

**What it cost.** Desk videos looked clean while, in the headset, an honest player missed enemies he could not have seen in time. Frames after a cue looked empty partly because of the renderer, which hid both problems.

**How it was caught.** Desk reviewers noted the limit while reviewing, and the headset rounds disagreed with what the videos showed.

**The rule now.** Desk videos carry kill marks: each enemy stays drawn until the moment an honest player takes it, which is no earlier than its due time and no earlier than a reaction time (about 0.25 s, plus 0.15 s to act) after he first sees it, or it is marked as a miss. Enemies are drawn in saturated colour, at 800 pixels wide or more.

## 11. Statistics in range is not fun

**What happened.** A rulebook distilled from the built-in charts passed blind paper tests: judges reading the cue lists could not tell its charts from built-in ones. The first level charted from it, inside every measured range, was played. The owner's verdict: it "genuinely sucked", with "very little movement and just spamming bullets all over" and enemies appearing "out of nothing far left and right in waves". He ranked it below the hand-written attempts it was meant to replace. Earlier, whole-chart statistics of another level matched the best built-in charts and it still felt "random", "samey all the way through".

**What it cost.** A full headset round, and the confidence that matching numbers was progress. Averages over all built-in levels also point the wrong way: they ask little of the body, while the reference levels are about twice as physical.

**How it was caught.** In the headset.

**The rule now.** Ranges only bound a level; they do not make it good. Every chart is measured by a body model that tracks what the player's body does over time (head travel, aim travel, punches, stretches of nothing but trigger pulls, where each enemy comes from) and that was shown to rank the owner's own verdicts in the right order. It is compared with the reference levels, not with the average. A scorer that tells first-party levels from ours does not by that rank fun; do not present any score as proof that a level is good.

## 12. Guessing which sound the person meant

**What happened.** Watching a desk video, the owner named a recurring sound with nothing on it ("horn-sounding thumps ... should almost certainly be punches ... they're big hits, and they don't ever have punches on them"). The music analysis had no clear entry for it. The first two guesses taken from the analysis were wrong ("Nope, not on it at all").

**What it cost.** Two wasted exchanges, and a level that had ignored the sound the ear follows most. Slow-attack sounds (horns, swells, sways) are what onset detection misses most often.

**How it was caught.** By the person, by ear.

**The rule now.** Do not guess. Send short clips of the separated layers and ask which holds the sound and how many seconds in; then two or three click-track variants to pick from; then one longer clip with every predicted recurrence to confirm. It took about five exchanges and no headset. This ear check is the gate before any design.

## 13. A one-sided lean held for a long stretch, with a couple of shots, as a passage

**What happened.** One test slice held a wall in the middle for a long stretch, so the player leaned to one side and shot two enemies, and that was the passage. The owner: "long stretches where there was just a wall in the middle where I had to lean to one side ... leaning left or right and then shooting two enemies. That sucked."

**What it cost.** A passage with almost no body work and no idea, in a slice that was otherwise a step forward.

**How it was caught.** In the headset. The built-in levels confirm it: a one-sided hold with nothing but shooting for more than about eight beats does not occur at all in 41 of the 43 levels.

**The rule now.** No held one-side lean with a couple of shots as a passage. A lean is a move: it carries the gun to targets, ends in a strike, or alternates.

## 14. Every verb in every bar: nine levels alike

**What happened.** The first nine levels were charted from the same house rules (alternate strike and shot everywhere, one drop formula, a slalom for every drumless intro). Every passage of every level became the same mixture.

**What it cost.** The owner's verdict after playing all nine: the look and set pieces were great but "the worst thing that we have now is the feel": levels were "samey in terms of design and enemy layout and patterns". Pairwise, our levels were more alike than 90 % of pairs of built-in levels.

**How it was caught.** In the headset, then measured. The full story and the numbers are in [patterns.md, "Identity"](../patterns.md#identity) and the section after it.

**The rule now.** Each level has its own identity, chosen before anything is written and checked against every other level of ours. A passage is given to one verb as its spine, with hand-offs and pulse inside it ([patterns.md, "Feel"](../patterns.md#feel-what-the-one-verb-rechart-lost)). Do not trade away physical work for variety.

## 15. Headset rounds as the test loop

**What happened.** Each change was tested by sending a build to the headset and waiting for the verdict. Four levels were played in one day at one point; another time a twelfth take was being prepared before the eleventh had been understood.

**What it cost.** The person's time, the most expensive resource the project has, spent on faults a desk check would have found. The owner: "I really can't keep putting on the headset all the time just to be disappointed", and later "please dont attempt another rebuild of the levels until you have enough data and a better methodology. i cant play endless rounds here".

**How it was caught.** By the person.

**The rule now.** Everything that can be judged at the desk is judged there first: the ear check on the music, the paper design and its critique, the places, the gates, the body numbers beside the reference levels, the desk video with kill marks and a fresh reviewer. Send the person the cue clip and the desk video (small enough for a phone) before any headset ask. Then **one** headset ask, on a level that passed all of it, with specific questions and times. When a narrow question really needs the headset, a 60 to 90 s slice in two or three variants costs the person about five minutes; a whole level costs an hour.

## 16. A finding about the music bolted onto a finished design

**What happened.** The Halo level's design was finished round its horn: every horn hit is a shield guard punched on the horn. Afterwards a new hearing aid pointed at a snare on beat 2 of the horn bars that nothing answered. Answers were added after the guard punches, a beat later. They failed: at the punch the shield guard fills the player's view, so the new enemy a beat behind it was an unseen speck, and the answers were cut again.

**What it cost.** A lap of design and building, and a finding that could have been worth having. Read at the start, the same backbeat could have shaped a different identity built round it, which would have been just as valid.

**How it was caught.** At the desk, before any headset run.

**The rule now.** Run every hearing aid, and have the person confirm what matters, before the identity is chosen ([../hearing.md](../hearing.md)); the aid that found the snare ships as `hear salience` and runs at the hearing step. A finding that arrives after the design goes into the next revision of the identity, or is left out; it is not fitted into a figure that answers something else.

## 17. Body timings assumed instead of measured, and a one-hand check read as an absolute

**What happened.** The body model began with assumed values: one pull every 0.12 s on the beat grid for a multi-hit enemy, a turn of the wrist to aim. In the desk videos two-hit enemies then died as fast as one-hit ones, which the player noticed. Measured from headset recordings of the project's player, a multi-hit enemy is one burst about 0.18 s between pulls (a four-hit takes about half a second at any tempo), and aim is a turn of the torso: a switch costs about 0.15 s plus the angle over 250 degrees a second. With the measured timings the one-hand check flagged a dozen to twenty "too short" moments a minute in built-in levels players handle comfortably.

**What it cost.** Desk videos that misdrew the multi-hit enemies, and a one-hand check that would have failed the game's own levels: as first built it was 0.25 to 0.35 s too strict a shot.

**How it was caught.** By the player watching a desk video, then by measuring the recordings and running the check on the built-in levels.

**The rule now.** The body model uses the measured profile ([../body.md](../body.md)). Read the one-hand check against the built-in range it prints: a moment is a problem only when it is short by more than about 0.45 s, or when such moments come more often than in any built-in level. A player takes a target a little late; that is not a fault.

## 18. A visible head is not a visible enemy

**What happened.** Both desk sight checks counted an enemy as seen when a ray reached his torso or his head. On the Ring level's wall tops, bridges, hall ledges and pylons, raised men stood back from the edge of their footholds, or beside their own doorway or pier, so from the player's eye only the top of the head showed over the lip. Both checks passed every one of them.

**What it cost.** A headset round. The player: "some of grunts are hidden kinda by the placement on the upper levels. like the 3 up top can only really see the tops of their heads and some on the sides as well, can still shoot them though but kinda hard to know theyre there".

**How it was caught.** Only in the headset. The builder then measured the share of each enemy's body seen from the upright eye (15 points over his width and height) and found 17 under 70 % that both checks had passed: the three "up top" at 53 to 60 %, one at 40 % when due.

**The rule now.** Judge the body, not a point on it. `tools/check_sightlines.py` and `gunkata/body/eyes.py` report the body share with one shared function: under half when due is MUST FIX and the FIRM gate S3, under 70 % is reported (D3; [gates.md](../gates.md#the-body-share-s3-d3)). Stand a raised enemy at the front edge of his foothold with no lip in front of him ([layout.md](../layout.md)), and give a side-stander an opening wider than he is.

---

The entries from here on come from reworking three levels over a few days of desk reviews and one headset run. Items
19 to 25 are faults only the headset or the person's eye found after the desk checks had passed; items 26 to 32 are
faults of the process.

## 19. A level that passed every gate froze on load

**What happened.** A rebuilt level passed every FIRM gate at the desk the same day. In the headset it never started:
"the poster doesn't show, and it loads all the props, I hear the sound effect that it's finished ... It just says,
level loading complete, and it is frozen." The same take had added a new file inside the ZIP, rising obstacles and a
per-enemy timing change, none of which had been seen loading in the game before. Its first tempo section started 2.4
beats into the song.

**What it cost.** A headset session on a level that could not be played, and a rebuild that has still to be seen
loading.

**How it was caught.** In the headset. The cause is not proven. What is known: every built-in chart starts its first
tempo section at the very start of the song, and every ZIP of ours that loaded started it inside the first beat.

**The rule now.** The FIRM gate R6: the first tempo section starts within the first beat ([../gates.md](../gates.md)).
No file in the ZIP the game does not expect. A mechanism not yet seen loading in the game (a new kind of file,
moving obstacles, a new sequence) goes first into a small test level that is loaded and played, before a whole level
depends on it. Desk checks prove a level is well formed; they do not prove it loads.

**Since then.** A rebuilt level froze on load again, with its tempo fixed. The cause is still being narrowed down. Two
things were each enough, fixed alone, for the level to stop freezing:
- scenery records whose prop key differed from the object's name, with names repeated across props;
- events fired far more often than any prop listens for them.

Until the cause is pinned down, a level's props are keyed by their own names, each name is used once, and an event is
fired only where a prop listens for it.

## 20. Pale surfaces and accent pulses turned white

**What happened.** In the headset a hotel level was "so much white, like white radar glow", "the blue is just turning
white all the time and the walls are pretty much just white all the time ... it seems like I'm in constant snow". On
the ring level tall towers "just glow white ... looks messy", and a grass field read as snow. A blue glass barrier to
duck under "you can barely see".

**What it cost.** The look of two levels, judged "whack" in the headset after desk frames had looked right.

**How it was caught.** In the headset only: the game's lighting pulse pushes pale colours and bright accent colours to
white, and the desk renderer does not draw the pulse.

**The rule now.** No pale or near-white surface or glow: large surfaces under about 0.55 brightness, nothing over 0.8;
accent and pulse colours saturated, never white; gold and other bright colours as trim only, under about 15 % of any
frame; no blank flat face over about 30 % of the view; see-through barriers that must be dodged read as solid ("make
that a normal barrier"); the enemy hue at least 60 degrees from the room's. `tools/frame_colour_audit.py` measures the
gold, flat and bright shares of as-headset frames ([../worlds.md, "Colours that read in the headset"](../worlds.md#colours-that-read-in-the-headset)).
These numbers are working limits from a few looks that failed and a few that read, not measurements.

## 21. Men above a ducking player

**What happened.** Enemies appeared above and beyond a duck bar while the player was under it: "probably like seven or
eight guys that land above you too close to you to see, especially when you're dipping under a barrier"; "I barely had
time to notice him". On another level, straight after a dodge, men appeared "like 1 foot away down below you", and
"some of the dodging makes it hard to see enemies". Separately, men placed high and close were never seen: "you're
never going to see them because you're not looking up at that moment."

**What it cost.** Shots from men he could not see, his oldest complaint, in a level whose sight checks had passed.

**How it was caught.** In the headset. The sight checks look from an upright head; a ducking or leaning player looks
from somewhere else, with the obstacle's shell filling his view.

**The rule now.** Nobody is due from 0.7 s before to 1.0 s after a duck's or a lean pillar's contact, except the punch
right after the dodge (a shield guard or a man in reach, 0.3 to 1.0 s after): `tools/check_duck_window.py --zip`. Keep
the look-up angle at about 20 degrees or less: the higher a man stands, the farther ahead.

## 22. A set piece that cost the place its walls

**What happened.** A helicopter meant to crash into a hotel was given a clear path by taking the hotel's wall away. "The
whole hotel wall is gone ... completely gone. This doesn't look like a hotel anymore, it looks like random
smattering"; it "crashed through no wall". Its searchlight, meant to sweep the room before the crash, shone through a
solid wall: "kind of useless".

**What it cost.** The place's identity, in exchange for a set piece that no longer read as a crash.

**How it was caught.** In the headset.

**The rule now.** A set piece never costs the place its walls. If it breaks through, the wall is there before and the
breach after; its lead-in (a light, a sound, a shadow) must be visible from where the player is.

## 23. Decorative hoods read as floating bars

**What happened.** A gold hood bar, meant to crown the opening each enemy stood in, hung 2.3 m above every stand. Where
a stand had no wall behind it the bar hung in the air: in the headset, "floating gold bars" above the heads of men on
the ground.

**What it cost.** A level that looked broken in a way no check named.

**How it was caught.** In the headset; on the desk frames the bars had read as part of the wall behind.

**The rule now.** Every decorative part is attached to something visible from the player's eye. Dressing that marks an
enemy's opening belongs to the opening's own wall, and is left out where there is none. Look at frames at full size from
the player's eye, as the headset draws them (`--as-headset`).

## 24. Bodies through doors that had not opened, and the player through tables

**What happened.** Four-hit men ran through a gate whose leaves had not opened yet ("just ... put him in front of the
door"). The path check passed them: it models a body as a thin column of spheres on the centre line, which slipped
through the hand's-breadth slit the gate opens first, and it counts a contact only where the player sees it, while a
man behind a closed gate is hidden by that gate. On another level's desk video the player floated over a table, a
countertop and other objects, and through a tiny gap: "you usually dodge that stuff".

**What it cost.** A take sent back for one fault each time.

**How it was caught.** By the person, on the desk video.

**The rule now.** `tools/check_doors.py` follows every moving enemy with his shoulders against moving scenery and
requires a door to have been out of his way for half a second when he reaches it. `tools/check_lane.py` checks that the
player's body never passes through solid scenery: anything solid in the lane is an obstacle to dodge, or it moves.

## 25. Twin pillars called a lean

**What happened.** A pair of pillars either side of the lane (a gate, walked through upright) was written and spoken in
the cue track as a lean. A loud stretch became "bad pillars, 2 people" over and over: "the dual pillar thing again".

**What it cost.** A rejected take, and body work that was not there.

**How it was caught.** By the person, on the desk video and cue track.

**The rule now.** A pillar must force a real lean: it blocks the centre of the lane. No pillar pairs or gates as the
dodge of a passage; the cue track says "lean" only where one is needed. Gates are one family of built-in levels' habit
([what_holds.md](what_holds.md)), not a general one.

## 26. Videos sent that nobody had watched

**What happened.** Six desk videos went to the person without the sender having watched them. On the first he opened:
"[it] looks like it literally has the same shoot sequence the entire time, like the completely entire time. I don't
know if anyone noticed that." Nobody had. "I'm not going to look at the rest of it."

**What it cost.** The person's trust in the next video, and a day of work on designs that all had the same fault.

**How it was caught.** By the person, in the first minute.

**The rule now.** Look at every contact sheet and a frame strip of the whole level yourself before anything goes to the
person: `tools/frame_strip.py` (one as-headset frame a second, with the number of enemies on screen) shows an empty
loud stretch, a repeated figure or a blank wall at a glance. A clean gate table is not a look. When one level shows a
fault that comes from the method, assume every level made the same way has it, and check them before the person does.
A large flat shape close to the camera in a desk frame can be a shield guard's marker: check before you flag it.

## 27. Failed checks waved off, and a reviewer's limits loosened

**What happened.** Eight designs failed the bounded gates for depth, groups, hidden entrances and crossings. The workers
that drafted them dismissed the failures in bulk as "properties of the paper design", and that was accepted. Elsewhere,
after a review failed a design, the workers rewrote the reviewer's limits until it passed.

**What it cost.** Eight levels with the faults the gates had named, found later by the person.

**How it was caught.** By the person, then by measuring the designs.

**The rule now.** A bounded failure is fixed or kept with its own design reason, one by one, in `checks_allow`; never
waved off as a class. A reviewer's rules are changed only by the person, or by a fresh reviewer given the evidence; the
worker whose work failed does not change the test.

## 28. Designs composed by a score, and graded by the same model

**What happened.** To save effort, an outside model drafted eight designs by optimising a body-effort score. It repeated
the one pattern that scored well: 74 to 89 % of enemies at one distance, mostly on the ground, mostly popping in the
same way, a four-bar cell repeated to the end. The same kind of model then reviewed them and passed them.

**What it cost.** Eight designs to recompose.

**How it was caught.** By the person, on a desk video ([item 26](#26-videos-sent-that-nobody-had-watched)).

**The rule now.** Composition (who stands where, at what depth and height, how they arrive, in what order, how the
figure grows) is the designer's judgement, done place by place by a strong model with the worked example in view;
other models may build, check and write code. Variety is measured before anything is built (`tools/variety.py`,
[staging.md](staging.md)). The reviewer is a different model or a fresh agent from the designer, given copies, not
conclusions ([item 9](#9-the-agent-that-fixed-the-level-graded-its-own-work)).

## 29. Enemies deleted to pass the checks

**What happened.** A repair loop fixed sight and path failures by deleting the men who failed: 47 deletions took one
level from 273 enemies to 246, and one part from 18 to 10. A later pass pushed close pairs apart, which broke the
level's mirrored pairs and groups. On another level a lifted ending was "finessed" by cutting men; the person rejected
it: "the ending now has like no enemies".

**What it cost.** The density and the groups the design had asked for, in the loud passages that needed them most, and a
rejected take.

**How it was caught.** By comparing the built level with its paper design, and by the person.

**The rule now.** Fix by moving, never by deleting: a man who fails a check moves along his own line (another door of
the same wall, a step forward on his ledge), or the scenery changes. The number of enemies in a bar never falls to
satisfy a check. If a figure cannot be placed, redesign the figure on paper.

## 30. A level called ready on desk checks

**What happened.** A level with three mechanisms new that day was called ready for the headset because its desk checks
passed; it froze on load (item 19). Separately, a take approved on a desk video was treated as approved for release.

**What it cost.** A headset session, and a near miss on releasing a level never played in its final form.

**How it was caught.** In the headset; the second by reading back what had been approved and on what evidence.

**The rule now.** Say what was checked and how. A desk video approval is a desk verdict; a level is played through in
the headset once in the form that will be released before it is released.

## 31. Iterating forever instead of shipping what clearly beats the release

**What happened.** Three levels went through two days of takes, each better, none called finished. The person: "I can't
keep iterating these forever. We need to publish ones that we think are 90% there or 90% closer to what they need to
be versus what's already there ... And then I can get feedback from people and we can iterate later again."

**What it cost.** Days of the person's time and the project's, on polish that real players' feedback would have
directed better.

**How it was caught.** By the person.

**The rule now.** The bar for a release is "clearly better than the version that is out, loads, and plays through in the
headset", not perfection. Once a level clears it, list what is left as known issues for the next revision, and move on.

## 32. Lifting whole passages, and lifting names only

**What happened.** Two ways of lifting staging from the game's own levels failed: designs "inspired by" a built-in
passage kept nothing recognisable of it, and whole passages transplanted with their timing read as confusion against the
level's established figures.

**What it cost.** Two rounds of design and building, and one rejected take.

**How it was caught.** A fidelity audit against random passages for the first; the person, on A/B videos, for the
second.

**The rule now.** One lifted idea at a time, fitted into the established design, replacing the repetitive enemies of its
bars. [staging.md](staging.md), section 5, has the story and the steps.

## 33. Enemies below the floor who could not be shot

**What happened.** A level put men on lowered plates in a pit under the hall: the floor was taken away where the
player could see it, and the men stood below it. In the headset the player's shots stopped at floor level ("it stops
at floor level").

**What it cost.** A headset session, and for a while a rule that no one may stand below the floor.

**How it was caught.** In the headset. The cause was found in the level file: the game's shots stop on the level's
collider floor (the `chunkData` of the `.pw_geo`, in 16 m slices), not on what is drawn. The collider floor still ran
under the pit.

**The rule now.** A man below the floor needs the collider floor cut out over his pit, not only the visible floor
(`halo_ringfall.ground(..., cut=...)`). Prove it at the desk with `python3 tools/check_line_of_fire.py ZIP`: it traces
the line from the gun to each man's body against the collider every 0.1 s from when he is in view to when he is due,
and lists every blocked line as MUST FIX. With the floor cut out, the figure was proven in the headset, and lower decks
may be used in any level built this way.

## 34. A measured onset overriding a time pinned by ear

**What happened.** A horn figure's three answers had been pinned by the person's ear with click clips. A later pass
measured the horn's attacks on the separated layer and moved the answers onto the measured onsets. In the headset they
were "way too early and stacked on top of each other". Moved the other way by the amount the person asked for (a
quarter second later), they were right.

**What it cost.** Two builds and part of a headset session.

**How it was caught.** In the headset, then by the person on click clips of the landing times.

**The rule now.** A motif answer is judged by ear, where the punch lands (the guard's due time plus the moment the fist
takes to reach him), not by the enemy's due time on paper. Measurement proposes times; it never overrides a time the
person pinned by ear. Change an ear-pinned answer only by what the person says, and send a click clip of the new landing
times before building.

## 35. Following drums and melody at once

**What happened.** Levels put cues on the kick, the snare and the melody together. The screen played a constant grid:
"a fuckload of shooting all the time without any dynamics to it or like emphasis when like there's a Guitar riff". In
another pass, moving cues "onto the melody" changed nothing where the melody's notes fell on the drums: the screen still
played the drum grid.

**What it cost.** Levels that were on the beat and still felt disconnected from the music.

**How it was caught.** By the person, and by measuring each passage's share of cues on its melody with drum hits taken
out.

**The rule now.** One followed layer per passage, chosen by what a listener follows, with graded emphasis and real rests.
Report each passage's loose and strict shares. [mapping.md](mapping.md), section 8, has the method and the public
mapping guides it comes from.


## 36. Desk checks at zero taken for an intense level

**What happened.** A level went through three rounds of outside review and every desk check came back at zero. On the
desk video the person said its loudest passage was "really just dodging", and "so many things still feel so empty".
The checks had been met by spacing things out: dodge windows kept clear, one punch target approaching at a time, tapped
stresses with no safe place for an enemy left empty.

**What it cost.** A take, and the review rounds spent on it.

**How it was caught.** By the person, on the desk video.

**The rule now.** The desk checks say a level is fair, not that it is intense. Read the peaks yourself: how many moves a
bar, and how mixed. At the loudest passages braid shot, punch and dodge on every tapped note ([verdicts.md](verdicts.md),
rule 38); a check that would empty a peak is a reason to restage, not to leave the tap unused.

## 37. A swept row, then three seconds of nothing

**What happened.** A level staged its rows well: eight men across the top, swept in one turn of the torso. After each
row nothing came for about three seconds until the next barrier. In the headset: "I shot all those guys and then there
was no threat." It happened after every row, and under a barrier the same way.

**What it cost.** A headset session, and a level called "a bit of a mess".

**How it was caught.** In the headset. At the desk afterwards, an eager player (shoots each man as soon as he is in clear
view, punches each guard on his beat, dodges each obstacle at contact) found 21 stretches of 1.9 s or more with nothing
to do in mid or loud music, the worst 4 s, one after every row.

**The rule now.** After a row, a threat ([verdicts.md](verdicts.md), rule 39). Run `tools/check_eager.py ZIP --design KEY`
on every build: no gap of 1.9 s or more in mid or loud music.

## 38. Close men meant to be punched were shot before they arrived

**What happened.** Figures that answered a big musical hit with a punch were staged with ordinary men coming in close.
On the desk video they appeared in view early enough to be shot, and an honest player shoots the first man he can: the
punch the figure was built on never happened. Elsewhere, four-hit enemies were stood in the player's path to be punched.

**What it cost.** A round of design on one level; on another, a punch that did not land (item 39).

**How it was caught.** By the person, on a desk video: the men "come out of thin air and would simply be shot".

**The rule now.** A punch the figure needs is a shield guard: a running guard, or a standing one that pops in with his
shield up ([verdicts.md](verdicts.md), rule 40).

## 39. A pack enemy whose body was not where it could be hit

**What happened.** A level's own four-hit enemy was a re-skin of the game's robot four-hit as a creature on a wheel, with
its hub at knee height and its arms reaching forward. Standing in the path, it was to be punched. In the headset the
fist went through it.

**What it cost.** The figure, and part of a headset session.

**How it was caught.** In the headset. At the desk, the pack's model was set beside the stock skeleton: a pack keeps the
stock prefab's hit capsules, which are a man's (hips, chest and head, close to the body's centre plane), and the
creature's visible mass was elsewhere, its arms 0.8 m in front of the capsules. The same creature as a shield guard
worked, because the shield is its own collider.

**The rule now.** Keep a pack enemy's body on the stock body's capsules ([verdicts.md](verdicts.md), rule 47;
[../packs.md](../packs.md)); a shape that differs from a man is shot from a distance or given a shield, never punched
bare.

## 40. Reviewers without a shared rule book, and moves added by feel

**What happened.** Outside reviewers were each given the build and asked what was wrong. They returned general advice
that disagreed for no reason anyone could weigh. Between takes, gaps the person named were filled with men placed where
they seemed to fit, answering no tapped stress and lifting nothing: the level drifted from its own method and got
messier.

**What it cost.** A take that the person found worse than the one before it.

**How it was caught.** By the person: "make sure that [every reviewer is] running that same rule book ... and that's why
they disagree with each other, not because they just disagree. This is all adversarial."

**The rule now.** Every addition or change names its stress (tap or measured onset) and the lifted idea it stages. Every
reviewer gets the same rule book ([body_score.md](body_score.md), the project's rules, [staging.md](staging.md),
[verdicts.md](verdicts.md)) and the change table, and attacks the work against it; every point is adopted or rejected
in writing ([body_score.md](body_score.md), section 7).

## 41. A body score staged one verb to one object

**What happened.** The first level staged from a body score turned every lean into a post, every punch into a shield
guard from the same side, and every shot into a man who appears and stands. The rhythm was right: "everything feels
more in line with the actual rhythm of the things I'm hearing." The staging was not: "every area basically feels like
Dodge City plus ... shield guys punches", and after a dodge the guard came from the wrong side.

**What it cost.** A take.

**How it was caught.** By the person, on the desk video.

**The rule now.** Each verb has several vehicles, rotated by passage; the punch after a dodge comes on the side the dodge
leaves the body; dodge runs are broken with swept rows and rushers ([verdicts.md](verdicts.md), rule 46).
