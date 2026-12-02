"""Original night district for the private Genesis hotel escape."""

from math import atan2, ceil, cos, floor, pi, sin

from .cinematic import GLOW_MATERIAL, Stage, _placement, _point, _prop, _transform
from .city import SolidMesh, _model
from .export import WORLD_UNITS_PER_SECOND
from .terrain import ROAD_Y, SLICE, _face, street_geometry

ROOM_LENGTH = 16
FLOOR = ROAD_Y
COLORS = {"Arrival": "796052", "Pursuit": "513C63",
          "Blackout": "435D5F", "Finale": "485876"}
LIGHTING = {"Arrival": ("8B6859", "FFDEAE"), "Pursuit": ("5E4C79", "E6B4FF"),
            "Blackout": ("577879", "BAF4EB"), "Finale": ("4D6484", "FFD6A4")}
DJ_PODIUMS = ((55.1, -1), (87.92, 1), (127.15, -1), (174.2, 1))
CATWALK_TIMES = (51.2, 64.3, 76.4, 90.8, 103.5, 115.4, 139.8, 154.7, 172.6)
BOOTH_TIMES = (45.8, 69.3, 96.2, 112.54, 146.8, 157.92, 167.55, 178.6)
BALLROOM_SIGNAL = "HotelBallroomUnfurls"
MIRRORBALL_SIGNAL = "HotelMirrorballBreak"
GETAWAY_SIGNAL = "HotelGetawayRolls"
BREACH_SIGNAL = "HotelSecurityBreach"
MIRRORBALL_CUE = 160.874
MIRRORBALL_AT = 169.7
GETAWAY_CUE = 227.254
BREACH_CUE = 232.127
BREACH_REVEAL = 1.8
GATE_Z = 725.0
GARAGE_X = 10.4


def _tween_part(name, key, signal, children, script, *, scale=1):
    transform = _transform()
    transform["values"] = _point((0, 0, 0, 0, 0, 0, 1, scale, scale, scale))
    return {"name": name, "children": children, "components": [
        transform,
        {"type": "ScriptedTween", "Name": f"{key}{name}", "Script": script},
        {"type": "LevelEventReceiver", "EventId": signal, "ActionType": "ScriptedTweenTrigger"},
    ]}


def _animated(key, signal, model, path, *, tumble=0):
    script = []
    for (start, _), (finish, seconds) in zip(path, path[1:]):
        script.append(f"TMechanism;{_point(start)};{_point(finish)};{seconds};")
    children = model["object"]["children"]
    if tumble:
        spin = f"RDebris;0,0,0;0,0,{tumble};.81;"
        children = [_tween_part("Debris", key, signal, children, spin)]
    return _prop(key, _tween_part("Mechanism", key, signal, children, "".join(script)))


def _lobby_bay():
    solid, light = SolidMesh(), SolidMesh()
    # The far wall is open. Side doors break the wall into three solid jambs.
    solid.box((0, 8.45, 0), (28.4, .70, ROOM_LENGTH))
    solid.box((0, 7.81, 0), (21, .25, ROOM_LENGTH))
    for side in (-1, 1):
        x = side * 13.9
        solid.box((x, 5.94, 0), (.82, 4.4, ROOM_LENGTH))
        solid.box((side * 17.53, 2.18, 0), (.48, 4.36, ROOM_LENGTH))
        for z in (-6, .4, 6.3):
            solid.box((x, 1.90, z), (1.1, 3.8, 2.30))
            light.box((x - side * .57, 3.12, z), (.09, .45, .45))
        solid.box((side * 10.3, 7.58, 0), (1.25, .60, ROOM_LENGTH))
        light.box((side * 9.68, 7.34, 0), (.19, .12, 14.6))
    return _model("HotelLobbyBay", solid, light, "Lobby coffer and open doorways", "Warm wall sconces")


def _chandelier():
    solid, light = SolidMesh(), SolidMesh()
    solid.column(0, 0, ((6.5, .21), (8.30, .21)), 8)
    solid.column(0, 0, ((5.34, 2.6), (5.58, 2.6)), 12)
    solid.column(0, 0, ((5.95, 3.75), (6.25, 3.75)), 12)
    for x, z in ((2.75, 0), (-2.75, 0), (0, 2.75), (0, -2.75), (1.9, 1.9), (-1.9, -1.9)):
        light.column(x, z, ((5.52, .24), (5.93, .24)), 8)
    light.box((0, 5.29, 0), (3.2, .08, .67))
    return _model("HotelHaloChandelier", solid, light, "Suspended bronze rings", "Chandelier bulbs")


def _check_in():
    solid, light = SolidMesh(), SolidMesh()
    solid.box((0, .61, 0), (3.45, 1.22, 8.8))
    solid.box((0, 1.29, 0), (3.86, .19, 9.13))
    solid.box((.9, 1.71, 3.18), (.52, .69, .59))
    solid.box((.8, 1.53, -3.34), (.65, .33, 1.15))
    for z in (-3.0, 0, 3.0):
        solid.box((1.76, .51, z), (.12, .85, 2.35))
        light.box((1.84, 1.16, z), (.055, .09, 2.35))
    solid.box((-2.02, 2.77, 0), (.28, 2.68, 8.90))
    for z in (-3, -1.5, 0, 1.5, 3):
        for h in (2.18, 3.06):
            light.box((-1.85, h, z), (.06, .16, 1.02))
    return _model("HotelCheckIn", solid, light, "Reception and key wall", "Lit desk and key slots")


