"""Write site/index.html, robots.txt and sitemap.xml from template.html and the settings below.

    python3 site/build.py                         # write the page
    python3 site/build.py --check --trailer FILE  # also fail while a release placeholder is left (run before publishing)
    python3 site/build.py --preview DIR --trailer ~/.gunkata/video/trailer-v3-web.mp4
                                                  # a copy of the site in DIR with the trailer beside it, to look at
                                                  # locally (python3 -m http.server 8000 --directory DIR)

Everything that changes between releases is in the settings block: the addresses, the version and its downloads,
and where the trailer comes from. The page itself has no build step at run time and needs no JavaScript except
for the trailer's sound and pause buttons and the level cards' dialog behaviour (without it the cards open as
in-page targets). The level data is in LEVELS below; the length and intensity are measured from each built level
(tools/share_level.py's rules) and must be measured again from the release builds.
"""
import argparse
import html
import re
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True                                      # no __pycache__ in the published folder
sys.path.insert(0, str(HERE.parent / 'docs' / 'media' / 'src'))
import lettering  # noqa: E402  the brand's capitals as SVG paths

# ---------------------------------------------------------------- settings: the one place to change

# Addresses. The project moves to the GunkataMod organisation with this release.
REPO = 'https://github.com/GunkataMod/gunkata'                      # code, releases, issues
LIBRARY_REPO = 'https://github.com/GunkataMod/gunkata-levels'       # the level library
SITE = 'https://gunkatamod.github.io/gunkata/'                      # this page, as published
LIBRARY_SITE = 'https://gunkatamod.github.io/gunkata-levels/'       # the library's page

# The release. PLACEHOLDER until the release exists: `--check` fails while it is 'X.Y.Z'.
VERSION = '0.4.2'
DOWNLOAD_MAC = f'{REPO}/releases/download/v{VERSION}/Gunkata-{VERSION}-macos-aarch64.dmg'
DOWNLOAD_WINDOWS = f'{REPO}/releases/download/v{VERSION}/Gunkata-{VERSION}-windows-x64-setup.exe'

# The trailer at the top. TRAILER = 'file' plays TRAILER_FILE from the site (muted, looping, with a sound button);
# TRAILER = 'youtube' embeds YOUTUBE_ID through YouTube's player API with the same buttons. Decided for 0.4.0:
# 'file'. The trailer file carries the songs, so it is never committed to the main branch (.gitignore names it): it
# goes into the gh-pages tree only, when the site is published. `--check --trailer FILE` names the file that will.
TRAILER = 'file'
TRAILER_FILE = 'assets/gunkata-trailer.mp4'
YOUTUBE_ID = ''                                                      # PLACEHOLDER for the 'youtube' route
TRAILER_POSTER = 'assets/trailer-poster.jpg'

# ---------------------------------------------------------------- the levels

