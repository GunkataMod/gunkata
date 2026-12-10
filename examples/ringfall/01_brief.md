# 1. The brief

What the designer knew before designing: the theme, the song, what the person wants from a level, and what the
level depicts. Ringfall was not a fresh request. It rebuilds the project's Halo level, which had been through many
takes and test slices, so most of the conversation had already happened in the owner's verdicts on those. This page
gathers it in the form the workflow asks for, and says which answers came from him and which were the designer's.

## The theme

A ring world. In the owner's first sketch for the Halo level: a crash on a beach, a fight inland, the builders'
halls, the escape. The designer's one-sentence version, which became the level's description:

> Crash-land on an ancient ring world, fight up a mountain pass into the machine halls of its builders, cross a
> bridge of light, and get out before the ground gives way.

World name: **Ringfall**. The game shows a level as "song title - world name". No trademarked name is used in the
level's own published text (title, description, tags); the song's title is the person's to supply.

## The song

| fact | value |
|---|---|
| what it is | a drum and bass version of the Halo theme, the same recording as the earlier Halo level |
| tempo, metre | 174 BPM, 4/4; a beat is 0.345 s, a bar 1.379 s |
| grid | the first downbeat at 0.077 s; `t(bar, beat) = 0.077 + ((bar - 1) * 4 + beat - 1) * 0.34483` |
| length | 238 s; the level ends at 231.5 s (bar 164 holds the last kick; the fade is not played) |
| drums | in the breaks and drops: kick on 1, snare on 2, kick on 3.5, snare on 4 |
| level key | `halo` (Ringfall replaces Ring Assault under the same key, after the owner's headset verdict) |

The sections and the motifs are in [02_hearing.md](02_hearing.md).

## The seven questions

The workflow asks seven questions a non-designer can answer. For Ringfall the answers came from the owner's verdicts
on earlier takes and on test slices he played, quoted where his words carry the point. Each is marked with where it
came from.

**1. What is the level about, and what does the player do?**
*From the owner:* a ring world, crash to escape. *Decided by the designer, and written on the page for him to
correct:* every horn is a shield man you hit on the horn; between horns, *they come out of doors* (three on one side,
shot nearest first; a lean; the man from the other side arrives in your path and is punched, which turns you to the
next three).

**2. What should it feel like?**
*From the owner:* like one of the game's own levels. He judged two earlier slices on exactly that: the better one
"felt better for movement and dynamism", "more like a Pistol Whip level", "less random". Of the worse: "random
placement". And on this design specifically: "the proof will be whether the layouts feel like the real levels'".
*Decided:* a mixed level, changing between open ground, tight slots, a void crossed on a ribbon and a hall, on the
song's seams.

**3. Levels they love, and the moment?**
*From the owner,* talking through what he loves in built-in levels: close enemies running at you on diagonals while
you dodge, and "the next time that same thing shows up, they are shooting"; a punch with a job ("you need a guy to
punch, but also that punch leads right into the walls"). And escalation: "they show you the pattern, you get the pattern,
and then the pattern gets harder through heavier enemies." This project does not publish his list of favourite
levels; the docs call the built-in levels the project holds up as best-feeling **the reference levels**.

**4. How physical?**
*From the owner:* very. "I don't feel like I'm moving my body too much" and "felt mostly like shooting all the time"
were complaints about earlier takes of this level. Of a level rewritten with wide moves: "I like all this dodging",
"sway sections really good". *Decided:* wide leans (the head moves half a metre) rather than half-lane ones, deep
ducks and bows on the swells, and the last drop as the most physical passage.

**5. How much punching, and of whom?**
*From the owner:* "punching is kinda more fun" than shooting a close enemy. Two rules came from play:
- **A punch the design depends on is a shield guard.** "If you are dead set on someone having to punch, then it has to
  be a shield." A two-hit man as a mandatory punch "is going to go wrong".
- **A close runner ends in your path and keeps coming.** "The grunts running in from the sides, they stopped and shot
  at you almost like an inch out of range ... why not have them keep running at you and you have to punch, but they
  shoot while they're running at you? Eventually, they don't have to do that first." Every stock run in the game is
  5 m and then the enemy stops, so "runs at you" is made by where the run ends: at x 0 or 0.5 m, 1 m ahead, approached
  on a 30-45 degree diagonal, harmless at a figure's first statement and firing on the run after.
*Decided:* punching about a third of the enemies at first, a quarter by version 3; it is a punch-led level.

**6. Up close or back, high or level?**
*From the owner:* a brute to be shot stands alone ("4-shot brutes constantly ... starts to get overwhelming" when they
stood in a line of three with runners and barriers at once). Long holds on one side are "stupid". Things that "pop up
immediately in front of you kinda randomly" were "ok once or twice but my god it happened so many times". Nothing
should stop just out of reach beside him and fire. *Decided:* heights of 0, 4 and 8 m on real structure; a near band
of shot targets beside the lane; nobody appears out of nothing.

**7. Which moments of the song matter, and which sound must be answered every time?**
*From the owner,* by ear: the horn, every time ([02_hearing.md](02_hearing.md)). The first drop "especially sucks ...
just seems empty and lame" in an earlier take: it must be full. At 0:50, where the drums enter, "the music changes but
nothing really happens": something must happen. *Decided:* THE HIT (bar 115) and the last kick (bar 164) are answered
like the horn; the swells get a bow or a sway.

## The rules that come from play

The answers above are not one player's taste and are not optional. They are the project's rules for a good level,
learned in the headset, and every later stage checks them. Where the built-in levels differ, the docs say so, so a
reader knows which rules come from play and which from measurement:

| the project's rule | what the built-in levels do |
|---|---|
| single pistol: one hand shoots and punches | the charts are written for two guns |
| a punch the design depends on is a shield guard | most built-in levels have no guards at all |
| close runners come at the player on a diagonal, keep coming, end in the path, and fire on the run after a harmless first statement | few built-in runners end in that band, and built-in movers rarely fire inside 5 m before their beat |
| a brute to be shot stands alone; a shot line is two-hit at most | about half of the four-hit enemies have company |
| every confirmed statement of a motif is answered | the reference levels answer motifs about as often as chance |
| nothing stops 1.2-4 m beside the player and fires | built-in levels have a handful of such men a level |

## What the level depicts, and where it departs from the source

Research was done on public reference pages about the games, with nothing about the person or the project in any
request. What came from them: the lifeboat crash and the ring rising out of the haze; the invaders' tuning-fork
dropship, its troops dropping from the prongs; the builders' architecture of plain alloy planes, strips of light and
doors that part in two leaves; the bridge of hard light; the control room's glass walkway and the hologram of the
ring; the snow canyons, the four-legged walker and hover bikes; and the escape across the breaking ring to a waiting
ship.

| in the level | departure, and why |
|---|---|
| the crash site on a beach | the source's crash is in a valley; the owner's first sketch had a beach |
| three games folded into one journey | the walker and the four-hit ape come from later games; some will notice apes and no armoured giants on the first ring. The level's enemy pack already had the ape, used as the gatekeeper: alone, in a doorway |
| piers with balconies beside the bridge of light, and two such towers in the snow | **an invention** on the level's centrepiece: the fight needs somewhere to stand at three heights. Nobody should claim accuracy for it |
| the walker drops troops from its belly | **an invention**: in the games they ride its deck. The dropship's rain is accurate; the walker's is not |
| the pickup by dropship, not a jump into a frigate | a ship that lands and takes the player in is an ending the project's world builder already does well |
| nothing large flies indoors | the owner's verdict, and true to the source: only the sentinel drones (2-3 m) and the keeper drone (1 m) fly inside |

The shield men are the bird-like shield carriers of the source. The paper critique called that "the best single
piece of casting in the design" and asked for it to be said on the owner's page; from version 2 it is.
