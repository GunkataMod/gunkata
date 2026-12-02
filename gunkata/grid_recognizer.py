"""Clu's Recognizer from TRON: Legacy, landed across the lane, for Grid Pursuit.

One rigid model (no tweens): the level moves it as a whole.
"""
from math import cos, pi, sin

from .modelkit import Node

# The tilted front face of the cockpit pod, as (z, y) at its top and bottom edges.
_FACE_TOP, _FACE_LOW = (3.6, 8.0), (4.0, 6.3)


def _bar(shape, a, b, width, surface, lift=.03, depth=.04):
    """A lit strip from 2-D point `a` to `b` on a surface.

    `surface(u, v, lift)` maps the surface's own 2-D coordinates to a 3-D point `lift` metres out of it.
    """
    (ua, va), (ub, vb) = a, b
    length = ((ub - ua) ** 2 + (vb - va) ** 2) ** .5
    nu, nv = -(vb - va) / length * width / 2, (ub - ua) / length * width / 2
    shape.plate([surface(ua + nu, va + nv, lift), surface(ub + nu, vb + nv, lift),
                 surface(ub - nu, vb - nv, lift), surface(ua - nu, va - nv, lift)], depth)


def _loop(shape, points, width, surface, closed=True, **kw):
    points = list(points)
    pairs = list(zip(points, points[1:] + (points[:1] if closed else [])))
    for a, b in pairs:
        _bar(shape, a, b, width, surface, **kw)


def _cockpit_face(x, y, lift):
    """The pod's front face, leaning back from the roof edge so it looks down at the approaching player."""
    (zt, yt), (zl, yl) = _FACE_TOP, _FACE_LOW
    z = zt + (zl - zt) * (yt - y) / (yt - yl)
    dz, dy = yl - yt, -(zl - zt)                                  # outward normal: forward and down
    norm = (dz * dz + dy * dy) ** .5
    return (x, y + dy / norm * lift, z - abs(dz / norm) * lift)


def _plane_z(z):
    return lambda x, y, lift: (x, y, z - lift)


def _leg_front(x, y, lift):
    """The pylon's front face: z -0.5 at y 1.2, -0.2 at y 6.45, 0 at y 7.6."""
    z = -.5 + .3 * (y - 1.2) / 5.25 if y < 6.45 else -.2 + .2 * (y - 6.45) / 1.15
    return (x, y, z - lift)


def _leg(root, p, side):
    """A slab pylon on a wedge shoe, with the lit outline down its front and a lit panel on its outer flank."""
    hull, plate, line = root.shape(p.hull), root.shape(p.plate), root.shape(p.line)
    s = side

    def ring(y, inner, outer, front, back):
        xs = sorted((s * inner, s * outer))
        return [(xs[0], y, front), (xs[1], y, front), (xs[1], y, back), (xs[0], y, back)]

    # The pylon, slightly narrower at the top, and the stepped outer armour plates.
    hull.hull([ring(1.2, 5.6, 8.3, -.5, 4.5), ring(6.45, 5.6, 8.1, -.2, 4.2), ring(7.6, 5.7, 8.05, .0, 4.1)])
    plate.hull([ring(.9, 8.15, 8.6, .0, 3.9), ring(5.2, 8.05, 8.4, .4, 3.5), ring(6.6, 7.95, 8.2, .8, 3.1)])
    # The shoe: a wedge that runs out ahead and behind, toes chamfered.
    hull.hull([ring(0, 5.6, 8.65, -2.5, 6.3), ring(.55, 5.6, 8.6, -2.2, 6.0), ring(1.45, 5.75, 8.4, -1.0, 4.9)])
    plate.hull([ring(.5, 5.9, 8.35, -2.65, -1.6), ring(1.0, 6.1, 8.15, -2.0, -1.2)])          # toe cap
    plate.hull([ring(.5, 5.9, 8.35, 5.4, 6.45), ring(1.0, 6.1, 8.15, 5.0, 5.9)])             # heel cap
    for x in (6.5, 7.7):
        line.box((s * x, .62, -2.72), (.5, .05, .05))                                     # toe slits
    # The platform's lift rail on the inner face.
    plate.box((s * 5.7, 3.9, 1.8), (.2, 4.6, .7))
    # The lit outline down the front: open at the top, the bottom corner cut away.
    inner, outer = 6.15, 7.75
    pts = [(s * inner, 7.45), (s * inner, 6.45), (s * inner, 1.95), (s * (outer - .6), 1.95), (s * outer, 2.55),
           (s * outer, 6.45), (s * outer, 7.45)]          # split at the kink in the face
    _loop(line, pts, .1, _leg_front, closed=False)
    # A lit panel on the outer armour plate.
    flank = lambda z, y, lift: (s * (8.6 - .2 * (y - .9) / 4.3 + lift), y, z)
    _loop(line, ((.8, 1.6), (2.9, 1.6), (2.9, 4.4), (.8, 4.4)), .08, flank)


