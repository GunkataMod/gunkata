#!/usr/bin/env bash
# Publish the level index: what the disabled "Levels" workflow would do, run from the maintainer's computer.
#
#   tools/publish_site.sh [-m "Add Song - Stage"] [-n]
#
# 1. Fetches the Gunkata tools at the commit pinned in .github/workflows/submission.yml (GUNKATA_REF),
#    so a change to the tools cannot change what is accepted until that line is edited.
# 2. Rebuilds levels/index.json and levels/index.html, and levels/ratings.json from the rating threads
#    (if GitHub cannot be read, the last ratings.json is kept and the rest goes on).
# 3. Validates every level folder with "validate --strict". Stops here if anything fails.
# 4. Commits what changed under levels/ (message: -m), and pushes main.
# 5. Pushes the levels/ tree, as one commit, to the gh-pages branch, which GitHub Pages serves.
# 6. Waits until the public index.json is the one just built.
#
# -n: a dry run. Steps 1 to 3 run on a scratch copy of levels/; nothing is committed or pushed.
#
# It refuses to run off the main branch, behind origin, or with changes outside levels/.
# Needs git, python3, curl and, for the ratings, gh signed in (or GITHUB_TOKEN).
# Its commits are made as the GitHub no-reply address of the account gh is signed in to (see below).
# GUNKATA_SHARE_TOOL=/path/to/tools/share_level.py uses that tool instead of the pinned one.
# GUNKATA_GH names another program than gh; GUNKATA_API another address than api.github.com (tests).
set -euo pipefail

MESSAGE='Update the level index'
DRY=0
while getopts 'm:nh' option; do
  case "$option" in
    m) MESSAGE=$OPTARG ;;
    n) DRY=1 ;;
    *) sed -n '2,20p' "$0"; exit 2 ;;
  esac
done

ROOT=$(cd "$(dirname "$0")/.." && pwd)
cd "$ROOT"
stop() { echo "Error: $*" >&2; exit 1; }
step() { printf '\n== %s\n' "$*"; }

[ -d levels ] || stop "there is no levels/ folder in $ROOT"
[ "$(git rev-parse --abbrev-ref HEAD)" = main ] || stop 'switch to the main branch first'
if [ -n "$(git status --porcelain --untracked-files=no -- . ':(exclude)levels')" ]; then
  git status --short --untracked-files=no -- . ':(exclude)levels' >&2
  stop 'there are uncommitted changes outside levels/. Commit or undo them first.'
fi
git fetch --quiet origin
if git rev-parse --verify --quiet origin/main >/dev/null && ! git merge-base --is-ancestor origin/main HEAD; then
  stop 'origin/main has commits this clone does not. Run: git pull --rebase'
fi

ORIGIN=$(git config --get remote.origin.url)
REPOSITORY=$(printf '%s' "$ORIGIN" | sed -E 's#^(https://github\.com/|git@github\.com:)##; s#\.git$##')
case "$REPOSITORY" in
  */*/*|*:*|*' '*) stop "origin ($ORIGIN) is not a GitHub repository address" ;;
  */*) ;;
  *) stop "origin ($ORIGIN) is not a GitHub repository address" ;;
esac
SITE=${GUNKATA_SITE_URL:-"https://${REPOSITORY%%/*}.github.io/${REPOSITORY#*/}"}

step 'The Gunkata tools'
if [ -n "${GUNKATA_SHARE_TOOL:-}" ]; then
  TOOL=$GUNKATA_SHARE_TOOL
  [ -f "$TOOL" ] || stop "GUNKATA_SHARE_TOOL ($TOOL) is not a file"
  echo "Using $TOOL (NOT the pinned version)."
else
  PIN_FILE=.github/workflows/submission.yml
  TOOLS_REPOSITORY=$(sed -n 's/^ *GUNKATA_REPOSITORY: *\([A-Za-z0-9_.-]*\/[A-Za-z0-9_.-]*\).*/\1/p' "$PIN_FILE" | head -n 1)
  TOOLS_REF=$(sed -n 's/^ *GUNKATA_REF: *\([0-9a-f]\{40\}\).*/\1/p' "$PIN_FILE" | head -n 1)
  [ -n "$TOOLS_REPOSITORY" ] && [ -n "$TOOLS_REF" ] || stop "$PIN_FILE names no GUNKATA_REPOSITORY and 40-character GUNKATA_REF"
  PINNED="$ROOT/.tools/gunkata-$TOOLS_REF"
  if [ "$(git -C "$PINNED" rev-parse HEAD 2>/dev/null || true)" != "$TOOLS_REF" ]; then
    rm -rf "$PINNED"
    mkdir -p "$PINNED"
    git -C "$PINNED" init --quiet
    git -C "$PINNED" fetch --quiet --depth 1 "https://github.com/$TOOLS_REPOSITORY" "$TOOLS_REF"
    git -C "$PINNED" -c advice.detachedHead=false checkout --quiet FETCH_HEAD
    [ "$(git -C "$PINNED" rev-parse HEAD)" = "$TOOLS_REF" ] || stop 'the pinned tools could not be fetched'
  fi
  TOOL="$PINNED/tools/share_level.py"
  echo "$TOOLS_REPOSITORY at $TOOLS_REF"
