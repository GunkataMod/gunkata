# Mapping a song by its parts, and the order of work that got there

This page is about the step between hearing a song and placing anyone: how a level is tied to its music so that a
player can tell, from the enemies alone, what the music is doing. It was learned on three levels of ours reworked
over a few days of desk reviews and one headset run, with the project's owner watching desk videos and listening to
cue tracks. Two of the three were then accepted. The owner's words are quoted where they carry the lesson. Nothing
here is measured on the built-in levels except where it says so ([what_holds.md](what_holds.md) has those numbers).

## 1. What was wrong: variety and timing without parts

A level of ours was recomposed for placement variety (distances spread, enemies on more kinds of anchor) and timed to
the drums. On the desk video the owner found the environments "so much better" and the mapping "kind of
nonsensical": "when the bass drops out and the bass comes back, there's no real visible difference in how the
enemies are behaving." Placement variety, a distance spread and drum-aligned timing do not make a level read as
mapped to its song.

He then said how he would map the opening, part by part, in his own words (times by ear):

- the first few seconds, hard bass and snare: "on each snare hit a gunshot to the left or right, so I have to swing
  back and forth";
- the next few seconds: "a dodge plus a punch. So the dodge on the bass and the punch on the snare";
- a phrase that "repeats 11 times until the bass of the song comes back in": "punch, punch, shoot", with "escalating
  variations of that until the bass comes in";
- when the bass returns: "a big punch of like 3 enemies";
- after that: "more varied in your like sequences of sweeps and gunshots that are further out".

The level rebuilt from those notes was "pretty damn good" on first viewing, against "kind of nonsensical" for the
take before it. It is one of the two levels later accepted.

## 2. The rule now: parts, one figure each, bound to named hits

1. **Cut the song into its audible parts** before placing anyone: where a layer enters or leaves (bass in, bass out,
   drums out), and each phrase that repeats, with its count ("eleven times until the bass returns"). Use the bar map,
   the passage table and the layer clips of the hearing step ([../hearing.md](../hearing.md)); the person's ear settles
   what a part is. Write a parts table: part, bars, seconds, which layers play, the phrase and how often it repeats,
   loudness, and what leaves or returns at its seams.
2. **Give each part one body figure, bound to named hits**: "the dodge on the kick, the punch on the snare", "a shot
   left and right on every snare". A part is one plain pattern, restated and escalated on one axis per repeat (tier,
   firing, an added obstacle, one more man), as [verdicts.md](verdicts.md) rule 9 says for every figure.
3. **Every return is a hit.** When a layer comes back (the bass, the kick, the full band), something distinct happens
   on that beat: a punch of three shoulder to shoulder, a reveal, a drop from above, a set piece with a body move on it.
4. **Then vary.** Variety inside a part comes after the part's figure is clear, never instead of it
   ([staging.md](staging.md)).
5. **The test**: watch the desk video with the sound off. You should be able to tell from the enemies alone when the
   bass left and when it came back. Check this on the video before it goes to the person.

## 3. Three drivers at once: lead, bass, snare

**Narrowed by section 8.** The three layers keep their roles, but a passage follows one of them. The others give only
their biggest hits, and the steady shots between the lead's answers are thinned around those answers.

The owner's summary of the best built-in levels: "most of the best Pistol Whip levels that I've played are like the
lead line melody in your ear driven, also driven by the bass, and also driven by the snare. So like some big events
are driven by the mainline melody." On a level that answered the drums and not the tune: "a lot of the lead
instruments, things that are really doing the melodies, aren't getting much. The snare and stuff is ... but like the
melodic stuff's not getting stress."

- **The lead melody owns the big events**: punches, set pieces, reveals sit on its strong notes. Where the lead
  carries a passage it gets an answer on every statement. Melodic notes that stand out get punches.
- **The bass carries the weight**: its entries and returns are the hits of section 2, and the weight of a figure (a
  dodge, a heavier enemy) sits on it.
