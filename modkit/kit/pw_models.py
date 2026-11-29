#!/usr/bin/env python3
"""pw_models.py - geometry of the enemy models added for out6 (owned by pw_marine.py, which calls in here).

Everything is built with the pinned gunkata modelkit `Shape` primitives (pinned_models/) directly in Unity space (+y up, the enemy faces +z,
its left is -x). Skinned builders return [(bone name, geometry key, (n,3,3) triangles in the mesh's bind space)];
static builders return {geometry key: (n,3,3) triangles in the frame of the stock part they replace}. Geometry keys
are mapped to materials by pw_marine (COLOUR_SLOT / LEGACY_SUB). All designs are original.

  program_tier(J, tier)   'tough' (2 hits: armour plates, RED circuits, tall visor crest), 'heavy' (4 hits: very
                          bulky, shoulder pylons above the head, WHITE-GOLD circuits), 'pshield' (carrier of the
                          hard-light shield) on the 35-bone robot skeletons
  bit_parts()             FlyingBomb of "Programs": a hovering "bit" on the 2-bone skull rig (Head, Jaw)
  cycle_parts(J)          the mount of the "Programs" mounted enemy: a light cycle, rigid on the horse bone Spine2
  hidden_parts(J)         the mount of the "Marines" mounted enemy: nothing visible (one zero-area triangle per
                          submesh; the jump pack and its flames are part of the rider)
  jump_pack(J, add)       the jump pack and exhaust flames of the assault Marine (called by pw_marine.marine_parts)
  TURRETS[name]()         static parts of the four turrets and the two trap orbs
  hardlight_shield()      the Programs shield (frame of the stock riot_shield_2089)
"""
import numpy as np


def _M():
    import pw_marine as M
    return M


def _S():
    return _M()._kit()[1].Shape()


def _T(sh):
    return np.array(sh.triangles, float).reshape(-1, 3, 3)


def _t(p):
    return tuple(float(x) for x in p)


V = lambda *a: np.array(a, float)


def _quad_tube(sh, a, b, r0, r1=None, sides=4):
    sh.tube(_t(a), _t(b), r0, r1, sides=sides)


# ------------------------------------------------------------------ Programs: tiers on the robot skeletons
TIERS = {   # limb radius factor, torso factor, circuit key, circuit line radius, helmet factor
    'tough': dict(a=1.30, b=1.25, ck='circuit2', lr=.019, hk=1.08),
    'heavy': dict(a=1.62, b=1.48, ck='circuit4', lr=.022, hk=1.22),
    'pshield': dict(a=1.12, b=1.10, ck='circuit', lr=.013, hk=1.0),
}


