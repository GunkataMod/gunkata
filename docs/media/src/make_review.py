"""The review sheet: the README top, the website at desktop and phone widths, and the best headset captures, on one page.

    python3 docs/media/src/make_review.py README.png SITE_DESKTOP.png SITE_PHONE.png

The three arguments are screenshots taken by hand or with headless Chrome; the README one is an approximation
of how GitHub will render it. Afterwards: pngquant --force --ext .png docs/media/review-sheet.png
"""
import os
import sys

from PIL import Image, ImageDraw

import gk


def column(page, pen, shot, x, y, width, height, title):
    label = gk.text_image(title, 20, gk.BONE)
    gk.diamond(pen, x + 8, y + 10, 8)
    page.paste(label, (x + 26, y), label)
    shot = shot.convert('RGB')
    shot = shot.resize((width, round(shot.height * width / shot.width)), Image.LANCZOS).crop((0, 0, width, height))
    page.paste(shot, (x, y + 44))
    pen.rectangle((x, y + 44, x + width - 1, y + 44 + shot.height - 1), outline=gk.rgb('#2A3242'), width=2)


def main():
    readme, desktop, phone = (Image.open(path) for path in sys.argv[1:4])
    page = Image.new('RGB', (3200, 2240), gk.rgb(gk.INK))
    pen = ImageDraw.Draw(page)
    tall = 2100
    column(page, pen, readme.crop((0, 0, readme.width, min(readme.height, 3900))), 50, 50, 600, tall, 'README')
    column(page, pen, desktop.crop((0, 0, desktop.width, 4300)), 700, 50, 760, tall, 'WEBSITE DESKTOP')
    column(page, pen, phone.crop((0, 0, phone.width, 4600)), 1510, 50, 356, tall, 'PHONE')
    x, y = 1916, 50
    label = gk.text_image('BEST STILLS', 20, gk.BONE)
    gk.diamond(pen, x + 8, y + 10, 8)
    page.paste(label, (x + 26, y), label)
    y += 44
    wide = Image.open(os.path.join(gk.MEDIA, 'three-worlds.jpg')).resize((1234, 370), Image.LANCZOS)
    page.paste(wide, (x, y))
    y += 370 + 14
    names = ['capture-basilica-1.jpg', 'capture-grid-1.jpg', 'capture-hotel-1.jpg', 'capture-basilica-2.jpg', 'capture-grid-3.jpg', 'capture-hotel-2.jpg']
    for index, name in enumerate(names):
        still = Image.open(os.path.join(gk.MEDIA, name)).resize((610, 343), Image.LANCZOS)
        page.paste(still, (x + (index % 2) * 624, y + (index // 2) * 357))
    y += 3 * 357 + 4
    for name, height in (('models-marines.png', 360), ('models-programs.png', 0)):
        sheet = Image.open(os.path.join(gk.MEDIA, name)).convert('RGB')
        sheet = sheet.resize((1234, round(sheet.height * 1234 / sheet.width)), Image.LANCZOS)
        if y + sheet.height > 2190:
            sheet = sheet.crop((0, 0, 1234, max(1, 2190 - y)))
        page.paste(sheet, (x, y))
        y += sheet.height + 14
    page.save(os.path.join(gk.MEDIA, 'review-sheet.png'), optimize=True)


if __name__ == '__main__':
    main()
