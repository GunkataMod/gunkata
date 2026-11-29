// Submissions and the maintainer's review: upload, status token, accept, reject, withdraw,
// the kill switch, the size limits, and the cleared-audio path behind its flag.
import test from 'node:test';
import assert from 'node:assert/strict';
import { INSTALL_A, INSTALL_B, MAINTAINER_TOKEN, makeApp, makeBundle } from './helpers.js';
import { readDirectory, readEntry } from '../src/validate/zip.js';
import { sha256, validateBundle } from '../src/validate/bundle.js';

const M = { maintainer: true };

test('a submission is stored unlisted as pending and the submitter can follow it with the status token', async () => {
  const { submit, call, files } = await makeApp();
  const sent = await submit(makeBundle());
  assert.equal(sent.status, 201);
  assert.equal(sent.data.status, 'pending');
  assert.equal(sent.data.slug, 'test-level');
  assert.match(sent.data.id, /^[0-9a-f]{24}$/);
  assert.ok(sent.data.status_token.length >= 40);
  assert.equal(sent.data.status_url, `https://levels.test/v1/submissions/${sent.data.id}`);
  assert.equal(sent.headers.get('cache-control'), 'no-store');
  assert.equal((await files.list(`submissions/${sent.data.id}/`)).length, 5);

  // Invisible to everyone else.
  assert.deepEqual((await call('GET', '/v1/levels')).data.levels, []);
  assert.equal((await call('GET', '/v1/levels/test-level')).status, 404);
  assert.equal((await call('GET', '/v1/levels/test-level/download')).status, 404);
  assert.ok(!(await call('GET', '/')).data.toString().includes('Test Level'));

  const status = await call('GET', `/v1/submissions/${sent.data.id}`, { as: { token: sent.data.status_token } });
  assert.equal(status.status, 200);
  assert.equal(status.data.submission.status, 'pending');
  assert.equal(status.data.submission.reason, null);
  assert.deepEqual(Object.keys(status.data.submission).sort(),
    ['audio_state', 'created_at', 'decided_at', 'id', 'published', 'reason', 'slug', 'status', 'title']);
  // A wrong token, no token and a wrong id all look the same.
  for (const as of [{ token: 'wrong' }, {}, { token: MAINTAINER_TOKEN }]) {
    const refused = await call('GET', `/v1/submissions/${sent.data.id}`, { as });
    assert.equal(refused.status, 404);
    assert.equal(refused.data.error.code, 'no_such_submission');
  }
  assert.equal((await call('GET', `/v1/submissions/${'0'.repeat(24)}`, { as: { token: sent.data.status_token } })).status, 404);
  assert.equal((await call('GET', '/v1/submissions/not-an-id', { as: { token: sent.data.status_token } })).status, 404);
});

test('a submission that fails validation is refused with every problem, and nothing is stored', async () => {
  const { submit, files, store } = await makeApp();
  const sent = await submit(makeBundle({ level: (level) => level.set('song.ogg', Buffer.from('OggS')),
    manifest: (manifest) => { manifest.title = ''; } }));
  assert.equal(sent.status, 422);
  assert.equal(sent.data.error.code, 'invalid_submission');
  const found = sent.data.error.problems.map((problem) => problem.code);
  assert.ok(found.includes('audio_in_level') && found.includes('manifest_value'), found.join(', '));
  assert.equal(files.items.size, 0);
  assert.equal(await store.countPendingSubmissions(), 0);
});

