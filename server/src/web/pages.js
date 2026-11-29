// The public pages: the library, one level, the privacy note, and the maintainer's review page.
// Server-rendered text with every value escaped; no script except on the maintainer page.
// Colours and files follow branding/GUIDE.md: Ink background, Bone text, Cyan as the one accent,
// and the Beat colour nowhere but in the mark itself.
import { escapeHtml as e } from '../security.js';
import { ratingOf } from '../levels.js';
import { SORT_KEYS } from '../store/sql.js';

export const PRIVACY_NOTE = [
  'Gunkata is a free, non-commercial fan project. This server keeps as little as it can.',
  'No accounts. There is no sign-up, and the server stores no name, e-mail address or password.',
  'Installation id. The first time the desktop app runs it makes a random identifier that says nothing about you or your computer. The app sends it when you rate a level, write a review, download a level or submit one. The server never stores it: it stores a keyed hash of it, which cannot be turned back into the identifier, so that one installation has one rating per level and one counted download per level per day. Resetting the app gives you a new identifier.',
  'Network addresses. Your address is used only to limit how often one source can write to the server. It is held as a keyed hash that changes every day, inside counters that are deleted when their time window (at most a day) has passed. It is never written beside a rating, review or submission. The hosting provider keeps its own short-lived request logs, which this project does not copy or analyse.',
  'Ratings and reviews. A rating is a number from 1 to 5. A review is the text you typed, up to 500 characters, shown only after the maintainer has read it. Do not put personal details in a review. You can change or remove your rating and review from the app at any time.',
  'Submissions. A submitted level is the files you chose to send: the level without its song, its cover and preview pictures, and its description, including the mapper name you entered and the link to the recording. It is visible only to the maintainer until accepted. A rejected or withdrawn submission\'s files are deleted. Levels never include game files, and include audio only if you declared the right to share it and the library accepts such audio at the time.',
  'No tracking. The pages set no cookies, load nothing from other companies and run no analytics script. Cover and preview pictures may be loaded from the public level repository\'s site.',
  'Removal. To have a level, review or anything else removed, open an issue on the project\'s repository.',
];

export const SITE_CSS = `
:root{--ink:#0B0D12;--tile:#12161F;--line:#232A38;--bone:#F3F7FA;--shade:#C5D0DA;--cyan:#2BE4FF;--cyan-side:#14B4DA}
*{box-sizing:border-box}
html{background:var(--ink);color:var(--bone);font:16px/1.5 system-ui,-apple-system,"Segoe UI",Roboto,sans-serif}
body{margin:0}
a{color:var(--cyan)}
a:focus-visible,button:focus-visible,input:focus-visible,select:focus-visible{outline:2px solid var(--cyan);outline-offset:2px}
header.site{display:flex;align-items:center;justify-content:space-between;gap:24px;padding:28px clamp(16px,4vw,48px);border-bottom:1px solid var(--line)}
header.site img{display:block;height:44px;width:auto}
header.site nav a{margin-left:20px;color:var(--shade);text-decoration:none}
header.site nav a:hover{color:var(--cyan)}
main{max-width:1180px;margin:0 auto;padding:32px clamp(16px,4vw,48px) 64px}
h1{font-size:1.75rem;line-height:1.2;margin:0 0 8px;letter-spacing:.01em}
h2{font-size:1.1rem;margin:0 0 4px;line-height:1.3}
p.lede{color:var(--shade);max-width:68ch;margin:0 0 24px}
p.notice{border-left:3px solid var(--cyan);padding:8px 14px;background:var(--tile);max-width:80ch}
form.filter{display:flex;flex-wrap:wrap;gap:12px;margin:0 0 28px}
input,select,button,textarea{font:inherit;color:var(--bone);background:var(--tile);border:1px solid var(--line);border-radius:4px;padding:8px 12px}
input[type=search]{flex:1 1 240px}
button{cursor:pointer;border-color:var(--cyan-side);color:var(--cyan)}
button:hover{background:#18202c}
ul.levels{list-style:none;margin:0;padding:0;display:grid;grid-template-columns:repeat(auto-fill,minmax(270px,1fr));gap:20px}
ul.levels li{background:var(--tile);border:1px solid var(--line);display:flex;flex-direction:column}
ul.levels img.cover{display:block;width:100%;height:auto;aspect-ratio:9/16;object-fit:cover;background:#07080C}
ul.levels .body{padding:14px 16px 16px;display:flex;flex-direction:column;gap:6px;flex:1}
ul.levels h2 a{color:var(--bone);text-decoration:none}
ul.levels h2 a:hover{color:var(--cyan)}
.meta{color:var(--shade);font-size:.9rem}
.tags{display:flex;flex-wrap:wrap;gap:6px;margin-top:auto;padding-top:8px}
.tag{font-size:.75rem;letter-spacing:.04em;text-transform:uppercase;border:1px solid var(--line);padding:2px 8px;color:var(--shade)}
.tag.kit{border-color:var(--cyan-side);color:var(--cyan)}
.level{display:grid;grid-template-columns:minmax(220px,340px) 1fr;gap:32px;align-items:start}
.level img.cover{width:100%;height:auto;display:block;border:1px solid var(--line)}
.frames{display:grid;grid-template-columns:repeat(auto-fit,minmax(240px,1fr));gap:12px;margin:28px 0}
.frames img{width:100%;display:block;border:1px solid var(--line)}
dl.facts{display:grid;grid-template-columns:max-content 1fr;gap:4px 20px;margin:16px 0}
dl.facts dt{color:var(--shade)}
dl.facts dd{margin:0}
.reviews blockquote{margin:0 0 12px;padding:10px 14px;background:var(--tile);border-left:3px solid var(--line);white-space:pre-line}
footer.site{border-top:1px solid var(--line);color:var(--shade);font-size:.85rem;padding:24px clamp(16px,4vw,48px)}
table{border-collapse:collapse;width:100%}
td,th{border-bottom:1px solid var(--line);padding:8px 10px;text-align:left;vertical-align:top}
.row{display:flex;flex-wrap:wrap;gap:8px;align-items:center;margin:8px 0}
@media (max-width:720px){.level{grid-template-columns:1fr}header.site nav a{margin-left:12px}}
`;