# key, world name, song, artist, recording link, seconds, intensity, one line, enemies, still's alt text, new?,
# and rebuilt='X.Y.Z' for a level rebuilt from the ground up since app 0.4.0 (its version in the library)
LEVELS = [
    dict(key='fates', identity="The sword-duel level: blocks of guards to strike in turn on the drums' rhythm, and dodging through the choir's passages.",
         world='Fall to Darkness', song='Duel Of The Fates', artist='Apashe',
         source='https://www.youtube.com/watch?v=5JwMLB3aJu0', seconds=197.9, intensity='moderate', new=True,
         line='A reactor of laser gates, a city on the sea floor and a works over rivers of lava, '
              'and a black helmet closing over you on the last beat. '
              'To play it in Jedi mode: turn on Brawler, pick the Laser Sword, and turn on Deflector.',
         enemies='Battle robots, heavy robots and rolling shield robots.',
         alt='A steel walkway over rivers of lava under an orange sky, enemies in front firing red shots, '
             'a big score floating over one of them'),
    dict(key='saga', identity='The dodge level: lean runs along trench walls and ducks at speed.',
         world='Rebel Run', song='Main Theme', artist='Waves Grey',
         source='https://www.youtube.com/watch?v=E38UQ-YhKYI', seconds=194.4, intensity='high', new=True,
         line='A desert under two suns, trenches on an ice world under a four-legged walker, '
              'and a hover-bike chase through a forest of giant trees.',
         enemies='White-armoured troopers.',
         alt='A snowfield with a grey four-legged walker on the left, white bunkers and a red shot coming in'),
    dict(key='matrix', identity='Bullet time: enemies up close, enemies hanging in the air, ducking under fire, and blocks of kung-fu strikes.',
         world='System Failure', song='Mona Lisa Overdrive', artist='Juno Reactor',
         source='https://www.youtube.com/watch?v=QQsf8wRiEoc', seconds=244.4, intensity='moderate', new=True,
         line='A shootout in a marble lobby, a rooftop under a helicopter and a freeway chase on a trailer deck, '
              'until the world dissolves into falling green code.',
         enemies='Suited agents, riot police and a motorcycle rider.',
         alt='A phone booth standing in the lane while green code falls in columns all round it'),
    dict(key='pirates', identity='Broadsides: a volley from one side of the lane answered from the other, and boarders charging out of doors and gates.',
         world='Black Tide', song="He's A Pirate", artist='Blasterjaxx',
         source='https://www.youtube.com/watch?v=Ff1DoJghzLM', seconds=183.2, intensity='high', new=True,
         line='A port under the guns of a black ship, a cave of cursed gold, a battle at sea, '
              'and the beast from the deep.',
         enemies='A cursed crew of skeletons and swashbucklers, and their tentacle-faced captain.',
         alt='The ringed maw of a sea beast opening ahead over a blue deck, the flintlock pistol at the edge'),
    dict(key='rapture', identity='One of the hardest: punches and shots on a one-beat pulse wherever the drums and the brass hit, the swing in the strikes.',
         world='Sunken City', song='Clash', artist='Caravan Palace',
         source='https://www.youtube.com/watch?v=yebo5ILBMC0', seconds=229.2, intensity='high', new=True,
         line='Down past a bronze giant into a sunken art-deco city: neon halls, a diving-suit guardian, '
              'and a giant rising from the core as the dome gives way.',
         enemies='Masked city dwellers, and the diving-suit guardian.',
         alt='A huge diving-suit guardian in purple lurching up a gold and red art-deco hall, '
             'the revolver aimed at it'),
    dict(key='derezzed', identity='Every move set on the song\'s stresses as a player tapped them, and an ending that braids punches, shots and dodges.',
         world='Grid Pursuit', song='Derezzed', artist='Daft Punk',
         source='https://www.youtube.com/watch?v=m4lkg-vdsgY', seconds=105.0, intensity='high', new=False, rebuilt='4.0.0',
         played='Played in the headset and accepted; known issues: the ending is a little uneven, two shots are '
                'partly blocked by a post, and there is one short gap around 65 s.',
         line='A ground-level chase across the grid, from the launch deck to the arcade. Light cycles ride by on '
              'the riff, and flyers set down on the drops.',
         enemies='Neon programs, some on light cycles.',
         alt='A bright blue neon grid, an enemy breaking apart in red blocks under a 800 score'),
    dict(key='genesis', identity="From the drop on, the brawler's level: guards to punch, by hand.",
         world='Hotel After Hours', song='Genesis', artist='Justice',
         source='https://www.youtube.com/watch?v=VKzWLUQizz8', seconds=235.0, intensity='high', new=False,
         line='An action film in a grand hotel: a limousine through the ballroom wall, a helicopter '
              'at the window, and the getaway through the garage.',
         enemies="The game's own enemies, as the hotel's guards.",
         alt='A hotel lobby with a long red carpet between gold rope barriers, white columns and the pistol'),
    dict(key='emperor', identity='A siege barrage and one of the hardest workouts of the nine: walls of gunfire, and shell bars to duck between the volleys.',
         world='Scrap Basilica', song='For The Emperor', artist='Nerdburglars',
         source='https://www.youtube.com/watch?v=WNZiPMfCppU', seconds=255.1, intensity='high', new=False,
         line='A gothic trench siege under a striding war machine, as a gunship comes down over the breach.',
         enemies='Armoured soldiers with cross-marked shields.',
         alt='A trench under a black and yellow hazard barrier, an armoured soldier with a purple shield '
             'marked with a white cross coming at the gun'),
    dict(key='halo', identity='Built place by place: enemies come out of doors and gates and drop from a dropship, and every horn hit is answered with a punch.',
         world='Ring Assault', song='Halo Theme (Drum & Bass Version)', artist='John B',
         source='https://www.youtube.com/watch?v=wDAy4VsvEWM', seconds=231.5, intensity='moderate', new=False, rebuilt='4.0.0',
         line='Under the ring, place by place: a beach of wrecked lifeboats, a landing zone, a vault and its '
              'bridge of light, a walker in the snow.',
         enemies='Alien soldiers with plasma shots, some behind bright energy shields.',
         alt='Two small alien soldiers behind glowing cyan shields on a snowy road under an orange sky'),
]

