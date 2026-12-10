# The music: what it decides and what it does not

The song decides how much happens, where the level rests, and which beat a move lands on. It does not decide which bars carry the body, which figure a passage is built on, or which sounds get answered. Those are the designer's ([what_data_cannot_decide.md](what_data_cannot_decide.md)). This page gives the evidence for both halves and then the part that trips every assistant up: you cannot hear, so the sounds that matter most are the ones your tools are most likely to miss.

The numbers come from two studies of the 43 built-in levels on their own recordings. The first, published in full in [music_to_chart.md](../music_to_chart.md), heard the full mix bar by bar and counted what each chart does when the music does something; read it for the per-condition evidence and the numbers by tempo. The second heard every song again with separated drums, notes per instrument, sung syllables and slow gestures (sweeps, swells, pans), and tested what predicts the body's work, held out level by level. "The reference levels" are the built-in levels this project holds up as the best-feeling; they are compared as a group with the rest. All of it is desk analysis of charts and recordings. None of it says how a level feels in a headset.

The hearing step of the workflow in CLAUDE.md is built on these lessons: a bar map, a passage table, a motif table with every statement and how sure the analysis is, the list of what was timed without drums, and an ear check with the person before any design.

## What the music decides

### How much: density follows loudness, and only loudness

Sort each bar into three classes by its loudness against the song's loud level: quiet (more than 9 dB under it), mid, and loud (within 4 dB of it). The built-in levels put about **22 enemies a minute in quiet bars, 51 in mid bars and 74 in loud bars**, and leave **67 %, 33 % and 14 %** of those bars empty of enemies.

