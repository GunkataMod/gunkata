// The parts that talk to other services in production, each against a stand-in: Vercel Blob,
// Turso, GitHub and the static index. None of these tests sends anything anywhere.
import test from 'node:test';
import assert from 'node:assert/strict';
import { mkdtemp, rm } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import path from 'node:path';
import { createClient } from '@libsql/client';
import { VercelBlobFiles } from '../src/files/vercel-blob.js';
import { LocalFiles } from '../src/files/local.js';
import { MemoryFiles } from '../src/files/memory.js';
import { openRemote } from '../src/store/libsql.js';
import { GitHubPublisher } from '../src/publish/github.js';
import { ManualPublisher } from '../src/publish/manual.js';
import { wire } from '../src/wire.js';
import { INSTALL_A, makeApp, makeBundle } from './helpers.js';

const M = { maintainer: true };

/** A stand-in for the @vercel/blob module that records what it was asked. */
function fakeBlobSdk() {
  const blobs = new Map();
  const calls = [];
  return { blobs, calls,
    async put(pathname, body, options) { calls.push(['put', pathname, options]); blobs.set(pathname, Buffer.from(body)); return { pathname }; },
    async get(pathname, options) {
      calls.push(['get', pathname, options]);
      if (!blobs.has(pathname)) return null;
      return { statusCode: 200, stream: new Blob([blobs.get(pathname)]).stream(), blob: { pathname } };
    },
    async del(target) { calls.push(['del', target]); for (const name of [].concat(target)) blobs.delete(name); },
    async list({ prefix, cursor }) {
      calls.push(['list', prefix, cursor]);
      const names = [...blobs.keys()].filter((name) => name.startsWith(prefix)).sort();
      const start = cursor ? Number(cursor) : 0; // two per page, to exercise paging
      return { blobs: names.slice(start, start + 2).map((pathname) => ({ pathname })), hasMore: start + 2 < names.length, cursor: String(start + 2) };
    } };
}

for (const [name, make] of [
  ['MemoryFiles', async () => ({ files: new MemoryFiles(), done: async () => {} })],
  ['LocalFiles', async () => { const dir = await mkdtemp(path.join(tmpdir(), 'gunkata-files-')); return { files: new LocalFiles(dir), done: () => rm(dir, { recursive: true }) }; }],
  ['VercelBlobFiles (stand-in SDK)', async () => ({ files: new VercelBlobFiles({ sdk: fakeBlobSdk(), prefix: 'prod/' }), done: async () => {} })],
]) {
  test(`${name} keeps the file store contract`, async () => {
    const { files, done } = await make();
    try {
      assert.equal(await files.get('submissions/a/cover.png'), null);
      await files.put('submissions/a/cover.png', Buffer.from('one'), 'image/png');
      await files.put('submissions/a/manifest.json', Buffer.from('{}'), 'application/json');
      await files.put('submissions/a/preview-1.png', Buffer.from('p'), 'image/png');
      await files.put('submissions/b/cover.png', Buffer.from('two'), 'image/png');
      await files.put('submissions/a/cover.png', Buffer.from('three'), 'image/png'); // overwrite
      assert.equal((await files.get('submissions/a/cover.png')).toString(), 'three');
      assert.deepEqual(await files.list('submissions/a/'),
        ['submissions/a/cover.png', 'submissions/a/manifest.json', 'submissions/a/preview-1.png']);
      await files.delete('submissions/a/manifest.json');
      assert.equal(await files.deletePrefix('submissions/a/'), 2);
      assert.deepEqual(await files.list('submissions/'), ['submissions/b/cover.png']);
      assert.deepEqual(await files.list('nothing/'), []);
    } finally {
      await done();
    }
  });
}

