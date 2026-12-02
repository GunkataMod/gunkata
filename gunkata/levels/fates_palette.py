"""Materials of the level `fates` by role, and the constants every module of the level shares.

The stock game has only the palette-tinted materials; the mod kit adds paints that keep their colour and flat
colours that read as light. `rock` and `hull` are left on the palette on purpose: bare rock and the shaft's walls
take the act's main colour, so each place tints its own stone.
"""
from ..modelkit import (BODY, FLAT_BLUE, FLAT_BONE, FLAT_GOLD, FLAT_RED, GLOW, INVERT, PAINT_BLACK, PAINT_BLUE, PAINT_BONE,
                        PAINT_GOLD, PAINT_GREEN, PAINT_GUNMETAL, PAINT_RED, PAINT_WHITE, prop)

# The laser walls' panes in a mod-kit build. 'glass': see-through, as in the film: a pane of red glass (the kit's
# glass kind, alpha-blended) with a heart of added red light (the additive kind) over it. 'solid': the opaque flat red
# panes the level had before the kit could draw see-through ones; build with it if the glass draws wrong in the
# headset (and the corridor's gates go back to opening early for the droids behind them). Stock builds are opaque.
GATES = 'glass'

SPEED = 3.0
TINY, FULL = (.001, .001, .001), (1, 1, 1)
AWAY = (0, -90, 0)                  # where a moving part waits: far under the ground


class Palette:
    def __init__(self, modkit=True):
        pick = lambda paint, plain=BODY: paint if modkit else plain
        self.modkit = modkit
        self.steel = pick(PAINT_GUNMETAL)       # the reactor's plating, gantries, machinery
        self.black = pick(PAINT_BLACK)
        self.white = pick(PAINT_WHITE)          # the reactor's pale panels, the sea city's domes and ribs
        self.bone = pick(PAINT_BONE)            # sand of the sea floor, droid figures
        self.gold = pick(PAINT_GOLD)            # brass of the sea city, warning bands
        self.red = pick(PAINT_RED)              # the monster's throat, warning paint
        self.navy = pick(PAINT_BLUE)            # deep water things, the gallery's floor
        self.green = pick(PAINT_GREEN)          # kelp
        self.rock = BODY                        # takes the palette: it is the land
        # Light.
        self.glow, self.hot = GLOW, INVERT      # the act's glow colour; fire and bursts
        self.laser = pick(FLAT_RED, INVERT)     # the laser gates, the destroyers' bolts, the helmet's eyes
        # The laser walls' panes, materials of the level's own pack: the field, and a brighter heart across its middle.
        # See-through ('glass'): red glass the droids and the hall show through, with added red light for its heart.
        # Solid: two unlit reds, deep for the field and brighter for the heart.
        self.see_through = modkit and GATES == 'glass'
        if self.see_through:
            self.veil, self.haze = '(DoNotEdit)LiveMat_Glass_LaserWall', '(DoNotEdit)LiveMat_Additive_LaserGlow'
        else:
            self.veil = pick('(DoNotEdit)LiveMat_Flat_LaserVeil', INVERT)
            self.haze = pick('(DoNotEdit)LiveMat_Flat_LaserHeart', INVERT)
        self.blue = pick(FLAT_BLUE, GLOW)       # the reactor's light columns, the sea city's seams
        self.lava = pick(FLAT_RED, INVERT)      # molten rock
        self.ember = pick(FLAT_GOLD, INVERT)    # the hottest streaks in it, embers, hot metal
        self.pale = pick(FLAT_BONE, GLOW)       # white light


def behind(script, fired, z, margin=4.0, least=.5):
    """Seconds to wait after `script` (fired at `fired` s) before its node is put back at rest (Node.tween's
    `restore`): once the player is `margin` metres past `z`, so it happens out of view behind them. A level played
    again without relaunching the game starts from the state the last run left (docs/worlds.md, "Set pieces must
    survive a replay"). Stage the prop with `until` past `passed(z, margin)` so it is still awake then."""
    length = sum(step[-1] for step in script)
    return max(least, passed(z, margin) - fired - length)


def passed(z, margin=4.0):
    """The moment the player is `margin` metres past `z`."""
    return (z + margin) / SPEED


def entry(root):
    return prop(root.name, root)


# A test, not the default: keep the gates' and panes' props loaded to the end of the level. The restart probe showed
# that props in their culling range are put back on an in-level restart; a prop already culled out was never tested,
# and the curtains went missing only after such a restart. Set GUNKATA_FATES_AWAKE=1 to build the test variant.
import os as _os
KEEP_AWAKE = _os.environ.get('GUNKATA_FATES_AWAKE') == '1'


def awake(until):
    return 1000.0 if KEEP_AWAKE else until
