"""Shared pieces for the pictures in docs/media: the brand lettering, colours and a frame for stills.

The lettering is the wordmark's alphabet from branding/build_brand.py, with the letters it lacks
(F I J M Q W X Y Z) drawn here on the same rules: cap height 100, stem 18, corner cut 20.
"""
import os
import sys

from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
MEDIA = os.path.dirname(HERE)
REPO = os.path.dirname(os.path.dirname(MEDIA))
sys.path.insert(0, os.path.join(REPO, 'branding'))
import build_brand as brand  # noqa: E402

INK, TILE, CYAN, CYAN_SIDE, CYAN_SHADOW = '#0B0D12', '#12161F', '#2BE4FF', '#14B4DA', '#0C86AA'
BEAT, BONE, BONE_SHADE, MUTED = '#FF5A24', '#F3F7FA', '#C5D0DA', '#8A96A6'


def rgb(colour):
    colour = colour.lstrip('#')
    return tuple(int(colour[i:i + 2], 16) for i in (0, 2, 4))


def glyphs(s=18.0, c=20.0):
    g = dict(brand.glyphs(s, c))
    H = brand.CAP
    m0, m1 = (H - s) / 2, (H + s) / 2
    k = c + 0.4142 * s
    g['I'] = (s, [[(0, 0), (s, 0), (s, H), (0, H)]])
    W = 66
    g['F'] = (W, [[(0, 0), (W, 0), (W, s), (s, s), (s, m0), (W - 10, m0), (W - 10, m1), (s, m1), (s, H), (0, H)]])
    W, t = 100, 21
    g['M'] = (W, [[(0, H), (0, 0), (t, 0), (W / 2, 52), (W - t, 0), (W, 0), (W, H), (W - s, H), (W - s, 30),
                   (W / 2, 84), (s, 30), (s, H)]])
    g['W'] = (W, [[(x, H - y) for x, y in g['M'][1][0]]])
    W = 84
    g['Y'] = (W, [[(0, 0), (t, 0), (W / 2, 40), (W - t, 0), (W, 0), (W / 2 + s / 2, 58), (W / 2 + s / 2, H),
                   (W / 2 - s / 2, H), (W / 2 - s / 2, 58)]])
    W = 82
    g['X'] = (W, [[(0, 0), (t, 0), (W / 2, 36), (W - t, 0), (W, 0), (W / 2 + 12, 50), (W, H), (W - t, H),
                   (W / 2, 64), (t, H), (0, H), (W / 2 - 12, 50)]])
    W = 82
    outer, inner = brand.glyphs(s, c)['O'][1]
    g['Q'] = (W, [[(c, 0), (W - c, 0), (W, c), (W, H - c), (W - 6, H - 6), (W + 4, H + 8), (W - 18, H + 8), (W - 26, H),
                   (c, H), (0, H - c), (0, c)], inner])
    W = 60
    g['J'] = (W, [[(W - s, 0), (W, 0), (W, H - c), (W - c, H), (c, H), (0, H - c), (0, H - 34), (s, H - 34),
                   (s, H - k), (k, H - s), (W - k, H - s), (W - s, H - k)]])
    W = 76
    g['Z'] = (W, [[(0, 0), (W, 0), (W, s), (t + 4, H - s), (W, H - s), (W, H), (0, H), (0, H - s), (W - t - 4, s), (0, s)]])
    return g


KERN = dict(brand.KERN, **{'AY': -14, 'YO': -8, 'PA': -8, 'LY': -8, 'FA': -8, 'WO': -4, 'OW': -4, 'AV': -14, 'VA': -14,
                           'FT': -2, 'TE': -4, 'LT': -8, 'TW': -4})