def program_tier(J, tier):
    """a Program of a higher tier. The one-shot Program (pw_marine.program_parts) is slim with thin ORANGE lines and
    a smooth helmet. 'tough': thicker limbs, angular shoulder plates, chest slab with a chevron, bracers, shin guards,
    a tall blade crest over the helmet, all circuits RED and thick. 'heavy': about 1.5 x as broad, block shoulders
    carrying two pylons that rise above the head, a lit hexagonal chest core, a wide visor slab, WHITE-GOLD circuits.
    'pshield': a slightly stockier one-shot build in orange (its hard-light shield is the cue)."""
    M = _M(); _ring, _arc = M._ring, M._arc_band; k = TIERS[tier]; a, b, ck, lr = k['a'], k['b'], k['ck'], k['lr']
    parts = []
    add = lambda bone, key, sh: parts.append((bone, key, _T(sh)))
    toe = lambda n: J.get(n + 'ToeBase', J[n + 'Foot'] + V(0, -J[n + 'Foot'][1] + .02, .14))
    for side, name in ((-1, 'Left'), (1, 'Right')):
        hipj, knee, ank, tb = J[name + 'UpLeg'], J[name + 'Leg'], J[name + 'Foot'], toe(name)
        s, g = _S(), _S()
        s.lathe(_t(hipj + V(0, .05, 0)), _t(knee), ((0, .092 * a), (.5, .096 * a), (1, .07 * a)), sides=6)
        g.tube(_t(hipj + V(side * .098 * a, -.06, 0)), _t(knee + V(side * .077 * a, .05, 0)), lr, sides=4)
        add(name + 'UpLeg', 'armour', s); add(name + 'UpLeg', ck, g)
        s, g = _S(), _S()
        s.lathe(_t(knee), _t(ank), ((0, .066 * a), (.3, .084 * a), (1, .05 * a)), sides=6)
        s.dome(_t(knee + V(0, 0, .035)), (.056 * a, .065 * a, .05 * a), sides=6, bands=2, sweep=180)
        g.tube(_t(knee + V(side * .084 * a, -.09, 0)), _t(ank + V(side * .058 * a, .05, 0)), lr, sides=4)
        if tier in ('tough', 'heavy'):                            # shin guard: a square plate down the front of the shin
            d = ank - knee; p0, p1 = knee + d * .12 + V(0, 0, .05 * a), knee + d * .82 + V(0, 0, .04 * a)
            s.tube(_t(p0), _t(p1), .085 * a, .06 * a, sides=4)
            g.tube(_t(p0 + V(0, 0, .075 * a)), _t(p1 + V(0, 0, .055 * a)), lr, sides=4)
        add(name + 'Leg', 'armour', s); add(name + 'Leg', ck, g)
        s = _S(); x = ank[0]; w = .05 * a
        s.hull([[(x - w, 0, ank[2] - .07), (x + w, 0, ank[2] - .07), (x + w * .9, 0, tb[2] + .09), (x - w * .9, 0, tb[2] + .09)],
                [(x - w * .9, ank[1] + .02, ank[2] - .06), (x + w * .9, ank[1] + .02, ank[2] - .06), (x + w * .6, .035, tb[2] + .07), (x - w * .6, .035, tb[2] + .07)]])
        add(name + 'Foot', 'armour', s)
    hy, cz = J['Hips'][1], float(J['Spine1'][2])
    s, g = _S(), _S()
    s.hull([_ring(J['LeftUpLeg'][1] - .12, .06 * b, .06 * b, 8, 0, cz), _ring(J['LeftUpLeg'][1], .165 * b, .10 * b, 8, 0, cz), _ring(hy + .07, .135 * b, .09 * b, 8, 0, cz)])
    _arc(g, (0, 0, cz), .137 * b, .092 * b, 0, 360, 8, hy + .03, hy + .03 + lr * 2.6, .008)
    if tier in ('tough', 'heavy'):                                # hip plates
        for side in (-1, 1): s.box((side * .19 * b, J['LeftUpLeg'][1] - .02, cz), (.05, .20, .17 * b), taper=(1, .7))
    add('Hips', 'armour', s); add('Hips', ck, g)
    ys = [hy + .06, J['Spine1'][1] + .02, J['Spine2'][1] + .03, J['Neck'][1] - .05, J['Neck'][1] + .01]
    rx = [.125 * b, .115 * b, .18 * b, .185 * b, .07 * b]; rz = [.085 * b, .08 * b, .112 * b, .115 * b, .06 * b]
    s = _S(); s.hull([_ring(ys[0], rx[0], rz[0], 8, 0, cz), _ring(ys[1], rx[1], rz[1], 8, 0, cz)]); add('Spine', 'armour', s)
    s = _S(); s.hull([_ring(ys[i], rx[i], rz[i], 8, 0, cz) for i in (1, 2, 3, 4)])
    s.tube(_t(J['Neck'] + V(0, -.02, 0)), _t(J['Head'] + V(0, .03, 0)), .042 * b, sides=6); add('Spine2', 'armour', s)

    def front(x, y, lift=.006):
        aa, bb = np.interp(y, ys, rx), np.interp(y, ys, rz)
        return (x, y, cz + bb * np.sqrt(max(1 - (x / aa) ** 2, .05)) * np.cos(np.pi / 8) + lift)
    g = _S(); y3, y2, y1 = ys[3] - .01, ys[2] - .01, ys[1] + .03
    if tier == 'pshield':                                         # the one-shot build's asymmetric traces
        traces = [[(0, y3), (0, y2 - .03)], [(0, y2 + .03), (-.075, y2 - .04), (-.075, y1)], [(0, y2 + .07), (.10, y2 + .07), (.10, y2 - .05)]]
        for line in traces:
            for p, q in zip(line, line[1:]): g.tube(front(*p), front(*q), lr * .8, sides=4)
    elif tier == 'tough':                                         # chest slab with a thick chevron
        s = _S(); zf = cz + rz[2] + .012
        s.hull([[(-.17 * b, y2 - .05, zf - .03), (.17 * b, y2 - .05, zf - .03), (.19 * b, y3 + .01, zf - .05), (-.19 * b, y3 + .01, zf - .05)],
                [(-.13 * b, y2 - .03, zf + .035), (.13 * b, y2 - .03, zf + .035), (.15 * b, y3 - .01, zf + .02), (-.15 * b, y3 - .01, zf + .02)]])
        add('Spine2', 'armour', s)
        for sd in (-1, 1):
            g.plate([(sd * .135 * b, y3 - .025, zf + .028), (sd * .135 * b, y3 - .075, zf + .033), (0, y2 - .02, zf + .045), (0, y2 + .035, zf + .042)], .016)
        g.box((0, y1 + .02, cz + np.interp(y1, ys, rz) + .004), (.05, .10, .016))
    else:                                                         # heavy: lit hexagonal core in a raised collar
        s = _S(); yc = (y2 + y3) / 2 - .01; zf = cz + rz[2]
        s.tube((0, yc, zf - .03), (0, yc, zf + .045), .165, .15, sides=6); add('Spine2', 'armour', s)
        g.tube((0, yc, zf + .04), (0, yc, zf + .065), .115, .10, sides=6)
        for sd in (-1, 1):
            g.box((sd * .20 * b, yc + .02, zf - .012 * b + .0), (.035, .20, .03))
        g.box((0, y1 + .03, cz + np.interp(y1, ys, rz) + .006), (.20 * b, .035, .016))
    add('Spine2', ck, g)
    # disc on the back: plate, lit rim, lit hub (twice the size on the heavy)
    s, g, hub = _S(), _S(), _S(); dy = ys[2] + .03; zb = cz - np.interp(dy, ys, rz) + .01; dr = .135 * (1.35 if tier == 'heavy' else 1.1 if tier == 'tough' else 1.0)
    s.tube((0, dy, zb), (0, dy, zb - .035), dr, sides=12)
    g.tube((0, dy, zb - .008), (0, dy, zb - .027), dr + .015 + lr * .5, sides=12); hub.tube((0, dy, zb - .035), (0, dy, zb - .043), dr * .3, sides=8)
    add('Spine2', 'armour', s); add('Spine2', ck if tier != 'pshield' else 'rim', g); add('Spine2', 'glow', hub)
    # arms
    for side, name in ((-1, 'Left'), (1, 'Right')):
        Sh, E, W = J[name + 'Arm'], J[name + 'ForeArm'], J[name + 'Hand']
        d = (W - E) / np.linalg.norm(W - E); n = np.cross(d, V(0, 0, 1)); n /= np.linalg.norm(n); n = n if n[1] > 0 else -n
        s = _S(); s.dome(_t(Sh + V(side * .01, .0, 0)), (.078 * a, .07 * a, .078 * a), sides=6, bands=3, sweep=180)
        s.lathe(_t(Sh), _t(E), ((0, .066 * a), (.5, .062 * a), (1, .05 * a)), sides=6); add(name + 'Arm', 'armour', s)
        s, g = _S(), _S(); s.lathe(_t(E), _t(W), ((0, .05 * a), (.3, .066 * a), (1, .044 * a)), sides=6)
        if tier in ('tough', 'heavy'):                            # bracer
            s.tube(_t(E + d * .06), _t(E + (W - E) * .8), .082 * a, .07 * a, sides=4)
            g.tube(_t(E + d * .07 + n * .09 * a), _t(W - d * .06 + n * .078 * a), lr, sides=4)
        else:
            g.tube(_t(E + d * .07 + n * .066 * a), _t(W - d * .03 + n * .052 * a), lr, sides=4)
        add(name + 'ForeArm', 'armour', s); add(name + 'ForeArm', ck, g)
        s = _S(); s.tube(_t(W), _t(W + d * .12), .042 * a, .034 * a, sides=4); add(name + 'Hand', 'armour', s)
        # shoulder armour, fixed to the chest so the silhouette does not change when the arm aims
        s, g = _S(), _S(); X = abs(Sh[0])
        if tier == 'tough':                                       # angular plate sloping out and down over the shoulder
            s.hull([[(side * (X - .09), Sh[1] + .05, cz - .14), (side * (X - .09), Sh[1] + .05, cz + .14), (side * (X - .09), Sh[1] + .16, cz + .12), (side * (X - .09), Sh[1] + .16, cz - .12)],
                    [(side * (X + .25), Sh[1] - .07, cz - .17), (side * (X + .25), Sh[1] - .07, cz + .17), (side * (X + .25), Sh[1] + .03, cz + .15), (side * (X + .25), Sh[1] + .03, cz - .15)]])
            g.box((side * (X + .257), Sh[1] - .02, cz), (.02, .085, .31))
            g.plate([(side * (X - .03), Sh[1] + .145, cz + .128), (side * (X + .22), Sh[1] + .045, cz + .152), (side * (X + .22), Sh[1] + .005, cz + .158), (side * (X - .03), Sh[1] + .10, cz + .134)], .014)
            add('Spine2', 'armour', s); add('Spine2', ck, g)
        if tier == 'heavy':                                       # block shoulder carrying a pylon that rises above the head
            top = J['Head'][1] + .46
            s.box((side * (X + .10), Sh[1] + .04, cz), (.34, .26, .34), taper=(.85, .85))
            s.box((side * (X + .13), (Sh[1] + .17 + top) / 2, cz - .03), (.17, top - Sh[1] - .17, .19), taper=(.55, .55))
            g.box((side * (X + .13), (Sh[1] + .22 + top) / 2 - .02, cz + .075), (.05, (top - Sh[1] - .22) * .8, .03), taper=(.6, 1))
            g.box((side * (X + .275), Sh[1] + .04, cz), (.02, .05, .30))
            g.box((side * (X + .13), top + .012, cz - .03), (.11, .024, .12))
            add('Spine2', 'armour', s); add('Spine2', ck, g)
    # helmet
    H = J['Head']; s, g, c = _S(), _S(), _S(); hk = k['hk']
    s.dome(_t(H + V(0, .11, .0)), (.088 * hk, .108 * hk, .104 * hk), sides=8, bands=4, sweep=180)
    s.hull([_ring(H[1], .04 * hk, .04 * hk, 6, 0, H[2] + .045), _ring(H[1] + .075, .072 * hk, .07 * hk, 6, 0, H[2] + .03)])
    if tier == 'heavy':                                           # wide visor slab
        s.box(_t(H + V(0, .125, .02)), (.26, .075, .22), taper=(.9, .9))
        g.box(_t(H + V(0, .125, .135)), (.22, .034, .014))
    else:
        _arc(g, _t(H + V(0, 0, .0)), .0885 * hk, .1045 * hk, -78, 78, 6, H[1] + .108 * hk, H[1] + .136 * hk + (.012 if tier == 'tough' else 0), .008)
    if tier == 'tough':                                           # tall blade crest, front to back, lit along its edge
        y0, y1 = H[1] + .16, H[1] + .50                           # a wedge 11 cm wide at the brow, so it also reads from the front
        s.hull([[(-.055, y0, H[2] - .13), (.055, y0, H[2] - .13), (.055, y0, H[2] + .10), (-.055, y0, H[2] + .10)],
                [(-.02, y1 - .06, H[2] - .11), (.02, y1 - .06, H[2] - .11), (.02, y1, H[2] + .05), (-.02, y1, H[2] + .05)]])
        c.hull([[(-.042, y0 + .03, H[2] + .104), (.042, y0 + .03, H[2] + .104), (.042, y0 + .03, H[2] + .124), (-.042, y0 + .03, H[2] + .124)],
                [(-.026, y1 + .01, H[2] + .052), (.026, y1 + .01, H[2] + .052), (.026, y1 + .03, H[2] + .075), (-.026, y1 + .03, H[2] + .075)]])   # lit leading edge
        c.hull([[(-.026, y1 + .005, H[2] + .06), (.026, y1 + .005, H[2] + .06), (.026, y1 + .03, H[2] + .06), (-.026, y1 + .03, H[2] + .06)],
                [(-.026, y1 - .055, H[2] - .115), (.026, y1 - .055, H[2] - .115), (.026, y1 - .03, H[2] - .115), (-.026, y1 - .03, H[2] - .115)]])   # lit top edge
        add('Head', ck, c)
    elif tier == 'pshield':
        s.box(_t(H + V(0, .16, -.085)), (.022, .11, .09), taper=(1, .5))
    add('Head', 'armour', s); add('Head', 'glow', g)
    return parts