def _luggage():
    solid, light = SolidMesh(), SolidMesh()
    solid.box((0, .32, 0), (1.98, .26, 3.45))
    solid.box((0, .82, -.38), (1.47, .78, 1.83))
    solid.box((-.18, 1.36, -.61), (1.22, .48, 1.42))
    solid.box((.34, 1.62, .74), (.87, .61, 1.04))
    for x in (-.88, .88):
        solid.box((x, 1.57, 1.31), (.10, 2.68, .13))
        light.box((x, 1.17, -1.11), (.067, .66, .065))
    solid.box((0, 2.87, 1.31), (1.84, .13, .13))
    return _model("HotelLuggage", solid, light, "Luggage trolley and cases", "Case clasps")


def _club_bay():
    solid, light = SolidMesh(), SolidMesh()
    solid.box((0, 11.3, 0), (38, 1.05, ROOM_LENGTH))
    solid.box((0, 10.39, -2.0), (18, .87, 2.4))
    solid.box((0, 10.39, 5.9), (18, .87, 1.3))
    for side in (-1, 1):
        x = side * 18.55
        solid.box((x, 7.33, 0), (.9, 7.0, ROOM_LENGTH))
        solid.box((side * 21.55, 2.9, 0), (.51, 5.8, ROOM_LENGTH))
        light.box((side * 21.25, 2.25, 0), (.055, .10, 13.3))
        for z in (-6.75, .15, 6.75):
            solid.box((x, 2.5, z), (1.04, 5, 1.7))
        light.box((side * 7.35, 9.92, 0), (.46, .15, 14.55))
        light.box((side * 17.99, 5.85, 0), (.085, .19, 13.10))
    return _model("HotelClubBay", solid, light, "Club trusses and open booth bays", "Club ceiling strips")


def _ballroom_sculpture():
    solid, light = SolidMesh(), SolidMesh()
    solid.box((0, 10.21, 0), (10.4, .32, 6.62))
    for x in (-4.28, -2.14, 0, 2.14, 4.28):
        bottom = 6.60 + abs(x) * .31
        solid.column(x, 0, ((bottom, .26), (bottom + .26, .57), (9.1, .49),
                            (10.08, .32)), 8)
        light.column(x, 0, ((bottom - .08, .24), (bottom + .10, .34)), 8)
    light.box((0, 9.53, -2.91), (8.6, .16, .11))
    return _model("HotelBallroomOrgans", solid, light, "Suspended chrome tubes", "Tube base spotlights")


def _ballroom_crown(side):
    solid, light = SolidMesh(), SolidMesh()
    for i in range(8):
        angle = (i + .5) * pi / 8
        x, z = side * (1.0 + 4.5 * sin(angle)), 4.2 * cos(angle)
        bottom = 7.68 + abs(cos(angle)) * .86
        solid.column(x, z, ((bottom, .34), (bottom + .45, .56),
                            (10.15, .45), (10.47, .24)), 6)
        light.column(x, z, ((bottom + .06, .38), (bottom + .42, .57),
                            (bottom + .56, .52)), 6)
        solid.box((x / 2, 10.18, z), (abs(x) + .55, .31, .57))
        light.box((x / 2, 10.00, z), (abs(x), .075, .11))
    model = _model("HotelChandelierLobes", solid, light, "Chandelier chrome ribs", "Lantern tubes")
    side_name = "Left" if side < 0 else "Right"
    return _animated(f"HotelChandelier{side_name}", BALLROOM_SIGNAL, model, (
        ((0, 0, 0), 0), ((side * 2.35, -1.65, -.48), .51),
        ((side * 2.95, -1.82, -.74), .53), ((side * 3.35, -1.62, -.74), 1.02),
    ))


def _stage_wing():
    solid, light = SolidMesh(), SolidMesh()
    solid.box((0, .36, 0), (2.1, .72, 4.0))
    for z in (-1.60, 1.60):
        solid.column(0, z, ((.71, .56), (1.1, .44), (4.76, .42), (5.10, .60)), 6)
        light.box((0, 3.22, z - .41), (.25, 2.55, .09))
    solid.box((0, 5.1, 0), (1.37, .54, 4.48))
    light.box((0, 5.17, -2.26), (1.02, .13, .09))
    return _model("HotelStageWing", solid, light, "Ballroom wing posts", "Footlights")


def _mirrorball_mount():
    solid, light = SolidMesh(), SolidMesh()
    solid.box((0, 10.34, 0), (3.85, .35, 1.5))
    solid.box((0, 9.82, 0), (.38, .97, .42))
    light.box((0, 9.51, -.22), (.33, .22, .06))
    return _model("HotelMirrorballMount", solid, light, "Ceiling motor and hanger", "Power indicator")


def _mirrorball_shell(side):
    solid, light = SolidMesh(), SolidMesh()
    rings = ((-1.93, .20), (-1.58, 1.30), (-.78, 2.15), (0, 2.43),
             (.78, 2.15), (1.58, 1.30), (1.93, .20))

    def point(height, radius, angle, edge=1):
        return (side * (radius * cos(angle) * edge + .025), height, radius * sin(angle) * edge)

    for row, ((low, r0), (high, r1)) in enumerate(zip(rings, rings[1:])):
        for facet in range(8):
            a = -pi / 2 + facet * pi / 8
            b = a + pi / 8
            corners = (point(low, r0, a), point(high, r1, a),
                       point(high, r1, b), point(low, r0, b))
            solid.face(corners if side > 0 else corners[::-1])
            if (facet + 2 * row) % 3 == 0:
                glass = (point(low + .12, r0, a + .06, 1.035), point(high - .12, r1, a + .06, 1.035),
                         point(high - .12, r1, b - .06, 1.035), point(low + .12, r0, b - .06, 1.035))
                light.face(glass if side > 0 else glass[::-1])
    model = _model("HotelMirrorballShell", solid, light, "Faceted metal shell", "Mirror facets")
    side_name = "Left" if side < 0 else "Right"
    return _animated(f"HotelMirrorball{side_name}", MIRRORBALL_SIGNAL, model, (
        ((0, 0, 0), 0), ((side * .85, .18, -.65), .14), ((side * 5.2, 1.0, .6), .48),
        ((side * 9.2, .55, 3.7), .72), ((side * 13.2, -6.65, 6.9), 1.15),
    ), tumble=-side * 78)