test('type and size are refused from the headers, before the body is read', async () => {
  const { app, submit, call } = await makeApp({ MAX_SUBMISSION_BYTES: '300000' });
  const unreadable = () => new ReadableStream({ pull() { throw new Error('the body was read'); } });
  const send = (headers) => app.request('https://levels.test/v1/submissions', { method: 'POST', duplex: 'half',
    headers: { 'x-real-ip': '203.0.113.7', 'x-gunkata-install': INSTALL_A, ...headers }, body: unreadable() });

  const tooLarge = await send({ 'content-type': 'application/zip', 'content-length': '300001' });
  assert.equal(tooLarge.status, 413);
  assert.deepEqual((await tooLarge.json()).error.max_bytes, 300000);
  assert.equal((await send({ 'content-type': 'application/x-msdownload', 'content-length': '10' })).status, 415);
  assert.equal((await send({ 'content-type': 'multipart/form-data; boundary=x', 'content-length': '10' })).status, 415);

  // No length header: refused. A length header that lies: cut off at the limit.
  assert.equal((await call('POST', '/v1/submissions', { as: { install: INSTALL_A }, body: Buffer.alloc(10),
    headers: { 'content-type': 'application/zip', 'content-length': '' } })).status, 411);
  const lying = await app.request('https://levels.test/v1/submissions', { method: 'POST', duplex: 'half',
    headers: { 'x-real-ip': '203.0.113.9', 'x-gunkata-install': INSTALL_B, 'content-type': 'application/zip', 'content-length': '100' },
    body: new ReadableStream({ start(controller) { for (let index = 0; index < 5; index += 1) controller.enqueue(new Uint8Array(100000)); controller.close(); } }) });
  assert.equal(lying.status, 413);

  // Not a ZIP at all.
  const text = await submit(Buffer.from('MZ this is a program pretending'.padEnd(64, '.')), { install: INSTALL_B, ip: '203.0.113.10' });
  assert.equal(text.status, 422);
  assert.equal(text.data.error.problems[0].code, 'bad_bundle');
  assert.equal((await submit(makeBundle(), {})).data.error.code, 'bad_installation_id');
});

test('the same files cannot be queued twice, and the queue has a ceiling', async () => {
  const { submit } = await makeApp({ MAX_PENDING_SUBMISSIONS: '2' });
  const bundle = makeBundle();
  assert.equal((await submit(bundle)).status, 201);
  const twin = await submit(bundle, { install: INSTALL_B, ip: '203.0.113.8' });
  assert.equal(twin.status, 409);
  assert.equal(twin.data.error.code, 'duplicate_submission');
  assert.equal((await submit(makeBundle({ manifest: (m) => { m.slug = 'other-level'; } }))).status, 201);
  const full = await submit(makeBundle({ manifest: (m) => { m.slug = 'third-level'; } }));
  assert.equal(full.status, 503);
  assert.equal(full.data.error.code, 'queue_full');
});

test('the upload kill switch, by environment and at run time', async () => {
  const off = await makeApp({ DISABLE_UPLOADS: '1' });
  const refused = await off.submit(makeBundle());
  assert.equal(refused.status, 503);
  assert.equal(refused.data.error.code, 'uploads_disabled');
  assert.equal((await off.call('GET', '/v1/config')).data.features.submissions, false);
  // The environment switch wins over the run-time setting.
  await off.call('PUT', '/v1/maintainer/settings', { as: M, json: { uploads_enabled: true } });
  assert.equal((await off.submit(makeBundle())).status, 503);

  const live = await makeApp();
  await live.call('PUT', '/v1/maintainer/settings', { as: M, json: { uploads_enabled: false } });
  assert.equal((await live.submit(makeBundle())).data.error.code, 'uploads_disabled');
  assert.equal((await live.call('GET', '/v1/config')).data.features.submissions, false);
  await live.call('PUT', '/v1/maintainer/settings', { as: M, json: { uploads_enabled: true } });
  assert.equal((await live.submit(makeBundle())).status, 201);
});

