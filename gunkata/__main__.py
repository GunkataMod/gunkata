"""Command-line entry points for Gunkata and Gunkata Studio."""

import argparse
from dataclasses import replace
import json
import os
from pathlib import Path
import shutil
import sys
from tempfile import TemporaryDirectory

from .scene import inspect_scene


def _inspect(args):
    report = inspect_scene(args.scene)
    if args.json:
        print(json.dumps(report, indent=2, ensure_ascii=False))
        return

    print(f"Scene: {report['scene_name'] or '(unknown)'}")
    print(f"Archive: {report['archive']}")
    print(f"Files: {len(report['files'])}")
    print(f"Beat data files: {len(report['beat_data'])}")
    for beat in report["beat_data"]:
        print(f"\n  {beat['file']}: {beat['entries']} timed entries, "
              f"{beat['targets']} targets, {beat['obstacles']} obstacles")
        if beat["first_time"] is not None:
            print(f"  Time range: {beat['first_time']}–{beat['last_time']} s")
        print(f"  Enemy types: {beat['enemy_types']}")
        print(f"  Obstacle types: {beat['obstacle_types']}")
        print(f"  Obstacle placements: {beat['obstacle_placements']}")
    for warning in report["warnings"]:
        print(f"Warning: {warning}")


def _generate(args):
    from .audio import DEMO_BPM, DEMO_DURATION, analyze_audio, make_demo, convert_to_ogg
    from .export import write_scene
    from .generate import plan

    if args.output.exists():
        raise ValueError(f"Output already exists: {args.output}")
    with TemporaryDirectory(prefix="gunkata-") as directory:
        folder = Path(directory)
        source = args.audio
        if source is None:
            source = folder / "practice.wav"
            make_demo(source)
            duration, bpm, offset = DEMO_DURATION, DEMO_BPM, 0
        else:
            analysis = analyze_audio(source)
            duration, bpm, offset = analysis.duration, analysis.bpm, analysis.offset
            print(f"Estimated {bpm:g} BPM, first beat at {offset:g} s ({analysis.confidence}).")
        if args.bpm is not None:
            bpm = args.bpm
            offset = 0 if args.offset is None else args.offset
        elif args.offset is not None:
            offset = args.offset
        title = args.title or (args.audio.stem[:72] if args.audio else "Practice Circuit")
        draft = plan(duration=duration, bpm=bpm, offset=offset, profile=args.profile,
                     density=args.density, seed=args.seed)
        encoded = folder / "song.ogg"
        convert_to_ogg(source, encoded)
        write_scene(args.output, draft, title=title, audio_path=encoded)
    print(f"Remix ZIP created: {args.output}")


STOCK_SUFFIX = " (stock)"


