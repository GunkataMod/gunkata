# The body score: tap, choose, speak, then stage

Status: three levels have been built this way. One went through three headset runs and was accepted as done on the third ("I think it's ready"); the second has been played once ("a bit of a mess", for its staging and world, not its rhythm); the third has been seen on desk videos only. The remix step (section 5) has helped where it gave one idea to a passage; whole-passage lifts did not. Update this page with each verdict.

This page replaces "write the chart, then ask" as the order of work. It came from one finding: a person hears a level as what their body does to the music. Cue tracks that said "shot, shot, punch" on detected onsets never matched what the player heard. A track that spoke body moves on the music's stresses matched at once, on every song tried.

## 1. The order of work

1. **Analyse the song** (step 2 of the guide): grid, stems, notes, sections, loudness.
2. **The person taps the song once.** Open `tools/motion_recorder.html` through `tools/motion_server.py` (tap mode; laptop keys, no headset needed). They tap where their body feels a stress, at full speed, without thinking about shots. Loose is fine. One pass takes the length of the song.
3. **Merge taps and analysis into a choice map**: every stress the song has, each marked with one neutral word ("hit"), rendered with `tools/cue_track.py --moves`. The person moves to it and says where a hit is off and where a stress has none.
4. **Choose**: write the body score. Per passage, which stresses become moves (lean left or right, duck, punch, shot, rise) and which are travel. Render it as a spoken-moves track. The person's ear checks it before anything is built.
5. **Find and remix staging**: for each passage of the score, find passages in the game's own levels whose rhythm and movement fit, take the staging shape, and fit it to the score's times with small variations.
6. **Build the world** round what the staging needs, then run the gates and the desk checks, look at the frame strips, and ask for one headset run.
7. **Review against one rule book** at the design (CLAUDE.md, step 5) and at the build (step 8): every reviewer gets the same rules and attacks the work against them (section 7).

## 2. What taps are, and are not

- Taps were within about 15 ms of measured stresses on average and confirmed most of them. They also supplied patterns no detector found: a riff's tail, off-beat bass notes, a pulse followed through a build, a legato choir's phrase starts.
- Taps are a guide, not a chart. The person may tap early from anticipation, especially on a first note, and taps far more moments than a body can act on. Tap density per passage is the best measure found of how intense that passage should be.
- Where taps and analysis disagree, the taps win for which stresses matter; a measured onset wins for the exact time only when the person has not pinned it by ear.
- Never slow a clip for an ear check. Slowed clips lose the rhythm. Use full speed, short and loopable, or let the person tap.

## 3. Choosing moves

- Not every stress is an action. In a dense run use every other one: between a dodge right and a dodge left, the stress in the middle is the travel.
- Escalate. An opening that starts full reads as chaos; state the figure sparsely, restate it, add one thing each time, and keep the full figure for the last statement before the music changes.
- Mix punches, leans, ducks and shots, and put ducks inside long runs of leans. Squats are the effort players ask for.
- Keep few enough targets on screen when a big musical arrival comes that the arrival itself is felt.
- A choice map with one neutral word is easier to check by moving than a track of many different verbs. Send the choice map first.

## 4. Staging a score: one verb, several vehicles

The first level staged from a score turned every lean into a pillar, every punch into a shield guard from the same side, and every shot into a man who appears and stands. The rhythm was right and the level was dead. Rules from that:

