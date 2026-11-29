// Every rate limit, and that nothing identifying is kept in the counters.
import test from 'node:test';
import assert from 'node:assert/strict';
import { DEFAULT_RATE_LIMITS, loadConfig } from '../src/config.js';
import { INSTALL_A, makeApp, makeBundle } from './helpers.js';

const install = (index) => `install-${String(index).padStart(22, '0')}`;
const limits = (overrides) => ({ RATE_LIMITS: JSON.stringify(overrides) });
const rating = (stars = 5) => ({ json: { stars } });

function assertLimited(response, name) {
  assert.equal(response.status, 429);
  assert.equal(response.data.error.code, 'rate_limited');
  assert.equal(response.data.error.limit, name);
  assert.ok(Number(response.headers.get('retry-after')) >= 1);
  assert.equal(response.headers.get('cache-control'), 'no-store');
}

test('rating_install: one installation may write only so often, from any address', async () => {
  const { call, addLevel, clock } = await makeApp(limits({ rating_install: [3, 3600] }));
  await addLevel();
  const path = '/v1/levels/test-level/rating';
  for (let index = 0; index < 3; index += 1) {
    assert.equal((await call('PUT', path, { as: { install: INSTALL_A, ip: `198.51.100.${index}` }, ...rating() })).status, 200);
  }
  assertLimited(await call('PUT', path, { as: { install: INSTALL_A, ip: '198.51.100.99' }, ...rating() }), 'rating_install');
  assert.equal((await call('PUT', path, { as: { install: install(2), ip: '198.51.100.98' }, ...rating() })).status, 200,
    'another installation is not affected');
  clock.now += 3600;
  assert.equal((await call('PUT', path, { as: { install: INSTALL_A }, ...rating() })).status, 200, 'the window passes');
});

test('rating_ip: one address may write only so often, under any installation id', async () => {
  const { call, addLevel } = await makeApp(limits({ rating_ip: [4, 3600] }));
  await addLevel();
  const path = '/v1/levels/test-level/rating';
  for (let index = 0; index < 4; index += 1) {
    assert.equal((await call('PUT', path, { as: { install: install(index) }, ...rating() })).status, 200);
  }
  assertLimited(await call('PUT', path, { as: { install: install(9) }, ...rating() }), 'rating_ip');
  assertLimited(await call('DELETE', path, { as: { install: install(1) } }), 'rating_ip');
  assert.equal((await call('PUT', path, { as: { install: install(9), ip: '198.51.100.1' }, ...rating() })).status, 200);
});

test('rating_new_installs_ip: made-up installation ids from one address stop counting', async () => {
  const { call, addLevel } = await makeApp(limits({ rating_new_installs_ip: [3, 86400] }));
  await addLevel();
  const path = '/v1/levels/test-level/rating';
  for (let index = 0; index < 3; index += 1) {
    assert.equal((await call('PUT', path, { as: { install: install(index) }, ...rating(1) })).status, 200);
  }
  assertLimited(await call('PUT', path, { as: { install: install(7) }, ...rating(1) }), 'rating_new_installs_ip');
  assert.equal((await call('GET', '/v1/levels/test-level')).data.level.rating.count, 3, 'the refused rating was not stored');
  assert.equal((await call('PUT', path, { as: { install: install(0) }, ...rating(2) })).status, 200,
    'an installation that already rated may still change its rating');
});

test('review_install and review_ip', async () => {
  const one = await makeApp(limits({ review_install: [2, 86400] }));
  await one.addLevel();
  const path = '/v1/levels/test-level/rating';
  const review = { json: { stars: 4, review: 'Good.' } };
  for (let index = 0; index < 2; index += 1) assert.equal((await one.call('PUT', path, { as: { install: INSTALL_A }, ...review })).status, 200);
  assertLimited(await one.call('PUT', path, { as: { install: INSTALL_A }, ...review }), 'review_install');
  assert.equal((await one.call('PUT', path, { as: { install: INSTALL_A }, ...rating() })).status, 200, 'a bare rating still goes through');

  const two = await makeApp(limits({ review_ip: [2, 86400] }));
  await two.addLevel();
  for (let index = 0; index < 2; index += 1) assert.equal((await two.call('PUT', path, { as: { install: install(index) }, ...review })).status, 200);
  assertLimited(await two.call('PUT', path, { as: { install: install(5) }, ...review }), 'review_ip');
});

