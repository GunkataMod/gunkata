"""Original stonework for Scrap Basilica's ruined processional road."""

from math import acos, cos, pi, sin
from random import Random

from .cinematic import BODY_MATERIAL, GLOW_MATERIAL, _placement, _point, _prop, _transform
from .city import SolidMesh
from .export import WORLD_UNITS_PER_SECOND as SPEED
from .terrain import ROAD_Y

REPLACED_GATES = (45.8, 72.5, 210.2, 252.5, 267.2)
ROSE_NAME = 'BasilicaRoseHeart'
ROSE_SIGNAL = 'FortressExitBeacon'
CATHEDRAL_Z = 814.50
STANDARD_MATERIAL = '(DoNotEdit)LiveMat_PedestriansAlt'


def _prism(mesh, outline, near, far):
    """Extrude a convex polygon in the facade plane, with its joints exposed."""
    area = sum(x * next_y - next_x * y for (x, y), (next_x, next_y) in
               zip(outline, (*outline[1:], outline[0])))
    if area < 0:
        outline = outline[::-1]
    a = tuple((x, y, near) for x, y in outline)
    b = tuple((x, y, far) for x, y in outline)
    mesh.face(a[::-1])
    mesh.face(b)
    for i in range(len(a)):
        j = (i + 1) % len(a)
        mesh.face((a[i], a[j], b[j], b[i]))


def _gothic_point(span, spring, rise, thickness, side, part):
    tall_rise = max(span * 1.21, rise)
    centre = (tall_rise * tall_rise - span * span) / (2 * span)
    radius = centre + span + thickness
    angle = acos(centre / radius) * part
    return (side * (radius * cos(angle) - centre), spring + radius * sin(angle) * rise / tall_rise)


def _arch(mesh, x, span, spring, rise, rim, near, far, *, broken=None, blocks=8):
    """Set wedges along the two arcs of a pointed vault, preserving an open throat."""
    for side in (-1, 1):
        count = blocks if not broken else broken[0 if side < 0 else 1]
        for block in range(count):
            # The bevelled tips meet. Leave narrow joints between the other blocks.
            first = (block + .017) / blocks if block else 0
            end = (block + .983) / blocks if block + 1 < blocks else 1
            corners = [_gothic_point(span, spring, rise, edge, side, part)
                       for edge, part in ((0, first), (0, end), (rim, end), (rim, first))]
            _prism(mesh, tuple((px + x, py) for px, py in corners), near, far)


def _portal(mesh, span, spring, rise, *, broken=None):
    # Broad stone arches, two thinner receding profiles and separated column drums.
    _arch(mesh, 0, span + .52, spring, rise + .31, 1.55, -2.5, 2.9, broken=broken)
    _arch(mesh, 0, span + .22, spring, rise + .12, .61, -2.83, 2.18, broken=broken)
    _arch(mesh, 0, span, spring, rise, .33, -3.02, 1.55, broken=broken)
    for side in (-1, 1):
        x = side * (span + 1.09)
        mesh.box((x, .53, -.35), (1.99, 1.20, 6.6))
        mesh.box((x, spring - .12, -.2), (2.12, .48, 6.2))
        for i in range(5):
            bottom = .89 + i * (spring - 1.18) / 5
            height = (spring - 1.22) / 5
            mesh.box((x - .043 * side * (i % 2), bottom + height / 2, -.21),
                     (1.65 + .09 * (i % 2), height, 5.82))
        mesh.column(side * (span + .39), -2.72, ((.54, .34), (.94, .23),
                    (spring - .43, .22), (spring, .34)), 8)


def _tower_core(mesh, x, z, width, height, lean):
    rings = []
    for y, radius, shift in ((-.6, .59, 0), (1.78, .56, 0),
                             (height * .74, .47, .29 * lean), (height, .42, lean)):
        half = width * radius
        center = x + shift
        rings.append(((center - half, y, z - half), (center + half, y, z - half),
                      (center + half, y, z + half), (center - half, y, z + half)))
    mesh.face(rings[0])
    for previous, current in zip(rings, rings[1:]):
        for i in range(4):
            j = (i + 1) % 4
            mesh.face((previous[i], current[i], current[j], previous[j]))
    mesh.face(rings[-1][::-1])