def recognizer(p, name='GridRecognizer'):
    """Clu's Recognizer (TRON: Legacy), landed astride the lane with its prisoner platform lowered.

    Reference: the TRON wiki's "Recognizer (TRON: Legacy)" page and gallery (the film still of a
    Recognizer landing over a program in the street, the studio render "Reco nextgen render" seen
    head-on, and the "Reco nextgen 3dsketch" three-quarter design sketch). From those: a wide, flat,
    two-tier body (a broad lower sill and an upper deck with eaves at its outer corners) cradling a
    central pod whose front carries the wide, chamfered visor outline; two tall slab pylons with a lit
    outline open at the top running down their fronts, stepped armour on their outer flanks and big
    wedge shoes; a small lit mark at the top centre, a row of lamps under the body, Clu's emblem on
    the body front; and, in the film, a lower deck that comes down between the pylons to land programs.

    Local frame: ground at lane centre, +x right, +y up, +z away from the approaching player.
    Constraints (they come from the level):
    - below y 6.5 the pylons keep to |x| >= 5.6; the shoes stand on y 0;
    - the lowered platform is a flat slab, top at y 4.0, x -5..5, z 0..3.6, and nothing stands above
      y 4.05 over it (x +-4.6, z -1..3.6), nor in front of its front edge between y 3.0 and 4.05:
      two enemies stand on it;
    - the pod's roof is flat at y 8.0 over x +-1.5, z 3.6..6.0, front edge at z 3.6: an enemy stands
      at (0, 8, 4). Nothing above y 8.05 over that patch, nothing at y 6.3..8.05 ahead of z 3.6 within
      |x| < 2.5, and the body's underside above the platform is at y >= 6.3.

    The compromise against the film: the cockpit pod cannot sit proud of the body's front as it does
    in the film, so it is set back 3.6 m into a bay between the two shoulder blocks, with the visor on
    its front face (tilted to look down the lane) under the standing enemy, and its crown is cut down
    to a flat roof at y 8.0 in front of a raised spine that carries the top-centre light.
    """
    root = Node(name)
    hull, plate, line, hot = root.shape(p.hull), root.shape(p.plate), root.shape(p.line), root.shape(p.hot)

    def mirror(half):
        """A plan outline (x, z) from its right half, listed from the centre front round to the centre back."""
        return tuple(half) + tuple((-x, z) for x, z in reversed(half))

    # The body in three tiers, each notched at the centre for the cockpit bay. Below y 8.05 the bay keeps
    # to z >= 3.6 within |x| < 2.5; above y 8.0 a slot |x| < 1.55 stays open from the front to z 6.05.
    body = ((1.55, 6.1), (1.55, 4.4), (2.5, 4.4), (2.5, 3.6), (3.7, .6), (8.6, .6), (9.0, 1.0), (9.0, 7.4), (7.4, 9.6))
    hull.profile(mirror(body), 6.3, 8.1, axis='y')
    sill = ((1.55, 6.1), (1.55, 4.4), (2.5, 4.4), (2.5, 3.6), (3.4, -.4), (9.0, -.4), (9.6, .2), (9.6, 6.0), (8.6, 8.0))
    plate.profile(mirror(sill), 7.55, 8.05, axis='y')                                    # the broad lower tier
    upper = ((1.55, 6.05), (1.55, 2.4), (2.6, 2.4), (3.2, 1.4), (8.4, 1.2), (8.9, 1.7), (8.9, 7.5), (7.0, 10.0))
    hull.profile(mirror(upper), 8.1, 10.4, axis='y')
    eave = ((1.55, 6.05), (1.55, 2.2), (2.7, 2.2), (3.3, .9), (8.8, .4), (9.5, 1.1), (9.5, 5.2), (8.0, 8.8), (1.55, 9.4))
    plate.profile(mirror(eave), 10.4, 10.75, axis='y')                                  # the top tier, out past the pylons
    for s in (-1, 1):
        hull.box((s * 6.5, 10.9, 4.4), (4.0, .3, 5.2), taper=(.8, .8))                   # shoulder decks
        # The crown: the rounded top of the central pod, highest at the middle as in the film.
        hull.profile(((2.4, 10.4), (2.9, 11.0), (4.4, 11.5), (8.8, 11.5), (10.0, 10.4)), s * 1.55, s * 4.9, axis='x')
    # The brow over the cockpit window: high enough (from y 9.9) not to cross the head of the enemy
    # standing in it, and in front of z 3.0.
    hull.box((0, 10.15, 2.65), (5.2, .5, .5))
    # The cockpit pod: roof flat at y 8.0 for the enemy, face leaning back, belly under the body behind
    # the platform, and the spine behind the standing spot rising to the top-centre light.
    hull.profile((_FACE_TOP, _FACE_LOW, (4.6, 5.6), (9.4, 5.6), (10.6, 6.6), (10.6, 8.0)), -2.5, 2.5, axis='x', bevel=.15)
    hull.profile(((6.1, 8.0), (6.1, 10.6), (6.7, 11.5), (8.8, 11.5), (10.0, 10.4), (10.4, 8.0)), -1.6, 1.6, axis='x')
    _loop(line, ((-.5, 10.0), (.5, 10.0), (.5, 10.3), (-.5, 10.3)), .07, _plane_z(2.4))   # the top-centre light
    line.box((0, 10.15, 2.38), (.06, .3, .04))

    # The visor: the film's wide, flat, chamfered outline with the small glyph inside, on the pod's
    # leaning face under the open cockpit window in which the roof enemy stands.
    visor = ((-2.0, 7.68), (2.0, 7.68), (2.32, 7.3), (1.8, 6.68), (-1.8, 6.68), (-2.32, 7.3))
    _loop(line, visor, .14, _cockpit_face)
    for a, b in (((-.5, 7.28), (.5, 7.28)), ((-.5, 7.28), (-.5, 6.98)), ((.5, 7.28), (.5, 6.98)), ((0, 7.28), (0, 7.56))):
        _bar(line, a, b, .07, _cockpit_face)
    # The lamp row under the body, behind the platform.
    for i in range(7):
        hot.box(((i - 3) * .42, 5.92, 4.28), (.3, .16, .12))

    for s in (-1, 1):
        _leg(root, p, s)
        # The angled lit marks on the shoulder fronts, dropping on the outer side.
        front = lambda x, y, lift: (x, y, 1.2 + .2 * (8.4 - abs(x)) / 5.2 - lift)
        _loop(line, ((s * 5.8, 9.95), (s * 7.7, 9.95), (s * 8.05, 9.6), (s * 8.05, 8.8)), .11, front, closed=False)
        for x in (4.0, 8.9):
            line.box((s * x, 7.8, -.43), (.36, .12, .06))                                  # tier lamps
        # The platform's carriage, running in the lift rail.
        plate.box((s * 5.25, 3.95, 1.8), (.7, .9, 3.0))
        line.box((s * 5.25, 3.95, .28), (.5, .08, .04))
    # Clu's emblem, a hexagon, to the right of the visor.
    emblem = tuple((3.75 + .3 * cos(pi / 6 + k * pi / 3), 9.35 + .3 * sin(pi / 6 + k * pi / 3)) for k in range(6))
    _loop(hot, emblem, .06, lambda x, y, lift: (x, y, 1.4 - .2 * (x - 3.2) / 5.2 - lift))

    # The lowered platform: top at exactly y 4.0, no rail; the foot docks are flush pads.
    plate.box((0, 3.825, 1.8), (10.0, .35, 3.6))
    line.box((0, 3.62, .2), (9.4, .06, .14))                                            # under the front lip
    for i in range(6):
        x = -3.75 + 1.5 * i
        _loop(line, ((x - .3, 1.45), (x + .3, 1.45), (x + .3, 2.15), (x - .3, 2.15)), .05,
              lambda u, v, lift: (u, 4.0 + lift - .02, v), lift=0, depth=.05)
    return root


def recognizer_view(modkit=True):
    """For tools/model_view.py: the mod-kit paint unless asked otherwise."""
    from .grid_craft import GridPalette
    return recognizer(GridPalette(modkit))