const clock = (seconds) => `${Math.floor(seconds / 60)}:${String(Math.round(seconds % 60)).padStart(2, '0')}`;
const stars = (level) => {
  const rating = ratingOf(level);
  return rating.count ? `${rating.average.toFixed(1)} / 5 (${rating.count})` : 'Not rated yet';
};

function page(title, body, { description = '' } = {}) {
  return `<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>${e(title)}</title>
${description ? `<meta name="description" content="${e(description)}">` : ''}
<link rel="icon" href="/brand/favicon.svg" type="image/svg+xml">
<link rel="stylesheet" href="/assets/site.css">
</head>
<body>
<header class="site">
<a href="/"><img src="/brand/lockup.svg" alt="Gunkata" width="196" height="44"></a>
<nav><a href="/">Levels</a><a href="/privacy">Privacy</a></nav>
</header>
<main>
${body}
</main>
<footer class="site">An unofficial, free fan project. No game files and no music are hosted here: you supply your own copy of each song.</footer>
</body>
</html>
`;
}

const tagList = (level) => [
  level.requires_modkit ? '<span class="tag kit">Needs mod kit</span>' : '<span class="tag">Stock game</span>',
  ...level.tags.map((tag) => `<span class="tag">${e(tag)}</span>`),
].join('');

/** @param {{levels: object[], total: number}} listing @param {object} query @param {(level, name) => string} url */
export function libraryPage(listing, query, url) {
  const option = (value, label, chosen) => `<option value="${e(value)}"${value === chosen ? ' selected' : ''}>${e(label)}</option>`;
  const labels = { added: 'Newest', title: 'Title', rating: 'Best rated', downloads: 'Most downloaded',
    duration: 'Shortest', tempo: 'Slowest tempo', intensity: 'Hardest workout' };
  const kit = query.modkit === undefined ? '' : query.modkit ? 'yes' : 'no';
  const items = listing.levels.map((level) => `<li>
${level.has_cover ? `<a href="/levels/${e(level.slug)}"><img class="cover" src="${e(url(level, 'cover.png'))}" alt="" loading="lazy"></a>` : ''}
<div class="body">
<h2><a href="/levels/${e(level.slug)}">${e(level.title)}</a></h2>
<div class="meta">${e([level.song.artist, level.song.title].filter(Boolean).join(' – '))}</div>
<div class="meta">${clock(level.duration_seconds)}${level.tempo_bpm ? ` · ${Math.round(level.tempo_bpm)} BPM` : ''} · mapped by ${e(level.mapper || 'unknown')}</div>
<div class="meta">${e(stars(level))} · ${level.downloads} download${level.downloads === 1 ? '' : 's'}</div>
<div class="tags">${tagList(level)}</div>
</div>
</li>`).join('\n');
  return page('Gunkata levels', `<h1>Levels</h1>
<p class="lede">Levels choreographed to the beat, shared without their songs. Install them with the Gunkata desktop app, which checks your own copy of the song against the level and lines it up.</p>
<form class="filter" method="get" action="/">
<input type="search" name="q" value="${e(query.q ?? '')}" placeholder="Search title, song, artist, mapper or tag" aria-label="Search">
<select name="sort" aria-label="Sort by">${SORT_KEYS.map((key) => option(key, labels[key], listing.sort)).join('')}</select>
<select name="modkit" aria-label="Game version">${option('', 'Any game', kit)}${option('no', 'Stock game only', kit)}${option('yes', 'Needs mod kit', kit)}</select>
<button type="submit">Show</button>
</form>
${listing.levels.length ? `<ul class="levels">\n${items}\n</ul>` : '<p class="notice">No level matches.</p>'}
<p class="meta">${listing.total} level${listing.total === 1 ? '' : 's'}</p>`,
  { description: 'Browse levels for the Gunkata level builder: charts, scenery and set pieces, shared without audio.' });
}

