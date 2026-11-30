"""Probe - Marines (level key `probe_marines`): `probe_programs.py` with the kit's Marines set.

    python3 -m gunkata cinematic "local-scenes/Probe - Marines.zip" --track probe_marines --audio song.mp3

Desktop checks only. It is a test fixture, not a level to share.
"""
from . import Level
from . import probe_programs as probe

KEY = 'probe_marines'


def build(duration, modkit=False):
    return probe.build(duration, modkit=modkit, key=KEY)


LEVEL = Level(
    key=KEY,
    title='Probe - Marines',
    version='1.0.0',
    artist='Gunkata',
    builder=build,
    enemy_set='Normal',                             # the --stock build
    modkit_enemy_set='Marines',                     # the Gunkata build: the kit's Marine troopers
    shell_style='basilica',
    downbeat=0,
    briefing=(4, 'A test fixture: every kind of the Marines set, alone, then one pillar and one duck bar.'),
    perch_style='basilica',
    family=probe.FAMILY,
    districts=((9, .45, 12),) * len(probe.FAMILY.acts),
)