- **The game has one lean obstacle (a narrow post) and duck bars.** Vary a lean by what it looks like and why the body moves: a prop that arrives with the post inside it (sliding, dropping, swinging, rising), incoming fire layered on top, a close enemy rushing one side. At most about a third of leans as plain posts; no passage all posts.
- **Punch vehicles rotate**: a shield guard, a one- or two-hit enemy who runs at the player fast enough that he must be struck, a heavy standing in the path seen from far off, a guard out of a door. The punch after a dodge arrives on the side the dodge leaves the body on, or straight ahead. Left and right balance.
- **A punch target ends in front of the player and stops.** One whose path carries on across the lane has to be chased.
- **No shot target stands on or behind a runner's path.** The runner blocks the shot and passes through him. Put shot targets inboard of the line, above it or below it.
- **Opposite-side posts need a gap a body can cross.** Two close together are a wall. Check the time between contacts.
- **Every punch target is seen for a second or more** on an approach the eye can follow, except the punch straight after a duck.
- **Each section has its own shape in space**: ahead then above, ahead then below, above and below, a narrow crowded corridor, wide and far. Neighbouring sections differ.
- **People inside the dodge runs.** A run of dodges with nobody in it is the least interesting way to stage the most exciting part of the music.

## 5. Lifting from the game's own levels

- Fix the rhythm first (the score), then lift only the staging shape: where enemies come from, how they move, where they stand. Whole passages transplanted with their own timing fought the music; lifts in name only changed nothing on screen.
- One idea per passage, fitted to the score's times; mix sources across the level; write down for each lift its source, the idea taken, and what is different on screen because of it.
- The built-in levels are read from the player's own game (`python3 -m gunkata study`) and stay on their disk. Nothing read from them is committed.
- **Finding passages that fit.** The pattern library does it on your own computer ([figures.md](figures.md)): `python3 -m gunkata study patterns index` once after the study, then `patterns search` with a stretch of the score (`--moves`, or `--score` with a tap-out or a body score's cue list), a named figure (`--figure`, for example a lean, then within a beat a close enemy on the side the body went to), or `--braid` for the densest stretches that mix all three verbs. Matches are ranked by how close their gaps between cues, in beats, are to the score's, and each says in how many levels its kind is found. Read the top few as staging ideas; `patterns remix` fits one onto the score's notes and lists what changed. Its output is the game's chart data: it stays in `local-scenes/`. A figure the catalogue does not name is still a small test of your own over the index's events.
- **Every lift is written down**: the score's passage and stress, the idea taken (in your own words), the variation, and what is different on screen. That line is what the reviewers read (section 7); a move with no stress and no lifted idea was invented by feel.
- A fire-once turret from one of the game's scenes can be used through the stock sequences: it is visible for a second and fires once on its beat. Bullet travel time is not measured, so fire cannot yet carry a dodge alone.

## 6. What the desk cannot tell

A score-faithful build passed every gate and still had, in the headset: an opening with everything at once, runners blocking shot targets, a guard running past the player, and two posts closing the lane. The next had obstacles that dropped from overhead unseen and invisible colliders that stopped shots. A third passed every check at zero and its loudest passage was "really just dodging", with three seconds of nothing after every row. Checks for all of these were written afterwards (`tools/check_runner_blocks.py`, `check_punch_end.py`, `check_pillar_gap.py`, `check_obstacle_warning.py`, `check_fire_through_obstacles.py`, `check_eager.py`: [../gates.md](../gates.md#desk-tools-beside-the-gates)). Checks at zero mean fair, not intense. Whether a level has too much or too little movement is only known by playing it.

## 7. Review against one rule book

Outside reviewers given a build and asked "what is wrong?" return general game-design advice, and disagree for reasons nobody can weigh. The review that helps is adversarial and shares one rule book:

- **The rule book**, the same for every reviewer: this page, the project's rules for a good level (CLAUDE.md), [staging.md](staging.md) and [verdicts.md](verdicts.md).
- **The change table**: every move added or changed since the last version, with the stress it answers (a tap or a measured onset) and the lifted idea it stages, described generically. No built-in level's name or data, no audio.
- **The evidence**: copies of the page, the body score, the frame strip, the desk-check output; never your conclusions.
- **The ask**: attack it. Where does it break a rule of the book; where does a move answer no stress; where was something added by feel; where is the loudest music less intense than the screen? Use two or more reviewers, other models where you can: reviewers who share the book disagree about how a rule applies, and that disagreement is worth settling.
- **The rulings**: every point adopted or rejected in writing, with the reason and what changed. A reviewer's rule is changed only by the person.