test('VercelBlobFiles writes private blobs under fixed names and offers a constrained direct upload', async () => {
  const sdk = fakeBlobSdk();
  const tokens = [];
  const clientSdk = { async generateClientTokenFromReadWriteToken(options) { tokens.push(options); return 'vercel_blob_client_token'; } };
  const files = new VercelBlobFiles({ sdk, clientSdk });
  await files.put('levels/x/cover.png', Buffer.from('png'), 'image/png');
  assert.deepEqual(sdk.calls[0], ['put', 'levels/x/cover.png',
    { access: 'private', contentType: 'image/png', addRandomSuffix: false, allowOverwrite: true }]);
  await files.get('levels/x/cover.png');
  assert.deepEqual(sdk.calls[1], ['get', 'levels/x/cover.png', { access: 'private' }]);
  const before = Date.now();
  const upload = await files.directUpload('submissions/a/audio.ogg', { maxBytes: 1000, contentTypes: ['audio/ogg'], validForSeconds: 900 });
  assert.deepEqual(upload, { kind: 'vercel-blob', pathname: 'submissions/a/audio.ogg', client_token: 'vercel_blob_client_token', access: 'private' });
  assert.equal(tokens[0].maximumSizeInBytes, 1000);
  assert.deepEqual(tokens[0].allowedContentTypes, ['audio/ogg']);
  assert.ok(tokens[0].validUntil >= before + 900_000 && tokens[0].validUntil <= Date.now() + 900_000);
});

test('LocalFiles refuses keys that would leave its folder', async () => {
  const dir = await mkdtemp(path.join(tmpdir(), 'gunkata-files-'));
  const files = new LocalFiles(dir);
  for (const key of ['../outside', 'a/../../b', '/etc/passwd', 'a//b', '']) {
    await assert.rejects(files.put(key, Buffer.from('x')), /unsafe file key/, key);
  }
  await rm(dir, { recursive: true });
});

test('openRemote passes the address and token to the client and checks them first', async () => {
  const seen = [];
  const store = openRemote({ url: 'libsql://gunkata-example.turso.io', authToken: 'secret-token' },
    (options) => { seen.push(options); return createClient({ url: ':memory:' }); });
  assert.deepEqual(seen, [{ url: 'libsql://gunkata-example.turso.io', authToken: 'secret-token' }]);
  assert.deepEqual(await store.migrate(), ['001_init.sql']);
  assert.deepEqual(await store.migrate(), [], 'migrations run once');
  assert.throws(() => openRemote({ url: 'file:local.db', authToken: 'x' }), /TURSO_DATABASE_URL/);
  assert.throws(() => openRemote({ url: 'libsql://x.turso.io' }), /TURSO_AUTH_TOKEN/);
});

test('wire refuses to start on the platform without a database or a file store, and picks the local stores elsewhere', async () => {
  await assert.rejects(wire({ VERCEL: '1', HASH_SECRET: 'x'.repeat(40) }), /TURSO_DATABASE_URL/);
  const dir = await mkdtemp(path.join(tmpdir(), 'gunkata-wire-'));
  const local = await wire({ DATA_DIR: dir });
  assert.match(local.describe, /SQLite file .* publisher: StorePublisher/);
  const manual = await wire({ DATA_DIR: dir, FILES_MODE: 'static', STATIC_BASE_URL: 'https://owner.github.io/gunkata-levels' });
  assert.match(manual.describe, /publisher: ManualPublisher/);
  const github = await wire({ DATA_DIR: dir, FILES_MODE: 'static', STATIC_BASE_URL: 'https://owner.github.io/gunkata-levels',
    GITHUB_TOKEN: 'github_pat_x', GITHUB_REPOSITORY: 'owner/gunkata-levels' });
  assert.match(github.describe, /publisher: GitHubPublisher/);
  await rm(dir, { recursive: true });
});