def _mirrorball_flash():
    light = SolidMesh()
    for shard in range(18):
        angle = (shard + .22) * 2 * pi / 18
        dx, dy = cos(angle), .43 * sin(angle)
        inner = 1.05 + (shard % 2) * .32
        outer = 3.9 + (shard % 4) * .92
        x, y = dx * inner, dy * inner
        width = .12 + (shard % 3) * .045
        light.face(((x, y, 0), (x - dy * width, y + dx * width, 0),
                    (dx * outer, dy * outer, 0), (x + dy * width, y - dx * width, 0)))
    model = "HotelMirrorballFlash"
    script = ("SFlare;.01,.01,.01;1.10,1.10,1.10;.14;"
              "SFlare;1.10,1.10,1.10;1.42,1.42,1.42;.29;"
              "SFlare;1.42,1.42,1.42;.01,.01,.01;.58;")
    return _prop(model, _tween_part("Flare", model, MIRRORBALL_SIGNAL,
                                  [light.child("Scattered light", GLOW_MATERIAL)], script, scale=.01))


def _floor_channel():
    solid, light = SolidMesh(), SolidMesh()
    solid.box((0, .025, 0), (2.75, .05, 1.42))
    for x in (-.9, 0, .9):
        light.face(((x - .30, .052, -.36), (x + .03, .052, .44),
                    (x + .33, .052, .44), (x, .052, -.36)))
    return _model("HotelFloorChannel", solid, light, "Inset floor hazard plate", "Floor chevrons")


def _floor_inlay():
    solid, light = SolidMesh(), SolidMesh()
    # Announce the ballroom with a wide inlay whose surface stays flush with the route.
    solid.box((0, .017, 0), (8.8, .034, 6.8))
    diamond_height = .036
    for x in (-3.1, -1.57, 0, 1.57, 3.1):
        for z in (-2.2, 0, 2.2):
            if (round(x * 10) + round(z * 10)) % 2:
                continue
            light.face(((x - .51, diamond_height, z), (x, diamond_height, z + .6),
                        (x + .51, diamond_height, z), (x, diamond_height, z - .6)))
    for x in (-4.22, 4.22):
        light.box((x, .047, .1), (.10, .025, 6.31))
    return _model("HotelBallroomInlay", solid, light, "Mirror floor inlay", "Diamond floor markers")


def _catwalk():
    solid, light = SolidMesh(), SolidMesh()
    solid.box((-.75, 3.17, 0), (5.2, .63, 19.8))
    for z in (-6.75, 0, 6.75):
        solid.box((1.3, 1.41, z), (.47, 2.86, .55))
    for z in (-5.3, -2.6, 0, 2.6, 5.3):
        solid.box((-.53, 3.94, z), (.12, 1.03, .13))
    solid.box((-.53, 4.44, 0), (.14, .13, 14.30))
    light.box((-3.36, 3.23, 0), (.07, .14, 19.60))
    return _model("HotelCatwalk", solid, light, "Steel deck and balustrade", "Catwalk edge")


def _dj_stage():
    solid, light = SolidMesh(), SolidMesh()
    solid.loft(((-4.7, 1.25, 0, .75), (-3.0, 2.1, 0, 1.28), (4.8, 2.1, 0, 1.28)))
    solid.box((0, 1.95, 1.0), (1.92, 1.46, 5.35))
    solid.box((0, 2.71, 1.0), (2.20, .23, 5.46))
    for z in (-3.25, 3.25):
        solid.box((.85, 2.20, z), (1.26, 2.1, 1.08))
        light.box((.18, 2.48, z), (.08, .71, .71))
    for z in (-.6, .82, 2.18):
        light.box((-1.0, 2.36, z), (.075, .20, 1.01))
    return _model("HotelDJPodium", solid, light, "DJ riser and sound stack", "Mix desk and meters")


def _booth():
    solid, light = SolidMesh(), SolidMesh()
    solid.box((0, .28, 0), (4.85, .56, 10.9))
    solid.box((1.78, 1.14, 0), (1.14, 1.55, 10.15))
    for z in (-4.65, 4.65):
        solid.box((.38, 1.19, z), (3.58, 1.65, .80))
    for z in (-2.25, 2.25):
        solid.column(-.38, z, ((.56, .29), (1.42, .29), (1.43, 1.02), (1.54, 1.02)), 8)
        light.box((-2.45, .35, z), (.085, .13, 3.2))
    return _model("HotelVelvetBooth", solid, light, "Raised seating alcove", "Footlights")


def _gallery_equipment():
    solid, light = SolidMesh(), SolidMesh()
    solid.box((.34, .15, 0), (1.53, .30, 8.42))
    for z in (-3.20, -.42, 2.31):
        solid.box((.38, .69, z), (1.32, 1, 1.40))
        solid.box((.38, 1.04, z + .07), (1.38, .12, 1.49))
        light.box((-.30, .91, z), (.075, .14, .92))
        light.box((-.30, .46, z), (.075, .34, .43))
    return _model("HotelGalleryEquipment", solid, light, "Gallery loudspeakers", "Meter and lamp strips")