fi

build() {      # build <levels folder>: index, ratings, strict validation
  step 'Rebuilding the index'
  python3 "$TOOL" index "$1"
  step 'Collecting the ratings'
  if ! GITHUB_TOKEN=${GITHUB_TOKEN:-$("${GUNKATA_GH:-gh}" auth token 2>/dev/null || true)} \
      python3 tools/ratings.py --repo "$REPOSITORY" --out "$1/ratings.json" --levels "$1" ${GUNKATA_API:+--api "$GUNKATA_API"}; then
    echo 'Warning: the ratings could not be collected. The last ratings.json, if there is one, is kept.' >&2
  fi
  step 'Validating every level (strict)'
  python3 "$TOOL" validate --strict --all "$1" || stop 'a level does not pass. Nothing was committed or pushed.'
}

if [ "$DRY" = 1 ]; then
  SCRATCH=$(mktemp -d)
  trap 'rm -rf "$SCRATCH"' EXIT
  cp -R levels "$SCRATCH/levels"
  build "$SCRATCH/levels"
  step 'Dry run: what publishing would change under levels/'
  diff -rq levels "$SCRATCH/levels" || true
  git status --short -- levels
  echo 'Nothing was committed or pushed.'
  exit 0
fi

build levels

# The commits made here are public. They carry the GitHub no-reply address of whoever is signed in to gh, never
# the address in git's own configuration (a personal one, usually). GIT_AUTHOR_EMAIL set by the caller is kept.
if [ -z "${GIT_AUTHOR_EMAIL:-}" ]; then
  GH=${GUNKATA_GH:-gh}
  LOGIN=$("$GH" api user --jq .login 2>/dev/null || true)
  NUMBER=$("$GH" api user --jq .id 2>/dev/null || true)
  if [ -n "$LOGIN" ] && [ -n "$NUMBER" ]; then
    WHO=$("$GH" api user --jq '.name // .login' 2>/dev/null || echo "$LOGIN")
    export GIT_AUTHOR_NAME="$WHO" GIT_COMMITTER_NAME="$WHO"
    export GIT_AUTHOR_EMAIL="${NUMBER}+${LOGIN}@users.noreply.github.com" GIT_COMMITTER_EMAIL="${NUMBER}+${LOGIN}@users.noreply.github.com"
  else
    case "$(git config user.email || true)" in
      *@users.noreply.github.com) ;;
      *) [ "${GUNKATA_ANY_IDENTITY:-0}" = 1 ] || stop 'the commits would carry the e-mail address in your git configuration, in public. Sign in to gh (its no-reply address is used), or set GIT_AUTHOR_EMAIL and GIT_COMMITTER_EMAIL, or GUNKATA_ANY_IDENTITY=1 to go on anyway.' ;;
    esac
  fi
fi

step 'Committing and pushing main'
git add -A -- levels
if git diff --cached --quiet; then
  echo 'Nothing changed under levels/.'
else
  git diff --cached --stat | tail -n 1
  git commit --quiet -m "$MESSAGE"
  echo "Committed: $MESSAGE"
fi
git push --quiet origin main
echo "main is at $(git rev-parse --short HEAD)."

step 'Publishing levels/ to the gh-pages branch'
TREE=$(git rev-parse 'main:levels')
if [ "$(git rev-parse --verify --quiet 'origin/gh-pages^{tree}' || true)" = "$TREE" ]; then
  echo 'gh-pages already holds exactly this levels/ tree.'
else
  COMMIT=$(git commit-tree "$TREE" -m "Level index site ($(git rev-parse --short HEAD))")
  git push --quiet --force origin "${COMMIT}:refs/heads/gh-pages"
  echo "gh-pages is now ${COMMIT}."
fi

step "Waiting for $SITE"
# Every file at the top of levels/ (index.json, index.html, ratings.json) must be served as it is here.
sum() { if command -v sha256sum >/dev/null; then sha256sum | cut -d' ' -f1; else shasum -a 256 | cut -d' ' -f1; fi; }
for attempt in $(seq 1 40); do
  STALE=''
  for file in levels/*.json levels/*.html; do
    [ -f "$file" ] || continue
    GOT=$(curl --fail --silent --location --max-time 30 "$SITE/${file#levels/}?publish=$(date +%s)" 2>/dev/null | sum || true)
    [ "$GOT" = "$(sum < "$file")" ] || STALE="$STALE ${file#levels/}"
  done
  if [ -z "$STALE" ]; then
    echo "Published: $SITE/index.json is the index just built ($(python3 -c 'import json,sys; print(len(json.load(open(sys.argv[1]))["levels"]))' levels/index.json) levels)."
    exit 0
  fi
  echo "  not yet:$STALE"
  sleep 15
done
stop "$SITE is still not serving the new files after 10 minutes. Look at the repository's Actions tab (pages-build-deployment) and at Settings > Pages (source: the gh-pages branch)."
