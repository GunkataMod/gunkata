"""Fonts for posters, found on this computer when a poster is made.

No font files are kept in the repository. A poster names the faces it wants by file name, best first; the first
one found is used. The faces the recipes name are free fonts under the SIL Open Font License (Google Fonts:
Abril Fatface, Barlow Condensed, Bebas Neue, Bowlby One SC, Cinzel, Dancing Script, Jost, Noto Sans JP, Orbitron,
Playfair Display, Source Code Pro, Xolonium, Oswald, Anton). Install them (on macOS into ~/Library/Fonts) to
reproduce a poster exactly. One recipe also asks for a font that ships with macOS (Futura) and falls back to Jost.

Where fonts are looked for, in order: every folder in the environment variable GUNKATA_FONTS (separated by the
system's path separator), then ~/Library/Fonts, /Library/Fonts, /System/Library/Fonts/Supplemental,
/System/Library/Fonts, ~/.local/share/fonts, ~/.fonts, /usr/local/share/fonts, /usr/share/fonts and the Windows
Fonts folders, each searched recursively.

When none of the named faces is found, Pillow's own scalable default face is used, and a note says so: the poster
is still made, its lettering is plain.

A name may end in `#N` to pick face N of a collection (`Futura.ttc#4`).
"""
import os
from pathlib import Path

FOLDERS = (
    Path.home() / 'Library/Fonts', Path('/Library/Fonts'), Path('/System/Library/Fonts/Supplemental'),
    Path('/System/Library/Fonts'), Path.home() / '.local/share/fonts', Path.home() / '.fonts',
    Path('/usr/local/share/fonts'), Path('/usr/share/fonts'),
    Path(os.environ.get('WINDIR', 'C:/Windows')) / 'Fonts',
    Path(os.environ.get('LOCALAPPDATA', str(Path.home() / 'AppData/Local'))) / 'Microsoft/Windows/Fonts',
)

# What each lettering role asks for, best first. Every name here but Futura is an OFL font.
ROLES = {
    'billing': ('BebasNeue-Regular.ttf', 'Oswald-Medium.ttf', 'Anton-Regular.ttf', 'BarlowCondensed-SemiBold.ttf'),
    'artist': ('BarlowCondensed-SemiBold.ttf', 'BarlowCondensed-Medium.ttf', 'Oswald-Medium.ttf', 'BebasNeue-Regular.ttf'),
    'tall': ('BarlowCondensed-Medium.ttf', 'BarlowCondensed-SemiBold.ttf', 'Oswald-Medium.ttf', 'BebasNeue-Regular.ttf'),
    'heavy': ('BowlbyOneSC-Regular.ttf', 'Anton-Regular.ttf', 'BebasNeue-Regular.ttf'),
    'tech': ('Orbitron-Black.ttf', 'Xolonium-Bold.ttf', 'Orbitron-Bold.ttf'),
    'tech-light': ('Orbitron-Bold.ttf', 'Xolonium-Regular.ttf', 'BarlowCondensed-SemiBold.ttf'),
    'sci': ('Xolonium-Bold.ttf', 'Orbitron-Black.ttf'),
    'gothic': ('Cinzel-Black.ttf', 'Cinzel-Bold.ttf', 'PlayfairDisplay-Bold.ttf'),
    'gothic-light': ('Cinzel-Bold.ttf', 'Cinzel-Regular.ttf', 'PlayfairDisplay-Bold.ttf'),
    'didone': ('AbrilFatface-Regular.ttf', 'PlayfairDisplay-Black.ttf', 'PlayfairDisplay-Bold.ttf'),
    'serif-italic': ('PlayfairDisplay-BlackItalic.ttf', 'PlayfairDisplay-BoldItalic.ttf', 'AbrilFatface-Regular.ttf'),
    'serif': ('PlayfairDisplay-Bold.ttf', 'Cinzel-Bold.ttf', 'AbrilFatface-Regular.ttf'),
    'script': ('DancingScript-Bold.ttf', 'DancingScript-Regular.ttf', 'PlayfairDisplay-BlackItalic.ttf'),
    'mono': ('SourceCodePro-Black.ttf', 'SourceCodePro-Bold.ttf', 'Orbitron-Black.ttf'),
    'mono-light': ('SourceCodePro-Medium.ttf', 'SourceCodePro-Regular.ttf'),
    'deco': ('Futura.ttc#4', 'Jost-Bold.ttf', 'Jost-SemiBold.ttf', 'BarlowCondensed-SemiBold.ttf'),
    'deco-light': ('Futura.ttc#3', 'Jost-Medium.ttf', 'Jost-Regular.ttf', 'BarlowCondensed-Medium.ttf'),
    'japanese': ('NotoSansJP-Bold.otf', 'NotoSansJP-Bold.ttf', 'NotoSansCJKjp-Bold.otf', 'NotoSansCJK-Bold.ttc'),
}

_INDEX = None
NOTES = []          # what each request resolved to, for the tool to print


def _folders():
    extra = [Path(p) for p in os.environ.get('GUNKATA_FONTS', '').split(os.pathsep) if p]
    return extra + list(FOLDERS)


def _index():
    """file name (case-folded) -> first path found."""
    global _INDEX
    if _INDEX is None:
        _INDEX = {}
        for folder in _folders():
            if not folder.is_dir():
                continue
            for root, _, files in os.walk(folder):
                for name in files:
                    if name.lower().endswith(('.ttf', '.otf', '.ttc')):
                        _INDEX.setdefault(name.casefold(), Path(root) / name)
    return _INDEX


def reset():
    """Forget what was found (after GUNKATA_FONTS changes)."""
    global _INDEX
    _INDEX = None
    NOTES.clear()


class Face:
    """A font face: a file and a face index, or Pillow's default when `path` is None."""

    def __init__(self, path, index=0, asked=()):
        self.path, self.index, self.asked = path, index, tuple(asked)

    def truetype(self, size):
        from PIL import ImageFont
        size = max(1, int(size))
        if self.path is None:
            return ImageFont.load_default(size=size)
        return ImageFont.truetype(str(self.path), size, index=self.index)

    def __repr__(self):
        return f'Face({self.path}, {self.index})' if self.path else 'Face(Pillow default)'


def face(*names):
    """The first of `names` (file names, or role names from ROLES) found on this computer."""
    asked = []
    for name in names:
        asked += list(ROLES.get(name, (name,)))
    found = _index()
    for name in asked:
        file, _, index = name.partition('#')
        path = Path(file)
        if path.is_absolute() and path.exists():
            hit = path
        else:
            hit = found.get(file.casefold())
        if hit is not None:
            if name != asked[0]:
                NOTES.append(f'font: {asked[0]} not found, using {hit.name}')
            return Face(hit, int(index or 0), asked)
    NOTES.append(f'font: none of {", ".join(asked)} found, using Pillow\'s default face')
    return Face(None, 0, asked)


def as_face(spec):
    """A Face from a Face, a role, a file name or a list of them."""
    if isinstance(spec, Face):
        return spec
    if isinstance(spec, (list, tuple)):
        return face(*spec)
    return face(str(spec))
