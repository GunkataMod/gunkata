// The public endpoints: config, levels, files, downloads, ratings, reviews, pages.
import test from 'node:test';
import assert from 'node:assert/strict';
import { INSTALL_A, INSTALL_B, makeApp } from './helpers.js';

const A = { install: INSTALL_A };
const B = { install: INSTALL_B, ip: '203.0.113.8' };

test('GET /v1/config and /config.json describe the server', async () => {
  const { call, addLevel } = await makeApp({ MOTD: 'Welcome', MIN_APP_VERSION: '0.3.0' });
  await addLevel();
  for (const path of ['/v1/config', '/config.json']) {
    const { status, data, headers } = await call('GET', path);
    assert.equal(status, 200);
    assert.equal(data.api_base, 'https://levels.test/v1');
    assert.equal(data.index_version, 1);
    assert.equal(data.min_app_version, '0.3.0');
    assert.equal(data.motd, 'Welcome');
    assert.deepEqual(data.features, { ratings: true, reviews: true, submissions: true, cleared_audio: false });
    assert.deepEqual(data.library, { mode: 'store', static_index_url: null, web: 'https://levels.test' });
    assert.equal(data.limits.submission_bytes, 4_000_000);
    assert.equal(data.limits.audio_bytes, 0);
    assert.match(headers.get('cache-control'), /s-maxage=60/);
    assert.equal(headers.get('access-control-allow-origin'), '*');
  }
});

test('the config document names the static index in the hybrid layout', async () => {
  const { call } = await makeApp({ FILES_MODE: 'static', STATIC_BASE_URL: 'https://owner.github.io/gunkata-levels/' });
  const { data } = await call('GET', '/v1/config');
  assert.deepEqual(data.library, { mode: 'static', static_index_url: 'https://owner.github.io/gunkata-levels/index.json',
    web: 'https://levels.test' });
});

test('GET /healthz answers when the database does', async () => {
  const { call } = await makeApp();
  assert.deepEqual((await call('GET', '/healthz')).data, { ok: true });
});

test('GET /v1/levels lists, searches, filters and sorts', async () => {
  const { call, addLevel, store, clock } = await makeApp();
  await addLevel('alpha-run', { title: 'Alpha Run', song: { title: 'First', artist: 'Ann' }, tags: ['city'], added: '2026-01-01', duration_seconds: 60 });
  await addLevel('beta-climb', { title: 'Beta Climb', song: { title: 'Second', artist: 'Bob' }, tags: ['hotel'], added: '2026-03-01',
    requires: ['obstacleSet:Hidden'], modkit: { game_version: '1.6.0.2' }, tempo_bpm: 150 });
  await addLevel('gamma-dash', { title: 'Gamma Dash', mapper: 'Zed', added: '2026-02-01', tempo_bpm: 90 });
  await store.putRating('alpha-run', 'h1', 5, clock.now);
  await store.putRating('beta-climb', 'h1', 2, clock.now);
  await store.countDownload('gamma-dash', 'h1', clock.now);

  const slugs = async (query) => (await call('GET', `/v1/levels${query}`)).data.levels.map((level) => level.slug);
  assert.deepEqual(await slugs(''), ['beta-climb', 'gamma-dash', 'alpha-run']); // newest first
  assert.deepEqual(await slugs('?sort=title'), ['alpha-run', 'beta-climb', 'gamma-dash']);
  assert.deepEqual(await slugs('?sort=title&order=desc'), ['gamma-dash', 'beta-climb', 'alpha-run']);
  assert.deepEqual(await slugs('?sort=rating'), ['alpha-run', 'gamma-dash', 'beta-climb']);
  assert.deepEqual((await slugs('?sort=downloads'))[0], 'gamma-dash');
  assert.deepEqual(await slugs('?sort=tempo'), ['gamma-dash', 'alpha-run', 'beta-climb']);
  assert.deepEqual(await slugs('?q=bob'), ['beta-climb']);
  assert.deepEqual(await slugs('?q=zed'), ['gamma-dash']);
  assert.deepEqual(await slugs('?q=100%25'), []); // "%" is text, not a wildcard
  assert.deepEqual(await slugs('?tag=hotel'), ['beta-climb']);
  assert.deepEqual(await slugs('?modkit=yes'), ['beta-climb']);
  assert.deepEqual(await slugs('?modkit=no&sort=title'), ['alpha-run', 'gamma-dash']);
  assert.deepEqual(await slugs('?limit=1&offset=1&sort=title'), ['beta-climb']);

  const { data } = await call('GET', '/v1/levels?sort=title');
  assert.equal(data.total, 3);
  const first = data.levels[0];
  assert.deepEqual(first.rating, { average: 5, count: 1 });
  assert.deepEqual(first.song, { title: 'First', artist: 'Ann' });
  assert.equal(first.requires_modkit, false);
  assert.equal(data.levels[1].requires_modkit, true);
  assert.equal(data.levels[1].modkit_game_version, '1.6.0.2');
  assert.equal(typeof first.workout.intensity, 'number');
  assert.deepEqual(first.source, { kind: 'link', url: 'https://example.com/music/test-song' });
  assert.equal(first.urls.download, 'https://levels.test/v1/levels/alpha-run/download');
  assert.equal(first.urls.cover, 'https://levels.test/v1/levels/alpha-run/files/cover.png');
  assert.equal(first.urls.previews.length, 2);

  for (const bad of ['?sort=price', '?order=up', '?modkit=maybe', '?limit=ten', '?tag=Not%20A%20Tag']) {
    const response = await call('GET', `/v1/levels${bad}`);
    assert.equal(response.status, 400, bad);
    assert.equal(response.data.error.code, 'bad_query');
  }
});

