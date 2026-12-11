# The project's rules for a good level, learned from play

These rules came out of headset rounds: levels of ours played by the project's owner, his verdicts on them, and the changes that fixed what he named. They are this project's rules for a good Pistol Whip level. In the owner's words, "what makes good pistol whip levels is what makes good pistol whip levels". They are not a style to switch on or off, and not one person's taste: every level made with this repository follows them.

Each rule is stated plainly, then why, with the owner's words where they carry the lesson, then one line, **Built-in levels:**, saying what the game's own 43 Hard levels do. Where that line agrees, the rule is also borne out by measurement. Where it differs, the rule comes from play: the built-in levels do it another way, and this project does not follow them there, because levels of ours that did it the built-in way were played and felt worse. The line tells you which is which, so you know what you are relying on. The numbers are pooled over the built-in levels; "the reference levels" are the built-in levels this project holds up as the best-feeling ones.

Several of these rules are firm in the gates (they stop a build); the rest are judged on the design page and in review. [mistakes.md](mistakes.md) tells how many of them were learned. [grammar.md](grammar.md) is the measured grammar of the built-in levels, with the places it differs from these rules marked.

---

## The player and the hand

### 1. One pistol, in the right hand

Every shot and every punch comes from one gun hand. The empty hand does nothing. A target on the player's left is a cross-body reach; a run of punches left and right is one arm swinging each way. The body model, the hand rules and every punch run are written for that. Single pistol is the game's own standard and, in the owner's words, "how I play". Shield guards coming alternately from left and right are "a one-arm punch each way"; three side by side are "one big sweep of the arm". A magazine that ends a run at exactly zero is fine ("takes every bullet").

**Built-in levels:** charts written for two guns; the developer's own account says later levels were mapped for burst and dual weapons with denser clusters, so a passage taken from one of those may be too dense for one hand.

### 2. A punch the design depends on is a shield guard

