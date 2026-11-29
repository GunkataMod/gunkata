# How levels get into the index

Every level here was sent to the maintainer, checked, and played on a headset before it was added. Nothing is added automatically, and levels do not come in through pull requests.

## Send a level

The easy way is the Gunkata app:

1. Build your level and play it in your headset to the end.
2. Open the app's **Submit a level** page and pick the built level (.zip).
3. Give the link to the exact recording you charted to, the title, artist, your mapper name, a description and tags.
4. The app packs the level without its audio, checks it, and tells you in plain words what to fix.
5. It writes one file, `<slug>.gunkata-submission.zip`, to your Downloads folder, and opens a filled-in issue form here ("Open submission page"). You need a free GitHub account, signed in in your browser.
6. Attach the file: press "Show the file" in the app and drag the file from your Downloads folder into the form's **Submission file** box, or click the bar under that box ("Paste, drop, or click to add files") and choose it. Wait until a line ending in `.gunkata-submission.zip)` appears in the box. GitHub takes ZIP files up to 25 MB; a level without audio is well under 1 MB.
7. Check the **Audio** answer, tick the four boxes and press **Create**.

A level can bring its own enemies: they are in the submission file as an asset pack (plain data, checked like the level), and the app adds them to a player's game when the level is installed. Only a level that needs something a pack cannot express (a new mechanism, player guns, sounds) also needs a pull request on the Gunkata repository; put its link in the submission, and the level is added after that kit change is released. The form has a **Kit pull request link** field for it.

Submissions are reviewed by hand: each one is played before it is accepted. This can take up to five days. You will get a reply on your submission either way.

By hand, with the Gunkata repository:

```sh
python3 tools/share_level.py pack "local-scenes/Name.zip" out/ --index --source-url "https://..." --song-title "Song" --artist "Artist"
python3 tools/share_level.py validate --strict out/<slug>
(cd out && zip -r <slug>.gunkata-submission.zip <slug>)
```

Then open a **Level submission** issue here and attach the ZIP. The ZIP holds one folder, named by the slug, with the files `pack` wrote and nothing else.

## What a level needs

- **It is a Gunkata (mod-kit) level.** It uses something the mod kit adds to the game: its enemies, colours or hidden obstacles. Build it without `--stock`. A stock-game remix is refused (`stock_level`): players can already make and share those with the game's own tools.
- **It passes every check** of `share_level.py validate --strict`. The checks are listed in docs/sharing.md of the Gunkata repository.
- **A link to the exact recording.** An https link where the recording the level was charted to can be found. Players' copies are matched against the level's fingerprint, so a different edit or master will not install.
- **You have played it** in a headset, to the end.
- **No game data.** The level names the game's enemy sequences and carries none. `pack` writes it that way.
- **No audio, unless you may share it.** A level carries its audio only when you declare the right to share it:
  - the licence is one of: `own work`, `permission`, `CC0-1.0`, `CC-BY-3.0`, `CC-BY-4.0`, `CC-BY-SA-3.0`, `CC-BY-SA-4.0`, `CC-BY-NC-3.0`, `CC-BY-NC-4.0`, `CC-BY-NC-SA-3.0`, `CC-BY-NC-SA-4.0`;
  - you say in a sentence why you may share it (who made it, or who gave permission);
  - the file is Ogg Vorbis, Ogg Opus or MP3, at most 192 kbit/s and 12 MiB, and as long as the level.
  Every other level travels without audio, and players get the song from the link.
- **A cover and at least one preview image** that are yours to share.

## What happens next

Submissions are reviewed by hand: each one is played before it is accepted. This can take up to five days. You will get a reply on your submission either way.

1. Within a minute or two a check runs on the attached file and comments on the issue what it found. If it names problems, fix them, make the file again, and edit the issue to attach the new file: the check runs again.
2. The maintainer downloads the level and plays it on their own headset. This is one person's spare time, so it can take days.
3. It is accepted and appears in the library (the issue is closed with "Accepted"), or it is closed with the reason. You can fix it and send it again in a new issue. GitHub emails you each time.

## Why a level is turned down