- **The snare carries the steady shots**: the gun's pulse between the big events.
- **Where the drums lead, the drums get the answers.** Not every passage has a melody to follow.
- **A thin melody may be bolstered**: "it can be thin while also following the melody ... you can add more movement,
  more dodging, more enemies that are gunshots with sweeps in between things that rely on the melody." The melody's
  answers are the spine; the fill between them lands on drums or bass, on something audible, never on nothing.
- **A set piece on a big musical hit needs something for the body on that hit.** A prop exploding on the moment the
  song kicks in, with nothing to do, was "weird"; he wanted a punch there.

Built-in levels: not measured. Which layer a built-in chart follows is not labelled in the data; this is a rule from
watching and play.

## 4. A drop-out is a rest or a build

When a layer drops out, decide which it is. "While it might have the bass drop out, it might also be like an
escalating section building tension." A true rest is where the music calms (and then the rest starts when it calms,
not before: [verdicts.md](verdicts.md) rule 15). A build is where the other layers rise: give it a climbing ladder
into the return, not an empty stretch. Of a cue track with every drop-out treated as a rest: "certain sections feel
really heavy and certain sections feel really light. And I'm not sure if the certain sections that feel really light
deserve to feel really light."

Built-in levels agree that drumless is not empty: in the middle of a song, stretches of two bars or more without
kick and snare are empty only about one time in eleven and run at a median 38 enemies a minute; snare-roll stretches
(snare without kick) are charted like a groove, about 63 a minute ([what_holds.md](what_holds.md)). What separates a
rest from a build was not found in the measured audio: that is the person's ear and your judgement.

## 5. Every cue on a measured onset, with a proof table

You cannot hear, so prove each cue is on something: for every punch, dodge and shot, write the layer and the measured
onset it lands on (from the accent map, the notes or the stems), within about 60 ms. A cue on nothing is moved to the
nearest onset of the layer its part follows, or its part's binding is wrong. Keep the table in the design folder; the
reviewer reads it.

