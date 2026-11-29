# Gunkata level index API

Version 1. The machine-readable contract is `openapi.json` beside this file; a test (`test/contract.test.js`) keeps it and the routes in step. This file explains the flows the desktop app implements. `docs/server.md` covers running and deploying the server.

## Ground rules

- **Start from the config document.** The app has one address built in: `<server>/config.json`. Everything else comes from that document's `api_base`. Fetch it at start with a short timeout (3 s). If it cannot be fetched, or anything below fails, the app carries on without ratings, counts and submissions: the library itself is the static index (`docs/sharing.md`), which does not depend on this server.
- **JSON in, JSON out**, UTF-8. Times are seconds since 1970, UTC.
- **Errors** are `{"error": {"code": "...", "message": "..."}}` with a fitting status. Act on `code`; show `message`. Some errors add fields: `problems` (a list of `{code, message}`), `retry_after` and `limit` (on 429, with a `Retry-After` header), `max_bytes` (on 413).
- **Installation id.** On first run the app makes a random id of 22 to 64 characters from `A-Z a-z 0-9 - _` (16 random bytes as base64url is 22 characters) and keeps it in its settings. It sends it as the `X-Gunkata-Install` header where the tables below say so. The server stores only a keyed hash of it. It is not a secret and not an account: it only makes "one rating per installation" and "one counted download per day" possible.
- **Text is text.** Titles, descriptions, reviews, reasons and the message of the day are plain text that other people wrote. Show them escaped; never as markup.
- **Caching.** Public reads carry `Cache-Control` with `s-maxage=60`, so a change (a new rating, a kill switch) can take up to a minute to show in `config`, `levels` and `stats`. Answers that depend on the caller are `no-store`.
- **Redirects.** In the hybrid layout downloads and files answer `302` to the static site. Follow redirects, then check the level pack against `level_sha256`.

## The config document

`GET /config.json` (also `GET {api_base}/config`):

```json
{
 "schema": 1,
 "api_base": "https://levels.example.org/v1",
 "index_version": 12,
 "min_app_version": "0.4.0",
 "motd": "",
 "library": {"mode": "static", "static_index_url": "https://OWNER.github.io/gunkata-levels/index.json", "web": "https://levels.example.org"},
 "features": {"ratings": true, "reviews": true, "submissions": true, "cleared_audio": false},
 "limits": {"submission_bytes": 4000000, "review_chars": 500, "audio_bytes": 0}
}
```

| Field | What the app does with it |
|---|---|
| `api_base` | Prefix for every route below. A later server at another address only needs the old one to serve a config document that points to it. |
| `index_version` | Goes up when the list of levels changes. Refetch the index when it differs from the one last seen. |
| `min_app_version` | When the app is older, say an update is needed for the online features. |
| `motd` | Show when not empty. |
| `library.mode` | `static`: read the list of levels and the files from `static_index_url` and its site, and lay `GET /stats` over it. `store`: read them from `GET /levels`. |
| `features` | Hide rating stars, the review box or the submit button when its flag is false. The server enforces the same flags. |
| `limits` | Check a submission's size before sending it. |

## Browsing

| Route | Use |
|---|---|
| `GET /levels?q=&tag=&modkit=yes\|no&sort=&order=&limit=&offset=` | The list. `sort` is `added` (default), `title`, `rating`, `downloads`, `duration`, `tempo` or `intensity`. `rating` sorts by a damped mean, so one 5-star vote does not top the list. Up to 100 per page; `total` says how many match. |
| `GET /levels/{slug}` | One level. |
| `GET /stats` | `{"levels": {"<slug>": {"rating": {"average", "count"}, "downloads"}}}` for every listed level. One small request that the app lays over the static index. |
| `GET /levels/{slug}/reviews` | Approved reviews: `{body, stars, created_at}`. |
| `GET /levels/{slug}/download` | The level pack. Send `X-Gunkata-Install` so the download is counted once per installation and day. |
| `GET /levels/{slug}/files/{name}` | `manifest.json`, `cover.png`, `preview-N.png`. |

A level:

```json
{
 "slug": "genesis-hotel-after-hours-v23", "title": "Genesis - Hotel After Hours v23", "description": "…",
 "song": {"title": "Genesis", "artist": "Justice"}, "mapper": "Gunkata",
 "duration_seconds": 235.0093, "tempo_bpm": 117, "tags": ["hotel", "heist"],
 "requires": [], "requires_modkit": false, "modkit_game_version": null, "difficulties": ["Normal"],
 "workout": {"squats_per_minute": 1.5, "leans_per_minute": 5.9, "strikes_per_minute": 21.4, "intensity": 30.3},
 "source": {"kind": "link", "url": "https://…"}, "audio_included": false, "added": "2026-11-29",
 "level_bytes": 257764, "level_sha256": "7e82…d389",
 "rating": {"average": 4.25, "count": 8}, "downloads": 131,
 "urls": {"download": "…/v1/levels/genesis-hotel-after-hours-v23/download", "manifest": "…", "cover": "…", "previews": ["…"], "page": "…"}
}
```

Use the addresses in `urls` as they are. `download` always goes through this server, so that it can be counted; the others point straight at wherever the files live.

## Rating and reviewing

| Route | Body | Answer |
|---|---|---|
| `PUT /levels/{slug}/rating` + `X-Gunkata-Install` | `{"stars": 1..5, "review": "optional, ≤500 characters"}` | `{"rating": {"stars"}, "review": null \| {"status": "pending" \| "disabled"}, "level": {"rating": {"average", "count"}}}` |
| `GET /levels/{slug}/rating` + `X-Gunkata-Install` | | The installation's own `rating` and `review` (`{body, status}`), or nulls. |
| `DELETE /levels/{slug}/rating` + `X-Gunkata-Install` | | `{"removed": true\|false, "level": {…}}`. Removes the review too. |

