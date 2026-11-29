# The level index server

`server/` is a small backend for the level index: ratings, reviews, download counts, level submissions and the maintainer's review of them, a config document the app reads at start, and a public page for browsing the library. It is written to run on Vercel under a free Hobby team and to cost nothing at the size this project is likely to reach.

**Nothing here has been deployed.** The code runs and is tested on this machine only. The adapters for Vercel Blob, Turso and GitHub are written against those services' current client libraries and exercised against stand-ins; none has been run against the real service. Every figure for a plan limit or a price below carries how sure it is and where to check it, because they change.

- `server/API.md`: the API as the desktop app sees it. `server/openapi.json`: the same contract for tools.
- This file: why it is built this way, what it costs, how to deploy and run it.

## Architecture

```text
                         ┌────────────────────────────────────────────┐
  desktop app ──────────▶│ GitHub Pages: gunkata-levels repository    │  canonical index, level packs,
   │  (index.json,       │   index.json, <slug>/manifest.json,        │  covers, previews. Static.
   │   packs, images)    │   level.gunkata.zip, cover.png, previews   │  Works with the backend down.
   │                     └────────────────────────────────────────────┘
   │                                   ▲ pull request on accept      ▲ redirect after counting
   │  (config, stats, ratings,         │                             │
   │   submissions, review)   ┌────────┴─────────────────────────────┴───┐
   └─────────────────────────▶│ Vercel: one function (Hono on Node.js)   │  dynamic extras only
        browser ─────────────▶│   /config.json  /v1/*  /  /levels/<slug> │
                              └───────┬──────────────────────┬───────────┘
                                      │                      │
                         ┌────────────▼─────────┐  ┌─────────▼────────────────┐
                         │ Turso (libSQL/SQLite)│  │ Vercel Blob, private     │
                         │ ratings, reviews,    │  │ pending submissions only │
                         │ counters, queue      │  │ (deleted once decided)   │
                         └──────────────────────┘  └──────────────────────────┘
```

This is the **hybrid** layout (`FILES_MODE=static`), and the recommended one:

- **The library is static.** The index, the packs and the pictures stay in the `gunkata-levels` repository, published by GitHub Pages as `docs/sharing.md` describes. The app reads them from there.
- **The backend holds only what changes**: ratings, reviews, download counts, the submission queue and the config document. It keeps one small row per level (copied from the static index by `POST /v1/maintainer/levels/sync`) so the counters have something to attach to.
- **The app degrades gracefully.** If the backend is down, paused for being over quota, or simply gone, the app still lists, downloads and installs every level; it shows no ratings and no submit button. `server/API.md` ("What the app does when the server is away") lists each case.
- **No level bytes pass through Vercel.** `GET /v1/levels/<slug>/download` counts the download and answers with a redirect to the pack on the static site. The backend's traffic is small JSON.
- **Accepting a submission opens a pull request** on the index repository (`GITHUB_TOKEN` set), or records the decision after the maintainer has added the folder by hand (no token). Merging runs that repository's workflow, which checks the level again and publishes the site.

The other layout, `FILES_MODE=store`, makes this server hold the level files too. Local development and the tests use it. It also works as a deployment (files in Blob), but then the library dies with the backend, so it is not the recommended one.

### Why this framework and runtime

Hono on the Node.js runtime, plain JavaScript with JSDoc types, no build step. Hono is one of the backend frameworks Vercel runs without configuration, the same app object runs under `node` for local work and under any other host, and `app.request()` lets the tests call routes without opening a port. Node.js rather than the Edge runtime because the validator needs `zlib` and `crypto`, and because Vercel now recommends Node.js. Three runtime dependencies: `hono`, `@libsql/client`, `@vercel/blob`. The ZIP reader, PNG reader and audio probes are written here (about 500 lines) so that their limits are ours: a ZIP library would decide for us how much to unpack.

Tests run with Node's own test runner. They were run on Node.js 20.19 (what this machine has); new Vercel projects run Node.js 26, where they have not been run.

## Storage: what was compared and what was chosen

### Structured data (levels, ratings, reviews, submissions, counters)

