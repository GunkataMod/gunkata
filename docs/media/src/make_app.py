"""Put a drawn window round raw screenshots of the desktop app.

    python3 docs/media/src/make_app.py RAW_FOLDER      # RAW_FOLDER holds welcome.png, library.png, ... at 2x

The raw pictures are the real app/ui pages in headless Chrome with a stand-in backend (see app_harness/).
"""
import os
import sys

from PIL import Image, ImageDraw, ImageFilter

import gk

SCREENS = ('welcome', 'library', 'detail', 'send', 'make', 'settings')


def window(shot, width=1600):
    shot = shot.convert('RGB')
    shot = shot.resize((width, round(shot.height * width / shot.width)), Image.LANCZOS)
    bar, radius, margin = 46, 16, 56
    w, h = shot.width, shot.height + bar
    body = Image.new('RGB', (w, h), gk.rgb('#1C2128'))
    body.paste(shot, (0, bar))
    pen = ImageDraw.Draw(body)
    pen.rectangle((0, 0, w, bar - 1), fill=gk.rgb('#232932'))
    pen.line([(0, bar - 1), (w, bar - 1)], fill=gk.rgb('#11151A'))
    for index, colour in enumerate(('#FF5F57', '#FEBC2E', '#28C840')):
        cx = 26 + index * 24
        pen.ellipse((cx - 7, bar / 2 - 7, cx + 7, bar / 2 + 7), fill=gk.rgb(colour))
    pen.text((w / 2, bar / 2), 'Gunkata', font=gk.font(17, bold=True), fill=gk.rgb('#AEB8C6'), anchor='mm')
    mask = Image.new('L', (w * 2, h * 2), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, w * 2 - 1, h * 2 - 1), radius * 2, fill=255)
    mask = mask.resize((w, h), Image.LANCZOS)
    page = Image.new('RGBA', (w + margin * 2, h + margin * 2), (0, 0, 0, 0))
    shadow = Image.new('L', page.size, 0)
    ImageDraw.Draw(shadow).rounded_rectangle((margin, margin + 14, margin + w, margin + h + 14), radius, fill=150)
    shadow = shadow.filter(ImageFilter.GaussianBlur(22))
    page.paste(Image.new('RGBA', page.size, (0, 0, 0, 255)), (0, 0), shadow)
    page.paste(body, (margin, margin), mask)
    edge = ImageDraw.Draw(page)
    edge.rounded_rectangle((margin, margin, margin + w - 1, margin + h - 1), radius, outline=(70, 80, 96, 255), width=1)
    return page


if __name__ == '__main__':
    raw = sys.argv[1]
    for name in SCREENS:
        path = os.path.join(raw, name + '.png')
        if os.path.exists(path):
            window(Image.open(path)).save(os.path.join(gk.MEDIA, 'app-%s.png' % name), optimize=True)
            print(name)