Where the figure needs the player to punch (an answer to the song's big hit, a decisive last blow), the enemy is a shield guard, which can only be punched. Where shooting a close enemy instead is fine, an ordinary runner placed by the rules below may stand. "If you are dead set on someone having to punch, then it has to be a shield." Of two-hit enemies used as punch targets: "The dual shot people as punches is going to go wrong."

A four-hit enemy who appears close, with too little time to be shot four times, is the other kind of punch target: "Shield guards can come from further away or from close and have to be punched, but the 4-shot guys, if they're up close, they have to be punched, basically." A one- or two-hit enemy seen coming is a shot, not a punch: "If they're a 1-shot, they're getting shot, not punched."

**Built-in levels:** 28 of the 43 levels have no shield guards at all; their punches fall on ordinary close enemies the player may shoot instead.

### 3. Punch close enemies, and give every punch a job

Close enemies are body choreography: they arrive on a whole beat, on a kick or snare, within arm's reach, often in runs, with lean-then-punch as a recurring figure. "Punching is kinda more fun." "Close range enemies coming with a lean is kind of fun. It's like you lean and then you punch someone." Every punch has a job: it opens or closes a run of dodges, sits inside a gate, or answers a hit in the music. A melee kill restores armour, so a punch placed just before a hard run of walls is a mercy and a lead-in. Of Shred's punch before its run of walls: "You need a guy to punch, but also that punch leads right into the walls."

**Built-in levels:** the reference levels put about a third of their shot targets inside 6 m, against about a tenth in the other built-in levels, and 78 % of built-in punch targets land on a kick or snare. A punch's "job" was not measurable from the data.

---

## Close enemies

### 4. Close enemies come at the player on a diagonal and end in his path

**Narrowed after the rework rounds: this is for punch targets only.** A close runner who is to be punched comes at the player and ends in his path, as below. Every other runner goes from cover to cover ([staging.md](staging.md)): runners that all came in from the side, or on the same diagonal, to the middle read as "mostly just guys running in from the sides to the middle to be shot", and the built-in levels' runners mostly cross from cover (only about 7 % come in on a diagonal). One punch target approaches at a time, except a declared shoulder-to-shoulder guard figure (rule 31).

A close runner approaches from ahead and to the side on a 30 to 45 degree diagonal and ends in the player's path: x = 0 or ±0.5 m, about 1 m ahead, on the side his lean takes him. Nothing runs in sideways to park beside him. Of a test slice whose close enemies ran in from the sides and stopped: they "were just there to run to my left and right and then land there, not trying to kill me ... a punching gallery without any kind of real threat ... If you would have had them coming in from an oblique angle, a diagonal, at least it would have felt like they were coming after me." Treat the body model's reach as too generous: an enemy that ends 1 m to the side and 1.2 m ahead is in the model's reach and out of the arm's. The ±0.5 m figure is the project's reading of "in my path", and it played right.

**Built-in levels:** differ. Only about 7 % of built-in runners approach in the 25 to 50 degree band, about 8 % of punch targets end 1 to 1.5 m ahead, and in the reference levels about a fifth of punched enemies come in sideways. This rule comes from play.

### 5. Close runners keep coming and fire on the run

After a harmless first statement (`nofire`, the figure taught), close runners fire while they run (`rfs`) and are still moving on their beat. Never a run-in that stops and fires at point blank (`def`) for a close target. Every stock run sequence ends with the enemy stopped, so a stopping runner placed close stops just out of reach and shoots. "They stopped and shot at you almost like an inch out of range of hitting you. They don't have to stop and shoot. They can run and shoot ... why not have them keep running at you and you have to punch, but they shoot while they're running at you?" A harmless first punch target that stops just in front of him "is weird at the beginning, but it worked".

**Built-in levels:** differ. Their moving enemies rarely fire inside 5 m before their beat, and about 16 % of punched enemies fire first. This rule comes from play.

### 6. Nothing stops 1.2 to 4 m beside the player and fires

A close enemy either ends in the path (rule 4) or stays at shooting distance. "It kind of totally throws your flow off when you try and throw a punch and they're just outside of your range. So like why have them stop so close? Why not just have them run at you?" This is firm in the gates, including for rows a reviewer proposes.

**Built-in levels:** agree in practice. 41 of the 43 do this 0 to 6 times a level and never as a figure, so six is kept as the firm upper bound; no built-in firing enemy stands still inside 2.5 m by its beat.

### 7. A pop-in dead ahead and close is a rare one-off

Enemies popping up dead ahead at random "was ok once or twice but my god it happened so many times". Keep it for a moment that means something.

**Built-in levels:** a pop-in that fires within 0.3 s of appearing inside 4 m happens at most once a level. How often they pop in dead ahead was not measured separately.

### 8. Pop-ins appear on the beat

A pop-in appears on the beat (or on an eighth-note) and falls due on a whole beat about half a second later, as the base game's do. The project first made pop-ins appear ahead of the beat they were to be shot on; told that the base game plays the other way, the owner settled it: "if the base game plays like that ... Cool."

**Built-in levels:** agree: pop-ins appear on an eighth-note in every level, on a whole beat in the median level, and fall due on a whole beat.

---

## Weight, escalation and load

### 9. One figure with a ladder: state it, restate it, escalate on one axis

A passage is a figure stated plainly, restated, then escalated on one axis at a time: the tier (one-hit, then two-hit, then four-hit), or firing added, or an obstacle added. Never a random mix of tiers. Two slices were played side by side, one built on a single figure with a ladder, the other busier with more figures and more punches: of the first, "[it] felt better. No question"; of the second, "[it] felt like more was going on but it felt random". The owner, on how a built-in level does it: "They show you the pattern, you get the pattern, and then the pattern gets harder through heavier enemies." Ours, before: "grunts, elites and brutes all mixed together ... no intentionality ... meaningful escalation is totally skipped". Make each ladder step visible (a heavier enemy, now firing, a second punch), and make the drop top the groove. The figures in a design page are starting points, not a limit: add a figure where the music and the place call for one, and give it its own ladder.

**Built-in levels:** agree. A level uses a small vocabulary of figures (about 6 to 13), each restated; groups of mixed weight are about 17 % of groups; the first heavy comes alone in about two thirds of levels.

### 10. A brute to be shot stands alone; a line of shot targets is two-hit at most

A four-hit enemy the player must shoot comes alone, so his gun has time for it. A line of targets to be shot holds two-hit enemies at most. Four-hit brutes "constantly" in a line of three, together with the runners and the walls, "starts to get overwhelming".

**Built-in levels:** differ. Half of their four-hit enemies have company within 0.6 s, and heavies stand alone only a little more often than any enemy (28 % against 20 %). This rule comes from play.

### 11. No two-hit or four-hit enemy on or beside a dodge

No two-hit or four-hit enemy due within 0.6 s of an obstacle. "Two-shot enemies make it impossible to get the shot in and do the dodge."

**Built-in levels:** differ. About 11 % of their two- and four-hit enemies are that close to a dodge (about 20 % in the reference levels). This rule comes from play.

### 12. Never many enemies and many dodges at once

Do not stack a crowd of enemies on a bar full of dodges. Keep the difficulty; spread it out.

**Built-in levels:** agree. A bar with three or more dodges and four or more enemies occurs 0 times in the median level, at most 6 in any.

---

## The music

### 13. The hit the ear follows is answered, every time it comes

Every statement of a sound the listener follows (a horn stab, a riff, a sway, not only the drums) has an answer in the level, on every repeat. The first thing the owner called "brilliant, totally works" was a motif he had pointed out himself, with a punch or a lean on every hit. His complaint about the same passage: the music stated the motif twice in a row and only the first was choreographed; "that kinda sucks". Of a big horn left bare: "there's a big horn, dun dun dun and there's nothing there. We're not putting anything on those. That's super weird." Find these sounds with the person by ear ([mistakes.md](mistakes.md), mistake 12); onset analysis misses slow-attack sounds.

**Built-in levels:** differ. The reference levels answer motifs at about chance; the music predicts which beat a thing lands on, not which sounds carry the body. This rule comes from play.

### 14. The body is on the drums

Leans, ducks and punches land on whole beats, on a kick or a snare, unless a melodic figure is clearly the loudest thing in the bar. Agents that cannot hear moved strikes onto bass figures where the drums were louder, and the punching stopped feeling on the beat. The gun may follow a melody by cue: pop-ins appear on its notes and fall due on the beat.

**Built-in levels:** agree on whole beats (obstacles on whole beats in 96.5 % of rows in the median level) and on the drums for punches (78 % of punch targets on a kick or snare); dodges are only weakly tied to the drums.

### 15. A rest starts when the music is calm, not before

Thinning, standing figures and empty bars begin when the music has actually calmed, not a bar or two early. Of a level that thinned too soon: "you end up showing a bunch of static robots standing there. And it kind of happens randomly. The music is starting to calm down, but it's not quite calm yet ... The timing of that is weird."

**Built-in levels:** agree that density follows loudness: about 22, 51 and 74 enemies a minute in quiet, middle and loud bars, with 67, 33 and 14 % of bars empty. They do not place rests at section seams by habit.

---

## Seeing and reading

### 16. Two targets due together are separable on screen

Two enemies due on one beat stand side by side, not one behind the other. Of a pair on one sight line: "stacking of enemies really close to each other like on top of each other. So you'd have to just shoot twice even though you can barely tell there was two there." A pair like that passed every check the project had at the time.

**Built-in levels:** agree. Their groups on one beat are wide and flat, one shape across both sides of the lane, and the reference levels stack fewer enemies on one sight line than the others.

### 17. Enemies come from somewhere, and stand on something real

No enemy appears out of nothing or clips through a wall. Raised enemies stand on built structure (a ledge, a balcony, a bridge, a rooftop), never on a pad on a pole: "a cop-out". The people who make their own levels "are probably going to model a lot off of what we do here", so the levels must show how it is done.

**Built-in levels:** agree. About 4 % of enemies in a typical level (2 % in the reference levels) stand on bare floor having walked there in view; about a third are hidden when they appear (more than half in the reference levels); raised enemies stand on world geometry at their beat about 98 % of the time, and in the median level 43 % of them run in along that structure.

### 18. The opening shows the world

The first seconds show the place the level is in. Of an opening walled in close: "super claustrophobic. Like, you can't see anything, so it kind of negates the whole world around you."

**Built-in levels:** open gently (at most four enemies on one beat in the first eight bars in 90 % of levels, and only about 11 % of them firing on their beat). How much of the world an opening shows was not measured.

### 19. No long one-sided lean with a couple of shots as a passage

A wall held in the middle while the player leans one way and shoots two enemies is not a passage. "That sucked." See [mistakes.md](mistakes.md), mistake 13.

**Built-in levels:** agree. A one-sided hold with only shooting for more than about eight beats does not occur at all in 41 of the 43 levels.

### 20. Flying bombs come at the player

A bomb flies at the player, through the lane, so it can be shot or punched as it arrives. The path check (`tools/check_paths.py`) refuses one that passes wide of him.

**Built-in levels:** not measured as a pooled number.

### 21. Each enemy tier tells its hit count at a glance

One-hit, two-hit and four-hit enemies must be told apart instantly, by size and silhouette first, since in the headset an enemy's colour shows only as a tint under the game's shimmer ([packs.md](../packs.md)).

**Built-in levels:** use the game's own enemy models; this rule is for a level's own enemies and is judged only in the headset.

---

## The level as a whole

### 22. Nothing unintentional

A level is a few figures, each placed on purpose and restated, not a string of one-off ideas. A level with about sixteen one-off figures in 52 bars was "the most hectic without reason ... so much of it feels like I just have to use the word unintentional". Mixing tiers without a plan, figures invented once, rests that start before the music calms, standers that appear at random and an opening that hides the world all read as unintentional.

**Built-in levels:** agree: a small vocabulary, each figure restated, nothing invented once per bar.

### 23. Levels must not feel samey

Each level has an identity of its own, chosen before anything is written. After playing the first nine, the owner judged the look and set pieces great and "the worst thing that we have now is the feel": the levels were "samey in terms of design and enemy layout and patterns". [patterns.md, "Identity"](../patterns.md#identity) has the measurement and the method.

**Built-in levels:** agree: each stands out on one to three axes of its own, and any two built-in levels are much less alike than ours were.

### 24. Keep it physical

A rechart must not lower the body's work: strikes, leans and squats a minute stay up, and the loud bars carry more of it than the quiet ones. The owner wants charts "more dynamic, more fun, more physically engaging". Of an easy rechart: "I don't feel like I'm moving my body too much."

**Built-in levels:** the reference levels are about twice as physical as the average built-in level and work the body about five and a half times more in loud bars than in quiet ones. Aim for the reference levels, not the average.

## How a player really shoots and turns

Measured from headset recordings of the project's player (one pistol, right hand), not assumed. The body model now
uses these values ([../body.md](../body.md)).

- **A multi-hit enemy is a burst.** The pulls come about 0.18 s apart, the first on the beat; a four-hit enemy takes
  about half a second whatever the tempo. It is not one pull a beat. The earlier assumption (0.12 s) made two-hit
  enemies die as fast as one-hit ones in the desk videos, which the player noticed.
- **He turns his body to aim.** The view turns almost the whole angle between targets. A switch costs about
  0.15 s plus the angle over 250 degrees a second, never less than 0.18 s, and a wide switch costs a flat 0.4-0.5 s
  when he is rushing. Aim that swings past about 15 degrees is torso work, not wrist work: a chart that swings the aim
  wide is a physical chart.
- **The built-in levels ask for more than the hand can give, often, and it is fine.** With these timings the body model
  finds a dozen to twenty "too short" moments a minute in built-in levels players handle comfortably. A player takes
  such a target a little late. Treat a moment as a problem only when it is short by more than about 0.45 s, or when
  they come more often than in any built-in level.

---

## Added after the rework rounds

These came from reworking three levels with the owner watching desk videos, listening to spoken cue tracks and
playing one headset run. [mapping.md](mapping.md), [staging.md](staging.md) and [mistakes.md](mistakes.md) (items 19
to 32) tell the stories.

### 25. Each part of the music has one figure, and every return is a hit

Cut the song into its audible parts (a layer in or out, a phrase and how often it repeats). Each part gets one body
figure bound to named hits ("the dodge on the bass and the punch on the snare"), restated and escalated on one axis.
When a layer returns, something distinct happens on that beat. "When the bass drops out and the bass comes back,
there's no real visible difference in how the enemies are behaving" was the fault; the level rebuilt part by part from
his notes "looked pretty damn good".

**Built-in levels:** not measurable from the data; "one spacing shape per part" is no more tied to the music's parts
than shifted boundaries are ([what_holds.md](what_holds.md)). This rule comes from watching and play.

### 26. The lead melody owns the big events

Punches, set pieces and reveals sit on the lead melody's strong notes; the bass carries the weight and the snare the
steady shots. "Some big events are driven by the mainline melody." A set piece on a big musical hit has a body move on
that hit. Find the lead by ear, not from the map's automatic lead column ([mapping.md](mapping.md), section 6).

**Built-in levels:** not measured. This rule comes from play.

### 27. A drop-out is a rest or a build

When a layer drops out, a true rest begins only when the music calms (rule 15); where the other layers rise, it is a
build and climbs into the return. "It might also be like an escalating section building tension."

**Built-in levels:** agree that drumless is not empty: mid-song drumless stretches are empty only about one time in
eleven.

### 28. Enemies go from cover to cover, face the player, stand on something visible, inside the view

They start behind a door, a jamb, a pillar or a block, and end beside structure; "they're not running towards cover or
anything" was the fault. Nobody stands side-on, floats, or sits high and close: the look-up angle stays at about 20
degrees or less ("you're never going to see them because you're not looking up at that moment"). A reveal is allowed:
a man hidden close in the path who never fires and is punched as he appears.

**Built-in levels:** agree on cover: about a third of enemies are hidden when they appear and almost none stand on bare
floor having walked there in view ([built_in_levels.md](built_in_levels.md)).

### 29. Each part changes the figure type; none over about 40 % of a level

"Everyone runs in from the side" is sameness. Count figure types per part (pop-in volley, ladder, line on a bridge,
lower deck, runners out of doors, walker, drop, guard figure, obstacle run with a punch) and change it from part to
part (`tools/variety.py`).

**Built-in levels:** a small vocabulary of figures, each restated (rule 9). The 40 % limit is a working number from the
reworks, not measured.

### 30. Nobody is due during a dodge, except the punch after it

From 0.7 s before a duck's or lean pillar's contact to 1.0 s after, nobody is due unless he is the punch right after the
dodge. "Seven or eight guys that land above you too close to you to see, especially when you're dipping under a
barrier." Duck, then punch, is welcome: "Duck punches are pretty fun ... They're a workout."

**Built-in levels:** not measured as stated. The built-in levels avoid a centre floor enemy before a duck without banning
it ([rules.md](rules.md)). This rule comes from play. Checked by `tools/check_duck_window.py --zip`.

### 31. One punch target approaching at a time

Outside a declared shoulder-to-shoulder guard figure (two side by side, or three across on one instant, one sweep of the
arm: the FIRM gate R1a allows it when the design declares it), punch targets come one at a time. Guards and four-hits
"all running at him at once on top of each other" was rejected; "three across, so it's a wide punch" was asked for.

**Built-in levels:** charts for two guns; not comparable. This rule comes from play with one pistol.

### 32. A multi-hit enemy to be shot gets time in clear view

About 0.9 s for a two-hit and 1.3 s for a four-hit before he is due; otherwise he is a close punch target (rule 2). "A
four-hit enemy that appears kind of last minute. That's going to be hard to get the shots off."

**Built-in levels:** differ: their medians are about 0.6 s. This rule comes from play with one pistol. Checked by
`tools/check_multihit_view.py --zip`.

### 33. A pillar forces a real lean; no pillar pairs as a lean

A pillar the player is to lean past blocks the centre of the lane. A pair either side (a gate) asks for no lean and is
not a passage's dodge: "the dual pillar thing again". The cue track says "lean" only where one is needed.

**Built-in levels:** leans are in 42 of 43 levels; gates are concentrated in a few ([what_holds.md](what_holds.md)).

### 34. Enemies fire

A man who never fires is a tool for a figure's first statement or a punch target, not a level's default. "A lot of guys
just standing a whole lot, not shooting. I'm only getting shot at because of vengeance mode."

**Built-in levels:** agree: about nine in ten enemies are on a sequence that fires.

### 35. The player never passes through scenery

Anything solid in the player's path is an obstacle to dodge, or it moves. He noticed floating over a table, a
countertop and objects, and slipping through a tiny gap: "you usually dodge that stuff". Checked by
`tools/check_lane.py`.

**Built-in levels:** not measured; the game's own lanes are clear by construction.

### 36. Nothing pale or near white; barriers read as solid

Pale surfaces, glows and accent pulses turn white in the headset ("constant snow"). Keep large surfaces dark enough,
accent colours saturated, bright colours as trim, and a barrier to dodge visibly solid ([mistakes.md](mistakes.md),
item 20).

**Built-in levels:** the value limit of about 0.8 holds in them ([rules.md](rules.md)); the rest is from the headset.

### 37. A set piece never costs the place its walls

A crash through a wall needs the wall. "This doesn't look like a hotel anymore, it looks like random smattering."

**Built-in levels:** not measured. This rule comes from play.


---

## Added after the body-score rounds

These came from levels built from a body score (the person's tap-out merged with the analysis, [body_score.md](body_score.md)),
watched as desk videos and played in the headset. [mistakes.md](mistakes.md), items 36 to 41, tell the stories. The desk
tools named here are in [../gates.md](../gates.md#desk-tools-beside-the-gates).

### 38. The peaks braid every tap

At the loudest, most driving passages, use every tapped note and braid shot, punch and dodge in each bar. Of a level
whose peak was a run of dodges: "At the most exciting of the music, it should be so much more intense in terms of like
punching and shooting at the same time. It's really just dodging." The person's own example for one bar was "shot shot,
punch, dodge shot, punch, dodge, dodge". The firm limit at a peak is what one right hand and one torso can do (rules 1,
11 and 30), not spacing added for comfort: a dodge window or a one-approach rule that empties a peak is a reason to
restage the dodge or the stand, not to drop the tap. Judge a peak by how many moves a bar and how mixed they are, not
by its gaps alone. Of a braid that swung side to side (a punch centre-left, a shot left, a four-hit punched centre, a
shot right, a punch, then an obstacle and shots left and right): "That movement was awesome."

**Built-in levels:** not measured as stated. Density follows loudness in them (rule 15); how mixed a loud bar's verbs
are was not measured. This rule comes from play.

### 39. After a row, a threat

A row swept across the view is good to shoot, and then something comes at the player. Of a row of eight followed by
about three seconds of nothing until the next barrier: "there needs to be like two guys running at me from the barrier
... because I shot all those guys and then there was no threat." In mid and loud music, a player who takes everything
as soon as he can is never left with 1.9 s or more of nothing to do; put a threat there (runners out of the next cover,
a man to punch), do not just thin what came before. Checked by `tools/check_eager.py ZIP --design KEY`.

**Built-in levels:** agree that loud bars are rarely empty (14 % of loud bars are empty, rule 15); the eager-player
measure was not run on them. This rule comes from play.

### 40. A punch target the player could shoot first is a shield guard

A man the figure needs punched, who can be seen and shot before he arrives, will be shot: an honest player takes the
first target he can. Men brought in for a punch on a big hit "come out of thin air and would simply be shot", and the
answer was lost; as shield guards they landed. A four-hit standing in the path to be punched is not safe either (rule 47).
Where the figure needs a punch, the enemy is a shield guard: a runner (the stock shield run), or a standing guard that
pops in and raises his shield (`BeatSpawn_Stationary_Shield`, a stock sequence the built-in charts use; its first use
in this project's levels has not yet been played in a headset). This sharpens rule 2.

**Built-in levels:** differ: most of their punches fall on ordinary close enemies the player may shoot instead (rule 2).
This rule comes from play with one pistol.

### 41. A punch target ends in front of the player and never crosses his path

A punch target's run ends in front of the player and stops (rule 4); one whose diagonal crosses the lane centre and
carries on past him has to be chased: a shield guard "starts on the right, goes to the left, and then I had to punch,
like, a foot out to my left". Checked by `tools/check_punch_end.py`: a target that crosses the centre before he is due,
ends more than 0.3 m off the centre (0.6 m on the side a dodge next to him leaves the body) or more than 1.5 m ahead.

**Built-in levels:** not measured as stated; reach at the due time alone (which they were measured on) passed this
fault. This rule comes from play.

### 42. No man to be shot stands on a runner's line

A runner coming in on a diagonal blocks the shot at anyone standing on or behind his line, and runs through him: "the
first couple shootable enemies are right on the diagonal line of these runners". Put the men to be shot inboard of the
line, above it or below it. Checked by `tools/check_runner_blocks.py`.

**Built-in levels:** not measured. This rule comes from play.

### 43. Opposite posts leave a gap a body can cross

Two posts on opposite sides close together are a wall: "two pillars that have no gap between them. It is a lean right
and left ... I can't pass through ... Impossible" (0.28 s apart), and a weave 0.37 s apart was "a tight fit". Opposite
posts are 0.45 s apart or more, and the lane never closes. Checked by `tools/check_pillar_gap.py`. Also alternate the
lean's side: "a lot of left blocks, like dodge right blocks in a row ... kind of repetitive."

**Built-in levels:** agree: no inner left and right pair on opposite sides closer than about 0.46 s; closer pairs use
the far placements, which leave the centre open.

### 44. An obstacle is seen coming for a second, and never drops from overhead

What the player dodges is in view, in its final place, for about a second before contact (1.3 s for the first of a
group). Gates that hovered over their own spot and dropped in the last 0.8 s "just drop straight down ... You can't see
them coming because they're right above you when they drop", and killed the player every run; blocks that dropped in
"need to come in a little sooner ... just like half a second earlier. So I can see them moving." A prop carrying an
obstacle comes from ahead. Checked by `tools/check_obstacle_warning.py`.

**Built-in levels:** not measured. This rule comes from play.

### 45. No shot line passes where an obstacle will stand

The game's obstacle collider stands in the lane from far off, unless it is written as rising, whether or not the prop
over it has arrived. A man aimed at past an empty-looking spot where a block will land cannot be shot: "I can't shoot
through to where they're going to be ... because they're going to land there, it automatically blocks the shots." The
player died there twice. Checked by `tools/check_fire_through_obstacles.py`.

**Built-in levels:** not measured. This rule comes from play.

### 46. One verb, several vehicles

A body score staged one verb to one object (every lean a post, every punch a shield guard from the same side, every
shot a man who appears and stands) had the right rhythm and was dead: "every area basically feels like Dodge City plus
... shield guys punches. And then a few shots above you." "Is there any more clever ways that some of these levels force
you to move around without it just being pillars nonstop?"
- A lean is a post, a prop that arrives with the post inside it, incoming fire to step out of, or a close enemy rushing
  one side; put ducks inside long runs of leans.
- A punch is a shield guard, a one- or two-hit runner who closes too fast to shoot, or a heavy seen from far off.
- The punch after a dodge comes on the side the dodge leaves the body, or straight ahead: "you dodge right and then
  punch left ... Weird."
- Break long dodge runs with a passage of swept rows on platforms and with rushers.
- Once or twice a level, at a musical high point, the weave: lean away from a post, and a close man 40 to 60 degrees to
  the post's side is due before the next, mirrored lean. "It makes you feel like John Wick."

**Built-in levels:** agree that a level uses several figure types (rule 29); the vehicles per verb were not counted.

### 47. A pack enemy's body sits on the stock hit capsules

A level's own enemy keeps the stock prefab's hit capsules ([../packs.md](../packs.md)); the model only changes what is
seen. A re-skinned four-hit whose visible mass sat away from the capsules (a hub at knee height, arms reaching 0.8 m in
front of them) was punched where it was seen, and the fist went through it. Keep a pack enemy's body where the stock
body is, within about 15 % of its height and width, and do not ask the player to punch one whose shape differs from a
man's; a shield guard's shield is its own collider and works whatever is drawn round it.

**Built-in levels:** use the game's own models; this rule is for a level's own enemies.
