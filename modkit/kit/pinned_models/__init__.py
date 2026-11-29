"""The model-building code the mod kit generates its meshes from, pinned.

``imperium.py`` and ``modelkit.py`` are copies (under a three-line header comment) of ``gunkata/imperium.py`` and ``gunkata/modelkit.py``
as they were when the reference builds in ``modkit/known_builds.json`` were made. The Marine and
Program meshes in the kit's own asset packs (``modkit/packs/``) were generated from them, so a change here
changes those packs, and with them the sha256 of every patched file, once the packs are exported again. The
kit imports these copies and never the ``gunkata`` package: level art can be edited freely without moving the
patch hashes.

Do not edit these files for level work. Update them only when the kit's own models are meant to
change, and then in one step:

1. copy the new ``imperium.py`` and ``modelkit.py`` from ``gunkata/`` over the ones here, keeping the header comment;
2. run ``modkit/tools/export_packs.py`` to write ``modkit/packs/`` again, raise the ``version`` of the packs that
   changed, and record their new sha256 under ``builtin_packs`` in ``known_builds.json``;
3. bump ``KIT_VERSION`` in ``modkit/gunkata_modkit.py``;
4. build with and without ``--gun-entry``, run ``verify``, and record the new hashes in
   ``known_builds.json`` (a new entry under ``files`` and the values under ``reference_builds``),
   with the new ``pinned_models_sha256`` that ``modkit/test_cli.py`` reports.

Since kit 0.8 a build does not run this code: the meshes it made are data in ``modkit/packs/``. The code is here to
make those packs again, for ``verify``'s deep check of a default build, and for the desktop previews.

``modkit/test_cli.py`` fails when these files no longer match the recorded digest, and, given the
original game file, when the default build no longer has the recorded hash.
"""
