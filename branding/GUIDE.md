# Gunkata brand guide

The mark is the Muzzle G: an octagonal cyan G whose bar and spur are a bone-white pistol aimed at a red-orange diamond, the beat. `final-sheet.png` shows everything on one page.

All of it has been checked in desktop renders only. The rebuilt macOS app carries the new `.icns`, but nobody has yet looked at it in a Dock, a Windows taskbar or an installer window.

## Colours

| Name | Hex | Used for |
| --- | --- | --- |
| Cyan | `#2BE4FF` | Lit facet: the top arm and upper-left cut. The brand colour |
| Cyan side | `#14B4DA` | The G's left side |
| Cyan shadow | `#0C86AA` | Lower-left cut and bottom arm |
| Beat | `#FF5A24` | The diamond. Nothing else |
| Bone | `#F3F7FA` | Pistol slide, and the wordmark on dark |
| Bone shade | `#C5D0DA` | Pistol grip |
| Tile | `#1A1F2B` to `#07080C`, top to bottom | Icon tile. The small masters use flat `#12161F` |
| Ink | `#0B0D12` | Dark backgrounds, and the wordmark and pistol on light |
| Paper | `#F4F5F1` | Light backgrounds |
| Cyan on light | `#00A3C9`, `#0088AB`, `#006D8C` | The three facets on light backgrounds |
| Beat on light | `#F0420C` | The diamond on light backgrounds |

The red-orange colourway is secondary. It swaps the two neons: facets `#FF6A36`, `#EE4614`, `#B92D08`, diamond `#2BE4FF`. Use it for one-off pieces such as an event graphic, not for the app icon.

The light comes from 11 o'clock in every version: lit above, mid on the left, shadow below.

## Construction

- The mark is 560 units tall. The G's stroke is 120 everywhere, and its corner cuts are 45 degrees.
- All right-hand ends lean on one line (1 in 10).
- In the lockup the wordmark's cap height is the G's counter: the top of the letters sits on the underside of the G's top arm and their baseline on the top of its bottom arm. The gap between mark and wordmark is one stroke.
- The wordmark is seven custom capitals: stem 18 on a cap height of 100, corner cut 20. KA, AT and TA are kerned.
- On the icon tile the mark is placed by visual weight, halfway between its box centre and its weighted centre, which puts it slightly up and left.

## Clear space and minimum sizes

- Keep one stroke width of the G (about a fifth of the mark's height) clear on every side of the mark or lockup. The lockup SVGs include a third of that as padding, so add more.
- Full-colour mark without tile: 24 px high or more. Below that use the icon masters.
- Lockup: 120 px wide or more on screen, 30 mm in print.
- One-colour mark: 16 px high or more.
- App icon: at 16, 24 and 32 px use only the small masters. Do not scale `icon.svg` down to those sizes.

## Which file to use

Vector sources are in `logo/`, rendered files in `build/`.

| Need | File |
| --- | --- |
| App icon, any size from 48 px | `logo/icon.svg`, `build/png/icon-48.png` to `icon-1024.png` |
| App icon at 16, 24, 32 px | `logo/small/icon-16.svg`, `icon-24.svg`, `icon-32.svg`, `build/png/icon-16.png`, `icon-24.png`, `icon-32.png` |
| macOS, Windows | `build/icon.icns`, `build/icon.ico` |
| Linux | `build/linux/hicolor/<size>/apps/gunkata.png` |
| Tauri icon folder | `build/tauri/` (copied to `app/src-tauri/icons/` by `install_app.sh`) |
| Web page | `build/favicon/favicon.ico`, `favicon-32.png`, `favicon.svg` |
| Logo on a dark background | `logo/lockup.svg`, `build/lockup.png` |
| Logo on a light background | `logo/lockup-light.svg`, `build/lockup-light.png` |
| Mark alone, dark or light background | `logo/mark.svg`, `logo/mark-light.svg` |
| One colour (print, engraving, watermark) | `logo/mark-white.svg`, `mark-black.svg`, `lockup-white.svg`, `lockup-black.svg` |
| Wordmark alone | `logo/wordmark-white.svg`, `wordmark-black.svg` |
| Red-orange alternate | `logo/icon-orange.svg`, `mark-orange.svg`, `mark-orange-light.svg`, `lockup-orange.svg` |
| README banner | `build/readme-banner.png` (2560 x 640, show it at 1280 wide), `logo/banner.svg` |
| GitHub social preview | `build/social-preview.png` (1280 x 640) |

To use the banner in the repository README:

```html
<img src="branding/build/readme-banner.png" alt="Gunkata: levels choreographed to the beat" width="1280">
```

The social preview is uploaded by hand in the repository's settings on GitHub.

The figure on the banner is the two-pistol figure from concept B. It is an illustration and never stands in for the mark.

## Do not

- Recolour the facets, the pistol or the diamond, or mix the two colourways.
- Put the full-colour mark for dark backgrounds on a light one, or the reverse. On a busy photograph use the icon with its tile, or a one-colour version.
- Rotate, flip, stretch, outline or add a shadow or glow. The glow belongs to the icon tile only.
- Move or drop the diamond. It is the beat, and without it the pistol stops reading.
- Set the name in another typeface next to the mark, or respace the wordmark's letters.
- Rebuild the lockup with a different size or gap.
- Add realistic gun detail. The pistol is two blocks and a web.
- Use the game's name or artwork with the mark.

## Regenerate

```sh
python3 branding/build_brand.py     # geometry and colours -> branding/logo/*.svg
python3 branding/make_icons.py      # -> branding/build/
python3 branding/final_sheet.py     # -> branding/final-sheet.png
sh branding/install_app.sh          # icons and in-app artwork -> app/
```

Change the geometry in `build_brand.py`: the constants above `mark_pieces()` for the mark, `SMALL` for the three pixel masters, `glyphs()` and `KERN` for the lettering. `make_icons.py` and `final_sheet.py` need `rsvg-convert` (`brew install librsvg`); the sheet also needs Pillow, and the `.icns` needs `iconutil`, which only macOS has. `build_concepts.py` and `concepts/` are the four original concepts and stay as a record; the banner takes its figure from there.