test('GET /v1/levels/:slug gives one level; unknown and unlisted ones are not found', async () => {
  const { call, addLevel, store, clock } = await makeApp();
  await addLevel();
  const found = await call('GET', '/v1/levels/test-level');
  assert.equal(found.status, 200);
  assert.equal(found.data.level.title, 'Test Song - Test Level');
  assert.equal(found.data.level.level_sha256.length, 64);
  assert.equal((await call('GET', '/v1/levels/nope')).data.error.code, 'no_such_level');
  assert.equal((await call('GET', '/v1/levels/..%2F..%2Fetc')).status, 404);
  await store.setLevelStatus('test-level', 'unlisted', clock.now);
  for (const path of ['', '/download', '/files/cover.png', '/reviews']) {
    assert.equal((await call('GET', `/v1/levels/test-level${path}`)).status, 404, path);
  }
  assert.deepEqual((await call('GET', '/v1/levels')).data.levels, []);
  assert.deepEqual((await call('GET', '/v1/stats')).data.levels, {});
});

test('GET /v1/levels/:slug/files/:name serves the manifest and images and nothing else', async () => {
  const { call, addLevel } = await makeApp();
  const manifest = await addLevel();
  const served = await call('GET', '/v1/levels/test-level/files/manifest.json');
  assert.equal(served.status, 200);
  assert.equal(served.data.slug, manifest.slug);
  const cover = await call('GET', '/v1/levels/test-level/files/cover.png');
  assert.equal(cover.headers.get('content-type'), 'image/png');
  assert.equal(cover.headers.get('x-content-type-options'), 'nosniff');
  assert.equal(cover.data.subarray(1, 4).toString(), 'PNG');
  assert.equal((await call('GET', '/v1/levels/test-level/files/preview-2.png')).status, 200);
  for (const name of ['preview-9.png', 'level.gunkata.zip', 'audio.ogg', '..%2Fmanifest.json']) {
    assert.equal((await call('GET', `/v1/levels/test-level/files/${name}`)).status, 404, name);
  }
});

test('GET /v1/levels/:slug/download sends the pack and counts once per installation and day', async () => {
  const { call, addLevel, clock } = await makeApp();
  const manifest = await addLevel();
  const downloads = async () => (await call('GET', '/v1/levels/test-level')).data.level.downloads;
  const first = await call('GET', '/v1/levels/test-level/download', { as: A });
  assert.equal(first.status, 200);
  assert.equal(first.data.length, manifest.files.level_bytes);
  assert.equal(first.headers.get('x-level-sha256'), manifest.files.level_sha256);
  assert.match(first.headers.get('content-disposition'), /test-level\.gunkata\.zip/);
  await call('GET', '/v1/levels/test-level/download', { as: A });
  assert.equal(await downloads(), 1, 'the same installation on the same day counts once');
  await call('GET', '/v1/levels/test-level/download', { as: B });
  assert.equal(await downloads(), 2, 'another installation counts');
  await call('GET', '/v1/levels/test-level/download', { as: { ip: '198.51.100.1' } });
  await call('GET', '/v1/levels/test-level/download', { as: { ip: '198.51.100.1' } });
  assert.equal(await downloads(), 3, 'without an installation id, once per address and day');
  clock.now += 86400;
  await call('GET', '/v1/levels/test-level/download', { as: A });
  assert.equal(await downloads(), 4, 'the next day counts again');
  assert.equal((await call('GET', '/v1/levels/test-level/download', { as: { install: 'short' } })).data.error.code,
    'bad_installation_id');
});

