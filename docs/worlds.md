# Building a themed world

How to add a level under a new key and give it its own scenery, set pieces, shells, perches, lighting and enemy set. The three levels in `gunkata/scenes.py` are the worked examples. Charting is in [charting.md](charting.md). What the game's loader does with each field is in the last section of format.md, [How the game reads a scene](format.md#how-the-game-reads-a-scene): read that section; the rest of that file is older notes.

Units everywhere: metres and seconds. The player travels along +z at 3 m/s, so the player's z at time `t` is `3 * t`. x is across the lane (columns are 3 m apart), y is up (rows are 4 m apart), the floor is y = 0.

## Adding a level: scaffold it

```sh
python3 -m gunkata new-level KEY --title "Song" --artist "Artist" [--world "World name"] [--bpm 120] [--offset 0.17] [--description "One sentence."]
```

`KEY` is the short name you will pass to `--track`: lower-case letters, digits and underscores. The command writes two files and edits nothing else:

| File | Holds |
| --- | --- |
| `gunkata/levels/KEY.py` | `KEY_chart(duration)` (a two-phrase stub), `FAMILY` (the lighting family), `lamp_post()` (one model), `build(duration, modkit=False)` (a road and a row of lamp posts), and `LEVEL = Level(...)`, the registration |
| `tests/test_level_KEY.py` | a test that builds the level at all three difficulties, as the Gunkata (mod-kit) build and as the stock-game one |

The title becomes `Song - World name` (or `Song`); the level's own version is `version` in its `LEVEL`, `1.0.0` to start with. The level builds at once:

```sh
python3 -m gunkata cinematic "local-scenes/Song - World name.zip" --track KEY --audio "song.mp3"
python3 -m unittest discover -s tests -p test_level_KEY.py
```

That command builds the Gunkata (mod-kit) version, which is the default and the only kind the desktop app and the public index carry; `--stock` builds the stock-game version, with ` (stock)` after the title. A scaffolded level uses nothing of the kit yet, so both builds of it are stock-game levels until its world uses a shell style, a kit enemy set or the kit's materials.

Then replace the chart, the colours and the world in that one module. Every module in `gunkata/levels/` that defines `LEVEL` is registered when `gunkata.scenes` or `gunkata.productions` is imported (`install()` in `gunkata/levels/__init__.py`). To remove a level, delete its two files.

Verified on the desktop only: a scaffolded level built from the command line (the default build, `--stock`, with and without `--accents`), its test passed, and the ZIP rendered in `tools/preview_scene.py`. `tests/test_levels.py` repeats the scaffold and the build in a temporary copy of the package. No scaffolded level has been played in a headset.

### What `LEVEL` registers

`Level` is a dataclass in `gunkata/levels/__init__.py`. Only the first four fields are required.

