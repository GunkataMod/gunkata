"""Every visible change on its own event: the tween scripts of a World turned into chains of short ones.

The headset recording of round 3 (docs/worlds.md, "Set pieces must survive a restart") showed that a step that comes
straight on an event lands on its moment in every run, and that a step after a wait inside a script does not: it came
up to two seconds early even on a fresh load, and after a restart a gate that should have opened after its wait was
still shut. So no script here waits before a visible step.

`cue_chains(world)` rewrites, in place, every node of the World's animated props whose script waits: the script is cut
at each wait into segments, and each segment is carried by a node of its own, nested one inside the next (the first is
the original node, the geometry and children move to the innermost), fired by an event of its own at the song time the
segment was meant to start. A node therefore has one ScriptedTween and one receiver, moves only itself, and starts
moving the moment its event lands. The values are absolute targets on each node's own transform: a segment's node
holds the change from where the previous segments left the part (M_k = M_end^-1 M(t)), so the product of the chain is
the original motion, step by step, and a node whose event never comes stays at rest (identity): the part is left where
the earlier segments put it.

A long continuous motion with no waits (a ride that keeps pace with the player, a ship flying past, a flame that leaps
for twelve seconds) is long by nature and is left alone, unless its node is marked with `legs(node, seconds)`: then
it is cut into legs no longer than that, each its own node and event, so a restart can leave at most a short tail of
one leg running (tools/check_world.py, `restart`, simulates a second of loading: legs under a second leave none).

Only props staged once with an event the World fires once are rewritten (World.stage); a node with more than one
script is left as it is and listed in `world.cue_skipped`.
"""
from math import asin, atan2, degrees

from ..modelkit import Node, _fmt, euler

# The reason a level gives (checks_allow) for a `replay` finding on a part left where its last event put it.
REPLAY_END = ('ends the run where its last event leaves it, on purpose: a delayed put-back is a wait inside a script, '
              'which a restart breaks (docs/worlds.md, "Set pieces must survive a restart", whose rules come first), and '
              'the round 3 recording did not support the reading that props keep their end state into the next run. '
              'The state it is left in is safe: ')
HIDDEN = 0.05           # a scale component under this is a hidden part
FLASH = 1.0             # s: a part shown and hidden again within this is one script (a flash), short waits inside
SPLIT = 0.15            # s: a wait this long or longer inside a script cuts it; a shorter one stays inside its segment
LEG_MARK = '_cue_legs'  # Node attribute set by legs()


def moments(node, *offsets):
    """Mark `node` so that its script is also cut at each of `offsets` (seconds after its signal; at the first step
    that starts there or later): a moment the player watches inside one continuous motion (a helicopter's lurch into
    a tower after twenty seconds of keeping station) then comes on its own event."""
    node._cue_moments = tuple(sorted(offsets))
    return node


def legs(node, seconds=0.9):
    """Mark `node` so that its script (a long ride) is cut into legs of at most `seconds`, each its own event."""
    setattr(node, LEG_MARK, seconds)
    return node


# ---------------------------------------------------------------- transforms
def _matrix(rot):
    return rot if rot is not None else ((1, 0, 0), (0, 1, 0), (0, 0, 1))


def _t(m):
    return tuple(tuple(m[j][i] for j in range(3)) for i in range(3))


def _mul(a, b):
    return tuple(tuple(sum(a[i][k] * b[k][j] for k in range(3)) for j in range(3)) for i in range(3))


def _apply(m, v):
    return tuple(m[i][0] * v[0] + m[i][1] * v[1] + m[i][2] * v[2] for i in range(3))


def _angles(m):
    """Unity Euler degrees (x, y, z) of a rotation matrix (modelkit.euler's order: Z, then X, then Y)."""
    sx = max(-1.0, min(1.0, -m[1][2]))
    x = asin(sx)
    if abs(sx) < 0.99999:
        y = atan2(m[0][2], m[2][2])
        z = atan2(m[1][0], m[1][1])
    else:                                       # looking straight up or down: fold z into y
        y = atan2(-m[2][0], m[0][0])
        z = 0.0
    return tuple(degrees(a) for a in (x, y, z))


def _close(a, b, tol=1e-4):
    return max(abs(p - q) for ra, rb in zip(a, b) for p, q in zip(ra, rb)) < tol