export function levelPage(level, reviews, url, downloadUrl) {
  const workout = level.workout ? `<dt>Workout</dt><dd>${level.workout.squats_per_minute} squats, ${level.workout.leans_per_minute} leans and ${level.workout.strikes_per_minute} strikes a minute</dd>` : '';
  const source = level.source_url
    ? `<p>Charted to this recording: <a rel="noopener nofollow ugc" href="${e(level.source_url)}">${e(level.source_url)}</a></p>`
    : '<p class="meta">No link to the charted recording yet.</p>';
  const frames = level.previews.map((name) => `<img src="${e(url(level, name))}" alt="Preview frame" loading="lazy">`).join('');
  const shown = reviews.map((review) => `<blockquote>${review.stars ? `<span class="meta">${review.stars} / 5</span>\n` : ''}${e(review.body)}</blockquote>`).join('\n');
  return page(`${level.title} – Gunkata levels`, `<div class="level">
${level.has_cover ? `<img class="cover" src="${e(url(level, 'cover.png'))}" alt="Cover of ${e(level.title)}">` : '<div></div>'}
<div>
<h1>${e(level.title)}</h1>
<p class="lede">${e(level.description)}</p>
<div class="tags">${tagList(level)}</div>
<dl class="facts">
<dt>Song</dt><dd>${e([level.song.artist, level.song.title].filter(Boolean).join(' – '))}</dd>
<dt>Mapped by</dt><dd>${e(level.mapper || 'unknown')}</dd>
<dt>Length</dt><dd>${clock(level.duration_seconds)}${level.tempo_bpm ? ` at ${Math.round(level.tempo_bpm)} BPM` : ''}</dd>
${workout}
<dt>Rating</dt><dd>${e(stars(level))}</dd>
<dt>Downloads</dt><dd>${level.downloads}</dd>
${level.added ? `<dt>Added</dt><dd>${e(level.added)}</dd>` : ''}
${level.requires.length ? `<dt>Needs</dt><dd>${e(level.requires.join(', '))}${level.modkit_game_version ? ` (game ${e(level.modkit_game_version)})` : ''}</dd>` : ''}
</dl>
${source}
<p><a href="${e(downloadUrl)}" rel="nofollow">Download the level pack</a> <span class="meta">(${Math.round(level.level_bytes / 1024)} KB, no audio, no game data)</span></p>
<p class="meta">The pack is installed with the Gunkata desktop app and your own copy of the song. Ratings are given in the app.</p>
</div>
</div>
<div class="frames">${frames}</div>
${shown ? `<section class="reviews"><h2>Reviews</h2>\n${shown}</section>` : ''}`,
  { description: level.description.slice(0, 200) });
}

export function privacyPage() {
  return page('Privacy – Gunkata levels', `<h1>Privacy</h1>\n${PRIVACY_NOTE.map((text) => `<p>${e(text)}</p>`).join('\n')}`);
}

export function notFoundPage() {
  return page('Not found – Gunkata levels', '<h1>Not found</h1><p class="lede">There is no such page. <a href="/">Back to the levels.</a></p>');
}