# ------------------------------------------------------------------ Programs: FlyingBomb "bit"
def bit_parts(J=None):
    """a hovering "bit" in the frame of the stock Enemy_skull mesh (Head bone at the origin, faces +z; the prefab
    scales it x2; stock hit capsule about (0, .054, .021)). A black faceted core with a lit eye, an orange halo ring
    round its waist and two orange prongs; the lower jaw of the rig carries a second prong pair that opens and shuts
    with the stock bite animation. Keys: bit_eye (stock palette glow, submesh 0), bit_body (1), bit_ring (2)."""
    M = _M(); _ring, _arc = M._ring, M._arc_band
    body, eye, ring, jaw, jawl = _S(), _S(), _S(), _S(), _S(); c = (0.0, .062, .02)
    body.hull([_ring(c[1] - .085, .012, .012, 6, 0, c[2]), _ring(c[1] - .03, .062, .07, 6, 0, c[2]), _ring(c[1] + .03, .062, .07, 6, 0, c[2]), _ring(c[1] + .085, .012, .012, 6, 0, c[2])])
    body.tube((0, c[1], c[2] + .05), (0, c[1], c[2] + .098), .034, .03, sides=6)                 # eye housing
    eye.tube((0, c[1], c[2] + .098), (0, c[1], c[2] + .108), .024, sides=6)
    _arc(ring, c, .088, .096, 0, 360, 10, c[1] - .008, c[1] + .008, .014)                        # halo
    for sx in (-1, 1):                                                                           # upper prongs
        body.plate([(sx * .05, c[1] + .05, c[2] - .03), (sx * .075, c[1] + .135, c[2] - .07), (sx * .068, c[1] + .06, c[2] - .09)], .014)
        ring.plate([(sx * .076, c[1] + .135, c[2] - .07), (sx * .083, c[1] + .175, c[2] - .09), (sx * .074, c[1] + .125, c[2] - .095)], .012)
        jaw.plate([(sx * .04, -.03, .05), (sx * .055, -.058, .135), (sx * .045, -.052, .02)], .014)                   # lower prongs on the jaw
        jawl.plate([(sx * .056, -.058, .135), (sx * .06, -.064, .16), (sx * .052, -.058, .12)], .012)
    return [('Head', 'bit_body', _T(body)), ('Head', 'bit_eye', _T(eye)), ('Head', 'bit_ring', _T(ring)), ('Jaw', 'bit_body', _T(jaw)), ('Jaw', 'bit_ring', _T(jawl))]


