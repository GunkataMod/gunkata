# Gunkata: guide for AI assistants

The guide for any AI coding assistant working in this repository (Codex, Cursor, Gemini, Claude and others) is [CLAUDE.md](CLAUDE.md). Read it first and follow its workflow in order: set up, listen, draft, design, check, build, send, ask the human.

It is kept in one file so that the instructions cannot drift apart. Nothing in it is specific to one assistant.

The rules that do not bend, repeated here because they matter most:

- Nothing of the game's and no music goes into the repository. `local-scenes/` and `local-data/` are git-ignored; keep audio, the game file and anything derived from them there.
- The player supplies the song and owns the game. Do not download either for them.
- Ask the person for the link to the exact recording when a level is made, and record it. A level is not packed for sharing or submitted without it.
- A level that uses enemies, colours or effects that are not in Gunkata yet cannot be submitted as a level file alone: open a pull request on the Gunkata repository with the changes to the mod kit when the person asks, and have them put its link in the submission. The level is added to the library after the kit change is released.
- Say which checks you ran. A level that was only built and checked at a desk has not been tested in a headset.
- Run `python3 -m unittest discover -s tests` before calling work finished.