What the built-in levels do here is weaker than the rule, and worth knowing: 97 to 99 % of their cues are on the
sixteenth-note grid and most on a beat, while landing on a strong onset is only slightly above chance (a pop-in's
appearance and a runner's arrival lean towards the hit; off the beat the lean is clearer). The grid does most of the
work. The proof table is this project's discipline because nobody on the design side can hear; it catches cues placed
on silence, which the grid alone does not.

## 6. Do not trust an automatic lead column

The song map's `lead` column names, bar by bar, the separated layer with the most melodic notes. On two songs it
pointed at the catch-all "other" layer on nearly every sixteenth; in one intro all twelve of its "lead onsets" fell
on nothing audible. Designs drafted from it answered a melody nobody hears. Find the lead by ear with the person (layer
clips, numbered or spoken click clips: [../hearing.md](../hearing.md), section 8), then measure its notes in the stem
they confirmed.

**Where the melody cannot be resolved** (a pad, a choir, a slow swell with no clear onsets): map the body to its
phrases instead of its notes. A lean or a dodge across each phrase, a sweep of the gun over a held note, a punch on
the phrase's peak. The body follows the shape the ear follows even where no onset can be measured.

## 7. The order of work that got there

The order that produced the accepted levels, in the order it was done. Keep to it.

1. **The person's words on each part.** Play or name each part ("the eleven repeats before the bass comes back") and
   ask what they would want to do there. He volunteered this kind of note himself, and it was the most useful thing
   anyone said about mapping; unlike abstract design questions ("which figure?", "how dense?"), "what would you do on
   this part?" is a question a player can answer.
2. **Numbered or spoken clips to pin the notes.** For a sound that matters, a click clip whose clicks are numbered (or
   spoken: "one", "two") lets the person say "three and seven are late" instead of "some of them". The same five or
   so exchanges as before ([mistakes.md](mistakes.md), item 12), with fewer misunderstandings.
3. **The paper design**: parts table, one figure per part, the proof table, every bar ([../../CLAUDE.md](../../CLAUDE.md),
   step 4).
4. **A spoken cue track of the whole song**, sent to the person before anything is built: the song quietly, with a
   voice saying "punch", "shot", "lean" or "duck" on every cue (`tools/cue_track.py`). A click on every cue
   (`tools/cue_listen.py`) says that something happens; a word says what, so the person can hear that the punches are
   on the horn and the shots on the snare. His notes on one: "it's better ... It sounds close", with two
   corrections (light sections that were builds, and too few ducks), both cheap on paper.
5. **Build, and run every desk check** before any video: the gates and the tools of CLAUDE.md step 8, read, not
   summarised.
6. **The desk video last, with the spoken cues mixed in** (`tools/cue_track.py --video`), after you have looked at
   every frame strip yourself ([mistakes.md](mistakes.md), item 26).

Each step is cheaper than the next. A correction on the parts table costs a line; on the cue track a few rows; on the
video a rebuild; in the headset an hour of the person's time.

## 8. One followed layer per passage

The people who map Beat Saber, osu! and Audica by hand write down the rule these levels kept breaking:
- follow the most prominent instrument, and fall back to another only when it is silent;
- "if everything is emphasized, nothing is emphasized";
- following the drums and the melody together turns the rhythm into a constant grid.

That grid is what the owner heard: "a fuckload of shooting all the time without any dynamics to it". The guides:
- [BSMG basic mapping](https://bsmg.wiki/mapping/basic-mapping.html) and
  [BSMG intermediate mapping](https://bsmg.wiki/mapping/intermediate-mapping.html) (Beat Saber);
- the osu! wiki's [Layer](https://osu.ppy.sh/wiki/en/Music_theory/Layer) and
  [Overmapping](https://osu.ppy.sh/wiki/en/Beatmapping/Overmapping), the
  [osu!taiko ranking criteria](https://osu.ppy.sh/wiki/en/Ranking_criteria/osu!taiko) ("every note must be clearly
  assignable to a musical layer"), and the forum thread
  ["Which rhythm of the song I should follow"](https://osu.ppy.sh/community/forums/topics/977177);
- the [Audica authoring guidelines](https://maudica-wiki.pages.dev/authoring) ("avoid using more than 8 successive
  quarter notes").

1. **Before placing anyone, each passage names one followed layer**: the melody or lead, a riff, the bass, the kick, the
   snare or a vocal. Choose the one a listener follows there. Prefer a melodic layer whenever one is active and clear.
   The drums lead only where nothing melodic does, in fills, and in breakdowns built on them.
2. **Most of the passage's cues land on that layer**: about 80 % within 60 ms of its measured onsets. The other layers
   give only their biggest hits (a crash, a bass drop, a return).
3. **Switch the followed layer only at a section or phrase boundary**: when a riff or a new lead enters, when the
   current layer holds or stops for two bars, or when a fill hands over. A returning section keeps the layer it had.
   When the layer changes, the body figure visibly changes on that bar.
4. **Grade the emphasis.** Rank the followed layer's onsets by strength.
   - About the bottom 60 % get nothing or a one-hit shot.
   - The next 30 % get a two-hit, a dodge or a pair.
   - The top 10 % get the strongest thing: a punch, a group arriving together, a reveal. It stands alone, at the start
     or end of a run, with air round it.
   - Never more than about eight evenly spaced cues in a row without a break or a change.
5. **Rests in the followed layer are rests on screen.** Do not chart every onset.

**How to measure it: loose and strict shares.** Report two shares per passage:
- **loose:** cues within 60 ms of any onset of the followed layer;
- **strict:** the same, without counting onsets within 80 ms of a drum hit.

Where a melody's notes fall on the drums, moving cues "onto the melody" changes nothing: the screen still plays the drum
grid. A high loose share with a strict share near zero means the passage still follows the drums. A melodic passage
follows its melody only if:
- its notes off the drums (pickups, a call between beats, a climb, sung words) are mostly answered;
- the cues that fall with the drums are graded by the melody's strength, not all equal;
- the passage has fewer cues, and real quiet where the line rests.

**A motif answer is judged by ear** ([mistakes.md](mistakes.md), item 34): send click clips of where the punch lands,
and never let a measured onset override a time the person pinned by ear.

Built-in levels: not measured. Which layer a built-in chart follows is not labelled in the data. This rule comes from
the public mapping guides and from play.