def _cinematic(args):
    from .audio import analyze_audio, convert_to_ogg
    from .cinematic import TITLE, draft, siege_draft, stage
    from .cinematic_audio import write_cinematic_score
    from .export import write_scene

    if args.output.exists() and not args.overwrite:
        raise ValueError(f"Output already exists: {args.output}. Add --overwrite to replace it.")
    if (args.track is None) != (args.audio is None):
        raise ValueError("Use --track and --audio together for a private song build.")
    if args.stock and args.modkit:
        raise ValueError("--stock and --modkit are opposites. The Gunkata build is the default: leave both out for it.")
    if args.stock and args.track is None:
        raise ValueError("--stock goes with --track: Night Run and Iron Siege only have a stock-game build.")
    if args.battlefield and (args.track or args.motion):
        raise ValueError("Use --battlefield alone for the original score, or --track emperor with your audio.")
    with TemporaryDirectory(prefix="gunkata-film-") as directory:
        folder = Path(directory)
        if args.track is None:
            source = folder / "score.wav"
            write_cinematic_score(source, siege=args.battlefield)
            arrangement = siege_draft() if args.battlefield else draft()
            title = "Iron Siege" if args.battlefield else TITLE
            artist = "Gunkata"
            if args.battlefield:
                from .battlefield import battlefield

                scenery = battlefield(arrangement)
            else:
                scenery = stage(arrangement, motion=args.motion)
        else:
            from .scenes import SONGS, song_scene

            if args.motion:
                raise ValueError("The moving bike cue belongs to Night Run.")
            from .scenes import ENDS, resolve_track

            track = resolve_track(args.track)
            if track not in SONGS:
                raise ValueError(f"No level named {track}. Registered: {', '.join(SONGS)}.")
            source = args.audio
            ends = ENDS.get(track)
            if ends and analyze_audio(source).duration > ends + 0.25:
                # The level ends before the recording does: its song is the recording up to there, faded out.
                from .audio import cut_short
                cut = folder / "song-cut.wav"
                cut_short(source, cut, ends)
                source = cut
                print(f"The level ends at {ends:.2f} s: the song is cut there with a short fade.")
            arrangement, scenery, review = song_scene(track, analyze_audio(source).duration, accents=args.accents,
                                                      modkit=not args.stock, difficulty=args.difficulty,
                                                      places_only=args.places_only)
            print(review)
            title, artist = SONGS[track]
            if args.difficulty != "Hard":
                # The game loads one chart per scene (docs/format.md), so an easier chart is its own scene.
                title += f" ({args.difficulty})"
            if args.stock:
                # The Gunkata build carries the plain title; the stock-game one is the marked variant.
                title += STOCK_SUFFIX

        if args.classic_targets:
            scenery = replace(scenery, enemy_set="Normal", packs=())
        encoded = folder / "song.ogg"
        convert_to_ogg(source, encoded)
        variants = None
        # The new file is complete before it takes the old one's place.
        fresh = folder / "scene.zip"
        write_scene(fresh, arrangement, title=args.title or title, artist=artist,
                    audio_path=encoded, stage=scenery, variants=variants)
        if args.output.exists() and not args.overwrite:
            raise ValueError(f"Output already exists: {args.output}. Add --overwrite to replace it.")
        shutil.copyfile(fresh, args.output)
        # A level's own enemy packs travel beside the ZIP, never in it: "Name.zip" and "Name.packs/<id>/".
        from . import packkit

        beside = packkit.copy_beside(getattr(scenery, "packs", ()), args.output)
    print(f"Cinematic Remix ZIP created: {args.output}")
    if beside:
        print(f"Its enemy packs are beside it, in {beside}: keep the two together. The game on the headset needs "
              "them added before the level plays (the desktop app does it when it sends the level; "
              "modkit/README.md has the command).")


def _studio(args):
    from .studio import serve

    return serve(args.port, open_browser=not args.no_browser)


def _rhythm(args):
    from .rhythm import measure_rhythm

    features = measure_rhythm(args.audio, bpm=args.bpm, offset=args.offset, beat_file=args.beat_file)
    data = json.dumps(features, separators=(",", ":"), allow_nan=False)
    grid = features.get('grid')
    line = (f"grid: {grid['bpm']:.2f} BPM, offset {grid['offset']:.2f} s, "
            f"confidence {grid['confidence']}") if grid else 'grid: unavailable'
    print(line, file=sys.stderr if args.output is None else sys.stdout)
    if args.output is None:
        print(data)
    else:
        with args.output.open("x", encoding="utf-8") as stream:
            stream.write(data + "\n")
        print(f"Rhythm analysis saved to {args.output}")


def _chart(args):
    from .audio import analyze_audio, convert_to_ogg
    from .authoring import load_plan, plan_stage
    from .export import write_scene
    from .rhythm import compare_actions, planned_pacing

    if args.output.exists():
        raise ValueError(f"Output already exists: {args.output}")
    duration = analyze_audio(args.audio).duration
    draft = load_plan(args.plan, duration)
    if args.rhythm:
        aligned, off_attack = compare_actions(args.rhythm, draft)
        print(f"{aligned}/{len(draft['events'])} intended actions within 55 ms of an observed attack.")
        if off_attack:
            print("Review actions farther from an attack at " +
                  ", ".join(f"{at:.3f}s" for at in off_attack[:8]) + ".")
    stage = plan_stage(draft)
    with TemporaryDirectory(prefix="gunkata-chart-") as folder:
        encoded = Path(folder) / "song.ogg"
        convert_to_ogg(args.audio, encoded)
        write_scene(args.output, draft, title=draft["title"], artist=draft["artist"],
                    audio_path=encoded, stage=stage)
    pacing = planned_pacing(draft)
    for name, shots, whips, moves in pacing["sections"]:
        print(f"{name} | {shots} shots, {whips} whips, {moves} ducks or sidesteps")
    start, end = pacing["movement_rest"]
    print(f"Rolling {pacing['window']}s peaks | {pacing['peak_attacks']} attacks, "
          f"{pacing['peak_movement']} ducks or sidesteps.")
    print(f"Longest gap between movement cues | {start:.2f}–{end:.2f}s, "
          f"with {pacing['attacks_during_rest']} attacks.")
    print(f"Authored Remix ZIP created: {args.output}")