export function maintainerPage() {
  return page('Maintainer – Gunkata levels', `<h1>Maintainer review</h1>
<p class="lede">Enter the maintainer token. It is kept in this tab only and is sent to this server and nowhere else.</p>
<div class="row"><input id="token" type="password" autocomplete="off" aria-label="Maintainer token" size="48"><button id="load" type="button">Load</button><span id="state" class="meta" role="status"></span></div>
<h2>Pending submissions</h2>
<table><thead><tr><th>Level</th><th>Details</th><th>Decision</th></tr></thead><tbody id="submissions"></tbody></table>
<h2>Pending reviews</h2>
<table><thead><tr><th>Level</th><th>Review</th><th>Decision</th></tr></thead><tbody id="reviews"></tbody></table>
<script src="/assets/maintainer.js" defer></script>`);
}

// The maintainer page's script. It builds the page with textContent only: nothing a submitter
// wrote is ever parsed as markup.
export const MAINTAINER_JS = `
'use strict';
const $ = (id) => document.getElementById(id);
const token = $('token');
token.value = sessionStorage.getItem('maintainer-token') || '';
async function call(method, path, body) {
  const response = await fetch('/v1/maintainer' + path, { method, headers: { authorization: 'Bearer ' + token.value,
    ...(body ? { 'content-type': 'application/json' } : {}) }, body: body ? JSON.stringify(body) : undefined });
  if (!response.ok) {
    const problem = await response.json().catch(() => ({}));
    throw new Error((problem.error && problem.error.message) || ('HTTP ' + response.status));
  }
  return response;
}
function cell(row, text) { const td = document.createElement('td'); td.textContent = text; row.append(td); return td; }
function button(label, action) {
  const item = document.createElement('button'); item.type = 'button'; item.textContent = label;
  item.addEventListener('click', async () => {
    item.disabled = true;
    try { await action(); await load(); } catch (error) { $('state').textContent = error.message; item.disabled = false; }
  });
  return item;
}
async function download(id, slug) {
  const response = await call('GET', '/submissions/' + id + '/bundle');
  const link = document.createElement('a');
  link.href = URL.createObjectURL(await response.blob()); link.download = slug + '.submission.zip'; link.click();
  URL.revokeObjectURL(link.href);
}
async function load() {
  sessionStorage.setItem('maintainer-token', token.value);
  $('state').textContent = 'Loading';
  const submissions = (await (await call('GET', '/submissions?status=pending')).json()).submissions;
  const reviews = (await (await call('GET', '/reviews?status=pending')).json()).reviews;
  $('submissions').replaceChildren(...submissions.map((item) => {
    const row = document.createElement('tr');
    cell(row, item.title + '\\n' + item.slug + (item.summary.replaces_existing ? '\\n(replaces a listed level)' : '')).style.whiteSpace = 'pre-line';
    const s = item.summary;
    cell(row, [s.song.artist + ' - ' + s.song.title, 'mapped by ' + s.mapper, Math.round(s.duration_seconds) + ' s',
      s.requires.length ? 'needs ' + s.requires.join(', ') : 'stock game', 'source: ' + (s.source_url || 'none'),
      'audio: ' + item.audio_state, s.description].join('\\n')).style.whiteSpace = 'pre-line';
    const actions = cell(row, '');
    const reason = document.createElement('input'); reason.placeholder = 'Reason, if rejecting'; reason.maxLength = 500;
    actions.append(button('Download', () => download(item.id, item.slug)),
      button('Accept', () => call('POST', '/submissions/' + item.id + '/accept')), reason,
      button('Reject', () => call('POST', '/submissions/' + item.id + '/reject', { reason: reason.value })));
    return row;
  }));
  $('reviews').replaceChildren(...reviews.map((item) => {
    const row = document.createElement('tr');
    cell(row, item.level + (item.stars ? ' (' + item.stars + '/5)' : ''));
    cell(row, item.body).style.whiteSpace = 'pre-line';
    cell(row, '').append(button('Approve', () => call('POST', '/reviews/' + item.id + '/approve')),
      button('Reject', () => call('POST', '/reviews/' + item.id + '/reject')));
    return row;
  }));
  $('state').textContent = submissions.length + ' submissions, ' + reviews.length + ' reviews waiting';
}
$('load').addEventListener('click', () => load().catch((error) => { $('state').textContent = error.message; }));
`;