# A second still (site/assets/stills/KEY-2-*.webp) and a short silent clip (site/assets/clips/KEY.mp4) per level,
# all from the headset recording of 1 December 2026; the alt text says what each shows.
SECOND = {
    'fates': 'A rolling shield robot curled into a red wheel coming down a steel corridor, the blaster firing',
    'saga': 'A forest of giant tree trunks in green light, an armoured trooper ahead on the path',
    'matrix': 'An elevated freeway under green signs, agents riding on the backs of two cars ahead',
    'pirates': 'A sandy port street at dusk, palms and a crane over the town, the flintlock in hand',
    'rapture': 'A hall of neon arches, a masked enemy at the far end, the revolver in hand',
    'genesis': 'An underground garage of white columns and parked cars in orange light',
    'emperor': 'A white plaza before a gothic gate, armoured soldiers on it, the boltgun firing',
    'halo': 'A shaft of grey ledges and blue lit walkways, an enemy on a pad and the magnum in hand',
}
CLIPS = {
    'fates': 'The laser sword swung through battle robots and their red shots in a corridor of blue and yellow arches',
    'saga': 'Running a trench line on the ice world, troopers ahead',
    'matrix': 'A gunfight in the marble lobby among green columns, enemies falling',
    'pirates': 'The burning port: the cloaked captain closes in and is shot down',
    'rapture': 'The diving-suit guardian shot down in a gold art-deco hall, then masked enemies with bombs',
    'derezzed': 'The neon grid: enemies break apart in blocks over blue platforms',
    'genesis': 'The garage: guards behind yellow shields among the parked cars',
    'emperor': 'The trench: an armoured soldier with a cross-marked shield under a hazard barrier',
    'halo': 'Under a purple sky on green ground, the magnum firing at enemies on pads',
}

WEAPONS = [
    dict(key='blaster', name='Blaster', kind='Pistol',
         line='A heavy space-opera blaster with a long scope. Its own shot and reload; the magazine drops when you reload.',
         alt='The blaster firing with a burst of light at armoured troopers on a sandy base'),
    dict(key='flintlock', name='Flintlock', kind='Pistol',
         line='A sea-service flintlock in walnut and brass. The hammer falls and the pan opens on every shot.',
         alt='The flintlock fired along a ship rail at a cloaked captain in purple'),
    dict(key='revolver', name='Revolver', kind='Pistol',
         line='A top-break service revolver. The hammer cocks and the cylinder turns with each shot.',
         alt='The revolver firing down a blue and grey hall, the round count 11 beside it'),
    dict(key='sword', name='Laser Sword', kind='Melee',
         line='A glowing blue blade for the melee hand, with its own hum, swing and clash.',
         alt='The laser sword held across a corridor of steel walkways, its blade glowing blue'),
    dict(key='boltgun', name='Boltgun', kind='Pistol',
         line='A short, square gothic pistol with a heavy report.',
         alt='The boltgun firing across a white plaza at armoured soldiers'),
    dict(key='magnum', name='Magnum', kind='Pistol',
         line='A big-bore service pistol. The slide kicks back on every shot.',
         alt='The magnum firing, its slide back, at an enemy on a platform under a purple sky'),
]

INTENSITY_WORDS = {'light': 'Light', 'moderate': 'Moderate', 'high': 'High'}

# ---------------------------------------------------------------- building


def e(text):
    return html.escape(str(text), quote=True)


def clock(seconds):
    seconds = int(round(seconds))
    return f'{seconds // 60}:{seconds % 60:02d}'


def spoken_length(seconds):
    seconds = int(round(seconds))
    return f'{seconds // 60} min {seconds % 60} s'


def poster_img(level, sizes, cls=''):
    key = level['key']
    return (f'<img{cls} src="assets/posters/{key}-288.webp" srcset="assets/posters/{key}-288.webp 288w, '
            f'assets/posters/{key}-576.webp 576w" sizes="{sizes}" width="288" height="512" loading="lazy" '
            f'decoding="async" alt="Poster: {e(level["world"])}, a level charted to {e(level["song"])} '
            f'by {e(level["artist"])}">')


def still_img(name, alt, sizes):
    return (f'<img src="assets/stills/{name}-480.webp" srcset="assets/stills/{name}-480.webp 480w, '
            f'assets/stills/{name}-960.webp 960w" sizes="{sizes}" width="480" height="270" loading="lazy" '
            f'decoding="async" alt="{e(alt)}">')


