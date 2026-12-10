# Staging: variety, cover to cover, groups, and lifting from the game's own levels

Once the parts of the song have their figures ([mapping.md](mapping.md)), the figures have to be staged: who stands
where, how each man arrives, in what order and in what groups. This page is what the project learned about that while
reworking three levels after a desk review, with the owner watching each desk video. The first half is variety and
cover; the second is what happened when the project tried to lift staging from the game's own levels.

## 1. "Everyone runs in from the side" is its own sameness

Levels of ours had their distances spread, their arrivals mixed and their timing on the drums, and still read as one
thing repeated. The owner, on three of them:

- "Mostly just guys running in from the sides to the middle to be shot." (He chose another version of the same
  passage over this one, though this one was "the most on beat": "it was the most repetition".)
- "A lot of the grunts don't have far to run to, they're not running towards cover or anything ... they're kind of
  just running in from the side and then shooting constantly. That might need some variety." In the built-in levels
  he loves, "the enemies are running to places".
- "A lot of the enemies appear and stand there and are ready to shoot at you, rather than moving anywhere or appearing
  in clever spots ... a lot of it is just long-distance target shooting of one person at a time. And they're not
  moving. They're not going somewhere ... leading you to another enemy ever. They're not really coming in ...
  synchronized ... in a very thought out order, or ... Symmetrical way sometimes." He called it "an 80% intelligence
  kind of level".
- On an accepted level, the one note left: "some of the enemies are running to nowhere ... they're not trying to pop
  out of cover, and they're not trying to get behind cover, which is kind of the thing to do".

Earlier, a set of eight designs drafted by script had one pattern throughout: 74 to 89 % of enemies at one distance,
mostly on the ground, mostly popping in the same way, a four-bar cell repeated from the first chorus to the end
([mistakes.md](mistakes.md), item 28).

## 2. The rule now: count figure types per part

A **figure type** is the kind of staging, not the verb: a pop-in volley from openings; a ladder high, ground, low; a
line on a bridge or balcony; men on a lower deck below a dropped floor; a pair of runners out of doors; an advancing
walker; a drop from above; a guard figure; an obstacle run that ends in a punch; a reveal (below).

- Give each part a figure type different from its neighbours'. A part's figure is restated and laddered inside the
  part ([mapping.md](mapping.md)); the next part changes the type.
- **No figure type over about 40 % of a level's enemies.** No single distance band over about a third of enemies;
  use three depth bands; use about four kinds of arrival; no four-bar block repeated more than twice unchanged.
- Measure it on paper before building: `python3 tools/variety.py KEY` prints the table, part by part, with the
  dominant type and its share, and flags what breaks these limits. Report the table to the reviewer.

These are working limits from the reworks, not measured on the built-in levels. What the built-in levels show is
that a level uses a small vocabulary of figures, each restated ([verdicts.md](verdicts.md), rule 9): variety across
parts, not inside a bar.

## 3. Enemies go from cover to cover

- **Start behind something**: a door, a jamb, a pillar, a block, a parapet, the edge of a roof.
- **End beside structure**: in a doorway, behind cover, on a ledge's front edge, at a column. Not on open floor having
  run to nowhere.
- **Face the player.** A shield guard or a brute standing side-on, or a rider going sideways, reads as a mistake.
- **Stand on something visible.** Nobody floats; a raised man stands at the front edge of his foothold
  ([mistakes.md](mistakes.md), item 18).
- **Inside the view.** The look-up angle from the eye to a man's chest stays at about 20 degrees or less, and nobody
  sits at the top edge of the view: the higher a man stands, the farther ahead he must be. "You placed enemies high up,
  but not far out in front of you ... you're never going to see them because you're not looking up at that moment."
- **Never through scenery.** No body passes through a wall, a prop or a door that has not opened
  (`tools/check_paths.py`, `tools/check_doors.py`).

Built-in levels agree on the first two: about a third of their enemies are hidden when they appear (more than half in
the reference levels), and almost none stand on bare floor having walked there in view
([built_in_levels.md](built_in_levels.md)). Built-in runners mostly cross from cover; a diagonal approach is rare
(about 7 % of runners in the median level).

**A reveal is allowed.** Scenery may hide a man close in the player's path if he never fires and is punched as he
appears: "I don't hate an enemy hidden behind the chandelier so long as it's like a punchable enemy ... There's a
couple times where like walls hide a person not far behind it that you have to punch." Record it on the design page as
a designed reveal, not a sight failure. "Nobody fires unseen" still stands.

## 4. Groups, and who fires

- **Some enemies arrive together.** Same-side neighbours one sweep of the gun can take (due within about 0.35 s), or a
  mirrored pair within about 25 degrees of each other; otherwise a flam of 0.25 to 0.4 s on a real onset. A few
  symmetrical entrances on strong beats.
- Built-in levels put about half their enemies on an instant shared with another (median 45 %, and the spread between
  levels is wide: about a fifth to two thirds), and about a quarter are two- or four-hit. With one pistol, aim for
  about a third on shared instants and 15 to 25 % multi-hit, never by breaking the one-hand rules.
