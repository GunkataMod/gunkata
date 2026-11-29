"""The listening tool's output as a picture of a terminal.

    python3 docs/media/src/make_terminal.py

The rows are a made-up song in the exact format tools/listen.py prints, not an analysis of a real recording.
"""
import os

from PIL import Image, ImageDraw

import gk

ROWS = '''$ python3 tools/listen.py song.mp3 --bpm 120 --offset 0.170 --stems stems/song
104.0 s at 120 BPM, offset 0.170 s, separated drums
kick lands 4.0 ms after the grid (middle half within 21.0 ms)
bar   time   level  1...2...3...4...  notes
 13   24.2   -8.5  m..m..mmm.mm..m.  #####
 14   26.2   -8.4  m..m..mmmmmm.mmm  #####
 15   28.2   -8.1  .mmm..mmmmmmmmm.  #####
 16   30.2   -7.5  mm.m..mmS.SSSSSS  #####    fill
 17   32.2   -2.8  K..mS..KK.mmS..m  #######  KICK BACK, HIT (+5 dB)
 18   34.2   -2.7  K..mS..mK.KmS.mm  #######
 19   36.2   -2.8  K..mS.KmK.mmS.Km  #######
 20   38.2   -2.6  K..mS..mK.KmS.SS  #######  fill
 21   40.2   -9.9  m...............  ####     kick out, drums stop, drop out (-7 dB)
 22   42.2   -1.4  B..mS.KmK.KmS..m  #######  KICK BACK, HIT (+8 dB)'''.split('\n')


def main():
    scale = 2
    size, lead, pad, bar = 15 * scale, 25 * scale, 26 * scale, 40 * scale
    mono, bold = gk.font(size, mono=True), gk.font(size, bold=True, mono=True)
    step = mono.getlength('M')
    width = int(step * 92 + pad * 2)
    height = bar + pad * 2 + lead * len(ROWS) - 8 * scale
    over = Image.new('RGBA', (width, height), (0, 0, 0, 0))
    pen = ImageDraw.Draw(over)
    pen.rounded_rectangle((0, 0, width - 1, height - 1), 12 * scale, fill=gk.rgb('#0E1118'), outline=gk.rgb('#2A3242'), width=scale)
    pen.rounded_rectangle((scale, scale, width - 1 - scale, bar), 11 * scale, fill=gk.rgb('#171C26'))
    pen.rectangle((scale, bar - 12 * scale, width - 1 - scale, bar), fill=gk.rgb('#171C26'))
    pen.line([(0, bar), (width, bar)], fill=gk.rgb('#2A3242'), width=scale)
    for index, colour in enumerate(('#FF5F57', '#FEBC2E', '#28C840')):
        cx = (20 + index * 20) * scale
        pen.ellipse((cx - 6 * scale, bar / 2 - 6 * scale, cx + 6 * scale, bar / 2 + 6 * scale), fill=gk.rgb(colour))
    pen.text((width / 2, bar / 2), 'listen.py: what a charter needs to hear', font=gk.font(13 * scale), fill=gk.rgb(gk.MUTED), anchor='mm')
    tones = {'K': gk.CYAN, 'B': gk.CYAN, 'S': gk.BONE, 'm': gk.CYAN_SHADOW, '.': '#3A4558', '#': gk.CYAN_SIDE}
    for row, line in enumerate(ROWS):
        y = bar + pad + row * lead
        if row == 0:
            pen.text((pad, y), line, font=bold, fill=gk.rgb(gk.BONE))
            continue
        if row < 4:
            pen.text((pad, y), line, font=mono, fill=gk.rgb(gk.MUTED))
            continue
        head, pattern, rest = line[:19], line[19:35], line[35:]
        pen.text((pad, y), head, font=mono, fill=gk.rgb(gk.BONE_SHADE))
        for i, ch in enumerate(pattern):
            pen.text((pad + step * (19 + i), y), ch, font=bold if ch in 'KBS' else mono, fill=gk.rgb(tones.get(ch, gk.BONE)))
        meter = rest[:11]
        notes = rest[11:]
        pen.text((pad + step * 35, y), meter, font=mono, fill=gk.rgb(gk.CYAN_SIDE))
        loud = 'KICK BACK' in notes or 'HIT' in notes
        pen.text((pad + step * 46, y), notes, font=bold if loud else mono, fill=gk.rgb(gk.BEAT if loud else gk.MUTED))
    over.save(os.path.join(gk.MEDIA, 'listen.png'), optimize=True)


if __name__ == '__main__':
    main()
