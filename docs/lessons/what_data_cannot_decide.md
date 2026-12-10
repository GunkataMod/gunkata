# What data cannot decide: where the designer's judgement is required

This page is the reason the workflow in CLAUDE.md puts a person and a designer between the song and the chart. The project spent a long study trying to derive a level from data: from the song, from the place, and from everything the 43 built-in levels do. It got the amount right and the constraints right. It did not get the level right. This page sets out what was tried, what the numbers were, and what follows from them.

If you are an assistant making a level: you are the designer. The song tells you how much and where to rest; the rules tell you what is fair; the checks tell you whether the build is well formed. The level's identity, its places, the figure each passage is built on, and where each enemy stands inside the rules are your choices, made after a conversation with the person and written down for them to correct. Nothing in the data below makes those choices for you, and no score tells you whether they were good.

All results are medians over the levels tested, or pooled figures. "The reference levels" are the built-in levels this project holds up as the best-feeling ones; they are compared as a group with the other built-in levels.

## 1. The blind test: song and empty place in, a level out

**What was tested.** A place-first generator, written for the study, was given two things for each of eight built-in levels held out from everything it learned: the song's map (bars, loudness per bar, section labels) and the level's place with every enemy and obstacle removed. From the place it declared anchors from the geometry alone: wall tops, doorways, ledges, cover, floor columns, the start points runners could come from. It had learned from the other 35 levels how many enemies a minute each loudness gets, which figures are common in each kind of place at each loudness, which anchor each figure uses, and what share of enemies run in. It then proposed a full enemy layout, deterministically, and was scored against the real level. The eight hold-outs were fixed before any table was computed and were run once, after development on six other levels. They covered built interiors (Revelations, Replicants, The Grave, Full Throttle), mixed levels (Uprising, Halloween Party) and open stages (Nobody Wants You, Embers).

Two baselines were run beside it: the same procedure with the place ignored and enemies put on a fixed stage grid (this stands in for the earlier chart-first approach), and the same procedure with anchors drawn at random from the declared set (this separates what the place offers from what the procedure chose).

**What it got right.**

- **The amount.** Density came from loudness and matched the real level's passage by passage at r 0.55, and the total at 0.89 of the real count. The place added nothing to this: the music alone sets how many.
- **Nothing out of nothing.** Using the place cut the share of enemies that appear in open air with nothing to come from: 6 points off the real level against 14 for the grid. Unanchored enemies fell to 0.6 points off against 2.0.
- **The anchors.** Between two thirds and all of the real standing enemies stood on an anchor the declaration found from geometry alone.
- **The gates.** The proposals passed 30 to 32 of the study's placement gates, more than the real levels did (25 to 31).

**What it got wrong.**

- **The figure.** Which figure leads a passage (a row, a line, a pair, a near single, a stack, guards) agreed with the real level 23 % of the time. Always answering "a line" scores 25 %. The generator, with everything it had learned, was at chance on the one choice that most shapes what a passage feels like.
- **Where.** 35 % of proposed enemies stood on a real enemy's anchor (within 1.5 m across and up, 3 m along); without the place, 29 %; with random anchors, 32 %. The place helped a little. The procedure's own choice added three points over random.
- **Who runs, who hides, who is close.** It proposed about half the enemies as runners in every level (36 to 52 %); the built interiors have 82 to 96 %. It hid 41 % at appearance where the built interiors hide 63 to 77 %. It raised 2 to 9 % where real levels raise 9 to 36 %. It put 10 to 14 % of shot targets inside 6 m where the built reference levels put 32 to 51 %. These are identity numbers: they vary enormously from level to level, and the generator gave every level the average.
- **Symmetry.** Every pair and row it proposed was mirrored about the lane. Real groups are anywhere from 22 % to all two-sided.
- **Telling it the identity did not save it.** Given four of the real level's identity numbers (share in reach, guards, runners, raised), it closed the share in reach (0.8 points off) and little else. Figure agreement stayed at 22 %.

And one result that matters for anyone tempted to treat the checks as a measure of quality: **the proposals passed more placement gates than the real levels while being plainly different from them.** Passing the gates is necessary. It is not evidence of a good level.

One held-out level, Revelations, shows the gap in a single sentence. It is the same idea nearly throughout: a runner comes out of hiding across the lane and stops in the near row, stated singly, in lines, and from both sides, in eighteen of its twenty-one passages. The generator spread rows, lines, pairs and towers over those passages. A designer who had decided "runners out of doors into the near row" before placing anything would have had the real level's skeleton. The procedure had no way to know it.

