"""Fortified earthworks and shell damage along Scrap Basilica's opening road."""

from math import cos, pi, sin
from random import Random

from .basilica_battlefield import OXBLOOD_MATERIAL, _beam, _panel, _stone
from .cinematic import BODY_MATERIAL, _prop
from .city import SolidMesh


def _sandbag(mesh, x, y, z, length, height, depth, yaw):
    """Loft a slumped fabric bag with rounded edges and pinched ends."""
    cross_section = ((-.42, -.44), (.39, -.45), (.50, .10), (.24, .48),
                     (-.39, .43), (-.52, .03))
    cosine, sine = cos(yaw), sin(yaw)
    rings = []
    for distance, fullness, sag in ((-.50, .68, -.17), (-.13, 1.02, 0), (.50, .76, -.13)):
        rings.append(tuple((x + dx * depth * fullness * cosine + distance * length * sine,
                            y + (dy * fullness + sag) * height,
                            z - dx * depth * fullness * sine + distance * length * cosine)
                           for dx, dy in cross_section))
    mesh.face(rings[0][::-1])
    for near, far in zip(rings, rings[1:]):
        for index in range(len(near)):
            following = (index + 1) % len(near)
            mesh.face((near[index], near[following], far[following], far[index]))
    mesh.face(rings[-1])


def _bag_course(mesh, top, start, count, seed, *, x=-.33, pitch=1.15, height=.46):
    rng = Random(seed)
    for index in range(count):
        y = top + rng.uniform(-.065, .065)
        _sandbag(mesh, x + rng.uniform(-.10, .10), y, start + pitch * index,
                 pitch * rng.uniform(1.0, 1.11), height * rng.uniform(.88, 1.10),
                 rng.uniform(.71, .91), rng.uniform(-.13, .13))


def _earthwork(mesh, sections):
    """Slope outward from the revetment into the bombed ground behind it."""
    rings = [((-0.49, -.78, z), (-.41, top * .86, z), (.29, top, z),
              (1.14, top - .09, z), (3.77, shoulder, z), (4.46, -.88, z))
             for z, top, shoulder in sections]
    mesh.face(rings[0])
    for near, far in zip(rings, rings[1:]):
        for index in range(len(near) - 1):
            following = index + 1
            mesh.face((far[index], far[following], near[following], near[index]))
    mesh.face(rings[-1][::-1])


def _parapet():
    earth, bags, stakes = SolidMesh(), SolidMesh(), SolidMesh()
    _earthwork(earth, ((-4.47, .34, -.25), (-3.86, 1.10, .13),
                       (-1.35, 1.24, .44), (1.62, 1.40, .40),
                       (3.82, 1.16, .04), (4.61, .41, -.44)))
    _bag_course(bags, 1.17, -3.78, 8, 73)
    _bag_course(bags, 1.56, -3.26, 7, 129, x=-.28)
    _bag_course(bags, 1.96, -.98, 4, 38, x=-.08, height=.36)
    for z, end in ((-3.68, 1.26), (-.97, 1.30), (2.22, 1.49), (4.09, 1.07)):
        _beam(stakes, (-.55, -.60, z), (-.44, end, z+.21), .17, .24)
    _beam(stakes, (-.59, .65, -3.63), (-.58, 1.11, 3.17), .18, .21)
    return _prop('BasilicaTrenchSandbagParapet', earth.child('Packed earth berm', BODY_MATERIAL),
                 bags.child('Staggered slumped sandbags', BODY_MATERIAL),
                 stakes.child('Splintered revetment stakes', OXBLOOD_MATERIAL))