def _threshold(key, width, height):
    solid, light = SolidMesh(), SolidMesh()
    for side in (-1, 1):
        x = side * (width / 2 + 1.15)
        solid.box((x, height / 2, 0), (2.30, height, 3.8))
        light.box((x - side * .89, height * .48, -1.94), (.24, height * .71, .09))
    solid.box((0, height + .65, 0), (width + 4.6, 1.30, 3.8))
    solid.box((0, height + 1.5, .1), (width + 2.9, .60, 2.7))
    light.box((0, height + .59, -1.94), (width - 3, .19, .09))
    return _model(key, solid, light, "Clear doorway and deep jambs", "Header and threshold marker")


def _service_bay():
    solid, light = SolidMesh(), SolidMesh()
    solid.box((0, 5.65, 0), (20.4, .46, ROOM_LENGTH))
    for side in (-1, 1):
        x = side * 9.78
        solid.box((x, 4.6, 0), (.77, 1.63, ROOM_LENGTH))
        solid.box((side * 14.18, 2.24, 0), (.54, 4.48, ROOM_LENGTH))
        for z in (-5.8, 5.8):
            solid.box((x, 1.89, z), (.80, 3.78, 2.30))
        solid.box((side * 5.03, 5.25, 0), (1.04, .40, ROOM_LENGTH))
        light.box((side * 4.99, 5.03, 0), (.29, .06, 12.2))
    for z in (-4.6, 4.6):
        solid.box((0, 5.15, z), (12.45, .45, .40))
    return _model("HotelServiceBay", solid, light, "Low service ceiling and linked hatches", "Practical strip lights")


def _kitchen():
    solid, light = SolidMesh(), SolidMesh()
    solid.box((0, .59, 0), (2.65, 1.18, 7.85))
    solid.box((0, 1.28, 0), (3.0, .19, 8.14))
    solid.box((.5, 2.9, 0), (1.48, .20, 6.75))
    for z in (-2.85, -.95, .95, 2.85):
        solid.box((.70, 1.81, z), (.80, .78, 1.05))
        solid.box((.70, 2.31, z), (.61, .22, .78))
        light.box((-1.39, .81, z), (.08, .13, .73))
    light.box((-.25, 2.77, 0), (.17, .07, 6.43))
    return _model("HotelKitchenLine", solid, light, "Steel benches and dish racks", "Worktop lamps")


def _lift_frame():
    solid, light = SolidMesh(), SolidMesh()
    solid.box((0, .18, 2), (4.9, .36, 5.5))
    solid.box((0, 2.1, 4.33), (4.9, 4.15, .7))
    for x in (-2.42, 2.42):
        solid.box((x, 2.21, 1.8), (.58, 4.42, 5.15))
        light.box((x * .94, 2.5, -.83), (.17, 1.2, .10))
    solid.box((0, 4.40, 1.8), (5.33, .42, 5.15))
    light.box((0, 4.22, -.82), (1.63, .23, .11))
    light.box((0, 3.01, 3.96), (1.45, .17, .10))
    return _model("HotelServiceLift", solid, light, "Elevator frame and inner car", "Floor indicator and cabin strip")


def _lift_door(key, signal, direction):
    solid, light = SolidMesh(), SolidMesh()
    solid.box((direction * 1.04, 2.02, 0), (2.05, 4.02, .24))
    light.box((direction * .10, 2.36, -.145), (.08, 1.88, .09))
    name = "LiftLeaf"
    node = {"name": name, "children": [*_model(key, solid, light, "Leaf", "Seam")["object"]["children"]],
            "components": [_transform(), {"type": "ScriptedTween", "Name": key,
                                          "Script": f"T{name};0,0,0;{direction * 1.48},0,0;1.45;"},
                           {"type": "LevelEventReceiver", "EventId": signal,
                            "ActionType": "ScriptedTweenTrigger"}]}
    return _prop(key, node)


def _drive_canopy():
    solid, light = SolidMesh(), SolidMesh()
    solid.box((0, 8.23, 0), (33.3, 1.02, 15.4))
    solid.box((0, 7.63, -.4), (22.4, .25, 13.2))
    for side in (-1, 1):
        x = side * 13.7
        for z in (-5.78, 5.78):
            solid.column(x, z, ((0, .9), (.38, .9), (.65, .56), (7.8, .56)), 8)
            light.box((x, 3.8, z - .58), (.14, 4.3, .1))
        light.box((side * 8.15, 7.47, 0), (.42, .12, 12.5))
    light.box((0, 8.22, -7.76), (9.23, .28, .08))
    return _model("HotelArrivalCanopy", solid, light, "Drive canopy and freestanding piers", "Under-awning lamps")


def _sedan():
    solid, light = SolidMesh(), SolidMesh()
    solid.loft(((-3.30, .83, .36, .74), (-2.42, 1.04, .32, .89), (2.45, 1.05, .30, .93),
                (3.16, .87, .37, .76)))
    solid.loft(((-1.56, .89, .80, 1.14), (-.90, .80, .81, 1.67),
                (1.11, .78, .80, 1.65), (1.53, .81, .81, 1.13)))
    for z in (-2.11, 2.04):
        solid.tire(z, .19, .49, 1.03, hub_y=.46)
    solid.box((0, .54, -3.38), (1.88, .22, .25))
    solid.box((0, .55, 3.25), (1.94, .31, .32))
    light.box((0, .73, -3.35), (1.45, .085, .08))
    for x in (-.71, .71):
        light.box((x, .63, -3.33), (.28, .17, .075))
        light.box((x, .68, 3.21), (.26, .18, .075))
    for x in (-.78, .78):
        solid.box((x, .75, 1.14), (.27, .25, 3.5))
    body = _model("HotelSedan", solid, light, "Armored long-wheelbase sedan", "Sedan running lights")
    return _animated("HotelGetawaySedan", GETAWAY_SIGNAL, body, (
        ((0, 0, 0), 0), ((.05, 0, .88), .972), ((.35, 0, 6.5), 1.462),
        ((.60, 0, 17.2), 1.831), ((.65, 0, 24.30), .608), ((.65, 0, 51), 2.44),
    ))


