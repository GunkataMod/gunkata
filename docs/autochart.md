# The automatic first draft

> **Superseded.** The automatic draft was the first step of the old chart-first workflow, which produced subpar results: it has no ideas and mixes every verb in every bar, and the levels rewritten from it felt alike. In the workflow that replaces it ([CLAUDE.md](../CLAUDE.md)) the designer writes every bar on paper from places and figures; nothing is drafted automatically. A test that gave a generator everything the data offers chose figures at chance ([lessons/what_data_cannot_decide.md](lessons/what_data_cannot_decide.md)). Kept as history.

`gunkata/autochart.py` writes a complete chart from what `tools/listen.py` heard. The chart is in the project's phrase notation, uses only stock sequences, and passes `Chart.report()` with no problems. It is a first draft for a person or an assistant to refine. It has been compared with the built-in charts at a desk and has never been played in a headset.

## Using it

```sh
python3 tools/listen.py song.mp3 --bpm 120 --offset 0.17 --stems stems/song --json song.accents.json
```

```python
from gunkata.autochart import draft_chart, explain, to_source

chart = draft_chart('song.accents.json', seed=0, style='balanced', difficulty='hard')
print(explain(chart))      # one line per section: what was heard, what was chosen
print(to_source(chart, name='KEY_chart'))    # the same chart as a Python function, to paste into your level's module
```

1. Run `listen.py` with `--json`. Check tempo, offset and the real downbeat first (`docs/charting.md`, steps 1 and 2): the draft trusts the bar lines it is given.
2. Call `draft_chart`. Try a few seeds and keep the one whose `explain` reads best.
3. Paste the output of `to_source` over the chart stub in your level's module (`gunkata/levels/KEY.py`, made by `python3 -m gunkata new-level`: [worlds.md](worlds.md)) and edit it section by section. Each section carries its explanation as a comment. The beats are plain beat numbers. A draft is not checked for left/right balance: read the `?` lines of the workout summary the build prints.
4. Build the scene as usual and read the report. Then play it.

| Argument | Meaning |
| --- | --- |
| `accents` | The dict from `tools.listen.accent_map`, or the path of its JSON |
| `seed` | The same seed gives the same chart |
| `style` | `balanced`; `melee` (about 8 strikes a minute, as in *Majesty*); `gun` (a guard only on the biggest drop); `cardio` (about twice the leans and squats) |
| `difficulty` | `hard`; `normal` and `easy` remove cues from the Hard draft |
| `ceiling` | Rows an enemy may be raised: 0 under a low roof, 1 by default. `open_sky=True` allows 2 |
| `drumless` | `footwork` (default): a stretch with no drums gets only leans and squats. `sparse`: it gets a few enemies that appear in place, as the built-in charts do |

The returned `Chart` also carries `log` (the lines `explain` prints), `phrases` (what `to_source` renders) and `plan` (sections, the bars kept empty, the budget per bar). There is no scenery. Raised enemies still need perches from the stage.

## How it works

The numbers come from `docs/music_to_chart.md` and `tools/official_study/rules.json`.

1. **Sections.** A cut falls where the level jumps (3.5 dB or more to within 6 dB of the loud level, or 6 dB or more), where it falls away by 4 dB and stays down, and where the drums enter or leave. One-bar sections are merged. Longer stretches are split into ideas of four or eight bars, whichever is nearer 15 seconds. Each section is labelled intro, quiet, build, drop, groove, peak, break or outro.
2. **Budget.** Enemies per bar follow the bar's level on the measured density curve, scaled to the tempo band's enemies per minute. The three bars before a jump are thinned, and the bar before a big jump (6 dB or more) is left empty of everything. The bar before a smaller jump is emptied half the time. Each loudness band then rests as often as it does in the built-in charts, taking first the bars the music has already thinned and then the bar that closes a unit. Nothing is charted in the first two bars or the last six and a half seconds.
3. **Ideas.** Each section gets one phrase shape: sweeps, left and right in turn, stairs up to platforms, three on a spot, a wall on beat 1, a heavy with air after it, near enemies on the open side of pillars, a strike chain, a shot on the kick and a strike on the snare, a lean with a shot between, a duck then wide shots. Neighbours never share an idea. A section like an earlier one brings that idea back mirrored, with Toughs. A drumless section gets a slalom, squats that speed up, or one slow lean a bar. A drop or a return of the kick lands on a guard, one for each hand on the biggest jumps, and the shooting starts after it.
4. **Placement.** A strike goes only on a grid cell with a kick or snare of 0.4 or more. A shot goes only on a cell with a drum or a note of 0.3 or more, which is what `Chart.against` accepts. Whole beats are used first, then half beats where the tempo band uses them. A pop-in is written on the beat it is shot on. No obstacle is placed in the two seconds after a strike. Leans to opposite sides are two beats or more apart and never under 0.46 s. A wall is three enemies. A heavy gets three beats of air. No strike comes before 6 s or in a quiet bar. In the two and a half seconds before a bar or a pillar, floor enemies are moved out wide or to the pillar's open side so that the obstacle does not hide them.
5. **Repair.** The chart is built and `Chart.report()` is read. Each problem is fixed in the plan (a shot dropped, an enemy moved off the centre line, an obstacle removed) and the chart is rebuilt until the report is clean. The last line of `explain` lists what was repaired.