| Option | For | Against | Verdict |
|---|---|---|---|
| **Turso (libSQL, via Vercel Marketplace)** | SQLite: the same SQL runs in a local file for development and tests, so the production data layer is the tested one. Billed by rows read and written with no idle cost. Free tier far above this project's needs (below). Migrations are plain `.sql` files. A dump is an ordinary SQLite database, easy to move. | One more company. Free-tier terms change. | **Chosen.** |
| Upstash Redis (Marketplace) | Per-command billing, good at counters and rate limits. | Lists, search and sorting would be hand-built on keys. No schema or migrations. Local development needs a different implementation than production. | Good second choice. |
| Neon Postgres (Marketplace) | Full Postgres. | The free tier is metered in compute hours and the database sleeps when idle; a steady trickle of rating writes keeps it awake and can use the month's hours. Local development would need Postgres or a second implementation. | Not for this traffic shape. |
| Vercel Blob as a database (JSON files) | Nothing to add. | No atomic counters; concurrent ratings would overwrite each other. | No. |
| GitHub as the database (the other agent's Discussions and Issues flows) | No backend at all. | Needs every user to have a GitHub account; rate limited by GitHub; one rating per installation cannot be enforced. | Kept as the path that works with no backend; this server is the path that needs no account. |

### Files (packs, covers, previews, pending submissions)

| Option | For | Against | Verdict |
|---|---|---|---|
| **Published levels in the `gunkata-levels` repository, GitHub Pages** | Already built and documented. Free. Versioned: every change to the library is a reviewed commit. Survives the backend. | GitHub Pages has soft limits (below). | **Chosen for published levels.** |
| **Vercel Blob, private store** | First-party, one click, credentials injected. Private blobs have no public address, so a pending submission cannot be fetched by guessing a URL. | Small free allowance; public downloads from it would use it up (below). | **Chosen for pending submissions only**, which are few, small and short-lived. |
| Vercel Blob for everything | One place. | Hobby's Blob transfer allowance is the first limit to go at a few thousand users, and the library would stop when it does. | No. |
| Cloudflare R2, Backblaze B2 | Generous free egress. | Another account and another adapter, for a problem the repository already solves. | Worth a look only if GitHub Pages is outgrown. |

## What it costs and which limit bites first

### Plan limits used below

All figures are from memory of the vendors' published pages, not read from them today. Check each before relying on it.

| Limit | Figure | How sure | Check at |
|---|---|---|---|
| Vercel Hobby: function request and response body | 4.5 MB | High (stated in Vercel's current function docs) | vercel.com/docs/functions/limitations |
| Vercel Hobby: function duration | 300 s | High (same source) | same |
| Vercel Hobby: edge requests | 1,000,000 a month | Medium | vercel.com/docs/limits, vercel.com/pricing |
| Vercel Hobby: function invocations | 1,000,000 a month | Medium-low. It has been 100,000 in the past. | same |
| Vercel Hobby: active CPU | 4 hours a month | Medium | same |
| Vercel Hobby: fast data transfer | 100 GB a month | Medium | same |
| Vercel Hobby: Blob | 1 GB stored, 10 GB transfer, 10,000 advanced (write/list) and 100,000 simple (read) operations a month | Medium-low | vercel.com/docs/vercel-blob/usage-and-pricing |
| Vercel Hobby: firewall | 3 custom rules, 1 rate-limit rule | Low | vercel.com/docs/vercel-firewall |
| Vercel Hobby when a limit is reached | No overage is billed. The feature, or the project, stops until the 30-day window rolls over. | Medium-high | vercel.com/docs/limits/fair-use-guidelines, vercel.com/docs/plans/hobby |
| Turso free | 5 GB stored, 500 million rows read and 10 million rows written a month | Medium-low | turso.tech/pricing |
| Turso free when a limit is reached | Reads or writes are refused until the next month; no charge | Low | same |
| GitHub Pages | Site up to 1 GB, 100 GB transfer a month, both "soft"; GitHub writes to you rather than cutting off at once | Medium-high | docs.github.com/pages/getting-started-with-github-pages/github-pages-limits |
| GitHub repository | Recommended under 1 GB; files under 100 MB | High | docs.github.com/repositories/working-with-files/managing-large-files/about-large-files-on-github |

### Usage in three scenarios

Assumptions, per active user and month: the app is started 8 to 10 times (each start reads the config document and the stats: 2 requests, mostly answered from the CDN's cache); the user downloads a handful of levels and rates about half of them; a level folder is about 1 MB (pack 0.2 to 0.8 MB, pictures 0.1 MB); a visitor to the web page causes about 5 requests to Vercel (page, style sheet, logo, icon, one more) and loads the pictures from GitHub. The app caches covers and the index between starts. These are guesses about people; halve or double them freely.

| | 100 users, 3 levels | 2,000 users, 50 levels | 20,000 users, 200 levels |
|---|---|---|---|
| Vercel edge requests / month | about 4,000 | about 150,000 | **1.2 to 1.6 million** |
| Vercel function invocations / month | about 1,500 | about 75,000 | about 700,000 |
| Vercel active CPU (about 15 ms each) | under a minute | about 20 minutes | about 3 hours |
| Vercel data transfer | about 50 MB | about 1.5 GB | about 15 GB |
| Turso rows written / month | about 3,000 | about 130,000 | about 1.4 million |
| Turso storage | under 1 MB | about 5 MB | about 50 MB |
| Blob: pending submissions | a few MB, a few dozen operations | about 40 MB at once, about 500 writes | about 150 MB at once, about 2,000 writes |
| Submissions for the maintainer to review | about 5 | about 40 | about 150 |
| Index repository size | 3 MB | 50 MB | 200 MB (more with history of replaced levels) |
| GitHub Pages transfer / month | about 0.3 GB | 20 to 50 GB | **150 GB or more** |

**Which limit bites first on Hobby, and what happens:**

- **100 users and 2,000 users: none.** Everything is at a fifth of a limit or less. Confidence: high for 100 users; medium for 2,000, because the largest item (picture transfer from GitHub Pages) depends on how well the app caches.
- **20,000 users: two limits, in this order.**
  1. **GitHub Pages' 100 GB a month** (medium-high confidence in the limit, medium in the estimate). It is a soft limit: GitHub asks you to reduce the traffic. The library keeps working meanwhile. The fix is to serve packs and pictures through a CDN that fronts the repository (jsDelivr serves GitHub repositories free for open source; its own limits need checking), or to move the files to object storage with free egress. The app follows whatever addresses the index and `STATIC_BASE_URL` give, so no app update is needed.
  2. **Vercel Hobby's edge requests** (medium confidence in the limit). When the month's allowance is used, Vercel stops serving the project until the window rolls over. The app then behaves as with any unreachable backend: the library works, ratings and submissions do not. Two cheap reductions before that point: have the app fetch `config` and `stats` at most once an hour instead of at every start, and drop the web page's own requests by serving it from GitHub Pages as well. Beyond that, the choices are the Pro plan or another host ("Moving to another host").
- **If the function-invocation allowance is really 100,000** (the figure it used to be), it would bite at roughly 2,500 users instead, with the same effect. This is the single figure most worth checking before launch.
- **Human time bites before any of these.** 150 submissions a month is five a day to playtest. `MAX_PENDING_SUBMISSIONS` (200) and the 50-a-day ceiling stop the queue growing without bound; nothing reviews levels for you.

For comparison, the all-in-one layout (packs served from Blob) would run out of Blob transfer at about 2,000 users (16,000 downloads of 0.6 MB is about 10 GB), and the library would stop with it. That is why the files stay on GitHub.

### What the Hobby plan allows

- Hobby is for **personal, non-commercial use** (high confidence). A free, open-source fan project with no income fits.
- **A donation button would change that.** Vercel's fair-use guidelines count "asking for donations" as commercial use (medium-high confidence that the sentence is there as remembered; read it at vercel.com/docs/limits/fair-use-guidelines before deciding). So: no donation button, sponsor link or advertising on anything this deployment serves. If the project ever takes donations, either keep the request entirely off the Vercel-hosted pages and API (for example only on the code repository's own page, and ask Vercel whether that is enough), or move this server to the Pro team or to another host.
- The same guidelines discourage using Vercel as a file host. The hybrid layout does not: no level bytes are served from Vercel.
- **This is a fan project for someone else's game.** Nothing in the plan terms turns on that, but it is a reason to keep the deployment on a personal team and not the company's, as intended.

## Abuse and safety

| Threat | What stops it |
|---|---|
| Oversized uploads | `Content-Type` and `Content-Length` are checked before the body is read; the body is read with a running count and cut off at the limit (4 MB by default, under the platform's 4.5 MB). |
| ZIP bombs | Entry counts and unpacked sizes are read from the ZIP's directory and refused over the limits before anything is unpacked. Each entry is then unpacked into a buffer capped at its declared size, so a stream that lies about its size is cut off. The fingerprint tables in the manifest are unpacked the same way. |
| Audio, programs, game data in a level | The ported rules of `share_level.py validate`: audio by name and by first bytes under any name, the song the level names, programs and nested archives, enemy sequence definitions in any level file at any depth, bytes hidden between ZIP entries. |
| Unreviewed content going public | Submissions are stored unlisted; reviews are stored pending. Nothing a stranger wrote is shown until the maintainer accepts it. Pending files sit in a private store with no public address. |
| Markup or script in text | All text is normalised and stripped of control and direction-override characters when stored. The pages escape every value and carry a content security policy that allows no inline script and no third-party code. The maintainer page builds its tables with `textContent`. |
| Rating floods | Per-installation and per-address limits, plus a cap on how many installations may rate *for the first time* from one address in a day, which is what stops made-up installation ids. Writes send no CORS headers, so a web page cannot rate on a visitor's behalf. |
| Guessing the maintainer token | 256 random bits; ten wrong tries lock the address out for fifteen minutes. |
| Guessing a status token | 256 random bits; 120 tries an hour per address; a wrong token and a wrong id answer alike. |
| A bad day | Kill switches: `DISABLE_UPLOADS`, `DISABLE_REVIEWS`, `DISABLE_RATINGS` in the environment, and the same three as run-time settings the maintainer can flip in a second ("Taking uploads offline"). |

**Is a bot check needed for anonymous ratings? No, not now.** The only clients that rate are desktop apps, and Vercel's BotID and the firewall's challenge both work by running a script in a browser: a desktop app would fail them, so they cannot be used on these routes at all. A CAPTCHA would need a browser window in the app and a third-party service. What a rating bot can win here is the order of a list in a hobby library, and what it costs the bot is new addresses, at ten first-time installations per address per day. The cheapest effective measures are the ones already in: the limits above, the damped mean in the rating sort, and the switch that turns ratings off. If abuse appears anyway, the next step that costs nothing is one firewall rate-limit rule on `PUT /v1/levels/*/rating` (requests it blocks are not billed); the step after that is a small proof-of-work in the app, which is not written.

### Which checks run where

- **In the server, on every submission** (`server/src/validate/`): everything `share_level.py validate --strict` checks that can be decided from the uploaded files. Manifest schema and values, source link, tags, fingerprint tables, file allow-list and sizes, PNG integrity, the level ZIP's entries, audio and program sniffing, sequence definitions, hidden bytes, `requires`, counts, sequences and the workout figures against the level files, and a port of `gunkata inspect`. The codes are the tool's. The six example packs, written by the Python tool, pass the port unchanged (`server/test/examples.test.js`).
- **Tighter than the tool:** a submission is at most 4 MB, and a level may unpack to 64 MiB (the tool allows 16 MiB and 128 MiB).
- **Not the same as the tool, knowingly:** JSON has one number type in JavaScript, so `1.0` passes where the tool wants a whole number; `NaN` in a level file is refused where Python accepts it; the workout figures are compared within a tenth because the two languages round a half differently.
- **In the index repository's workflow, when the accepted level is merged:** the Python tool itself, `validate --strict`, with the real `gunkata inspect`. That is the authoritative check, and it runs with no access to this server's secrets.
- **By a person:** what `docs/sharing.md` lists under "What a maintainer still checks". No program can tell whether a cover is the submitter's to share.

### Maintainer sign-in

A long random bearer token. The server's environment holds only its SHA-256 digest (`MAINTAINER_TOKEN_SHA256`), so reading the environment does not reveal the token, and the comparison is constant-time.

Why not the platform's own sign-in: Vercel's deployment protection guards whole deployments, not a few routes, and on Hobby it is meant for preview deployments; "Sign in with Vercel" is an OAuth flow that needs sessions, a callback, and a browser step in the desktop app. For one maintainer, a token kept in a password manager and the app's keychain is less code, has no user table, and is rotated in a minute. Its weakness is that it is a single shared secret: anyone who has it is the maintainer until it is rotated.

## Deploying for the first time

Steps marked **[approve]** change an account. Each needs the owner's explicit go-ahead at the time; an assistant following this list stops and asks at every one. Unmarked steps only read, or only change this machine.

The names used: Vercel project `gunkata-levels-api`; personal team slug `PERSONAL_TEAM`; index repository `OWNER/gunkata-levels`, published at `https://OWNER.github.io/gunkata-levels`.

> The published site's layout decides `STATIC_BASE_URL`: it is the address under which `index.json` and the level folders sit. If the workflow publishes the contents of `levels/` at the top of the site, that is `https://OWNER.github.io/gunkata-levels`; if it publishes the repository as it is, it is `https://OWNER.github.io/gunkata-levels/levels`. Open `…/index.json` in a browser to be sure.

### 0. Before anything

```sh
cd server
npm install
npm test                      # all tests pass
vercel --version              # this machine has 50.13.0; update it: npm i -g vercel@latest
vercel whoami                 # the owner's account
vercel teams ls               # find the personal team's slug; confirm it is on Hobby
```

Check the limits table above against the vendors' pages, at least the function-invocation allowance.

### 1. Create the project **[approve]**

```sh
cd server
vercel project add gunkata-levels-api --scope PERSONAL_TEAM
vercel link --yes --project gunkata-levels-api --scope PERSONAL_TEAM
```

This creates an empty project in the personal team and writes `server/.vercel/` (ignored by git). Do **not** connect the Git repository to the project: deployments are made from this folder by hand, so a push to the code repository never deploys anything.

Dashboard, same step: Project → Settings → Functions: confirm Fluid Compute is on (the default). Settings → General: Node.js version 24.x or 26.x.

### 2. Add the database **[approve]**

```sh
vercel integration add tursocloud --help     # read: the plans and regions on offer today
vercel integration add tursocloud            # choose the free plan and the region nearest iad1 (US East)
```

This opens the browser to accept Turso's terms, creates a Turso account tied to the Vercel team, creates one database and connects it to the project. Afterwards `vercel env ls` must show `TURSO_DATABASE_URL` and `TURSO_AUTH_TOKEN` for Production. If the integration names them differently, add those two names by hand with the values it shows (step 5's command form). Choose the **free** plan; decline any paid add-on.

### 3. Add the file store **[approve]**

Dashboard: Storage → Create → Blob → name `gunkata-submissions`, access **Private**, region US East → Connect to `gunkata-levels-api`, Production environment. (CLI equivalent on a current CLI: `vercel blob create-store gunkata-submissions --access private`, then connect it when asked.) Afterwards `vercel env ls` must show `BLOB_READ_WRITE_TOKEN` or `BLOB_STORE_ID`.

The store must be private. With a public store the adapter's `access: 'private'` calls fail, which is the safe direction, but nothing would work.

### 4. Make the secrets (this machine only)

```sh
# The maintainer token. Put it in a password manager; it is never stored on the server.
MAINTAINER_TOKEN=$(openssl rand -base64 32 | tr '+/' '-_' | tr -d '=')
echo "$MAINTAINER_TOKEN"
# What the server stores instead:
printf %s "$MAINTAINER_TOKEN" | shasum -a 256 | cut -d' ' -f1

# The secret that keys the hashes of installation ids and addresses. Also to the password manager:
# losing it makes every existing rating unreachable by its installation (they still count).
openssl rand -hex 32
```

### 5. Set the environment variables **[approve]**

Each command asks for the value; paste it. `--sensitive` hides it in the dashboard afterwards.

```sh
vercel env add HASH_SECRET production --sensitive               # the 64 hex characters from step 4
vercel env add MAINTAINER_TOKEN_SHA256 production --sensitive    # the digest from step 4, not the token
vercel env add FILES_MODE production                            # static
vercel env add STATIC_BASE_URL production                       # https://OWNER.github.io/gunkata-levels  (see the note above)
```

| Variable | Needed | Meaning |
|---|---|---|
| `HASH_SECRET` | yes | Keys the hashes. At least 32 characters; the server refuses to start in production without it. |
| `MAINTAINER_TOKEN_SHA256` | yes | SHA-256 of the maintainer token, hex. Several, comma-separated, are all valid (rotation). Unset: the maintainer routes answer 503. |
| `FILES_MODE` | yes | `static` for the hybrid layout. |
| `STATIC_BASE_URL` | with `static` | Where the published level folders are. |
| `TURSO_DATABASE_URL`, `TURSO_AUTH_TOKEN` | set by step 2 | The database. |
| `BLOB_READ_WRITE_TOKEN` or `BLOB_STORE_ID` | set by step 3 | The file store. |
| `PUBLIC_BASE_URL` | after step 8 | The server's own public address. Unset, it is taken from each request, which is fine on one domain. |
| `GITHUB_TOKEN`, `GITHUB_REPOSITORY`, `GITHUB_BRANCH`, `GITHUB_LEVELS_FOLDER` | optional (step 6) | Lets "accept" open the pull request itself. Defaults: branch `main`, folder `levels`. |
| `DISABLE_UPLOADS`, `DISABLE_REVIEWS`, `DISABLE_RATINGS` | no | Kill switches. `1` turns the feature off at the next deployment. |
| `ALLOW_CLEARED_AUDIO` | no | `1` accepts levels that declare the right to share their audio. Leave unset. Before turning it on, test the direct-upload path against a real store: it is the least proven part. |
| `MAX_SUBMISSION_BYTES` | no | Default 4000000. Must stay under the platform's 4.5 MB. |
| `MAX_PENDING_SUBMISSIONS` | no | Default 200. |
| `REQUIRE_SOURCE` | no | Default on: a submission must link its source recording. |
| `MIN_APP_VERSION`, `MOTD` | no | Starting values for the config document; the run-time settings override them. |
| `RATE_LIMITS` | no | JSON, e.g. `{"submission_global": [20, 86400]}`: `[limit, seconds]` per counter. `server/src/config.js` lists the counters. |

### 6. Optional: let "accept" open pull requests **[approve]**

GitHub → Settings → Developer settings → Fine-grained tokens → Generate: repository access **only** `OWNER/gunkata-levels`; permissions Contents: read and write, Pull requests: read and write; an expiry of your choosing (put the date in a calendar). Then:

```sh
vercel env add GITHUB_TOKEN production --sensitive
vercel env add GITHUB_REPOSITORY production            # OWNER/gunkata-levels
```

Without this, accept still works: download the bundle, add the folder to the repository by hand, then accept.

The token can push branches to the index repository. Keep the default branch protected so that nothing reaches the published site without a merged pull request.

### 7. Deploy a preview and test it **[approve]**

```sh
vercel deploy
```

A preview deployment is behind Vercel's sign-in by default, so test it with the CLI's authenticated `vercel curl`, or from a browser signed in to the account. It uses the Production variables only if they were also added for Preview; the simplest test of a preview is therefore that it **fails cleanly** with "TURSO_DATABASE_URL is not set" in its logs (`vercel logs <url>`), which proves the function was found and started. If the build does not find the app, see "If the platform does not find the app" below.

### 8. Deploy to production **[approve]**

```sh
vercel deploy --prod
curl -s https://gunkata-levels-api.vercel.app/healthz
curl -s https://gunkata-levels-api.vercel.app/config.json
```

The first request creates the tables: the server applies the migrations when it starts (`server/migrations/*.sql`, carried into the function as `server/src/store/migrations.js`). Then, with the maintainer token:

```sh
curl -s -X POST -H "Authorization: Bearer $MAINTAINER_TOKEN" https://gunkata-levels-api.vercel.app/v1/maintainer/levels/sync
curl -s "https://gunkata-levels-api.vercel.app/v1/levels?limit=3"
```

`sync` must report the levels of the static index as listed. Open `https://gunkata-levels-api.vercel.app/` and `/maintainer` in a browser.

A custom domain is optional **[approve]**: Project → Settings → Domains. If one is added, set `PUBLIC_BASE_URL` to it and deploy again.

### 9. One firewall rule **[approve]**

Dashboard: Project → Firewall → Rules → New rule: path starts with `/v1/`, method is not `GET`, action Rate limit, 60 requests per 60 seconds per IP, **on limit: Log** for the first week. Review the traffic, then switch the action to "429". The application's own limits do the fine work; this rule keeps a flood from reaching the function at all, and blocked requests are not billed.

### 10. Tell the app

The app's one built-in address becomes `https://gunkata-levels-api.vercel.app/config.json` (or the custom domain). That is a change in `app/`, outside this folder.

### If the platform does not find the app

`server/src/index.js` exports the Hono app as its default export, which is the shape Vercel's Hono support looks for (medium confidence that `src/index.js` is among the entry points it searches; check vercel.com/docs/frameworks/backend/hono). If the build reports no entry point: add a file `server/api/index.js` containing `export { default } from '../src/index.js';` and a rewrite of every path to `/api` in `server/vercel.json`, and deploy again. This has not been tried.

## Running it

### Rotating the maintainer token

1. Make a new token and digest (step 4).
2. **[approve]** Set `MAINTAINER_TOKEN_SHA256` to `OLD_DIGEST,NEW_DIGEST` and deploy: `vercel env rm MAINTAINER_TOKEN_SHA256 production`, `vercel env add MAINTAINER_TOKEN_SHA256 production --sensitive`, `vercel deploy --prod`. Both tokens now work.
3. Put the new token in the password manager and the desktop app.
4. **[approve]** Set the variable to `NEW_DIGEST` alone and deploy again. The old token is dead.

If the token has leaked, skip step 2: set the new digest alone and deploy at once. Then look at `GET /v1/maintainer/submissions?status=accepted` and the index repository's pull requests for anything you did not do.

`HASH_SECRET` is not rotated: changing it detaches every installation from its ratings.

### Backing up and exporting

```sh
curl -s -H "Authorization: Bearer $MAINTAINER_TOKEN" https://gunkata-levels-api.vercel.app/v1/maintainer/export > backup-$(date +%F).json
```

One JSON document with the levels' rows and counters, ratings, reviews, submissions and settings. It holds no installation ids or addresses, only their hashes; it does hold the hashes of status tokens, so keep it private. Rate-limit counters and download marks are left out on purpose. To restore it into a database: `npm run import -- backup.json` with that database's variables set (tested against the local database only).

Level files need no backup from here: published ones are in the index repository. Pending submissions exist only in the Blob store; if that matters, download their bundles from the maintainer page.

A monthly export is enough at this size. Nothing schedules it; put it in a calendar.

### Taking uploads offline

- **At once, no deployment:** `curl -s -X PUT -H "Authorization: Bearer $MAINTAINER_TOKEN" -H 'Content-Type: application/json' -d '{"uploads_enabled": false, "motd": "Submissions are paused."}' https://…/v1/maintainer/settings`. The server refuses submissions from the next request; the app hides the button within a minute (the config document is cached that long). `reviews_enabled` and `ratings_enabled` work the same way. Send `true` to turn them back on.
- **Firmly:** **[approve]** `vercel env add DISABLE_UPLOADS production` (value `1`), then `vercel deploy --prod`. This wins over the run-time setting and survives a wiped database.
- **Everything:** **[approve]** pause the project in the dashboard (Settings → General), or remove the production deployment. The library keeps working from the static index.

### Moving to another host

The app is an ordinary Node.js HTTP application and the data is a SQLite database.

1. Export (above), or dump the Turso database with Turso's own tools.
2. On the new host run `node scripts/dev.js`-style startup (`serve({fetch: app.fetch})` from `@hono/node-server`, as that script does) behind HTTPS. With no `TURSO_DATABASE_URL` and no Blob variables it uses a SQLite file and a folder under `DATA_DIR`, which is all a small server needs. Set `HASH_SECRET` to the **same** value, `MAINTAINER_TOKEN_SHA256`, `FILES_MODE`, `STATIC_BASE_URL`, `PUBLIC_BASE_URL`, and `TRUST_PROXY=1` only if a proxy you control sets `X-Real-IP`.
3. `npm run import -- backup.json`.
4. Make the old address serve a config document whose `api_base` is the new one (or point the domain at the new host). Apps follow at their next start.

Other file stores or databases plug in behind two small interfaces: the methods of `MemoryFiles` (`server/src/files/memory.js`) and a client with `execute`, `batch` and `executeMultiple` (`server/src/store/sql.js`).

### Local development

```sh
cd server
npm install
npm run seed      # imports the example levels from ../../gunkata-levels/levels into ./.data (read-only on the source)
npm run dev       # http://localhost:8787, maintainer token "local-maintainer-token"
npm test
```

## Privacy

This is the text the server shows at `/privacy` (and as plain text at `/privacy.txt`); it lives in `server/src/web/pages.js`.

> Gunkata is a free, non-commercial fan project. This server keeps as little as it can.
>
> No accounts. There is no sign-up, and the server stores no name, e-mail address or password.
>
> Installation id. The first time the desktop app runs it makes a random identifier that says nothing about you or your computer. The app sends it when you rate a level, write a review, download a level or submit one. The server never stores it: it stores a keyed hash of it, which cannot be turned back into the identifier, so that one installation has one rating per level and one counted download per level per day. Resetting the app gives you a new identifier.
>
> Network addresses. Your address is used only to limit how often one source can write to the server. It is held as a keyed hash that changes every day, inside counters that are deleted when their time window (at most a day) has passed. It is never written beside a rating, review or submission. The hosting provider keeps its own short-lived request logs, which this project does not copy or analyse.
>
> Ratings and reviews. A rating is a number from 1 to 5. A review is the text you typed, up to 500 characters, shown only after the maintainer has read it. Do not put personal details in a review. You can change or remove your rating and review from the app at any time.
>
> Submissions. A submitted level is the files you chose to send: the level without its song, its cover and preview pictures, and its description, including the mapper name you entered and the link to the recording. It is visible only to the maintainer until accepted. A rejected or withdrawn submission's files are deleted. Levels never include game files, and include audio only if you declared the right to share it and the library accepts such audio at the time.
>
> No tracking. The pages set no cookies, load nothing from other companies and run no analytics script. Cover and preview pictures may be loaded from the public level repository's site.
>
> Removal. To have a level, review or anything else removed, open an issue on the project's repository.

What backs each sentence: the installation id is hashed with HMAC-SHA-256 under `HASH_SECRET` before anything is stored (`server/src/security.js`); addresses are hashed with the day mixed in and appear only in `rate_limits` keys and, for downloads without an installation id, in `download_marks`; both tables are swept of expired rows by any request that arrives more than an hour after the last sweep, and by `POST /v1/maintainer/purge`. With no traffic at all, expired rows wait for the next request. A test (`server/test/limits.test.js`) checks that neither an installation id nor an address appears in any table.

The provider's own request logs are outside this code. On Hobby they are kept briefly (low confidence on the exact period; see vercel.com/docs/observability/runtime-logs).

## What is tested, and what is not

`npm test` runs 179 tests in about a second:

| File | Covers |
|---|---|
| `test/validate.test.js` | Every validation rule by its code: 120 cases, including ZIP bombs by declared size and by lying streams, hidden bytes in five places, sequence definitions in eight spellings, and the audio probes. |
| `test/api.test.js` | Every public route: config, list with search, filters and each sort, detail, files, downloads and their counting, ratings, reviews and moderation, the kill switches, the pages and their escaping. |
| `test/submissions.test.js` | Upload, refusal before the body is read, the status token, accept, reject, withdraw, replacement of a listed level, every maintainer route without and with the token, token rotation, and the cleared-audio path with its flag off and on. |
| `test/limits.test.js` | Every rate limit, that the proxy header is believed only when trusted, that counters hold no identifiers and are swept, and the configuration checks. |
| `test/adapters.test.js` | The file-store contract on all three stores (Vercel Blob against a stand-in), Turso opening against a stand-in, the GitHub publisher against a stand-in, the index sync, backup and restore. |
| `test/examples.test.js` | The six example packs from the local index clone pass the ported checks. |
| `test/contract.test.js` | `openapi.json` and the routes agree; the migrations and brand files carried in the code match their sources. |

Not tested, and to be watched on the first deployment: the real Vercel build and entry-point detection; Vercel Blob with real credentials (OIDC or token); Turso over the network; the GitHub API; the direct-upload path for audio over 4.5 MB; behaviour on Node.js 26; the pages on a phone-sized screen (they were looked at in a desktop browser at 1280 pixels only).

## A local run

`npm run seed`, `npm run dev`, then these requests against `http://localhost:8787` on this machine. Long answers are cut with `…`. The commands are printed as the shell ran them, so the quotes around header values and bodies are missing; `good.zip` and `with-audio.zip` are bundles of the synthetic test level, the second with a `song.ogg` left in its level archive.

```text
$ curl -s http://localhost:8787/v1/config
{"schema":1,"api_base":"http://localhost:8787/v1","index_version":1,"min_app_version":"0.0.0","motd":"","library":{"mode":"store","static_index_url":null,"web":"http://localhost:8787"},"features":{"ratings":true,"reviews":true,"submissions":true,"cleared_audio":false},"limits":{"submission_bytes":40 …

$ curl -s "$B/v1/levels?sort=intensity&modkit=no" | (titles, intensity, rating, downloads)
3 levels
  derezzed-grid-pursuit-v27 52.5 {'average': None, 'count': 0} 0
  for-the-emperor-scrap-basilica-v25 37.2 {'average': None, 'count': 0} 0
  genesis-hotel-after-hours-v23 30.3 {'average': None, 'count': 0} 0

$ curl -s "$B/v1/levels?q=justice" | (slugs)
['genesis-hotel-after-hours-v23', 'genesis-hotel-after-hours-v23-modkit']

$ curl -s $B/v1/levels/genesis-hotel-after-hours-v23 | (urls)
{
 "download": "http://localhost:8787/v1/levels/genesis-hotel-after-hours-v23/download",
 "manifest": "http://localhost:8787/v1/levels/genesis-hotel-after-hours-v23/files/manifest.json",
 "cover": "http://localhost:8787/v1/levels/genesis-hotel-after-hours-v23/files/cover.png",
 "previews": [
  "http://localhost:8787/v1/levels/genesis-hotel-after-hours-v23/files/preview-1.png",
  "http://localhost:8787/v1/levels/genesis-hotel-after-hours-v23/files/preview-2.png",
  "http://localhost:8787/v1/levels/genesis-hotel-after-hours-v23/files/preview-3.png"
 ],
 "page": "http://localhost:8787/levels/genesis-hotel-after-hours-v23"
}

$ curl -s -o pack.zip -w HTTP %{http_code}, %{size_download} bytes, sha256 header %header{x-level-sha256}\n -H X-Gunkata-Install: demo-install-0123456789abcdef http://localhost:8787/v1/levels/genesis-hotel-after-hours-v23/download
HTTP 200, 257764 bytes, sha256 header 7e8227be2c6233b54b7d4eea3066ac292cae20c54a647ee8fea8c73a6a2dd389

$ shasum -a 256 pack.zip
7e8227be2c6233b54b7d4eea3066ac292cae20c54a647ee8fea8c73a6a2dd389

$ curl -s -o /dev/null -w HTTP %{http_code} (second download, same installation, same day)\n -H X-Gunkata-Install: demo-install-0123456789abcdef http://localhost:8787/v1/levels/genesis-hotel-after-hours-v23/download
HTTP 200 (second download, same installation, same day)

$ curl -s -o /dev/null -w HTTP %{http_code} %{content_type} %{size_download} bytes\n http://localhost:8787/v1/levels/genesis-hotel-after-hours-v23/files/cover.png
HTTP 200 image/png 23657 bytes

$ curl -s -X PUT -H X-Gunkata-Install: demo-install-0123456789abcdef -H Content-Type: application/json -d {"stars":5,"review":"The corridor section flows <b>really</b> well."} http://localhost:8787/v1/levels/genesis-hotel-after-hours-v23/rating
{"rating":{"stars":5},"review":{"status":"pending"},"level":{"rating":{"average":5,"count":1}}}

$ curl -s -X PUT -H X-Gunkata-Install: demo-install-0123456789abcdef -H Content-Type: application/json -d {"stars":4} http://localhost:8787/v1/levels/genesis-hotel-after-hours-v23/rating
{"rating":{"stars":4},"review":null,"level":{"rating":{"average":4,"count":1}}}

$ curl -s -X PUT -H X-Gunkata-Install: demo-install-0123456789abcdef -H Content-Type: application/json -d {"stars":9} http://localhost:8787/v1/levels/genesis-hotel-after-hours-v23/rating
{"error":{"code":"bad_rating","message":"stars must be a whole number from 1 to 5."}}

$ curl -s http://localhost:8787/v1/stats
{"index_version":1,"levels":{"derezzed-grid-pursuit-v27":{"rating":{"average":null,"count":0},"downloads":0},"derezzed-grid-pursuit-v27-modkit":{"rating":{"average":null,"count":0},"downloads":0},"for-the-emperor-scrap-basilica-v25":{"rating":{"average":null,"count":0},"downloads":0},"for-the-empero …

$ curl -s http://localhost:8787/v1/levels/genesis-hotel-after-hours-v23/reviews
{"reviews":[]}
$ curl -s -H "$M" $B/v1/maintainer/reviews   -> approve the first

$ curl -s -X POST -H Authorization: Bearer local-maintainer-token http://localhost:8787/v1/maintainer/reviews/3625ff1879e3df63f3e49670/approve
{"id":"3625ff1879e3df63f3e49670","status":"approved"}

$ curl -s http://localhost:8787/v1/levels/genesis-hotel-after-hours-v23/reviews
{"reviews":[{"body":"The corridor section flows <b>really</b> well.","stars":4,"created_at":1795975473}]}
--- submission that still holds audio

$ curl -s -X POST -H X-Gunkata-Install: demo-install-0123456789abcdef -H Content-Type: application/zip --data-binary @with-audio.zip http://localhost:8787/v1/submissions
{"error":{"code":"invalid_submission","message":"The submission did not pass the checks. Nothing was stored.","problems":[{"code":"audio_in_level","message":"The level ZIP holds audio: \"song.ogg\" starts as Ogg data."},{"code":"song_in_level","message":"The level ZIP still holds its song, \"song.ogg\"."}]}}
--- upload refused by its headers (declared 9 MB)

$ curl -s -X POST -H X-Gunkata-Install: demo-install-0123456789abcdef -H Content-Type: application/zip -H Content-Length: 9000000 --data-binary @good.zip --max-time 3 http://localhost:8787/v1/submissions
{"error":{"code":"too_large","message":"The body is 9000000 bytes; the limit is 4000000.","max_bytes":4000000}}
--- a good submission
$ curl -s -X POST -H "$I" -H "Content-Type: application/zip" --data-binary @good.zip $B/v1/submissions
{"id": "59c1f212ec2869e27ac5a3bd", "status": "pending", "status_token": "<43 characters, shown once>", "status_url": "http://localhost:8787/v1/submissions/59c1f212ec2869e27ac5a3bd", "slug": "curl-demo-level", "audio": null}

$ curl -s -H Authorization: Bearer <status token> http://localhost:8787/v1/submissions/59c1f212ec2869e27ac5a3bd
{"submission":{"id":"59c1f212ec2869e27ac5a3bd","slug":"curl-demo-level","title":"Curl Demo - Rooftop Run","status":"pending","reason":null,"published":null,"audio_state":"none","created_at":1795975473,"decided_at":null}}

$ curl -s -o /dev/null -w HTTP %{http_code} (unlisted: not in the public index)\n http://localhost:8787/v1/levels/curl-demo-level
HTTP 404 (unlisted: not in the public index)

$ curl -s -o /dev/null -w HTTP %{http_code} (maintainer list without a token)\n http://localhost:8787/v1/maintainer/submissions
HTTP 401 (maintainer list without a token)

$ curl -s -H "$M" $B/v1/maintainer/submissions | (summary)
  curl-demo-level pending https://example.com/music/test-song ['manifest.json', 'level.gunkata.zip', 'cover.png', 'preview-1.png', 'preview-2.png']

$ curl -s -o playtest.zip -w HTTP %{http_code}, %{size_download} bytes\n -H Authorization: Bearer local-maintainer-token http://localhost:8787/v1/maintainer/submissions/59c1f212ec2869e27ac5a3bd/bundle
HTTP 200, 4025 bytes

$ unzip -l playtest.zip
     1724  01-01-1980 00:00   manifest.json
     1499  01-01-1980 00:00   level.gunkata.zip
       96  01-01-1980 00:00   cover.png
       87  01-01-1980 00:00   preview-1.png
       87  01-01-1980 00:00   preview-2.png

$ curl -s -X POST -H Authorization: Bearer local-maintainer-token http://localhost:8787/v1/maintainer/submissions/59c1f212ec2869e27ac5a3bd/accept
{"submission":{"id":"59c1f212ec2869e27ac5a3bd","slug":"curl-demo-level","title":"Curl Demo - Rooftop Run","status":"accepted","reason":null,"published":null,"audio_state":"none","created_at":1795975473,"decided_at":1795975474,"summary":{"slug":"curl-demo-level","title":"Curl Demo - Rooftop Run","des …

$ curl -s -H Authorization: Bearer <status token> http://localhost:8787/v1/submissions/59c1f212ec2869e27ac5a3bd
{"submission":{"id":"59c1f212ec2869e27ac5a3bd","slug":"curl-demo-level","title":"Curl Demo - Rooftop Run","status":"accepted","reason":null,"published":null,"audio_state":"none","created_at":1795975473,"decided_at":1795975474}}
$ curl -s $B/v1/levels/curl-demo-level | (title, added)
  Curl Demo - Rooftop Run 2026-11-01 False
--- a second submission, rejected

$ curl -s -X POST -H Authorization: Bearer local-maintainer-token -H Content-Type: application/json -d {"reason":"The cover is a screenshot from the game."} http://localhost:8787/v1/maintainer/submissions/c1cb56b9f887e1b0cc8579e9/reject
{"submission":{"id":"c1cb56b9f887e1b0cc8579e9","slug":"second-demo-level","title":"Test Song - Test Level","status":"rejected","reason":"The cover is a screenshot from the game.","published":null,"audio_state":"none","created_at":1795975474,"decided_at":1795975474,"summary":{"slug":"second-demo-leve …

$ curl -s -H Authorization: Bearer <status token> http://localhost:8787/v1/submissions/c1cb56b9f887e1b0cc8579e9
{"submission":{"id":"c1cb56b9f887e1b0cc8579e9","slug":"second-demo-level","title":"Test Song - Test Level","status":"rejected","reason":"The cover is a screenshot from the game.","published":null,"audio_state":"none","created_at":1795975474,"decided_at":1795975474}}
--- kill switch at run time

$ curl -s -X PUT -H Authorization: Bearer local-maintainer-token -H Content-Type: application/json -d {"uploads_enabled":false,"motd":"Submissions are paused this week."} http://localhost:8787/v1/maintainer/settings
{"settings":{"uploads_enabled":false,"reviews_enabled":true,"ratings_enabled":true,"motd":"Submissions are paused this week.","min_app_version":"0.0.0","index_version":2}}

$ curl -s -X POST -H X-Gunkata-Install: demo-install-0123456789abcdef -H Content-Type: application/zip --data-binary @good.zip http://localhost:8787/v1/submissions
{"error":{"code":"uploads_disabled","message":"Submissions are switched off for now."}}

$ curl -s -X PUT -H Authorization: Bearer local-maintainer-token -H Content-Type: application/json -d {"uploads_enabled":true,"motd":""} http://localhost:8787/v1/maintainer/settings
{"settings":{"uploads_enabled":true,"reviews_enabled":true,"ratings_enabled":true,"motd":"","min_app_version":"0.0.0","index_version":2}}
--- pages

$ curl -s -o /dev/null -w HTTP %{http_code} %{content_type} %{size_download} bytes\n http://localhost:8787/
HTTP 200 text/html; charset=UTF-8 6012 bytes

$ curl -s $B/ | grep -c "<li>"
7

$ curl -s -o /dev/null -w HTTP %{http_code}\n http://localhost:8787/levels/genesis-hotel-after-hours-v23
HTTP 200

$ curl -s $B/levels/genesis-hotel-after-hours-v23 | grep blockquote
<blockquote><span class="meta">4 / 5</span>
The corridor section flows &lt;b&gt;really&lt;/b&gt; well.</blockquote></section>
</main>

$ curl -s -o /dev/null -w HTTP %{http_code}\n http://localhost:8787/privacy
HTTP 200
```