- It fails a check.
- The link is dead, or is not the recording the level was charted to.
- It includes audio without a right to share it, or anything taken from the game.
- The chart cannot be read or is unfair: enemies hidden behind scenery, obstacles you cannot see coming, no way through.
- It does not load, or breaks part-way, in the headset.
- Offensive content in the level, its text or its images.
- It duplicates a level that is already here without improving on it.

## Rating a level

Each level has a rating thread: an issue labelled `level-rating`. The app's **Rate this level** button opens it. Add a comment with a line like

```text
Rating: 4
```

from 1 to 5. Your latest rating counts. The index collects the ratings into `ratings.json` a few times a day; the app shows the average and the count.

## For the maintainer

The routine, start to finish. It was rehearsed end to end on 2026-11-29 with a test submission (issue #1).

1. **Notification.** A submission is an issue labelled `submission`; GitHub emails you when one is opened (watch the repository: Watch > All Activity). The `Submission` workflow has usually commented by the time you look: either the file passes every check, or the list of problems the submitter has to fix. Nothing needs doing for one that fails until they attach a new file.
2. **List.** `python3 tools/review.py list` shows the open submissions, and which ones you have fetched.
3. **Fetch.** `python3 tools/review.py fetch 12` downloads the attachment into `review/12-<slug>/`, unpacks it entry by entry and runs `validate --strict` on it, against the library as it stands. A level that brings an asset pack (its own enemies) has the pack checked by the mod kit's reader and listed: id, author, enemy sets, triangles, size and the preview sheet to look at. A pack whose id or enemy-set name another pack in the library holds is refused (`pack_collision`). If the download fails, download the file in the browser and pass it with `--file`.
4. **Playtest.** Gunkata app > Settings: turn on "Maintainer" and choose this repository's `review/` folder as the review folder. The Maintainer page then lists the fetched submission, shows its packs with their preview and figures, and sends it to the headset as "REVIEW – <title>" (you supply the song as for any level). For a level with its own enemies the app first builds your game file again with the pack in it. Play it to the end. Also look at what no check can see: that the title, description, cover and previews are fit to publish, that the song, artist and link are right, that it is a deliberate mod-kit level, and that it does not duplicate a level that is already here.
5. **Accept or reject.**
   - `python3 tools/review.py accept 12 --dry-run` shows exactly what accepting would add (the files, the index entry, the level count) on a scratch copy and changes nothing.
   - `python3 tools/review.py accept 12` copies the level under `levels/`, stamps the date, rebuilds the index and stages the change. It commits nothing and prints the next commands. `--replace` is for a new version of a level that is already listed.
   - `python3 tools/review.py reject 12 --reason "..."` prints the command that closes the issue as "not planned" with your reason; add `--post` to run it. A posted reject also removes the fetched copy from `review/`.
6. **Publish.** `tools/publish_site.sh -m "Add <title>"` fetches the pinned Gunkata tools, rebuilds `index.json`, `index.html` and `ratings.json`, validates every level strictly, commits, pushes `main`, pushes the `levels/` tree to the `gh-pages` branch (which GitHub Pages serves) and waits until the public `index.json` is the new one. `-n` is a dry run. Then run the two commands `accept` printed: close the issue with "Accepted", and open the level's rating thread.

```sh
python3 tools/review.py list
python3 tools/review.py fetch 12
python3 tools/review.py accept 12 --dry-run
python3 tools/review.py accept 12                 # or: reject 12 --reason "..." --post
tools/publish_site.sh -m "Add Song - Stage"
```

Things to know:

- `review.py` needs `gh` signed in and `tools/share_level.py` from the Gunkata repository (`--tool`, or `GUNKATA_SHARE_TOOL`, or a checkout beside this one). `publish_site.sh` uses the tools at the commit pinned as `GUNKATA_REF` in `.github/workflows/submission.yml` (kept under `.tools/`), the same version the automatic check uses. To take a newer version of the tools, change that line in both workflow files.
- `review/` and `.tools/` are ignored by git.
- The `Levels` workflow, which was meant to publish the site, is disabled: it needs Actions artifact storage and the account's quota is full. `publish_site.sh` replaces it, so the site only changes when you run it. Ratings are collected at the same moment: run it with no change to refresh `ratings.json`.
- To take a level out of the library: `git rm -r levels/<slug>`, then `tools/publish_site.sh -m "Remove <title>"`.
