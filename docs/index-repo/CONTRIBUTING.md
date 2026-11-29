# How levels get into the index

Every level here was sent to the maintainer, checked, and played on a headset before it was added. Nothing is added automatically, and levels do not come in through pull requests.

## Send a level

The easy way is the Gunkata app:

1. Build your level and play it in your headset to the end.
2. Open the app's **Submit a level** page and pick the built level (.zip).
3. Give the link to the exact recording you charted to, the title, artist, your mapper name, a description and tags.
4. The app packs the level without its audio, checks it, and tells you in plain words what to fix.
5. It writes one file, `<slug>.gunkata-submission.zip`, and opens a filled-in issue form here. Attach the file to the issue and send it.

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

1. A check runs on the attached file and comments what it found. (The workflow that does this is a sample that has not run yet; until it does, the maintainer runs the same check.)
2. The maintainer downloads the level and plays it on their own headset.
3. It is accepted and appears in the index, or it is closed with the reason. You can fix it and send it again.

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

```sh
python3 tools/review.py list                      # open submissions
python3 tools/review.py fetch 12                  # download into review/12-<slug>/ and validate
#   play it: Gunkata app > Settings > Maintainer, review folder = this repository's review/ folder,
#   then the Maintainer page sends it to the headset as "REVIEW – <title>"
python3 tools/review.py accept 12                 # copy under levels/, stamp the date, rebuild the index, stage
python3 tools/review.py reject 12 --reason "..."  # prints the closing command; --post runs it
```

`accept` stages the change and prints the commit, push, close and rating-thread commands. It runs none of them. `review.py` needs `gh` signed in and `tools/share_level.py` from the Gunkata repository (`--tool`, or `GUNKATA_SHARE_TOOL`, or a checkout beside this one). `review/` is ignored by git.

Before accepting, also look at what no check can see: that the title, description, cover and previews are fit to publish, that the song and artist are right, and that the level is a deliberate mod-kit level (the checks refuse a stock-game one, `stock_level`).