def _setup(args):
    from .sequences import GAME_VERSION, cache_path, load, setup

    from . import packkit

    if args.game_file is None:
        print(f"{len(load())} enemy sequences in {cache_path()}")
        try:
            print(f"{len(packkit.load_skeletons())} enemy skeletons in {packkit.skeletons_path()}")
        except packkit.SkeletonsMissing:
            print(f"No enemy skeletons yet ({packkit.skeletons_path()}): they are only needed to make your own enemies. "
                  "Run setup --game-file again with the original game file to read them.")
        return
    print(f"Reading {args.game_file} ({_setup_cost(args.game_file)})...")
    path, count = setup(args.game_file, force=args.force)
    print(f"{count} enemy sequences of Pistol Whip {GAME_VERSION} saved to {path}")
    if not args.force:
        print(f"The file is the {GAME_VERSION} original, or a Gunkata build of it: that was the version check.")
    # The joints of the game's skeletons, for levels that bring their own enemies (docs/packs.md). They are read
    # from the original file only; without them everything but `pack build` works.
    try:
        path, count = packkit.setup_skeletons(args.game_file)
        print(f"{count} enemy skeletons saved to {path} (for making your own enemies: docs/packs.md)")
    except (packkit.PackKitError, AssertionError, KeyError) as error:
        print(f"The enemy skeletons were not read ({error}). They are only needed to make your own enemies; "
              "run this again with the original game file to read them.")


def _setup_cost(game_file):
    """What reading the game file takes: the file is only read, and its game data is copied out for the read."""
    import tempfile
    import zipfile

    from .sequences import DATA_NAME

    try:
        with zipfile.ZipFile(game_file) as archive:
            size = archive.getinfo(DATA_NAME).file_size
    except (OSError, KeyError, zipfile.BadZipFile):
        return "read only"
    return (f"read only, a few seconds on a fast disk; copies {size / 1e9:.1f} GB of it to the temporary folder "
            f"{tempfile.gettempdir()} and deletes that copy afterwards")


def _new_level(args):
    from .levels.scaffold import scaffold

    title = f"{args.title} - {args.world}" if args.world else args.title
    module, test = scaffold(args.key, title, args.artist, bpm=args.bpm, offset=args.offset,
                            description=args.description)
    print(f"Level {args.key} ({title!r}) written and registered. No other file needs editing.")
    print(f"  {module}: chart stub, lighting family, road and lamp posts, registration (LEVEL)")
    print(f"  {test}: a test that builds it")
    print("Build it (the Gunkata build; add --stock and name the file \"... (stock).zip\" for the stock game):")
    print(f'  python3 -m gunkata cinematic "local-scenes/{title}.zip" --track {args.key} --audio "song.mp3"')
    print("Test it:")
    print(f"  python3 -m unittest discover -s tests -p test_level_{args.key}.py")
    print("It has a default cover until gunkata/covers/" + args.key + ".png exists (tools/make_cover.py).")


def _pack_targets(target):
    """The pack folders a command line names: a level key (every pack under gunkata/levels/KEY/packs/) or a path."""
    from . import packkit

    path = Path(target)
    if path.exists():
        return [path]
    folder = packkit.LEVELS / target / "packs"
    found = sorted(entry for entry in folder.iterdir() if (entry / "pack.json").is_file()) if folder.is_dir() else []
    if not found:
        raise ValueError(f"{target} is neither a pack (a folder or a zip) nor a level with packs in {folder}. "
                         f"Build the level's pack first: python3 -m gunkata pack build {target}")
    return found


def _pack_report(path):
    from . import packkit

    pack = packkit.load_pack(path)
    print(f"{pack.id} {pack.version}  \"{pack.name}\" by {pack.author}  sha256 {pack.sha256}")
    print(f"  {pack.bytes} bytes, {pack.triangles} triangles; provides "
          + ", ".join(pack.provides["enemy_sets"] + pack.provides["prop_materials"]))
    for name, slot, base, triangles, death in packkit.stats(pack):
        print(f"  {name} / {slot}: {base}, {triangles} triangles" + (f", death: {death}" if death else ""))
    warnings = packkit.readability(path)
    for warning in warnings:
        print(f"  ? {warning}")
    return pack, warnings