| Field | Meaning | Default |
| --- | --- | --- |
| `key`, `title`, `artist` | the `--track` name; the level's name and artist in the game | required |
| `builder` | `build(duration, modkit=False)` returning `(chart, phases, stage)`, below | required |
| `enemy_set` | a stock enemy set ([Enemy sets](#enemy-sets)) | `'Normal'` |
| `downbeat` | beat index of any bar line of the chart (`Chart.thinned` keeps downbeats longest) | `0` |
| `briefing` | `(preview_seconds, description)`; the seconds must be a whole number ([format.md](format.md#how-the-game-reads-a-scene), "The level list") | `(0, '')` |
| `footholds` | a foothold style (`'masonry'`, `'scaffold'`, `'timber'`, `'rock'`, `'crates'`, `'neon'`) or `footholds.Footholds(style, ...)`: the build stands every raised enemy on architecture it makes, opens enemy paths through the level's repeated scenery and gives enemies doorways ([layout.md](layout.md#footholds-and-carving-the-builder-does-it)). A scaffolded level has `'masonry'` | none |
| `perch_style` | a style in `gunkata/perches.py`; needed as soon as the chart has one raised enemy, unless `footholds` is set | none |
| `shell_style` | a style in `gunkata/obstacle_shells.py`; the obstacle set becomes `'Rocks'` ([Obstacle shells](#obstacle-shells)) | none |
| `family` | a `Family` for lighting from the music ([Lighting families](#lighting-families)) | none |
| `palette_cues` | hand-written cues `(start, end, main, fog, glow, fade)`: the fallback | `()` |
| `districts` | for `terrain.street_geometry`: one `(half width of the road, bank height, skyline height)` per phase | none |
| `modkit_enemy_set`, `modkit_shell_style`, `modkit_perch_style` | what the default (Gunkata, mod-kit) build uses instead; a `--stock` build keeps the plain ones | none |
| `ends` | seconds: the level stops here, before the recording does. The build cuts the song there with a 1.2 s fade (`cut_short` in `gunkata/audio.py`) and an installed shared copy is cut to the same length ([Ending the level](#ending-the-level)) | `0`: the whole recording |
| `version` | the level's own version, three numbers; raise it when a released level is revised. It is not part of the title | `'1.0.0'` |
| `packs` | asset packs the default build needs: a pack folder relative to `gunkata/levels/` (`'KEY/packs/yourname.packname'`) or a built-in pack's id. The kit's own `Marines` and `Programs` need no entry. The pack that provides `modkit_enemy_set` must be listed ([A level's own enemy set](#a-levels-own-enemy-set)) | `()` |

`build` returns:

- `chart`: the Hard chart ([charting.md](charting.md)). Its `report()` must list no problems.
- `phases`: `[(name, start_seconds, end_seconds), ...]` from 0 to the end. They are the colour sections of the scene. They are not the chart's `section()` marks, which only label the report. `lighting.family_phases(FAMILY, duration)` makes one per act of the family.
- `stage`: a `Stage` (`gunkata/cinematic.py`), below.

Helpers in `gunkata/levels/__init__.py` for the builder: `placement(key, x, y, z, yaw=0.0, scale=1.0)` (yaw in degrees), `static_ranges(placements)` (one static culling range per 16 m slice) and `awake(active)` (dynamic ranges from `(placement, wake_seconds)` pairs). See [Culling ranges](#culling-ranges).

### Where the three example levels are registered

The examples predate `gunkata/levels/` and are written straight into the registries the scaffold fills for you. You do not need these to add a level; they are here so the examples can be read.

| Registry | Entry | `Level` field |
| --- | --- | --- |
| `gunkata/scenes.py` `SONGS` | `(title, artist)` | `title`, `artist` |
| `scenes.py` `VERSIONS` | the level's own version, e.g. `'1.0.0'` | `version` |
| `scenes.py` `BUILDERS` | the builder function (`_derezzed`, `_genesis`, `_emperor`) | `builder` |
| `scenes.py` `ENEMY_SETS`, `DOWNBEATS`, `PERCH_STYLES` | | `enemy_set`, `downbeat`, `perch_style` |
| `scenes.py` `SHELL_STYLES` and `OBSTACLE_SETS` | shell style, and `'Rocks'`; always together | `shell_style` |
| `scenes.py` `MODKIT_ENEMY_SETS`, `MODKIT_SHELL_STYLES`, `MODKIT_PERCH_STYLES` | | `modkit_*` |
| `gunkata/productions.py` `BRIEFINGS`, `PALETTE_CUES`, `FAMILIES` | | `briefing`, `palette_cues`, `family` |
| `gunkata/terrain.py` `DISTRICTS` | | `districts` |

`gunkata/productions.py` also holds an older `SONGS` and `song_scene` from before the charts were rewritten. `tools/check_contacts.py` and `tools/review_choreography.py` import that older pair: they know only the three examples as they were then and cannot see a new level. `tools/compare_charts.py` compares two built ZIPs and `tools/target_pose.py` is a module the other tools import. None of the four is a step of the workflow in `CLAUDE.md`.

### The cover

The game shows `cover.png` from the ZIP: a 180 × 320 RGB PNG.

- **No file needed for the first build.** When `gunkata/covers/KEY.png` does not exist, the build makes a default cover: the title under the Gunkata mark (`branding/logo/mark.svg`), in the main, fog and glow colours of the level's first phase. The build report says so on a line starting `cover:`. Without Pillow or without the branding file it falls back to the plain poster `_cover()` in `gunkata/export.py`.
- **From a frame of the level:** `python3 tools/make_cover.py KEY --frame "local-scenes/Name.zip" --time 54` renders the built level at that second with the desktop simulator, crops an upright 9:16 window from the 16:9 frame and writes `gunkata/covers/KEY.png`. `--pan 0..1` slides the window across the frame (0.5 is the centre), `--markers` keeps the red obstacle boxes and amber enemy figures, `-o FILE` writes elsewhere, `--overwrite` replaces a file. The next build uses the file.
- **The default cover as a file:** `python3 tools/make_cover.py KEY`.
- The frame is the simulator's picture, not the game's.
- **A poster in the game's house style** (how every level here now has its cover): `python3 tools/make_poster.py KEY`, below.

#### Posters

The game's own level posters share one house style, and a level's cover should look as if it belongs in that list. In our words:

- **The picture fills the top two thirds**, full bleed, no frame or margin. One hero shape (a figure, a vehicle, a creature, one iconic object) on a strong vertical or a hard diagonal, drawn as a flat dark silhouette with at most a lit rim; behind it two or three receding planes of scenery, each one flat tone, lighter into the haze.
- **Two or three colours over one strong gradient**, plus black, a different colour key for every level (take it from the level's lighting family). Halftone dots in the gradient and the shadows, bloom on the lights, sparks or dust, then grain, light print wear and a soft vignette.
- **The lower third is lettering.** The artist in small spaced capitals; the title huge, 70 to 95 % of the width, in one or two lines, in lettering chosen for the song (chrome, engraved metal, heavy outlined capitals, neon script, tall condensed capitals, glitched type), never a plain text face, set large enough to read at list size.
- **Tiny credits at the foot**: condensed tall capitals in a muted tint ("Gunkata presents a custom level for Pistol Whip", the song, the places of the level, "No music included") with the Gunkata mark. No logos of the game's studio, any label, or anyone else.

```sh
python3 tools/make_poster.py KEY                         # the master: local-scenes/posters/KEY.png (1152 x 2048)
python3 tools/make_poster.py KEY --cover                 # and gunkata/covers/KEY.png (180 x 320), as make_cover.py --image does
python3 tools/make_poster.py KEY --check                 # how far a fresh render is from the installed cover; writes nothing
python3 tools/make_poster.py KEY --hero gunkata.levels.KEY:hero_builder --layer gunkata.levels.KEY:tower@-12,0,40,30,1.5 \
    --enemies --lettering neon --title "Song - World" --artist "Artist"
```

- **A level with a recipe** (`gunkata/poster/recipes/KEY.py`, a function `poster(ctx)`) is drawn by it: the nine levels here each have one, composed by hand from their own models, and each rebuilds its installed cover exactly on a machine with the same fonts. Three of them (`derezzed`, `genesis`, `emperor`) take some props, posed, from the built level: give `--scene "local-scenes/Name.zip"` (or have it at its usual name); without it those props are left out with a note.
- **Any other level gets the generic poster** (`gunkata/poster/generic.py`): `--hero MODULE:FUNC` (a function returning a modelkit `Node`, modelled facing +z) near the camera, `--layer MODULE:FUNC[@x,y,z,yaw,scale]` shapes in the haze behind it, `--enemies` the level's own pack tiers in a rank, all over a gradient from the first act of its `FAMILY` and its accent; title and artist from its `LEVEL`. `--lettering` is one of `chrome` (default), `metal`, `outline`, `neon`, `tall`, `glitch`. For a cover the level is proud of, copy a recipe and compose it: pick the one set piece the level is remembered by as the hero.
- **Fonts** are found on the computer at run time (folders in `GUNKATA_FONTS`, then the usual system and user font folders); none is in the repository. The recipes name free fonts under the SIL Open Font Licence (Bebas Neue, Barlow Condensed, Bowlby One SC, Orbitron, Xolonium, Cinzel, Playfair Display, Abril Fatface, Dancing Script, Source Code Pro, Noto Sans JP; `rapture` uses Futura from macOS, else Jost). A missing face is replaced by the next in its list, or by Pillow's own, and the tool says which: the poster then differs from the installed cover.
- The game shows the whole cover in its list at about 90 × 160. The desktop app and the public index show it whole too, at 9:16, on a wall of posters (about 170 to 200 px wide) and larger on a level's page; a shared level that carries `poster.jpg` (docs/sharing.md) is shown from that instead, so it stays sharp. Keep the hero and the title readable at that size, and look at the master yourself before sending it to the person: like every look, the poster is theirs to approve.
- It is a desk render of our own models. Never trace, copy or sample the game's poster art.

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
3. **Footholds and carving** (only with `footholds` set, [layout.md](layout.md#footholds-and-carving-the-builder-does-it)). `footholds.apply` stands every raised spot on existing structure, a ledge, a bridge or a support of the style (a pad only as the last resort), moves each spot it carries from `chart.perches` to `chart.on_scenery`, opens paths and sight lines through the level's repeated props, adds entrances, and prints one `footholds (...)` line with the counts, then a line for each bare pad and each path left for the author.
4. **Perches.** `perches(style, chart.perches)` for every raised enemy still on the list, each placement in a static culling range. Style: `MODKIT_PERCH_STYLES[KEY]` in a mod-kit build if present, else `PERCH_STYLES[KEY]`.
5. **Floating-enemy check.** `chart.floating(placements)`: fails with `Enemies floating in mid-air` for a raised enemy with no perch and no trailing `!`.
6. **Shells.** If `SHELL_STYLES[KEY]` exists (or `MODKIT_SHELL_STYLES[KEY]` in a mod-kit build): `shells(style, chart.beat_data(), .75 if modkit else .86)`, and the obstacle set becomes `'Hidden'` (mod kit) or `OBSTACLE_SETS[KEY]`.
7. Drops culling ranges with no members.
8. **Lighting.** With `--accents` and a `FAMILIES` entry: `accent_cues`. Otherwise the baked cues if they match, otherwise `PALETTE_CUES[KEY]`. Fails on `lighting.check` problems.
9. Sets description and preview time from `BRIEFINGS`, the cover ([The cover](#the-cover)), the enemy set (`MODKIT_ENEMY_SETS.get(KEY, ENEMY_SETS[KEY])` unless `--stock`), and merges `stage.events` with `chart.events`.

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

`placement`, `lamp_post` and `gate` are the examples in the sections below (`gunkata.levels.placement` is the same function with a yaw and a scale). Inside the package use relative imports (`from ..chartkit import Chart` in a module of `gunkata/levels/`). `street_geometry(plan, 'demo', ...)` needs districts for `demo`: `districts=` in the `Level`, one tuple per phase. With too few it stops with `DISTRICTS['demo'] has 1 entries and the level has 2 phases`.

The scaffold writes this same shape with one phase and no set piece. Verified on the desktop only: this builder, registered as `demo` with a perch style and a shell style, went through `song_scene` (stock and `modkit=True`, all three difficulties) and `gunkata.export.build_scene` with a synthetic Ogg header (`ogg_identification_fixture` in `tests/test_export.py`), and the ZIP rendered in `tools/preview_scene.py` and passed `tools/check_sightlines.py`. It has not been played in a headset.

## A theme is a journey

[layout.md](layout.md) measures how the built-in levels build their places and stage enemies in them (ledges, bridges, doorways, corridors, gates round obstacles) and says how to build each; `tools/check_staging.py` checks a built level against it.

A level approved from a table of metrics (density, flow, sightlines all in range) came back from its first headset run as "barren" and "doesn't feel like the theme". One corridor with themed textures is not a theme. Before modelling, write the level down as a route through distinct places, one for each section or two of the song (a beach, a canyon, a bridge, a hangar, the ship home), each with its own ground, its own scenery and at least one set piece the player would recognise from its outline alone: a vehicle, a ship overhead, a gate, a creature. Change the place where the music changes. Then check each place in the simulator at the second the player enters it: if two frames from different sections could be swapped without anyone noticing, the places are not distinct yet. `gunkata/levels/halo_places.py` is a worked example of a level built as a route of places.

## Working from a reference

An assistant cannot see the headset, and a model built from a description alone misses what makes the thing recognisable: a gun modelled from words was "lacklustre" in the hand. For anything modelled after something real or a known design (a vehicle, a creature, a gun, a building):

1. **Get a reference picture** from the person. Ask for it at the start, with the theme (CLAUDE.md, step 0).
2. **List its parts**, the outline first (what the silhouette is at a glance), then the proportions as numbers: length to height, where the widest point is, how big the cockpit or head is against the body.
3. **Render your model beside it at the same angle** (`tools/model_view.py`; for a gun `modkit/tools/preview_gun.py`) and compare the outline before any detail.
4. **Send the render to the person before building the level.** A round of changes on a desk render took minutes; a round through a headset install took an hour.

Desk metrics prove a level is well formed; whether it looks like its theme is for the person to say, from renders first and from the headset after.

## The scenery kit

### Ground

`Stage.geometry` is the `.pw_geo` file: `chunkSlices` (one visible mesh per 16 m slice of the route, `id` = slice index starting at −1, vertices as `"x,y,z"` strings relative to the slice's own z) and `chunkData` (collider chunks, 36 per slice, `id` = `"cx,cy,slice"`). With `geometry=None` the exporter writes one empty slice: there is no ground mesh.

`street_geometry(plan, track, *, themed=False)` in `gunkata/terrain.py` builds both:

- `plan` needs `duration` and `phases` (dicts with `start`).
- `DISTRICTS[track]` holds one `(half width of the road, bank height, height of the distant district)` per phase, in order. For your level give them as `districts=` in its `Level`. A missing entry, or fewer entries than phases, stops the build with a message that says so.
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
- **Dynamic** (`dynamicCullingRanges`): props with a tween. A part that is culled when its event fires never moves, so the range must start before the first cue. `awake(active)` in `gunkata/levels/__init__.py` (`_awake` in `gunkata/scenes.py`) does it from `(placement, wake_seconds)` pairs: from two slices before the player's slice at `wake_seconds` to four slices past the prop.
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

On scenery these paints show as the colour they are: a blue prop is blue in the headset. Enemies are another matter: the game lays its shimmer over them and a body colour only tints the silhouette ([A level's own enemy set](#a-levels-own-enemy-set)).

A stock game does not have the `PAINT_*` and `FLAT_*` materials. Choose materials from the `modkit` flag in one place, as `palette(modkit, armour)` in `gunkata/imperium.py`, `GridPalette(modkit)` in `gunkata/grid_craft.py` and `Palette(modkit)` in `gunkata/hotel_dressing.py` do.

A glow beam is opaque: do not lay one across the lane or between the eye and an enemy ([charting.md](charting.md#things-that-cost-a-playtest-to-learn)).

### See-through materials

A level's own pack can add two see-through materials (mod kit 0.10.0; see-through on Quest and, since 2026-12-02, on Steam): `glass`, a tinted sheet of a fixed opacity, and `additive`, light added to whatever is behind it. A model names them `(DoNotEdit)LiveMat_Glass_<name>` and `(DoNotEdit)LiveMat_Additive_<name>`; the pack declares them with `pack.prop_material('glass', name, colour, opacity=.5)` or `pack.prop_material('additive', name, colour)` ([packs.md, "See-through"](packs.md#see-through-glass-and-additive-kit-0100)). A build with the kit's fallback option `--opaque-see-through` (off by default; for the case where they look wrong in a PC headset) makes each an opaque stand-in of the same name and colour, which hides anything behind a pane: a level that must play the same with stand-ins keeps enemies from standing or entering behind one.

- **Never animate a see-through part.** Give it no tween, no receiver and no tweened parent: author it as static scenery in the state the player meets it in. In *Duel of the Fates* the corridor's see-through curtains and flickering panes, which opened and lit on events, were right on a fresh load and all missing after a restart from the pause menu, in every build tried; the cause was never found, and the level now ships with static panes ("Set pieces must survive a restart", below). Whether a static see-through pane survives a restart has not been checked in a headset either: play one restart, and keep an opaque version behind a switch (`GATES = 'solid'` in `gunkata/levels/fates_palette.py` is the example).
- **Use them for whatever the player should see through**: an energy wall or a laser fence, a window or a tank, a hologram, a shield bubble, a beam of light. A glow or paint surface is opaque and hides what is behind it.
- **A wall should be a surface, not a lattice.** A wall drawn as a grid of thin glowing beams read as "lines" to the player, not as a wall. Make it a pane of `glass` with a bright edge.
- `glass` is drawn from the front only: give a pane thickness (a thin box) so it shows from both sides. `additive` does not fade into the fog, so keep it near.
- The desktop tools let the eye through them (`tools/check_sightlines.py`) and draw them blended (`tools/preview_scene.py`); `tools/check_world.py` counts them as cover over an obstacle.
- Built and verified at the desk; **seen in a headset** (Quest 3, the laser walls of the Fall to Darkness level). On Steam they are built and verified against the Steam files as real see-through clones, **not yet seen in a PC headset**. Ask the player how they looked (CLAUDE.md, step 11); on PC: What to check in a PC headset: the red glass on every obstacle of the *Fall to Darkness* corridor is visible and see-through (the enemies and the corridor show through it, tinted red); the blast glows and rings of fire of *Rebel Run* draw as light added to the scene, not as black or white boxes; the Laser Sword's blade sleeve (the stock `OvershieldGunDisplay` material, which the kit clones on Steam as on Quest) looks as on Quest.
- `modkit/test_level_packs.py` checks every level's own pack on Quest and on Steam (see-through real on both), and builds and verifies them when the game files are present.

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

`Node(name, at=(0, 0, 0), rot=None, scale=1.0)`. `rot` is a matrix from `euler(...)`. `scale` is one number, or three `(x, y, z)` for a node that rests stretched along its own axes, the same three numbers an `S` tween takes; anything else raises `ValueError`. `tools/model_view.py` and the simulator draw a three-number scale as the exporter writes it. The example levels use unequal scales in `S` tweens (`gunkata/grid_arrivals.py`) and those levels have been played. No example rests a node at an unequal scale, so that case has desktop checks only.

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

### Which way a model faces, and the view angles

The player travels along +z, so the player looks at a prop's **−z** side. +x is the player's right.

- A thing with a front (a figure, a vehicle) is modelled facing +z: `yaw_to` and the placement yaw turn +z toward where it should point.
- Whatever the approaching player must read goes on the −z faces. The shells put the lit lip of a bar at z = −0.51 for that reason.
- For a building beside the lane, model the front on +x and place it on the left (x < 0) as it is; on the right, place it with a yaw of 180.

`--views` are yaw angles in degrees, one picture each:

| `--views` | The camera looks at |
| --- | --- |
| `0` | the −z side: what the approaching player sees, +x on the right |
| `180` | the +z side: the front of a model that faces +z |
| `90` | the −x side |
| `270` | the +x side: the front of a building modelled for the left of the lane |
| `45`, `135`, `225`, `315` | the corners between them |

`--pitch` is negative from above (the default −12 looks slightly down) and positive from below. The default `--views 180 135 90 0` suits a figure that faces +z; for a prop beside the lane use `--views 0 315 270`.

### Rotation signs

`euler(x, y, z)`, `rot=` and the three numbers of an `R` tween are degrees about the node's own axes in Unity's order (z, then x, then y). From `euler` in `gunkata/modelkit.py`:

| Positive angle about | Turns | So a post standing along +y |
| --- | --- | --- |
| x | +y toward +z | tips forward, away from the approaching player |
| y | +z toward +x | turns its front to the player's right |
| z | +x toward +y | tips to the player's **left** (−x) |

`tests/test_levels.py` pins these three. What is and is not verified: the exporter writes `rot` as a quaternion and an `R` tween as Euler numbers, and the game applies the tween's numbers itself. The simulator and `tools/model_view.py` use the same matrices as `modelkit`, so they agree with each other by construction and cannot confirm the game's sign. The example levels' `R` tweens were written with this convention (a drop-pod door, `('R', (12, 0, 0), (-96, 0, 0), .2)` in `gunkata/imperium_events.py`; the limousine's yaw in `gunkata/hotel_setpieces.py`) and those levels have been played in a headset, but no playtest was run to check a sign and the repository records no report either way. If a part must not fall into the lane, ask the player which way it went on the first headset run.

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
- **One receiver per firing.** Each firing of an event goes to a single listening node, which then stops listening: in the headset a receiver acted only on the first firing of its name in a run, and listened again after any restart ([Set pieces must survive a restart](#set-pieces-must-survive-a-restart)). The exporter counts the receivers of each event over all placed copies (`_receiver_counts` in `gunkata/export.py`) and writes the event that many times on consecutive samples. List each event once.
- **Firing.** `c.event(beat, name, lead=0.0)` or `c.event_at(seconds, name)` on the chart, or `(seconds, name)` in `Stage.events`; `song_scene` merges the two. The example charts also carry plain attributes (`c.stunts`, `c.pods`, `c.lifts`, `c.arrivals`, `c.life`): dicts and lists of times that the set-piece modules read. They are a convention of those charts, not part of `Chart`.
- **Return convention.** Every set-piece function in the examples returns `(models, active, events)`: `propsDictionary` entries, `(placement, wake_seconds)` pairs for `_awake`, and `(seconds, event_id)` pairs. Wake a prop one to eight seconds before its cue.
- **Rest a moving prop off-stage.** It is visible from the moment its range wakes. Park it far to the side or shrink it to nothing, jump it in with a first step of 0.01 s and send it back in the last.
- **A set piece never costs the place its walls.** A helicopter given a clear path by removing a hotel's wall "crashed through no wall", and the room stopped reading as a hotel. Keep the wall before the breach and show the breach after; make its lead-in (a searchlight, a shadow) visible from the lane, not through a solid wall. A set piece on a big musical hit needs a body move on that hit ([lessons/mapping.md](lessons/mapping.md)).
- **Decoration attaches to something.** A trim bar over each enemy's opening hung in the air where the opening had no wall, and read as "floating gold bars" in the headset ([lessons/mistakes.md](lessons/mistakes.md), 23).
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

### Set pieces must survive a restart

A level is often played again without the game being relaunched: a restart from the pause menu, or Replay from the results screen. What the game does then was measured in the headset with a probe level (game 1.6.0.2; one recording, checked frame by frame; four runs: a fresh load, an in-level restart from the pause menu, Replay from the results screen, quit to the menu and reload). Everything in this list was seen in that recording, for props that were inside their culling range at the moment of the restart:

- **Props are put back.** On all three kinds of second run every prop stood at its authored rest, and a tween fired again started from its authored start value. The game does put a custom level's props back.
- **Scripts do not carry over.** A script still running at an in-level restart, or when the level ended, did not go on into the next run.
- **Waits are exact.** Waits of 0.5 to 4 s inside a script landed within about 0.1 s of their time on every kind of run. Scripts and their waits stop while the game is paused and go on when it resumes.
- **Early events fire.** Events from 0.05 s on all fired, in order, on every kind of run. The only thing early about them is that the picture is still fading in for about the first 0.3 to 0.5 s, so the player may not see a change made then.
- **Two kinds of restart.** An in-level restart shows no loading screen: about 1.5 to 2 s of black, and the song starts again about 3.6 s after it stopped. The level already loaded is reused. Replay from the results screen and reopening the level show the "Reading level art" loading screen: the level is built again.
- **A receiver acts once a run.** A receiver acts on the first firing of its event name in a run; firing the name again does not start it again (the exporter's `_receiver_counts` in `gunkata/export.py` already writes one firing per receiver). This is reset on every kind of restart.
- **One tween a node.** With two tween/receiver pairs on one node, either receiver started the node's first tween; the second tween never ran.
- **A script moves its own node and its children.** A script on a node moved a child of that node. It did not move a sibling, a node of another prop, or its own parent. A grandchild was not tried.
- **No lifecycle events.** The game fired none of `LevelStart`, `OnRestart`, `OnRestartGame`, `OnRestartSongDuringPause`, `LevelComplete`, `LevelFail`, `LevelQuit` or `Restart` into the level.
- **A prop is loaded ahead of its range.** A prop whose culling range began at slice 7 was there, and received its event, while the player was at slice 4.

**Still unexplained.** In *Duel of the Fates* (round 3, 2026-12-01) the see-through laser curtains of the corridor were sometimes missing after an in-level restart, and right again after quitting and reloading. The probe does not explain it. A hypothesis was that an in-level restart, which reuses the loaded level, puts back only the props loaded at that moment, so a prop already culled out behind the player keeps the state its run left it in, and perhaps its spent receivers. **That is refuted too:** a build of *Duel of the Fates* that kept the gates' props loaded to the end of the level was played (2026-12-02), and after a pause-menu restart at about 25 s the curtains were still all missing, so "culled-out props are not reset" is not the cause (that test build is gone from the level). Not tested: one event name with several receivers after an in-level restart; glass and additive materials after one; a tweened node inside a tweened node (which `events_not_waits` in `gunkata/levels/halo_cues.py` writes). **Workaround:** quit to the menu and reload the level instead of restarting it from the pause menu. **For 0.4.0 the animated curtains were removed:** the red glass on the gates' obstacles is now static scenery with no tween. Whether see-through panes come back right after a pause-menu restart is untested; if they do not, `GATES = 'solid'` in `gunkata/levels/fates_palette.py` builds them opaque.

The first reading of that session, made before the probe, is refuted for props in their range: that the game does not put props back ("end as you began", with `restore=` as a necessity), that waits inside a script land late after a restart or early on a fresh load ("events land; waits do not"), and that nothing should fire in the first second (the events fire; only the picture is late). The levels built on that reading are not wrong for it: a switch written as its own event, a waitless script (`events_not_waits`), a delayed put-back with `restore=` and a quiet first second are all harmless. Timing is not a reason for any of them; the open question above may still be.

So, until the open question is settled:

- **Rest in the state that tells the truth if an event never comes**: a pane lit on its obstacle, a curtain open. If a prop is somehow not reset, or its receiver is spent, it then shows what is really there. Never rest a prop in the lane where no collider is.
- **One tween per node**, and a script moves its own node and its children only (above). Two motions at once, or two moments of one part, need two nodes.
- **Waits are fine.** A wait inside a script lands on time; a long script is not a fault for timing.
- **The first second**: events fire, but the picture is still fading in for about half a second. Put nothing the player must see there.
- **Ask for restarts in a playtest**: play, restart from the pause menu twice, Replay from the results screen, then quit and reload. Note which kind of restart any fault follows.

### Set pieces must survive a replay

`tools/check_world.py` has two desk checks named after the first reading. Neither models what the probe saw, and neither is a verdict. Read their findings as places worth a look in a restart test, chiefly for the unexplained curtain fault above.

- `replay` plays the second run from the state the first left every prop in: `MUST FIX` for a tweened part that ends the run away from its authored transform and is in view before its step comes round again, `WARN` for a tween still running when the level ends. For props in range at a restart the game puts them back, so this is not what happens there; it is the shape the unexplained curtain fault takes, whatever its cause. A one-shot set piece that ends in its final pose (a door left open, a tower fallen) is reported for the same reason.
- `restart` restarts the level at every second of the first run with that run's scripts still running, their steps landing RESTART_GAP (1 s) later in the second run, and reports `MUST FIX` where such a stale step shows a part, in view, otherwise than a clean run would, and one `WARN` counting the scripts longer than 2.5 s. The probe saw no script carry over, so this mechanism is refuted for props in range.

`modelkit.script_seconds` and `modelkit.long_scripts(art, limit)` measure scripts for a level's own tests.

`gunkata/hotel_dressing.py` is the example of static dressing at scale: `Dresser.put` refuses any prop in the lane, in a column an enemy runs down, or between the eye and an enemy.

### Loading limits

Seen in the headset: a level of about 2,350 events with a prop depth of 210 took minutes to load and then hung. Levels with no more than about 1,000 events, a prop depth of no more than about 25 and no more than about 450 nodes a prop loaded normally. Where between the two the limit lies is not known.

### A battle the player watches

The game's enemies die only to the player's shots. A set piece that kills a crowd (a vehicle's gunner mowing down a mass of invaders) is therefore all scenery. Worked example: `gunkata/levels/halo_crowd.py`, staged by `car_pass` in `gunkata/levels/halo_stage.py`.

- **The figures are props, not enemies.** Build them from the level's own enemy-pack builders with less detail (`_Low` draws every tube with three sides, every lathe with four, every dome with five), posed, and painted in scenery paints. Call the builders with a stand-in that only collects shapes; the pack itself is not touched. One figure is about 500 triangles at that detail (470 for the small kind, 800 for the large), so a crowd of sixteen is about 8 300: count it against everything else in view. A crowd that reuses an enemy builder inherits that builder's triangle count: when the enemies are remodelled with more detail, the crowd grows with them, so count it again.
- **Show the cause.** A tracer from the muzzle to each figure in turn, a flickering muzzle flash, one round at a time. Each figure is knocked down, or thrown up and apart, as its burst reaches it, then scaled to nothing within half a second. Stagger the deaths so the line of them travels away with the fire (`schedule`), on the drums (`drum_hits`).
- **Keep them out of the fight.** Stand them off the lane (`LANE` 6.6 m to `OUTER` 9.6 m from the middle) and clear of every spot a charted enemy stands on or runs in from (`crowd_spots` keeps 1.15 m from each through the world's `free`), so nobody takes them for targets. Then run `tools/check_sightlines.py`: no figure may stand between the eye and a real enemy.

## Ending the level

A level lasts exactly as long as its audio. A recording's long fade-out leaves the player standing in a finished world, or in black, for many seconds, and that reads as broken.

- **Set `ends=` on the `Level`** (seconds). The build cuts the song there with a 1.2 s fade (`cut_short` in `gunkata/audio.py`; the build prints `The level ends at … s`), and an installed shared copy is cut to the length the level was packed with. End 2–8 s after the last event ([audit](lessons/rules.md)).
- **Keep the cut within 45 s of the recording's end.** The installer refuses a player's copy whose length differs from the charted one by more than that (`GROSS_LENGTH_SECONDS` in `tools/share_level.py` and `app/core/src/audio/share.rs`) as a different recording.
- **Finish the picture; do not just stop.** An ending that worked: the vehicle that carried the theme lands ahead with its door open toward the player and **waits**; the player's path runs into it; the lighting family's last act is black (main, fog and glow all `000000`, `halo.py`); a black lining faced both ways closes round the eye (`halo_finale.py`, the evacuation). A vehicle that arrives, leaves again and lets the level run on read as broken.
- The built-in charts stop charting a median 7.6 s before the audio ends ([charting.md](charting.md#method), step 6). With `ends`, that silence is yours to fill with the ending or to cut.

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
- Stage what the player must read within about 14 m; further set pieces are scenery ([audit](lessons/rules.md)). Bring them in from behind or beside, not from the distance. Something that overtakes at 6 m/s relative to the player is in view for five seconds; a head-on pass is a blink.
- A finale that happens beyond the fog needs its last beat inside it (the Grid's core blast opens 17 m ahead of the player, on the line to a carrier 37 m off).
- Walls more than 9 m from the lane are not seen. Line the route with bays that repeat every 6 to 8 m and furnish the strips the chart leaves free.
- Columns are 3 m apart: check that ±2 is inside your scenery, and keep ±3 for open ground. In a corridor build the chart with `Chart(..., side_entry=False)`.
- A prop on an obstacle that cannot rise is in place four seconds or more before the player arrives.
- **The game draws nothing deeper than about 47 m along the line of sight** (seen in the headset). Depth, not distance, is what is cut: a sky object 55 m off vanished in the middle of the view and still showed at the edges, where the same distance is less depth. Keep everything within about 32 m, sky objects that ride with the player included.
- The fog is not the same for every material. The mod kit's `FLAT_*` and `PAINT_*` materials showed crisp through it at 24 to 32 m in the headset, where the palette-tinted ones are gone past 15 m: use them for what must read far off (a sky object, a ship overhead).

### Sky objects

A ring world's band, a moon, a capital ship: things that should look infinitely far away. Worked example: `gunkata/levels/halo_finale.py` (the band over the level).

- **Put them in a frame that rides with the player** (a node tweened along +z at the player's 3 m/s for as long as it is in view, as `ring()` does with its `…Rides` tween), so they show no parallax. A thing that keeps pace with the player looks infinitely far, but only if nothing gives its nearness away.
- **A riding object sits at one fixed distance, and every piece of scenery the player approaches passes through that distance.** So it must lie wholly above the elevation the tallest scenery reaches at the riding distance: for scenery 20 m tall and a frame 32 m off, about 30° above the horizon. Below that, mountains and towers visibly cut through it as the player nears them (seen in the headset: cliffs and towers sliced through the low end of a band and through the clouds that rode with it, and the clouds slid through objects).
- **Nothing low may ride.** No riding clouds, no riding hills or banks to hide a foot behind: they are cut through the same way. A band that should "rise from the horizon" cannot be drawn low: let its lower end taper to a point high in the sky instead. A band drawn 24 m off, 30° wide, whose foot stood in the lane read as a slab standing on the road and sliding along it.
- **Keep it thin in angle, with small detail**: a few degrees wide, flecks of land a fraction of a degree across, well out to the side of the road.
- **Size everything in the frame in angles**: every width, offset and detail scales with its distance. Sizes written in metres break the moment the distance has to change, and it did change, from 55 m to 32 m, because of the draw depth above.

## Obstacle shells

`gunkata/obstacle_shells.py` stands a themed model round each of the game's ordinary pillars and bars.

- `STYLES = ('grid', 'hotel', 'basilica')`; `'basilica'` uses mod-kit paints.
- `shells(style, beat_data, wide=WIDE)` returns `(models, placements)`, one placement per entry of each row's `obstacles` at z = `time * 3 + 0.5`. Rising obstacles (`~`, `Chart.rising`) are not covered: the prop built round each is their shell.
- Sizes: the pillar collider is 0.75 m wide and the Rocks boulder 0.84 m, so the stock shell is `WIDE = 0.86` and the mod-kit shell exactly 0.75. Bar undersides are `UNDERSIDE = {'LimboShort': 1.375, 'LimboTall': 1.525}`. Pillar centres are in `CENTRES`. Nothing drawn round an obstacle may be wider than it has to be, and never lower than a bar's underside.
- `basilica_piers(kind='LimboShort')`: the two end posts alone, for a mod-kit bar that rises unseen inside a prop that is only a beam.

**Why Rocks and Hidden.** A prop the player dodges needs an obstacle that stays buried until the last half second. Only the Rocks set's pillars and bars do that ([format.md](format.md#how-the-game-reads-a-scene)), and Rocks obstacles are boulders, so a level that wants rising obstacles sets a shell style (`shell_style` in its `Level`, which selects `Rocks`; `SHELL_STYLES` and `OBSTACLE_SETS` for the examples) to hide every ordinary boulder. The mod kit's `Hidden` set is Rocks with its renderers off: it collides and rises but draws nothing, so the shell is exactly the collider. Scrap Basilica's stock build has no shell style and keeps the Castle set's stone, which cannot rise: its props are down early.

**A shell can hide the game's menu.** The death and pause menus are world-space panels about 6.3 m ahead of the player. When the player dies against a shell or pauses beside one, the shell (or any scenery between them and the menu) can hide the menu completely, and the game looks frozen: leaning aside shows it. Seen twice in a headset. The default mod-kit build does not change this: a fix that draws those menus in front of all scenery (Quest only) is finished at the desk but parked until it has been played in a headset ([modkit/README.md](../modkit/README.md), "Menus on top").

**Adding a style.** Add the name to `STYLES`, and branch on it in `_pillar(style, WIDE)` and `_bar(style, kind)` (or return your own model from them as `_basilica_pillar` and `_basilica_bar` do). Keep the pillar `wide` across, the bar's posts and underside where the existing styles have them, and a lit edge on the lip the player ducks under. Then set `shell_style` in the level's `Level`.

**Adding parts to a shell.** Every part you add (an antenna, a dish, a banner) must be rooted in the shell: touching it, or carried by something that does. A dish on a mast whose foot started 0.35 m beyond the end of the beam floated in mid-air in the headset. And anything that stands above a shell can hide a raised enemy beyond it: a dish made taller hid an enemy 4 m up. **Rerun `tools/check_sightlines.py` after any change to a shell or a set piece**, not only after a change to the chart.

### Building a prop round an obstacle

The prop is scenery. The game's own pillar or bar inside it is what collides. Build the prop to hide that obstacle and no more.

**Where the obstacle is.** Its centre is at z = cue seconds × 3 + 0.5 (`shells` and `Scene.obstacles` in `tools/preview_scene.py`), x from `CENTRES` for a pillar and 0 for a bar. Place the prop there.

**What collides** (`collider_boxes` in `tools/preview_scene.py`; [format.md](format.md#how-the-game-reads-a-scene) states the pillar's width, its x positions and the two undersides, and the mod-kit shells in `gunkata/obstacle_shells.py` use the same extents):

| | Collider | Rocks boulder to hide (stock build) |
| --- | --- | --- |
| Pillar (`Sidestep`) | 0.75 m wide, 0.75 m deep, 4.0 m tall | 0.84 m across: the shell is 0.86 m square and 4.14 m tall |
| Bar, beam (`LimboShort` / `LimboTall`) | 4.0 m wide (x = −2 to 2), 0.75 m deep, underside 1.375 m / 1.525 m, top 0.75 m above the underside (2.125 m / 2.275 m) | the shell is 4.5 m wide, 1.0 m deep, from 3 cm under the underside up to 2.46 m |
| Bar, two posts | each 0.75 m wide, from x = 1.25 to 2.0 on its side, floor to 2.0 m | the shell's posts are 1.14 m wide, centred at x = ±1.68 (1.11 to 2.25) |

`LimboShort` is the deep duck (`_`, underside 1.375 m) and `LimboTall` the shallow one (`-`, 1.525 m). A mod-kit build (`Hidden`) draws no boulder, so the prop is exactly the collider: 0.75 m pillars, a 0.75 m deep beam.

**How deep the prop may be along the lane.** The player covers 3 m a second, so a prop whose front face is `d` metres in front of the obstacle's centre reaches the player's head (`d` − 0.5) / 3 seconds before the cue. The simulator's body (`Scene.player` in `tools/preview_scene.py`) starts down 0.55 s before a bar's cue, is fully down 0.1 s before it, and starts up again 0.1 s after. Rule of thumb from that model, not from the game or a playtest:

- Everything lower than 2 m (standing head height) stays within **0.8 m** in front of the obstacle's centre and within the collider behind it: about 1.6 m deep at most, and the examples keep it at shell depth (1.0 m stock, 0.75 m mod kit; `_ribbon` in `gunkata/grid_craft.py`).
- Put any extra depth above 2 m, or to the sides beyond x = ±2.25.
- A tank 3.8 m deep had the simulator's camera inside it half a second before the bar: (1.9 − 0.5) / 3 = 0.47 s.
- The same sum for a pillar: the lean is complete 0.1 s before the cue, so keep the prop within 0.8 m in front of the pillar's centre at head height, and no wider than the shell.

**When it arrives.** On Rocks (or `Hidden`) the obstacle is buried 4.5 m down, starts to rise 2 s before the cue and stays underground until the last 0.4 s (pillar) or 0.2 s (bar): bring the prop down first and write the obstacle as rising (`~`, `Chart.rising`). On a set that cannot rise the obstacle stands in the lane from far off, so the prop is in place four seconds or more before the player arrives.

A worked example: a water tank that drops across the lane, with a bar that rises inside it.

```python
from gunkata.modelkit import BODY, GLOW, Node
from gunkata.obstacle_shells import UNDERSIDE

def tank(signal='DemoTankFalls', kind='LimboShort'):
    low = UNDERSIDE[kind] - .03                     # 3 cm under the bar's underside, as the shells are
    root = Node('DemoTank')
    for x in (-1.68, 1.68):                         # two stacks of crates over the bar's posts, in place from the start
        root.shape(BODY).box((x, low / 2, 0), (1.14, low, 1.0))
    rest, down = (0, 30, 0), (0, 0, 0)
    body = root.child('DemoTankBody', at=rest)      # rests 30 m up, out of sight
    body.shape(BODY).box((0, (low + 2.46) / 2, 0), (4.5, 2.46 - low, 1.0))        # the part to duck: shell size
    body.shape(BODY).tube((-2.6, 3.4, 0), (2.6, 3.4, 0), 1.0)                      # the tank itself, above 2 m
    body.shape(GLOW).box((0, low + .04, -.51), (2.2, .06, .03))                    # the lip to get under, on the -z face
    body.tween(signal, [('T', rest, down, .5)])
    return root
```

In the chart: `c.phrase(beat, '~')` for the rising bar and `c.event(beat, 'DemoTankFalls', lead=2.5)`: the fall takes half a second, so the tank is down two seconds before the cue, as the bar starts to rise inside it. Place the model at `(0, 0, c.time(beat) * 3 + 0.5)` in a dynamic culling range that wakes before the event. This example was rendered with `tools/model_view.py` only (`--views 0 315 270`); it is in no level.

## Perches

**Use footholds first.** `footholds='masonry'` (or another style) in the level's `Level` makes the build stand raised enemies on ledges, bridges, terraces and towers of that style, and leaves a pad only where nothing else fits: [layout.md, "Footholds and carving"](layout.md#footholds-and-carving-the-builder-does-it). A scaffolded level starts with it. The perch below is what a level gets without footholds, and what an existing level keeps until it adopts them.

`gunkata/perches.py` gives every raised enemy something to stand on. The `^`, `^^` and `!` notation is in [charting.md](charting.md#phrase-notation).

- `STYLES = ('grid', 'hotel', 'basilica', 'reliquary')`; `'reliquary'` uses mod-kit paints.
- `perches(style, positions)` returns `(models, placements)` for `(x, y, z)` positions (`chart.perches`). One model per `(reach, height)`; positions that round to the same 0.1 m are placed once.
- A perch is a bare deck with a thin pole behind the figure: a rail or a box hides the enemy from below. Within 2.4 m of the lane's centre the pole is carried out to x = ±3.5 on an arm (`reach`), so nothing stands on the rail.

A perch is the fallback, not the plan: the built-in levels stand a median 80 % of their raised enemies on architecture and about 1 % on a pad on a pole ([layout.md](layout.md#raised-enemies-stand-on-architecture)).

**Adding a style.** Add the name to `STYLES` and a branch in `_perch(style, height, reach=0.0)`. The deck top is at y = 0 of the model (the enemy's feet); everything else hangs below it. Then set `perch_style` in the level's `Level`.

## Lighting families

`gunkata/lighting.py` turns an accent map (`tools/listen.py --json`) and a `Family` into colour cues `(start, end, main, fog, glow, fade, enemy)`. The rules (dim while the kick is out, bright on its return, one bar of accent on the biggest hit, pulses) are in [charting.md](charting.md#lighting-that-follows-the-music).

```python
from gunkata.lighting import Family, Look

family = Family(acts=((0.0, Look('2A3550', '1C2438', 'A8D8FF')), (8.0, Look('503A2A', '38261C', 'FFD0A0'))),
                accent=Look('5A1622', '4A1A2A', 'FF6A4A'), peak=8.0)
```

- `Look(main, fog, glow)`: three `RRGGBB` strings. [What the three colours paint](#what-the-three-colours-paint) is below.
- `Family(acts, accent, enemy='000000', hot_enemy=None, hot=None, hot_mix=.5, peak=None, hits=(), pulses=True)`. `acts` are `(start_seconds, Look)` in order, the first at 0. `accent` is a colour the level uses nowhere else. `peak` is the second of the biggest hit; `hits` are other moments that snap bright; `hot` is a look the bright cues lean toward.
- `accent_cues(accents, family, duration, *, max_cues=MAX_CUES)`: `accents` is the map or its path.
- `check(cues, duration)` returns problem lines: more than `MAX_CUES` (44), a cue under `MIN_CUE` (0.5 s), cues out of order, a fade longer than its cue, an enemy colour too close to main or fog.
- Budget: at most 44 cues, none under half a second. Forty cues in one song and a per-cue enemy colour are not yet confirmed in a headset ([format.md](format.md#how-the-game-reads-a-scene)).

Accent maps derive from the recordings and are not in the repository, so cues are baked: `python3 -m gunkata.lighting KEY=map.json [KEY2=map2.json ...]` writes `gunkata/data/lighting.json` (`bake`), and a build without `--accents` uses the baked cues when their family fingerprint and duration (within 0.25 s) match (`baked`).

### One source for the colours

A level's colours live in two places: `Stage.colors` and `Stage.lighting` per phase (what plays outside any cue), and the family's `acts` by time (what the cues are derived from). Do not keep them equal by hand:

```python
from gunkata.lighting import family_phases, stage_colours

phases = family_phases(FAMILY, duration)            # [('Act 1', 0.0, 8.0), ('Act 2', 8.0, duration)]: one phase per act
colors, lighting = stage_colours(FAMILY, phases)    # {'Act 1': main, ...}, {'Act 1': (fog, glow), ...}
stage = Stage(colors=colors, art=art, events=(), lighting=lighting, enemy_color=FAMILY.enemy)
```

`stage_colours` also takes phases of your own: each gets the look of the act in force when it starts. The scaffold uses both. The three example levels keep their colours as written (their output is pinned by tests) and do not use these helpers.

### What a family obliges

Which cues a build plays, and what the report's `lighting:` line says:

| Build | Cues | Report line |
| --- | --- | --- |
| `--accents MAP.json` and the level has a family | `accent_cues` from the map | `colour cues from the accent map` |
| no `--accents`, baked cues that match the family and the length of the recording | the baked cues | `colour cues from gunkata/data/lighting.json` |
| otherwise | `palette_cues` (`PALETTE_CUES[KEY]`), which may be empty | `hand-written colour cues` |

- **Your own level (`gunkata/levels/KEY.py`).** Build with `--accents` and nothing else is needed. Baking is optional: it matters only if someone will build the level without the accent map. To bake: `python3 -m gunkata.lighting KEY=local-scenes/song.accents.json`, and commit `gunkata/data/lighting.json` (colours and times, no audio).
- **Once a level has baked cues**, `test_baked_cues_match_the_families_and_are_fit_to_export` in `tests/test_lighting.py` holds them to four rules, and it always does for the three examples: (1) the baked fingerprint matches the family as it is now, so re-bake after every change to the `Family`; (2) `check` passes; (3) there are more baked cues than `palette_cues` holds; (4) exactly one cue is in `accent.main`, with fade 0, and it starts at `family.peak` when `peak` is set.
- A level with no family plays its hand-written `palette_cues`, even with `--accents`.

### What the three colours paint

What the repository knows, and what it does not:

| Colour | Written as | What it colours |
| --- | --- | --- |
| `main` | `mainColor` | Known: the tint of the stock prop material (`BODY`) and of the level geometry, as the simulator draws them. The mod kit's paints exist because the palette reaches every stock material. |
| `fog` | `fogColor` | Known: the colour distant things fade to. Close: about 15 m ([Fog and distance](#fog-and-distance)). **Not known: whether the sky is the fog colour.** |
| `glow` | `glowColor` | Known: the colour of the glow material (`GLOW`). **Not known: what colour `INVERT` (`LiveMat_GlowInvert`) shows.** The simulator paints it in the glow colour and `tools/model_view.py` paints it orange-red; neither was read from the game. |
| enemy | `enemyColor` | The enemies. Black (`000000`) unless the stage or the family says otherwise. |

The first section's four colours are also written as the level's menu colours (`customMainMenuColor`).

**The sky cannot be judged at the desk.** With `--encounters` the simulator fills the background with the fog colour × 0.48 and fades distant surfaces toward the same value (`render` in `tools/preview_scene.py`). That is a drawing choice. A dusk or dawn sky needs a headset run: ask the player what colour the sky was.

### Colours that read in the headset

**Pale colours read as white.** A desert written as main `E0C49A`, fog `F6E8D2`, glow `FFF6DC` (bleached sand under a pale hot sky) looked like snow in the headset, the same as the level's ice. The looks that read as their own colour in the headset (the warm ones of the Ring Assault, pirate and lava levels) all had a value (HSV brightness) of about 0.8 or less and a saturation of about 0.4 or more on main and fog.

- **Give each place one hue**, and keep the enemy colour more than 20 degrees away from it ([audit](lessons/rules.md)).
- **Fog matters most.** Everything past about 15 m fades to the fog colour, so most of the picture is fog: a pale fog makes a white world whatever main is.
- **Keep main and fog at value 0.8 or less; for pale colours above 0.5 value, keep saturation 0.4 or more** ([audit](lessons/rules.md)) for any place that should read as a colour. A pale look is right only for what should read as white: ice, snow, an overcast, a flash.
- **Worked example** (`FAMILY` in `gunkata/levels/saga.py`): the desert became main `B4823E`, fog `D49A5E`, glow `FFC060` (ochre land, an orange-tan haze, gold light), and its sand, plaster and sky became paints of the level's own pack (`DesertSand` is `(.80, .55, .26)`, linear), which the lighting does not reach. That recolour has been built and rendered at the desk but **not yet seen in a headset**.
- **Turned white in the headset, after the desk frames looked right** ([lessons/mistakes.md](lessons/mistakes.md), 20): pale walls and glows, and accent colours the lighting pulses. Working limits since: large surfaces under about 0.55 brightness and nothing over 0.8; accent and pulse colours saturated, never white; gold and other bright colours as trim only, under about 15 % of any frame; no blank flat face over about 30 % of the view; the enemy hue at least 60 degrees from the room's; a see-through barrier the player must dodge reads as solid (a faint blue glass duck bar was "barely" visible: make it a normal barrier). `python3 tools/frame_colour_audit.py ZIP` measures the gold, flat and bright shares of as-headset frames every two seconds.
- The thresholds are read from a handful of looks that did and did not work, not measured. Check a new palette's numbers before the first headset run, and ask the player what colour each place looked (CLAUDE.md, step 11).

**Night and dusk palettes.** Enemies are black by default, and a dark scene hides them.

- `lighting.check` refuses a cue whose enemy colour is within 0.13 (RGB distance, 0 to 1.73) of its main or its fog colour, and `accent_cues` swaps in black or white where the family's own enemy colour fails. So a palette that is too dark still builds, with enemies that flip to white in some cues. Read the cue list (`python3 -m gunkata.lighting` prints it when baking) or the frames.
- While the kick is out the look dims: main to 68 % of its brightness, fog to 62 %, glow to half. A base look that just clears black does not clear it dimmed. For black enemies keep main and fog at least 0.21 from black (for a grey, `202020` or lighter), or give the family a light `enemy` colour instead. Scrap Basilica sets `enemy='76505A'` and a dark `hot_enemy` for its bright cues.
- Carry night with hue, not with a main colour near black. The Grid's darkest act is main `131B32`, fog `2C3750`: 0.24 and 0.42 from black, 0.17 and 0.27 dimmed.
- Look at a simulator frame of each look, the dim one included: the pillars of a drumless slalom must still show ([charting.md](charting.md#things-that-cost-a-playtest-to-learn)).
- The 0.21 figure is arithmetic on `variant` in `gunkata/lighting.py`. Whether a given dark palette reads well in the headset is for the player to say.

## Enemy sets

`enemy_set` in the `Level` (`ENEMY_SETS[KEY]`) is written to `level.pw` as `enemySet`. In the stock game, enemy models come only from the game's sets. The game has eight; the names are `STOCK_SETS` in `modkit/kit/pw_marine.py`, in the game's own order.

| `enemySet` | Looks like | Loads in a custom level |
| --- | --- | --- |
| `Normal` | the game's default set (the Hotel's enemies; its prefabs are named `Enemy_Henchmen_*` in `modkit/kit/pw_marine.py`) | **yes**, played in a headset (Hotel After Hours) |
| `Robots` | robots | **yes**, played in a headset (Grid Pursuit) |
| `Fantasy` | knights, shield maidens and demons | **yes**, played in a headset (Scrap Basilica) |
| `Majesty` | not recorded in this repository | **unconfirmed** |
| `Outlaws` | not recorded in this repository | **untested** |
| `Targets` | not recorded in this repository | **untested** |
| `TheWayHome` | not recorded in this repository | **untested** |
| `Skeletons` | not recorded in this repository | **untested** |

"Untested" means nobody has reported a headset run of a custom level that names the set. It may well load. A cold-start test level named `Outlaws` and was built and checked at the desk only.

**The fallback: `--classic-targets`.** `python3 -m gunkata cinematic ... --classic-targets` writes `"enemySet": "Normal"` whatever the level names, and changes nothing else. When you send a level with an untested set, build a second ZIP with this flag and a different `--title`, and send both. If the first does not appear in the list or does not start, the second tells you whether the set was the cause. Then tell the player which set failed, and record the result in the table above.

The mod kit adds two sets. A level that names one only plays on a game patched with the kit ([modkit/README.md](../modkit/README.md)).

| `enemySet` | What it is | Needs |
| --- | --- | --- |
| `Marines` | the kit's Marine troopers: a copy of `Normal` with models built from `gunkata/imperium.py` (Scrap Basilica's default build) | the patched game |
| `Programs` | the kit's Program figures: a copy of `Robots` with new models (Grid Pursuit's default build) | the patched game |

Both are asset packs that the kit carries (`modkit/packs/`) and every Gunkata game has. A third set comes with the level that uses it: [A level's own enemy set](#a-levels-own-enemy-set), below.

Set `modkit_enemy_set` in the `Level` (`MODKIT_ENEMY_SETS[KEY]`); the default build uses it, and `--stock` keeps `enemy_set`. `tools/share_level.py` lists `enemySet:<Name>` in the level's `requires`, with `obstacleSet:Hidden`, `materials:Paint` and `materials:Flat` when the level uses them ([sharing.md](sharing.md)). An earlier build of the kit's enemy sets was played in a headset; the latest additions were not (modkit/README.md).

Enemy types the chart can write (`KINDS` in `gunkata/chartkit.py`) map to slots of a set: 0 Normal, 1 Tough, 2 Heavy, 3 FlyingBomb, 4 Minigun Turret, 5 Shield, 6 Boss, 7 Normal Turret, 8 Mounted, 9 Trap.

## Obstacle sets

`Stage.obstacle_set` is written to `level.pw` as `obstacleSet`. The game has 15 (`modkit/kit/pw_modkit.py`). This repository names seven of them; the other eight names are not recorded here. What can rise is read from the game data ([format.md](format.md#how-the-game-reads-a-scene)).

| `obstacleSet` | Looks like | Can rise at the last moment | Loads in a custom level |
| --- | --- | --- | --- |
| `Normal` | not recorded here | no | **yes** (the default; the practice level was played) |
| `Rocks` | boulders; colliders identical to `Normal`'s | **pillars, both bars and walls** | **yes**, played (Grid Pursuit, Hotel After Hours), each boulder inside a shell |
| `Castle` | stone | no | **yes**, played (Scrap Basilica, stock build) |
| `EarthCracker`, `Train` | not recorded here | the two duck bars only | **untested** |
| `Vaporwave`, `ShredPipes` | not recorded here | no | **untested** |
| the other eight | names not recorded here | no | **untested** |
| `Hidden` (mod kit) | nothing: `Rocks` with its renderers off. It collides and rises | as `Rocks` | needs the patched game |

So a prop the player dodges needs `Rocks` (set `shell_style`, which selects it) or the mod kit's `Hidden` (the default build of a level with a shell style): [Obstacle shells](#obstacle-shells). A rising bar on `EarthCracker` or `Train` is in the game data and has not been tried in a level here.

## Material sets

`Stage.material_set` is written to `level.pw` as `materialPropertiesSet`. Two values are used in this repository: `Default` (every level but one) and `Castle` (Scrap Basilica, with the `Castle` obstacle set; played in a headset). The game's full list of material sets, and what a set changes on screen, are not recorded here: treat any other name as untested.

Materials are a different thing: a model's surface names one of the game's materials ([Materials](#materials)), and the mod kit adds twelve (`PAINT_*`, `FLAT_*`). The kit adds no material set.

### A level's own enemy set

A level can bring its own enemies. They are an asset pack: plain data (your models on the game's skeletons, colours, death and shot options) that the mod kit writes into the player's game, and that travels with the level and with its submission. No kit code changes and no pull request is needed.

```sh
python3 -m gunkata pack new KEY --id yourname.packname --set SetName --author "Your name"   # gunkata/levels/KEY_enemies.py
python3 -m gunkata pack build KEY --preview local-scenes/KEY-enemies.png                     # gunkata/levels/KEY/packs/<id>/
```

Then `modkit_enemy_set='SetName', packs=('KEY/packs/yourname.packname',)` in the `Level`. The build checks the pack with the kit's own reader and stops when it is missing or invalid; it records the pack in the ZIP (`gunkata.pw_meta`) and copies its files beside the ZIP (`Name.packs/<id>/`). The simulator draws the pack's enemies with `--enemy-models`. [packs.md, "Making your own enemies"](packs.md#making-your-own-enemies) is the whole workflow: the bases and their bones, the proportions, and the rules that keep enemies readable (one-hit, two-hit and four-hit enemies differ first in size and silhouette, each has one dominant body colour, and every enemy keeps a glow element). `gunkata/levels/sentinels_test_enemies.py` is the worked example.

**What the headset shows.** A headset run of the test level (Sentinels) showed enemies as tinted silhouettes: the game's enemy shimmer covers the model and a body paint comes through as a tint (blue armour read as blue-purple). So make the tiers differ first by size and silhouette, give each tier one dominant colour over its whole body rather than many small colour blocks, add a glow element that contrasts with it, and do not rely on colour alone. A face painted on in coloured patches does not exist in the game: features are sculpted, and eyes are glow ([packs.md, "Rules that keep enemies readable"](packs.md#rules-that-keep-enemies-readable)). The pack preview and the simulator's `--enemy-models` draw enemy bodies flattened and tinted to approximate this, and the preview's headset view (`--headset`) draws them dim with only the glow bright, near and at fighting distance; they are desk renders. Scenery paints are not affected and show as real colour.

A level with its own set plays only on a game file that contains its pack. The desktop app adds it when it sends the level (a shared one, or your own build from My levels); [modkit/README.md](../modkit/README.md) has the command for doing it by hand.

What a pack cannot bring still goes into the kit itself, by pull request on the Gunkata repository: a new base mechanism (another stock prefab, the Boss slot), player guns, sounds, custom projectile meshes. The kit's code for that is `modkit/kit/` (`pack_bases.py` is the allow-list a pack chooses from, `pw_packs.py` applies packs); every such change moves the reference hashes in `modkit/known_builds.json` and needs a headset run of its own.

## Checking a world on the desktop

Desktop checks prove a scene is well formed. Only a headset run shows whether it plays well. Say which you have done.

| Command | Output |
| --- | --- |
| `python3 tools/model_view.py BUILDER OUT.png --module gunkata.yourmodule` | one model from several angles, and its triangle count |
| `python3 tools/preview_scene.py SCENE.zip OUT.png --encounters --times 54 55 56 57` | a contact sheet, one frame per time, from the player's position. With `--encounters`: the game's own obstacles as red boxes at collider size, enemies as amber figures from the moment they appear, fog at about 17 m. Without it the game's pillars and bars are not drawn |
| add `--clip OUT.mp4 --clip-range START STOP [--fps 10]` | a moving clip (needs `ffmpeg`); the two options go together |
| add `--motion-event EVENT_ID` | four frames around that event: 1 s before, and 0.5, 1.5 and 3 s after |
| `python3 tools/check_sightlines.py SCENE.zip --lean 0.4` | a legend, one line per enemy that is not clear, then a summary. `MUST FIX`: hidden, partly hidden at the due time with no lean that clears it, or no surface at its feet. `emerges`: a pop-in partly hidden by scenery at appearance; check it is visible when due ([audit](lessons/rules.md)). `acceptable`: beside an obstacle and clear with the lean it asks for. `RUN-IN`: a runner whose start point is inside scenery (advice; stage it as an entrance or move it). Exit status 1 only for must-fix lines. [charting.md](charting.md) has the criterion |

### Checking the world

`python3 tools/check_world.py SCENE.zip` turns faults that cost a headset run into lines that name the object, the time and the number. It reads only the ZIP (about 30 s for Ring Assault, of which the `cover` check takes about 3 s); `--only depth rides ending` or `--only cover` runs part of it, `--json` prints the findings.

| Line | Means | Do |
| --- | --- | --- |
| `MUST FIX depth` … rides with the player … reaches N m | A part that keeps pace with the player has geometry past `DRAW_DEPTH` (47 m, in `tools/preview_scene.py`, with its evidence): the game cuts it where the player looks at it | Bring the frame inside about 32 m ([Sky objects](#sky-objects)) |
| `note depth` … moves … never nearer than N m / stands … never nearer | A moving part is never inside the draw depth while its tween runs, or a still prop never while it exists: it is never drawn | Move it nearer or take it out. Still scenery far ahead is not flagged: it is drawn as the player nears it |
| `WARN rides` … and X passes through it at x, y | A part that keeps pace with the player (a `T` step of 2 s or more within 0.5 m/s of the player's 3 m/s, found from the tween data) is crossed by still scenery as the player passes it | Raise or move the rider, or the scenery. If it is meant, allow it (below) |
| `MUST FIX replay` … ends the run … instead of its authored …; on a replay it stands so from the start until … | A desk model, not what the game does: a second run starting from the state the first left. A tweened part (named, with how many more of the prop's parts) ends the run away from its authored transform, and is in view before its tween's first step on the next run. "Hidden on a replay" / "shown on a replay" when its scale collapses it on one run and not the other. In the headset, props in their culling range were put back on every kind of restart; this is the shape the unexplained fates fault takes, whose cause is not known (keeping the props loaded did not cure it: [Set pieces must survive a restart](#set-pieces-must-survive-a-restart)) | Check that its rest state tells the truth if its event never comes, and try an in-level restart in the headset. A put-back with `restore=` on `Node.tween` silences it and does no harm, but it is not known to be needed ([Set pieces must survive a replay](#set-pieces-must-survive-a-replay)) |
| `WARN replay` … runs to N s, past the end of the level | A tween is still running when the level ends. In the headset such a script did not carry into the next run | Nothing is known to go wrong; shorten it to end inside `ends` if the end of the level should show it finished |
| `note replay` … but is nowhere in view before its first step | It ends away from rest only where nobody can see it before it moves again | Nothing, or put it back anyway |
| `MUST FIX restart` restarted at N s with the first run's script (…) still running, it is … in view at … | A desk model of a mechanism the headset refuted: the first run's scripts running on into the second run. In the probe no script carried over a restart, for props in their range | Read it as a prompt for a restart test, not a fault. One event per change does no harm ([Set pieces must survive a restart](#set-pieces-must-survive-a-restart)) |
| `WARN restart` N tween scripts run longer than 2.5 s | How many scripts would leave a tail in the next run if scripts carried over a restart; in the headset they did not | Nothing: waits inside a script are exact |
| `WARN ending` | More than 12 s from the last chart row, event, tween step or colour change to the end of the level (a long ride in the sky does not count) | Set `ends` on the `Level` 2–8 s after it ([audit](lessons/rules.md); [Ending the level](#ending-the-level)) |
| `MUST FIX bare` … N% of its near face below 2.2 m has scenery over it at contact | Mod-kit builds only (obstacle set `Hidden`): the game's obstacle is invisible and the scenery over it is all the player sees. Rays straight down the lane at a grid on the collider's near faces (a pillar, a bar's beam and its posts), below 2.2 m, with the scene posed for the obstacle's cue; under 85% of them meet scenery within 15 cm in front of the face or inside the collider. The line names the parts over it | Put the prop over the collider at its cue ([Building a prop round an obstacle](#building-a-prop-round-an-obstacle)): a set piece that has not arrived, or stands beside the collider, leaves it bare |
| `WARN late` … covered N% at contact but M% 1 s before | The same rays, with the scene posed 1.0 s and 0.5 s before the cue: covered at contact, not two beats before | Bring the prop in earlier: the player has to read the obstacle before reaching it |
| `note oversize` … stands up to N cm outside the collider | Below 1.8 m, from 0.45 m in front of the collider to its back, scenery more than 12 cm outside it on the side the player passes (beside a pillar, within 0.6 m; under a bar, in the opening). Another obstacle's own prop does not count | Trim the prop to the collider. Round limbs that circumscribe a square collider stay within 12 cm |
| `note cover` | How many obstacles were looked at, and how many were covered, late and bare. A `--stock` build is not looked at: the game draws its own obstacles there | |
| `note detached` … touches nothing else of it: N m | A part of a model that no tween moves stands N m off the rest of its rigid body (parts at ground level are left out). `FLOATING` at 0.1 m or more | Look at it in `tools/model_view.py`. Root it, or allow it if it floats on purpose (a capstone) or another model holds it |
| `note menu` | When the player dies against each obstacle (eye at its near face), how much of a 2 m × 1.2 m panel 3 m ahead at eye height scenery hides, and how much besides the obstacle's own shell. The panel's place and size are estimates (`MENU_*` in the tool) | A report until it is known whether the game draws its menu over scenery |

**Allowing a finding on purpose.** In the level's `Level`, `checks_allow=(('rides', 'RingEvac/RingEvacFly', 'the player is inside it, in the dark'),)`: the check, a pattern matched against the line's subject (or a ride's scenery, or the part over an obstacle), and a reason someone else can check. An obstacle's subject is its kind, place and cue (`Sidestep Right at 93.40s`); `cover` allows all three of its lines. The line is then printed as `allowed` with the reason and does not count. The example levels use `WORLD_ALLOW` in `gunkata/scenes.py`.

The simulator (`tools/preview_scene.py`) cuts its frames at the same draw depth; `--no-draw-depth` draws everything.

Both scene tools take `--difficulty Easy|Normal|Hard`. `preview_scene.py` refuses to overwrite without `--overwrite`. So does the build: add `--overwrite` to `python3 -m gunkata cinematic` while you rebuild the same ZIP in the fix loop, and raise the version in the title for every build you send.

Not part of this loop: `tools/check_contacts.py` and `tools/review_choreography.py` read the older registry in `gunkata/productions.py` and know only the three example levels ([above](#where-the-three-example-levels-are-registered)).

What to look for in the frames ([charting.md](charting.md#method), step 9): pick times a second before each event. Red showing outside a shell, a prop wider than the red inside it, an enemy you cannot find, a set piece already grey with fog, or a moving prop parked in the lane before its cue is a defect. Frames a second after each event show what is left lying in the lane.

Then `python3 -m unittest discover -s tests`, and read the density report the build prints.

## The three example levels

| | Grid Pursuit (`derezzed`) | Hotel After Hours (`genesis`) | Scrap Basilica (`emperor`) |
| --- | --- | --- | --- |
| Theme modules | `grid_chase.py`, `terrain.py` | `hotel.py`, `hotel_dressing.py`, `terrain.py` | `fortress.py`, `basilica_*.py`, `imperium.py` (models) |
| Set-piece modules | `grid_setpieces.py`, `grid_craft.py`, `grid_arrivals.py`, `grid_life.py`, `grid_finale.py` | `hotel_setpieces.py`, `hotel_stunts.py`, `hotel_boss.py` | `imperium_stage.py`, `imperium_events.py`, `siege_setpieces.py` |
| Shell style | `grid` | `hotel` | `basilica`; none in the `--stock` build |
| Obstacle set | `Hidden`; `Rocks` with `--stock` | `Hidden`; `Rocks` with `--stock` | `Hidden`; `Castle` with `--stock` |
| Perch style | `grid` | `hotel` | `reliquary`; `basilica` with `--stock` |
| Enemy set | `Programs` | `Normal` | `Marines` |
| Enemy set with `--stock` | `Robots` | `Normal` | `Fantasy` |
| Title and version | `Derezzed - Grid Pursuit`, 1.0.0 | `Genesis - Hotel After Hours`, 1.0.0 | `For The Emperor - Scrap Basilica`, 1.0.0 |
| Lighting family | four acts of cyan and blue; red accent; enemies black, red while bright | six acts: lobby gold, club magenta and violet, cold white-green corridors, sodium orange garage; white accent | four acts of ash grey and bone; a furnace `hot` look; blood-red accent; seven named `hits` |