test('in the hybrid layout downloads and files redirect to the static site, and are still counted', async () => {
  const { call, store, clock } = await makeApp({ FILES_MODE: 'static', STATIC_BASE_URL: 'https://owner.github.io/gunkata-levels' });
  const { levelFromIndexEntry } = await import('../src/levels.js');
  await store.upsertLevel({ ...levelFromIndexEntry({ slug: 'far-level', title: 'Far', song: {}, duration_seconds: 90,
    level_sha256: 'c'.repeat(64), level_bytes: 1234, cover: 'far-level/cover.png', previews: ['far-level/preview-1.png'] }),
  status: 'listed' }, clock.now);
  const download = await call('GET', '/v1/levels/far-level/download', { as: A });
  assert.equal(download.status, 302);
  assert.equal(download.headers.get('location'), 'https://owner.github.io/gunkata-levels/far-level/level.gunkata.zip');
  assert.equal(download.headers.get('cache-control'), 'no-store');
  const cover = await call('GET', '/v1/levels/far-level/files/cover.png');
  assert.equal(cover.headers.get('location'), 'https://owner.github.io/gunkata-levels/far-level/cover.png');
  const { level } = (await call('GET', '/v1/levels/far-level')).data;
  assert.equal(level.downloads, 1);
  assert.equal(level.urls.cover, 'https://owner.github.io/gunkata-levels/far-level/cover.png');
  assert.equal(level.urls.manifest, 'https://owner.github.io/gunkata-levels/far-level/manifest.json');
  assert.equal(level.urls.download, 'https://levels.test/v1/levels/far-level/download');
});

test('ratings: one per installation, updatable, removable, averaged', async () => {
  const { call, addLevel, store } = await makeApp();
  await addLevel();
  const path = '/v1/levels/test-level/rating';
  const put = await call('PUT', path, { as: A, json: { stars: 4 } });
  assert.equal(put.status, 200);
  assert.deepEqual(put.data, { rating: { stars: 4 }, review: null, level: { rating: { average: 4, count: 1 } } });
  assert.equal(put.headers.get('access-control-allow-origin'), null, 'writes carry no CORS header');
  assert.deepEqual((await call('PUT', path, { as: B, json: { stars: 1 } })).data.level.rating, { average: 2.5, count: 2 });
  assert.deepEqual((await call('PUT', path, { as: A, json: { stars: 5 } })).data.level.rating, { average: 3, count: 2 },
    'a second rating from the same installation replaces the first');
  const own = await call('GET', path, { as: A });
  assert.equal(own.data.rating.stars, 5);
  assert.equal(own.headers.get('cache-control'), 'no-store');
  assert.equal((await call('GET', path, { as: { install: 'install-cccccccccccccccccccccc' } })).data.rating, null);
  assert.deepEqual((await call('GET', '/v1/stats')).data.levels, { 'test-level': { rating: { average: 3, count: 2 }, downloads: 0 } });
  const removed = await call('DELETE', path, { as: A });
  assert.deepEqual(removed.data, { removed: true, level: { rating: { average: 1, count: 1 } } });
  assert.equal((await call('DELETE', path, { as: A })).data.removed, false);

  // Only the keyed hash of the installation id is stored.
  const dump = JSON.stringify(await store.exportAll());
  assert.ok(!dump.includes(INSTALL_A) && !dump.includes(INSTALL_B) && !dump.includes('203.0.113'));
});

test('ratings refuse bad input', async () => {
  const { call, addLevel } = await makeApp();
  await addLevel();
  const path = '/v1/levels/test-level/rating';
  for (const stars of [0, 6, 2.5, '5', null]) {
    const response = await call('PUT', path, { as: A, json: { stars } });
    assert.equal(response.status, 422, String(stars));
    assert.equal(response.data.error.code, 'bad_rating');
  }
  assert.equal((await call('PUT', path, { json: { stars: 5 } })).data.error.code, 'bad_installation_id');
  assert.equal((await call('PUT', path, { as: { install: 'has spaces and is long enough' }, json: { stars: 5 } })).status, 400);
  assert.equal((await call('PUT', '/v1/levels/nope/rating', { as: A, json: { stars: 5 } })).status, 404);
  assert.equal((await call('PUT', path, { as: A, body: Buffer.from('stars=5'), headers: { 'content-type': 'text/plain' } })).status, 415);
  assert.equal((await call('PUT', path, { as: A, body: Buffer.from('[5]'), headers: { 'content-type': 'application/json' } })).data.error.code, 'bad_json');
  assert.equal((await call('PUT', path, { as: A, body: Buffer.alloc(20000, 0x20), headers: { 'content-type': 'application/json' } })).status, 413);
  assert.equal((await call('PUT', path, { as: A, json: { stars: 5, review: 'x'.repeat(501) } })).data.error.code, 'bad_review');
  assert.equal((await call('PUT', path, { as: A, json: { stars: 5, review: 7 } })).data.error.code, 'bad_review');
});