/** A stand-in for fetch that plays GitHub's REST API and records the calls. */
function fakeGitHub({ existing = null } = {}) {
  const calls = [];
  const answer = (body, status = 200) => new Response(JSON.stringify(body), { status, headers: { 'content-type': 'application/json' } });
  const fetcher = async (url, options) => {
    const route = `${options.method} ${url.replace('https://api.github.com/repos/owner/gunkata-levels', '')}`;
    const body = options.body ? JSON.parse(options.body) : null;
    calls.push({ route, body, headers: options.headers });
    if (route === 'GET /git/ref/heads/main') return answer({ object: { sha: 'parent-sha' } });
    if (route === 'GET /git/commits/parent-sha') return answer({ tree: { sha: 'base-tree' } });
    if (route === 'POST /git/blobs') return answer({ sha: `blob-${calls.filter((call) => call.route === route).length}` }, 201);
    if (route.startsWith('GET /contents/levels/test-level')) return existing ? answer(existing) : answer({ message: 'Not Found' }, 404);
    if (route === 'POST /git/trees') return answer({ sha: 'new-tree' }, 201);
    if (route === 'POST /git/commits') return answer({ sha: 'new-commit' }, 201);
    if (route === 'POST /git/refs') return answer({ ref: body.ref }, 201);
    if (route === 'POST /pulls') return answer({ html_url: 'https://github.com/owner/gunkata-levels/pull/7' }, 201);
    return answer({ message: 'unexpected' }, 500);
  };
  return { calls, fetcher };
}

const hybrid = { FILES_MODE: 'static', STATIC_BASE_URL: 'https://owner.github.io/gunkata-levels' };
const github = { token: 'github_pat_test', repository: 'owner/gunkata-levels', branch: 'main', folder: 'levels' };

test('hybrid accept: the level folder is proposed to the index repository as a pull request', async () => {
  const hub = fakeGitHub();
  const { submit, call, store } = await makeApp(hybrid,
    { publisher: ({ store: data }) => new GitHubPublisher({ store: data, github, fetch: hub.fetcher }) });
  const sent = await submit(makeBundle());
  const accepted = await call('POST', `/v1/maintainer/submissions/${sent.data.id}/accept`, { as: M });
  assert.equal(accepted.status, 200);
  assert.equal(accepted.data.listed, false);
  assert.equal(accepted.data.submission.published, 'https://github.com/owner/gunkata-levels/pull/7');

  const routes = hub.calls.map((item) => item.route);
  assert.equal(routes.filter((route) => route === 'POST /git/blobs').length, 5);
  assert.ok(hub.calls.every((item) => item.headers.authorization === 'Bearer github_pat_test'));
  const tree = hub.calls.find((item) => item.route === 'POST /git/trees').body;
  assert.equal(tree.base_tree, 'base-tree');
  assert.deepEqual(tree.tree.map((item) => item.path).sort(), ['levels/test-level/cover.png', 'levels/test-level/level.gunkata.zip',
    'levels/test-level/manifest.json', 'levels/test-level/preview-1.png', 'levels/test-level/preview-2.png']);
  assert.deepEqual(hub.calls.find((item) => item.route === 'POST /git/commits').body,
    { message: 'Add level test-level', tree: 'new-tree', parents: ['parent-sha'] });
  assert.equal(hub.calls.find((item) => item.route === 'POST /git/refs').body.ref, `refs/heads/submission/test-level-${sent.data.id.slice(0, 8)}`);
  const pull = hub.calls.find((item) => item.route === 'POST /pulls').body;
  assert.equal(pull.base, 'main');
  assert.equal(pull.title, 'Add level: Test Song - Test Level');

  // Not listed until the published index has it.
  assert.equal((await call('GET', '/v1/levels/test-level')).status, 404);
  assert.equal((await store.getLevel('test-level')).status, 'unlisted');
  assert.equal((await call('GET', `/v1/submissions/${sent.data.id}`, { as: { token: sent.data.status_token } })).data.submission.status, 'accepted');
});