def _security_portal():
    solid, light = SolidMesh(), SolidMesh()
    for side in (-1, 1):
        x = side * 4.42
        solid.box((x, 2.59, 0), (.88, 5.18, 2.26))
        solid.box((x + side * .35, .35, 0), (1.48, .7, 2.54))
        light.box((x - side * .46, 2.67, -1.21), (.10, 3.60, .08))
    solid.box((0, 5.19, 0), (10.45, .91, 2.25))
    solid.box((0, 5.82, .1), (7.33, .45, 1.81))
    light.box((0, 5.21, -1.17), (6.70, .16, .08))
    for i in (-1, 0, 1):
        light.box((i * .57, 4.88, -1.19), (.21, .09, .05))
    return _model("HotelSecurityPortal", solid, light, "Garage portal with open vehicle lane", "Clearance lights")


def _security_leaf(side):
    solid, light = SolidMesh(), SolidMesh()
    for x in (-1.96, -1.28, -.64, 0, .64, 1.28, 1.96):
        solid.box((x, 2.13, 0), (.095, 4.26, .16))
    for y in (.32, 1.48, 2.68, 4.12):
        solid.box((0, y, 0), (3.94, .19, .18))
        light.box((0, y + .09, -.11), (3.93, .065, .07))
    solid.box((-side * 1.73, 2.12, -.12), (.27, .75, .15))
    leaf = _model("HotelGuardShutter", solid, light, "Slatted security shutter", "Brass safety rails")
    side_name = "Left" if side < 0 else "Right"
    return _animated(f"HotelGate{side_name}", BREACH_SIGNAL, leaf, (
        ((0, 0, 0), 0), ((side * 1.72, 1.25, 1.80), .16),
        ((side * 2.71, 3.45, 5.60), .49), ((side * 3.32, 2.91, 9.60), .48),
        ((side * 3.89, -.09, 15.0), .64),
    ), tumble=-side * 79)


def _gate_fragments():
    models = []
    for section, width, advance in (("Outer", 4.0, 9.3), ("Inner", 2.7, 13.8), ("Upper", 2.8, 17.2)):
        for side in (-1, 1):
            solid, light = SolidMesh(), SolidMesh()
            for i in range(4):
                x = side * (.23 * i + .20)
                y = .49 * (i % 2) + .15
                z = .12 * i
                solid.box((x, y, z), (.11, .72 + i * .11, .08))
                light.box((x + side * .055, y + .19, z - .065), (.12, .32, .04))
            key = f"HotelBreach{section}{'Left' if side < 0 else 'Right'}"
            cluster = _model("HotelBrassSplinters", solid, light, "Broken metal strips", "Glints on flying edges")
            models.append(_animated(key, BREACH_SIGNAL, cluster, (
                ((0, 0, 0), 0), ((side * width * .83, 3.8, advance * .43), .42),
                ((side * width, 5.4, advance * .72), .43), ((side * width * 1.25, -.45, advance), .85),
            ), tumble=side * advance * 8))
    return models


def _impact_sparks():
    light = SolidMesh()
    for i in range(16):
        angle = .26 + i * (pi - .52) / 15
        ux, uy = cos(angle), sin(angle)
        inner = 1.0 + (i % 3) * .55
        outer = 3.7 + (i % 4) * .63
        width = .09 + (i % 3) * .047
        z = i * .015
        points = ((ux * inner, uy * inner, z),
                  (ux * (inner + .45) - uy * width, uy * (inner + .45) + ux * width, z),
                  (ux * outer, uy * outer, z),
                  (ux * (inner + .45) + uy * width, uy * (inner + .45) - ux * width, z))
        light.face(points)
    key = "HotelSecuritySparks"
    script = ("SImpact;.01,.01,.01;.94,.94,.94;.13;"
              "SImpact;.94,.94,.94;1.18,1.18,1.18;.25;"
              "SImpact;1.18,1.18,1.18;.01,.01,.01;.35;")
    emission = light.child("Glowing metal sparks", GLOW_MATERIAL)
    return _prop(key, _tween_part("Impact", key, BREACH_SIGNAL, [emission], script, scale=.01))


def _rain_light():
    solid, light = SolidMesh(), SolidMesh()
    solid.box((0, .25, 0), (.83, .50, .83))
    solid.box((0, 3.24, 0), (.25, 6.49, .25))
    solid.box((.84, 6.4, 0), (1.9, .18, .52))
    light.box((1.45, 6.29, 0), (.78, .13, .49))
    # Long floor glints on the wet curb and a few oblique lines beneath the lamp.
    for x, z, length in ((-.07, 1.0, 4.6), (.35, .55, 3.8), (.98, 1.10, 2.2)):
        light.box((x, .04, z), (.12, .035, length))
    for x, y, z in ((1.34, 4.6, -.4), (1.48, 3.3, .65), (.96, 2.5, -.56), (1.26, 1.27, .48)):
        light.face(((x, y, z), (x + .065, y, z), (x - .072, y + .75, z), (x - .137, y + .75, z))[::-1])
    return _model("HotelRainLamp", solid, light, "Curb lamp", "Rain streaks and wet pavement glints")


def _street_facade():
    solid, light = SolidMesh(), SolidMesh()
    solid.box((0, 5.0, 0), (6.1, 10.0, 17.1))
    solid.box((.3, 11.7, 1.0), (5.3, 3.5, 12.6))
    solid.box((0, 13.55, 1.1), (6.65, .32, 13.2))
    # Building faces the street with shallow projecting mullions and warm rooms.
    for z in (-5.73, -2.86, 0, 2.86, 5.73):
        for y in (2.73, 5.29, 7.82, 11.6):
            solid.box((-3.16, y, z), (.24, 1.28, 1.56))
            light.box((-3.30, y, z), (.083, .91, 1.21))
            solid.box((-3.36, y, z), (.048, .91, .13))
    solid.box((-3.13, 1.49, .12), (.30, .34, 16.40))
    light.box((-3.31, 1.65, .12), (.09, .10, 15.7))
    return _model("HotelWetStreetFacade", solid, light, "Neighbouring hotel frontage", "Lit windows and sign band")


