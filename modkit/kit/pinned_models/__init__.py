"""The model-building code the mod kit generates its meshes from, pinned.

``imperium.py`` and ``modelkit.py`` are copies (under a three-line header comment) of ``gunkata/imperium.py`` and ``gunkata/modelkit.py``
as they were when the reference builds in ``modkit/known_builds.json`` were made. The Marine and
Program meshes the kit writes into the game file are generated from them, so any change here
changes the sha256 of every patched file built afterwards. The kit imports these copies and never
the ``gunkata`` package: level art can be edited freely without moving the patch hashes.

Do not edit these files for level work. Update them only when the kit's own models are meant to
change, and then in one step:

1. copy the new ``imperium.py`` and ``modelkit.py`` from ``gunkata/`` over the ones here, keeping the header comment;
2. bump ``KIT_VERSION`` in ``modkit/gunkata_modkit.py``;
3. build with and without ``--gun-entry``, run ``verify``, and record the new hashes in
   ``known_builds.json`` (a new entry under ``files`` and the value under ``reference_builds``),
   with the new ``pinned_models_sha256`` that ``modkit/test_cli.py`` reports.

``modkit/test_cli.py`` fails when these files no longer match the recorded digest, and, given the
original game file, when the default build no longer has the recorded hash.
"""