def _hex_rgb(text):
    text = text.strip().lstrip("#")
    if len(text) != 6:
        raise argparse.ArgumentTypeError(f"{text!r} is not RRGGBB")
    try:
        return tuple(int(text[i:i + 2], 16) for i in (0, 2, 4))
    except ValueError:
        raise argparse.ArgumentTypeError(f"{text!r} is not RRGGBB") from None


def _drawing_options(parser):
    """--headset, --glow and --background, for `pack build` and `pack preview`."""
    parser.add_argument("--headset", action="store_true",
                        help="Draw the headset-style review sheet: dim tinted silhouettes, only glow parts bright, "
                             "near and at fighting distance (about 40 px tall).")
    parser.add_argument("--glow", type=_hex_rgb, metavar="RRGGBB", help="The level's glow colour for GLOW parts.")
    parser.add_argument("--background", type=_hex_rgb, metavar="RRGGBB",
                        help="Backdrop of the --headset sheet (default a mid grey).")


def _preview_options(args):
    """packkit.preview keyword arguments from --headset, --glow and --background."""
    return {"headset": args.headset, "glow": args.glow, "background": args.background}


def _pack(args):
    from . import packkit

    try:
        if args.action == "new":
            from .levels.scaffold import scaffold_enemies

            module = scaffold_enemies(args.key, args.id, args.set, name=args.name, author=args.author, based_on=args.based_on)
            print(f"{module}: three enemy tiers that build as they stand (enemy_pack()).")
            print(f"Build and look at them:\n  python3 -m gunkata pack build {args.key}\n"
                  f"  python3 -m gunkata pack preview {args.key} local-scenes/{args.key}-enemies.png")
            print(f"Then give LEVEL in gunkata/levels/{args.key}.py:\n"
                  f"  modkit_enemy_set='{args.set}', packs=('{args.key}/packs/{args.id}',)")
        elif args.action == "build":
            from importlib import import_module

            build = None
            for name in (f"{args.key}_enemies", args.key):
                try:
                    build = getattr(import_module(f"gunkata.levels.{name}"), "enemy_pack", None)
                except ModuleNotFoundError as error:
                    if error.name != f"gunkata.levels.{name}":
                        raise
                if build:
                    break
            if build is None:
                raise ValueError(f"No enemy_pack() in gunkata/levels/{args.key}_enemies.py or {args.key}.py. "
                                 f"Start one: python3 -m gunkata pack new {args.key} --id yourname.packname --set SetName")
            made = build()
            folder = packkit.level_pack_folder(args.key, made.id)
            made.write(folder)
            print(f"Pack written to {folder} and accepted by the mod kit's reader.")
            _pack_report(folder)
            if args.preview:
                print("\n".join("  " + note for note in packkit.preview(folder, args.preview, **_preview_options(args))))
                print(f"Preview: {args.preview}")
        elif args.action == "validate":
            for target in args.targets:
                for path in _pack_targets(target):
                    _pack_report(path)
                    print(f"  valid: {path}")
        elif args.action == "preview":
            paths = _pack_targets(args.target)
            for index, path in enumerate(paths):
                output = args.output if len(paths) == 1 else args.output.with_name(f"{args.output.stem}-{index + 1}{args.output.suffix}")
                print("\n".join(packkit.preview(path, output, **_preview_options(args))))
                print(f"Preview: {output}")
        else:
            _, bases = packkit.reader()
            try:
                skeletons = packkit.load_skeletons()
            except packkit.SkeletonsMissing:
                skeletons = {}
                print("(Run `setup --game-file` to read the skeletons: then this lists each base's height.)")
            for name, base in bases.BASES.items():
                bounds = skeletons.get(name, {}).get("bounds")
                extras = [f"guns: {'/'.join(base['guns'])}" if base["guns"] else "", "shield" if "shield" in base else "",
                          f"parts: {', '.join(base['parts'])}" if base.get("parts") else "", "mount" if "mount" in base else "",
                          f"ragdoll: {base['ragdoll']}", f"death: {'/'.join(base['death'])}" if base["death"] else ""]
                print(f"{name:16} slot {base['slot']:14} " + (f"{len(base['bones'])} bones" if base["bones"] else "static parts")
                      + (f", stock model {bounds[1][1] - bounds[0][1]:.2f} m tall" if bounds else "")
                      + "; " + "; ".join(extra for extra in extras if extra))
                if args.bones and base["bones"]:
                    print("    " + " ".join(base["bones"]))
    except packkit.PackKitError as error:
        raise ValueError(str(error)) from error