## 2. The designer's-choices test: given the choices, can code place them?

The first test failed on choices. So a second test handed the choices over and asked whether the placement half could then be done by code.

**What was given.** For each hold-out, read off the real level: its identity numbers (share in reach, runners, crossing runners, hidden, raised, near band, tier shares) and, for every passage, the ordered list of figure kinds with their counts ("row of 3", "line of 5", "mirrored pair", "close run of 2", sixteen kinds in all). No positions, no times inside the passage, no anchors. The procedure chose the beat of each statement, each enemy's anchor, arrival, start, tier and first shot. The baselines got the same choices. A ceiling was computed: the real enemies at their real positions, re-timed by the same even-spread rule, which is the best any placement can score when times inside a passage are not given.

**The result: no better than random anchors.**

| median over the eight hold-outs | method | place ignored | random anchors | ceiling |
|---|---|---|---|---|
| proposed enemies on a real anchor % | 45 | 39 | 43 | 67 |
| real enemies with a proposed one that near % | 29 | 29 | 31 | 63 |
| hidden at appearance, points off | 7.6 | 12.9 | 14.4 | 5.7 |
| anchor-kind mix overlap % | 81 | 78 | 73 | 93 |

On the question asked (which spot), the method was two points above random, six above ignoring the place, and 22 below the ceiling. Its only real gains were finding hidden starts where the place has them and a closer mix of anchor kinds.

**Why.**

1. **In a built interior the anchors are not in the place before the enemy.** The procedure found no usable lane, slot or ledge for between a third and two thirds of the enemies in the built interiors (in open and mixed levels, 6 to 14 %). The real runners come through slots the game's world builder cut for them. "Choose among the anchors the place offers" is the wrong picture of a built place: the designer says where, and the anchor is made to the enemy.
2. **Kind and count do not fix the shape.** Which column, which side first, how a volley is spread over heights, whether a pair is 2 m or 12 m apart: each real level's lateral pattern is another choice. Agreement across and up, ignoring depth, was the same for all three modes (76 to 86 %), because a passage holds many real positions and any of them is "near" something.
3. **Unknown timing costs a third.** The ceiling itself is 67 %.

**What this leaves of the placement half.** A set of constraints and checks, not a solver: density from loudness, every enemy on a declared or made-to-order anchor, the fire and sight-line rules, the gates. Inside those, column, side, height pattern and timing within the passage are still choices.

## 3. What does predict a choice? Four follow-up measurements

**R1. Restatement: built-in levels repeat themselves, and so do ours.** With a figure signature that ignores side, bay and time, a built-in level has a median 55 distinct figures (43 to 80), 30 of which carry 80 % of its enemies. 45 % of its figure instances restate an earlier one, and 24 % of its passages are led by a figure already used. This project's levels restate *more* (59 % of instances), and the reference levels do not differ from the other built-in levels on this at all. So when a level of ours feels random, it is not because it has too many distinct figures by count. The cause lies in which figures and how they grow, which these numbers do not see.

**R2. Nothing about the song or the place predicts a passage's lead figure.** Over 36 levels and 835 passages, sorted into nine coarse figure classes:

- always guessing the commonest class: 27 % right;
- the passage's loudness: 28 %;
- the kind of place it runs through: 24 %;
- its drum pattern: 24 %;
- its role (drop, break, quiet, groove): 27 %;
- loudness and place together: 23 %.

Inside a level, the previous passage's figure predicts the next 32 % of the time (26 % if that level's leads are shuffled), and a return of the music brings back its earlier figure 41 % of the time, on the 41 % of passages that are returns. Knowing a level's own commonest lead gives 42 %, and one of its three commonest leads covers 80 % of its passages. **A level is a palette of about three leading figures. Which three, and which goes where, is not in the song or the place.** A return of the music brings back its figure four times in ten: a habit, not a rule.

**R3. Identity numbers are not predictable from the song, and only partly from the place.** Across the 43 levels, a level's tempo, the share of loud bars, its loudness spread, its length, and the enemy set it uses predict none of its identity numbers usefully (correlations under 0.3, which with 43 levels cannot be told from zero). The kind of place predicts only the parts that follow from it physically: enclosed levels hide more of their runners (r 0.67) and have a bigger near band (0.57). Louder, flatter songs lean a little towards fewer crossing and hidden runners and more two-hit enemies (about 0.3 to 0.4). How many enemies run in (12 to 86 % between the 10th and 90th percentiles), how many are in reach, how many are raised, how many come in groups: those are set by the designer.

