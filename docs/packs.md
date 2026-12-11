# Asset packs

An asset pack is a folder or a zip of plain data that adds enemies and materials to a player's own copy of Pistol Whip (Quest, 1.6.0.2). The mod kit reads it, checks it and writes what it describes into the game data. A level names the enemy set it wants; the pack that provides the set can travel with the level.

This page is the format, version 1, and then the way to make a pack for a level of your own ([Making your own enemies](#making-your-own-enemies)). The format part is meant to be enough to write a second tool that makes packs, or a second one that reads them. The reader is `modkit/kit/packs.py`, the allow-list is `modkit/kit/pack_bases.py`, the code that applies a pack is `modkit/kit/pw_packs.py`.

## What a pack may and may not do

- **A pack is data.** Nothing in it is executed, imported or evaluated, by the kit or by the app. It holds numbers, names from fixed lists, and vertex arrays.
- **A pack never names an object of the game.** It names a symbol from the kit's allow-list (`henchman_1sh`, `Normal`, `slug`). The kit maps the symbol to the stock objects and asserts each of them in the player's file before it clones anything.
- **A pack holds no game data.** Its meshes are the author's own geometry, fitted to the stock skeletons. Projectiles are stock meshes re-shaped by parameters, so no stock mesh has to be in a pack.
- **A pack only adds.** Stock objects keep their bytes. The lists that name enemy sets, ragdolls, pool sizes and materials grow at the end.

## The container

A pack is a folder, or a zip of that folder's contents with `pack.json` at the top level.

- `pack.json`: UTF-8 JSON, at most 256 KiB.
- Data files, each listed in `pack.json` under `files` with its size and sha256.
- File names match `^(?:[a-z0-9][a-z0-9_-]{0,31}/)?[a-z0-9][a-z0-9_.-]{0,63}$`: lower case, at most one folder deep, never absolute, never with `..`, never with a backslash.
- No links, no encrypted zip entries, no file that `pack.json` does not list, no listed file that nothing uses.
- The reader holds a zip in memory and never unpacks it.

**The sha256 of `pack.json` is the pack's identity.** It covers every data file through `files`. A zip and its folder are the same pack. Two packs with the same `id` and `version` and different hashes are different packs, and the hash decides.

## `pack.json`

```json
{
 "format": 1,
 "id": "example.sentinels",
 "name": "Sentinels",
 "version": "1.0.0",
 "author": "Gunkata",
 "license": "MIT",
 "description": "An example pack: one box-built sentinel in the Normal slot.",
 "requires": {"game": "1.6.0.2", "kit": "0.8.0", "features": ["enemy-set/1"]},
 "provides": {"enemy_sets": ["Sentinels"]},
 "files": {"meshes/sentinel.mesh": {"bytes": 12096, "sha256": "…"}},
 "enemy_sets": [ … ],
 "prop_materials": [ … ]
}
```

| Key | Meaning |
|---|---|
| `format` | `1`. |
| `id` | `^[a-z0-9]+(?:[.-][a-z0-9]+)*$`, 3 to 64 characters. Reverse-DNS or a slug. Ids that begin with `gunkata.` are the kit's own. |
| `name`, `author`, `license` | Text, 1 to 80 characters, no control characters. `license` is an SPDX identifier or a short name. |
| `version` | `MAJOR.MINOR.PATCH`, digits only. |
| `description` | Optional, at most 500 characters. |
| `requires.game` | The game version. This kit applies `1.6.0.2` only. |
| `requires.kit` | The lowest kit version that can apply the pack. |
| `requires.features` | Kit features the pack uses: `enemy-set/1`, `prop-materials/1`, `prop-materials/2` (the see-through kinds). |
| `provides` | `enemy_sets` and `prop_materials`: the names a level can use. It must list exactly what the pack holds. |
| `files` | Every data file: `{"bytes": n, "sha256": "…"}`. |
| `enemy_sets` | At most 2. |
| `prop_materials` | At most 16. |

Strict reading: a key given twice in one object, an unknown key at any level, `NaN`, `Infinity`, a number where the format wants text (or a boolean where it wants a number) all refuse the pack. Every refusal has a code (`bad_json`, `unknown_key`, `bad_path`, `missing_hash`, `wrong_hash`, `unknown_bone`, `bad_choice`, `out_of_range`, `too_large`, `reserved`, …) and a message that says where.

## Limits

The reader enforces these. A pack beyond any of them is refused whole.

| What | Limit |
|---|---|
| `pack.json` | 256 KiB |
| One data file | 1 MiB |
| Whole pack (and a zip as stored) | 8 MiB, 64 files |
| Enemy sets in a pack | 2 |
| Materials in a set | 16 |
| Meshes in a pack | 48 |
| One mesh | 12 000 vertices, 3 000 triangles, 8 submeshes, 64 bones |
| One enemy | 3 000 triangles for the skinned mesh and its gun; 3 000 for its static parts |
| Triangles in a pack | 60 000 |
| A vertex coordinate | within 8 m of the origin |
| Root scale | 0.5 to 1.5 |
| Colours | each channel 0 to 1 |
| Gun muzzle | each coordinate within 1.5 m |
| Death piece | impulse within 5 m/s per axis and under 6 m/s in length, spin 0 to 20, variance 0 to 1, mass 0.05 to 10; at most 4 pieces, each at least 12 vertices |
| Body mass scale | 0.25 to 4 |
| Cube shatter | 4 to 40 cubes, edge 0.03 to 0.40 m |
| Projectile shapes | see "Shots" |

## Mesh files

One file per mesh, raw little-endian arrays one after another, no header and no padding:

1. positions: `vertices` × 3 floats
2. normals: `vertices` × 3 floats
3. bone index: `vertices` × 1 byte (only when the mesh lists `bones`)
4. triangles: `triangles` × 3 unsigned 16-bit vertex indices

```json
"sentinel": {
 "file": "meshes/sentinel.mesh", "float": "f4", "vertices": 432, "triangles": 216,
 "unity_name": "enm_1SH_Sentinel_geo",
 "bones": ["Head", "Hips", "LeftArm", …],
 "submeshes": [{"material": "Teal", "triangles": 148}, {"material": "stock:glow", "triangles": 12}, {"material": "Amber", "triangles": 56}]
}
```

- `float` is `f4` (32-bit) or `f8` (64-bit). Use `f4`. The kit's own packs use `f8` because their geometry was computed in 64-bit and must reproduce an existing build bit for bit.
- The file length must be exactly what the counts give.
- Space: metres, +y up, the enemy faces +z, its left is −x. A skinned mesh is in the bind space of the stock mesh it replaces. A static mesh is in the frame of the stock part it replaces.
- **Winding:** for every triangle `(a, b, c)`, `cross(b − a, c − a)` points outward and agrees with the normal of vertex `a`. A degenerate triangle is refused.
- Normals have length 1 (within 0.001).
- Submeshes take the triangles in order: the first `triangles` of them, then the next. Every vertex is used, by one submesh only, and vertices are stored submesh after submesh.
- **Skinning is rigid:** one bone per vertex, by name. `bones` lists the names; the byte per vertex indexes that list; every listed bone carries at least one vertex. Format 1 has no blend weights. The stock humanoid meshes do carry four weights per vertex, so a later format can add them, but the death options and the bounds the kit computes assume one bone per vertex, and nothing with weights has been played. `weights` is therefore not a key of format 1.
- A pack carries no UVs, tangents or bounds. The kit derives them (see "What the kit computes").

Why binary files beside the JSON and not base64 inside it: they are a third smaller, each has its own hash, the JSON stays readable and diffable, and the bytes are fixed by the arrays alone.

## Enemy sets

```json
{"name": "Sentinels", "based_on": "Normal",
 "materials": [ … ], "meshes": { … }, "enemies": [ … ], "shots": { … }}
```

- `name`: `^[A-Z][A-Za-z0-9]{2,23}$`. It is what a level writes in `"enemySet"`.
- `based_on`: `Normal` or `Robots`. The new set is a copy of that stock set: its sound state, its hit effects, its projectiles and **every slot the pack does not fill**. A pack with one enemy is a complete set.

### Materials

```json
{"name": "Teal", "kind": "enemy_body", "colour": [0.04, 0.42, 0.45], "edge": [0.5, 0.7, 0.7]}
{"name": "Amber", "kind": "enemy_glow", "colour": [1.0, 0.62, 0.08]}
```

| `kind` | Clone of | Colour goes to |
|---|---|---|
| `enemy_body` | the stock lit enemy material and its dissolve twin | `_HueMaster`; `edge` (optional) to `_Edgelight_Tint`, by default the colour mixed half way to white |
| `enemy_glow` | the stock enemy glow material and its dissolve twin | `_Color` |

Same shaders as stock, so the spawn and death dissolve and the hit flash work. They are fixed colours: the level palette never writes them. `name` matches `^[A-Za-z][A-Za-z0-9_]{0,31}$` and is not `glow` or `main`. `unity_name` (optional) is the name of the object in the game file; by default `<Set>_<name>`.

A submesh names its material as:

| Reference | Meaning |
|---|---|
| a material `name` of the set | that material |
| `stock:glow` | the level's own palette glow (what makes an enemy stand out in any level) |
| `stock:keep` | whatever the stock renderer has in that slot |
| `role:body`, `role:glow` | on shields and static parts: the slot of the stock part that holds its body or glow material |

### Enemies

```json
{"slot": "Normal", "base": "henchman_1sh",
 "prefab_name": "Enemy_Sentinel_1SH", "ragdoll_name": "Ragdoll_Enemy_Sentinel_1SH",
 "mesh": "sentinel", "scale": 1.0}
```

Each enemy fills one slot with a re-skin of one stock prefab, the `base`. The clone keeps the stock skeleton, animations, hit capsules, scripts and ragdoll physics.

| Key | Meaning |
|---|---|
| `slot` | `Normal`, `Tough`, `Heavy`, `FlyingBomb`, `MinigunTurret`, `Shield`, `Turret`, `Mounted`, `Trap`. (`Boss` cannot be filled.) One enemy per slot. |
| `base` | A name from the table below. A base fills its own slot only. |
| `prefab_name`, `ragdoll_name` | Names of the two prefabs in the game file: `^[A-Za-z0-9_][A-Za-z0-9_ .-]{0,47}$`. |
| `scale` | Root scale of both prefabs. Default 1. |
| `mesh` | The skinned mesh. Required when the base has bones. Its bones must be bones of the base. |
| `gun` | `{"mode": "main", "mesh": …, "muzzle": [x, y, z]}` replaces the gun the enemy aims and moves its muzzle. `{"mode": "swap", "mesh": …}` replaces every stock gun mesh on the prefab and keeps the muzzles. One submesh, `stock:keep`. Without `gun` the stock gun stays. |
| `shield` | A mesh for the shield. Its submeshes are the base's roles, in order. |
| `mount` | A skinned mesh for the mount, on the mount's bones. |
| `parts` | `{part: mesh}` for the static parts of the base. Submeshes are the part's roles, in order. |
| `static_materials` | `{"body": …, "glow": …, "shield_glow": …}`: materials of the set that replace the stock body material on parts and shield, the palette glow on parts, and the palette glow on the shield. Each is optional. |
| `ragdoll` | `{"share": slot}`: use the ragdoll of the enemy in that slot of this set (same stock ragdoll, same scale) instead of cloning one. Then there is no `ragdoll_name`. |
| `death` | See below. |

Skinned mesh materials: either every submesh is `stock:keep` (and there are as many as the stock mesh has), or none is. When recoloured, a humanoid's submesh 0 is an `enemy_body` material and submesh 1 is `stock:glow`: the game swaps its "shielded" materials in by those two indices.

The allow-list (`gunkata_modkit.py packs bases` prints it with the bone names):

| `base` | Slot | Skeleton | Gun modes | Extras | Ragdoll | Death |
|---|---|---|---|---|---|---|
| `henchman_1sh` | Normal | henchman, 52 bones | main | | own | detach, cubes |
| `henchman_2sh` | Tough | henchman | main | | own | detach, cubes |
| `henchman_4sh` | Heavy | henchman | main | | own | detach, cubes |
| `flying_skull` | FlyingBomb | `Head`, `Jaw` | | | own | detach |
| `henchman_shield` | Shield | henchman | main | shield: `role:glow`, `role:body` | own | |
| `henchman_trap` | Trap | henchman | main | part `orb`: body, glow | share | |
| `turret` | Turret | none | | parts `base` (body), `body`, `barrel` (body, glow), `gun` (glow) | own | |
| `turret_minigun` | MinigunTurret | none | | parts `base`, `drum` (glow, body), `swivel` (body), `gun` (body, glow) | own | |
| `robot_1sh` | Normal | robot, 36 bones | swap | | own | detach, cubes |
| `robot_2sh` | Tough | robot without `Left_Gun_jnt` | swap | | own | detach, cubes |
| `robot_4sh` | Heavy | robot without `Right_Gun_jnt` | swap | | own | detach, cubes |
| `robot_shield` | Shield | as `robot_4sh` | swap | shield: `role:body`, `role:glow` | own | |
| `robot_mounted` | Mounted | robot | main, swap | mount: horse, 42 bones | either | detach |
| `robot_trap` | Trap | robot | swap | part `orb`: body, glow | share | |

Any base may be used in a set whatever it is `based_on`. The list holds exactly the combinations the kit's own packs use, which are the ones that have been built and checked.

Bone names of the henchman: `Hips`, `Spine`, `Spine1`, `Spine2`, `Neck`, `Head`, and for `Left` and `Right`: `Shoulder`, `Arm`, `ForeArm`, `Hand`, `HandThumb1`–`3`, `HandIndex1`–`3`, `HandMiddle1`–`3`, `HandRing1`–`3`, `HandPinky1`–`3`, `UpLeg`, `Leg`, `Foot`, `ToeBase`. The robot has no middle, ring and pinky fingers and adds `Left_Gun_jnt` and `Right_Gun_jnt`.

**Where the joints are.** A mesh has to fit the bind pose of the stock skeleton, and the joint positions are the game's. Read them from your own game file: `python3 -m gunkata setup --game-file …` writes them to `local-data/skeletons.json` for `gunkata/packkit.py` ([Making your own enemies](#making-your-own-enemies)); `modkit/tools/make_sentinels.py` does the same in three lines (`joints()`) and is the whole of a minimal pack generator.

### Death

On an enemy with a skinned mesh and a ragdoll of its own, where the base allows it:

```json
"death": {"detach": [{"bone": "Head", "name": "Helmet_Detach", "impulse": [0, 3.2, -1.6], "spin": 6, "variance": 0.5, "mass": 2}],
          "mass_scale": 1.8}
"death": {"cubes": {"count": 28, "edge": [0.09, 0.16]}}
```

- `detach`: everything skinned to `bone` breaks off the ragdoll as one piece, with an impulse in bind space. The bone must carry at least 12 vertices and no triangle may leave it. `mass_scale` multiplies the masses of the ragdoll's bodies.
- `cubes`: the ragdoll's mesh is replaced by `count` cubes spread over it, in the model's own materials, that fly apart. Humanoid ragdolls only.
- Without `death` the enemy has the stock ragdoll with the new mesh.

Both use the game's own `Detachable` mechanism.

### Shots

Optional. Without it the set shoots what its `based_on` set shoots.

```json
"shots": {
 "projectile": {"shape": {"kind": "slug", "nose_radius": 0.085, "nose_length": 0.26, "tip_z": 0.09,
                          "trail_length": 1.3, "trail_radius": 0.8, "trail_z": -0.12},
                "mesh_name": "BolterRound", "prefab_name": "EnemyProjectile_Bolter"},
 "cheap": {"shape": {"kind": "streak", "radius": 1.15, "length": 1.5, "tip_z": 0.09}, "mesh_name": "…", "prefab_name": "…"},
 "flash": {"mesh": "flash", "material_name": "MuzzleFlash_Bolter", "prefab_name": "EnemyMuzzleFlash_Marines",
           "gradient": [[1, 1, 1], [1, 0.55, 0.1], [1, 0.08, 0]]},
 "tint": {"material_name": "…", "base": [r, g, b], "tint": […], "frame": […], "fresnel": […], "emission": […]}
}
```

- `projectile` and `cheap` are clones of the stock projectiles of the `based_on` set with the stock art mesh re-shaped. Speed, lifespan, sounds and pool sizes are stock.

  | `kind` | On | Parameters (range) |
  |---|---|---|
  | `slug` | `Normal` projectile | `nose_radius` 0.02–0.2, `nose_length` 0.02–0.6, `tip_z` 0–0.3, `trail_length` 0.2–4, `trail_radius` 0.25–2 (a factor), `trail_z` −0.5–0 |
  | `streak` | `Normal` cheap projectile | `radius` 0.25–2 (a factor), `length` 0.2–4, `tip_z` 0–0.3 |
  | `radial` | any | `scale` 0.25–2: thinner or fatter, same length |

- `flash`: the muzzle flash drawn as a mesh particle. Its mesh is unwelded (three vertices for each triangle, in order), one submesh, `stock:keep`, about one unit across. `gradient` (optional) recolours the three keys of the particle's colour gradient.
- `tint`: sets based on `Robots` only. Five colours of a copy of the stock laser material.

A custom projectile mesh is not part of format 1.

## Prop materials

```json
"prop_materials": [{"kind": "paint", "name": "Teal", "colour": [0.0, 0.4, 0.4]}]
```

`paint` is a shaded fixed colour, `flat` an unlit one, as the kit's own. A level names it `(DoNotEdit)LiveMat_Paint_Teal` or `(DoNotEdit)LiveMat_Flat_Teal`, and that name goes in `provides.prop_materials`. The names the kit itself adds (`Flat`: Red, Gold, Blue, Bone; `Paint`: Blue, Red, Gold, Bone, Gunmetal, Black, Green, White) are taken.

Built and checked on a desktop with a three-colour test pack; first used by the `fates` level's flat panes (desktop only).

### See-through: `glass` and `additive` (kit 0.10.0)

```json
"requires": {"game": "1.6.0.2", "kit": "0.10.0", "features": ["prop-materials/2"]},
"prop_materials": [{"kind": "glass", "name": "LaserWall", "colour": [1.0, 0.1, 0.05], "opacity": 0.5},
                   {"kind": "additive", "name": "LaserGlow", "colour": [0.7, 0.05, 0.02]}]
```

A level names them `(DoNotEdit)LiveMat_Glass_LaserWall` and `(DoNotEdit)LiveMat_Additive_LaserGlow`. A pack that uses either kind lists `prop-materials/2` in `requires.features` (a kit before 0.10 refuses it as `unsupported`; without the feature this kit refuses it as `bad_choice`).

| Kind | What it draws | Fields |
|---|---|---|
| `glass` | A tinted sheet: `opacity` of its colour over whatever is behind it (alpha blend). Unlit. Fogs like the scenery. Drawn from the front only, so give a pane thickness (a thin box) to show from both sides | `colour`, `opacity` 0.05 to 0.95 |
| `additive` | Light: its colour is added to what is behind it (black adds nothing). Both faces drawn. Does not fade into the fog | `colour` (about the light added) |

How the kit makes them: each is a RefMat/LiveMat pair of clones of a stock material of `sharedassets1.assets` (glass: `OvershieldGunDisplay`, shader `Unlit/TransparentColor`, the game's see-through overshield display; additive: `WFX_M_StretchPalet`, shader `WFX/Additive Alpha8`), with the texture removed (so props, which have no texture coordinates, get one flat colour), the colour fixed, the render queue fixed (glass 3003, additive 3004: after the dissolving enemies, so a droid dying behind a pane still shows) and no animated properties, so the level palette never writes them. `verify` compares each clone with its source field by field. What the shaders were read to need, and the evidence, is in modkit/README.md ("What a headset has to settle").

In the desktop tools they hide nothing: `tools/check_sightlines.py` lets the eye through them and `tools/preview_scene.py` draws them blended. `tools/check_world.py` still counts them as cover over an obstacle (the player sees them).

**On Steam they are see-through too** (since app 0.4.1; app 0.4.0 refused the pack). The Steam 1.6.0.3 files hold the same two source materials byte for byte under the same ids, and their shaders differ only in being compiled for Direct3D 11 (single-pass instanced stereo) instead of Vulkan; the Steam build description names them, so a Steam build makes the same clones and `verify` checks them against the Steam files. Built and verified on a desktop from a Steam copy; **not yet seen in a PC headset**.

**The opaque fallback.** A build description without the sources, or a build with the kit option `--opaque-see-through` (off by default; `build`, `verify`, `patch`), makes each `glass` and `additive` material an opaque stand-in instead: a Flat material (unlit) under the same name, in the material's colour (`glass`: its tint at full opacity; `additive`: the light it adds). The level installs and every name it uses resolves, but a pane is a solid sheet and a glow a solid shape, so anything behind one is hidden; if a level must also play with stand-ins, keep enemies out from behind see-through props (or give it an opaque version, as `GATES = 'solid'` in `gunkata/levels/fates_palette.py` does). The pack itself does not change: `requires.features` stays `prop-materials/2` on every platform.

**The release gate.** `modkit/test_level_packs.py` checks every pack under `gunkata/levels/*/packs/` on every build of the game the kit has a description for (Quest and Steam): it validates, the packs go together, and each see-through material is a real clone there; with the game files (`GUNKATA_ORIGINAL_OBB`, `GUNKATA_STEAM_FOLDER`) all of them are also built and verified on each. A pack that one platform would refuse, or draw opaque, fails the suite.

Built and verified on a desktop; **seen in a headset** on Quest (Quest 3, the laser walls of the Fall to Darkness level); not yet on PC. What to check in a PC headset: the red glass on every obstacle of the *Fall to Darkness* corridor is visible and see-through (the enemies and the corridor show through it, tinted red); the blast glows and rings of fire of *Rebel Run* draw as light added to the scene, not as black or white boxes; the Laser Sword's blade sleeve (the stock `OvershieldGunDisplay` material, which the kit clones on Steam as on Quest) looks as on Quest.

## Reserved for later

Specified so the names are not used for anything else. Kit 0.9 refuses a pack that has either key (`unsupported`).

- `player_guns`: a gun-case entry. A static mesh on the stock pistol's four bones (`magazine` and the rest), a name, and a sound set from `sounds`. The kit already adds such entries from its own list: since kit 0.9.0 every build puts the Boltgun and the Magnum at the end of the pistols in the gun case (modkit/README.md, "The guns"); desktop-verified, not yet played in a headset.
- `sounds`: synthesised PCM only. 16-bit little-endian, 48 kHz, mono or stereo, each at most 0.5 s, at most 16 samples and 1 MiB in all, raw sample files listed in `files` like meshes. No compressed audio and no container formats, so there is nothing to parse but numbers.

## Names, and what happens when two packs want the same one

A level uses three kinds of names, and each is global in the game:

| Name | Rule |
|---|---|
| Enemy set (`"enemySet": "Sentinels"`) | The eight stock sets are refused. `Marines` and `Programs` belong to the kit's own packs. |
| Prop material | The kit's twelve are refused. |
| Pack `id` | Ids that begin with `gunkata.` belong to the kit's own packs. |

The kit's own packs are recognised by their sha256, which `modkit/known_builds.json` lists (`builtin_packs`). A copy of one under another hash is an ordinary pack and loses the reserved names.

**Collisions are refused, never resolved.** `build` stops with `pack_conflict` and names both packs when two packs of one build have the same `id`, provide the same enemy set or prop material, or name the same prefab. Nothing is written. One build takes one of them; which one is the player's or the app's choice.

A level therefore says which pack it means, not only which set. A level built by `python3 -m gunkata cinematic` carries the entry `gunkata.pw_meta`: `{"format": 1, "requires": {"packs": [{"id": …, "version": …, "sha256": …, "name": …, "enemy_sets": […]}]}}`, the kit's own packs included, and its own packs' files lie beside the ZIP in `Name.packs/<id>/`. A shared level lists them in its manifest and carries them under `packs/<id>/` ([sharing.md](sharing.md)).

The public level index keeps names unique across authors, first come, first served: `share_level.py validate --index LIBRARY` and the maintainer's `review.py` refuse a level whose pack uses an id, an enemy-set name or a prop-material name that another pack in the library holds (`pack_collision`). The same pack, byte for byte, may come with any number of levels. The desktop app applies the same rule to the levels on one headset.

## Determinism

**Writing a pack.** `pack.json` as the kit's tools write it: keys in a fixed order, one-space indent, a final newline, no `NaN`, floats in the shortest form that reads back to the same 64-bit number (Python's `repr`). Arrays are little-endian, exactly as described. The same inputs give the same bytes. A reader must not depend on key order or whitespace: the identity is the hash of the bytes as they are.

**Applying packs.** One set of packs gives one file, whatever order they are named in:

1. The kit's base steps (hidden obstacles, the twelve prop materials; with `--legacy-pistol-swap`, first of all, the boltgun mesh on the default pistol).
2. The kit's own packs, together.
3. Every other pack, one after another in the order of their ids.
4. The kit's guns, each as its own gun-case entry (the default since kit 0.9.0), in one block of object ids per gun after every pack.

Each group writes its shared meshes, materials and enemies, then appends its sets to the game's lists, then writes its shots and deaths, then its prop materials. Every pack after the kit's own gets one contiguous block of object ids. **Adding a pack moves nothing that was written before it:** every object of the smaller build is in the larger one with the same id and the same bytes, apart from the lists that grow and the kit's guns, which are written after every pack and so move up by the pack's block (their bytes are the same up to those ids).

The kit's own two packs are the exception inside their group. They were one piece of code before there were packs, which interleaved their objects and shared six materials. Each of their objects carries a `rank` and they are written together in rank order with identical materials shared, which reproduces that build byte for byte. `rank` is refused in any other pack.

**The build key.** `packs key` gives one hash for a build before it is made: the kit's source digest, the game file's sha256, the options (`gun_case=1` for the default since 0.9.0, `legacy_pistol_swap=1` for the old one), and each pack's id, version and sha256. Equal keys mean equal files (on one operating system and numpy version; see `modkit/README.md`).

## What the kit computes

For someone writing a second reader. From a mesh's positions `P`, normals `N` and triangles, in 64-bit:

- **UVs:** per vertex, drop the axis where `|N|` is largest (x: use z, y; y: use x, z; z: use x, y), then `clamp(p × 0.45 + 0.5, 0.02, 0.98)`.
- **Tangents:** the usual per-triangle accumulation from positions and those UVs, made orthogonal to the normal, `w = −1`.
- **Vertex buffer:** the channel layout of the stock mesh it replaces (so the stock shader works), values cast to 32-bit. Bone weights: weight 1 on the named bone.
- **Bounds:** the mesh box, a box per submesh, a box per bone in that bone's space, and the renderer's box in root-bone space.
- **Index buffer:** 16-bit, submesh after submesh.

Everything else of a clone is the stock prefab with its internal references moved to the copy.

## Making your own enemies

For a level's author, person or AI assistant. Nobody writes the format above by hand: `gunkata/packkit.py` turns models built with `gunkata/modelkit.py` into a pack, the same way the kit's own sets were made (rigid parts, each on one bone of a stock skeleton). The worked example is the test level: `gunkata/levels/sentinels_test_enemies.py` (three tiers, both kinds of death, shots) and its pack in `gunkata/levels/sentinels_test/packs/example.sentinel-squad/`.

![Preview sheet of the example pack: three Sentinel tiers from the front, three-quarter and back, drawn as tinted figures with bright glow parts](media/pack-example.sentinel-squad.png)

*The preview `pack build --preview` draws for the example pack. It is a desk render: in the headset the enemies appear as tinted silhouettes.*

### The workflow

1. **Once per computer: read the skeletons.** `.venv/bin/python -m gunkata setup --game-file /path/to/main.2105.com.cloudheadgames.pistolwhip.obb` (CLAUDE.md, step 1) now also writes `local-data/skeletons.json`: where the joints of each base are. They are the game's, so they stay in `local-data/` and are read from the original 1.6.0.2 file only. `python3 -m gunkata setup` says whether they are there.
2. **Scaffold.** `python3 -m gunkata pack new KEY --id yourname.packname --set SetName --author "Your name"` writes `gunkata/levels/KEY_enemies.py`: three tiers that build as they stand. `--based-on Robots` starts from the robot skeletons instead of the henchmen. The id is yours and lower case (`yourname.packname`); the set name is CamelCase and is what the level names.
3. **Model.** Edit `enemy_pack()` in that file (below: what packkit offers, the bones, the rules).
4. **Build and look.** `python3 -m gunkata pack build KEY --preview local-scenes/KEY-enemies.png` runs `enemy_pack()`, writes `gunkata/levels/KEY/packs/<id>/`, has the kit's own reader check it, and prints its sha256, the triangles of each enemy and any readability warning (lines starting `?`). Open the preview: every enemy from the front, three-quarter and back. It draws the bodies flattened and tinted, as an approximation of the headset, and says so in its last line ("Preview. In the headset enemies appear as tinted silhouettes."); it is made by eye and is not the game's shader. Add `--headset` for the view that decides whether an enemy reads: dim silhouettes with only the glow bright, near and at fighting distance ([Rules that keep enemies readable](#rules-that-keep-enemies-readable)). The pack folder is your own data and is committed with the level. The same models always give the same bytes.
5. **Name it in the level.** In `LEVEL` of `gunkata/levels/KEY.py`: `modkit_enemy_set='SetName', packs=('KEY/packs/yourname.packname',)`. Chart only enemy kinds your set fills, or accept the stock ones of the set it is based on for the rest (a shield guard, a rider, a turret). Building the level (CLAUDE.md, step 10) reads and checks the pack again and **fails** when it is missing, invalid, or does not provide the set. The built ZIP records the pack (`gunkata.pw_meta`: id, version, sha256) and the pack's files are copied beside it: `Name.zip` and `Name.packs/<id>/`. Keep the two together.
6. **Check at the desk.** `python3 tools/preview_scene.py "local-scenes/Name.zip" out.png --encounters --enemy-models --times …` draws your enemies in the scene, from the pack beside the ZIP. `python3 -m gunkata pack validate KEY` repeats the checks.
7. **Play it.** The game file on the headset has to contain the pack. The desktop app does that when it sends the shared level, or installs your own build from My levels ("This level adds new enemies to your game…"). By hand: `python modkit/gunkata_modkit.py build ORIGINAL OUT --work DIR --packs builtin "local-scenes/Name.packs/<id>"`, `verify` with the same packs, and copy `OUT` to the headset ([modkit/README.md](../modkit/README.md)).
8. **Share.** `tools/share_level.py pack` carries the pack in the level's folder and `validate --strict --index LIBRARY` refuses a pack whose id or set name another pack in the library holds ([sharing.md](sharing.md)).

Any change to a model changes the pack's sha256: build the pack again, then the level, then the game file. Raise the pack's `version` when a pack that has left your computer changes.

### What packkit offers

```python
pack = packkit.EnemyPack('yourname.wardens', 'Wardens', author='Your name', license='MIT', description='…')
group = pack.enemy_set('Wardens', based_on='Normal')          # or 'Robots'
group.body('Slate', (.10, .14, .22), edge=None)               # a lit paint; linear RGB 0 to 1; edge = rim light
group.glow('Ember', (1.0, .35, .05))                          # an unlit colour of the pack's own
enemy = group.enemy('Normal', 'henchman_1sh', scale=1.0)      # slot, base
enemy.joints['Spine2']                                        # numpy (x, y, z) of a joint in the bind pose
enemy.part('Spine2', 'Slate', shape)                          # a modelkit Shape, rigid on that bone
enemy.part('Head', packkit.GLOW, visor)                       # packkit.GLOW: the level's own glow colour
enemy.cubes(count=24, edge=(.08, .15))                        # death: shatter into cubes (humanoids)
enemy.detach('Head', impulse=(0, 3, -1.5), spin=6, variance=.5, mass=2)   # death: what is on a bone flies off (up to 4)
enemy.mass_scale(1.8)                                         # with detach: heavier ragdoll bodies
enemy.gun(shape, muzzle=(0, .03, .3))                         # optional: the gun it aims ('main'); no muzzle = 'swap'
group.shots(projectile={'kind': 'slug', …}, cheap={'kind': 'streak', …}, flash=shape, gradient=[…])   # optional, "Shots" above
pack.write(folder)                                            # what `pack build` calls
```

Also: `enemy.shield(body=, glow=)`, `enemy.static_part('barrel', body=, glow=)` for turrets and the trap's orb, `enemy.mount_part(bone, material, shape)`, `enemy.static_materials(body=, glow=, shield_glow=)`, `enemy.share_ragdoll('Normal')` for the trap bases, `pack.prop_material('paint', 'Teal', (0, .4, .4))` (or `'glass', name, colour, opacity=.5` and `'additive', name, colour`). Object names in the game file are made from the set's name, so they cannot clash with another pack's.

Space: metres, +y up, the enemy faces +z, its left is −x. A part's triangles are given where they sit on the skeleton in its bind pose, so build each shape at `enemy.joints[...]`. Every mistake packkit can see is refused where it is made, in plain words: an unknown bone or material, a base in the wrong slot, a scale outside 0.5 to 1.5, a model with no glow element, more than 3 000 triangles on an enemy, a vertex more than 8 m out. Whatever it does not see, the kit's reader refuses when the pack is written, and no folder is left behind.

### Bases, bones and proportions

`python3 -m gunkata pack bases` prints the allow-list with each base's stock height (`--bones` adds the bone names). Exact joint positions come from `enemy.joints`; these rounded figures are for planning.

| Base | Slot | Stock model | Skeleton |
|---|---|---|---|
| `henchman_1sh` | Normal | 1.9 m tall | henchman |
| `henchman_2sh`, `henchman_4sh`, `henchman_shield` | Tough, Heavy, Shield | 2.0 m | henchman, longer in the torso, hips wider apart |
| `henchman_trap` | Trap | 1.9 m | henchman; its orb is a static part, about 1 m across |
| `robot_1sh`, `robot_mounted`, `robot_trap` | Normal, Mounted, Trap | 1.85 m | robot |
| `robot_2sh`, `robot_4sh`, `robot_shield` | Tough, Heavy, Shield | 2.0 m | robot, arms 0.1 m longer |
| `flying_skull` | FlyingBomb | 0.25 m, drawn twice the size by the prefab | `Head`, `Jaw` |
| `turret`, `turret_minigun` | Turret, MinigunTurret | static parts; `local-data/skeletons.json` has each stock part's box | none |

A humanoid stands in an **A-pose**: arms straight, out and about 35° down, palms in. Rounded joint heights of the one-hit henchman (the taller bases in brackets): feet on the ground at y 0; ankles 0.10 (0.15); knees 0.55 (0.64); hip joints 1.0, 0.10 (0.14) either side of the middle; `Hips` 1.07; `Spine2`, the chest, 1.44 (1.50); `Neck` 1.60 (1.70); `Head` 1.70 (1.79), which is the base of the skull, so a helmet is centred about 0.11 above it; shoulders (`LeftArm`, `RightArm`) at 1.51 (1.61), 0.22 out; elbows 0.40 out and 1.38 up; wrists 0.65 out and 1.19 up.

Which bone a part belongs on:

| Part | Bone |
|---|---|
| pelvis, belt, tabard | `Hips` |
| abdomen | `Spine` |
| chest, backpack, collar, anything on the back | `Spine2` |
| head, helmet, crest | `Head` |
| a pauldron that should be able to break off | `LeftShoulder`, `RightShoulder` (the clavicles) |
| upper arm, forearm and cuff, hand | `LeftArm`, `LeftForeArm`, `LeftHand` (and `Right…`) |
| thigh, shin and knee, foot | `LeftUpLeg`, `LeftLeg`, `LeftFoot` (and `Right…`) |

Leave the finger bones alone, and keep the right hand slim: the enemy holds its gun there (the stock gun, unless you give one).

### Rules that keep enemies readable

A player has a fraction of a second to tell what an enemy is. These are checked where a check is possible and are yours to keep where it is not.

- **In the headset an enemy is a tinted silhouette, not a painted model.** Seen in a headset run of the test level (Sentinels): the game lays its own shimmer over every enemy, and a body paint comes out as a tint under it. Blue armour read as a blue-purple tint. The tiers were told apart mainly by size and outline. A tier whose whole body is one colour tinted clearly; one made of many small colour blocks did not. Scenery is different: a `PAINT_*` or `FLAT_*` material on a prop shows as the colour it is ([worlds.md](worlds.md#materials)).
- **The three tiers differ first in size and silhouette.** Normal takes one hit, Tough two, Heavy four. Give each an outline of its own: height, width, a crest, pauldrons, a pack, pylons. Do not rely on colour alone to tell them apart.
- **One dominant body colour for each tier.** Put one paint on the whole body of a tier, a different one for each tier, rather than several paints in small blocks: trim, stripes and panels in a second paint blur into the tint. Keep second paints to large parts that also change the outline (a tabard, shoulder blocks). `pack build` and `pack validate` warn (`?`) when two tiers overlap by more than 90 % seen from the front, or share more than 85 % of their painted surface.
- **Contrast comes from the glow.** Glow parts are not tinted, so they are what stands out on the silhouette: choose them to contrast with the body colour, and use them for what must be read at once. The test pack counts the hits in chest lights (one, two, four).
- **A painted face does not exist.** Paint is a faint tint, so a face made of flat patches of colour (eyes, a mouth, markings on a helmet) disappears into the silhouette. Sculpt it: ridges, recesses, a brow, a visor slot, parts that stand proud of the surface. Only the outline, the dark gaps between parts and the glow survive at fighting distance.
- **Model on true proportions.** Take them from a reference picture (worlds.md, "Working from a reference") and the joint table above. A trooper with a helmet as wide as its shoulders and a cape read as "chunky" and was not recognised. Measure the reference: a head and its helmet sit well inside the shoulders.
- **Eyes are glow.** Make eyes, lenses and visor slits glow parts; the playtester asked for glowing white eyes. A pack may declare its own glow colours (`group.glow`): a white lens inside a slightly larger black rim reads sharper than either alone. A black glow colour (`group.glow('Lens', (0, 0, 0))`) is drawn unlit, so it stays black whatever the light: use it for vents, mouths and frowns. Worked examples: `gunkata/levels/saga_enemies.py` (black lenses and white eyes) and `matrix_enemies.py` (black lenses). The remodelled faces are desk renders; **not yet seen in a headset**.
- **Judge every enemy in the headset view**, not in the painted one: `python3 -m gunkata pack build KEY --preview local-scenes/KEY-enemies.png --headset` (or `pack preview KEY OUT.png --headset`) draws each tier as a dim tinted silhouette with only the glow bright: a near row, and a row at fighting distance drawn actual size, 40 pixels tall, without smoothing, on a mid-grey backdrop. `--glow RRGGBB` sets the level's glow colour for `packkit.GLOW` parts (give the level's own), `--background RRGGBB` the backdrop (try the level's fog colour). If a tier cannot be told from the others, or a face cannot be read, in the far row, change the model. It is a desk approximation made by eye.
- **Keep a glow element.** Every humanoid needs at least one part in `packkit.GLOW`: it takes the level's glow colour, which the level's lighting is built to make stand out. packkit refuses a model without one. Your own `glow()` colours are fixed and add identity; they do not replace it.
- **Sizes.** The hit capsules, the animations and the gun's position are the stock prefab's. A fist or a bullet meets the capsules, not the model: a re-skinned four-hit whose hub and arms sat away from a man's hips and chest was punched where it was seen and the fist went through it ([lessons/mistakes.md](lessons/mistakes.md), item 39). A shield guard's shield is its own collider. Keep the body within about 15 % of the stock height and width, so that what looks hittable is. `scale` grows the whole prefab, capsules included (the kit's own sets use 1.08 to 1.15); make a heavier enemy mostly with bigger parts. Tall ornaments (a crest, a banner, pylons) are fine and are not hittable.
- **Triangles.** 300 to 600 an enemy is plenty at the distances enemies are seen from; the limit is 3 000, and dozens are on screen. Six-sided tubes and boxes read as well as anything finer.
- **Colours** are linear RGB. A very dark paint needs an `edge` (the rim light) to keep its outline in a dark scene. Choose body colours that are far apart in hue: the tint brings them closer together than they are on the preview.
- **Deaths belong to the theme.** `cubes` replaces the body with cubes that fly apart; `detach` drops the game's own ragdoll and throws off everything on one bone, so put what should fly (a helmet, a pauldron, a tank on the back) on a bone of its own with at least a box of geometry. Cubes suit machines and constructs made of light; on organic creatures a cube shatter read as wrong in the headset, and the ragdoll with pieces breaking off was accepted (`gunkata/levels/halo_enemies.py` uses `detach` only).
- **Shots are part of an enemy's identity.** The projectile's shape and size and the muzzle flash's colours (`group.shots`: `projectile`, `cheap`, `flash`, `gradient`; "Shots" above) are seen every second of a fight. Choose them with the theme, as you choose the body, and remember one set has one projectile for all its enemies.
- **Names are global in a game.** A set name and a pack id belong to one pack. Choose your own; the public index refuses a name another pack holds.

### What a pack cannot bring

A pack is data on the kit's allow-list. These still need a change to the kit itself, by pull request on the Gunkata repository, and reach players with an app update: a new base (another stock prefab, the Boss slot, a new mechanism), player guns, sounds, custom projectile meshes, blended skin weights. A level that needs one of them says so in its submission (the form's "Kit pull request link").

## Commands

```sh
python modkit/gunkata_modkit.py packs validate PACK …          # read and check; needs no game file
python modkit/gunkata_modkit.py packs bases                    # the allow-list
python modkit/gunkata_modkit.py packs key --packs PACK …       # which build would this be?
python modkit/gunkata_modkit.py build ORIGINAL OUT --work DIR --packs builtin PACK …
python modkit/gunkata_modkit.py verify ORIGINAL OUT --work DIR --packs builtin PACK …
python modkit/gunkata_modkit.py packs list OUT                 # base version and packs of a build

python3 -m gunkata pack new|build|validate|preview|bases       # the authoring path: "Making your own enemies"
python modkit/tools/preview_pack.py PACK out.png               # draw a pack's enemies, no game file
python modkit/tools/make_sentinels.py DATA.unity3d             # the example pack, from 100 lines
python modkit/tools/export_packs.py DATA.unity3d               # the kit's own packs, from its model code
```

`PACK` is a folder, a zip, `builtin` (all of the kit's own) or `builtin:marines`. Without `--packs` a build takes the kit's own; `--packs` with nothing after it builds the base alone.

## The JSON beside a build

`build` records what it applied, and `packs list` reads it back:

```json
{"base": {"kit_version": "0.8.0", "features": ["obstacleSet:Hidden", "materials:Flat", "materials:Paint"]},
 "packs": [{"id": "gunkata.marines", "version": "1.0.0", "sha256": "…", "name": "Marines",
            "provides": {"enemy_sets": ["Marines"], "prop_materials": []}}, …],
 "build_key": "…", "output_sha256": "…",
 "features": ["obstacleSet:Hidden", "materials:Flat", "materials:Paint", "enemySet:Marines", "enemySet:Programs"]}
```

A game file on a headset is recognised by its sha256 against this record. `modkit/README.md` says how.

## Tested, and not

On a desktop: the kit's own two packs reproduce the kit's reference builds byte for byte, with and without `--gun-entry`; `--gun-case` builds to its own recorded hash. The base alone, each pack alone, and the two with the example pack build and pass `verify`. `modkit/test_packs.py` breaks a good pack in about sixty ways and checks each refusal.

Also on a desktop: a pack made through `gunkata/packkit.py` (the test level's three tiers, with both kinds of death and its own shots) builds with the kit's two and passes `verify`; `tests/test_packkit.py` covers the authoring path on synthetic skeletons, `tests/test_share.py` the shared format and the collision rule.

In a headset (Quest 3, game 1.6.0.2): the build the kit's own two packs reproduce (sha256 `57a87be0…`), and a build with a third pack: the base, the kit's two and the example pack `example.sentinel-squad` (sha256 `34d30681…`), with the test level "Gunkata Test - Sentinels", which carries the extra entry `gunkata.pw_meta`. The game ran and the three tiers were told apart at once, by size and outline; their colours showed only as a tint ([Rules that keep enemies readable](#rules-that-keep-enemies-readable)).

The app's side of it was run against that headset with the app's own code (`app/core/examples/real_device.rs`) and the app's real data folder. From the default build, sending the test level asked its one question; on yes it fetched the pack, built exactly `34d30681…`, checked it, copied it, left the build's record beside the game file and sent the level, in 73 to 92 seconds (about 25 s to build, 15 s to check, 35 s for the 1.5 GB copy). Sending it again took 3 to 7 seconds and built nothing. Removing the level named the pack it left; "Take them out of my game" built `57a87be0…` again in 75 to 120 seconds. A second data folder with no record of the build recognised it from the record beside the game file. A game file with no record anywhere (the test build copied by hand) is "unknown": the Setup page offers "Patch my game", which put the default build back in 88 seconds.

Not played in a headset: a build with one of the kit's two packs alone, or with the base alone. Not run on a headset: "Rebuild without it" and a clash of two packs (both are covered against the stand-in headset in `app/core/tests/backend.rs`).
