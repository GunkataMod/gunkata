# What holds across the built-in levels, and what is one family's habit

A rulebook written from one built-in level, then tested on a level of a different kind, told designers to do things
most built-in levels do not do. This page is the correction: a study of all 43 built-in Hard charts asking, for each
habit, whether it holds across them or belongs to one family of levels, with every claim tested on levels held out
(fitted on 30, tested on 13, and level by level). Numbers are pooled; "median" is over levels. The charts are written
for two guns. Nobody heard or played anything for this study: it says what the charts do, not what is fun.

## 1. Density: loudness first, drums add a little, the rest is choice

- **Loudness predicts enemies a minute better than drum busyness.** Inside a level, enemies per window rank with
  loudness and with kick and snare onsets about equally, because the two mostly carry the same information. Holding
  the other fixed, loudness keeps a clear relationship in most levels and is negative in at most one; drum busyness
  keeps a weaker one and is negative in four to seven. Held out, the fixed loudness classes (about 22 / 51 / 74
  enemies a minute in quiet / mid / loud bars) beat every audio model tried, including drums, kick, melody, bass and
  position together. A loudness-by-drums table does a little better:

  | loudness | drum onsets a bar 0-1 | 2-4 | 5-7 | 8 or more |
  |---|---|---|---|---|
  | quiet | about 33 | 31 | (rare) | (rare) |
  | mid | 42 | 52 | 52 | 56 |
  | loud | about 58 (unstable) | 74 | 77 | 86 |

  (Enemies a minute over eight-bar windows. "Drum onsets" are sixteenths carrying a kick or snare.)
- **The rest is the designer's choice.** The error left after the best model (about 17 to 20 enemies a minute on an
  eight-bar window) is inside levels: no measured trait of the audio explains it. A level's total is a choice too:
  median 65 enemies a minute, most levels between about 53 and 78.
- **Drumless is not empty.** Stretches of two bars or more without kick and snare, in the middle of a song, are empty
  about one time in eleven and run at a median 38 enemies a minute; stretches with snare or rolls but no kick run like
  a groove (about 63 a minute). Nothing measured tells the empty ones from the busy ones, held out.

## 2. Enemies: groups, weight, fire, approach

- **About half of enemies share an instant** with another (median 45 %; the spread is wide, about a fifth to two
  thirds by level), and the share barely moves with the kind of window: it is a level's choice, not the music's. Most
  instants hold one enemy; a level's largest holds a median of six. Volleys of four or more favour the level's loudest
  tenth of bars and crash cymbals (about 1.6 to 1.7 times their share), not downbeats.
- **About a quarter of enemies are multi-hit** (median 25 %; two-hit 18 %, four-hit 6 %), flat across window types:
  no kind of passage is "heavy".
- **Most fire**: a median 89 % of enemies are on a sequence that fires.
- **Diagonal runners are rare**: about 7 % of runners in the median level approach on a 30 to 45 degree diagonal.
  Built-in runners mostly cross from cover; "runners into the path" holds only for punch targets.
- **Punches are few** in most levels (a median 7 % of enemies) and shield guards are absent from most; the close and
  physical family (section 4) punches about a fifth.

## 3. Obstacles: leans everywhere, gates in a few levels

- Leans are in 42 of the 43 levels and ducks in 35; ducks lean towards drumless mid-loudness bars, the highest duck
  rate of any condition.
- **Gates are one family's habit.** They appear in 24 levels, but four levels hold about two thirds of all gate rows,
  and gate-led runs occur in only seven. A rulebook that gave every build a gate run copied those four.
- **Obstacles replace enemies.** Bar by bar, obstacles and enemies anti-correlate inside a level; inside a run of
  obstacles the enemies halve (about one a bar against two). Runs of four or more obstacle rows are mostly lean-led and
  mostly in loud bars.
- Obstacles sit on a beat about four times in five, and on a kick or snare about two times in three.

## 4. Kinds of level: three loose families, chosen, not dictated by the audio

Clustered on their chart traits, the levels lie on continua, but three loose families hold together moderately:

- **Runners, density following loudness** (about half the levels): runner-led, nearly everyone fires, density tracks
  loudness closely, every gate-heavy level is here. Requiem and Religion are of this family.
- **Close and physical** (about one in five): enemies due closer, about a fifth punched, many obstacle rows, many
  ducks, more four-hits. Shred and Majesty are of this family.
- **Pop-in volleys** (the rest): mostly pop-ins, more shared instants, many raised men, more empty bars, few
  four-hits, no gates, density tracking loudness only loosely. Dark Skies is of this family.

**The family is not predictable from the audio.** Held out, a model on ten audio traits (tempo, onset rates per
layer, loud and drumless shares, loudness range) placed levels in their family less often than always guessing the
largest family. Only weak hints across levels: more drumless bars or a wider loudness range go with enemies due
closer; more melodic onsets with enemies farther out. **Which family a level belongs to is the designer's choice**,
made with the person ([../../CLAUDE.md](../../CLAUDE.md), step 3), and then the habits of that family are the ones
to read; the habits of another family are not rules.

## 5. Timing: the grid first

97 to 99 % of cues are on the sixteenth-note grid, most on a beat. Landing on a strong onset is only slightly above
chance. A pop-in's appearance and a runner's arrival lean towards the hit (more clearly off the beat); a runner's
spawn does not. The grid does most of the work; the proof table of [mapping.md](mapping.md) is this project's check
that a cue lands on something, not a built-in habit.

## 6. Attempts that failed, and why

- **A rulebook from one level.** Composition rules were written from a close study of one runner-family level and
  tested on a pop-in-volley level. Measured across all 43: density by part class (drop, groove, build, intro) is false
  as classes; a gate run on every build is the habit of three levels; the biggest volley on the loudest downbeat
  happens in one level of 43; "one spacing shape per part" is no more tied to the music's parts than shifted
  boundaries are; "every cue on an onset within 60 ms" is the grid, not the onset; 25 to 35 % multi-hit as a band fits
  eleven levels. What did hold: about 45 % on shared instants as a typical value, at least two heavy pairs, few
  punches outside the close family, few diagonal runners. **The rule now:** before turning a built-in level's habit
  into a rule, measure it on all 43 and on held-out levels; if it belongs to a family, write it as that family's habit.
- **Blind paper tests.** A rulebook whose charts judges could not tell from built-in ones on paper "genuinely sucked"
  in the headset ([mistakes.md](mistakes.md), item 11). Telling charts apart on paper does not measure fun.
- **Density flattening.** Caps on enemies per beat, mirrored pairs only 0.4 s apart and repair passes that pushed
  close pairs apart turned volleys into evenly spaced singles: one design ended with almost no shared instants against
  about two thirds in the built-in passages it meant to follow, and loud passages had their density smeared evenly
  instead of landing in volleys ([rules.md](rules.md), "Rules we enforced wrongly", item 3). Density belongs in
  volleys on the loud bars, within the one-hand rules, not spread like butter.

## What this cannot tell

Fun; what a listener hears as a part; set pieces; corridor width; what a one-pistol player needs that two-gun charts
do not show. The families rest on 43 levels: treat them as a vocabulary, not laws.