**Easier difficulties.** `normal` and `easy` keep each cue of the Hard draft with the probability measured for its kind in the built-in charts: a downbeat 90% and 79%, another whole beat 83% and 71%, an off-beat cue 72% and 59%, a cue half a beat after the last 74% and 58%. Kept heavies become Toughs, Toughs become Normals, walls lose a head and wide enemies move in, at the measured rates. Easy keeps about 70% of the Hard cue moments.

## The score

`tools/autochart_score.py` drafts a chart for every built-in song from its accent map alone and compares it with the game's own Hard chart. It needs the decoded charts and the output of `tools/official_study/listen_official.py`. Nothing from the game is in the repository.

```sh
python3 tools/autochart_score.py HEARD_DIR CHARTS_DIR --seeds 3
python3 tools/autochart_score.py HEARD_DIR CHARTS_DIR --style auto --song Akuma --blocks
```

It measures enemies per bar (correlation and mean error), which bars have no enemy (precision and recall), rates per minute of shots, strikes, obstacles, ducks, walls and heavies, the share of strikes on a drum, the spacing of opposite leans, where walls and heavies fall in the eight-beat phrase, the raised share, and enemies per bar in seven loudness bands. The resemblance figure is the mean of eleven sub-scores between 0 and 1. A baseline is scored the same way: one Normal every so many beats at the built-in chart's own rate, with no rests, obstacles or structure. `--style auto` picks the style from the built-in chart (melee at 10% guards or more, cardio at 14 obstacle cues a minute or more, otherwise gun), so it uses knowledge a blind draft does not have.

Results for all 43 built-in songs, three seeds each. Every one of the 387 drafts passed `Chart.report()`.

| Mean over songs | Built-in | Draft (balanced) | Draft (style from the built-in chart) | Baseline |
| --- | --- | --- | --- | --- |
| Resemblance, 0 to 100 | | 61.5 | 63.2 | 42.7 |
| Enemies per bar: correlation with the built-in chart | | 0.28 | 0.27 | 0.21 |
| Enemies per bar: mean error | | 1.50 | 1.48 | 1.38 |
| Empty bars: precision, recall | | 0.45, 0.52 | 0.45, 0.53 | 0.89, 0.16 |
| Enemies per bar by loudness band: mean gap | | 0.49 | 0.50 | 0.60 |
| Enemies per minute | 65.6 | 63.4 | 61.2 | 63.3 |
| Rest bars | 25% | 27% | 27% | 4% |
| Guards, share of enemies | 4.2% | 4.4% | 2.8% | 0 |
| Strikes with a drum under them | 78% | 100% | 100% | |
| Obstacle cues per minute | 13.0 | 12.6 | 13.4 | 0 |
| Ducks per minute | 3.2 | 2.2 | 2.4 | 0 |
| Opposite leans, beats apart (median) | 1.7 | 2.0 | 2.1 | |
| Closest opposite leans | 0.61 s | 0.98 s | 0.98 s | |
| Walls per minute | 4.1 | 3.2 | 3.3 | 0 |
| Walls on beat 1 or 5 | 47% | 69% | 67% | |
| Heavies per minute | 4.7 | 3.4 | 3.7 | 0 |
| Heavies on beat 1 or 5 | 44% | 60% | 61% | |
| Raised enemies | 26% | 28% | 29% | 0 |