# ------------------------------------------------------------------ mounts (skinned to the stock horse skeleton)
MOUNT_BONE = 'Spine2'        # the steadiest bone of the gallop: its world position moves 9 cm and it swings 9 degrees


def cycle_parts(J):
    """light cycle in the bind space of the stock Horse_Robot mesh (= prefab space: ground y 0, forward +z; the rider's
    centre of mass rides at about (0, 1.72, .66), its feet at (+-.31, .73, .55), the rein hand at (-.09, 1.6, .7)).
    Rigid on the horse bone Spine2, so it hovers and pitches gently with the gallop instead of flexing. Two large
    wheels with lit rims, a low long black hull between and over them with a saddle dip under the rider, foot rails,
    a raised cowl with a lit prow, orange lines along the hull and a short vertical light ribbon behind the rear wheel.
    Keys: armour (black), circuit (orange), glow (stock palette)."""
    assert abs(J[MOUNT_BONE][0]) < .01 and 1.1 < J[MOUNT_BONE][1] < 1.4 and .6 < J[MOUNT_BONE][2] < .9, J[MOUNT_BONE]
    blk, org, glw = _S(), _S(), _S(); R, wy = .60, .60
    for wz in (-.50, 1.72):
        blk.lathe((-.085, wy, wz), (.085, wy, wz), ((0, R * .93), (.22, R), (.78, R), (1, R * .93)), sides=16)       # tyre
        for sx in (-1, 1):
            org.tube((sx * .085, wy, wz), (sx * .105, wy, wz), R * .84, sides=16)                                    # lit rim disc
            blk.tube((sx * .105, wy, wz), (sx * .125, wy, wz), R * .62, sides=12)                                    # dark hub over it
            glw.tube((sx * .125, wy, wz), (sx * .14, wy, wz), R * .14, sides=6)                                      # axle light
    # hull: stations along z as (z, half width, bottom y, top y)
    st = [(-.62, .11, .78, 1.22), (-.20, .17, .52, 1.36), (.25, .19, .44, 1.36), (.70, .19, .44, 1.34), (1.05, .17, .50, 1.50), (1.50, .12, .66, 1.38), (1.92, .06, .86, 1.16)]
    blk.hull([[(-w, y0, z), (w, y0, z), (w * .72, y1, z), (-w * .72, y1, z)] for z, w, y0, y1 in st])
    blk.box((0, 1.55, 1.02), (.50, .05, .06))                                                                        # handlebar
    for sx in (-1, 1):
        blk.box((sx * .27, .70, .55), (.14, .05, .42))                                                               # foot rail under the rider's feet
        org.box((sx * .345, .70, .55), (.016, .034, .42))
        pts = [(z, w, y0 + (y1 - y0) * .55) for z, w, y0, y1 in st]                                                  # orange line along each flank
        for (z0, w0, y0_), (z1, w1, y1_) in zip(pts, pts[1:]):
            org.tube((sx * (w0 * .89 + .012), y0_, z0), (sx * (w1 * .89 + .012), y1_, z1), .017, sides=4)
    glw.plate([(-.05, 1.12, 1.935), (.05, 1.12, 1.935), (.035, .92, 1.935), (-.035, .92, 1.935)], .02)                # prow light
    org.box((0, 1.515, 1.07), (.20, .02, .10))                                                                       # instrument strip
    # light ribbon stub: a thin vertical wall trailing from the rear wheel, cut off square
    org.hull([[(-.016, .10, -1.08), (.016, .10, -1.08), (.016, 1.00, -1.08), (-.016, 1.00, -1.08)],
              [(-.016, .10, -1.78), (.016, .10, -1.78), (.016, 1.00, -1.78), (-.016, 1.00, -1.78)]])
    blk.box((0, .58, -1.14), (.07, 1.02, .08))                                                                       # ribbon emitter post
    return [(MOUNT_BONE, 'armour', _T(blk)), (MOUNT_BONE, 'circuit', _T(org)), (MOUNT_BONE, 'glow', _T(glw))]


