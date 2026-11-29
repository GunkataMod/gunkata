# Gunkata branding concepts

**Concept A was chosen and refined.** The identity in use is in `logo/` and `build/`, described in `GUIDE.md` and shown in `final-sheet.png`. The rest of this page is the record of the four concepts; `make_icons.py` now builds from `logo/`, not from a concept folder.

Four logo and app-icon concepts. Everything is drawn as polygons, the wordmark letters included, so the SVGs carry no fonts and no external files. `contact-sheet.png` shows them side by side on dark and on light.

These are desktop renders only. Nothing has been checked in a real Dock, taskbar or installer window.

## Files

| Path | What it is |
| --- | --- |
| `contact-sheet.png` | Every concept: icon, alternate colourway, 128/32/16 px at actual size, 32 and 16 px enlarged 8x, one-colour mark, lockup |
| `concepts/<name>/icon.svg` | App icon on the macOS tile (1024 canvas, 824 tile), preferred colourway |
| `concepts/<name>/icon-alt.svg` | The same icon in the other candidate colour |
| `concepts/<name>/lockup.svg`, `lockup-light.svg` | Mark and GUNKATA wordmark for dark and for light backgrounds, transparent |
| `concepts/<name>/mono-white.svg`, `mono-black.svg` | One-colour mark, transparent |
| `concepts/<name>/lockup-mono-*.svg` | One-colour lockup |
| `concepts/<name>/*.png` | Renders: `icon-1024/128/32/16.png`, `icon-alt-1024.png`, `lockup.png` (on dark), `lockup-light.png` |
| `build_concepts.py` | Source of all the above. Edit the geometry there and rerun |

```sh
python3 branding/build_concepts.py
```

It needs `rsvg-convert` (`brew install librsvg`). The contact sheet needs Pillow.

## Shared system

- **Tile:** near-black gradient with a low fog of the primary colour, like the game's coloured haze. The shape is a superellipse on Apple's 824-in-1024 grid.
- **Colour:** one neon primary in three flat tones for the facets, bone white for the pistol parts, and the other neon as a single beat accent. Cyan is `#2BE4FF`, red-orange is `#FF5A24`. Light backgrounds use `#00A3C9` and `#F0420C`.
- **Wordmark:** seven custom capitals on a 100-unit cap height with an 18-unit stem and 45-degree chamfers, the same corner the G mark uses. KA, AT and TA are kerned.

## Concepts

### A. Muzzle G (cyan)

An octagonal G. The bar and spur are a separate bone-white pistol aimed into the counter, and the red-orange diamond in front of the muzzle is the shot on the beat. It is a letter first and a pistol second, which keeps it away from a realistic gun. The slanted gap between the C and the grip is the only detail that needs resolution, and the G survives without it.

### B. Kata Stance (red-orange)

A lunging figure in about fifteen flat facets, one pistol levelled and one raised. It is the only concept that shows a body moving, which is what the name means. It is the most characterful mark at 128 px and above.

### C. Waveform Pistol (cyan)

Level-meter bars hang from one line. The two long bars are the grip, the next is the trigger guard, the short ones are the barrel, and the diamond is the shot. The forward lean gives it motion.

### D. Dodge Shot (cyan)

Two chevrons for dodge left and dodge right around a diamond for the shot. It has no gun in it, and it also reads as code brackets, which suits a builder and mod kit.

### Dropped

A K monogram with a beat bar for the stem and a tilted pistol for the arms. It rendered as a clean K, but nobody would see the pistol, and K is the wrong initial for the project.

## Ranking

1. **A, Muzzle G.** The only mark that carries the name, the gun and the beat together, and it is still a G at 16 px. Works in both colourways and in one colour.
2. **D, Dodge Shot.** The best small-size and one-colour performer and the safest for store review. It is ranked second because bracket-and-dot marks are common, so it is the least ownable.
3. **B, Kata Stance.** The most memorable at large sizes and the best fit for a splash screen or README banner. It turns into a blob at 16 px, and the limbs are thin in one colour.
4. **C, Waveform Pistol.** A good idea that reads as stripes before it reads as a pistol or a waveform. It sits high and wide on the tile, and the bars merge at 16 px.

A sensible pairing is A for the icon and B as an illustration.

## What to refine next on A

- Draw a separate 16 px and 32 px master: drop the facets and the slanted gap, thicken the stroke, and snap the diamond to whole pixels. The current small sizes are the 1024 art scaled down.
- Test the pistol's read on people who have not been told what it is. If it is missed, try a deeper trigger-guard notch or a small front sight before adding any detail.
- The mark is heavier at lower right than upper left. Try moving it 6 to 10 px up and left on the tile, or lightening the grip tone.
- Decide the primary colour. Cyan is shown; the red-orange alternate is stronger on a light Dock but closer to an alert colour.
- Check the wordmark's G against the mark's G in the lockup. They share the chamfer but not the proportions, and the lockup might be better with the mark standing in for the first letter.
- Check the tile against the current macOS and Windows icon templates, and test the real `.icns` and `.ico` in a Dock, a taskbar and the installer.