def _parser():
    parser = argparse.ArgumentParser(prog="gunkata", description="Build and inspect Pistol Whip Remix drafts.")
    commands = parser.add_subparsers(dest="command", required=True)
    studio = commands.add_parser("studio", help="Open the local editor.")
    studio.add_argument("--port", type=int, default=8787)
    studio.add_argument("--no-browser", action="store_true", help="Print the URL without opening it.")
    studio.set_defaults(run=_studio)

    inspect = commands.add_parser("inspect", help="Inspect a Remix ZIP.")
    inspect.add_argument("scene", help="Path to a Pistol Mix scene ZIP.")
    inspect.add_argument("--json", action="store_true", help="Print a machine-readable report.")
    inspect.set_defaults(run=_inspect)

    generate = commands.add_parser("generate", help="Generate an experimental Remix ZIP.")
    generate.add_argument("output", type=Path, help="Where to write the new ZIP.")
    generate.add_argument("--audio", type=Path, help="Use a local track. Omit for the original practice loop.")
    generate.add_argument("--title")
    generate.add_argument("--bpm", type=float)
    generate.add_argument("--offset", type=float, help="First beat in seconds.")
    generate.add_argument("--profile", choices=("cardio", "intervals", "legs"), default="cardio")
    generate.add_argument("--density", type=float, default=1)
    generate.add_argument("--seed", type=int, default=0)
    generate.set_defaults(run=_generate)

    cinematic = commands.add_parser("cinematic", help="Build a scene with authored set pieces.")
    cinematic.add_argument("output", type=Path, help="Where to write the new ZIP.")
    cinematic.add_argument("--track",
                           help="A level: derezzed, genesis, emperor, or your own in gunkata/levels/ (new-level), "
                                "charted to a recording you supply with --audio.")
    cinematic.add_argument("--audio", type=Path, help="Path to your recording of the selected song.")
    cinematic.add_argument("--title")
    cinematic.add_argument("--places-only", action="store_true", help="Omit chart events and shared chart dressing; "
                           "level-owned dressing requires the builder to check places_only().")
    cinematic.add_argument("--stock", action="store_true",
                           help="Build the stock-game version of --track, for a game without Gunkata's patch: the "
                                "game's own enemies and obstacles, and \" (stock)\" after the title. Without it the "
                                "build is the Gunkata one (new enemies, colours, invisible rising obstacles), which "
                                "is the only kind the desktop app and the public index carry.")
    cinematic.add_argument("--modkit", action="store_true",
                           help="Accepted and ignored: the Gunkata (mod-kit) build is the default.")
    cinematic.add_argument("--accents", type=Path,
                           help="Accent map from tools/listen.py: report strikes and shots that land on nothing, "
                                "and light the scene from it.")
    cinematic.add_argument("--difficulty", choices=("Easy", "Normal", "Hard"), default="Hard",
                           help="Chart to pack for --track: Hard as written, or Normal or Easy thinned from it.")
    cinematic.add_argument("--motion", action="store_true", help="Enable the experimental bike overtake cue.")
    cinematic.add_argument("--battlefield", action="store_true", help="Build Iron Siege with its original score.")
    cinematic.add_argument("--classic-targets", action="store_true",
                           help='Write the enemy set "Normal" whatever the level names: the fallback when a level '
                                "with an untested enemy set does not load (docs/worlds.md).")
    cinematic.add_argument("--overwrite", action="store_true",
                           help="Replace the output file if it exists: for rebuilding while you fix a level.")
    cinematic.set_defaults(run=_cinematic)

    rhythm = commands.add_parser("rhythm", help="Analyze a local recording for an authored chart.")
    rhythm.add_argument("audio", type=Path, help="Local audio file.")
    rhythm.add_argument("-o", "--output", type=Path, help="Write a JSON file instead of printing it.")
    rhythm.add_argument("--bpm", type=float, help="Override the estimated tempo.")
    rhythm.add_argument("--offset", type=float, help="Override the first beat in seconds.")
    rhythm.add_argument("--beat-file", type=Path, help="Optional Beat This! beat/downbeat TSV.")
    rhythm.set_defaults(run=_rhythm)

    chart = commands.add_parser("chart", help="Validate an authored JSON plan and build its Remix ZIP.")
    chart.add_argument("plan", type=Path, help="Authored JSON plan.")
    chart.add_argument("output", type=Path, help="Where to write the new ZIP.")
    chart.add_argument("--audio", required=True, type=Path, help="The local recording used to write the plan.")
    chart.add_argument("--rhythm", type=Path, help="Optional local rhythm JSON to check intended action timing.")
    chart.set_defaults(run=_chart)

    setup = commands.add_parser("setup", help="Read the enemy sequences out of your own copy of the game (once).")
    setup.add_argument("--game-file", type=Path,
                       help="Your own main.2105.com.cloudheadgames.pistolwhip.obb, wherever it is on disk "
                            "(it is only read, not copied or changed). Omit to report what is already extracted.")
    setup.add_argument("--force", action="store_true", help="Try a game file that is not the supported version.")
    setup.set_defaults(run=_setup)

    pack = commands.add_parser("pack", help="Make, check and draw a level's own enemies (docs/packs.md).")
    actions = pack.add_subparsers(dest="action", required=True)
    made = actions.add_parser("new", help="Scaffold gunkata/levels/KEY_enemies.py: three enemy tiers that build.")
    made.add_argument("key", help="The level's key.")
    made.add_argument("--id", required=True, help="The pack's id: yourname.packname, lower case.")
    made.add_argument("--set", required=True, help="The enemy set's name, CamelCase: what the level names.")
    made.add_argument("--name", help="The pack's name for people (default: the set's name).")
    made.add_argument("--author", default="Unknown")
    made.add_argument("--based-on", choices=("Normal", "Robots"), default="Normal",
                      help="The stock set the new one copies: its unfilled slots, sounds and skeletons.")
    built = actions.add_parser("build", help="Run the level's enemy_pack() and write gunkata/levels/KEY/packs/<id>/.")
    built.add_argument("key")
    built.add_argument("--preview", type=Path, help="Also draw every enemy to this PNG.")
    _drawing_options(built)
    checked = actions.add_parser("validate", help="Check packs with the mod kit's own reader and for readability.")
    checked.add_argument("targets", nargs="+", metavar="KEY_OR_PATH")
    drawn = actions.add_parser("preview", help="Draw every enemy of a pack: front, three-quarter, back.")
    drawn.add_argument("target", metavar="KEY_OR_PATH")
    drawn.add_argument("output", type=Path)
    _drawing_options(drawn)
    listed = actions.add_parser("bases", help="List the stock prefabs an enemy can be built on.")
    listed.add_argument("--bones", action="store_true", help="Also print each base's bone names.")
    pack.set_defaults(run=_pack)

    new = commands.add_parser("new-level", help="Scaffold a minimal level that builds, registered under a new key.")
    new.add_argument("key", help="Short name for --track: lower-case letters, digits and underscores.")
    new.add_argument("--title", required=True, help="The song's title.")
    new.add_argument("--artist", required=True, help='The song\'s artist ("Unknown artist" if nobody knows).')
    new.add_argument("--world", help='Name of the world, added to the title: "Song - World".')
    new.add_argument("--bpm", type=float, default=120.0, help="Tempo from tools/listen.py (default 120).")
    new.add_argument("--offset", type=float, default=0.0, help="Seconds of the first beat (default 0).")
    new.add_argument("--description", help="One sentence shown in the game's menu.")
    new.set_defaults(run=_new_level)
    return parser


def main(argv=None):
    arguments = list(sys.argv[1:] if argv is None else argv)
    # The hearing tools (docs/hearing.md) and the paper design have their own command lines.
    if arguments and arguments[0] == "hear":
        from .hear.cli import main as hear
        return hear(arguments[1:])
    if arguments and arguments[0] == "places":
        from .places.cli import main as places
        return places(arguments[1:])
    if arguments and arguments[0] == "design":
        from .design.cli import main as design
        return design(arguments[1:])
    # The study readers (docs/study.md) and the gates (docs/gates.md) have their own command lines too.
    if arguments and arguments[0] == "study":
        from .study.cli import main as study
        return study(arguments[1:])
    if arguments and arguments[0] == "gates":
        from .gates.cli import main as gates
        return gates(arguments[1:])
    # Keep the first prototype's direct ZIP invocation working.
    if arguments and arguments[0] not in ("studio", "inspect", "generate", "cinematic", "rhythm", "chart", "setup",
                                              "new-level", "pack", "-h", "--help"):
        arguments.insert(0, "inspect")
    args = _parser().parse_args(arguments)
    from .sequences import ExtractionError, SequencesMissing

    try:
        return args.run(args) or 0
    except (OSError, ValueError, ExtractionError, SequencesMissing) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
