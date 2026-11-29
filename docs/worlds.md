# Building a themed world

How to add a level under a new key and give it its own scenery, set pieces, shells, perches, lighting and enemy set. The three levels in `gunkata/scenes.py` are the worked examples. Charting is in [charting.md](charting.md); what the game's loader does with each field is in [format.md](format.md#how-the-game-reads-a-scene). Read both first.

Units everywhere: metres and seconds. The player travels along +z at 3 m/s, so the player's z at time `t` is `3 * t`. x is across the lane (columns are 3 m apart), y is up (rows are 4 m apart), the floor is y = 0.

## Adding a level: what to write and where to register it

`python3 -m gunkata cinematic OUT.zip --track KEY --audio SONG [--modkit] [--accents MAP.json] [--difficulty Easy|Normal|Hard]` accepts any `KEY` in `SONGS` and calls `song_scene(KEY, duration, accents, modkit, difficulty)` in `gunkata/scenes.py`. `duration` is measured from the audio.

Write, in `gunkata/scenes.py`:

1. `KEY_chart(duration)` returning a `Chart` ([charting.md](charting.md)).
2. `_KEY(duration, modkit=False)` returning `(chart, phases, stage)`, and add it to the `builders` dict inside `song_scene` (it is a local literal: edit that line).
   - `chart`: the Hard chart. Its `report()` must list no problems.
   - `phases`: `[(name, start_seconds, end_seconds), ...]` from 0 to the end. They are the colour sections of the scene. They are not the chart's `section()` marks, which only label the report.
   - `stage`: a `Stage` (`gunkata/cinematic.py`), below.

Register:

| Where | Entry for `KEY` | Needed |
| --- | --- | --- |
| `gunkata/scenes.py` `SONGS` | `(title, artist)`: the level's name in the game | yes (the CLI refuses the key otherwise) |
| `scenes.py` `builders` in `song_scene` | `_KEY` | yes |
| `scenes.py` `ENEMY_SETS` | stock enemy set name | yes |
| `scenes.py` `DOWNBEATS` | beat index of any bar line of the chart (`Chart.thinned` keeps downbeats longest) | yes |
| `scenes.py` `PERCH_STYLES` | a style in `gunkata/perches.py` `STYLES` | as soon as the chart has one raised enemy |
| `gunkata/productions.py` `BRIEFINGS` | `(preview_seconds, description)` | yes |
| `productions.py` `PALETTE_CUES` | hand-written cues `(start, end, main, fog, glow, fade)`; may be `()` | yes: it is the fallback, and a test reads it for every key in `FAMILIES` |
| `gunkata/covers/KEY.png` | cover image | yes: `song_scene` reads the file |
| `productions.py` `FAMILIES` | a `Family` for lighting from the music | optional; see [Lighting families](#lighting-families) for what it obliges |
| `scenes.py` `SHELL_STYLES` and `OBSTACLE_SETS` | shell style, and `'Rocks'` | optional, always together |
| `scenes.py` `MODKIT_ENEMY_SETS`, `MODKIT_SHELL_STYLES`, `MODKIT_PERCH_STYLES` | what a `--modkit` build uses instead | optional |

The three covers are 180 × 320 RGB PNGs. The repository does not say how they were made. `tools/preview_scene.py` writes PNG frames you can crop to that size.

### Stage

```text
Stage(colors, art, events, enemy_set='Normal', lighting=None, geometry=None, palette_cues=(),
      description='', preview_time=0, cover=b'', material_set='Default', obstacle_set='Normal',
      enemy_color='000000')
```

| Field | Meaning |
| --- | --- |
| `colors` | `{phase name: 'RRGGBB'}` main colour. Every phase name must be a key. |
| `lighting` | `{phase name: (fog, glow)}`. A missing phase gets fog = main and glow `EBE9FF`. |
| `art` | dict with `propsDictionary`, `staticProps`, `dynamicProps`, `staticCullingRanges`, `dynamicCullingRanges` ([The scenery kit](#the-scenery-kit)). |
| `events` | tuple of `(seconds, event_id)`. |
| `geometry` | the `.pw_geo` dict, or `None` for an empty one. |
| `material_set`, `obstacle_set`, `enemy_color` | written to `level.pw` and the colour sections. Scrap Basilica uses `'Castle'`, `'Castle'`, `'76505A'`. |

`song_scene` overwrites `enemy_set`, `palette_cues`, `description`, `preview_time` and `cover`, and `obstacle_set` when the level has a shell style. Leave those to it.

### What `song_scene` adds on its own

In order, after calling your builder:

1. Fails with `Chart problems` if `chart.report()` finds any. Appends the accent report (`--accents`) and the workout summary.
2. Derives the Normal and Easy charts with `chart.thinned(name, downbeat=DOWNBEATS[KEY])` and fails if either has problems.
3. **Perches.** `perches(style, chart.perches)` for every raised enemy, each placement in a static culling range. Style: `MODKIT_PERCH_STYLES[KEY]` in a mod-kit build if present, else `PERCH_STYLES[KEY]`.
4. **Floating-enemy check.** `chart.floating(placements)`: fails with `Enemies floating in mid-air` for a raised enemy with no perch and no trailing `!`.
5. **Shells.** If `SHELL_STYLES[KEY]` exists (or `MODKIT_SHELL_STYLES[KEY]` in a mod-kit build): `shells(style, chart.beat_data(), .75 if modkit else .86)`, and the obstacle set becomes `'Hidden'` (mod kit) or `OBSTACLE_SETS[KEY]`.
6. Drops culling ranges with no members.
7. **Lighting.** With `--accents` and a `FAMILIES` entry: `accent_cues`. Otherwise the baked cues if they match, otherwise `PALETTE_CUES[KEY]`. Fails on `lighting.check` problems.
8. Sets description and preview time from `BRIEFINGS`, the cover, the enemy set (`MODKIT_ENEMY_SETS.get(KEY, ENEMY_SETS[KEY])` with `--modkit`), and merges `stage.events` with `chart.events`.

It returns `(draft, stage, report_text)`; the CLI prints the report and writes the ZIP.

### The minimum for a brand-new world

The example builders start from older modules: `track_choreography.track_draft` (knows only `derezzed` and `genesis`, and refuses other recordings), `siege_choreography.emperor_draft`, and the stage functions `grid_chase`, `hotel` and `fortress`, which place scenery at fixed times of those three songs. Do not reuse them. A new builder needs only `Chart`, `Stage`, `gunkata/modelkit.py`, and optionally `terrain.street_geometry`:

```python
from dataclasses import replace

from gunkata.chartkit import Chart
from gunkata.cinematic import Stage
from gunkata.modelkit import prop
from gunkata.terrain import street_geometry

SPEED = 3.0


def demo_chart(duration):
    c = Chart(120, 0.0, duration)
    c.section('Intro', 0)
    c.phrase(8, '|L . |R . |L . _ .')
    c.section('Drop', 16)
    c.phrase(16, 's-&s+ . . . n-1 n-2 n-2^ .')
    c.event(24, 'DemoGateDrops', lead=1.0)          # appends (seconds, id) to c.events
    return c


def _demo(duration, modkit=False):
    chart = demo_chart(duration)
    phases = [('Intro', 0.0, chart.time(16)), ('Drop', chart.time(16), duration)]
    gate_z = chart.time(24) * SPEED + 10
    lamps = [placement('DemoLampPost', side * 5, 0, z) for z in range(8, int(duration * SPEED), 8) for side in (-1, 1)]
    cells = sorted({int(float(m['point'].split(',')[2])) // 16 for m in lamps})
    art = {
        'propsDictionary': [prop('DemoLampPost', lamp_post()), prop('DemoGate', gate())],
        'staticProps': [], 'dynamicProps': [],
        'staticCullingRanges': [{'range': f'{max(-1, cell - 4)},{cell + 1}',
                                 'members': [m for m in lamps if int(float(m['point'].split(',')[2])) // 16 == cell]}
                                for cell in cells],
        'dynamicCullingRanges': [{'range': f'{int(gate_z) // 16 - 4},{int(gate_z) // 16 + 3}',
                                  'members': [placement('DemoGate', 0, 0, gate_z)]}],
    }
    stage = Stage(colors={'Intro': '2A3550', 'Drop': '503A2A'}, art=art, events=(),
                  lighting={'Intro': ('1C2438', 'A8D8FF'), 'Drop': ('38261C', 'FFD0A0')})
    plan = {'duration': duration, 'phases': [{'name': n, 'start': a, 'end': b} for n, a, b in phases]}
    return chart, phases, replace(stage, geometry=street_geometry(plan, 'demo', themed=True))
```

`placement`, `lamp_post` and `gate` are the examples in the sections below. Inside the package use relative imports (`from .chartkit import Chart`), as the other modules do. `street_geometry(plan, 'demo', ...)` needs a `DISTRICTS['demo']` entry in `gunkata/terrain.py`.

Verified on the desktop only: this builder, registered as `demo` with the entries marked "yes" above plus `PERCH_STYLES`, `SHELL_STYLES` and `OBSTACLE_SETS`, went through `song_scene` (stock and `modkit=True`, all three difficulties) and `gunkata.export.build_scene` with a synthetic Ogg header (`ogg_identification_fixture` in `tests/test_export.py`), and the ZIP rendered in `tools/preview_scene.py` and passed `tools/check_sightlines.py`. It has not been played in a headset.

## The scenery kit

### Ground

`Stage.geometry` is the `.pw_geo` file: `chunkSlices` (one visible mesh per 16 m slice of the route, `id` = slice index starting at −1, vertices as `"x,y,z"` strings relative to the slice's own z) and `chunkData` (collider chunks, 36 per slice, `id` = `"cx,cy,slice"`). With `geometry=None` the exporter writes one empty slice: there is no ground mesh.

`street_geometry(plan, track, *, themed=False)` in `gunkata/terrain.py` builds both:

- `plan` needs `duration` and `phases` (dicts with `start`).
- `DISTRICTS[track]` holds one `(half width of the road, bank height, height of the distant district)` per phase, in order. Add an entry for a new key.
- `themed=True` writes only the road's cross-section (flat to the half width, a bank, ground out to 47.5 m) and a level floor collider six metres either side of centre at `ROAD_Y` (0.0). The road runs 36 m past the end of the song. `derezzed` and `genesis` have special cases in this branch; a new key gets the plain profile.
- `themed=False` also adds a skyline (`_backdrop`) and roofed passages, and needs a `PASSAGES[track]` entry too.

For your own terrain use the same helpers as `gunkata/hotel.py` (`_hotel_geometry`) and `gunkata/fortress.py` (`_terrain`): `_mesh(id)`, `_face(mesh, vertices, origin)`, `_tower(...)` in `terrain.py`.

### Props and placements

A model is one `propsDictionary` entry, `{'key': KEY, 'object': {...}}`, made by `modelkit.prop(key, root)`. A placement puts a copy in the world:

```python
def placement(key, x, y, z):
    return {'name': key, 'point': f'{x:.4g},{y:.4g},{z:.6g},0,0,0,1', 'scale': '1,1,1'}
```

`point` is position then a quaternion (x, y, z, w); for a yaw of `a` radians the quaternion is `0,sin(a/2),0,cos(a/2)` (`_placement` in `gunkata/imperium_stage.py` takes degrees and a scale).

A placement goes in `staticProps` or `dynamicProps` directly, or as a `members` entry of a culling range. The three levels put everything in culling ranges and leave the two lists empty.

### Culling ranges

`{'range': 'lo,hi', 'members': [placement, ...]}`. `lo` and `hi` are indices of 16 m slices (`floor(z / 16)`; the lowest is −1). The members exist while the player is between them, extended by the draw distance ([format.md](format.md#how-the-game-reads-a-scene)).

- **Static** (`staticCullingRanges`): props with no tween. The examples use `max(-1, cell - 4)` to `cell + 2` for perches and shells, where `cell` is the prop's own slice, and `cell - 9` for a 15 m Warhound that must be seen from far off.
- **Dynamic** (`dynamicCullingRanges`): props with a tween. A part that is culled when its event fires never moves, so the range must start before the first cue. `_awake(active)` in `gunkata/scenes.py` does it from `(placement, wake_seconds)` pairs: from two slices before the player's slice at `wake_seconds` to four slices past the prop.
- **A range with no members removes the level from the game's list.** `song_scene` drops empty ranges at the end; do not rely on that in code that calls `build_scene` directly.

### Materials

Constants at the top of `gunkata/modelkit.py`. A material is chosen by name.

| Constant | Game material | Use |
| --- | --- | --- |
| `BODY` | `(DoNotEdit)LiveMat_Props` | every solid surface in a stock build |
| `GLOW` | `(DoNotEdit)LiveMat_Glow` | lit trim, lamps, beams |
| `INVERT` | `(DoNotEdit)LiveMat_GlowInvert` | the second glow: fire, the enemy side |
| `STONE` | `(DoNotEdit)LiveMat_LevelGeoSimple` | level-geometry material |
| `ENEMY`, `ENEMY_GLOW` | `(DoNotEdit)LiveMat_Enemies`, `...EnemyGlow` | the enemies' materials |
| `PAINT_BLUE`, `_RED`, `_GOLD`, `_BONE`, `_GUNMETAL`, `_BLACK`, `_GREEN`, `_WHITE` | `(DoNotEdit)LiveMat_Paint_*` | **mod kit only.** Lit paints that keep their colour whatever the palette does |
| `FLAT_RED`, `_GOLD`, `_BLUE`, `_BONE` | `(DoNotEdit)LiveMat_Flat_*` | **mod kit only.** Unlit: they read as emissive lines |

A stock game does not have the `PAINT_*` and `FLAT_*` materials. Choose materials from the `modkit` flag in one place, as `palette(modkit, armour)` in `gunkata/imperium.py`, `GridPalette(modkit)` in `gunkata/grid_craft.py` and `Palette(modkit)` in `gunkata/hotel_dressing.py` do.

A glow beam is opaque: do not lay one across the lane or between the eye and an enemy ([charting.md](charting.md#things-that-cost-a-playtest-to-learn)).

## Models with modelkit

A model is a tree of `Node`s. Each node has a local transform, one `Shape` per material, child nodes and tweens. Triangles are flat-shaded and face outward.

```python
from gunkata.modelkit import BODY, GLOW, Node, prop


def lamp_post():
    """A post beside the lane with a lit head."""
    root = Node('DemoLampPost')
    root.shape(BODY).box((0, 2.0, 0), (.2, 4.0, .2))
    root.shape(GLOW).box((0, 4.1, 0), (.6, .2, .6))
    return root


entry = prop('DemoLampPost', lamp_post())        # the propsDictionary entry
```

`Node(name, at=(0, 0, 0), rot=None, scale=1.0)`:

| Method | Does |
| --- | --- |
| `shape(material=BODY)` | the node's `Shape` for that material (created on first use) |
| `child(name, at=(0, 0, 0), rot=None, scale=1.0)` | adds and returns a child node |
| `add(child)` | adds an existing node |
| `tween(signal, script)` | a scripted tween fired by a level event; returns the node |
| `triangle_count()` | triangles in the node and its children |
| `to_json()`, `world_triangles(...)` | used by `prop()` and by `tools/model_view.py` |

`Shape` primitives. All but `polygon` and `mirrored` also take `rot=None` and `at=(0, 0, 0)`, which turn and then move what is added; `rot` is a matrix from `euler(x=0, y=0, z=0)` (degrees). Pass every optional argument by keyword.

| Method | Makes |
| --- | --- |
| `box(center, size, taper=(1, 1), top_shift=(0, 0))` | a box; the top face can be scaled and slid in x and z |
| `tube(start, end, radius, end_radius=None, sides=8, squash=1.0)` | a cylinder or cone between two points |
| `lathe(start, end, profile, sides=8, squash=1.0)` | `(fraction along the axis, radius)` pairs revolved about a line |
| `dome(center, radii, sides=8, bands=3, sweep=180, cut=0.0)` | an ellipsoid cap about +y; `sweep=90` is a hemisphere |
| `profile(outline, low, high, axis='x', bevel=0.0)` | a 2-D outline extruded along an axis; for `'x'` the outline is `(z, y)` pairs, for `'z'` `(x, y)`, for `'y'` `(x, z)` |
| `plate(corners, thickness)` | a planar polygon thickened to both sides |
| `hull(rings, caps=True)` | rings of equal point count skinned into a solid |
| `polygon(corners, outward=None)` | one flat convex face |
| `merge(other, scale=1.0, mirror=False)` | another `Shape`'s triangles, scaled and optionally mirrored |
| `mirrored()` | appends a copy reflected across x = 0 |

Also in the module: `quaternion(matrix)`, `yaw_to(dx, dz)` (degrees of yaw that turn +z toward a direction), `IDENTITY`.

Examples to read: `gunkata/imperium.py` (`marine`, `thunderhawk`, `titan`: large articulated models and shared emblems), `gunkata/hotel_setpieces.py` (small animated props), `gunkata/perches.py` (the simplest complete models).

Render one model: `python3 tools/model_view.py BUILDER OUT.png [--module gunkata.imperium] [--views 180 135 90 0] [--pitch -12] [--size 520] [--modkit]`. `BUILDER` is a function in the module that returns a `Node` and takes no required arguments (`--modkit` calls it with `modkit=True`). It prints the triangle count. Example: `python3 tools/model_view.py titan out.png --views 30 150 --pitch 8`. Functions that return `prop(...)` cannot be rendered this way, so write the `Node` builder separately.

## Set pieces with tweens and events

```python
def gate(signal='DemoGateDrops'):
    """Two posts, and a bar that rests 30 m up and drops to 2.6 m when `signal` fires."""
    root = Node('DemoGate')
    for x in (-4, 4):
        root.shape(BODY).box((x, 2.0, 0), (.4, 4.0, .4))
    rest, down = (0, 30, 0), (0, 2.6, 0)
    bar = root.child('DemoGateBar', at=rest)
    bar.shape(GLOW).box((0, 0, 0), (8.0, .3, .3))
    bar.tween(signal, [('T', rest, down, .4), ('W', 2.0), ('T', down, rest, .4)])
    return root
```

- **Script.** A list of steps that run one after another on that node: `('T' | 'R' | 'S', start, end, seconds)` for local position, local Euler degrees and scale, or `('W', seconds)` to wait. Nothing is applied until the event fires, so build the node at the first step's start value. Keep each rotation step under 180°. Two motions at once need two nodes (parent and child).
- **Names.** The script addresses its node by name, so give every tweened node a name of its own. The examples also give each placed occurrence its own model key and event id (`GridLightCycle3`, `GunkataGridLightCycle3`), because of the next rule.
- **One receiver per firing.** Each firing of an event goes to a single listening node, which then stops listening. The exporter counts the receivers of each event over all placed copies (`_receiver_counts` in `gunkata/export.py`) and writes the event that many times on consecutive samples. List each event once.
- **Firing.** `c.event(beat, name, lead=0.0)` or `c.event_at(seconds, name)` on the chart, or `(seconds, name)` in `Stage.events`; `song_scene` merges the two. The example charts also carry plain attributes (`c.stunts`, `c.pods`, `c.lifts`, `c.arrivals`, `c.life`): dicts and lists of times that the set-piece modules read. They are a convention of those charts, not part of `Chart`.
- **Return convention.** Every set-piece function in the examples returns `(models, active, events)`: `propsDictionary` entries, `(placement, wake_seconds)` pairs for `_awake`, and `(seconds, event_id)` pairs. Wake a prop one to eight seconds before its cue.
- **Rest a moving prop off-stage.** It is visible from the moment its range wakes. Park it far to the side or shrink it to nothing, jump it in with a first step of 0.01 s and send it back in the last.
- **A prop the player dodges** hides one of the game's obstacles, which is what collides: see [charting.md](charting.md#things-that-cost-a-playtest-to-learn) and [Obstacle shells](#obstacle-shells).

| World | Function | Stages |
| --- | --- | --- |
| Grid | `grid_setpieces.light_cycles(passes, modkit)` | cycles that overtake from behind; `_cycle` rests 90 m to the side and tweens `away → start → end → away` |
| Grid | `grid_craft.grid_craft(times, modkit)` | gunships, barges, drones, sentinels (`_overtake` moves a node past the player along waypoints), `_ribbon` (a duck built round a rising bar), `_derez_wall` |
| Grid | `grid_arrivals.bolts`, `core_blast`; `grid_life.causeways`, `flights`, `searchlights` | the carrier's fire and last hit; traffic and aircraft in the middle distance |
| Hotel | `hotel_setpieces.setpieces(...)` | `_limo`, `_chandelier` (hides a rising pillar), `_blast`, plus lifts and skylights |
| Hotel | `hotel_stunts.stunt_pieces(stunts, modkit)`; `hotel_plan(chart, ...)` | van, motorbike, breach, aquarium, sprinklers, trolley; `hotel_plan` derives every z from the chart's own times |
| Hotel | `hotel_boss.heli_strafe`, `strafe_glass`, `burst` | the helicopter passage: one prop for the whole flight, windows shot out in turn |
| Basilica | `imperium_stage.imperium(modkit)` | `hawk_prop`, `strider_prop`, `gate_titan_prop` (`_boss`: stomp, hull slam, death), `barrage_prop`; `_fire` and `_gunfire` give one recoil, flash and tracer per shot |
| Basilica | `imperium_events.imperium_events(chart, modkit)` | drop pods, bunkers, `tracer_volley`, `flank_bursts`, `hawk_pass` |

`gunkata/hotel_dressing.py` is the example of static dressing at scale: `Dresser.put` refuses any prop in the lane, in a column an enemy runs down, or between the eye and an enemy.

## Enemies arriving through events

The enemy itself is an ordinary chart entry. Write it as a pop-in (`'bs'`, or `:drop` from above), record where and when it appears, and stage a prop there. A pop-in at Middle range appears `c.pop_lead` beats early at z = `c.time(beat - c.pop_lead) * 3 + 12`.

| World | Chart helper (in the chart function) | Prop |
| --- | --- | --- |
| Grid | `pod(beat, col, ...)` fills `c.pods` | `grid_arrivals.pods`: a pod of light lands, or hovers over a `:drop` enemy |
| Grid | none: every raised pop-in, from `grid_arrivals.spots(chart.beat_data())` | `grid_arrivals.rez_beams`: a column of light 0.55 m behind the figure, 0.5 s before it |
| Grid | `c.arrivals['lift']` | `grid_arrivals.lift_deck`: a deck rises under three perches |
| Hotel | `lift(beat, side, kind)` fills `c.lifts` | `hotel_setpieces._lift`: doors part in the side wall |
| Hotel | `door(beat, side)`, `service_door(beat, side)` fill `c.doors`, `c.service_doors` | `hotel_stunts._room_door` (guest rooms); the service doorways are static bays (`_service_bay` in `hotel_dressing.py`) |
| Hotel | `skylight(beat, tokens)` fills `c.skylights` | `hotel_setpieces._skylight`: a roof light bursts over `:drop` enemies |
| Basilica | `pod(beat, col, kind)` fills `c.pods` | `imperium_events.drop_pod`: falls, lands, doors open |
| Basilica | `bunker(beat, side, kind)` fills `c.bunkers` | `imperium_events.bunker`: a blast door drops |

An arrival effect stands behind the figure, never around it, or the sightline check reports the enemy hidden. For a runner, put the prop where the run starts: five metres out to the side, a second and a quarter before the cue. Do not stand anyone on scenery that moves.

## Fog and distance

All of this is from [charting.md](charting.md#things-that-cost-a-playtest-to-learn) and the comment at `FOG_DISTANCE = 17.0` in `tools/preview_scene.py`, which is a curve fitted to playtest reports, not a value read from the game.

- Anything much past 15 m is lost. A ship landing 15 to 20 m out went unseen; a walker at 30 m was barely visible.
- Stage set pieces within about 14 m of the player. Bring them in from behind or beside, not from the distance. Something that overtakes at 6 m/s relative to the player is in view for five seconds; a head-on pass is a blink.
- A finale that happens beyond the fog needs its last beat inside it (the Grid's core blast opens 17 m ahead of the player, on the line to a carrier 37 m off).
- Walls more than 9 m from the lane are not seen. Line the route with bays that repeat every 6 to 8 m and furnish the strips the chart leaves free.
- Columns are 3 m apart: check that ±2 is inside your scenery, and keep ±3 for open ground. In a corridor build the chart with `Chart(..., side_entry=False)`.
- A prop on an obstacle that cannot rise is in place four seconds or more before the player arrives.

## Obstacle shells

`gunkata/obstacle_shells.py` stands a themed model round each of the game's ordinary pillars and bars.

- `STYLES = ('grid', 'hotel', 'basilica')`; `'basilica'` uses mod-kit paints.
- `shells(style, beat_data, wide=WIDE)` returns `(models, placements)`, one placement per entry of each row's `obstacles` at z = `time * 3 + 0.5`. Rising obstacles (`~`, `Chart.rising`) are not covered: the prop built round each is their shell.
- Sizes: the pillar collider is 0.75 m wide and the Rocks boulder 0.84 m, so the stock shell is `WIDE = 0.86` and the mod-kit shell exactly 0.75. Bar undersides are `UNDERSIDE = {'LimboShort': 1.375, 'LimboTall': 1.525}`. Pillar centres are in `CENTRES`. Nothing drawn round an obstacle may be wider than it has to be, and never lower than a bar's underside.
- `basilica_piers(kind='LimboShort')`: the two end posts alone, for a mod-kit bar that rises unseen inside a prop that is only a beam.

**Why Rocks and Hidden.** A prop the player dodges needs an obstacle that stays buried until the last half second. Only the Rocks set's pillars and bars do that ([format.md](format.md#how-the-game-reads-a-scene)), and Rocks obstacles are boulders, so a level that wants rising obstacles sets `OBSTACLE_SETS[KEY] = 'Rocks'` and a shell style to hide every ordinary boulder. The mod kit's `Hidden` set is Rocks with its renderers off: it collides and rises but draws nothing, so the shell is exactly the collider. Scrap Basilica's stock build has no shell style and keeps the Castle set's stone, which cannot rise: its props are down early.

**Adding a style.** Add the name to `STYLES`, and branch on it in `_pillar(style, WIDE)` and `_bar(style, kind)` (or return your own model from them as `_basilica_pillar` and `_basilica_bar` do). Keep the pillar `wide` across, the bar's posts and underside where the existing styles have them, and a lit edge on the lip the player ducks under. Then set `SHELL_STYLES[KEY]`.

## Perches

`gunkata/perches.py` gives every raised enemy something to stand on. The `^`, `^^` and `!` notation is in [charting.md](charting.md#phrase-notation).

- `STYLES = ('grid', 'hotel', 'basilica', 'reliquary')`; `'reliquary'` uses mod-kit paints.
- `perches(style, positions)` returns `(models, placements)` for `(x, y, z)` positions (`chart.perches`). One model per `(reach, height)`; positions that round to the same 0.1 m are placed once.
- A perch is a bare deck with a thin pole behind the figure: a rail or a box hides the enemy from below. Within 2.4 m of the lane's centre the pole is carried out to x = ±3.5 on an arm (`reach`), so nothing stands on the rail.

**Adding a style.** Add the name to `STYLES` and a branch in `_perch(style, height, reach=0.0)`. The deck top is at y = 0 of the model (the enemy's feet); everything else hangs below it. Then set `PERCH_STYLES[KEY]`.

## Lighting families

`gunkata/lighting.py` turns an accent map (`tools/listen.py --json`) and a `Family` into colour cues `(start, end, main, fog, glow, fade, enemy)`. The rules (dim while the kick is out, bright on its return, one bar of accent on the biggest hit, pulses) are in [charting.md](charting.md#lighting-that-follows-the-music).

```python
from gunkata.lighting import Family, Look

family = Family(acts=((0.0, Look('2A3550', '1C2438', 'A8D8FF')), (8.0, Look('503A2A', '38261C', 'FFD0A0'))),
                accent=Look('5A1622', '4A1A2A', 'FF6A4A'), peak=8.0)
```

- `Look(main, fog, glow)`: three `RRGGBB` strings.
- `Family(acts, accent, enemy='000000', hot_enemy=None, hot=None, hot_mix=.5, peak=None, hits=(), pulses=True)`. `acts` are `(start_seconds, Look)` in order, the first at 0. `accent` is a colour the level uses nowhere else. `peak` is the second of the biggest hit; `hits` are other moments that snap bright; `hot` is a look the bright cues lean toward.
- `accent_cues(accents, family, duration, *, max_cues=MAX_CUES)`: `accents` is the map or its path.
- `check(cues, duration)` returns problem lines: more than `MAX_CUES` (44), a cue under `MIN_CUE` (0.5 s), cues out of order, a fade longer than its cue, an enemy colour too close to main or fog.
- Budget: at most 44 cues, none under half a second. Forty cues in one song and a per-cue enemy colour are not yet confirmed in a headset ([format.md](format.md#how-the-game-reads-a-scene)).

Accent maps derive from the recordings and are not in the repository, so cues are baked: `python3 -m gunkata.lighting KEY=map.json [KEY2=map2.json ...]` writes `gunkata/data/lighting.json` (`bake`), and a build without `--accents` uses the baked cues when their family fingerprint and duration (within 0.25 s) match (`baked`).

**What a `FAMILIES` entry obliges.** `test_baked_cues_match_the_families_and_are_fit_to_export` in `tests/test_lighting.py` runs over every key in `FAMILIES`. For each it requires:

1. baked cues whose fingerprint matches the family as it is now: re-bake after every change to the `Family`;
2. `check` passes on them;
3. more baked cues than `PALETTE_CUES[KEY]` holds, so `PALETTE_CUES[KEY]` must exist;
4. `family.peak` set, and exactly one cue in `accent.main`, starting at `peak` with fade 0.

So: add the `Family` with `peak`, add `PALETTE_CUES[KEY]`, make the accent map, bake, commit `gunkata/data/lighting.json` (it holds colours and times, no audio). A level with no `FAMILIES` entry skips all of this and plays its hand-written `PALETTE_CUES`, even with `--accents`.

## Enemy sets

`ENEMY_SETS[KEY]` is written to `level.pw` as `enemySet`. Enemy models come only from the game's sets.

- Used here: `Robots` (Grid), `Normal` (hotel), `Fantasy` (Basilica: knights, shield maidens and demons; `gunkata/scenes.py` notes it is known to load in a custom scene on Quest).
- The game's eight sets, as `STOCK_SETS` in `modkit/kit/pw_marine.py` lists them: `Normal`, `Robots`, `Outlaws`, `Targets`, `TheWayHome`, `Majesty`, `Skeletons`, `Fantasy`. What each looks like, and whether the five not used here load in a custom scene, is not documented in this repository.
- Mod kit: `Marines` (a copy of `Normal`) and `Programs` (a copy of `Robots`). Set `MODKIT_ENEMY_SETS[KEY]` and build with `--modkit`. Such a level only plays on a game patched with the kit; `tools/share_level.py` lists `enemySet:Marines` or `enemySet:Programs` in its `requires`, with `obstacleSet:Hidden`, `materials:Paint` and `materials:Flat` when the level uses them ([sharing.md](sharing.md)).

Enemy types the chart can write (`KINDS` in `gunkata/chartkit.py`) map to slots of a set: 0 Normal, 1 Tough, 2 Heavy, 3 FlyingBomb, 4 Minigun Turret, 5 Shield, 6 Boss, 7 Normal Turret, 8 Mounted, 9 Trap.

### Adding a mod-kit enemy set

The kit patches the player's own original game file and is pinned to 1.6.0.2: `build` refuses any other file ([modkit/README.md](../modkit/README.md)). Nothing below can be done or checked without that file, and none of it was run for this document. This is the map of what the two existing sets touch:

1. `modkit/kit/pw_marine.py`
   - `NEW_SETS`: add `('YourSet', 'StockSetItCopies')`.
   - `MODELS`: one dict per slot you re-make, with `set='YourSet'`, `slot`, and the identifiers of the stock prefab it clones (`live`, `rag`, `src_mesh`, `rag_mesh`, `objects`), its new names, `gun`, `scale` and `main` colour. The identifiers are object IDs in the 1.6.0.2 game data. Reuse the ones the existing entries for the same stock prefab carry; new ones have to be read from the game file.
   - `SLOTS_LEFT_STOCK['YourSet']`: the slots left on the stock prefab. The build asserts that re-made and left-stock slots together are exactly 0 to 9.
   - `model_parts(key, J)`: route your model keys to geometry builders. Builders (`marine_parts`, `program_parts`, and `program_tier`, `bit_parts`, `cycle_parts`, `TURRETS` in `modkit/kit/pw_models.py`) return triangles per bone, keyed by geometry names that `COLOUR_SLOT` and `LEGACY_SUB` map to materials (`ENEMY_PAINTS`, `ENEMY_GLOWS`). A skinned model with its gun is limited to `MAX_TRIS` (3000).
2. `modkit/kit/pw_fx.py`: `SPECS` (projectiles and muzzle flash), `FX_BUILDERS` (death) and `fx_steps`, which names both sets explicitly.
3. Geometry is built from `modkit/kit/pinned_models/` (`imperium.py`, `modelkit.py`), frozen copies of the level code. The kit never imports `gunkata`. If your models need new shared code there, follow `modkit/kit/pinned_models/__init__.py`: copy the files over keeping the header, bump `KIT_VERSION` in `modkit/gunkata_modkit.py`, and record the new `pinned_models_sha256`.
4. `modkit/gunkata_modkit.py` `describe_build`: the `enemy_sets` names and `enemySet:` features are written out by hand. Bump `KIT_VERSION`.
5. Build with and without `--gun-entry`, run `verify`, and record in `modkit/known_builds.json`: `kit_features`, a new entry under `files` for each build, and both hashes under `reference_builds`. Every kit change moves these hashes.
6. Names elsewhere: `MODKIT_ENEMY_SETS` in `tools/share_level.py`, the `requires` table in `docs/sharing.md`, the labels in `app/ui/view.js`, `FEATURES` in `app/core/tests/fake_patcher.py`, the table in `modkit/README.md`.
7. `python3 -m unittest discover -s modkit -p 'test_*.py'`. With `GUNKATA_ORIGINAL_OBB` set to the original game file it also builds and compares the default build's hash.
8. `MODKIT_ENEMY_SETS[KEY] = 'YourSet'` in `gunkata/scenes.py`.

Not verified here: whether steps 1 and 2 are complete for a third set. `pw_marine.py` and `pw_fx.py` assert the structures they parse, so a missed table stops the build; a wrong object ID may not. Per [modkit/README.md](../modkit/README.md), an earlier build of the kit (enemy sets and effects) was played in a headset and the latest additions were not.

## Checking a world on the desktop

Desktop checks prove a scene is well formed. Only a headset run shows whether it plays well. Say which you have done.

| Command | Output |
| --- | --- |
| `python3 tools/model_view.py BUILDER OUT.png --module gunkata.yourmodule` | one model from several angles, and its triangle count |
| `python3 tools/preview_scene.py SCENE.zip OUT.png --encounters --times 54 55 56 57` | a contact sheet, one frame per time, from the player's position. With `--encounters`: the game's own obstacles as red boxes at collider size, enemies as amber figures from the moment they appear, fog at about 17 m. Without it the game's pillars and bars are not drawn |
| add `--clip OUT.mp4 --clip-range START STOP [--fps 10]` | a moving clip (needs `ffmpeg`); the two options go together |
| add `--motion-event EVENT_ID` | four frames around that event: 1 s before, and 0.5, 1.5 and 3 s after |
| `python3 tools/check_sightlines.py SCENE.zip --lean 0.4` | one summary line per scene, then one line per enemy that is not clear: `blocked via <prop>` or `no surface at feet`. `visible with left or right lean` means the lean uncovers it |

Both scene tools take `--difficulty Easy|Normal|Hard`. `preview_scene.py` refuses to overwrite without `--overwrite`.

What to look for in the frames ([charting.md](charting.md#method), step 9): pick times a second before each event. Red showing outside a shell, a prop wider than the red inside it, an enemy you cannot find, a set piece already grey with fog, or a moving prop parked in the lane before its cue is a defect. Frames a second after each event show what is left lying in the lane.

Then `python3 -m unittest discover -s tests`, and read the density report the build prints.

## The three example levels

| | Grid Pursuit (`derezzed`) | Hotel After Hours (`genesis`) | Scrap Basilica (`emperor`) |
| --- | --- | --- | --- |
| Theme modules | `grid_chase.py`, `terrain.py` | `hotel.py`, `hotel_dressing.py`, `terrain.py` | `fortress.py`, `basilica_*.py`, `imperium.py` (models) |
| Set-piece modules | `grid_setpieces.py`, `grid_craft.py`, `grid_arrivals.py`, `grid_life.py`, `grid_finale.py` | `hotel_setpieces.py`, `hotel_stunts.py`, `hotel_boss.py` | `imperium_stage.py`, `imperium_events.py`, `siege_setpieces.py` |
| Shell style | `grid` | `hotel` | none in the stock build; `basilica` with `--modkit` |
| Obstacle set | `Rocks`; `Hidden` with `--modkit` | `Rocks`; `Hidden` with `--modkit` | `Castle`; `Hidden` with `--modkit` |
| Perch style | `grid` | `hotel` | `basilica`; `reliquary` with `--modkit` |
| Stock enemy set | `Robots` | `Normal` | `Fantasy` |
| Mod-kit enemy set | `Programs` | none (stays `Normal`) | `Marines` |
| Lighting family | four acts of cyan and blue; red accent; enemies black, red while bright | six acts: lobby gold, club magenta and violet, cold white-green corridors, sodium orange garage; white accent | four acts of ash grey and bone; a furnace `hot` look; blood-red accent; seven named `hits` |
