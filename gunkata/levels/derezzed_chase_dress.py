"""Fit Grid scenery to the finished chase's placements and cues."""
from collections import defaultdict
from copy import deepcopy
from dataclasses import replace
from math import floor

from ..modelkit import Node, script_seconds
from . import derezzed_chase_dress_pieces as pieces
from .derezzed_chase_chart import SPEED, time
from .derezzed_chase_dress_places import architecture
from .derezzed_chase_slice import SKIP_PIECES, TAKE20


def _fit(stand_in, details, position, cue, cue_times, *, reveal=None, aliases=()):
    """Embed the detailed parts in the stand-in's root, keeping its placement."""
    root = stand_in['object']['children'][0]
    holder = Node(root['name'] + 'Dressing')
    if reveal:
        name, hold = reveal
        holder.scale = pieces.TINY
        holder.tween(name, [('S', pieces.TINY, pieces.ONE, .01),
                            ('S', pieces.ONE, pieces.ONE, max(.01, hold)),
                            ('S', pieces.ONE, pieces.TINY, .01)])
    content = holder.to_json()
    alias = dict(aliases)
    live = {reveal[0]} if reveal else set()
    events = {}
    end = 0
    for model, member, cues in details:
        placement = member['point'].split(',')
        local = [float(axis) - origin for axis, origin in zip(placement[:3], position)]
        transform = ','.join([*(f'{axis:.6g}' for axis in local), *placement[3:], member['scale']])
        detail = deepcopy(model['object'])
        detail['components'][0]['values'] = transform
        fired_at = dict((signal, at) for at, signal in cues)
        if not reveal and cues:
            for at, signal in cues:
                if abs(at - cue[0]) < .0001:
                    alias.setdefault(signal, cue[1])
        for node in pieces._nodes(detail):
            receiver = next((part for part in node['components'] if part['type'] == 'LevelEventReceiver'), None)
            if receiver is None:
                continue
            original = receiver['EventId']
            signal = alias.get(original, original)
            at = cue_times.get(signal, fired_at[original])
            if signal in cue_times and signal in live:
                # The exporter emits one sample per receiver. Keep one receiver on
                # each original label so that the next authored sample does not move.
                signal += 'Dressing'
            live.add(signal)
            events[signal] = at
            receiver['EventId'] = signal
            tween = next(part for part in node['components'] if part['type'] == 'ScriptedTween')
            tween['Name'] = signal + node['name']
            end = max(end, at + script_seconds(tween['Script']))
        content['children'].append(detail)
    root['children'] = [content]
    return events, end


def place_art(art, palettes, places, zbar):
    """Build each place's static kit with its own materials."""
    kits, cells = {}, defaultdict(list)
    for place in places:
        key = place['key']
        kit = kits[key] = architecture(palettes[key], place, zbar)
        for name in sorted({member['name'] for member in kit.static}):
            model = {**kit.models[name], 'key': name + '_' + key}
            if TAKE20:
                # Take 20: the object carries its key's name. The same object name under several keys (57 props) was one
                # of the two things the loading build fixed (local-scenes/chase/load_freeze/ROUND2.md).
                model['object'] = {**model['object'], 'name': model['key']}
            art['propsDictionary'].append(model)
        for member in kit.static:
            cell = floor(float(member['point'].split(',')[2]) / 16)
            cells[cell].append({**member, 'name': member['name'] + '_' + key})
    art['staticCullingRanges'].extend(
        {'range': f'{max(-1, cell - 3)},{cell + 1}', 'members': members}
        for cell, members in sorted(cells.items()))
    return kits