def _courses(mesh, x, z, width, height, seed):
    """Add shallow, irregular stone courses where the blocks read at headset scale."""
    rng = Random(seed)
    rows = int(height / 1.26)
    for row in range(rows):
        y = .98 + row * 1.08
        front = z - width * (.57 - .13 * min(y / height, 1))
        offsets = (-.35, 0, .35) if row % 2 == 0 else (-.30, .20)
        for fraction in offsets:
            px = x + fraction * width + rng.uniform(-.07, .07)
            w = width * rng.uniform(.225, .32)
            chip = rng.uniform(.07, .20)
            profile = ((px - w / 2, y + chip), (px - w / 2 + chip, y),
                       (px + w / 2 - .06, y + .04), (px + w / 2, y + .84 - chip),
                       (px + w / 2 - chip, y + .88), (px - w / 2, y + .84))
            _prism(mesh, profile, front - rng.uniform(.10, .26), front + .12)


def _buttress(mesh, x, z, width, height, reach):
    mesh.box((x, .36, z - .72), (width * 1.65, 1.05, reach + 1.05))
    mesh.box((x, height * .22, z - .88), (width * 1.36, height * .34, reach))
    mesh.box((x, height * .48, z - .49), (width * 1.08, height * .25, reach * .86))
    first = len(mesh.verts)
    mesh.loft(((z - reach * .72, width * .41, height * .47, height * .76),
               (z - .61, width * .48, height * .49, height),
               (z + reach * .46, width * .46, height * .45, height + .16)))
    for i in range(first, len(mesh.verts)):
        xx, y, zz = map(float, mesh.verts[i].split(','))
        mesh.verts[i] = _point((x + xx, y, zz))


def _spire(mesh, x, z, y, base, height, *, damaged=False):
    mesh.column(x, z, ((y, base * 1.15), (y + .48, base * 1.15),
                        (y + .62, base * .90), (y + .94, base * .86)), 8)
    if damaged:
        points = ((x - .80 * base, y + .87), (x + .69 * base, y + .87),
                  (x + .48 * base, y + .34 * height), (x + .06, y + .23 * height),
                  (x - .36 * base, y + .43 * height))
        for triangle in ((points[0], points[1], points[2]), (points[0], points[2], points[3]),
                         (points[0], points[3], points[4])):
            _prism(mesh, triangle, z - .63 * base, z + .55 * base)
    else:
        mesh.column(x, z, ((y + .91, base * .85), (y + height * .58, base * .43),
                            (y + height, .055)), 8)


def _tower(mesh, x, z, width, height, seed, *, scar=False):
    _tower_core(mesh, x, z, width, height, -.39 if scar else .17)
    _courses(mesh, x, z, width, height, seed)
    _buttress(mesh, x - .22, z - width * .30, width * .30, height * .67, width * .81)
    top = height + .32
    mesh.box((x, top, z), (width * .98, .53, width * .98))
    for i in range(4):
        px = x + (i - 1.5) * width * .23
        tooth = 1.41 + .16 * (i % 2)
        if scar and i in (1, 2):
            tip = ((px - .38, top), (px + .41, top), (px + .23, top + .74))
            _prism(mesh, tip, z - width * .49, z - width * .27)
        else:
            mesh.box((px, top + tooth / 2, z - width * .40), (width * .155, tooth, width * .26))
    _spire(mesh, x, z + .23 * width, top + .22, .37 * width, height * .48, damaged=scar)


def _masonry_rubble(mesh, x, z, seed, *, quantity=9):
    rng = Random(seed)
    for i in range(quantity):
        px = x + rng.uniform(-.77, .92)
        pz = z + rng.uniform(-2.6, 2.65)
        base = rng.uniform(.30, .96)
        height = rng.uniform(.25, .92) * base
        skew = rng.uniform(-.6, .6) * base
        profile = ((px - base, -.43), (px + base * .82, -.43),
                   (px + .68 * base, -.1 + .53 * height), (px + skew, height),
                   (px - .76 * base, .08 + .20 * height))
        _prism(mesh, profile, pz - base * .68, pz + base * .44)


def _torn_standard(stone, cloth, x, y, z, side):
    """Hang a torn unmarked standard from the surviving stonework."""
    stone.box((x, y, z + .27), (2.91, .16, .65))
    for edge in (-1, 1):
        stone.box((x + edge * .86, y - .13, z + .06), (.24, .38, .33))
        stone.box((x + edge * 1.16, y - .05, z + .46), (.28, .30, .91))
    for i, length in enumerate((3.04, 4.73, 4.42, 3.93, 3.31)):
        left, right = (-1.12 + i * .45) * side, (-1.12 + (i + 1) * .45) * side
        p = ((x + left, y - .14), (x + right, y - .14),
             (x + right, y - length + .16), (x + (left + right) / 2, y - length - .27),
             (x + left, y - length + .29))
        _prism(cloth, p, z - .055 + .024 * (i % 2), z + .025 + .024 * (i % 2))


