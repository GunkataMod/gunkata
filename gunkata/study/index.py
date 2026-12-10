"""charts/INDEX.json: one entry per scene, from the decoded charts (and, once `study songs` has run, the songs).

    python3 -m gunkata study --only charts
"""
import collections, json, sys
from pathlib import Path

PRIMARY = ['Classic', 'PWReloaded', 'Heartbreaker', '2089', 'Heatseeker', 'Encore', 'Overdrive', 'Collections', 'EOGTest',
           'Contacts-Daily', 'Contacts-Weekly', 'JohnWhip', 'Campaigns']
LABEL = {'Classic': 'Classic (launch scenes)', 'PWReloaded': 'Reloaded (post-launch singles)', 'Heartbreaker': 'Heartbreaker trilogy',
         '2089': '2089 campaign', 'Heatseeker': 'Smoke & Thunder campaign (Heatseeker)', 'Encore': 'Encore',
         'Overdrive': 'Overdrive', 'Collections': 'Collections (Heartbreaker, Halloween, Fantasy packs)',
         'EOGTest': 'not in a player-facing menu list (EOGTest list only)', 'Contacts-Daily': 'Contracts (daily)',
         'Contacts-Weekly': 'Contracts (weekly)', 'JohnWhip': 'Classics (umbrella list)', 'Campaigns': 'Campaigns (umbrella list)'}
PACK = {'HalloweenParty': 'Halloween pack', 'KickingUpDirt': 'Halloween pack', 'MyMind': 'Halloween pack',
        'TheOtherSonOfOdin': 'Fantasy pack', 'DestinyIsCalling': 'Fantasy pack', 'EverBurningFlame': 'Fantasy pack'}
NONPLAY = {'EnemyTestBed': 'test scene', 'HeathTest': 'test scene (Contracts daily list)', 'QuickGame': 'test scene',
           'Tutorial': 'training', 'Tutorial_CowboysArmor': 'training', 'Tutorial_CowboysNoBeat': 'training',
           'Tutorial_CowboysThreat': 'training', 'Tutorial_CowboysTime': 'training'}


def main(study):
    study = Path(study)
    songs = study / 'songs' / 'INDEX.json'
    songs = json.loads(songs.read_text()) if songs.is_file() else {}
    audio = songs.get('audio', {})
    rec = songs.get('scene_recording', {})
    scenes = collections.defaultdict(dict)
    for p in sorted((study / 'charts').glob('*_*.json')):
        if p.name.startswith('_'):
            continue
        d = json.loads(p.read_text()); m = d['meta']
        c = collections.Counter(t['enemyType'] for b in d['beats'] for t in b['targets'])
        ob = collections.Counter(o['type'] for b in d['beats'] for o in b['obstacles'])
        dy = collections.Counter(o['type'] for b in d['beats'] for o in b['dynamicObstacles'])
        kt = {t['eventID']: len(t['events']) for t in (d['koreography'] or {}).get('tracks', [])}
        scenes[m['scene']][m['difficulty']] = dict(
            file=p.name, trackName=m['trackName'], targets=m['targetCount'], rankedTargets=m['rankedTargetCount'], cueMoments=sum(1 for b in d['beats'] if b['targets']),
            enemyTypes=dict(c), obstacles=dict(ob), dynamicObstacles=dict(dy),
            shieldedFlag=sum(t['isShielded'] for b in d['beats'] for t in b['targets']),
            gameplayPropMarkers=len(d['gameplayProps']['markers']), gameplayPropObjects=len(d['gameplayProps']['otherLists'].get('gameplayPropObjects', [])),
            koreographyTrackEvents=kt, enemyCount_LevelData=(m['levelDataGameMap'] or {}).get('enemyCount'))
        s = scenes[m['scene']]
        if m['difficulty'] == 'Hard' or 'meta' not in s:
            s['meta'] = m
        s[m['difficulty']]['bpm'] = sorted({x['bpm'] for x in m['tempoSections']})
        s[m['difficulty']]['tempoSections'] = [[x['name'], x['startTime'], x['bpm']] for x in m['tempoSections']]
    out = []
    for scene, v in sorted(scenes.items()):
        m = v.pop('meta')
        colls = m['collections']
        prim = next((c for c in PRIMARY if c in colls), None)
        secs = [x for x in m['tempoSections']]
        bpms = sorted({x['bpm'] for x in secs})
        out.append(dict(
            scene=scene, title=m['title'], artist=m['artist'], menuName=m['menuName'], description=m['description'],
            playable=scene not in NONPLAY, kind=NONPLAY.get(scene, 'scene'),
            collection=LABEL.get(prim, prim) if prim else None, pack=PACK.get(scene), menuLists=colls,
            bpm=bpms[0] if len(bpms) == 1 else bpms, bpmNote='from the Hard chart; Easy/Normal can differ (see difficulties)', tempoSections=[dict(name=x['name'], start=x['startTime'], bpm=x['bpm'], beatsPerMeasure=x['beatsPerMeasure'],
                                                                         startNewMeasure=x['startNewMeasure']) for x in secs],
            songLength=m['songLength'], enemySet=m['enemySet'], obstacleSet=m['obstacleSet'], materialPropertiesSet=m['materialPropertiesSet'],
            moveMode=m['moveMode'], playerSpeed=m['playerSpeed'], koreography=m['koreography'], audioPath=m['audioPath'],
            songTable=f'songs/{scene}.json' if (study / 'songs' / f'{scene}.json').is_file() else None,
            audioSeconds=audio.get(scene, {}).get('seconds'),
            recordingSharedWith=sorted(k for k, r in rec.items() if r == rec.get(scene) and k != scene),
            difficulties=v))
    (study / 'charts' / 'INDEX.json').write_text(json.dumps(dict(
        note='One entry per TrackData scene in Pistol Whip 1.6.0.2 (Quest). Titles and artists are from the game\'s LevelMetaDB; '
             'collection is the most specific in-game menu list that names the scene (menuLists has all of them); pack is ours, from the '
             'scene descriptions. Counts per difficulty are of the decoded chart; enemyCount_LevelData is the game\'s own stored count.',
        scenes=out), indent=1))
    print(len(out), 'scenes;', sum(e['playable'] for e in out), 'playable')


if __name__ == '__main__':
    main(sys.argv[1])