def hidden_parts(J):
    """nothing visible: one zero-area triangle per stock submesh at the mount bone (keeps the renderer, its two
    materials and every reference of the prefab as they are)."""
    p = J[MOUNT_BONE]; tri = np.array([[p, p + V(1e-4, 0, 0), p + V(0, 1e-4, 0)]])
    return [(MOUNT_BONE, 'armour', tri), (MOUNT_BONE, 'glow', tri + V(0, 0, 1e-4))]


# ------------------------------------------------------------------ Marines: jump pack of the assault Marine
def jump_pack(J, add):
    """a large jump pack on Spine2 in place of the backpack: a central housing and two turbine nacelles whose
    intakes stand above the shoulders, bell nozzles below, and from each nozzle a two-stage exhaust flame (short
    bright stage in the stock palette glow, long orange cone). The nozzles are canted 20 degrees backwards: the
    rider's chest ends up about 17 degrees forward of upright in the riding clip, so the flames point down and back."""
    sy = float(J['LeftArm'][1]); z0 = float(J['Spine2'][2]) - .30
    pack, trim, hot, flame = _S(), _S(), _S(), _S()
    pack.box((0, sy - .10, z0 + .03), (.36, .46, .22), taper=(.85, .9))
    pack.box((0, sy + .12, z0 + .02), (.20, .12, .16), taper=(.7, .7))
    back = np.array([0, -np.cos(np.radians(20)), -np.sin(np.radians(20))])
    for sx in (-1, 1):
        x = sx * .27; top, bot = np.array([x, sy + .34, z0 - .04]), np.array([x, sy - .40, z0 - .04])
        pack.lathe(_t(top), _t(bot), ((0, .10), (.07, .14), (.80, .14), (1, .105)), sides=8)
        trim.lathe(_t(top + V(0, .035, 0)), _t(top + V(0, -.03, 0)), ((0, .112), (.4, .15), (1, .15)), sides=8)       # intake rim
        hot.tube(_t(top + V(0, .036, 0)), _t(top + V(0, .046, 0)), .085, sides=8)                                     # intake glow
        pack.plate([_t(bot + V(sx * .13, .34, 0)), _t(bot + V(sx * .30, .12, -.05)), _t(bot + V(sx * .13, .02, 0))], .03)   # stabiliser fin
        n0 = bot; n1 = bot + back * .16
        trim.lathe(_t(n0), _t(n1), ((0, .10), (1, .15)), sides=8)                                                     # bell nozzle
        hot.lathe(_t(n1), _t(n1 + back * .26), ((0, .125), (1, .085)), sides=8)                                       # bright first stage
        flame.lathe(_t(n1 + back * .26), _t(n1 + back * .92), ((0, .10), (.45, .07), (1, .008)), sides=8)             # orange tail
    add('Spine2', 'armour', pack); add('Spine2', 'trim', trim); add('Spine2', 'glow', hot); add('Spine2', 'flame', flame)