test('maintainer endpoints need the maintainer token', async () => {
  const { call, submit } = await makeApp();
  const sent = await submit(makeBundle());
  const paths = [['GET', '/v1/maintainer/submissions'], ['GET', `/v1/maintainer/submissions/${sent.data.id}`],
    ['GET', `/v1/maintainer/submissions/${sent.data.id}/bundle`], ['GET', `/v1/maintainer/submissions/${sent.data.id}/files/cover.png`],
    ['POST', `/v1/maintainer/submissions/${sent.data.id}/accept`], ['POST', `/v1/maintainer/submissions/${sent.data.id}/reject`],
    ['GET', '/v1/maintainer/reviews'], ['POST', '/v1/maintainer/reviews/x/approve'], ['POST', '/v1/maintainer/levels/x/unlist'],
    ['POST', '/v1/maintainer/levels/sync'], ['GET', '/v1/maintainer/settings'], ['PUT', '/v1/maintainer/settings'],
    ['GET', '/v1/maintainer/export'], ['POST', '/v1/maintainer/purge']];
  let ip = 10;
  for (const [method, path] of paths) {
    for (const as of [{}, { token: 'wrong-token' }, { token: sent.data.status_token }]) {
      ip += 1; // a fresh address each time, so this test is about the token and not the failure limit
      const refused = await call(method, path, { as: { ...as, ip: `198.51.100.${ip}` } });
      assert.equal(refused.status, 401, `${method} ${path}`);
      assert.equal(refused.data.error.code, 'unauthorized');
      assert.equal(refused.headers.get('www-authenticate'), 'Bearer');
    }
  }
  assert.equal((await call('GET', '/v1/maintainer/submissions', { as: M })).status, 200);
  // The status of the submission is unchanged by all of that.
  assert.equal((await call('GET', `/v1/submissions/${sent.data.id}`, { as: { token: sent.data.status_token } })).data.submission.status, 'pending');

  const none = await makeApp({ MAINTAINER_TOKEN_SHA256: '' });
  assert.equal((await none.call('GET', '/v1/maintainer/submissions', { as: M })).data.error.code, 'maintainer_disabled');
});

test('two maintainer tokens are valid during a rotation', async () => {
  const { createHash } = await import('node:crypto');
  const digest = (text) => createHash('sha256').update(text).digest('hex');
  const { call } = await makeApp({ MAINTAINER_TOKEN_SHA256: `${digest('old-token-old-token-old-token-0001')}, ${digest('new-token-new-token-new-token-0002')}` });
  assert.equal((await call('GET', '/v1/maintainer/submissions', { as: { maintainer: 'old-token-old-token-old-token-0001' } })).status, 200);
  assert.equal((await call('GET', '/v1/maintainer/submissions', { as: { maintainer: 'new-token-new-token-new-token-0002' } })).status, 200);
  assert.equal((await call('GET', '/v1/maintainer/submissions', { as: M })).status, 401);
});

test('accept: the maintainer lists, downloads for a playtest and accepts; the level is published', async () => {
  const { submit, call, files, clock } = await makeApp();
  const bundle = makeBundle();
  const sent = await submit(bundle);
  clock.now += 3600;

  const listed = await call('GET', '/v1/maintainer/submissions', { as: M });
  assert.equal(listed.data.submissions.length, 1);
  const item = listed.data.submissions[0];
  assert.equal(item.id, sent.data.id);
  assert.equal(item.summary.source_url, 'https://example.com/music/test-song');
  assert.equal(item.summary.mapper, 'Tester');
  assert.equal(item.summary.replaces_existing, false);
  assert.equal(item.bundle_sha256, sha256(bundle));
  assert.ok(!('token_hash' in item) && !('install_hash' in item));
  assert.equal((await call('GET', `/v1/maintainer/submissions/${sent.data.id}`, { as: M })).data.submission.slug, 'test-level');

  // The download is the packed folder again, and it still passes validation.
  const download = await call('GET', `/v1/maintainer/submissions/${sent.data.id}/bundle`, { as: M });
  assert.equal(download.status, 200);
  assert.match(download.headers.get('content-disposition'), /test-level\.submission\.zip/);
  assert.equal(validateBundle(download.data).ok, true);
  const names = readDirectory(download.data).entries.map((entry) => entry.name).sort();
  assert.deepEqual(names, ['cover.png', 'level.gunkata.zip', 'manifest.json', 'preview-1.png', 'preview-2.png']);
  const cover = await call('GET', `/v1/maintainer/submissions/${sent.data.id}/files/cover.png`, { as: M });
  assert.equal(cover.headers.get('content-type'), 'image/png');
  assert.equal((await call('GET', `/v1/maintainer/submissions/${sent.data.id}/files/other.png`, { as: M })).status, 404);

  const accepted = await call('POST', `/v1/maintainer/submissions/${sent.data.id}/accept`, { as: M });
  assert.equal(accepted.status, 200);
  assert.equal(accepted.data.listed, true);
  assert.equal(accepted.data.submission.status, 'accepted');
  assert.equal(accepted.data.submission.decided_at, clock.now);

  // Published: in the index, downloadable, on the page; the index version moved.
  const level = (await call('GET', '/v1/levels/test-level')).data.level;
  assert.equal(level.title, 'Test Song - Test Level');
  assert.equal(level.added, '2026-11-01');
  assert.equal((await call('GET', '/v1/config')).data.index_version, 1);
  const pack = await call('GET', '/v1/levels/test-level/download', { as: { install: INSTALL_B } });
  const original = readEntry(bundle, readDirectory(bundle).entries.find((entry) => entry.name === 'level.gunkata.zip'));
  assert.equal(sha256(pack.data), sha256(original));
  assert.equal(sha256(pack.data), level.level_sha256);
  assert.ok((await call('GET', '/')).data.toString().includes('Test Song - Test Level'));
  // The submission's own copy is gone; the status token now reports the outcome.
  assert.deepEqual(await files.list('submissions/'), []);
  assert.equal((await files.list('levels/test-level/')).length, 5);
  assert.equal((await call('GET', `/v1/submissions/${sent.data.id}`, { as: { token: sent.data.status_token } })).data.submission.status, 'accepted');
  assert.deepEqual((await call('GET', '/v1/maintainer/submissions', { as: M })).data.submissions, []);
  assert.equal((await call('GET', '/v1/maintainer/submissions?status=accepted', { as: M })).data.submissions.length, 1);

  // A decision is final.
  for (const verb of ['accept', 'reject']) {
    const again = await call('POST', `/v1/maintainer/submissions/${sent.data.id}/${verb}`, { as: M, json: { reason: 'x' } });
    assert.equal(again.status, 409, verb);
    assert.equal(again.data.error.code, 'already_decided');
  }
  assert.equal((await call('DELETE', `/v1/submissions/${sent.data.id}`, { as: { token: sent.data.status_token } })).status, 409);
  assert.equal((await call('GET', `/v1/maintainer/submissions/${sent.data.id}/bundle`, { as: M })).status, 410);
});

