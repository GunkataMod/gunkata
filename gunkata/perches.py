"""Something for an elevated enemy to stand on, in each scene's own style."""
from .modelkit import BODY, GLOW, INVERT, PAINT_BONE, PAINT_GOLD, PAINT_GUNMETAL, Node, prop

# 'reliquary' is the basilica perch in the mod kit's paints: a bone capstone on a gunmetal prop.
STYLES = ('grid', 'hotel', 'basilica', 'reliquary')


def _perch(style, height, reach=0.0):
    """A small open deck. No rail and nothing in front of the feet: the player looks up
    at it from below, and anything solid at the edge hides the enemy standing on it.

    Its support is a thin pole behind the figure. `reach` moves the pole sideways on an
    arm, for a deck above the lane itself, so that nothing stands on the rail.
    """
    side = 'L' if reach < 0 else 'R' if reach > 0 else ''
    root = Node(f'Perch{style.title()}{height:g}{side}{abs(reach):g}'.replace('.', '_'))
    plate, lumen = root.shape(BODY), root.shape(GLOW if style != 'basilica' else INVERT)
    if style == 'reliquary':
        plate, lumen, cap = root.shape(PAINT_GUNMETAL), root.shape(PAINT_GOLD), root.shape(PAINT_BONE)
        cap.box((0, -.10, 0), (1.6, .20, 1.1))
        lumen.box((0, -.24, -.5), (1.0, .08, .06))
        thick = .16
        if reach:
            plate.box((reach / 2, -.2, .55), (abs(reach), .12, .12))
        plate.box((reach, -height / 2, .55), (thick, height, thick))
        return prop(root.name, root)
    if style == 'grid':
        # A hovering hex pad with a lit rim. It floats: no tether to hide anyone below.
        plate.lathe((0, -.10, 0), (0, 0, 0), ((0, .62), (1, .78)), sides=6)
        lumen.lathe((0, -.13, 0), (0, -.10, 0), ((0, .80), (1, .80)), sides=6)
        return prop(root.name, root)
    if style == 'hotel':
        # A cantilevered slab with a light strip under its lip.
        plate.box((0, -.07, 0), (1.5, .14, 1.0))
        lumen.box((0, -.16, -.47), (1.5, .05, .05))
        thick = .14
    else:
        # A broken capstone on an iron prop.
        plate.box((0, -.10, 0), (1.6, .20, 1.1))
        lumen.box((0, -.24, -.5), (.5, .08, .06))
        thick = .16
    if reach:
        plate.box((reach / 2, -.2, .55), (abs(reach), .12, .12))
    plate.box((reach, -height / 2, .55), (thick, height, thick))
    return prop(root.name, root)


def perches(style, positions):
    """Return (models, placements) for elevated enemy positions (x, y, z)."""
    if style not in STYLES:
        raise ValueError(f'Unknown perch style {style}.')
    models, name = [], {}
    placements, seen = [], set()
    for x, y, z in positions:
        spot = (round(x, 1), round(y, 1), round(z, 1))
        if spot in seen:
            continue
        seen.add(spot)
        # A pole must never stand in the lane: over it, carry the pole out to the side.
        reach = 0.0 if abs(x) >= 2.4 else round((3.5 - abs(x)) * (1 if x >= 0 else -1), 1)
        key = (reach, round(y, 1))
        if key not in name:
            model = _perch(style, key[1], reach)
            models.append(model)
            name[key] = model['key']
        placements.append({'name': name[key], 'point': f'{x:.4g},{y:.4g},{z + .25:.6g},0,0,0,1',
                           'scale': '1,1,1'})
    return models, placements