test('reviews are held for moderation and cleaned', async () => {
  const { call, addLevel } = await makeApp();
  await addLevel();
  const path = '/v1/levels/test-level/rating';
  const text = '  Great <b>flow</b>‮\u0000 in the   chorus.\r\n\r\n\r\n\r\nSecond line.  ';
  const put = await call('PUT', path, { as: A, json: { stars: 5, review: text } });
  assert.deepEqual(put.data.review, { status: 'pending' });
  assert.deepEqual((await call('GET', '/v1/levels/test-level/reviews')).data.reviews, [], 'invisible until approved');
  assert.deepEqual((await call('GET', path, { as: A })).data.review,
    { body: 'Great <b>flow</b> in the chorus.\n\nSecond line.', status: 'pending' });

  const pending = (await call('GET', '/v1/maintainer/reviews', { as: { maintainer: true } })).data.reviews;
  assert.equal(pending.length, 1);
  assert.equal(pending[0].stars, 5);
  assert.equal((await call('POST', `/v1/maintainer/reviews/${pending[0].id}/approve`, { as: { maintainer: true } })).data.status, 'approved');
  const shown = (await call('GET', '/v1/levels/test-level/reviews')).data.reviews;
  assert.equal(shown.length, 1);
  assert.deepEqual(Object.keys(shown[0]).sort(), ['body', 'created_at', 'stars']);

  // The page shows it escaped.
  const page = (await call('GET', '/levels/test-level')).data.toString();
  assert.ok(page.includes('Great &lt;b&gt;flow&lt;/b&gt; in the chorus.'));
  assert.ok(!page.includes('<b>flow</b>'));

  // Changing an approved review sends it back to moderation.
  await call('PUT', path, { as: A, json: { stars: 5, review: 'Changed my mind.' } });
  assert.deepEqual((await call('GET', '/v1/levels/test-level/reviews')).data.reviews, []);
  const again = (await call('GET', '/v1/maintainer/reviews', { as: { maintainer: true } })).data.reviews;
  assert.equal((await call('POST', `/v1/maintainer/reviews/${again[0].id}/reject`, { as: { maintainer: true } })).data.status, 'rejected');
  assert.deepEqual((await call('GET', '/v1/levels/test-level/reviews')).data.reviews, []);
  assert.equal((await call('POST', '/v1/maintainer/reviews/nope/approve', { as: { maintainer: true } })).status, 404);

  // Removing the rating removes the review with it.
  await call('DELETE', path, { as: A });
  assert.equal((await call('GET', path, { as: A })).data.review, null);
});

