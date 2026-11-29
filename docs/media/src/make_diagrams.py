"""The two diagrams, as SVG in the brand's colours and lettering.

    python3 docs/media/src/make_diagrams.py
"""
import os

import gk

FONT = "-apple-system, BlinkMacSystemFont, 'Segoe UI', Helvetica, Arial, sans-serif"


def octagon(x, y, w, h, cut):
    return ' '.join('%g,%g' % p for p in [(x + cut, y), (x + w - cut, y), (x + w, y + cut), (x + w, y + h - cut),
                                           (x + w - cut, y + h), (x + cut, y + h), (x, y + h - cut), (x, y + cut)])


def diamond(cx, cy, r, fill=gk.BEAT):
    return '<polygon points="%g,%g %g,%g %g,%g %g,%g" fill="%s"/>' % (cx, cy - r, cx + r, cy, cx, cy + r, cx - r, cy, fill)


def text(x, y, body, size=17, fill=gk.BONE_SHADE, anchor='middle', weight=400):
    return '<text x="%g" y="%g" font-size="%g" fill="%s" text-anchor="%s" font-weight="%d">%s</text>' % (x, y, size, fill, anchor, weight, body)


def lines(x, y, rows, size=17, fill=gk.BONE_SHADE, anchor='middle', gap=1.4):
    return ''.join(text(x, y + i * size * gap, row, size, fill, anchor) for i, row in enumerate(rows))


def icons(cx, cy):
    """Six small drawings, each centred on (cx, cy) in a 120 by 90 box."""
    c, b, m = gk.CYAN, gk.BONE, '#3A4558'
    wave = ''.join('<rect x="%g" y="%g" width="7" height="%g" fill="%s"/>' % (cx - 56 + i * 11.5, cy - h / 2, h, c if h > 40 else gk.CYAN_SHADOW)
                   for i, h in enumerate((14, 30, 52, 24, 66, 36, 18, 58, 28, 44)))
    cells = 'K...K..SK...K..K'
    bars = ''
    for row, pattern in enumerate((cells, 'm..m..mmmmmm.mmm', 'BK.mB..KBKmmB..m')):
        for i, ch in enumerate(pattern):
            fill = {'K': c, 'B': c, 'S': b, 'm': gk.CYAN_SHADOW}.get(ch, m)
            bars += '<rect x="%g" y="%g" width="5.4" height="%d" fill="%s"/>' % (cx - 58 + i * 7.3, cy - 30 + row * 24, 14 if ch != '.' else 3, fill)
    lane = ('<polygon points="%g,%g %g,%g %g,%g %g,%g" fill="none" stroke="%s" stroke-width="2"/>' % (cx - 14, cy - 38, cx + 14, cy - 38, cx + 52, cy + 38, cx - 52, cy + 38, m)
            + ''.join('<line x1="%g" y1="%g" x2="%g" y2="%g" stroke="%s" stroke-width="2"/>' % (cx - 14 - 38 * t, cy - 38 + 76 * t, cx + 14 + 38 * t, cy - 38 + 76 * t, m) for t in (.22, .46, .72))
            + diamond(cx - 12, cy - 20, 6) + diamond(cx + 16, cy - 2, 8) + diamond(cx - 24, cy + 18, 10)
            + '<rect x="%g" y="%g" width="34" height="9" fill="%s"/>' % (cx + 4, cy + 22, c))
    world = ('<polygon points="%g,%g %g,%g %g,%g %g,%g %g,%g %g,%g" fill="%s"/>' % (cx - 56, cy + 36, cx - 56, cy - 4, cx - 40, cy - 22, cx - 24, cy - 4, cx - 24, cy + 36, cx - 56, cy + 36, gk.CYAN_SHADOW)
             + '<polygon points="%g,%g %g,%g %g,%g %g,%g %g,%g" fill="%s"/>' % (cx - 16, cy + 36, cx - 16, cy - 20, cx + 2, cy - 38, cx + 20, cy - 20, cx + 20, cy + 36, gk.CYAN_SIDE)
             + '<polygon points="%g,%g %g,%g %g,%g %g,%g" fill="%s"/>' % (cx - 6, cy + 36, cx - 6, cy + 4, cx + 2, cy - 6, cx + 10, cy + 4, gk.TILE) + '<rect x="%g" y="%g" width="16" height="32" fill="%s"/>' % (cx - 6, cy + 4, gk.TILE)
             + '<polygon points="%g,%g %g,%g %g,%g %g,%g" fill="%s"/>' % (cx + 28, cy + 36, cx + 28, cy + 2, cx + 56, cy - 10, cx + 56, cy + 36, c)
             + '<line x1="%g" y1="%g" x2="%g" y2="%g" stroke="%s" stroke-width="2"/>' % (cx - 60, cy + 37, cx + 60, cy + 37, b))
    check = ('<polygon points="%g,%g %g,%g %g,%g" fill="none" stroke="%s" stroke-width="2"/>' % (cx - 54, cy, cx + 20, cy - 34, cx + 20, cy + 34, m)
             + '<rect x="%g" y="%g" width="14" height="30" fill="%s"/>' % (cx - 8, cy - 12, gk.CYAN_SHADOW) + '<rect x="%g" y="%g" width="10" height="20" fill="%s"/>' % (cx + 4, cy - 26, b)
             + '<circle cx="%g" cy="%g" r="6" fill="%s"/>' % (cx - 54, cy, b)
             + '<polyline points="%g,%g %g,%g %g,%g" fill="none" stroke="%s" stroke-width="7" stroke-linejoin="miter"/>' % (cx + 30, cy + 4, cx + 40, cy + 16, cx + 58, cy - 14, c))
    headset = ('<polygon points="%s" fill="%s"/>' % (octagon(cx - 46, cy - 22, 92, 50, 12), b)
               + '<polygon points="%s" fill="%s"/>' % (octagon(cx - 34, cy - 10, 68, 26, 8), gk.TILE)
               + '<rect x="%g" y="%g" width="12" height="20" fill="%s"/><rect x="%g" y="%g" width="12" height="20" fill="%s"/>' % (cx - 60, cy - 8, gk.BONE_SHADE, cx + 48, cy - 8, gk.BONE_SHADE)
               + diamond(cx - 14, cy + 3, 6, c) + diamond(cx + 14, cy + 3, 6, c))
    return [wave, bars, lane, world, check, headset]