test('a resubmission of a listed level is marked as a replacement and keeps its ratings', async () => {
  const { submit, call, addLevel } = await makeApp();
  await addLevel();
  await call('PUT', '/v1/levels/test-level/rating', { as: { install: INSTALL_A }, json: { stars: 5 } });
  await call('GET', '/v1/levels/test-level/download', { as: { install: INSTALL_A } });
  const sent = await submit(makeBundle({ manifest: (m) => { m.description = 'Second version.'; } }));
  const item = (await call('GET', '/v1/maintainer/submissions', { as: M })).data.submissions[0];
  assert.equal(item.summary.replaces_existing, true);
  await call('POST', `/v1/maintainer/submissions/${sent.data.id}/accept`, { as: M });
  const level = (await call('GET', '/v1/levels/test-level')).data.level;
  assert.equal(level.description, 'Second version.');
  assert.deepEqual(level.rating, { average: 5, count: 1 });
  assert.equal(level.downloads, 1);
});

test('reject: needs a reason, tells the submitter, deletes the files, publishes nothing', async () => {
  const { submit, call, files } = await makeApp();
  const sent = await submit(makeBundle());
  const path = `/v1/maintainer/submissions/${sent.data.id}/reject`;
  assert.equal((await call('POST', path, { as: M, json: { reason: '   ' } })).data.error.code, 'reason_required');
  assert.equal((await call('POST', path, { as: M, json: {} })).status, 422);
  const rejected = await call('POST', path, { as: M, json: { reason: ' The cover is a screenshot of the game.\u0000 ' } });
  assert.equal(rejected.data.submission.status, 'rejected');
  const status = (await call('GET', `/v1/submissions/${sent.data.id}`, { as: { token: sent.data.status_token } })).data.submission;
  assert.equal(status.status, 'rejected');
  assert.equal(status.reason, 'The cover is a screenshot of the game.');
  assert.deepEqual(await files.list('submissions/'), []);
  assert.deepEqual((await call('GET', '/v1/levels')).data.levels, []);
  assert.equal((await call('POST', `/v1/maintainer/submissions/${sent.data.id}/accept`, { as: M })).status, 409);
  assert.equal((await call('POST', `/v1/maintainer/submissions/${'f'.repeat(24)}/reject`, { as: M, json: { reason: 'x' } })).status, 404);
  // The same files may be sent again after a rejection.
  assert.equal((await submit(makeBundle())).status, 201);
});