def _crossing(key, *, span, spring, rise, tower_heights, scar, broken=None, seed):
    stone = SolidMesh()
    _portal(stone, span, spring, rise, broken=broken)
    for side, height in zip((-1, 1), tower_heights):
        x = side * (span + 4.53)
        _tower(stone, x, .51 + side * .65, 5.5, height, seed + side,
               scar=(side == scar))
        _masonry_rubble(stone, x - side * 1.3, -5.31 + side * .43, seed * 2 + side)
    parts = []
    if broken is None:
        cloth = SolidMesh()
        _torn_standard(stone, cloth, -scar * (span + 3.3), tower_heights[0] * .74,
                       .51 - scar * .65 - 3.07, -scar)
        parts.append(cloth.child('Torn cloth standard', STANDARD_MATERIAL))
    return _prop(key, stone.child('Weathered ashlar and recessed masonry joints', BODY_MATERIAL), *parts)


def _rose_ring(mesh, x, y, radius, width, near, far, *, segments=24):
    for i in range(segments):
        start = i * 2 * pi / segments
        end = (i + 1) * 2 * pi / segments
        corners = tuple((x + r * cos(angle), y + r * sin(angle))
                        for r, angle in ((radius, start), (radius + width, start),
                                         (radius + width, end), (radius, end)))
        _prism(mesh, corners, near, far)


def _tracery(stone, *, y, radius, near, far):
    _rose_ring(stone, 0, y, radius - .07, .42, near, far)
    _rose_ring(stone, 0, y, radius + .32, .46, near + .32, far + .34)
    for i in range(8):
        angle = i * pi / 4
        outer = radius * .78
        x, yy = outer * cos(angle), y + outer * sin(angle)
        _rose_ring(stone, x, yy, radius * .16, .126, near + .31, far, segments=10)
        p = ((.26, -.13), (outer * .84, -.105), (outer * .84, .105), (.26, .13))
        rotated = tuple((xx * cos(angle) - dy * sin(angle), y + xx * sin(angle) + dy * cos(angle))
                        for xx, dy in p)
        _prism(stone, rotated, near + .35, far)
    _rose_ring(stone, 0, y, .37, .25, near + .08, far + .02, segments=12)


def _rose_wall(stone, y):
    """Cut a real oculus into the ashlar, behind the projecting rim."""
    inner, half_width, half_height = 3.95, 7.81, 4.64
    profiles = []
    for i in range(24):
        angle = i * pi / 12
        x, vertical = cos(angle), sin(angle)
        outer = 1 / max(abs(x) / half_width, abs(vertical) / half_height)
        profiles.append(((x * inner, y + vertical * inner), (x * outer, y + vertical * outer)))
    for (a, b), (c, d) in zip(profiles, (*profiles[1:], profiles[0])):
        _prism(stone, (a, b, d, c), -2.11, 2.09)
    for side in (-1, 1):
        stone.box((side * 6.28, 14.08, -2.21), (2.95, .19, .29))
        stone.box((side * 6.25, 21.65, -2.18), (2.87, .26, .33))
        stone.column(side * 6.14, -2.22, ((14.48, .30), (14.79, .19),
                     (20.65, .19), (21.0, .32)), 8)


def _chantry():
    stone = SolidMesh()
    for side in (-1, 1):
        x = side * 3.43
        _tower_core(stone, x, .24, 1.48, 8.49 + side*.45, -.18 * side)
        _buttress(stone, x, -1.18, .82, 6.3, 2.9)
        _spire(stone, x, .36, 8.25 + side * .45, .84, 2.83, damaged=side < 0)
    stone.box((0, 1.24, .36), (6.67, 3.08, 2.94))
    _arch(stone, 0, 2.48, 5.05, 4.76, .38, -1.72, 1.25)
    for x in (-1.36, 0, 1.36):
        stone.column(x, -.88, ((2.52, .31), (2.85, .18), (6.27, .18), (6.55, .29)), 6)
        _arch(stone, x, .62, 6.12, 1.43, .17, -1.11, .14, blocks=5)
    _rose_ring(stone, 0, 7.93, .52, .13, -1.31, -.62, segments=12)
    _masonry_rubble(stone, -.8, -2.2, 71, quantity=6)
    return _prop('BasilicaBrokenChantry', stone.child('Ruined stone lancets and flying buttresses', BODY_MATERIAL))