def _exit_landmark():
    solid, light = SolidMesh(), SolidMesh()
    solid.box((-5.7, 4.80, .55), (23.0, 9.6, 6.2))
    solid.box((-5.7, 10.25, 1.12), (16.7, 1.4, 6.1))
    solid.box((-5.7, 11.8, .12), (11.3, 1.85, 4.1))
    for x in (-15.6, -12.30, .70, 4.0):
        solid.column(x, -2.96, ((0, .55), (1.4, .55), (1.6, .39), (8.9, .40), (9.2, .67)), 8)
        light.box((x, 5.35, -3.39), (.23, 5.4, .085))
    for x in (-9.20, -5.70, -2.20):
        light.box((x, 3.9, -2.62), (2.1, 4.2, .14))
        solid.box((x, 3.72, -2.73), (.14, 4.2, .10))
    light.box((-5.7, 10.14, -2.02), (9.9, .21, .10))
    light.box((-5.7, 11.93, -2.02), (4.1, .35, .10))
    return _model("HotelDistantTaxiCourt", solid, light, "Taxi court entrance opposite the hotel", "Street-facing windows")


def _hotel_geometry(arrangement):
    geometry = street_geometry(arrangement, "genesis", themed=True)
    floor_row = floor(FLOOR / SLICE)
    for chunk in geometry["chunkData"]:
        column, row, index = map(int, chunk["id"].split(","))
        if row == floor_row and column in (-1, 0):
            # Continue the native hall floor beneath the guests near the wings.
            left, right = (-12, -6) if column == -1 else (6, 12)
            near = index * SLICE
            _face(chunk, ((left, FLOOR, near), (left, FLOOR, near + SLICE),
                          (right, FLOOR, near + SLICE), (right, FLOOR, near)),
                  (column * SLICE, row * SLICE, near))
    return geometry