- **Enemies fire.** About nine in ten built-in enemies are on a sequence that fires. A man who never fires is a tool
  for the first statement of a figure, or a punch target, not a level's default: "A lot of guys just standing a whole
  lot, not shooting. I'm only getting shot at because of vengeance mode."
- **One punch target approaching at a time**, except a declared shoulder-to-shoulder guard figure (two side by side,
  or three across on one instant, taken in one sweep of the arm: declare it with a shared `run_tag` in `bars.csv`, or
  `gates --one-swing`, and the FIRM gate R1a allows it). Guards and four-hits "all running at him at once on top of each
  other" was a rejected take; "three shield guards with a four-shot in the middle is a little much". "Three across, so
  it's a wide punch" was asked for.
- **A punch target is a shield guard, or a four-hit who appears close** with no time to be shot. "If they're a 1-shot,
  they're getting shot, not punched." A one- or two-hit seen coming is a shot.
- **A multi-hit man to be shot needs time in clear view**: about 0.9 s for a two-hit, 1.3 s for a four-hit, before he
  is due (`tools/check_multihit_view.py --zip`). "A four-hit enemy that appears kind of last minute. That's going to be
  hard to get the shots off." Built-in medians are shorter (about 0.6 s); this is a rule from play with one pistol.
- **Duck, then punch.** "Duck punches are pretty fun. Duck and then immediately punch right after. They're a workout."
  Use it in every level. Apart from that punch, nobody is due while the player is under a duck or leaning round a
  pillar ([verdicts.md](verdicts.md), rule 30).

## 5. Lifting from the game's own levels

The owner's idea: take staged passages from built-in levels whose music matches, "with a slight twist", mixing several
sources so no level is a clone. Three attempts, in order.

**"Inspired by", with nothing recognisable: no change.** Designs named a built-in source passage for each part and were
redrawn "after" it. A fidelity audit scored each built part against its named source (timing, side, kind of movement,
tier, groups, mirrored pairs, obstacles; best shift and mirror) and against twenty random passages of the same size
from other built-in levels. A real lift scores about 100 on that measure, a half lift about 60. Of 34 parts, none beat
its random baseline's best, and in 24 the built part resembled its named source *less* than an average random passage
did. The project's own rules had stopped the lift before anyone drafted: the sources are built on volleys of two or
three men due at one instant, and a rule allowing a mirrored pair only 0.4 s apart left one design with no shared
instants at all against about two thirds in its sources; review passes pulled every man closer (due at 5 to 9 m
against 11 to 12 m in the sources). Only movement carried over ("they move"), not "this is that passage".

**Whole passages transplanted: confusion.** Whole built-in passages were then put in with their timing, measuring 82
to 100 on the same scale. On the ring level the owner preferred the version without them: "A is more sensical ...
there's a lot more confused in B". The transplanted men conflicted with what the level had already established: shield
guards standing sideways, riders crossing through walls, two-hit men "just floating on air doing nothing", men at the
very top of the view, riders flying in while he dodged pillars, hidden behind the level's own guard figure. On the
chase level, from a close and physical source, the transplanted ending was "way more intense" with "a lot of ideas
here that seem like great ideas that just need a little finessing", and faults where the passage met the level: men
popping in late a foot away below him straight after a dodge, too many to punch at the end. A high fidelity score does
not mean a good result.

**One idea at a time, fitted in: this worked.** The ring level's next take kept the accepted level and added one
lifted idea: a hall whose floor drops away to a lit walkway below the track, with four men running out of doors in the
pit's far wall. "Much better." On another level the version chosen out of three was a heavily adapted pop-in volley
idea (fidelity only 44): "that lift seemed more reasonable and cool". He chose variety of figure over fidelity and
over movement for its own sake.

The rule now:

1. Start from the level's own composed design. Lift **one idea at a time**: a place shape (a dropped floor with a lower
   deck), a way of entering (out of doors in a far wall), a group figure (a volley from a bridge).
2. Take it from a passage whose music matches the part (tempo, rhythm, what leads); use different source levels for
   neighbouring parts, and across your levels as different a set as fits.
3. The lifted idea **replaces** the repetitive enemies in its bars. It never goes on top of a confirmed answer, an
   approved punch figure or an obstacle dodge.
4. Every lifted man obeys this page and the play rules: faces the player, stands on something visible, inside the view,
   no rider through scenery, nobody due inside a dodge.
5. Fix a lifted figure by **moving** men, never by deleting them. A take "finessed" by cutting men was rejected: "the
   ending now has like no enemies" ([mistakes.md](mistakes.md), item 29).
6. To know whether anything recognisable survived, score the part against its source and against random passages:
   `python3 tools/lift_fidelity.py` (it needs your own study of the built-in levels: [../study.md](../study.md)). Below
   the random baseline it is a name only. Above it, the score says the idea is there, not that it is good: the person
   decides that.

The source passages are the game's data, read from the player's own copy: they stay in `local-data/`. What goes into
the repository is your level's design, never the source's rows.