def wall():
    # The poster wall: one tile per level, each a link to its panel. site.js turns the links into buttons that open
    # the panel under the poster's row, one at a time; without JavaScript they jump to the panels stacked below.
    tiles = []
    for level in LEVELS:
        key = level['key']
        badge = ('<span class="badge">New</span>' if level['new'] else
                 f'<span class="badge">{e(level["rebuilt"])}</span>' if level.get('rebuilt') else '')
        tiles.append(
            f'<div class="tile"><a class="poster" id="poster-{key}" href="#level-{key}" data-key="{key}">'
            f'<span class="frame">{poster_img(level, "(max-width: 640px) 31vw, (max-width: 980px) 23vw, 210px")}{badge}</span>'
            f'<span class="name">{e(level["world"])}</span>'
            f'<span class="by">{e(level["song"])}, {e(level["artist"])}</span></a></div>')
    return '\n'.join(tiles)


def media_video(src, poster, label):
    # Every video sits alone in its own .media box, which fixes the size; the video fills it absolutely. An element a
    # browser extension slips in beside the video (a speed badge) or round it cannot move it or the layout.
    return (f'<div class="media"><video muted loop playsinline preload="none" controls poster="{e(poster)}" '
            f'width="960" height="540" aria-label="{e(label)}"><source src="{e(src)}" type="video/mp4"></video></div>')


def panels():
    out = []
    for level in LEVELS:
        key = level['key']
        if level.get('rebuilt'):
            status = f'Rebuilt from the ground up as version {e(level["rebuilt"])}, by the current method.'
            if level.get('played'):
                status += ' ' + e(level['played'])
        else:
            status = 'New for app 0.4.0.' if level['new'] else 'Rebuilt for app 0.4.0.'
        second = ''
        if key in SECOND:
            second = (f'<figure class="p-still2"><div class="media">{still_img(key + "-2", SECOND[key], "(max-width: 640px) 90vw, 300px")}</div></figure>')
        out.append(f'''<section class="panel" id="level-{key}" aria-labelledby="level-{key}-h">
  <div class="panel-in"><div class="panel-body">
    <div class="p-text">
      <h3 id="level-{key}-h" tabindex="-1">{e(level["world"])}</h3>
      <p class="p-song">Charted to “{e(level["song"])}” by {e(level["artist"])}. <a href="{e(level["source"])}" rel="noopener">The recording it was made to</a><span class="vh"> (on YouTube)</span>.</p>
      <p class="p-line">{e(level["line"])}</p>
      <p class="p-id">{e(level["identity"])}</p>
      <dl class="facts">
        <div><dt>Length</dt><dd><span aria-hidden="true">{clock(level["seconds"])}</span><span class="vh">{spoken_length(level["seconds"])}</span></dd></div>
        <div><dt>Intensity</dt><dd class="int int-{level["intensity"]}">{INTENSITY_WORDS[level["intensity"]]}</dd></div>
        <div class="f-wide"><dt>Enemies</dt><dd>{e(level["enemies"])}</dd></div>
      </dl>
      <p class="small">{status}</p>
      <button class="p-close" type="button" data-key="{key}" hidden>Close<span class="vh"> {e(level["world"])}</span></button>
    </div>
    <figure class="p-clip">{media_video(f"assets/clips/{key}.mp4", f"assets/clips/{key}.webp", "Five silent seconds in the headset: " + CLIPS[key])}</figure>
    <figure class="p-still"><div class="media">{still_img(key, level["alt"], "(max-width: 640px) 90vw, 300px")}</div></figure>
    {second}
  </div></div>
</section>''')
    return '\n'.join(out)


def weapons():
    return '\n'.join(
        f'<li><figure><div class="media">{still_img("gun-" + w["key"], w["alt"], "(max-width: 640px) 90vw, (max-width: 980px) 45vw, 360px")}</div>'
        f'<figcaption><span class="w-name">{e(w["name"])}</span> <span class="w-kind">{e(w["kind"])}</span>'
        f'<span class="w-line">{e(w["line"])}</span></figcaption></figure></li>' for w in WEAPONS)


