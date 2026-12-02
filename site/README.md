# The Gunkata website

One static page: `index.html`, `style.css`, `site.js` and the pictures and clips in `assets/`. It uses no external fonts, scripts or trackers (except YouTube's player, and only if the trailer is switched to YouTube), and every path in it is relative, so it works from a folder, from the root of a domain, or under a sub-path. It works without JavaScript; the script adds the trailer's muted autoplay with its sound and pause buttons, the poster wall's one-at-a-time panels, and the copy button.

Its address, once published from the `GunkataMod/gunkata` repository with GitHub Pages, is `https://gunkatamod.github.io/gunkata/`.

## The files

| File | What it is |
|---|---|
| `build.py` | Writes `index.html`, `robots.txt` and `sitemap.xml` from `template.html`. **Its settings block is the one place for the addresses, the version and download links, and the trailer's source.** It also holds the nine levels' data (song, artist, recording link, length, intensity, one line, what makes each distinct, enemies) and the weapons. |
| `template.html` | The page's text and structure. `{{NAME}}` is filled from `build.py`; `{{LT:SOME WORDS}}` becomes a heading in the brand's lettering (A to Z and spaces; `|` starts a new line). |
| `index.html`, `robots.txt`, `sitemap.xml` | Written by `build.py`. Do not edit them by hand. |
| `style.css`, `site.js` | The look, and the small amount of behaviour. |
| `make_media.py` | Makes `assets/posters/`, `assets/stills/`, `assets/clips/` and `assets/trailer-poster.jpg` from the poster masters and the headset recording (none of it carries sound). |
| `sync-assets.sh` | Copies the brand files (favicon, lockup, social preview) from `branding/`. |

`build.py` draws the headings with `docs/media/src/lettering.py` and `gk.py`, which must be in the repository for it to run.

## Build and preview

```sh
python3 site/build.py                                   # writes the page; lists any release placeholder left
python3 site/build.py --preview /tmp/gunkata-site --trailer ~/.gunkata/video/trailer-v3-web.mp4
python3 -m http.server 8000 --directory /tmp/gunkata-site
```

`--preview` copies the built site to a folder outside the repository with the trailer beside it, so the page can be seen as it will be without putting the trailer into the repository. Opening `site/index.html` straight from the folder also works, without the trailer.

Before publishing, `python3 site/build.py --check --trailer FILE` must pass: it fails while the version is the placeholder `X.Y.Z`, or the trailer's source is not there (with `TRAILER = 'file'`, `--trailer` names the file that will be published at `TRAILER_FILE`).

## The trailer

`TRAILER` in `build.py` chooses where it comes from; everything else on the page stays the same.

- `TRAILER = 'file'`: the page plays `TRAILER_FILE` (`assets/gunkata-trailer.mp4`) muted and looping, with Pause and "Turn sound on" buttons, after the rest of the page has loaded. With reduced motion asked for, or Save-Data on, it does not start by itself and shows its own controls. If the file is missing the poster frame stays and the buttons do not appear. **This is the route chosen for 0.4.0, and the trailer is still not in the repository**: it carries the songs, so `.gitignore` keeps `site/assets/gunkata-trailer.mp4` out of every commit on the main branch. The web-sized encode (1280 x 720 H.264 with AAC, `-movflags +faststart`, about 11 MB) is added to the gh-pages tree only, when the site is published. Its poster, `assets/trailer-poster.jpg`, is the trailer's own poster frame, scaled to 1280 x 720.
- `TRAILER = 'youtube'` and `YOUTUBE_ID = '…'`: the page embeds the video through YouTube's IFrame player API (from `youtube-nocookie.com`), muted, looping, without YouTube's controls, with the same two buttons. Without JavaScript the poster frame links to the video on YouTube. A takedown then affects only the video, not the site.

Change the line, run `python3 site/build.py`, and that is all.

## Publish it with GitHub Pages

The release script publishes the tree of `site/` to the `gh-pages` branch (`git commit-tree` of `site/`, force-pushed), so whatever is in `site/` at the release commit is the website. Run `build.py --check` first. Alternatively `docs/pages-workflow.yml` is a sample Actions workflow that uploads `site/` (it has never run). `.nojekyll` is there so that GitHub serves the files untouched.

## Change it

- **Text**: edit `template.html` (or the level and weapon data in `build.py`), then run `build.py`.
- **A level's length and intensity**: measured from its built ZIP with `tools/share_level.py`'s rules (`inspect_level`, `workout_summary`, `intensity_band`); measure again from the release builds.
- **Pictures and clips**: change the frame or the start time in `make_media.py` and run it (`--clips` for the clips).
- **Layout rule**: every video, and every picture inside a layout, sits alone in a `.media` box that sets its size, and the media fills that box absolutely; grid items that hold media are placed by named areas. Browser extensions (video-speed controllers) insert badges beside videos or wrap them, and this keeps them from pushing the layout around. Keep to it.
- The colours, the 45-degree corner cuts and the 1-in-10 lean come from `branding/GUIDE.md`. The red-orange is used for the beat diamonds and nothing else.