This is the most dependable relationship between song and chart. In the blind test of a place-first generator ([what_data_cannot_decide.md](what_data_cannot_decide.md)), density from loudness alone matched the real levels passage by passage at r 0.55 and got the total to 0.89 of the real count; adding the place added nothing. At equal loudness the kind of place does not change it either: loud bars run at 71 to 78 enemies a minute in tight interiors, halls, streets and open stages alike. The finer curve, bar level by bar level, is in [music_to_chart.md, section 1](../music_to_chart.md#1-density-follows-loudness-body-moves-do-not).

The gun is the density knob. Shots per bar are the one thing two first-party charts of the same recording (Download The Future and its remix) agree on (r 0.32, where chance gives 0.00 ± 0.15). They agree on nothing else bar by bar.

### Where it rests

Rests are predictable from the music, and the reference levels follow it:

- **Breakdowns are rests.** Where the drums stop or the level falls 5 dB, the reference levels rest that bar (one event or none) 64 % of the time against 24 % for any bar, in 10 of 12 levels.
- **The bar before a change rests.** Before a breakdown 46 % against 25 %; before the drums come back 47 % against 25 %; before a drop 40 % against 25 %.
- A simple rule list (the bar before a jump of 4 dB or more; a drumless bar more than 8 dB under the loud level) finds the reference levels' rests at a within-level AUC of 0.71, and their empty bars at 0.76. Learned models with every music feature tie with it; they do not beat it.

The rules around the biggest changes, corrected against all 43:

- **Thin the bar before a jump of 6 dB or more**: at most one action, or a dodge with no enemy. An empty bar is one of those choices, not the rule. Across all 43 it is empty half the time; in the reference levels only a third, and they never leave it free of obstacles. No strike goes in the bar before a drop (none in the median level, at most one in any). Before an ordinary section start there is no rule: those bars are no emptier than any other.
- **No duck in a bar where the drums stop dead** (none in the median level).
- **No strike in a quiet bar.** A quiet passage is sparse enemies that appear in place.
- **Nothing goes empty for long.** The longest stretch with no enemy and no obstacle in any built-in level is about 17 s, and gaps over 8 s number at most four a level.
- **The fade is empty**: two to seven bars after the last event (median four).

Most rests, though, are phrasing, not an answer to the music: a one-bar breath at the end of a two- or four-bar unit while the music carries on ([music_to_chart.md, section 6](../music_to_chart.md#6-most-rests-are-phrasing-not-an-answer-to-the-music)).

### Which beat: the body on whole beats, on the drums

- **Whole beats.** Obstacles land on whole beats: 96.5 % of obstacle rows in the median level (97 % in the reference levels). 91 to 92 % of the reference levels' body moves, punches and shots in body passages are on a beat (80 % in the other built-in levels). Off-beat eighths get almost nothing. Every enemy is due on the eighth-note grid (the lowest level 92.5 %), and a pop-in appears on the beat like any other enemy.
- **Kick and snare.** 78 % of punch targets are due on a kick or snare in the median built-in level (10th percentile 46 %), and 85 % of shots land on a drum or a note. In the reference levels 82 % of body moves sit on a kick or snare, against 42 % in the others. The corrected rule: 70 % or more of strikes on a drum and 75 % of shots on a drum or a note, with the rest reported, not forbidden.
- Slot position alone predicts where a body move goes at a within-level AUC of 0.83, a punch at 0.71, a shot at 0.72. Once the beat is known, the drum under it adds almost nothing (0.832 against 0.828): on whole beats in a groove, most beats already have a drum.
- **Keep the body on the drums unless the figure is plainly the loudest thing.** An outside reviewer found that charts by agents that cannot hear had moved strikes off the drums onto bass figures in bars where the drums were louder. That reads as off the beat.

Which beat of the bar is less settled. One analysis found beats 1 and 3 favoured, especially beat 3 with a kick on it; another, counting dodges on whole beats, found beats 1 and 3 at 33 % against 50 % by chance. Do not make "1 and 3 first" a rule.

### Where the body works: louder, but how much is chosen

In the reference levels a loud bar is a body bar 28 % of the time and a quiet bar 14 %, and counted move by move they ask about five and a half times as many body moves a bar in loud bars as in quiet ones. An earlier guide in this repository said the best levels rest the body in loud bars; the measurement across all 43 does not support it. At a drop of 4 dB or more the reference levels have a body or mixed passage 74 % of the time against 56 % for any bar; the other built-in levels show no lift there at all.

That is as far as the music goes. See the next section.

## What the music does not decide

- **Which bars or sections carry the body.** The best held-out predictor (loud, full drums, a recent drop) ranks bars at 0.67. Every learned model, with up to 190 music features, scored 0.49 to 0.66, and pooled across levels fell below chance. Applied to each reference level, the best rule ranks that level's own body bars at a median 0.53. The two first-party charts of one recording agree on body per bar at r −0.06. Inside a level the same charter is consistent; across charters the music does not fix it.
- **How much body a level has.** From none to two thirds of a reference level's loud bars carry body work. That is the level's identity.
- **The figure.** Loudness predicts a passage's lead figure 28 % of the time, its drum pattern 24 %, its role (drop, break, quiet, groove) 27 %, where always guessing the commonest figure gives 27 % ([what_data_cannot_decide.md](what_data_cannot_decide.md), R2).
- **Drops.** "Drops land on the body" looked true in a hand count and failed on the music: a body passage starts within a bar of only 12 % of drops found from the audio. The reliable part of a drop is the thinning before it.
- **Returns.** A returning section keeps its earlier passage type 59 % of the time, exactly as often as any two bars eight apart. The figure comes back four times in ten. Bringing it back is a choice.
- **Fills, risers, half time, gestures.** No consistent response. Sweeps and swells are detected in nearly every bar of every song and predict nothing on their own.
- **Places and set pieces.** Colour changes fall near a section boundary about 1.7 times as often as chance (34 % within 0.75 s against 20 %): a weak link, and most colour changes are not on a boundary. Big changes of scale sit on section boundaries 24 % of the time against 19 % by chance, and set pieces sit in rests no more often than anywhere else. Putting a set piece on the biggest moment is a good choice, not a rule of the built-in levels.

## Motifs: the designer's choice to answer, and this project's rule

A motif is a recurring figure the ear follows that is not the beat: a horn stab, a riff, a synth sway, a sung hook. Measured on the reference levels, recurring drum patterns get a cue on 52 % of their hits against 37 % by chance; bass figures 39 % against 37 %; lead figures 36 % against 35 %. Answered in full with the body: drums 7 %, bass 4 %, lead 3 %. Once a statement is answered in full, the next one usually is too (53 % against 24 %). Which charters answer motifs is a habit: a quarter to a third of statements in the levels that do it most, 3 % in the least.

So the built-in levels answer melodic motifs at chance, and the data cannot say which to answer. **This project's rule is to answer every confirmed motif statement.** It comes from play:

- The one thing the project's owner has called "brilliant, totally works" was a motif he pointed out by time in this project's Pirates level, measured on the recording and answered with a punch or a lean on every hit. His one complaint about it: the music states the motif twice in a row and the choreography covered only the first. Choreograph every statement.
- Of a big horn early in a level with nothing on it: "there's a big horn, dun dun dun and there's nothing there ... That's super weird."
- Of a recurring sound in this project's Halo level: "horn-sounding thumps ... should almost certainly be punches ... they're big hits, and they don't ever have punches on them."

A horn with nothing on it is a fault, by this project's rule, even though built-in levels leave them. "Confirmed" means the person has heard it and agreed it is the sound and those are its statements (see the next section). In the reworked Halo level, Ringfall, the confirmed horn has two forms, a lone hit and a triple. Every lone hit is answered by one shield guard punched on the horn and every triple by three, all level, no exceptions. (Ringfall is checked at the desk only; it has not yet been played in a headset.)

## The hearing gaps: you cannot hear

The tools measure; they do not listen. The sounds a player most wants answered are often the ones they miss.

- **Slow-attack sounds are missed by onset tools.** A horn swell, a pad, a brass "womp" rises slowly and has no sharp edge. Onset detection and note transcription find the drums and the plucked and struck notes. They miss these, or place them late, or bury them in the stem they share with a guitar. The slow-gesture tool (`tools/song_gestures.py`) sees sweeps and swells but finds them in nearly every bar: it says something is moving, not which movement the ear follows.
- **Drumless passages are timed from analysis.** With no kick or snare, the grid inside an intro or a breakdown comes from the notes and the gestures, which are the least reliable parts of the map. Say so in the hand-off.
- **The analysis does not know what the ear follows.** In one level's drumless intro the project's owner heard "a synth sound that's like a sway. It would be nice if there was things to dodge to that." Nothing in the map marked it. In another, the horn the owner named had no entry at all.
- **Guessing from the analysis fails.** Asked which sound he meant, the first two guesses made from the note and onset maps were wrong ("Nope, not on it at all"). Each wrong guess costs the person a round.

**Pin sounds by ear with the person, using clips.** The method that worked, for the Halo horn:

1. Do not guess which sound they mean.
2. Send short clips of the separated layers (bass, lead, voices, other) over the passage they named, and ask which clip holds it and how many seconds in.
3. From that, send two or three versions of the passage with a click on the predicted hits, and let them pick the one that clicks with the sound.
4. Send one longer clip with a click on every predicted recurrence through the song, to confirm or correct each statement.
5. Write the confirmed statements into the motif table with bar, beat and time, marked confirmed.

It took about five exchanges and no headset to pin the Halo horn.

Then, before any headset round, send the person the song with a sound on every cue (`tools/cue_listen.py`) and a desk video of the level with the song in it, and ask what in the music has no answer. A round at the desk takes minutes; a round through the headset takes an hour, and "I really can't keep putting on the headset all the time just to be disappointed."

## What to take into the design

- Set the budget from loudness: about 22 / 51 / 74 enemies a minute, empty bars 67 / 33 / 14 %. Rest at breakdowns and the bar before the drums return; thin the bar before a 6 dB jump.
- Put body moves and obstacles on whole beats, on the kick or snare; let shots carry the density.
- Decide yourself, with the person, which bars carry the body, which figure each passage is, and which sounds lead. The music bounds these; it does not choose them.
- Answer every confirmed motif statement, and confirm motifs by ear with clips, never from the analysis alone.
- Report what was timed without drums, how sure each motif is, and what the person did and did not confirm.