# ------------------------------------------------------------------ static parts: turrets, trap orbs, shield
def _aquila(sh, c, w, h, d):
    """a simple spread-wing device on a plate facing +z (centre c, width w, height h, depth d)."""
    cx, cy, cz = c
    sh.box((cx, cy, cz), (w * .16, h, d))
    for sx in (-1, 1):
        sh.plate([(cx + sx * w * .08, cy + h * .35, cz), (cx + sx * w * .5, cy + h * .5, cz), (cx + sx * w * .42, cy + h * .05, cz), (cx + sx * w * .08, cy - h * .15, cz)], d)


def tarantula():
    """Marines / Normal Turret: a sentry gun on a tripod with twin heavy bolters. Parts in the frames of the stock
    sentry gun: base (ground at y 0), body (yaw pivot, origin .724 above the base), barrel (pitch pivot; the game's
    muzzle is at (0, .108, 1.012)), gun (the lit muzzle section the game uses as fire indicator, origin (0, .108,
    .738) in the barrel frame)."""
    base, body, bglow, bar, barg, gun = (_S() for _ in range(6))
    hub = (0, .60, -.04)
    base.lathe((0, .30, -.04), (0, .724, -.04), ((0, .07), (.55, .09), (.8, .15), (1, .15)), sides=8)                 # column and bearing
    for ang in (0, 125, 235):                                                                                         # one leg back, two forward
        s_, c_ = np.sin(np.radians(ang)), np.cos(np.radians(ang)); foot = (-.50 * s_, .03, -.04 - .52 * c_)
        base.tube((hub[0], .52, hub[2]), (foot[0] * .96, .09, foot[2] * .96), .055, .04, sides=6)
        base.box((foot[0], .035, foot[2]), (.20, .07, .20), taper=(.7, .7))
        base.tube((0, .32, -.04), (foot[0] * .55, .30, -.04 + (foot[2] + .04) * .55), .022, sides=4)                  # brace
    body.tube((0, 0, 0), (0, .10, 0), .19, .17, sides=8)                                                              # turntable
    for sx in (-1, 1): body.box((sx * .165, .40, -.20), (.05, .78, .22), taper=(1, .55), top_shift=(0, -.05))         # yoke arms to the pitch pivot
    body.box((0, .20, -.20), (.30, .26, .26))                                                                         # ammunition hopper
    bglow.box((0, .20, -.335), (.16, .10, .012)); _aquila(bglow, (0, .19, -.066), .22, .12, .012)
    bar.box((0, .10, .06), (.20, .34, .46))                                                                           # cradle / receiver
    bar.plate([(-.24, -.10, .30), (.24, -.10, .30), (.24, .32, .24), (-.24, .32, .24)], .03)                          # gun shield
    for sx in (-1, 1):
        bar.box((sx * .15, .108, .30), (.11, .17, .56))                                                               # heavy bolter body
        bar.tube((sx * .15, .108, .58), (sx * .15, .108, .745), .042, sides=6)                                        # barrel up to the lit section
        bar.box((sx * .15, -.04, .12), (.10, .14, .16))                                                               # magazine
        barg.box((sx * .15, .20, .30), (.035, .012, .30))                                                             # feed lights
        gun.tube((sx * .15, 0, 0), (sx * .15, 0, .20), .05, sides=6); gun.tube((sx * .15, 0, .20), (sx * .15, 0, .27), .066, sides=6)   # lit muzzles
    barg.tube((0, .30, .10), (0, .30, .26), .035, sides=6)                                                            # optic
    return dict(base=dict(armour=_T(base)), body=dict(armour=_T(body), glow=_T(bglow)), barrel=dict(armour=_T(bar), glow=_T(barg)), gun=dict(glow=_T(gun)))


def bastion():
    """Marines / Minigun Turret: a heavier emplacement, a four-barrelled bolt cannon in a tall yoke on an armoured
    plinth with an ammunition drum. Parts in the frames of the stock minigun: base, swivel (origin .603 up), gun
    (pitch pivot; muzzle (0, .06, .543)), drum (origin .379 behind the gun pivot)."""
    M = _M(); _ring = M._ring
    base, baseg, sw, gun, gung, drum, drumg = (_S() for _ in range(7))
    base.hull([_ring(0, .62, .62, 8, 0, -.10), _ring(.30, .52, .52, 8, 0, -.10), _ring(.60, .30, .30, 8, 0, -.05)])   # plinth
    for ang in (45, 135, 225, 315):
        s_, c_ = np.sin(np.radians(ang)), np.cos(np.radians(ang)); base.box((.50 * s_, .05, -.10 + .50 * c_), (.26, .10, .26), taper=(.7, .7))
    baseg.box((0, .36, .40), (.30, .04, .012)); baseg.box((0, .36, -.60), (.30, .04, .012))
    sw.tube((0, -.03, 0), (0, .10, 0), .30, .26, sides=8)
    for sx in (-1, 1): sw.box((sx * .30, .62, .03), (.09, 1.22, .26), taper=(1, .6))                                  # yoke arms
    sw.box((0, .22, .0), (.52, .14, .20))
    gun.box((0, 0, .02), (.44, .34, .52))                                                                             # receiver block
    gun.plate([(-.31, -.20, .30), (.31, -.20, .30), (.31, .17, .24), (-.31, .17, .24)], .03)                          # shield
    for sx in (-1, 1):
        for sy in (-1, 1):
            gun.tube((sx * .10, .0 + sy * .09, .28), (sx * .10, sy * .09, .535), .045, sides=6)
            gung.tube((sx * .10, sy * .09, .52), (sx * .10, sy * .09, .541), .06, sides=6)                            # lit muzzle rings
    gung.box((0, .175, .0), (.10, .012, .30))
    drum.tube((0, 0, -.16), (0, 0, .17), .26, sides=10); drum.tube((0, 0, -.165), (0, 0, -.12), .275, sides=10)
    drumg.tube((0, 0, -.172), (0, 0, -.166), .12, sides=6)
    return dict(base=dict(armour=_T(base), glow=_T(baseg)), swivel=dict(armour=_T(sw)), gun=dict(armour=_T(gun), glow=_T(gung)), drum=dict(armour=_T(drum), glow=_T(drumg)))