def trailer_block():
    label = ('The Gunkata trailer, about a minute long, captured in the headset: the nine levels and the new '
             'weapons, with the songs the levels are charted to. The sound is off until you turn it on.')
    if TRAILER == 'youtube':
        watch = f'https://www.youtube.com/watch?v={YOUTUBE_ID}'
        media = (f'<div class="trailer-media" data-kind="youtube" data-id="{e(YOUTUBE_ID)}">'
                 f'<a class="yt-fallback" href="{e(watch)}"><img src="{e(TRAILER_POSTER)}" width="1280" height="720" '
                 f'alt="Watch the trailer on YouTube: {e(label)}" fetchpriority="high"></a><div class="media yt-box" hidden><div id="yt-player"></div></div></div>')
    elif TRAILER == 'file':
        media = (f'<div class="trailer-media" data-kind="file">'
                 f'<div class="media"><video controls playsinline muted loop preload="none" poster="{e(TRAILER_POSTER)}" '
                 f'width="1280" height="720" aria-label="{e(label)}"><source src="{e(TRAILER_FILE)}" type="video/mp4">'
                 f'</video></div></div>')
    else:
        raise SystemExit(f'TRAILER must be "file" or "youtube", not {TRAILER!r}')
    return media


def headings(text):
    def lt(match):
        words, beat = match.group(2), match.group(1) == 'LT_BEAT'
        rows = [row.strip().upper() for row in words.split('|')]
        label = ' '.join(rows).capitalize()
        return lettering.svg(rows, label=label, beat=beat)
    return re.sub(r'\{\{(LT|LT_BEAT):([A-Z |]+)\}\}', lt, text)


def build():
    page = (HERE / 'template.html').read_text()
    values = {
        'REPO': REPO, 'LIBRARY_REPO': LIBRARY_REPO, 'SITE': SITE, 'LIBRARY_SITE': LIBRARY_SITE,
        'VERSION': VERSION, 'DOWNLOAD_MAC': DOWNLOAD_MAC, 'DOWNLOAD_WINDOWS': DOWNLOAD_WINDOWS,
        'TRAILER': trailer_block(), 'TRAILER_POSTER': TRAILER_POSTER,
        'WALL': wall(), 'PANELS': panels(),
        'WEAPONS': weapons(), 'LEVEL_COUNT_WORD': ['zero', 'one', 'two', 'three', 'four', 'five', 'six', 'seven',
                                                    'eight', 'nine', 'ten'][len(LEVELS)].capitalize(),
    }
    page = headings(page)
    page = re.sub(r'\{\{([A-Z_]+)\}\}', lambda m: values[m.group(1)] if m.group(1) in values else m.group(0), page)
    left = re.findall(r'\{\{[^}]*\}\}', page)
    if left:
        raise SystemExit(f'template.html has unknown placeholders: {sorted(set(left))}')
    (HERE / 'index.html').write_text(page)
    (HERE / 'robots.txt').write_text(f'User-agent: *\nAllow: /\n\nSitemap: {SITE}sitemap.xml\n')
    (HERE / 'sitemap.xml').write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        f'  <url><loc>{SITE}</loc></url>\n</urlset>\n')
    return page


def placeholders(trailer=None):
    """What is left to fill in. ``trailer``: the trailer file that will be published at TRAILER_FILE."""
    problems = []
    if VERSION == 'X.Y.Z':
        problems.append('VERSION is the placeholder X.Y.Z, so the download buttons point nowhere')
    if TRAILER == 'youtube' and not YOUTUBE_ID:
        problems.append('TRAILER is "youtube" but YOUTUBE_ID is empty')
    if TRAILER == 'file' and not (HERE / TRAILER_FILE).is_file() and not (trailer and Path(trailer).expanduser().is_file()):
        problems.append(f'TRAILER is "file" but no trailer file was given: name the one published at {TRAILER_FILE} '
                        'with --trailer FILE')
    return problems


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--check', action='store_true', help='fail while a release placeholder is left')
    parser.add_argument('--preview', metavar='DIR', help='also copy the built site to DIR')
    parser.add_argument('--trailer', metavar='FILE', help='the trailer file published at TRAILER_FILE: copied into '
                        'the --preview, and with --check the proof that the trailer exists (it is never in site/)')
    args = parser.parse_args()
    build()
    print(f'wrote {HERE / "index.html"}')
    problems = placeholders(args.trailer)
    for problem in problems:
        print(f'PLACEHOLDER: {problem}')
    if args.preview:
        target = Path(args.preview).expanduser()
        if target.exists():
            shutil.rmtree(target)
        shutil.copytree(HERE, target, ignore=shutil.ignore_patterns('__pycache__', 'build.py', 'template.html',
                                                                    'sync-assets.sh', 'README.md'))
        if args.trailer:
            dest = target / TRAILER_FILE
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(Path(args.trailer).expanduser(), dest)
        print(f'preview in {target}')
    if args.check and problems:
        raise SystemExit(1)


if __name__ == '__main__':
    main()