def hotel(arrangement):
    """Construct the hotel lobby, club, back of house, and rainy drive."""
    from .hotel_rhythm import GALLERY_MOVEMENT, SLALOM_MOVEMENT

    starts = {phase["name"]: phase["start"] for phase in reversed(arrangement["phases"])}
    club, service, street = (starts[name] for name in ("Pursuit", "Blackout", "Finale"))
    duration = arrangement["duration"]
    speed = WORLD_UNITS_PER_SECOND
    signal = "HotelServiceLiftReveals"
    lift_time = service
    solid_ranges, dynamic_ranges = {}, {}
    models = [_lobby_bay(), _chandelier(), _check_in(), _luggage(), _club_bay(), _catwalk(),
              _dj_stage(), _booth(), _gallery_equipment(), _threshold("HotelClubPortal", 15.6, 7.6),
              _threshold("HotelServicePortal", 14.0, 5.2), _service_bay(), _kitchen(),
              _lift_frame(), _lift_door("HotelLeftLiftDoor", signal, -1),
              _lift_door("HotelRightLiftDoor", signal, 1), _drive_canopy(), _sedan(),
              _rain_light(), _exit_landmark(), _ballroom_sculpture(), _floor_inlay(), _street_facade(),
              _stage_wing(), _ballroom_crown(-1), _ballroom_crown(1), _security_portal(),
              _security_leaf(-1), _security_leaf(1), *_gate_fragments(), _impact_sparks(),
              _mirrorball_mount(), _mirrorball_shell(-1), _mirrorball_shell(1), _mirrorball_flash(),
              _floor_channel()]

    def place(key, at, x=0, y=FLOOR, yaw=0, *, scale=1, depth=None, sightline=5, moving=False):
        z = at * speed
        props = dynamic_ranges if moving else solid_ranges
        center = floor(z / ROOM_LENGTH)
        instance = _placement(key, x, y, z, yaw, scale)
        if depth is not None:
            instance["scale"] = _point((scale, scale, depth / ROOM_LENGTH))
        props.setdefault((max(-1, center - sightline), center + 3), []).append(instance)

    def room(key, start, end):
        near, far = start * speed, end * speed
        cells = max(1, ceil((far - near) / ROOM_LENGTH))
        length = (far - near) / cells
        for i in range(cells):
            place(key, (near + (i + .5) * length) / speed, depth=length, sightline=4)

    room("HotelLobbyBay", -4, club)
    for at in (6.9, 19.8, 31.7):
        place("HotelHaloChandelier", at)
    place("HotelCheckIn", 12.54, -11.9)
    place("HotelLuggage", 27.41, 11.7, yaw=-.28)
    place("HotelClubPortal", club, sightline=7)

    room("HotelClubBay", club, service)
    for side, name in ((-1, "Left"), (1, "Right")):
        place(f"HotelChandelier{name}", club + 11.4, sightline=8, moving=True)
        place("HotelStageWing", club + 8.75, side * 9.65)
        place("HotelStageWing", club + 9.40, side * 12.2)
    for at in (58.3, 94.7, 131.7):
        place("HotelBallroomOrgans", at)
    for at in (43.1, 53.2, 66.2, 79.8, 95.9, 108.3, 132.7, 152.4, 167.0, 179.6):
        place("HotelBallroomInlay", at)
    for at, side in DJ_PODIUMS:
        place("HotelDJPodium", at, side * 12.2, yaw=0 if side > 0 else pi)
    for i, at in enumerate(CATWALK_TIMES):
        side = 1 if i % 2 == 0 else -1
        yaw = 0 if side > 0 else pi
        place("HotelCatwalk", at, side * 10.25, yaw=yaw)
        place("HotelGalleryEquipment", at + .30, side * 10.45, FLOOR + 3.49, yaw=yaw)
    for i, at in enumerate(BOOTH_TIMES):
        side = 1 if i % 2 == 0 else -1
        place("HotelVelvetBooth", at, side * 12.0, yaw=0 if side > 0 else pi)
        if at in (112.54, 157.92):
            place("HotelVelvetBooth", at + .9, -side * 12.0, yaw=pi if side > 0 else 0)

    for at, kind, side in (*SLALOM_MOVEMENT, *GALLERY_MOVEMENT):
        for x in ((-side * 2.65,) if kind == "sidestep" else (-4.42, 4.42)):
            place("HotelFloorChannel", at, x)
    place("HotelMirrorballMount", MIRRORBALL_AT, sightline=7)
    for side_name in ("Left", "Right"):
        place(f"HotelMirrorball{side_name}", MIRRORBALL_AT, y=FLOOR + 7.44,
              sightline=8, moving=True)
    place("HotelMirrorballFlash", MIRRORBALL_AT - .9, y=FLOOR + 7.44, sightline=8, moving=True)

    place("HotelServicePortal", service, sightline=6)
    room("HotelServiceBay", service, street)
    lift_at = lift_time + 6.0
    place("HotelServiceLift", lift_at, 11.4, sightline=6)
    for key in ("HotelLeftLiftDoor", "HotelRightLiftDoor"):
        place(key, lift_at - .21, 11.4, sightline=7, moving=True)
    place("HotelKitchenLine", 198.18, -8.5)
    place("HotelKitchenLine", 207.41, 8.5, yaw=pi)
    place("HotelKitchenLine", 212.55, -8.51)
    place("HotelServicePortal", street - .78)

    place("HotelArrivalCanopy", street + 1.7, sightline=7)
    place("HotelStageWing", 224.15, 9.75)
    place("HotelGetawaySedan", (GATE_Z - 27.62) / speed, 9.65, sightline=7, moving=True)
    for at, side in ((222.6, -1), (226.8, 1), (230.2, -1), (233.65, 1), (238.15, -1)):
        place("HotelRainLamp", at, 15.05 if side > 0 else -9.33, yaw=0 if side < 0 else pi)
    for at, side in ((223.2, -1), (226.0, 1), (231.4, -1), (234.7, 1), (240.0, -1), (243.1, 1)):
        place("HotelWetStreetFacade", at, side * 18.65, yaw=0 if side > 0 else pi)
    place("HotelRainLamp", 234.54, -7.75)
    place("HotelDistantTaxiCourt", duration + 29 / speed, sightline=8)
    place("HotelSecurityPortal", GATE_Z / speed, GARAGE_X, sightline=8)
    place("HotelSecurityPortal", (GATE_Z + 15.5) / speed, GARAGE_X, sightline=9)
    place("HotelSecuritySparks", (GATE_Z - 1.38) / speed, GARAGE_X,
          y=FLOOR + 1.74, sightline=8, moving=True)
    for side, name in ((-1, "Left"), (1, "Right")):
        place(f"HotelGate{name}", GATE_Z / speed, GARAGE_X + side * 2.05, sightline=9, moving=True)
        for section, offset, height in (("Outer", 3.0, .6), ("Inner", 1.6, 1.5), ("Upper", .7, 3.1)):
            place(f"HotelBreach{section}{name}", GATE_Z / speed, GARAGE_X + side * offset,
                  y=FLOOR + height, sightline=9, moving=True)

    def windows(groups):
        return [{"range": f"{first},{last}", "members": members}
                for (first, last), members in sorted(groups.items())]

    art = {"staticProps": [], "propsDictionary": models, "staticCullingRanges": windows(solid_ranges),
           "dynamicProps": [], "dynamicCullingRanges": windows(dynamic_ranges)}
    # Each event is the moment its change is seen, and no script waits inside (gunkata/hotel_setpieces.py, `on_cue`).
    # Nothing is put back after a wait: the getaway sedan, the gate and its splinters end the level as they were left.
    from .hotel_setpieces import on_cue

    events = tuple(on_cue(models, [(club, BALLROOM_SIGNAL), (MIRRORBALL_CUE, MIRRORBALL_SIGNAL), (lift_time, signal),
                                   (GETAWAY_CUE, GETAWAY_SIGNAL), (BREACH_CUE, BREACH_SIGNAL)]))
    return Stage(dict(COLORS), art, events, "Normal", lighting=dict(LIGHTING),
                 geometry=_hotel_geometry(arrangement))


