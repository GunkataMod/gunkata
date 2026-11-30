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

1. **Within a few minutes an automatic check comments on the issue.** It downloads the attached file, checks it exactly as the maintainer would (`share_level.py validate --strict`, against the library as it stands), and writes one comment: whether it passes, each problem in plain words, and what it read from the level (title, song, length, tags, what it needs from the mod kit, the workout, whether it brings its own enemies). The issue gets the label `ready-to-play` or `needs-fixes`.
2. **If it says "needs fixes"**, fix what it lists, make the file again, and edit the issue: remove the old file's line from the **Submission file** box and attach the new file. The check runs again by itself and updates the same comment. A new file always starts again from `needs-fixes` or `ready-to-play`: an earlier result never carries over to a different file.
3. **If it says "ready to play"**, the maintainer plays the level on a headset. This is one person's spare time, so it can take days.
4. The maintainer accepts it: it is added to the library and published, the issue is closed as completed, and the last comment links the level's page. Or the maintainer closes it with the reason (label `rejected`). You can fix it and send it again in a new issue. GitHub emails you each time.

**Updating a level that is already listed.** Send it the same way, from the same GitHub account that submitted the listed level, with the same title (so the same slug) and a higher level version (`pack --level-version 1.1.0`; the app's Submit page has the field). The check says that it would replace the listed level. The same or a lower version is refused. The library records which account submitted each level (by GitHub's account number, so renaming your account does not matter). An update from any other account is labelled `needs-maintainer` instead of `ready-to-play`, and the check says in bold that it would replace a level submitted by someone else: only the maintainer can decide to take it. If yours is a different level that happens to have the same title, give it another title.

Only the maintainer's comments start anything. Typing `/accept` or `/reject` yourself does nothing.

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

Your part is: play it, then comment one line. Two workflows do the rest (`.github/workflows/submission.yml` and `accept.yml`, all their logic in `tools/intake.py`).

1. **Notification.** A submission is an issue labelled `submission` (watch the repository: Watch > All Activity). The Submission workflow comments within minutes. Look at issues labelled `ready-to-play` and `needs-maintainer`; `needs-fixes` ones wait for the submitter. `needs-maintainer` means it passes but would replace a listed level that another account submitted.
2. **Read the intake comment.** It lists what no check can judge for you: the title, description and mapper, the link, whether audio is included and on what licence, whether it brings its own enemies (pack id, enemy set, licence), and whether it would **replace** a listed level (an update, possibly by someone else).
3. **Fetch and play.** `python3 tools/review.py fetch 12` downloads the attachment into `review/12-<slug>/`, unpacks it entry by entry, validates it again, and refuses a file whose sha256 is not the one the intake comment names (the attachment changed after the check). In the Gunkata app (Settings: "Maintainer" on, this repository's `review/` folder chosen), the Maintainer page sends it to the headset as "REVIEW – <title>"; a level with its own enemies has its pack built into your game file first. Play it to the end. Also look at the cover, previews and pack sheet in the fetched folder: the comment cannot show them before acceptance.
4. **Accept or reject, as a comment on the issue.**
   - `fetch` ends by printing the line to paste, for example `/accept 3c5b7d7f550ac9c9` (the first 16 characters of the sha256; at least 12 are needed). The Accept workflow then checks that you have write access, downloads the attachment **again** and checks that its sha256 is the one checked and starts with what you typed, validates it strictly against the library, refuses a same-slug level that is not a higher version, adds it under `levels/` (replacing the older version for an update), stamps the date, rebuilds `index.json` and `index.html` with the pinned tools, validates the whole library, commits as the owner's GitHub no-reply address, pushes `main` and the `levels/` tree to `gh-pages`, comments the link and closes the issue as completed. If anything is wrong it replies with the reason and changes nothing.
   - An update of a listed level from an account other than its recorded submitter (label `needs-maintainer`) is taken only with `/accept 3c5b7d7f550ac9c9 replace`, which `fetch` prints for such a file; a plain `/accept` is refused with a reply. Accepting records the issue's author as the level's submitter, in `submitters.json` at the root of this repository (login and numeric account id; outside `levels/`, so it is not published and the checks and apps never see it). Levels listed before the record existed, and levels accepted by hand with `review.py accept`, have no entry and count as yours.
   - `/reject The link leads to a live version, not the studio recording.` comments the reason, labels the issue `rejected` and closes it as not planned.
   - `/recheck` runs the automatic check again (after a change to the library or the pinned tools, or when a run failed).
   - The command must be the first line of the comment. Wait for the reply to one `/accept` before the next: accepts run one at a time, and GitHub drops all but one waiting run.
5. **Afterwards**, on your computer: `git pull` (the workflow committed to `main`), and, for a new level (not an update), open its rating thread: `python3 tools/review.py rating-thread <slug> --post`. `ratings.json` is refreshed the next time you run `tools/publish_site.sh`.

```sh
python3 tools/review.py fetch 12           # prints the /accept line after a pass
# play it, then comment on the issue:  /accept 3c5b7d7f550ac9c9   or   /reject <reason>
git pull
python3 tools/review.py rating-thread <slug> --post      # a new level only
```

**By hand, as before** (when the workflows are off, or to look before accepting): `python3 tools/review.py accept 12 --dry-run` shows what accepting would add on a scratch copy; `python3 tools/review.py accept 12 [--replace]` adds it under `levels/` and stages it; `tools/publish_site.sh -m "Add <title>"` validates, commits, pushes and publishes; `python3 tools/review.py reject 12 --reason "..." --post` closes the issue.

Things to know:

- `review.py` needs `gh` signed in and `tools/share_level.py` from the Gunkata repository (`--tool`, or `GUNKATA_SHARE_TOOL`, or a checkout beside this one). The workflows and `publish_site.sh` use the tools at the commit pinned as `GUNKATA_REF`; to take a newer version, change that line in `submission.yml`, `accept.yml` and `levels.yml` together (`tests/test_intake.py` checks that they agree).
- The workflows use no artifacts and no cache, so the account's storage quota does not matter to them. The job that opens a stranger's file has a token with no permissions; the steps that hold a token never open it.
- `review/` and `.tools/` are ignored by git. `python3 -m unittest discover -s tests` runs the intake's tests offline (the ones that validate real levels need the pinned tools under `.tools/`, which `publish_site.sh` fetches).
- The `Levels` workflow, which was meant to publish the site, is disabled: it needs Actions artifact storage and the account's quota is full. The Accept workflow publishes `levels/` to `gh-pages` itself, and `publish_site.sh` remains the way to publish by hand and to refresh `ratings.json`.
- To take a level out of the library: `git rm -r levels/<slug>`, then `tools/publish_site.sh -m "Remove <title>"`.
