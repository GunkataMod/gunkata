"""Map each decoded chart to the .wem that holds its music.

Reads the chart JSONs (meta.audioPath) and the game's SoundbanksInfo.xml
(assets/Audio/GeneratedSoundBanks/Android/SoundbanksInfo.xml in the OBB) and writes
{scene: wem id}. The music is streamed: one loose <id>.wem per song beside the banks.

    python3 song_map.py CHARTS_DIR SoundbanksInfo.xml scene_wem.json
"""
import glob, json, re, sys

charts, xml, out = sys.argv[1:4]
text = open(xml, encoding='utf-8', errors='replace').read()
ids = {}
for wem_id, name in re.findall(r'<File Id="(\d+)"[^>]*>\s*<ShortName>([^<]*)</ShortName>', text):
    ids[name.replace('\\', '/').split('/')[-1].lower()] = wem_id
found = {}
for path in sorted(glob.glob(f'{charts}/*_Hard.json')):
    meta = json.load(open(path))['meta']
    base = (meta.get('audioPath') or '').split('/')[-1].lower()
    if base in ids:
        found[meta['scene']] = ids[base]
json.dump(found, open(out, 'w'), indent=1)
print(len(found), 'scenes mapped,', len(set(found.values())), 'distinct recordings')