def _cathedral():
    stone, cloth = SolidMesh(), SolidMesh()
    _portal(stone, 7.75, 4.97, 6.32)
    for side, height in ((-1, 18.6), (1, 22.1)):
        x = side * 13.2
        _tower(stone, x, 1.5 + side * 1.9, 6.25, height, 85 + side, scar=side < 0)
        # Architecturally recess the lancets between the tower and the central rose.
        for px in (side * 7.26, side * 9.63):
            for edge in (-1, 1):
                stone.box((px + edge * 1.03, 12.9, .16), (.46, 7.8, 4.4))
            _arch(stone, px, 1.04, 15.64, 2.27, .39, -2.44, 2.01, blocks=6)
        gable = ((side * 10.1, 17.58), (side * 3.84, 22.90), (.0, 26.65),
                 (side * .0, 25.03), (side * 8.64, 17.23))
        for outline in ((gable[0], gable[1], gable[4]), (gable[1], gable[2], gable[3], gable[4])):
            _prism(stone, outline, -2.20, 2.18)
        _buttress(stone, side * 16.92, 4.5, 1.26, 10.86, 5.33)
        _masonry_rubble(stone, side * 9.77, -4.76, 146 + side, quantity=12)
        _torn_standard(stone, cloth, side * 10.51, 10.65 + side * .85,
                       1.5 + side * 1.9 - 3.73, side)
    _rose_wall(stone, 17.5)
    _tracery(stone, y=17.5, radius=3.69, near=-2.56, far=.72)
    stone.column(0, -.09, ((25.54, 1.04), (26.74, .67), (28.45, .16), (28.88, .05)), 8)
    return _prop('BasilicaSanctuary', stone.child('Ashlar towers, pierced stone rose and open nave', BODY_MATERIAL),
                 cloth.child('Weatherbeaten cloth standards', STANDARD_MATERIAL))


def _rose_heart():
    glass = SolidMesh()
    # Small recessed amber fragments leave the silhouette and stone tracery legible.
    for i in range(8):
        angle = i * pi / 4
        p = ((.67, 0), (2.19, -.18), (2.46, 0), (2.19, .18))
        _prism(glass, tuple((x * cos(angle) - y * sin(angle), x * sin(angle) + y * cos(angle))
                            for x, y in p), .91, .97)
    transform = _transform()
    transform['values'] = '0,0,0,0,0,0,1,.06,.06,1'
    ray = {'name': 'RoseGlass', 'children': [glass.child('Recessed stained fragments', GLOW_MATERIAL)],
           'components': [transform, {'type': 'ScriptedTween', 'Name': 'BasilicaRoseGlass',
                                     'Script': 'SRoseGlass;.06,.06,1;1,1,1;1.47;'},
                          {'type': 'LevelEventReceiver', 'EventId': ROSE_SIGNAL,
                           'ActionType': 'ScriptedTweenTrigger'}]}
    return _prop(ROSE_NAME, ray)


def basilica_architecture():
    """Return original stone models, world placements, and superseded gate times."""
    crossings = (
        (45.8, 'BasilicaSplitCurtain', 6.78, 5.24, 7.04, (13.78, 15.86), -1, None, 51),
        (72.5, 'BasilicaFallenCrossing', 6.92, 5.01, 6.18, (14.5, 10.3), 1, (7, 5), 66),
        (210.2, 'BasilicaShatteredBreach', 7.79, 6.32, 7.13, (16.28, 21.5), -1, (6, 8), 89),
        (252.5, 'BasilicaKeepPortal', 7.91, 5.76, 7.04, (19.3, 15.64), 1, None, 97),
    )
    models = [_chantry(), _cathedral(), _rose_heart()]
    placements = [_placement('BasilicaSanctuary', 0, ROAD_Y, CATHEDRAL_Z),
                  _placement(ROSE_NAME, 0, ROAD_Y + 17.5, CATHEDRAL_Z)]
    for at, name, span, spring, rise, heights, scar, broken, seed in crossings:
        models.append(_crossing(name, span=span, spring=spring, rise=rise,
                                tower_heights=heights, scar=scar, broken=broken, seed=seed))
        placements.append(_placement(name, 0, ROAD_Y, at * SPEED))
    for at, x, yaw, scale in ((27.0, -12.1, .25, .89), (42.1, 14.9, -.32, 1.06),
                              (82.3, 13.97, -.35, .95), (105.2, -14.72, .68, 1.17),
                              (124.6, 14.20, -.50, 1.09), (137.85, -14.1, .69, .99),
                              (166.9, 13.70, -.40, 1.21), (191.3, 17.90, -.65, 1.55),
                              (215.30, -15.3, .49, 1.15), (236.55, 14.7, -.49, 1.58),
                              (254.58, 17.85, -.59, 1.08)):
        placements.append(_placement('BasilicaBrokenChantry', x, ROAD_Y, at * SPEED, yaw=yaw, scale=scale))
    return tuple(models), tuple(placements), REPLACED_GATES