def _relative_angles(rest, angles):
    """Euler degrees of rest^-1 * euler(angles), as near as possible to the plain difference (angles - Euler(rest)),
    which is exact (and blends the same way) when both turn about one axis."""
    rest_angles = _angles(rest)
    plain = tuple(a - r for a, r in zip(angles, rest_angles))
    want = _mul(_t(rest), euler(*angles))
    if _close(euler(*plain), want):
        return plain
    found = _angles(want)
    # pick the turn of each angle nearest the plain difference, so a blend does not go the long way round
    return tuple(f + 360 * round((p - f) / 360) for f, p in zip(found, plain))


def _vec(value):
    return tuple(value) if isinstance(value, (tuple, list)) else (value,) * 3


# ---------------------------------------------------------------- scripts
def _parse(script):
    """The serialized script of Node.tween -> [('W', s)] / [(kind, start, end, s)]."""
    fields, out, index = script.rstrip(';').split(';'), [], 0
    while index < len(fields):
        head = fields[index]
        if head[:1] == 'W':
            out.append(('W', float(head[1:])))
            index += 1
        else:
            start = tuple(float(v) for v in fields[index + 1].split(','))
            end = tuple(float(v) for v in fields[index + 2].split(','))
            out.append((head[0], start, end, float(fields[index + 3])))
            index += 4
    return out


def _timeline(steps):
    """[(start seconds, step)] of every T, R and S step of a script."""
    out, clock = [], 0.0
    for step in steps:
        if step[0] == 'W':
            clock += step[1]
        else:
            out.append((clock, step))
            clock += max(step[3], .01)
    return out


def _segments(timed, leg=None, cuts=()):
    """[(offset seconds, [steps])] of one stream of timed steps: cut at every gap of SPLIT or more (a gap before the
    first only delays it); a shorter gap stays inside as a wait. With `leg`, each segment is cut into legs too."""
    out, current, start, clock = [], [], 0.0, None
    cuts = list(cuts)
    for begins, step in timed:
        cut = False
        while cuts and begins >= cuts[0] - 1e-3:
            cuts.pop(0)
            cut = True
        if clock is None or begins - clock >= SPLIT or (cut and current):
            if current:
                out.append((start, current))
            current, start = [], begins
        elif begins - clock > 1e-6:
            current.append(('W', begins - clock))
        current.append(step)
        clock = begins + max(step[3], .01)
    if current:
        out.append((start, current))
    if leg:
        out = [piece for segment in out for piece in _cut(segment, leg)]
    return out


def _lerp(a, b, f):
    return tuple(p + (q - p) * f for p, q in zip(a, b))


def _cut(segment, leg):
    """Cut one segment into pieces of at most `leg` seconds, splitting a long step part-way by interpolation."""
    start, steps = segment
    pieces, current, used, clock = [], [], 0.0, start
    for step in steps:
        if step[0] == 'W':
            if used + step[1] > leg and current:
                pieces.append((clock - used, current))
                current, used = [], 0.0
            current.append(step)
            used += step[1]
            clock += step[1]
            continue
        kind, a, b, seconds = step
        seconds = max(seconds, .01)
        done = 0.0
        while seconds - done > 1e-9:
            room = leg - used
            if room <= 1e-6:
                pieces.append((clock - used, current))
                current, used = [], 0.0
                room = leg
            take = min(room, seconds - done)
            if kind == 'R':
                p, q = _slerp_angles(a, b, done / seconds), _slerp_angles(a, b, (done + take) / seconds)
            else:
                p, q = _lerp(a, b, done / seconds), _lerp(a, b, (done + take) / seconds)
            current.append((kind, p, q, take))
            used += take
            done += take
            clock += take
    if current:
        pieces.append((clock - used, current))
    return pieces


def _slerp_angles(a, b, f):
    """Euler angles part-way from a to b: plain blend (as the preview does; the same as a slerp about one axis)."""
    return _lerp(a, b, f)


# ---------------------------------------------------------------- the rewrite
class _State:
    """Where a node's position, rotation and scale have been left by the segments so far."""

    def __init__(self, node):
        self.at = tuple(node.at)
        self.rot = _matrix(node.rot)
        self.scale = _vec(node.scale)

    def step(self, kind, value):
        if kind == 'T':
            self.at = tuple(value)
        elif kind == 'R':
            self.rot = euler(*value)
        else:
            self.scale = tuple(value)