test('submission_install, submission_ip and submission_global are counted before the body is read', async () => {
  const bundle = (index) => makeBundle({ manifest: (m) => { m.slug = `level-${index}`; } });
  const byInstall = await makeApp(limits({ submission_install: [2, 86400] }));
  for (let index = 0; index < 2; index += 1) assert.equal((await byInstall.submit(bundle(index), { install: INSTALL_A, ip: `198.51.100.${index}` })).status, 201);
  assertLimited(await byInstall.submit(bundle(3), { install: INSTALL_A, ip: '198.51.100.50' }), 'submission_install');

  const byAddress = await makeApp(limits({ submission_ip: [2, 86400] }));
  for (let index = 0; index < 2; index += 1) assert.equal((await byAddress.submit(bundle(index), { install: install(index) })).status, 201);
  assertLimited(await byAddress.submit(bundle(3), { install: install(3) }), 'submission_ip');

  const global = await makeApp(limits({ submission_global: [2, 86400] }));
  for (let index = 0; index < 2; index += 1) assert.equal((await global.submit(bundle(index), { install: install(index), ip: `198.51.100.${index}` })).status, 201);
  assertLimited(await global.submit(bundle(3), { install: install(3), ip: '198.51.100.3' }), 'submission_global');

  // Refused uploads count too, and the limit is reached without the server reading a body.
  const junk = await makeApp(limits({ submission_ip: [1, 86400] }));
  assert.equal((await junk.submit(Buffer.from('PK\u0003\u0004 junk junk junk junk junk'))).status, 422);
  const response = await junk.app.request('https://levels.test/v1/submissions', { method: 'POST', duplex: 'half',
    headers: { 'x-real-ip': '203.0.113.7', 'x-gunkata-install': INSTALL_A, 'content-type': 'application/zip', 'content-length': '50' },
    body: new ReadableStream({ pull() { throw new Error('the body was read'); } }) });
  assert.equal(response.status, 429);
});

test('download_ip', async () => {
  const { call, addLevel } = await makeApp(limits({ download_ip: [3, 3600] }));
  await addLevel();
  for (let index = 0; index < 3; index += 1) assert.equal((await call('GET', '/v1/levels/test-level/download')).status, 200);
  assertLimited(await call('GET', '/v1/levels/test-level/download'), 'download_ip');
  assert.equal((await call('GET', '/v1/levels/test-level/download', { as: { ip: '198.51.100.1' } })).status, 200);
});

test('status_ip: guessing status tokens is limited', async () => {
  const { call, submit } = await makeApp(limits({ status_ip: [3, 3600] }));
  const sent = await submit(makeBundle());
  for (let index = 0; index < 3; index += 1) assert.equal((await call('GET', `/v1/submissions/${sent.data.id}`, { as: { token: 'guess' } })).status, 404);
  assertLimited(await call('GET', `/v1/submissions/${sent.data.id}`, { as: { token: sent.data.status_token } }), 'status_ip');
});

test('read_ip: reads that cannot be cached are limited', async () => {
  const { call, addLevel } = await makeApp(limits({ read_ip: [2, 600] }));
  await addLevel();
  for (let index = 0; index < 2; index += 1) assert.equal((await call('GET', '/v1/levels/test-level/rating', { as: { install: INSTALL_A } })).status, 200);
  assertLimited(await call('GET', '/v1/levels/test-level/rating', { as: { install: INSTALL_A } }), 'read_ip');
  assert.equal((await call('GET', '/v1/levels')).status, 200, 'cacheable reads are served by the CDN and are not counted');
});

test('maintainer_failures_ip: wrong maintainer tokens lock that address out, even for the right token', async () => {
  const { call, clock } = await makeApp(limits({ maintainer_failures_ip: [3, 900] }));
  const path = '/v1/maintainer/submissions';
  for (let index = 0; index < 3; index += 1) assert.equal((await call('GET', path, { as: { token: `guess-${index}` } })).status, 401);
  const locked = await call('GET', path, { as: { maintainer: true } });
  assert.equal(locked.status, 429);
  assert.equal((await call('GET', path, { as: { maintainer: true, ip: '198.51.100.1' } })).status, 200, 'another address is not locked');
  clock.now += 900;
  assert.equal((await call('GET', path, { as: { maintainer: true } })).status, 200);
  // Right tokens never count towards the lock.
  for (let index = 0; index < 10; index += 1) assert.equal((await call('GET', path, { as: { maintainer: true } })).status, 200);
});

