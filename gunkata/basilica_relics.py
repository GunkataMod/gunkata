"""Original reliquaries and stonework for the besieged basilica."""

from math import cos, pi, sin

from .cinematic import BODY_MATERIAL, GLOW_MATERIAL, _prop
from .city import SolidMesh


OXBLOOD_MATERIAL = '(DoNotEdit)LiveMat_PedestriansAlt'


def _statue():
    stone, patina, votive = SolidMesh(), SolidMesh(), SolidMesh()
    stone.column(0, 0, ((-1.20, 1.89), (.22, 1.89), (.38, 1.72), (.92, 1.60),
                        (1.01, 1.35), (1.45, 1.35)), 8)
    stone.column(0, .08, ((1.40, .96), (1.77, .94), (2.83, .73), (4.02, .66),
                          (4.69, .73), (5.08, .52)), 10)
    # The armor and stone robe have different thicknesses and visible breaks.
    for index, x in enumerate((-0.53, -.28, .27, .54)):
        stone.box((x, 2.61 + .14 * (index % 2), -.56), (.19, 2.05 + .25 * (index % 3), .34))
    for side in (-1, 1):
        stone.column(side * .83, .03, ((4.34, .38), (4.67, .61), (4.96, .53),
                                         (5.11, .35)), 7)
        stone.box((side * .84, 3.98, -.13), (.42, 1.05, .53))
        stone.box((side * .66, 3.65, -.60), (.48, .41, .75))
    stone.column(0, -.09, ((5.02, .37), (5.33, .44), (5.61, .42),
                           (5.86, .34), (5.93, .21)), 8)
    stone.box((0, 5.34, -.37), (.35, .29, .20))
    for side in (-1, 1):
        stone.box((side * .21, 5.59, -.38), (.19, .15, .19))
    # A covered relic casket is cradled in the arms.
    patina.loft(((-1.02, .48, 3.63, 3.98), (-.85, .57, 3.59, 4.18),
                 (-.25, .54, 3.61, 4.12)))
    for i in range(4):
        stone.box((-.34 + i * .22, 3.78, -1.052), (.076, .19, .08))
    for x, z in ((-.95, -.76), (.79, -.88)):
        stone.box((x, 1.53, z), (.29, .20, .28))
        votive.column(x, z, ((1.64, .085), (1.83, .071), (1.95, .028)), 5)
    return _prop('BasilicaVotiveSentinel', stone.child('Carved stone armor and processional casket', BODY_MATERIAL),
                 patina.child('Patinated casket', OXBLOOD_MATERIAL),
                 votive.child('Votive candles', GLOW_MATERIAL))


def _furnace_shrine():
    iron, flame = SolidMesh(), SolidMesh()
    iron.loft(((-2.8, 2.15, -1.2, .50), (-2.0, 2.55, -1.2, 1.34),
                (2.80, 2.30, -1.2, 1.45), (3.34, 1.91, -1.2, .98)))
    iron.column(.46, .42, ((1.12, 1.85), (2.18, 1.85), (2.37, 2.05),
                           (2.70, 1.95), (5.40, 1.95), (6.28, 1.62), (6.85, 1.29)), 10)
    iron.column(-1.64, .81, ((.54, .58), (4.96, .58), (5.08, .75), (5.35, .74),
                             (5.53, .54), (8.60, .55), (8.85, .74), (9.21, .72)), 8)
    iron.column(1.80, 1.36, ((3.20, .74), (6.48, .74), (6.70, .96),
                             (8.15, .94), (8.40, .76), (10.27, .76), (10.57, .94)), 8)
    # Recessed hatch, cast vertical ribs, and successive shoulder gussets.
    iron.box((.19, 3.07, -1.52), (2.84, 2.42, .72))
    for x in (-1.06, -.65, -.22, .23, .69, 1.13):
        iron.box((x, 2.78, -1.96), (.19, 1.32, .24))
    for side in (-1, 1):
        iron.box((side * 1.65, 2.05, -1.36), (.32, 2.96, .88))
        iron.box((side * 1.49, 4.16, -1.24), (.51, .47, 1.22))
        flame.box((side * .41, 2.58, -2.110), (.15, .24, .085))
    iron.loft(((-2.16, .79, 4.34, 4.81), (-1.76, .91, 4.28, 5.61),
                (-1.12, .81, 4.32, 5.71)))
    # Tapered mask plate and cast sockets identify the shrine at oblique angles.
    stone_ring = ((4.80, .055), (4.86, .63), (5.30, .72), (5.49, .56), (5.57, .05))
    iron.column(0, -1.72, stone_ring, 7)
    for side in (-1, 1):
        iron.box((side * .27, 5.31, -2.24), (.29, .19, .24))
    for angle in range(0, 360, 45):
        rad = angle * pi / 180
        iron.box((.48 + 1.93 * cos(rad), 2.49, .42 + 1.93 * sin(rad)), (.24, .37, .29))
    return _prop('BasilicaForgeReliquary', iron.child('Riveted reverent furnace and stacks', BODY_MATERIAL),
                 flame.child('Low burning embers', GLOW_MATERIAL))


def _braziers():
    metal, flame = SolidMesh(), SolidMesh()
    for x,z,radius in ((-.60, .18, .40), (.91, -.18, .53)):
        metal.column(x, z, ((-.65, radius * .61), (.40, radius * .60),
                             (.58, radius * .45), (.96, radius * .34),
                             (1.27, radius), (1.42, radius * 1.08)), 8)
        for j in range(6):
            a = j*pi/3
            metal.box((x + radius*.89*cos(a), 1.35, z+radius*.89*sin(a)), (.10, .30, .12))
        for dx,dz,height,width in ((0, 0, .54, .21), (-.13, -.04, .31, .12), (.16, .07, .40, .13)):
            flame.column(x+dx, z+dz, ((1.40,width),(1.49,width*.86),(1.40+height,.025)), 5)
    return _prop('BasilicaIronBraziers', metal.child('Cast iron bowls', BODY_MATERIAL),
                 flame.child('Shaped flames', GLOW_MATERIAL))


def basilica_relics():
    """Hero details placed at transitions, away from the clear route."""
    statues = ((9.35, -8.75, .12, 1.43), (19.7, 9.2, -.14, 1.42), (43.8, 10.2, -.16, 1.16),
               (102.2, -9.55, .28, 1.62), (116.8, 9.55, -.09, 1.27),
               (219.8, -10.1, .25, 1.50), (250.8, 11.0, -.19, 1.55))
    furnaces = ((105.0, 13.9, -.11, 1.17), (138.1, -13.6, .20, 1.31),
                (149.9, 13.4, -.30, 1.46), (165.7, -15.6, .17, 1.45),
                (183.0, 16.0, -.13, 1.33), (233.3, 14.9, -.40, 1.26))
    hearths = ((20.4, 7.7), (44.0, -7.54), (102.1, 7.8), (110.7, -7.66),
               (146.5, 7.7), (152.0, -8.1), (210.1, -7.65), (254.1, 8.9))
    placements = [('BasilicaVotiveSentinel', x, at, -.68, yaw, scale) for at,x,yaw,scale in statues]
    placements += [('BasilicaForgeReliquary', x, at, -.83, yaw, scale) for at,x,yaw,scale in furnaces]
    placements += [('BasilicaIronBraziers', x, at, -.25, 0, .94) for at,x in hearths]
    return (_statue(), _furnace_shrine(), _braziers()), placements