**R4. The reference levels differ from the rest on six of 31 measures, none at passage level.** Compared as a group with the other 31 built-in levels, without correction for the number of tests (one or two would pass by luck):

- fewer colour changes (4.8 against 8.4 a minute);
- more enemies in near figures (16 % against 3 %);
- more runners (71 % against 45 %);
- a bigger near band (33 % against 8 % of shot targets inside 6 m);
- fewer raised enemies (19 % against 29 %);
- fewer enemies a minute (60 against 71).

Hidden entrances, obstacles and enemies stacked on one sight line lean the same way without reaching significance. Share in reach, the tier mix, restatement, the number of distinct figures and the rest of the figure mix do not separate them at all. **The data can say what the reference levels have in common as a group: closer, running at you, fewer, plainer. It cannot say which figure is good for a given passage.** No player ratings exist to test against, and the handful of levels the project rates highest of all are too few to test on their own.

## 4. The music predicts which beat, not which bars carry the body

A separate study laid every built-in chart on its own recording, heard through separated drums, notes per instrument and sweeps and swells, and asked what in the music predicts where the body works. Everything was held out by level. ([music.md](music.md) has the full set of findings; this is the part about choice.)

What the music predicts well: *which beat* a body move or punch goes on (the quarter beat, on a kick or snare; within-level AUC 0.71 to 0.84), and *where the level rests* (breakdowns, the bar before the drums come back; 0.71 to 0.76).

What it does not predict: *which bars or sections carry the body*. The best held-out predictor is a three-line rule (loud, full drums, a recent drop) at 0.67. Every learned model, with up to 190 music features, scored 0.49 to 0.66, and pooled across levels the learned models fell below chance: what makes a level body-heavy is not in its music. Applied to each reference level, the best rule ranks that level's own body bars at a median 0.53. The plainest evidence: two first-party charts of the same recording (Download The Future and its remix) agree on how much body each bar gets at r −0.06, while agreeing on shots per bar at +0.32. This project's own four independent writers of one song agreed with each other at −0.18 to +0.21.

How much body a level has at all is also a choice: in the reference levels' loud bars, from none to two thirds of bars carry body work.

A chart written only from what the music predicts would be on the beat and would rest in the right places, and its body would sit wherever a rule put it, in the same cell bar after bar. That is the "samey, random" failure, made tidier.

## 5. Motifs: answered at chance in the reference levels

A motif here is a recurring figure the ear follows: a horn stab, a riff, a synth line. The reference levels answer recurring drum patterns a little more often than chance (52 % of their hits have a cue, against 37 %), and answer melodic figures at chance (bass 39 % against 37 %, lead 36 % against 35 %). Answered hit for hit with the body: drums 7 %, bass 4 %, lead 3 %. Some built-in levels answer whole figures far more than others (about a quarter to a third of statements in the most, 3 % in the least): it is a charter's habit, not a response to a kind of music.

So the data cannot teach which motifs to answer. This project's rule comes from play instead: every confirmed motif statement is answered ([music.md](music.md), [verdicts.md](verdicts.md)). The one thing the project's owner has called brilliant was a motif he pointed out by time and that was choreographed on every hit. That is a design decision the data neither supports nor refutes.

## 6. The scorer separates first-party from ours, but does not rank fun

The study built a learned scorer of "first-party likeness" from the body motions a chart asks for, trained on the built-in charts, and tested it held out. It separates built-in charts from this project's builds well (AUC 0.85). It was then checked against 22 of the owner's verdicts on levels he had played.

It reproduced 12 of them, and those were almost all concrete physical complaints, measured by the body checks rather than by the likeness score: enemies clumped on top of one another, a bullet storm from one cone, a squeeze between pillars that was nearly impossible, a punch target too close behind a dodge, an empty first drop, runners stopping just out of reach, one take being more physical than another. It failed on the preferences. It ranked his preferred build of a level below his less preferred one, put a build he called "basically one pattern" inside the normal range for repetition, and could not tell the reference levels from the other built-in levels (AUC 0.44). Every miss but three was the likeness score.

**Read it as a weak prior, not an objective.** It is right that our builds are unlike first-party charts. It is wrong about which of our builds a player likes. What gates a chart is the body checks that reproduced his complaints (clumps, storms, slack, punches too soon after a dodge, effort in loud passages), read beside earlier builds he liked.