Sending a rating again replaces it. A review is not shown to anyone until the maintainer approves it, and changing an approved review sends it back to moderation. Keep the user's own ratings in the app's settings as well, so the library can show them without a request per level.

## Submitting a level

The app packs the level (`share_level.py pack`, or its own port), then zips **the files of the packed folder, flat**, into one ZIP:

```text
manifest.json  level.gunkata.zip  cover.png  preview-1.png  [preview-2.png …]
```

1. `POST /submissions` with `Content-Type: application/zip`, a `Content-Length`, `X-Gunkata-Install`, and the ZIP as the body (at most `limits.submission_bytes`).
2. `201` gives `{"id", "status": "pending", "status_token", "status_url", "slug"}`. **Store `id` and `status_token`**: the token is shown once and is the only way to follow the submission.
3. `422 invalid_submission` gives `problems`, every one found, with the codes of `share_level.py validate` (`docs/sharing.md` lists them). Nothing was stored; fix and send again.
4. `GET /submissions/{id}` with `Authorization: Bearer <status_token>` gives `{"submission": {"status": "pending" | "accepted" | "rejected" | "withdrawn", "reason", "published", …}}`. Poll it when the app starts, not on a timer.
5. `DELETE /submissions/{id}` with the same header withdraws a pending submission.

Other answers worth handling: `409 duplicate_submission` (these exact files are already waiting), `413 too_large`, `429 rate_limited`, `503 uploads_disabled` (the maintainer has paused submissions) and `503 queue_full`.

A submission is visible to nobody but the maintainer until it is accepted. A manifest must name its source recording (`source`), and must not declare audio unless `features.cleared_audio` is true.

### Cleared audio (only when `features.cleared_audio` is true)

A manifest with `audio.included: true`, a licence and a statement is accepted, and the answer to step 1 carries `"audio": {"state": "awaited", "file": "audio.ogg"}`. Then, with the status token:

1. `POST /submissions/{id}/audio-upload` says where the file goes: `{"upload": {"kind": "put", "url", "content_type", "max_bytes"}}` (send it with `PUT` to `url`), or `{"upload": {"kind": "vercel-blob", "pathname", "client_token"}, "then": "…/audio/complete"}` (send it straight to the file store with that token, then `POST` to `then`).
2. The server checks the file: Ogg Vorbis, Ogg Opus or MP3 from first byte to last, at most 12 MiB and 192 kbit/s, as long as the manifest says, and the exact file `files.audio_sha256` names. `422 invalid_audio` lists what failed.

The maintainer cannot accept the submission until the audio has arrived and passed.

## Maintainer review

Every route under `/maintainer` needs `Authorization: Bearer <maintainer token>`. The desktop app's Maintainer page asks for the token once and keeps it in the system keychain. Ten wrong tokens from one address lock that address out for fifteen minutes.

| Route | Use |
|---|---|
| `GET /maintainer/submissions?status=pending` | The queue. Each entry has `summary` (title, song, mapper, source link, counts, whether it replaces a listed level) and `files`. |
| `GET /maintainer/submissions/{id}/bundle` | The packed folder as one ZIP, for a playtest: unpack it into a folder named after the slug and install from that folder as from any library folder. |
| `GET /maintainer/submissions/{id}/files/{name}` | One file, e.g. the cover, or the audio when one was sent. |
| `POST /maintainer/submissions/{id}/accept` | Publish. `{"listed": true}` when this server holds the files; `false` in the hybrid layout, where `submission.published` is the pull request that adds the level to the index repository. |
| `POST /maintainer/submissions/{id}/reject` | Body `{"reason": "…"}`, which the submitter will read. The files are deleted. |
| `GET /maintainer/reviews?status=pending`, `POST /maintainer/reviews/{id}/approve\|reject` | Review moderation. |
| `POST /maintainer/levels/sync` | Hybrid layout: copy the list of levels from the static index. Run it after the index repository has published. |
| `POST /maintainer/levels/{slug}/unlist\|list` | Hide or show a level. |
| `GET\|PUT /maintainer/settings` | Run-time switches: `uploads_enabled`, `reviews_enabled`, `ratings_enabled`, `motd`, `min_app_version`. |
| `GET /maintainer/export`, `POST /maintainer/purge` | Backup as JSON; delete expired counters now. |

A decision is final: accepting or rejecting twice answers `409 already_decided`.

## Rate limits

Counted per installation (by the hash of its id) and per network address (by a keyed hash that changes daily). Defaults; the server's `RATE_LIMITS` variable can change them.

| Counter | Limit |
|---|---|
| Rating writes | 30 an hour per installation, 60 an hour per address |
| Installations rating for the first time | 10 a day per address |
| Reviews | 5 a day per installation, 20 a day per address |
| Submissions | 3 a day per installation, 5 a day per address, 50 a day in all |
| Downloads | 120 an hour per address |
| Status checks | 120 an hour per address |
| Own-rating reads | 600 in ten minutes per address |

On `429`, wait `Retry-After` seconds; do not retry in a loop.

## What the app does when the server is away

| Failure | The app |
|---|---|
| `config.json` unreachable, times out, or is not the expected document | Uses the built-in static index address. Shows the library without ratings, counts, reviews or the submit button. Tries again at the next start. |
| `stats` fails | Shows the library without ratings and counts. |
| A rating fails to send | Keeps it locally, shows it as the user's own, and sends it at the next start. |
| `download` fails or is rate limited | Fetches the pack from the static index's own address and skips the count. The hash check is the same. |
| A status check fails | Shows the last known status. |