test('the address is taken from the platform header only when the proxy is trusted', async () => {
  const trusted = await makeApp(limits({ download_ip: [1, 3600] }));
  await trusted.addLevel();
  assert.equal((await trusted.call('GET', '/v1/levels/test-level/download', { as: { ip: '198.51.100.1' } })).status, 200);
  assert.equal((await trusted.call('GET', '/v1/levels/test-level/download', { as: { ip: '198.51.100.2' } })).status, 200);
  // Not trusted: a client cannot dodge the limit by inventing the header.
  const direct = await makeApp({ ...limits({ download_ip: [1, 3600] }), TRUST_PROXY: '0' });
  await direct.addLevel();
  assert.equal((await direct.call('GET', '/v1/levels/test-level/download', { as: { ip: '198.51.100.1' } })).status, 200);
  assert.equal((await direct.call('GET', '/v1/levels/test-level/download', { as: { ip: '198.51.100.2' } })).status, 429);
});

test('counters hold keyed hashes that change daily, and are deleted when their window has passed', async () => {
  const { call, addLevel, store, clock } = await makeApp();
  await addLevel();
  await call('PUT', '/v1/levels/test-level/rating', { as: { install: INSTALL_A, ip: '203.0.113.77' }, ...rating() });
  await call('GET', '/v1/levels/test-level/download', { as: { ip: '203.0.113.77' } });
  const rows = async (table) => (await store.db.execute(`SELECT * FROM ${table}`)).rows.map((row) => JSON.stringify({ ...row }));
  const today = (await rows('rate_limits')).join('\n') + (await rows('download_marks')).join('\n');
  assert.ok((await rows('rate_limits')).length >= 3);
  assert.ok(!today.includes('203.0.113.77') && !today.includes(INSTALL_A));

  // The same address gives different keys the next day.
  const keyOf = async () => (await store.db.execute("SELECT key FROM rate_limits WHERE key LIKE 'download_ip:%' ORDER BY window_start DESC")).rows[0].key;
  const first = await keyOf();
  clock.now += 86400;
  await call('GET', '/v1/levels/test-level/download', { as: { ip: '203.0.113.77' } });
  assert.notEqual(await keyOf(), first);

  // Any request more than an hour later sweeps what has expired.
  clock.now += 3 * 86400;
  await call('GET', '/v1/config');
  assert.deepEqual(await rows('rate_limits'), []);
  assert.deepEqual(await rows('download_marks'), []);
  assert.equal((await call('GET', '/v1/levels/test-level')).data.level.downloads, 2, 'the totals stay');
});

test('configuration is checked when the server starts', () => {
  assert.deepEqual(loadConfig({}).rateLimits, { ...DEFAULT_RATE_LIMITS });
  assert.deepEqual(loadConfig(limits({ download_ip: [5, 60] })).rateLimits.download_ip, [5, 60]);
  assert.throws(() => loadConfig(limits({ unknown: [1, 1] })), /known counter/);
  assert.throws(() => loadConfig(limits({ download_ip: 'many' })), /known counter/);
  assert.throws(() => loadConfig({ VERCEL_ENV: 'production' }), /HASH_SECRET/);
  assert.throws(() => loadConfig({ VERCEL_ENV: 'production', HASH_SECRET: 'short' }), /HASH_SECRET/);
  assert.throws(() => loadConfig({ MAINTAINER_TOKEN_SHA256: 'the-token-itself' }), /SHA-256/);
  assert.throws(() => loadConfig({ FILES_MODE: 'static' }), /STATIC_BASE_URL/);
  assert.throws(() => loadConfig({ FILES_MODE: 'elsewhere' }), /FILES_MODE/);
  const config = loadConfig({ VERCEL: '1', VERCEL_ENV: 'production', HASH_SECRET: 'x'.repeat(40) });
  assert.equal(config.trustProxy, true);
  assert.equal(config.allowClearedAudio, false);
  assert.equal(config.disableUploads, false);
  assert.equal(config.requireSource, true);
  assert.equal(config.github, null);
});
