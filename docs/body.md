# The body model: what a chart makes one player's body do

`gunkata/body/` plays a chart the way one player with ONE pistol in the right hand would (the project's way of
playing: [lessons/verdicts.md](lessons/verdicts.md)) and describes what it asks of the body. It does not grade fun; it
finds what differs from the built-in levels and where a hand or the torso is asked for more than it can give.

| module | what it does |
|---|---|
| `pack.py` | turns a design folder (`gunkata/levels/KEY/design/`) or a built ZIP into the event format the others read |
| `skeleton.py` | the body: a torso that leans and squats, one gun arm that aims, shoots, whips close enemies and reloads; for every target its windows, the choice made, the slack, and named flags |
| `eyes.py` | an honest player's sight: when each enemy is first half visible, how long it is seen before it must be dealt with (UNSEEN, LATE, TINY), and the honest shot times `tools/preview_scene.py --honest-shots` and `tools/review_level.py` draw |
| `score.py` | the chart in 8-bar windows (shots, pulls, aim, head travel, leans, squats, whips) and its exertion beside the reference levels' windows of the same loudness |
| `phrases.py`, `narrate.py` | the body's moves as phrases, and a plain-words summary |

```sh
python3 -m gunkata.body.skeleton "local-scenes/Name.zip" --strip local-scenes/Name.body.txt
python3 -m gunkata.body.eyes "local-scenes/Name.zip" --honest-shots local-scenes/Name.honest.json
python3 -m gunkata.body.score PACK.json
python3 tools/one_hand.py "local-scenes/Name.zip"
```

Pass `--song-map local-scenes/song.map.json` to the skeleton, eyes, score or one-hand command for a ZIP.
Window loudness comes from the song map, otherwise a design's loudness classes, otherwise 0 dB.
A saved pack already contains its music.

## How a player shoots and turns (measured)

Measured from three headset recordings of one player with a single pistol, against the shots and turns the recordings
show. Confidence: medium (one player, three recordings, a few dozen events of each kind). These are the model's
defaults (the `measured` profile).

- **Pulls on a multi-hit enemy are one burst**, about 0.18 s apart (36 gaps on 2- and 4-hit enemies: median 0.167 s,
  middle half 0.167-0.20 s; a 4-hit takes about 0.53 s at any tempo). The first pull is on the beat; the rest follow
  at once, not one a beat or a half-beat. `PULL_GAP` 0.18, `PULL_BURST` on.
- **He aims by turning his torso.** The view turns 85-100 % of the angle between targets. A switch takes
  `max(0.18, 0.15 + angle / 250)` seconds, and at most 0.55 s: wide switches of 33-115 degrees cost a flat 0.40-0.50 s
  when he is rushing. `AIM_MIN` 0.18, `AIM_SETTLE` 0.15, `AIM_SPEED` 250, `AIM_CAP` 0.55.
- **Aim is body work.** Aim travel beyond about 15 degrees a switch counts about 90 % as torso exertion
  (`AIM_TORSO_FROM` 15, `AIM_TORSO_SHARE` 0.9): the scorer's torso effector includes it, its gun effector keeps the rest.

`--legacy` (or `skeleton.set_profile('legacy')`, `score.set_profile('legacy')`) restores the assumed values the model
used before (0.12 s between pulls on the beat grid, 0.10 s + angle/300 a switch, aim counted only as gun work) and
reproduces its earlier outputs exactly, with the matching reference (`gunkata/data/reference/body_score_legacy.json`).

## The one-hand check, calibrated on the built-in levels

With the measured timing the model finds many "short moments" (the gun hand cannot settle on a target by its time) on
built-in levels that players handle comfortably: 13.7 / 22.0 / 37.1 a minute on the built-in Hard levels (10th
percentile / median / 90th percentile; the reference levels 12.5 / 17.8 / 23.0), with each level's worst moment
around -0.7 s. A player meets those moments by taking the target a little late or letting the next one wait. So the
check as first built was 0.25-0.35 s too strict a shot. It now flags only:

- a moment short by more than 0.45 s (the built-in levels' pooled 10th percentile), and
- a rate of short moments above the built-in 90th percentile.

The numbers are pooled and shipped in `gunkata/data/reference/body.json` (`one_hand`). `tools/one_hand.py` reports both
and the worst moments; `tools/review_level.py` writes the report beside the desk video, and draws the earlier hits of a
multi-hit enemy 0.18 s apart (`--hit-gap`).

## The references

`gunkata/data/reference/body_score.json` (measured) and `body_score_legacy.json` hold the reference windows and the
discriminator, pooled over the built-in Hard levels: the reference levels' exertion spread by loudness, flag rates,
the window model's coefficients. No level is named and no per-level value is kept. They were re-derived under each
profile with the same code that scores a chart, so a chart and its reference are always measured the same way. Under
the measured profile the effector weights the reference levels hold most constant became gun 0.65, torso 0.15, arm
0.20 (legacy 0.70 / 0.15 / 0.15).

## What it cannot see

It is a desk model of one player. It does not see fun, colour, fog, or how a figure feels; it does not know a player
who uses two guns. Its timing comes from one player's recordings. A chart inside every range can still be dull
([lessons/mistakes.md](lessons/mistakes.md), item 11), and only a headset run says how it plays.

**A pop-in's due time and its spawn lead.** The ZIP does not record how many beats before its beat a pop-in was cued, so the desk tools (`gunkata.body.pack.from_zip`, the gates) take the chart's default lead (`Chart.pop_lead`) at the level's tempo.
A level that gives enemies a lead of its own must set `chart.record_leads = True`: the build then writes each such enemy's due time to `gunkata_due.pw_meta`, and the tools read it. A level that does not set it, and every older build, is read with the default lead.
