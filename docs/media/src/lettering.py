"""Print a heading in the brand lettering as an inline SVG, for the website or a diagram.

    python3 docs/media/src/lettering.py "HOW IT WORKS"
    python3 docs/media/src/lettering.py "LEVELS" "CHOREOGRAPHED" "TO THE BEAT"     # several lines, left aligned

Letters: A to Z, no digits or punctuation. The picture is 100 units tall per line; size it with CSS height.
"""
import sys

import gk


def svg(rows, label=None, gap=34, beat=False):
    parts, width = [], 0
    for index, row in enumerate(rows):
        d, w = gk.text_path(row)
        width = max(width, w + (70 if beat and index == len(rows) - 1 else 0))
        parts.append('<path transform="translate(0 %d)" d="%s"/>' % (index * (100 + gap), d) if index else '<path d="%s"/>' % d)
        last = w
    height = len(rows) * 100 + (len(rows) - 1) * gap
    if beat:
        cx, cy = last + 44, height - 50
        parts.append('<path class="beat" d="M%g,%g L%g,%g L%g,%g L%g,%gZ"/>' % (cx, cy - 26, cx + 26, cy, cx, cy + 26, cx - 26, cy))
    label = label or ' '.join(rows).capitalize()
    return ('<svg class="lt" viewBox="0 0 %g %d" role="img" aria-label="%s" fill="currentColor" fill-rule="evenodd">%s</svg>'
            % (round(width, 1), height, label, ''.join(parts)))


if __name__ == '__main__':
    print(svg([row.upper() for row in sys.argv[1:]]))
