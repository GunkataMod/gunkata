"""Themed shells that stand around the game's own pillars and bars.

Only the "Rocks" obstacle set can raise an obstacle out of the ground at the last
moment (see docs/format.md), and its pillars and bars are boulders. A scene that
needs rising obstacles therefore uses Rocks and hides every ordinary obstacle
inside a shell in its own style. Shells are a little larger than the colliders
all round and never lower than a bar's underside, so what the player dodges is
what they see.
"""
from .modelkit import BODY, GLOW, Node, prop

# 'basilica' is for mod-kit builds only: it is painted with the patched game's materials.
STYLES = ('grid', 'hotel', 'basilica')
CENTRES = {'Left': -.375, 'Right': .375, 'Center': 0.0, 'FarLeft': -.6, 'FarRight': .6,
           'EvenMoreLeft': -.7, 'EvenMoreRight': .7}
# The boulder inside is 0.84 m across and the collider 0.75 m. The shell is as thin as it can be
# and still hide the rock: every extra centimetre is lean the player makes for nothing.
WIDE = .86
UNDERSIDE = {'LimboShort': 1.375, 'LimboTall': 1.525}


def _basilica_pillar(wide):
    """A crimson-lacquered pier with gold bands and a bone death's head on a black plaque at eye height. No part
    is wider than the collider.

    Crimson, not bone: the first headset footage showed bone piers as white on the pale stone, and an enemy beside
    one hard to read. The level's stone is never red (FAMILIES['emperor']), so the pier stands off every wall."""
    from .imperium import skull
    from .modelkit import PAINT_BLACK, PAINT_BONE, PAINT_GOLD, PAINT_RED

    root = Node('ShellBasilicaPillar')
    stone, gold, dark = root.shape(PAINT_RED), root.shape(PAINT_GOLD), root.shape(PAINT_BLACK)
    bone = root.shape(PAINT_BONE)
    stone.box((0, 2.0, 0), (wide, 4.0, wide))
    gold.box((0, 4.07, 0), (wide, .14, wide))
    front = -wide / 2
    for y in (.45, 2.95):
        gold.box((0, y, front - .012), (wide, .12, .024))
    dark.box((0, 1.72, front - .008), (wide - .16, .9, .016))
    skull(bone, dark, at=(0, 1.55, front - .016), scale=.62, depth=.03)
    return prop(root.name, root)


def _basilica_bar(kind):
    """A crimson lintel on two piers, exactly over the bar's colliders, with a gold edge to get under."""
    from .imperium import aquila
    from .modelkit import FLAT_GOLD, PAINT_GOLD, PAINT_RED

    root = Node(f'ShellBasilica{kind}')
    stone, gold, icon = root.shape(PAINT_RED), root.shape(PAINT_GOLD), root.shape(FLAT_GOLD)
    low = UNDERSIDE[kind]
    stone.box((0, low + .40, 0), (4.0, .80, .76))
    for x in (-1.625, 1.625):
        stone.box((x, low / 2, 0), (.75, low, .76))
        gold.box((x, low - .10, -.392), (.75, .10, .024))
        gold.box((x, .30, -.392), (.75, .10, .024))
    gold.box((0, low + .05, -.392), (2.5, .10, .024))          # the edge to get under
    aquila(icon, at=(0, low + .46, -.385), scale=1.25, depth=.03)
    return prop(root.name, root)


def basilica_piers(kind='LimboShort'):
    """The two piers of a basilica bar without its lintel, for a bar that rises unseen inside a prop.

    The prop comes down across them as the lintel. Without them the bar's end posts, which
    collide like the rest of it, would have nothing to show where they are.
    """
    from .modelkit import PAINT_GOLD, PAINT_RED

    root = Node(f'ShellBasilicaPiers{kind}')
    stone, gold = root.shape(PAINT_RED), root.shape(PAINT_GOLD)
    low = UNDERSIDE[kind]
    for x in (-1.625, 1.625):
        stone.box((x, low / 2, 0), (.75, low, .76))
        gold.box((x, low - .10, -.392), (.75, .10, .024))
        gold.box((x, .30, -.392), (.75, .10, .024))
    return prop(root.name, root)


def _pillar(style, WIDE=WIDE):
    if style == 'basilica':
        return _basilica_pillar(WIDE)
    root = Node(f'Shell{style.title()}Pillar')
    body, light = root.shape(BODY), root.shape(GLOW)
    body.box((0, 2.07, 0), (WIDE, 4.14, WIDE))
    if style == 'grid':
        for x in (-WIDE / 2, WIDE / 2):
            light.box((x, 2.05, -WIDE / 2), (.03, 4.0, .03))
        light.box((0, 4.16, 0), (.7, .04, .7))
    else:
        light.box((0, 2.6, -WIDE / 2 - .01), (.5, .08, .02))
        light.box((0, .5, -WIDE / 2 - .01), (.5, .05, .02))
    return prop(root.name, root)


def _bar(style, kind):
    if style == 'basilica':
        return _basilica_bar(kind)
    root = Node(f'Shell{style.title()}{kind}')
    body, light = root.shape(BODY), root.shape(GLOW)
    low = UNDERSIDE[kind] - .03
    body.box((0, (low + 2.46) / 2, 0), (4.5, 2.46 - low, 1.0))
    for x in (-1.68, 1.68):
        body.box((x, low / 2, 0), (1.14, low, 1.0))
    light.box((0, low + .04, -.51), (2.2, .06, .03))        # the edge to get under
    if style == 'grid':
        for x in (-1.1, 1.1):
            light.box((x, low / 2, -.51), (.04, low, .03))
    else:
        light.box((0, 2.2, -.51), (3.6, .06, .03))
    return prop(root.name, root)


def shells(style, beat_data, wide=WIDE):
    """Return (models, placements) covering every ordinary obstacle in the chart.

    `wide` is the pillar shell's width: 0.86 m to hide a Rocks boulder, or exactly the
    0.75 m collider when the obstacle inside is invisible (the mod kit's "Hidden" set).
    """
    if style not in STYLES:
        raise ValueError(f'Unknown shell style {style}.')
    models, names, placements = [], {}, []
    for row in beat_data:
        z = float(row['time']) * 3.0 + .5
        for obstacle in row['obstacles']:
            kind = obstacle['type']
            if kind not in names:
                model = _pillar(style, wide) if kind == 'Sidestep' else _bar(style, kind)
                models.append(model)
                names[kind] = model['key']
            x = CENTRES[obstacle['placement']] if kind == 'Sidestep' else 0.0
            placements.append({'name': names[kind], 'point': f'{x:.4g},0,{z:.6g},0,0,0,1', 'scale': '1,1,1'})
    return models, placements
