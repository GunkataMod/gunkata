"""Command-line entry points for Gunkata and Gunkata Studio."""

import argparse
from dataclasses import replace
import json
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
            if args.track not in SONGS:
                raise ValueError(f"No level named {args.track}. Registered: {', '.join(SONGS)}.")
            source = args.audio
            arrangement, scenery, review = song_scene(args.track, analyze_audio(source).duration, accents=args.accents,
                                                      modkit=not args.stock, difficulty=args.difficulty)
            print(review)
            title, artist = SONGS[args.track]
            if args.difficulty != "Hard":
                # The game loads one chart per scene (docs/format.md), so an easier chart is its own scene.
                title += f" ({args.difficulty})"
            if args.stock:
                # The Gunkata build carries the plain title; the stock-game one is the marked variant.
                title += STOCK_SUFFIX

        if args.classic_targets:
            scenery = replace(scenery, enemy_set="Normal")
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
    print(f"Cinematic Remix ZIP created: {args.output}")


def _studio(args):
    from .studio import serve

    return serve(args.port, open_browser=not args.no_browser)


def _rhythm(args):
    from .rhythm import measure_rhythm

    features = measure_rhythm(args.audio, bpm=args.bpm, offset=args.offset, beat_file=args.beat_file)
    data = json.dumps(features, separators=(",", ":"), allow_nan=False)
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

    if args.game_file is None:
        print(f"{len(load())} enemy sequences in {cache_path()}")
        return
    print(f"Reading {args.game_file} ({_setup_cost(args.game_file)})...")
    path, count = setup(args.game_file, force=args.force)
    print(f"{count} enemy sequences of Pistol Whip {GAME_VERSION} saved to {path}")
    if not args.force:
        print(f"The file is the {GAME_VERSION} original, or a Gunkata build of it: that was the version check.")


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
    # Keep the first prototype's direct ZIP invocation working.
    if arguments and arguments[0] not in ("studio", "inspect", "generate", "cinematic", "rhythm", "chart", "setup",
                                              "new-level", "-h", "--help"):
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