def _relative(state, kind, value):
    """One step value of the original node on a later segment's node, given where the earlier segments left it:
    position R_e^-1 (p - p_e) and rotation R_e^-1 R on the outer (rigid) chain, scale s / s_e on the inner chain.
    The two chains are kept apart so that both compose exactly (a rigid chain, then a diagonal one)."""
    if kind == 'T':
        return _apply(_t(state.rot), tuple(v - e for v, e in zip(value, state.at)))
    if kind == 'R':
        return _relative_angles(state.rot, value)
    return tuple(v / s for v, s in zip(value, state.scale))


def _script(node, steps):
    parts = []
    for step in steps:
        if step[0] == 'W':
            parts.append(f'W{step[1]:.4g};')
        else:
            kind, start, end, seconds = step
            parts.append(f'{kind}{node.name};{_fmt(start)};{_fmt(end)};{max(seconds, .01):.4g};')
    return ''.join(parts)


def _tweens(node):
    return [c for c in node.components if c.get('type') == 'ScriptedTween']


def cue_chains(world):
    """Rewrite every waiting script of `world`'s staged props (see the module's doc). Idempotent. Adds the new events
    to world.events, keeps each prop awake until its last segment has run, and lists what it left alone in
    world.cue_skipped."""
    if getattr(world, '_cued', False):
        return
    world._cued = True
    world.cue_skipped = []
    fires = {}
    for seconds, signal in world.events:
        fires.setdefault(signal, []).append(seconds)
    placed = {}
    for member, _, _ in world.active:
        placed[member['name']] = placed.get(member['name'], 0) + 1
    added, ends, todo = [], {}, []
    for key, root in world.models.items():
        if placed.get(key, 0) != 1:
            continue
        stack = [root]
        while stack:
            node = stack.pop()
            stack.extend(node.children)
            tweens = _tweens(node)
            if not tweens:
                continue
            if len(tweens) > 1:
                world.cue_skipped.append((key, node.name, 'more than one script'))
                continue
            signal = next(c['EventId'] for c in node.components if c.get('type') == 'LevelEventReceiver')
            times = fires.get(signal, [])
            if len(times) != 1:
                if any(s[0] == 'W' for s in _parse(tweens[0]['Script'])) or getattr(node, LEG_MARK, None):
                    world.cue_skipped.append((key, node.name, f'{signal} fires {len(times)} times'))
                continue
            todo.append((key, node, signal, times[0]))
    for key, node, signal, fired in todo:
        end = _rewrite_chain(node, signal, fired, added)
        if getattr(node, 'cue_warning', None):
            world.cue_skipped.append((key, node.name, node.cue_warning))
        if end is not None:
            ends[key] = max(ends.get(key, 0.0), end)
    world.events.extend(added)
    if ends:
        world.active = [(member, wake, max(until, ends[member['name']] + .5) if member['name'] in ends else until)
                        for member, wake, until in world.active]


