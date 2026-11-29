"""A level's cover image.

`gunkata/covers/KEY.png` (180 x 320 RGB) is used when it exists. Otherwise the build makes a default
cover: the level's title under the Gunkata mark, in the level's opening colours. That needs Pillow and
`branding/logo/mark.svg`; without either the plain poster in `gunkata/export.py` is used instead, so a
build never stops for want of a cover. `tools/make_cover.py` writes either kind to a file.
"""
from io import BytesIO
from pathlib import Path
import re

SIZE = (180, 320)
COVERS = Path(__file__).with_name('covers')
MARK = Path(__file__).resolve().parent.parent / 'branding' / 'logo' / 'mark.svg'


def _rgb(text):
    return tuple(int(text[i:i + 2], 16) for i in (0, 2, 4))


def _mix(a, b, amount):
    return tuple(round(x + (y - x) * amount) for x, y in zip(a, b))


def _luminance(colour):
    return (.299 * colour[0] + .587 * colour[1] + .114 * colour[2]) / 255


def mark_polygons(path=None):
    """The mark as [(points, (r, g, b)), ...] in the SVG's own units, and its (width, height)."""
    text = Path(path or MARK).read_text()
    box = re.search(r'viewBox="([\d.\s-]+)"', text)
    shift = re.search(r'translate\(([\d.-]+)[ ,]+([\d.-]+)\)', text)
    dx, dy = (float(shift.group(1)), float(shift.group(2))) if shift else (0.0, 0.0)
    shapes = []
    for points, fill in re.findall(r'<polygon points="([^"]+)" fill="#([0-9A-Fa-f]{6})"', text):
        corners = [tuple(float(v) for v in pair.split(',')) for pair in points.split()]
        shapes.append(([(x + dx, y + dy) for x, y in corners], _rgb(fill)))
    if not box or not shapes:
        raise ValueError(f'No polygons in {path or MARK}.')
    _, _, width, height = (float(v) for v in box.group(1).split())
    return shapes, (width, height)


def _lines(draw, title, font, width):
    """The title on lines that fit: broken at " - " first, then between words."""
    lines = []
    for part in title.split(' - '):
        line = ''
        for word in part.split():
            trial = f'{line} {word}'.strip()
            if line and draw.textlength(trial, font=font) > width:
                lines.append(line)
                line = word
            else:
                line = trial
        if line:
            lines.append(line)
    return lines


def default_cover(title, main='2A3550', fog='1C2438', glow='A8D8FF'):
    """PNG bytes of the default cover in the given `RRGGBB` colours."""
    try:
        from PIL import Image, ImageDraw, ImageFont

        shapes, (mark_width, mark_height) = mark_polygons()
    except (ImportError, OSError, ValueError):
        from .export import _cover

        return _cover()
    width, height = SIZE
    main, fog, glow = _rgb(main), _rgb(fog), _rgb(glow)
    low, high = _mix(fog, (0, 0, 0), .55), _mix(main, (0, 0, 0), .15)
    # The mark and the title take the glow colour, lifted to white if the glow is as dark as the ground.
    ink = glow if _luminance(glow) - _luminance(high) > .35 else _mix(glow, (255, 255, 255), .75)
    image = Image.new('RGB', SIZE)
    draw = ImageDraw.Draw(image)
    for y in range(height):
        draw.line([(0, y), (width, y)], fill=_mix(low, high, y / (height - 1)))
    for x in range(-height, width, 20):                 # faint diagonals: the lane's speed lines
        draw.line([(x, height), (x + height, 0)], fill=_mix(_mix(low, high, .5), ink, .07))
    scale = 104 / mark_width
    left, top = (width - mark_width * scale) / 2, 44
    brightest = max(_luminance(colour) for _, colour in shapes)
    for points, colour in shapes:
        shade = .35 + .65 * _luminance(colour) / brightest
        draw.polygon([(left + x * scale, top + y * scale) for x, y in points], fill=_mix(high, ink, shade))

    def font(size):
        try:
            return ImageFont.load_default(size=size)
        except TypeError:                               # Pillow before 10.1: one fixed bitmap font
            return ImageFont.load_default()

    for size in (22, 19, 16, 14, 12):
        face = font(size)
        lines = _lines(draw, title, face, width - 20)
        step = round(size * 1.25)
        if len(lines) * step <= 96 and all(draw.textlength(line, font=face) <= width - 12 for line in lines):
            break
    y = 178 + max(0, 96 - len(lines) * step) / 2
    for index, line in enumerate(lines):
        x = (width - draw.textlength(line, font=face)) / 2
        draw.text((x, y + index * step), line, font=face, fill=ink)
    small = font(11)
    label = 'GUNKATA'
    draw.text(((width - draw.textlength(label, font=small)) / 2, height - 26), label, font=small,
              fill=_mix(high, ink, .6))
    out = BytesIO()
    image.save(out, 'PNG', optimize=True)
    return out.getvalue()


def opening_colours(stage, phases):
    """(main, fog, glow) of a stage's first phase."""
    name = phases[0][0]
    main = stage.colors[name]
    fog, glow = (stage.lighting or {}).get(name, (main, 'EBE9FF'))
    return main, fog, glow


def cover_for(key, title, stage, phases):
    """(PNG bytes, note). The note is None for a cover file, else a line for the build report."""
    path = COVERS / f'{key}.png'
    if path.is_file():
        return path.read_bytes(), None
    return (default_cover(title, *opening_colours(stage, phases)),
            f'default cover made from the title (no gunkata/covers/{key}.png; tools/make_cover.py makes one)')