def pylon():
    """Programs / Normal Turret: a neon sentry pylon. A hexagonal pad, a slim black column with lit lines that forks
    at the top, a wedge-shaped emitter head in a lit ring, and a lit emitter spike (the fire indicator)."""
    M = _M(); _ring, _arc = M._ring, M._arc_band
    base, body, bglow, bar, barg, gun = (_S() for _ in range(6))
    base.hull([_ring(0, .42, .42, 6, 0, -.04), _ring(.07, .40, .40, 6, 0, -.04)]); base.hull([_ring(.07, .27, .27, 6, 0, -.04), _ring(.15, .23, .23, 6, 0, -.04)])
    base.lathe((0, .15, -.04), (0, .724, -.04), ((0, .11), (.25, .075), (1, .085)), sides=6)
    for ang in (60, 180, 300):
        s_, c_ = np.sin(np.radians(ang)), np.cos(np.radians(ang))
        base.plate([(0.10 * s_, .15, -.04 + .10 * c_), (.40 * s_, .07, -.04 + .40 * c_), (.10 * s_, .50, -.04 + .10 * c_)], .03)
    body.lathe((0, 0, 0), (0, .50, -.10), ((0, .12), (.2, .095), (1, .08)), sides=6)
    for sx in (-1, 1):
        body.box((sx * .17, .58, -.22), (.045, .42, .16), taper=(1, .5)); body.box((sx * .09, .42, -.16), (.16, .06, .12))
        bglow.box((sx * .196, .58, -.22), (.012, .34, .03))
    _arc(bglow, (0, 0, 0), .122, .122, 0, 360, 6, .06, .085, .008)
    bglow.tube((0, .12, .095), (0, .44, .0), .011, sides=4)
    bar.hull([[(-.10, -.02, -.20), (.10, -.02, -.20), (.10, .24, -.20), (-.10, .24, -.20)], [(-.12, -.06, .20), (.12, -.06, .20), (.12, .28, .20), (-.12, .28, .20)],
              [(-.035, .07, .74), (.035, .07, .74), (.035, .146, .74), (-.035, .146, .74)]])
    ring_pts = [(.21 * np.cos(t), .108 + .21 * np.sin(t), .34) for t in np.arange(6) * np.pi / 3]
    for p, q in zip(ring_pts, ring_pts[1:] + ring_pts[:1]): barg.tube(p, q, .016, sides=4)                            # hexagonal halo round the head
    for sx in (-1, 1): barg.tube((sx * .123, .108, -.10), (sx * .06, .108, .62), .012, sides=4)
    for t in (np.pi / 2, np.pi * 7 / 6, np.pi * 11 / 6): bar.tube((.12 * np.cos(t), .108 + .12 * np.sin(t), .30), (.20 * np.cos(t), .108 + .20 * np.sin(t), .34), .014, sides=4)
    gun.hull([[(0, .05, 0), (-.044, -.026, 0), (.044, -.026, 0)], [(0, .012, .27), (-.01, -.006, .27), (.01, -.006, .27)]])
    return dict(base=dict(armour=_T(base)), body=dict(armour=_T(body), glow=_T(bglow)), barrel=dict(armour=_T(bar), glow=_T(barg)), gun=dict(glow=_T(gun)))