test('kill switches for ratings and reviews, by environment and at run time', async () => {
  const off = await makeApp({ DISABLE_RATINGS: '1' });
  await off.addLevel();
  const refused = await off.call('PUT', '/v1/levels/test-level/rating', { as: A, json: { stars: 5 } });
  assert.equal(refused.status, 503);
  assert.equal(refused.data.error.code, 'ratings_disabled');
  assert.equal((await off.call('GET', '/v1/config')).data.features.ratings, false);

  const noReviews = await makeApp({ DISABLE_REVIEWS: 'true' });
  await noReviews.addLevel();
  const kept = await noReviews.call('PUT', '/v1/levels/test-level/rating', { as: A, json: { stars: 5, review: 'Nice.' } });
  assert.deepEqual(kept.data.review, { status: 'disabled' });
  assert.equal(kept.data.rating.stars, 5);
  assert.deepEqual((await noReviews.call('GET', '/v1/maintainer/reviews', { as: { maintainer: true } })).data.reviews, []);
  assert.equal((await noReviews.call('GET', '/v1/config')).data.features.reviews, false);

  const live = await makeApp();
  await live.addLevel();
  const changed = await live.call('PUT', '/v1/maintainer/settings', { as: { maintainer: true },
    json: { ratings_enabled: false, motd: '  Back   soon <script> ', min_app_version: '1.2.0' } });
  assert.equal(changed.data.settings.ratings_enabled, false);
  assert.equal((await live.call('PUT', '/v1/levels/test-level/rating', { as: A, json: { stars: 5 } })).status, 503);
  const config = (await live.call('GET', '/v1/config')).data;
  assert.equal(config.motd, 'Back soon <script>'); // text, shown escaped by whoever shows it
  assert.equal(config.min_app_version, '1.2.0');
  await live.call('PUT', '/v1/maintainer/settings', { as: { maintainer: true }, json: { ratings_enabled: true } });
  assert.equal((await live.call('PUT', '/v1/levels/test-level/rating', { as: A, json: { stars: 5 } })).status, 200);
  for (const json of [{ nope: true }, { motd: 5 }, { uploads_enabled: 'yes' }, { min_app_version: 'new' }]) {
    assert.equal((await live.call('PUT', '/v1/maintainer/settings', { as: { maintainer: true }, json })).data.error.code, 'bad_setting');
  }
  const seen = (await live.call('GET', '/v1/maintainer/settings', { as: { maintainer: true } })).data;
  assert.deepEqual(seen.kill_switches, { uploads: false, reviews: false, ratings: false });
});

test('the pages render, escape what they show and carry a content security policy', async () => {
  const { call, addLevel } = await makeApp();
  await addLevel('test-level', { title: 'Tom & <script>alert(1)</script>', description: 'A "quoted" <i>text</i>.' });
  const home = await call('GET', '/');
  assert.equal(home.status, 200);
  const page = home.data.toString();
  assert.ok(page.includes('Tom &amp; &lt;script&gt;alert(1)&lt;/script&gt;'));
  assert.ok(!page.includes('<script>alert'));
  assert.ok(page.includes('/brand/lockup.svg'));
  assert.match(home.headers.get('content-security-policy'), /default-src 'none'/);
  assert.match(home.headers.get('cache-control'), /s-maxage=300/);
  assert.ok((await call('GET', '/?q=nothing-matches')).data.toString().includes('No level matches.'));
  assert.equal((await call('GET', '/?sort=bogus')).status, 200, 'a bad query falls back to the plain list');

  const detail = (await call('GET', '/levels/test-level')).data.toString();
  assert.ok(detail.includes('A &quot;quoted&quot; &lt;i&gt;text&lt;/i&gt;.'));
  assert.ok(detail.includes('rel="noopener nofollow ugc" href="https://example.com/music/test-song"'));
  assert.equal((await call('GET', '/levels/nope')).status, 404);
  assert.equal((await call('GET', '/nowhere')).status, 404);
  assert.equal((await call('GET', '/v1/nowhere')).data.error.code, 'not_found');

  const privacy = await call('GET', '/privacy');
  assert.ok(privacy.data.toString().includes('keyed hash'));
  assert.ok((await call('GET', '/privacy.txt')).data.toString().startsWith('Gunkata is a free'));
  const maintainer = await call('GET', '/maintainer');
  assert.equal(maintainer.headers.get('cache-control'), 'no-store');
  assert.ok(maintainer.data.toString().includes('/assets/maintainer.js'));
  for (const [path, type] of [['/assets/site.css', 'text/css'], ['/assets/maintainer.js', 'text/javascript'],
    ['/brand/mark.svg', 'image/svg+xml'], ['/brand/lockup.svg', 'image/svg+xml'], ['/brand/favicon.svg', 'image/svg+xml']]) {
    const asset = await call('GET', path);
    assert.equal(asset.status, 200, path);
    assert.ok(asset.headers.get('content-type').startsWith(type), path);
  }
  // The brand colours come from branding/, unchanged.
  assert.ok((await call('GET', '/brand/mark.svg')).data.toString().includes('#2BE4FF'));
  assert.ok((await call('GET', '/robots.txt')).data.toString().includes('Disallow: /v1/'));
  assert.equal((await call('GET', '/favicon.ico')).status, 302);
});

test('an unexpected failure answers 500 without details', async () => {
  const { call, store } = await makeApp();
  const original = console.error;
  console.error = () => {};
  store.listLevels = async () => { throw new Error('secret database detail'); };
  const response = await call('GET', '/v1/levels');
  console.error = original;
  assert.equal(response.status, 500);
  assert.deepEqual(response.data, { error: { code: 'server_error', message: 'The server could not handle the request.' } });
});
