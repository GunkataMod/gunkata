# The Gunkata website

One static page: `index.html`, `style.css`, `site.js` and the pictures in `assets/`. There is no build step. It uses no external fonts, scripts or trackers, and every path in it is relative, so it works from a folder, from the root of a domain, or under a sub-path.

It has not been published. When it is, from the `gunkata` repository with GitHub Pages, its address will be `https://mikecerisano.github.io/gunkata/`. The canonical link, the sitemap and the Open Graph picture in `index.html` use that address; change them there if the address changes.

## Preview it

```sh
python3 -m http.server 8000 --directory site
```

Then open <http://localhost:8000/>. Opening `site/index.html` straight from the folder works too.

## Publish it with GitHub Pages

Either way, the repository has to be public (or on a plan that allows Pages for private repositories).

**From the `site/` folder, with an Actions workflow.** GitHub Pages can serve a branch's root or its `/docs` folder directly, but not a folder called `site`, so this way uses a workflow.

1. Copy `docs/pages-workflow.yml` to `.github/workflows/pages.yml`. It is a sample and has never run.
2. In the repository's Settings, under Pages, set the source to "GitHub Actions".
3. Push to `main`. The workflow uploads `site/` as it is and deploys it.

**By pushing `site/` to a `gh-pages` branch.** No workflow needed.

```sh
git subtree push --prefix site origin gh-pages
```

Then in Settings, under Pages, set the source to "Deploy from a branch", branch `gh-pages`, folder `/ (root)`. Run the same command again after each change to `site/`. `.nojekyll` is there so that GitHub serves the files untouched.

## Change it

- **Text and layout**: edit `index.html` and `style.css` directly.
- **Headings** are the brand's own lettering, drawn as SVG paths, so they cannot be typed. To make one:

  ```sh
  python3 docs/media/src/lettering.py "MAKE YOUR OWN"
  ```

  and paste the `<svg>` it prints inside the heading. The alphabet is A to Z only.
- **Pictures** are made in `docs/media/` by the scripts in `docs/media/src/` (each says at its top how to run it) and copied here by `sh site/sync-assets.sh`. The videos and level pictures are cut from headset recordings by `make_captures.py` (the recordings are not in the repository, and nothing published has sound). The model sheets need the three example levels built in `local-scenes/`.
- The colours, the 45-degree corner cuts and the 1-in-10 lean come from `branding/GUIDE.md`. The red-orange is used for the beat diamonds and nothing else.

## What will not work until the project is public

- "Download for Mac" and "Latest release" go to the repository's latest release. There is none yet.
- The links to the repository, its files and the level library answer "not found" while those are private or unpublished.
- Link previews (Open Graph) read `assets/social-preview.png` from the published address.