def spire():
    """Programs / Minigun Turret: the heavy pylon. A wide pad with buttress fins and a lit hexagon, two tall blades
    as yoke, a three-pronged emitter with a lit lens, and a lit halo ring where the stock gun has its drum."""
    M = _M(); _ring, _arc = M._ring, M._arc_band
    base, baseg, sw, gun, gung, drum, drumg = (_S() for _ in range(7))
    base.hull([_ring(0, .60, .60, 6, 0, -.10), _ring(.08, .57, .57, 6, 0, -.10)]); base.hull([_ring(.08, .36, .36, 6, 0, -.08), _ring(.60, .22, .22, 6, 0, -.03)])
    for ang in (0, 120, 240):
        s_, c_ = np.sin(np.radians(ang)), np.cos(np.radians(ang))
        base.plate([(.20 * s_, .08, -.10 + .20 * c_), (.58 * s_, .08, -.10 + .58 * c_), (.20 * s_, .56, -.10 + .20 * c_)], .05)
    _arc(baseg, (0, 0, -.10), .44, .44, 0, 360, 6, .08, .10, .03)
    sw.tube((0, -.03, 0), (0, .08, 0), .28, .22, sides=6)
    for sx in (-1, 1):
        sw.hull([[(sx * .25, .05, -.08), (sx * .34, .05, -.08), (sx * .34, .05, .16), (sx * .25, .05, .16)], [(sx * .28, .95, -.06), (sx * .34, .95, -.06), (sx * .34, .95, .10), (sx * .28, .95, .10)],
                 [(sx * .31, 1.23, .0), (sx * .335, 1.23, .0), (sx * .335, 1.23, .04), (sx * .31, 1.23, .04)]])
    gun.tube((0, 0, -.26), (0, 0, .18), .21, .17, sides=6)
    for t in (np.pi / 2, np.pi * 7 / 6, np.pi * 11 / 6):
        x, y = .15 * np.cos(t), .15 * np.sin(t)
        gun.tube((x, y, .10), (x * .75, y * .75, .535), .05, .018, sides=4)
        gung.tube((x * 1.33, y * 1.33, -.20), (x * 1.33, y * 1.33, .14), .014, sides=4)
    gung.tube((0, 0, .18), (0, 0, .20), .12, sides=6)                                                                 # lens
    drum.tube((0, 0, -.06), (0, 0, .06), .11, sides=6)
    pts = [(.255 * np.cos(t), .255 * np.sin(t), 0) for t in np.arange(6) * np.pi / 3]
    for p, q in zip(pts, pts[1:] + pts[:1]): drumg.tube(p, q, .026, sides=4)                                           # halo
    for p in pts[::2]: drum.tube((0, 0, 0), p, .018, sides=4)
    return dict(base=dict(armour=_T(base), glow=_T(baseg)), swivel=dict(armour=_T(sw)), gun=dict(armour=_T(gun), glow=_T(gung)), drum=dict(armour=_T(drum), glow=_T(drumg)))


def cog_orb():
    """Marines / Trap: the target that floats beside a trap enemy (frame of the stock Targetoid_Glitch, radius about
    .5, drawn at scale .38): a toothed cog wheel with a lit eye, facing the player along +z and -z."""
    cog, eye = _S(), _S()
    cog.tube((0, 0, -.10), (0, 0, .10), .36, sides=12)
    for i in range(8):
        t = i * np.pi / 4; cog.box((.42, 0, 0), (.15, .15, .16), rot=_M()._kit()[1].euler(z=np.degrees(t)))
    for sz in (-1, 1): eye.tube((0, 0, sz * .10), (0, 0, sz * .135), .17, .12, sides=8)
    eye.tube((0, .36, -.03), (0, .58, -.03), .03, sides=4)
    return dict(orb=dict(armour=_T(cog), glow=_T(eye)))


def cube_orb():
    """Programs / Trap: the floating target as a "bit": a black cube standing on a corner inside a lit octahedral frame."""
    cube, frame = _S(), _S(); kit = _M()._kit()[1]
    cube.box((0, 0, 0), (.42, .42, .42), rot=kit.euler(x=35.26, z=45))
    P = [(.52, 0, 0), (-.52, 0, 0), (0, .55, 0), (0, -.55, 0), (0, 0, .45), (0, 0, -.45)]
    for i in range(6):
        for j in range(i + 1, 6):
            if i // 2 != j // 2: frame.tube(P[i], P[j], .022, sides=4)
    return dict(orb=dict(armour=_T(cube), glow=_T(frame)))


def hardlight_shield():
    """Programs / Shield: a hard-light shield in the frame of the stock riot_shield_2089 (bbox x +-.30, y +-.61,
    z +-.056; the prefab scales it 1.1 in x and y; the stock ShieldHitbox is left alone). -> [armour tris, glow tris]
    in the stock submesh order: a thin lit hexagonal pane (seen from both sides) held by a black emitter bar with
    grip, and black corner emitters."""
    frame, pane = _S(), _S()
    out = [(-.265, .30), (0, .545), (.265, .30), (.265, -.30), (0, -.545), (-.265, -.30)]
    pane.profile(out, -.012, .012, axis='z')
    frame.box((0, 0, 0), (.56, .07, .07)); frame.tube((0, -.10, -.03), (0, .10, -.03), .02, sides=6)                  # emitter bar and grip
    for x, y in out: frame.box((x * .98, y * .98, 0), (.07, .07, .05))                                                # corner emitters
    for a_, b_ in zip(out, out[1:] + out[:1]):                                                                        # brighter rim: a second, thicker lit border
        pane.tube((a_[0], a_[1], 0), (b_[0], b_[1], 0), .018, sides=4)
    return [_T(frame), _T(pane)]


def arc_pistol():
    """Programs: the sidearm, in the frame of the stock enemy guns (muzzle toward +z at about (0, .07, .22), grip top
    at the origin; the stock Muzzle transforms are kept). A flat angular blade of a pistol with an emitter ring at the
    muzzle. One submesh: the game draws the whole gun in its gun glow material and reddens it as the fire telegraph."""
    g = _S()
    g.profile([(-.03, .02), (.0, .088), (.19, .088), (.225, .066), (.19, .04), (.035, .034), (.022, -.05), (-.018, -.05)], -.016, .016, axis='x')
    g.tube((0, .064, .196), (0, .064, .214), .04, sides=6)
    g.box((0, .098, .08), (.012, .02, .12))
    return _T(g)


TURRETS = dict(tarantula=tarantula, bastion=bastion, pylon=pylon, spire=spire, cog_orb=cog_orb, cube_orb=cube_orb)