test('the submitter can withdraw a pending submission', async () => {
  const { submit, call, files } = await makeApp();
  const sent = await submit(makeBundle());
  assert.equal((await call('DELETE', `/v1/submissions/${sent.data.id}`, { as: { token: 'wrong' } })).status, 404);
  const gone = await call('DELETE', `/v1/submissions/${sent.data.id}`, { as: { token: sent.data.status_token } });
  assert.equal(gone.data.submission.status, 'withdrawn');
  assert.deepEqual(await files.list('submissions/'), []);
  assert.equal((await call('POST', `/v1/maintainer/submissions/${sent.data.id}/accept`, { as: M })).status, 409);
});

test('the maintainer can unlist and relist a level, export the data and purge', async () => {
  const { call, addLevel } = await makeApp();
  await addLevel();
  await call('PUT', '/v1/levels/test-level/rating', { as: { install: INSTALL_A }, json: { stars: 3 } });
  assert.equal((await call('POST', '/v1/maintainer/levels/test-level/unlist', { as: M })).data.status, 'unlisted');
  assert.equal((await call('GET', '/v1/levels/test-level')).status, 404);
  assert.equal((await call('GET', '/v1/config')).data.index_version, 2);
  assert.equal((await call('POST', '/v1/maintainer/levels/test-level/list', { as: M })).data.status, 'listed');
  assert.equal((await call('GET', '/v1/levels/test-level')).status, 200);
  assert.equal((await call('POST', '/v1/maintainer/levels/nope/unlist', { as: M })).status, 404);
  assert.equal((await call('POST', '/v1/maintainer/levels/sync', { as: M })).data.error.code, 'not_static');

  const dump = (await call('GET', '/v1/maintainer/export', { as: M })).data;
  assert.equal(dump.levels.length, 1);
  assert.equal(dump.ratings.length, 1);
  assert.equal(dump.ratings[0].stars, 3);
  assert.deepEqual(Object.keys(dump).sort(), ['exported_at', 'levels', 'meta', 'ratings', 'reviews', 'submissions']);
  assert.deepEqual(Object.keys((await call('POST', '/v1/maintainer/purge', { as: M })).data.deleted), ['rate_limits', 'download_marks']);
});

// ---------------------------------------------------------------- cleared audio

const withAudio = (audio) => ({ manifest: (m) => {
  m.audio.included = true;
  m.audio.licence = 'own work';
  m.audio.licence_note = 'I wrote and recorded this track myself.';
  Object.assign(m.files, { audio: 'audio.ogg', audio_sha256: sha256(audio), audio_bytes: audio.length });
} });

function vorbis(seconds) {
  const page = (granule, payload) => {
    const head = Buffer.alloc(28);
    head.write('OggS', 0, 'latin1');
    head.writeBigInt64LE(BigInt(granule), 6);
    head[26] = 1;
    head[27] = payload.length;
    return Buffer.concat([head, payload]);
  };
  const first = Buffer.alloc(30);
  first.write('\u0001vorbis', 0, 'latin1');
  first.writeUInt32LE(48000, 12);
  return Buffer.concat([page(0, first), page(48000 * seconds, Buffer.alloc(200, 7))]);
}

test('cleared audio is off by default: a level declaring audio is refused and the audio routes are closed', async () => {
  const { submit, call } = await makeApp();
  const audio = vorbis(60);
  const refused = await submit(makeBundle(withAudio(audio)));
  assert.equal(refused.status, 422);
  assert.ok(refused.data.error.problems.some((problem) => problem.code === 'audio_not_accepted'));
  const sent = await submit(makeBundle());
  const as = { token: sent.data.status_token };
  for (const [method, path] of [['POST', 'audio-upload'], ['PUT', 'audio'], ['POST', 'audio/complete']]) {
    const closed = await call(method, `/v1/submissions/${sent.data.id}/${path}`, { as, body: audio, headers: { 'content-type': 'audio/ogg' } });
    assert.equal(closed.status, 403, path);
    assert.equal(closed.data.error.code, 'audio_disabled');
  }
});