def hotel_marks(arrangement):
    """Return spawn suggestions and visible foot positions at authored landmarks."""
    starts = {phase["name"]: phase["start"] for phase in reversed(arrangement["phases"])}
    club, service, street = (starts[name] for name in ("Pursuit", "Blackout", "Finale"))
    # Listing time refers to the scenery position, and paired doors share one approach cue.
    placements = [
        ("Check-in desk aisle", -9.1, FLOOR, 12.54, "Near"),
        ("Opposite lobby sconce", 7.3, FLOOR, 15.12, "Near"),
        ("Luggage trolley aisle", 8.65, FLOOR, 27.41, "Middle"),
        ("Club entrance left", -6.25, FLOOR, club, "Middle"),
        ("Club entrance right", 6.25, FLOOR, club, "Middle"),
        ("First catwalk floor aisle", 6.28, FLOOR, 51.20, "Far"),
        ("Left DJ plinth aisle", -8.65, FLOOR, 55.10, "Middle"),
        ("Dance gallery floor aisle", -6.35, FLOOR, 64.30, "Middle"),
        ("Right DJ plinth aisle", 8.65, FLOOR, 87.92, "Far"),
        ("Opposite gallery floor aisle", -6.36, FLOOR, 90.80, "Far"),
        ("First VIP left booth", -8.55, FLOOR, 112.54, "Middle"),
        ("First VIP right booth", 8.55, FLOOR, 112.54, "Middle"),
        ("Rear DJ plinth aisle", -8.65, FLOOR, 127.15, "Near"),
        ("Rear catwalk approach", 6.38, FLOOR, 139.80, "Far"),
        ("Second VIP left booth", -8.60, FLOOR, 157.92, "Middle"),
        ("Second VIP right booth", 8.60, FLOOR, 157.92, "Middle"),
        ("Rear service doorway left", -5.65, FLOOR, service + .55, "Middle"),
        ("Rear service doorway right", 5.65, FLOOR, service + .55, "Middle"),
        ("Open service lift aisle", 6.90, FLOOR, service + 7.1, "Near"),
        ("Kitchen prep line", -6.25, FLOOR, 198.18, "Near"),
        ("Dish hatch passage", 6.25, FLOOR, 207.41, "Near"),
        ("Porte-cochère threshold left", -5.6, FLOOR, street + 1.7, "Near"),
        ("Porte-cochère threshold right", 5.6, FLOOR, street + 1.7, "Near"),
        ("Pickup canopy guard", 7.95, FLOOR, 224.15, "Near"),
        ("Lobby luggage recess", 7.8, FLOOR, 22.76, "Near"),
        ("Lobby checkout side", -7.0, FLOOR, 32.02, "Near"),
        ("West curb lamp pool", -6.7, FLOOR, 230.2, "Near"),
        ("Security marshal beside the curb", -5.35, FLOOR, 234.541, "Near"),
    ]
    for index, at in enumerate(CATWALK_TIMES):
        side = 1 if index % 2 == 0 else -1
        # Stage these entrances at the ends of the gallery's floor aisle.
        placements.extend((
            (f"Catwalk {index + 1} floor entrance", side * 6.32, FLOOR, at - 1.50, "Middle"),
            (f"Catwalk {index + 1} understage aisle", side * 6.65, FLOOR, at + 1.58, "Near"),
        ))
    for index, at in enumerate(BOOTH_TIMES):
        side = 1 if index % 2 == 0 else -1
        # The first VIP booth has a paired entrance before its left aisle opens.
        aisle_time = at + {45.8: 1.46, 112.54: .53}.get(at, -1.22)
        placements.append((f"Booth {index + 1} front aisle", side * 8.64, FLOOR, aisle_time, "Middle"))
    for index, (at, side) in enumerate(DJ_PODIUMS):
        placements.append((f"Mix desk {index + 1} side entrance", side * 8.45, FLOOR, at + 1.35, "Near"))
    lead = {"Near": 12, "Middle": 20, "Far": 30}
    speed = WORLD_UNITS_PER_SECOND
    marks = [(round(at - lead[distance] / speed, 6), name, x, round(y, 6), round(at * speed, 6), distance)
             for name, x, y, at, distance in placements]
    for side, name in ((-1, "left"), (1, "right")):
        marks.append((club + 60 / 117 * 2, f"Ballroom {name} flank", side * 5.75,
                      FLOOR, club * speed + 26.1 + (side > 0) * 1.5, "Far"))
    return tuple(sorted(marks))


def _flank_sequence(name, x, lead):
    side = -1 if x < 0 else 1
    yaw = atan2(-x, -lead)
    dx, dz = -side * 2.4, -3.1
    end = _point((cos(yaw) * dx - sin(yaw) * dz, 0, sin(yaw) * dx + cos(yaw) * dz))
    origin = "0,0,0"
    start = 0 if side < 0 else .35
    travel = .78 if side < 0 else .86
    aim = start + travel
    fire = 3.3 if side < 0 else 3.63

    def action(kind, at, duration=0, position=end, destination=end, **extra):
        return {"enemyAction": f"EnemyAction{kind}", "properties": {
            "SequenceStartTime": str(round(at, 6)), "Duration": str(round(duration, 6)),
            "LocalStartingPoint": position, "LocalEndingPoint": destination,
            "LocalStartingRotation": "0,0,0,1", "LocalEndingRotation": "0,0,0,1", **extra,
        }}

    actions = []
    if start:
        actions.append(action("Wait", 0, start, origin, origin, waitTime=str(start)))
    actions.extend((
        action("Move", start, travel, origin, destinationPoint=end, destionationRotation="",
               speed="1", facing="Forward", isOverrideAnimationSpeed="False", animationSpeedOverride="0"),
        action("AimStart", aim), action("Wait", aim, fire - aim, waitTime=str(round(fire - aim, 6))),
        action("Fire", fire), action("Wait", fire, 2, waitTime="2"),
    ))
    return {"name": name, "playerActionLerp": .1, "enemySequence": actions}


def hotel_actions(draft):
    """Stage the ballroom flank and clear the getaway car's reveal."""
    names = {"Ballroom left flank": "HotelLeftFlank", "Ballroom right flank": "HotelRightFlank"}
    sequences = list(draft.get("target_sequences", ()))
    events = []
    for event in draft["events"]:
        if BREACH_CUE <= event["time"] < BREACH_CUE + BREACH_REVEAL:
            continue
        name = names.get(event.get("landmark"))
        if name:
            x, _, z = event["target_position"]
            sequences.append(_flank_sequence(name, x, z - event["time"] * WORLD_UNITS_PER_SECOND))
            event = {**event, "target_sequence": name}
        events.append(event)
    return {**draft, "events": events, "target_sequences": sequences}