def _breach():
    earth, bags, scrap = SolidMesh(), SolidMesh(), SolidMesh()
    _earthwork(earth, ((-4.68, .36, -.20), (-3.62, 1.39, .63), (-2.24, 1.12, .50),
                       (-1.13, .59, -.28), (.33, .28, -.67), (1.59, .39, -.39),
                       (2.92, 1.07, .46), (4.17, 1.36, .35), (4.88, .46, .06)))
    _bag_course(bags, 1.24, -3.91, 3, 87, pitch=1.09)
    _bag_course(bags, 1.63, -3.58, 2, 202, x=-.24, pitch=1.09)
    _bag_course(bags, 1.18, 2.52, 3, 134, pitch=1.03)
    _bag_course(bags, 1.58, 3.16, 2, 134, x=-.21, pitch=1.03)
    for x, y, z, yaw in ((-.64, .13, -1.04, -.38), (.16, .44, -.70, .37),
                         (-.54, .28, .47, .88), (.52, .43, 1.81, -.79)):
        _sandbag(bags, x, y, z, 1.14, .41, .77, yaw)
    for x, z, height in ((-.64, -1.91, 1.46), (.98, -1.10, 1.22), (.81, 1.28, .98)):
        _beam(scrap, (x, -.57, z), (x+.29, .39, z+.31), .18)
        _beam(scrap, (x+.26, .38, z+.30), (x+.69, height, z+.03), .14)
    _panel(scrap, ((-.82, -.24, -.36), (.65, -.35, -.04),
                   (.44, .81, -.52), (.01, .98, -.71), (-.68, .51, -.93)), .12)
    return _prop('BasilicaTrenchShellCut', earth.child('Shelled banks and open cut', BODY_MATERIAL),
                 bags.child('Fallen upper sandbags', BODY_MATERIAL),
                 scrap.child('Twisted breastwork remains', OXBLOOD_MATERIAL))


def _revetment():
    earth, masonry, spall, bags, iron = (SolidMesh() for _ in range(5))
    _earthwork(earth, ((-4.32, .66, .04), (-3.30, 1.53, .66), (-.74, 1.41, .57),
                       (1.65, 1.28, .57), (3.99, 1.34, .22), (4.65, .50, -.27)))
    # Salvaged chapel piers frame a layer of worn plating.
    _stone(masonry, .21, -3.38, .86, ((-.74, 1.13), (.76, 1.10),
           (2.31, .93), (3.38, .61), (3.76, .47)), lean=(.31, .16))
    _stone(masonry, .11, 3.36, .91, ((-.79, 1.19), (.87, 1.11),
           (2.31, .82), (2.70, .71)), lean=(.20, -.24))
    for x, z, radius, height in ((.63, -4.20, .54, .62), (-.28, -2.13, .45, .53),
                                 (.48, 2.41, .58, .95), (.69, 4.02, .63, .62)):
        _stone(spall, x, z, radius, ((-.58, 1.19), (.25, 1.12), (height, .74)), lean=(.09, .18))
    _bag_course(bags, 1.59, -2.37, 5, 54, x=-.27)
    _bag_course(bags, 1.95, -.68, 2, 127, x=-.12)
    for z, height, twist in ((-2.14, 1.39, .11), (-.92, 1.46, .21),
                              (.28, 1.33, .16), (1.48, 1.57, .09)):
        _beam(iron, (-.61, -.62, z), (-.53, height, z+twist), 1.03, .15)
        _beam(iron, (-.73, .23, z), (-.69, height*.87, z+twist), .085, .12)
    _beam(iron, (-.67, .33, -2.22), (-.60, .50, 2.66), .15, .25)
    return _prop('BasilicaTrenchChapelRevetment', earth.child('Earthworks backing', BODY_MATERIAL),
                 masonry.child('Reused chapel piers', BODY_MATERIAL),
                 spall.child('Pitted masonry rubble', BODY_MATERIAL),
                 bags.child('Sunk low sandbags', BODY_MATERIAL),
                 iron.child('Rusting salvaged breastwork', OXBLOOD_MATERIAL))


def _drain():
    earth, iron = SolidMesh(), SolidMesh()
    for x in (-.54, .50):
        _beam(earth, (x, -.21, -2.22), (x+.19, -.10, 2.24), .38, .48)
        _beam(iron, (x*.80, -.12, -1.96), (x*.83+.15, .05, 1.85), .11, .17)
    for z, height, skew in ((-1.74, -.06, -.03), (-1.41, -.05, .03), (-1.05, -.04, .06),
                            (-.71, .01, .08), (.37, -.03, -.24), (.83, -.03, -.15),
                            (1.19, .04, .12), (1.52, .06, .08)):
        _beam(iron, (-.34 + .04*z, height, z + skew), (.43 + .04*z, height+.04, z), .075, .13)
    _stone(earth, .41, 2.15, .45, ((-.44, 1.20), (.12, .89), (.42, .54)), lean=(.14, -.17))
    _beam(iron, (-.59, -.13, -.90), (-.27, .22, -.16), .13, .11)
    _beam(iron, (-.27, .22, -.16), (.27, .07, .18), .13, .11)
    return _prop('BasilicaTrenchSplitDrain', earth.child('Sunken shuttered drain', BODY_MATERIAL),
                 iron.child('Bent and missing drain bars', OXBLOOD_MATERIAL))