def set_text(text, track=21.0, space=46.0):
    """([letter -> rings], width) at cap height 100, y down."""
    table = glyphs()
    x, letters = 0.0, []
    for i, ch in enumerate(text):
        if ch == ' ':
            x += space
            continue
        W, rings = table[ch]
        letters.append([[(px + x, py) for px, py in ring] for ring in rings])
        x += W
        nxt = text[i + 1] if i + 1 < len(text) else ''
        if nxt and nxt != ' ':
            x += track + KERN.get(ch + nxt, 0)
    return letters, x


def text_path(text, track=21.0):
    """(svg path data, width) for one line at cap height 100. Fill with fill-rule evenodd."""
    letters, width = set_text(text.upper(), track)
    d = ' '.join('M' + ' L'.join('%g,%g' % (round(px, 2), round(py, 2)) for px, py in ring) + 'Z'
                 for letter in letters for ring in letter)
    return d, width


def text_svg(text, x, y, cap, fill, track=21.0, anchor='start'):
    """An SVG <path> of the line with its top-left at (x, y) and the given cap height."""
    d, width = text_path(text, track)
    scale = cap / 100.0
    if anchor == 'middle':
        x -= width * scale / 2
    elif anchor == 'end':
        x -= width * scale
    return '<path transform="translate(%g %g) scale(%g)" fill="%s" fill-rule="evenodd" d="%s"/>' % (x, y, scale, fill, d)


def text_image(text, cap, fill, track=21.0):
    """The line as an RGBA picture, cap height `cap` pixels."""
    letters, width = set_text(text.upper(), track)
    over = 4
    scale = cap * over / 100.0
    mask = Image.new('L', (int(width * scale) + over * 2, int(112 * scale)), 0)
    draw = ImageDraw.Draw(mask)
    for letter in letters:
        for index, ring in enumerate(letter):
            draw.polygon([(px * scale, py * scale) for px, py in ring], fill=0 if index else 255)
    mask = mask.resize((max(1, mask.width // over), max(1, mask.height // over)), Image.LANCZOS)
    out = Image.new('RGBA', mask.size, rgb(fill) + (0,))
    out.putalpha(mask)
    return out


def font(size, bold=False, mono=False):
    names = (['/System/Library/Fonts/Menlo.ttc'] if mono else ['/System/Library/Fonts/Avenir Next.ttc', '/System/Library/Fonts/HelveticaNeue.ttc'])
    for name in names + ['/System/Library/Fonts/Helvetica.ttc', 'DejaVuSans.ttf']:
        try:
            # Avenir Next.ttc: index 0 bold, 2 demi bold, 5 medium, 7 regular. Menlo.ttc: 0 regular, 1 bold.
            index = (1 if bold else 0) if mono else (2 if bold else 5) if 'Avenir' in name else 0
            return ImageFont.truetype(name, size, index=index)
        except OSError:
            continue
    return ImageFont.load_default()


def diamond(draw, cx, cy, r, fill=BEAT):
    draw.polygon([(cx, cy - r), (cx + r, cy), (cx, cy + r), (cx - r, cy)], fill=fill)


def frame_still(image, level, caption, size=(1600, 900)):
    """A still with a quiet frame: the level's name in the lettering bottom left, one line of caption after it."""
    image = image.convert('RGB').resize(size, Image.LANCZOS)
    w, h = size
    shade = Image.new('L', (1, h), 0)
    for y in range(h):
        t = max(0.0, (y - (h - 190)) / 190.0)
        shade.putpixel((0, y), int(215 * t ** 1.6))
    scrim = Image.new('RGB', size, rgb(INK))
    image.paste(scrim, (0, 0), shade.resize(size))
    draw = ImageDraw.Draw(image)
    cap = 26
    name = text_image(level, cap, BONE)
    x, y = 44, h - 44 - cap
    diamond(draw, x + 9, y + cap / 2, 10)
    image.paste(name, (x + 34, y), name)
    draw.text((x + 34 + name.width + 22, y + cap / 2 + 1), caption, font=font(25), fill=rgb(BONE_SHADE), anchor='lm')
    draw.rectangle((0, 0, w - 1, h - 1), outline=rgb('#232A38'), width=2)
    return image