The balanced draft is ahead of the baseline in 121 of 129 drafts. With `drumless='sparse'` the resemblance is 61.2.

How to read it:

- **Averages match; individual songs do not.** The drafts land near the built-in means for density, rests, obstacles and height. They do not know that *Nobody Wants You* has 123 obstacle cues and *Not Dead Yet* has none. Those are the charter's decisions, and they are the `style` argument here.
- **Bar-by-bar agreement is weak.** A correlation of 0.28 is low. Loudness alone, with no rounding and no rests, reaches 0.35 on the same songs, so little more is available from this accent map. The built-in charts put eight to sixteen enemies in single bars and rest for reasons the music does not show: 83% of their rests come with no change in level or kick.
- **The mean error is worse than the baseline's.** A flat two enemies a bar is close to the mean error's optimum against a spiky target. The draft's own walls and rests are in different bars from the built-in ones often enough to cost more than they earn on this one measure.
- **Half the empty bars agree.** The baseline is precise only because it rests in almost no bars beyond the start and the end.

### What moved the score

Round 0 scored 58.1. Six rounds followed; each was scored on all 43 songs.

| Change | Effect |
| --- | --- |
| Height written into the sweeps, alternations and walls | raised share 11% to 28%; resemblance +1.9 |
| Walls on bars with three or more shots, a heavy on bars it can have to itself and as the last cue before a rest, half the walls off the downbeat | walls 1.4 to 3.2 a minute, heavies 1.7 to 3.4; resemblance +1.6 |
| Rests chosen per loudness band from the weakest bars instead of at random on phrase ends; whole-number budgets by rounding, not by carrying remainders; thinning no longer counted twice | loudness-band gap 0.59 to 0.49; correlation back to 0.28 after an early version lost it |
| Choosing the style from the built-in chart | +1.7, but not available to a blind draft |

Tried and dropped: resting the globally weakest bars (correlation 0.29, but nothing left in the quieter bands), and resting at random on phrase ends (correlation 0.23).

## Known weaknesses

- **Nobody has played a draft.** Everything above is desktop analysis. Passing `Chart.report()` means a chart is well formed.
- **It hears what `listen.py` hears.** Without separated drums, snares under a loud melody are missed and a busy bass reads as kick. A passage with no detected accent gets no enemies, where the built-in charts put sparse pop-ins (the quiet bars of *Akuma*). Under −14 dB the drafts hold almost nothing.
- **Drumless stretches differ from the built-in charts on purpose.** The default follows `docs/charting.md` and gives them footwork only. The built-in charts run them at about half density.
- **Leans are slower than the built-in ones.** The drafts keep opposite leans two beats apart at every tempo. The built-in charts use one beat in 45% of cases below 135 BPM.
- **Walls are capped at three** and at five shooters in a second and a half, because the report says so. The built-in charts go to eight and more, which is most of the per-bar error.
- **No riders, flying bombs, turrets, gates or rising bars.** The vocabulary is Normals, Toughs, heavies, guards, pillars and duck bars.
- **Ideas are chosen by label and chance, not by listening to the melody.** Two sections that sound different to a person can get the same treatment, and the choice of which idea suits which riff is the first thing to edit.
- **Phrases are counted from each section's first bar.** A section cut that is a bar off puts walls and breaths a bar off.
- **Sight lines are approximated.** Enemies are moved clear of bars and pillars by rule. Run `tools/check_sightlines.py` on the built scene.
- **It mixes every verb in every bar and has no identity.** The drafts follow the older house rules (alternate strikes and shots, a lean or a duck every few bars), which are what made nine levels feel like one ([patterns.md, "How ours are samey"](patterns.md#how-ours-are-samey-in-numbers)). Expect a low share of one-verb blocks on its `texture:` line. Keep its density, rests and empty bars, and rewrite the passages into the level's identity, one verb each ([patterns.md, "The method"](patterns.md#the-method)). Keep its workout too: the rewrite should not take strikes, leans and squats away.
- **Strikes on a drum are 100% by construction,** against 78% in the built-in charts. That number shows the rule was applied. It does not show the strikes feel right.
