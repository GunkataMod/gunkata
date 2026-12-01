# Gunkata: guide for AI assistants

The guide for any AI coding assistant working in this repository (Codex, Cursor, Gemini, Claude and others) is [CLAUDE.md](CLAUDE.md). Read it first and follow its workflow in order: set up, listen, draft, design, check, build, send, ask the human.

It is kept in one file so that the instructions cannot drift apart. Nothing in it is specific to one assistant.

The rules that do not bend, repeated here because they matter most:

- Nothing of the game's and no music goes into the repository. `local-scenes/` and `local-data/` are git-ignored; keep audio, the game file and anything derived from them there.
- The player supplies the song and owns the game. Do not download either for them.
- Ask the person for the link to the exact recording when a level is made, and record it. A level is not packed for sharing or submitted without it.
- A level can bring its own enemies as an asset pack: plain data made with `python3 -m gunkata pack new|build|preview` (docs/packs.md, "Making your own enemies") and kept beside the level's code. It travels with the level and its submission. In the headset an enemy's colour is only a tint under the game's shimmer: make the tiers differ first by size and silhouette, one dominant body colour each, with a contrasting glow element; sculpt faces rather than paint them, make eyes glow, and judge every enemy in the headset view (`pack preview KEY OUT.png --headset`). A pull request on the Gunkata repository is only for what a pack cannot express (a new base mechanism, player guns, sounds), and only when the person asks.
- You cannot hear and cannot see the headset. Send sounds to the person as audio files, and renders of anything modelled after a reference beside that reference, before they go into a build; measurement finds differences, it never approves (CLAUDE.md, "Rules that do not bend").
- Say which checks you ran. A level that was only built and checked at a desk has not been tested in a headset.
- Run `python3 -m unittest discover -s tests` before calling work finished.