test('hybrid accept of a replacement removes files the new folder lacks and leaves the listed level alone', async () => {
  const hub = fakeGitHub({ existing: [{ type: 'file', name: 'manifest.json' }, { type: 'file', name: 'preview-3.png' }] });
  const { submit, call, store, clock } = await makeApp(hybrid,
    { publisher: ({ store: data }) => new GitHubPublisher({ store: data, github, fetch: hub.fetcher }) });
  const { levelFromIndexEntry } = await import('../src/levels.js');
  await store.upsertLevel({ ...levelFromIndexEntry({ slug: 'test-level', title: 'Old', song: {}, duration_seconds: 60,
    level_sha256: 'd'.repeat(64), level_bytes: 10 }), status: 'listed' }, clock.now);
  const sent = await submit(makeBundle());
  await call('POST', `/v1/maintainer/submissions/${sent.data.id}/accept`, { as: M });
  const tree = hub.calls.find((item) => item.route === 'POST /git/trees').body.tree;
  assert.deepEqual(tree.find((item) => item.path === 'levels/test-level/preview-3.png'), { path: 'levels/test-level/preview-3.png', mode: '100644', type: 'blob', sha: null });
  assert.equal(hub.calls.find((item) => item.route === 'POST /git/commits').body.message, 'Update level test-level');
  assert.equal((await call('GET', '/v1/levels/test-level')).data.level.title, 'Old');
});

test('hybrid accept fails cleanly when GitHub refuses: the submission stays pending with its files', async () => {
  const { submit, call, files } = await makeApp(hybrid, { publisher: ({ store: data }) => new GitHubPublisher({ store: data, github,
    fetch: async () => new Response('{"message":"Bad credentials"}', { status: 401 }) }) });
  const sent = await submit(makeBundle());
  const original = console.error;
  console.error = () => {};
  const failed = await call('POST', `/v1/maintainer/submissions/${sent.data.id}/accept`, { as: M });
  console.error = original;
  assert.equal(failed.status, 502);
  assert.equal(failed.data.error.code, 'publish_failed');
  assert.equal((await call('GET', `/v1/submissions/${sent.data.id}`, { as: { token: sent.data.status_token } })).data.submission.status, 'pending');
  assert.equal((await files.list(`submissions/${sent.data.id}/`)).length, 5);
});

test('ManualPublisher records the decision and waits for the index', async () => {
  const { submit, call, store } = await makeApp(hybrid, { publisher: ({ store: data }) => new ManualPublisher({ store: data }) });
  const sent = await submit(makeBundle());
  const accepted = await call('POST', `/v1/maintainer/submissions/${sent.data.id}/accept`, { as: M });
  assert.deepEqual([accepted.data.listed, accepted.data.submission.published], [false, null]);
  assert.equal((await store.getLevel('test-level')).status, 'unlisted');
});