def _rewrite_chain(node, signal, fired, events):
    """Cut `node`'s script into chains: position and rotation segments on `node` and nodes nested in it, then scale
    segments on nodes nested inside those, then the geometry and children. -> the moment its last step ends, or None
    when the script is already one segment from the signal."""
    steps = _parse(_tweens(node)[0]['Script'])
    leg = getattr(node, LEG_MARK, None)
    timed = _timeline(steps)
    cuts = getattr(node, '_cue_moments', ())
    rigid = _segments([(t, s) for t, s in timed if s[0] in 'TR'], leg, cuts)
    sized = _segments([(t, s) for t, s in timed if s[0] == 'S'], leg, cuts)
    if not (rigid or sized):
        return None
    waits = [step for step in steps if step[0] == 'W']
    if not leg and not cuts and not (steps and steps[0][0] == 'W') and all(step[1] < SPLIT for step in waits):
        return None                                             # no wait before a visible step: already right
    if any(abs(v) < 1e-9 for v in _vec(node.scale)):
        return None
    shapes, children, rest_scale = node.shapes, node.children, node.scale
    node.shapes, node.children = {}, []
    node.components = [c for c in node.components if c.get('type') not in ('ScriptedTween', 'LevelEventReceiver')]
    state = _State(node)
    carrier, last, count = node, 0.0, 0

    def fire(holder, offset, moved):
        nonlocal count
        event = signal if (count == 0 and offset == 0.0) else f'{signal}{node.name}Cue{count}'
        if event != signal:
            events.append((round(fired + offset, 4), event))
        count += 1
        holder.components.extend((
            {'type': 'ScriptedTween', 'Name': f'{event}{holder.name}', 'Script': _script(holder, moved)},
            {'type': 'LevelEventReceiver', 'EventId': event, 'ActionType': 'ScriptedTweenTrigger'},
        ))

    def length(part):
        return sum(s[1] if s[0] == 'W' else max(s[3], .01) for s in part)

    for index, (offset, part) in enumerate(rigid):
        if index:
            carrier = carrier.child(f'{node.name}Cue{count}')
            moved = [s if s[0] == 'W' else (s[0], _relative(state, s[0], s[1]), _relative(state, s[0], s[2]), s[3])
                     for s in part]
        else:
            moved = list(part)
        fire(carrier, offset, moved)
        for s in part:
            if s[0] != 'W':
                state.step(s[0], s[2])
        last = max(last, offset + length(part))
    base = carrier
    tails = []
    if sized:
        # A part that is hidden (flat) and shows again does so on a copy of its own (a sibling with the same
        # geometry, resting hidden): reaching it by a ratio on the chain (1000x) would blow the part up to a hundred
        # metres if a hiding event were ever lost. A part with scripts below it cannot be copied: it keeps the chain.
        copyable = not any(_tweened(child) for child in children)
        node.scale = 1.0
        current = None
        for offset, part in _flashes(sized, state):
            hidden = min(abs(v) for v in state.scale) < HIDDEN
            shows = any(min(abs(v) for v in s[2]) >= HIDDEN for s in part if s[0] == 'S')
            if current is None or (hidden and shows and copyable):
                if current is not None:
                    tails.append(current)
                current = base.child(f'{node.name}Cue{count}', scale=rest_scale if not tails and current is None else state.scale)
                moved = list(part)
            else:
                current = current.child(f'{node.name}Cue{count}')
                moved = [s if s[0] == 'W' else ('S', _relative(state, 'S', s[1]), _relative(state, 'S', s[2]), s[3]) for s in part]
                if max(max(abs(v) for v in s[2]) for s in moved if s[0] == 'S') > 20:
                    node.cue_warning = 'a part hidden and shown again by a ratio over 20 (it has scripts under it)'
            fire(current, offset, moved)
            for s in part:
                if s[0] != 'W':
                    state.step('S', s[2])
            last = max(last, offset + length(part))
        tails.append(current)
    else:
        tails.append(carrier)
    for index, tail in enumerate(tails):
        tail.shapes = shapes
        tail.children.extend(children if index == len(tails) - 1 else [_copy(child) for child in children])
    return fired + last


def _tweened(node):
    return bool(_tweens(node)) or any(_tweened(child) for child in node.children)


def _copy(node):
    """A copy of an untweened subtree (shapes shared; they are written out once per node that holds them)."""
    twin = Node(node.name, node.at, node.rot, node.scale)
    twin.shapes = node.shapes
    twin.children = [_copy(child) for child in node.children]
    return twin


def _flashes(segments, state):
    """Scale segments merged so that a part shown and hidden again within FLASH seconds is one script: a flash of a
    lamp or a muzzle is one node and one event, its hold a short wait inside (as fates_places._switch)."""
    scale = tuple(state.scale)
    out = []
    for offset, part in segments:
        if out and min(abs(v) for v in scale) >= HIDDEN:
            head, steps = out[-1]
            began_hidden = min(abs(v) for v in _start_scale(steps)) < HIDDEN
            end = head + sum(x[1] if x[0] == 'W' else max(x[3], .01) for x in steps)
            total = offset + sum(x[1] if x[0] == 'W' else max(x[3], .01) for x in part) - head
            if began_hidden and total <= FLASH:
                gap = offset - end
                out[-1] = (head, steps + ([('W', gap)] if gap > 1e-6 else []) + list(part))
                scale = tuple(next(x[2] for x in reversed(part) if x[0] != 'W'))
                continue
        out.append((offset, list(part)))
        scale = tuple(next(x[2] for x in reversed(part) if x[0] != 'W'))
    return out


def _start_scale(steps):
    return next(x[1] for x in steps if x[0] != 'W')