def how_it_works():
    w, h = 1680, 540
    steps = [('SONG', ['An audio file', 'of a song you own']), ('LISTEN', ['A bar-by-bar map of', 'kick, snare and loudness']),
             ('CHART', ['Enemies and obstacles', 'placed on what you hear']), ('WORLD', ['Scenery, set pieces', 'and lights, timed to it']),
             ('CHECK', ['A simulator and tests', 'look before you do']), ('HEADSET', ['You play it and say', 'how it felt'])]
    tile, top = 200, 88
    pitch = (w - 120 - tile) / (len(steps) - 1)
    out = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 %d %d" width="%d" height="%d" font-family="%s" role="img" aria-labelledby="t">' % (w, h, w, h, FONT),
           '<title id="t">How Gunkata makes a level: song, listen, chart, world and set pieces, checks, headset, then your feedback goes back to the chart</title>',
           '<defs><linearGradient id="bg" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#1A1F2B"/><stop offset="1" stop-color="#07080C"/></linearGradient></defs>',
           '<rect width="%d" height="%d" fill="url(#bg)"/>' % (w, h)]
    mid = top + tile / 2
    out.append('<line x1="%g" y1="%g" x2="%g" y2="%g" stroke="#2A3242" stroke-width="3"/>' % (60 + tile / 2, mid, w - 60 - tile / 2, mid))
    drawings = icons(0, 0)
    for index, (name, about) in enumerate(steps):
        x = 60 + index * pitch
        cx = x + tile / 2
        out.append('<polygon points="%s" fill="%s" stroke="%s" stroke-width="2"/>' % (octagon(x, top, tile, tile, 34), gk.TILE, gk.CYAN_SHADOW if index < 5 else gk.BEAT))
        out.append('<g transform="translate(%g %g)">%s</g>' % (cx, mid, drawings[index]))
        if index:
            out.append(diamond(x - (pitch - tile) / 2, mid, 9))
        out.append(gk.text_svg(name, cx, top + tile + 34, 24, gk.BONE, anchor='middle'))
        out.append(lines(cx, top + tile + 94, about, 18))
    # The way back: what you say in the headset goes into the next version of the chart.
    x0, x1 = 60 + 2 * pitch + tile / 2, 60 + 5 * pitch + tile / 2
    y = top + tile + 150
    out.append('<polyline points="%g,%g %g,%g %g,%g %g,%g" fill="none" stroke="%s" stroke-width="3" stroke-dasharray="2 9" stroke-linecap="square"/>' % (x1, y - 16, x1, y + 34, x0, y + 34, x0, y - 4, gk.BEAT))
    out.append('<polygon points="%g,%g %g,%g %g,%g" fill="%s"/>' % (x0, y - 22, x0 - 10, y - 4, x0 + 10, y - 4, gk.BEAT))
    out.append('<rect x="%g" y="%g" width="430" height="34" fill="#0C0E14"/>' % ((x0 + x1) / 2 - 215, y + 17))
    out.append(text((x0 + x1) / 2, y + 40, 'Your notes go back in. The next build answers them.', 18, gk.BONE))
    out.append(text(60, 52, 'Your own AI assistant does the work in the middle, following the repository’s instructions.', 19, gk.MUTED, 'start'))
    out.append('</svg>')
    return '\n'.join(out)