test('index sync copies the static index, lists what is in it, unlists what left it and keeps the counters', async () => {
  const entry = (slug, extra = {}) => ({ slug, title: `Title of ${slug}`, description: 'd', song: { title: 'S', artist: 'A' },
    mapper: 'M', duration_seconds: 100, tempo_bpm: 120, requires: [], modkit: null, tags: ['city'],
    source: { kind: 'link', url: 'https://example.com/s' }, added: '2026-05-05',
    workout: { squats_per_minute: 1, leans_per_minute: 2, strikes_per_minute: 3, intensity: 7 },
    level: `${slug}/level.gunkata.zip`, level_sha256: 'e'.repeat(64), level_bytes: 500, cover: `${slug}/cover.png`,
    previews: [`${slug}/preview-1.png`], ...extra });
  let index = { format: 3, levels: [entry('one'), entry('two'), entry('Bad Slug'), { slug: 'no-hash' },
    entry('three', { title: '<img src=x onerror=alert(1)>', source: { kind: 'link', url: 'javascript:alert(1)' } })] };
  const asked = [];
  const fetcher = async (url, options) => { asked.push([url, options]); return new Response(JSON.stringify(index)); };
  const { call, store, clock } = await makeApp(hybrid, { fetch: fetcher });

  const first = await call('POST', '/v1/maintainer/levels/sync', { as: M });
  assert.deepEqual(first.data, { listed: 3, skipped: 2, unlisted: 0 });
  assert.deepEqual(asked[0], ['https://owner.github.io/gunkata-levels/index.json', { redirect: 'error' }]);
  const listed = (await call('GET', '/v1/levels?sort=title')).data.levels;
  assert.deepEqual(listed.map((level) => level.slug), ['three', 'one', 'two']);
  assert.equal(listed[1].urls.cover, 'https://owner.github.io/gunkata-levels/one/cover.png');
  assert.equal(listed[1].workout.intensity, 7);
  assert.equal(listed[0].source, null, 'a link that is not https is dropped');
  assert.ok((await call('GET', '/')).data.toString().includes('&lt;img src=x onerror=alert(1)&gt;'));

  await call('PUT', '/v1/levels/one/rating', { as: { install: INSTALL_A }, json: { stars: 4 } });
  await store.upsertLevel({ ...(await store.getLevel('two')), slug: 'pending-pr', status: 'unlisted' }, clock.now);
  index = { format: 3, levels: [entry('one', { title: 'Renamed' }), entry('pending-pr')] };
  const second = await call('POST', '/v1/maintainer/levels/sync', { as: M });
  assert.deepEqual(second.data, { listed: 2, skipped: 0, unlisted: 2 });
  const one = (await call('GET', '/v1/levels/one')).data.level;
  assert.equal(one.title, 'Renamed');
  assert.deepEqual(one.rating, { average: 4, count: 1 }, 'ratings survive a sync');
  assert.equal((await call('GET', '/v1/levels/two')).status, 404);
  assert.equal((await call('GET', '/v1/levels/pending-pr')).status, 200, 'an accepted level is listed once the index has it');
  assert.equal((await call('GET', '/v1/config')).data.index_version, 2);
});

test('index sync reports an unreachable or unreadable index and changes nothing', async () => {
  for (const [response, code] of [[new Response('nope', { status: 503 }), 'index_unreachable'],
    [new Response('<html>'), 'index_unreadable'], [new Response('{"levels": 5}'), 'index_unreadable']]) {
    const { call } = await makeApp(hybrid, { fetch: async () => response });
    const failed = await call('POST', '/v1/maintainer/levels/sync', { as: M });
    assert.equal(failed.status, 502);
    assert.equal(failed.data.error.code, code);
  }
});

test('a backup written by exportAll restores into an empty database', async () => {
  const first = await makeApp();
  await first.addLevel();
  await first.call('PUT', '/v1/levels/test-level/rating', { as: { install: INSTALL_A }, json: { stars: 4, review: 'Fine.' } });
  await first.submit(makeBundle({ manifest: (m) => { m.slug = 'queued-level'; } }));
  await first.call('PUT', '/v1/maintainer/settings', { as: M, json: { motd: 'Hello' } });
  const backup = JSON.parse(JSON.stringify((await first.call('GET', '/v1/maintainer/export', { as: M })).data));

  const second = await makeApp();
  assert.equal(await second.store.importAll(backup), 6); // 2 meta, 1 level, 1 rating, 1 review, 1 submission
  assert.deepEqual((await second.call('GET', '/v1/levels/test-level')).data.level.rating, { average: 4, count: 1 });
  assert.equal((await second.call('GET', '/v1/config')).data.motd, 'Hello');
  assert.equal((await second.call('GET', '/v1/maintainer/submissions', { as: M })).data.submissions[0].slug, 'queued-level');
  assert.deepEqual(await second.store.exportAll(), await first.store.exportAll());
  await assert.rejects(second.store.importAll({ meta: [{ 'key; DROP TABLE levels': 1 }] }), /unusable column names/);
});