def dress(stage, palette, chart, duration, places, kits):
    art = dict(stage.art)
    models = {model['key']: model for model in stage.art['propsDictionary']}
    dynamic = deepcopy(art['dynamicCullingRanges'])
    placements = {member['name']: (member, group) for group in dynamic for member in group['members']}
    cues = {name: at for at, name in chart.events}
    added = set(stage.events)
    authored_times = set(cues.values())

    def position(name):
        member, _ = placements[name]
        return tuple(map(float, member['point'].split(',')[:3]))

    def fit(name, builder, *, reveal=None, aliases=()):
        if name not in placements and any(name.startswith(s) for s in SKIP_PIECES):
            return                      # left out of this take (derezzed_chase_slice.SKIP_PIECES)
        origin, at = position(name), cues[name]
        details = builder(origin, at)
        _, group = placements[name]
        model = deepcopy(models[name])
        events, end = _fit(model, details, origin, (at, name), cues, reveal=reveal, aliases=aliases)
        models[name] = model
        for signal, seconds in events.items():
            if signal not in cues and 0 <= seconds < duration:
                # Leave a millisecond after an original cue for its exported samples.
                delay = .001 if any(abs(seconds - t) < .0005 for t in authored_times) else 0
                added.add((round(seconds + delay, 5), signal))
        first, last = map(int, group['range'].split(','))
        wake = min(events.values(), default=at)
        group['range'] = f'{max(-1, min(first, floor(wake * SPEED / 16) - 1))},{max(last, floor(end * SPEED / 16) + 1)}'

    def use(label, builder, *args, **kwargs):
        if label not in cues and any(label.startswith(s) for s in SKIP_PIECES):
            return
        key = next(p['key'] for p in reversed(places) if time(p['first_bar']) <= cues[label] + .001)
        fit(label, lambda point, at: [builder(point, at, kits[key].p, *args, **kwargs)])

    def still(name, model, hold=.65, *, scale=(1, 1, 1)):
        fit(name, lambda point, at: [pieces._piece(kits['launch'].models[model], point, scale=scale)],
            reveal=(name, hold))

    still('OpeningGates', 'ChaseLightFrame')
    fit('ForkedArch', lambda point, at: [pieces.start_arch(point, at, palette)],
        reveal=('ForkedArch', .65))
    use('RoadEscort', pieces.darts, name='ChaseRoadEscort')
    still('OpenLaunch', 'ChaseLightFrame', .85, scale=(1.25, .84, .73))
    fit('LaunchStalls', lambda point, at: [pieces.launch_stalls(point, at, palette)],
        reveal=('LaunchStalls', .65))
    use('CrossingDrones', pieces.drones)
    fit('TransparentRibs', lambda point, at: pieces.rail_pair(point, palette, rib=True),
        reveal=('TransparentRibs', .65))
    use('RibbonCutter', pieces.ribbon)
    fit('LaunchLocks', lambda point, at: [pieces.district_switch(point, at, palette)],
        reveal=('LaunchLocksReady', .96),
        aliases=(('GunkataChaseLaunchLocks', 'LaunchLocks'),))
    use('SentinelHeads', pieces.sentinel)
    rims = sorted(n for n in cues if n.startswith('RimRez')) if TAKE20 else ('RimRezLeft', 'RimRezRight')
    for name in rims:
        use(name, pieces.rez_beam, name='Chase' + name)
    fit('SuspendedRails', lambda point, at: pieces.rail_pair(point, palette),
        reveal=('SuspendedRails', .65))
    use('FreightBarge', pieces.barge, side=1)
    fit('DerezWall', lambda point, at: [pieces.derez_wall(point, at, palette)],
        reveal=('DerezWallReady', 1.07),
        aliases=tuple(zip(('GunkataChaseDerezWall', 'GunkataChaseDerezWall1', 'GunkataChaseDerezWall2',
                           'GunkataChaseDerezWall3', 'GunkataChaseDerezWall4'),
                          ('DerezWall', 'DerezWallPanel2', 'DerezWallPanel5',
                           'DerezWallPanel4', 'DerezWallPanel1'))))
    for name in placements:
        if name.startswith('RiderServiceGate'):
            fit(name, lambda point, at: [pieces.service_gate(
                point, at, palette, name='Chase' + name,
                lift=2.45 if name in ('RiderServiceGate07', 'RiderServiceGate10') else 0)],
                reveal=(name + 'Ready', .73 if name in ('RiderServiceGate02', 'RiderServiceGate03') else .91),
                aliases=(('GunkataChase' + name, name),))
    for name in ('CycleOvertakes', 'CycleOvertakesReturn'):
        fit(name, lambda point, at: pieces.cycles(point, at, palette, name='Chase' + name))
    use('ArenaSearchlights', pieces.searchlight)
    fit('CausewayTraffic', lambda point, at: pieces.causeway(point, at, palette))
    use('FlightsOfDarts', pieces.darts)
    fit('PistonGate', lambda point, at: [pieces.piston_gate(point, at, kits['club'].p)],
        reveal=('PistonGateReady', 4.5),
        aliases=(('GunkataChasePistonGate', 'PistonGate'),))
    use('Gunships', pieces.gunship)
    fit('Interdictors', lambda point, at: [
        pieces.interdictor(point, at, palette, -1, 'ChasePortInterdictor'),
        pieces.interdictor((point[0] + 11.5, *point[1:]), at, palette, 1, 'ChaseStarboardInterdictor'),
    ])
    for name in (name for name in placements if name.startswith('InterdictorDeck')):
        fit(name, lambda point, at: [pieces.deck_edge(point, palette)],
            reveal=(name, .65))
    use('BlackoutFlyover', pieces.gunship, name='ChaseBlackoutFlyover')
    use('LightPods', pieces.pod)
    for name in ('RezBeams', 'RezBeamsPair'):
        use(name, pieces.rez_beam, name='Chase' + name)
    use('SentinelReturn', pieces.sentinel, name='ChaseReturnSentinel')
    use('RelayDisconnect', pieces.district_switch, outage=True)
    use('LiftDeck', pieces.lift_deck)
    fit('ChannelRims', lambda point, at: [
        pieces._piece(kits['trench'].models['ChaseChannelRim'], (point[0] + side * 7.1, *point[1:]))
        for side in (-1, 1)
    ], reveal=('ChannelRims', .95))
    use('GunshipReturn', pieces.gunship, name='ChaseTrenchGunship', side=-1)
    use('DroneReturn', pieces.drones, name='ChaseTrenchDrones', side=-1)
    use('FreightBargeReturn', pieces.barge, name='ChaseTrenchFreight')
    fit('RelayCarrier', lambda point, at: [pieces.carrier(point, at, palette, cues['RelayCarrierBreak'])],
        reveal=('RelayCarrier', cues['RelayCarrierBreak'] - cues['RelayCarrier'] + 1.45),
        aliases=((pieces.grid.CARRIER_ENTRY, 'RelayCarrierEnter'), (pieces.grid.CARRIER_BREAK, 'RelayCarrierBreak')))
    use('CarrierFragments', pieces.carrier_fragments)
    use('BridgeEscort', pieces.gunship, name='ChaseBridgeEscort')
    for name in ('CarrierBolts', 'CarrierBoltsReturn'):
        use(name, pieces.bolt, position('RelayCarrier'), 'Chase' + name)
    use('FinaleFins', pieces.fins, 1)
    fit('WalkerLanding', lambda point, at: pieces.walker(point, at, palette, cues['WalkerShatter']),
        reveal=('WalkerLanding', cues['WalkerShatter'] - cues['WalkerLanding'] + 1.0),
        aliases=(('GunkataChaseBridgeWalker', 'WalkerLandingDescend'),
                 ('GunkataChaseBridgeWalkerBreak', 'WalkerShatter')))
    use('WalkerReforms', pieces.walker_reform)
    use('FallingPanel', pieces.falling_panel)
    use('CarrierCoreBlast', pieces.core_blast)
    fit('PortalDais', lambda point, at: [pieces.portal_dais(point, palette)],
        reveal=('PortalDais', 2.38))
    use('PortalStreams', pieces.portal_streams)
    use('PortalFlare', pieces.portal_flare)
    use('WhiteClosing', pieces.white_lining, cues['GunkataGridArcadeHall'])

    art.update(
        propsDictionary=list(models.values()),
        dynamicCullingRanges=dynamic,
    )
    return replace(stage, art=art, events=tuple(sorted(added)))