test('with the flag on, declared audio is uploaded, checked against the manifest and published with the level', async () => {
  const { submit, call, files } = await makeApp({ ALLOW_CLEARED_AUDIO: '1' });
  assert.equal((await call('GET', '/v1/config')).data.features.cleared_audio, true);
  const audio = vorbis(60);
  const sent = await submit(makeBundle(withAudio(audio)));
  assert.equal(sent.status, 201);
  assert.deepEqual(sent.data.audio, { state: 'awaited', file: 'audio.ogg' });
  const as = { token: sent.data.status_token };
  const base = `/v1/submissions/${sent.data.id}`;

  // It cannot be accepted until the audio is there.
  assert.equal((await call('POST', `/v1/maintainer${base.slice(3)}/accept`, { as: M })).data.error.code, 'audio_missing');
  const where = await call('POST', `${base}/audio-upload`, { as });
  assert.deepEqual(where.data.upload, { kind: 'put', url: `https://levels.test${base}/audio`, content_type: 'audio/ogg', max_bytes: 12 * 1024 * 1024 });
  assert.equal((await call('POST', `${base}/audio/complete`, { as })).data.error.code, 'audio_missing');

  // Refused: wrong type, too large by its header, not the file the manifest hashes, not audio at all.
  assert.equal((await call('PUT', `${base}/audio`, { as, body: audio, headers: { 'content-type': 'audio/wav' } })).status, 415);
  assert.equal((await call('PUT', `${base}/audio`, { as, body: Buffer.alloc(8), headers: { 'content-type': 'audio/ogg', 'content-length': String(13 * 1024 * 1024) } })).status, 413);
  const other = await call('PUT', `${base}/audio`, { as, body: vorbis(30), headers: { 'content-type': 'audio/ogg' } });
  assert.equal(other.status, 422);
  assert.deepEqual(other.data.error.problems.map((problem) => problem.code).sort(), ['audio_duration', 'hash_mismatch']);
  const short = await call('PUT', `${base}/audio`, { as, body: audio.subarray(0, audio.length - 50), headers: { 'content-type': 'audio/ogg' } });
  assert.ok(short.data.error.problems.some((problem) => problem.code === 'size_mismatch'));
  const wav = await call('PUT', `${base}/audio`, { as, body: Buffer.from('RIFF0000WAVEfmt '), headers: { 'content-type': 'audio/ogg' } });
  assert.ok(wav.data.error.problems.some((problem) => problem.code === 'bad_audio_file'));
  assert.equal((await call('PUT', `${base}/audio`, { as: { token: 'wrong' }, body: audio, headers: { 'content-type': 'audio/ogg' } })).status, 404);
  assert.equal((await files.list(`submissions/${sent.data.id}/`)).includes(`submissions/${sent.data.id}/audio.ogg`), false);

  const stored = await call('PUT', `${base}/audio`, { as, body: audio, headers: { 'content-type': 'audio/ogg' } });
  assert.equal(stored.status, 200);
  assert.equal(stored.data.submission.audio_state, 'stored');
  const fetched = await call('GET', `/v1/maintainer${base.slice(3)}/files/audio.ogg`, { as: M });
  assert.equal(sha256(fetched.data), sha256(audio));

  const accepted = await call('POST', `/v1/maintainer${base.slice(3)}/accept`, { as: M });
  assert.equal(accepted.status, 200);
  assert.equal(sha256(await files.get('levels/test-level/audio.ogg')), sha256(audio));
  assert.equal((await call('GET', '/v1/levels/test-level')).data.level.audio_included, true);
  // The public file route does not hand out audio; only the level's own listed files.
  assert.equal((await call('GET', '/v1/levels/test-level/files/audio.ogg')).status, 404);
});

test('a submission without declared audio never takes any, even with the flag on', async () => {
  const { submit, call } = await makeApp({ ALLOW_CLEARED_AUDIO: '1' });
  const sent = await submit(makeBundle());
  const put = await call('PUT', `/v1/submissions/${sent.data.id}/audio`, { as: { token: sent.data.status_token }, body: vorbis(60), headers: { 'content-type': 'audio/ogg' } });
  assert.equal(put.status, 409);
  assert.equal(put.data.error.code, 'audio_not_expected');
});