def modkit():
    w, h = 1680, 560
    out = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 %d %d" width="%d" height="%d" font-family="%s" role="img" aria-labelledby="t">' % (w, h, w, h, FONT),
           '<title id="t">What the mod kit does: it takes the data file of your own copy of the game, keeps a backup, and adds two enemy sets, an invisible obstacle set, flat and painted materials and a bolter. Restore puts the original back.</title>',
           '<defs><linearGradient id="bg" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#1A1F2B"/><stop offset="1" stop-color="#07080C"/></linearGradient></defs>',
           '<rect width="%d" height="%d" fill="url(#bg)"/>' % (w, h)]

    def box(x, y, bw, bh, stroke, title, rows, fill=gk.TILE):
        part = ['<polygon points="%s" fill="%s" stroke="%s" stroke-width="2"/>' % (octagon(x, y, bw, bh, 26), fill, stroke)]
        part.append(gk.text_svg(title, x + 34, y + 34, 22, gk.BONE))
        part.append(lines(x + 34, y + 98, rows, 18, gk.BONE_SHADE, 'start', 1.55))
        return ''.join(part)

    out.append(box(60, 90, 400, 250, '#3A4558', 'YOUR GAME', ['The data file of your own copy,', 'bought from the Meta Quest Store.', 'Version 1.6.0.2 only: any other', 'file is refused.']))
    out.append(box(560, 90, 440, 250, gk.CYAN_SHADOW, 'THE MOD KIT', ['Runs on your computer, on your file.', 'Adds new entries beside the game’s', 'own. Nothing a stock level uses', 'is changed.']))
    out.append('<polygon points="%s" fill="%s" stroke="%s" stroke-width="2"/>' % (octagon(1100, 60, 520, 440, 26), gk.TILE, gk.CYAN))
    out.append(gk.text_svg('YOUR PATCHED GAME', 1134, 94, 22, gk.BONE))
    added = ['Two enemy sets: Marines and Programs,', 'with their own shots and effects',
             'An obstacle set that collides but draws', 'nothing, so a prop can be the obstacle',
             'Flat and painted materials for props', '', 'A bolter in place of the default', 'pistol’s mesh and sound']
    for index in range(4):
        y = 170 + index * 78
        out.append(diamond(1146, y - 6, 8, gk.CYAN))
        out.append(lines(1172, y, [row for row in added[index * 2:index * 2 + 2] if row], 18, gk.BONE_SHADE, 'start', 1.45))
    for x0, x1 in ((460, 560), (1000, 1100)):
        out.append('<line x1="%g" y1="215" x2="%g" y2="215" stroke="#2A3242" stroke-width="3"/>' % (x0, x1))
        out.append(diamond((x0 + x1) / 2, 215, 9))
    # The backup and the way back.
    out.append('<polygon points="%s" fill="#0C0E14" stroke="%s" stroke-width="2" stroke-dasharray="2 8" stroke-linecap="square"/>' % (octagon(60, 400, 940, 100, 22), gk.BEAT))
    out.append(gk.text_svg('RESTORE', 94, 426, 18, gk.BEAT))
    out.append(lines(94, 478, ['Your original file is kept on your computer. One button in the app puts it back; so does reinstalling the game.'], 18, gk.BONE_SHADE, 'start'))
    out.append('<line x1="260" y1="340" x2="260" y2="400" stroke="%s" stroke-width="3" stroke-dasharray="2 9" stroke-linecap="square"/>' % gk.BEAT)
    out.append(text(60, 52, 'What “Patch my game” changes, and how to undo it.', 19, gk.MUTED, 'start'))
    out.append('</svg>')
    return '\n'.join(out)


if __name__ == '__main__':
    for name, body in (('how-it-works.svg', how_it_works()), ('modkit.svg', modkit())):
        with open(os.path.join(gk.MEDIA, name), 'w', encoding='utf-8') as file:
            file.write(body + '\n')