def _flagstones():
    stone, clay = SolidMesh(), SolidMesh()
    for mesh, height, footprint in (
        (stone, .021, ((-.93, -.68), (-.28, -.84), (.11, -.41), (-.03, .06), (-.70, -.03))),
        (stone, .022, ((.18, -.54), (.77, -.69), (1.01, -.28), (.86, .24), (.31, .19))),
        (stone, .020, ((-.51, .29), (-.12, .16), (.28, .45), (.11, .97), (-.42, .88))),
        (clay, .019, ((.37, .48), (.58, .40), (.83, .60), (.70, .79), (.49, .82))),
    ):
        top = tuple((x, height, z) for x, z in footprint)
        mesh.face(top[::-1])
        for index, corner in enumerate(top):
            following = top[(index + 1) % len(top)]
            mesh.face((corner, following, (following[0], -.045, following[2]),
                       (corner[0], -.045, corner[2])))
    return _prop('BasilicaTrenchRoadRepairs', stone.child('Inset dislocated flagstones', BODY_MATERIAL),
                 clay.child('Exposed clay chipping', OXBLOOD_MATERIAL))


def basilica_trench():
    """Return the trench props and (key, x, route seconds, y, yaw, scale) placements."""
    models = [_parapet(), _breach(), _revetment(), _drain(), _flagstones()]
    parapet, breach, revetment, drain, repairs = [model['key'] for model in models]
    placements = (
        # Alternating intact banks and shelled cuts leave openings on opposite sides.
        (parapet, -7.84, .88, -.16, pi-.07, 1.03), (revetment, 8.20, 2.20, -.26, .11, 1.01),
        (drain, -7.01, 2.72, -.05, pi-.06, 1.01), (breach, -8.15, 4.11, -.17, pi+.10, 1.05),
        (parapet, 7.86, 5.88, -.25, -.07, 1.00), (revetment, -8.11, 7.61, -.32, pi+.08, 1.08),
        (drain, 7.02, 7.96, -.02, .15, 1.02), (breach, 8.54, 9.12, -.25, -.15, 1.14),
        (parapet, -7.89, 10.92, -.20, pi-.08, 1.04), (revetment, 8.52, 12.57, -.28, .11, 1.00),
        (drain, -7.12, 12.80, -.08, pi+.10, 1.03), (breach, -8.35, 15.33, -.22, pi+.09, 1.09),
        (parapet, 8.08, 16.52, -.23, .08, 1.04), (revetment, -8.23, 18.88, -.17, pi-.07, 1.10),
        (drain, 7.14, 19.32, -.01, -.12, 1.08), (breach, 8.41, 21.28, -.22, .12, 1.07),
        (parapet, -7.84, 23.05, -.18, pi+.09, 1.00), (revetment, 8.20, 25.38, -.25, -.11, 1.06),
        (drain, -7.13, 25.52, -.11, pi, 1.02), (breach, -8.46, 27.19, -.25, pi-.10, 1.12),
        (parapet, 8.01, 28.57, -.22, .10, 1.04), (revetment, -8.41, 30.40, -.23, pi+.09, 1.01),
        (drain, 7.21, 30.52, -.10, .09, 1.05), (breach, 8.62, 32.33, -.20, -.14, 1.11),
        (breach, -8.34, 34.10, -.32, pi+.12, .96), (drain, 7.12, 35.36, -.16, .12, 1.07),
        # Short, scattered repairs end before the center of the running surface.
        (repairs, 4.74, 1.93, 0, -.33, 1.04), (repairs, -4.90, 4.86, 0, 2.80, .99),
        (repairs, -4.44, 8.96, 0, 1.22, 1.06), (repairs, 4.71, 11.31, 0, -.94, 1.01),
        (repairs, -4.77, 15.92, 0, .14, .98), (repairs, 4.32, 18.14, 0, 2.15, 1.07),
        (repairs, 4.90, 22.18, 0, -.14, 1.02), (repairs, -4.73, 26.81, 0, 1.39, 1.04),
        (repairs, 4.92, 29.42, 0, -.69, .96), (repairs, -4.67, 34.63, 0, -.08, 1.03),
    )
    return models, placements