## 7. The chart inside every range that "genuinely sucked"

Before any of the tests above, the project wrote a rulebook from the built-in statistics and charted this project's Halo level from it. The chart passed blind paper tests: judges reading its cue list could not tell it from built-in charts. Its rates, shares and sequence mix sat inside the built-in ranges.

The project's owner played it and said it "genuinely sucked": grunts appearing out of nothing far left and right in waves, "very little movement and just spamming bullets all over", and "the patterns also just weren't fun either". He ranked it below the hand-written takes it was meant to replace.

Statistics in range are not fun. The averages over all built-in charts ask for little body work; the reference levels are about twice as physical. Judges reading a cue list cannot see whether an enemy comes from somewhere or how a passage moves the body. From then on every chart is checked by a body model validated against the owner's verdicts, and the ranges only bound what the designer chooses ([mistakes.md](mistakes.md)).

## 8. A learned map of where things are due: when, not what

The last study asked the narrowest question the music might answer: would a first-party charter put something due on
this sixteenth? A small convolutional network (about 99,000 weights) read 0.8 s of each sixteenth's spectrum, its
place in the bar, its loudness and the timbre of the two bars round it, and was trained on the 43 built-in Hard
charts, held out by song in five folds.

It finds the answered sixteenths better than anything simpler: average precision 0.47, against 0.43 for the bar
phase times the bar's loudness, 0.39 for the bar phase alone, 0.37 for the drum map, 0.28 for plain onsets and 0.11
for chance. Trained on 10, 20 and 34 songs it scored 0.44, 0.47 and 0.47: it is near what this data can give. Its
picks at the built-in rate hold about half of a built-in chart's due sixteenths (39 to 62 % at the 10th and 90th
percentile of songs). A variant that does not read the bar phase did much better on a syncopated horn figure in a
drumless intro (six of eight pinned hits in its top picks, against one) and about the same on the beat.

What it cannot do is the rest of the chart. From the same music, what kind of thing is due (one-hit, multi-hit,
punch target, obstacle) is at chance (balanced accuracy 0.28 against 0.25), and so is which side (0.31 against
0.33); the events before it predict both far better (0.62 and 0.47). The music says *when*; *what* and *where* are the
designer's, as in every test above.

And it is useful only at the start. Run after the Halo level's design was finished, it put a snare on beat 2 of the
horn bars at the top of its list of moments nothing answered. Answers were fitted in a beat after the shield-guard
punches on the horns; they could not be seen behind the guard and were cut ([mistakes.md](mistakes.md), item 16).
The finding was real, and it would have been worth having before the identity was chosen, where it could have
shaped a different one. So it ships as a hearing aid read before the identity ([../hearing.md](../hearing.md),
section 7c), a proposal beside the drum map and the motif table, never a check a finished level must pass.

## Conclusion: what is deterministic, and what is the designer's

**Deterministic.** Do these with the tools, and do not spend judgement on them:

- the song map: bars, loudness classes, sections and their returns, steps in level, where the drums enter and leave;
- the amount: about 22 / 51 / 74 enemies a minute in quiet / mid / loud bars, empty bars 67 / 33 / 14 %, and the rests at breakdowns and before the drums return;
- the timing grid: body moves and obstacles on whole beats, enemies on the eighth-note grid;
- the constraints: every enemy on a declared or made-to-order anchor that an approaching player can see, the fire rules, the sight-line rules, the firm rules from play;
- the checks: the gates, the body model, the eyes, the paths, the world.

**The designer's.** No test found these in the data:

- the level's identity: what it is about, how much runs at the player, how much is near, how much is raised, how physical it is;
- the places: what kind each is, in what order, where the scale changes;
- the palette of leading figures and the figure each passage is built on, and how it grows when it comes back;
- the layout inside the rules: which column, which side first, how a volley spreads over heights, the timing inside a passage;
- which motifs carry the level, and what answers them.

**The designer is the assistant, after a conversation with the person.** Ask what the level is about and what the player does in it, what it should feel like, which levels they love and which moment in them, how physical it should be, how much punching and of whom, whether enemies should come close or stay back, and which moments and sounds of the song matter. Where they cannot answer, take the reference levels' value or the project's rule and say so on the page. Write the choices down on one page the person can read and correct before anything is built. The data then bounds those choices and the checks hold the build to them. It does not make them.
