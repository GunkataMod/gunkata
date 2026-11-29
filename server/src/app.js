// The HTTP application. API.md describes every route; openapi.json is the same contract for tools.
//
// createApp takes everything it depends on, so tests run it against an in-memory database and
// file store with a clock they control, and production wires the real ones in src/index.js.
import { Hono } from 'hono';
import { addressHash, cleanText, INSTALL_ID, installHash, matchesAnyHash, randomId, randomToken, sha256Hex } from './security.js';
import { fileUrl, levelFromIndexEntry, publicLevel, ratingOf } from './levels.js';
import { sha256, validateBundle, writeZip } from './validate/bundle.js';
import { HOSTED_AUDIO_NAMES, MAX_AUDIO_BYTES, hostedAudio } from './validate/sniff.js';
import { PREVIEW_NAME, SLUG } from './validate/manifest.js';
import { SORT_KEYS } from './store/sql.js';
import { contentType } from './publish/store.js';
import * as brand from './web/brand.js';
import { MAINTAINER_JS, PRIVACY_NOTE, SITE_CSS, levelPage, libraryPage, maintainerPage, notFoundPage, privacyPage } from './web/pages.js';

export const MAX_REVIEW_CHARS = 500;
const MAX_REASON_CHARS = 500;
const MAX_JSON_BYTES = 8 * 1024;
const MAX_INDEX_BYTES = 4 * 1024 * 1024;
const SETTINGS = { uploads_enabled: 'bool', reviews_enabled: 'bool', ratings_enabled: 'bool', motd: 'text',
  min_app_version: 'version' };
const READ_CACHE = 'public, max-age=30, s-maxage=60, stale-while-revalidate=600';
const PAGE_CACHE = 'public, max-age=60, s-maxage=300, stale-while-revalidate=3600';
const ASSET_CACHE = 'public, max-age=86400, s-maxage=604800';
const PAGE_SECURITY = "default-src 'none'; img-src 'self' https: data:; style-src 'self'; script-src 'self'; "
  + "connect-src 'self'; base-uri 'none'; form-action 'self'; frame-ancestors 'none'";

class HttpError extends Error {
  constructor(status, code, message, extra = {}) {
    super(message);
    this.status = status;
    this.code = code;
    this.extra = extra;
  }
}

/**
 * @param {object} deps
 * @param {import('./store/sql.js').SqlStore} deps.store
 * @param {import('./files/memory.js').FileStore} deps.files
 * @param {ReturnType<import('./config.js').loadConfig>} deps.config
 * @param {{publish: Function}} deps.publisher
 * @param {() => number} [deps.now] seconds since 1970
 * @param {typeof fetch} [deps.fetch] used only to read the static index
 * @param {() => Promise<unknown>} [deps.ready] awaited before the first request is served
 * @param {number} [deps.settingsTtl] seconds the run-time settings are remembered by one instance
 */
export function createApp({ store, files, config, publisher, now = () => Math.floor(Date.now() / 1000),
  fetch: fetcher = fetch, ready = null, settingsTtl = 15 }) {
  const app = new Hono();
  let readiness = null;
  let settingsCache = null;
  let lastPurge = 0;

  // ---------------------------------------------------------------- helpers

  const base = (c) => config.publicBaseUrl || new URL(c.req.url).origin;
  const where = (c) => ({ base: base(c), staticBaseUrl: config.staticBaseUrl });
  const fail = (status, code, message, extra) => { throw new HttpError(status, code, message, extra); };

  function address(c) {
    if (config.trustProxy) {
      const forwarded = c.req.header('x-real-ip') || (c.req.header('x-forwarded-for') || '').split(',')[0].trim();
      if (forwarded) return forwarded;
    }
    return c.env?.incoming?.socket?.remoteAddress || 'unknown';
  }

  const addressKey = (c) => addressHash(config.hashSecret, address(c), now());

  /** The hash of the caller's installation id. With `required` false, null when none was sent. */
  function installation(c, required = true) {
    const id = c.req.header('x-gunkata-install');
    if (!id && !required) return null;
    if (!id || !INSTALL_ID.test(id)) {
      fail(400, 'bad_installation_id', 'Send the installation id in the X-Gunkata-Install header: 22 to 64 '
        + 'characters from A-Z, a-z, 0-9, "-" and "_".');
    }
    return installHash(config.hashSecret, id);
  }

  async function limit(name, subject) {
    const [max, seconds] = config.rateLimits[name];
    const result = await store.hit(`${name}:${subject}`, max, seconds, now());
    if (!result.allowed) {
      fail(429, 'rate_limited', 'Too many requests. Try again later.', { retry_after: result.retryAfter, limit: name });
    }
  }

  async function settings() {
    const time = now();
    if (!settingsCache || time - settingsCache.at >= settingsTtl) {
      const meta = await store.allMeta();
      const on = (key) => meta[`setting:${key}`] !== '0';
      settingsCache = { at: time, value: {
        uploads_enabled: !config.disableUploads && on('uploads_enabled'),
        reviews_enabled: !config.disableReviews && on('reviews_enabled'),
        ratings_enabled: !config.disableRatings && on('ratings_enabled'),
        motd: meta['setting:motd'] ?? config.motd,
        min_app_version: meta['setting:min_app_version'] ?? config.minAppVersion,
        index_version: Number(meta.index_version ?? 0),
      } };
    }
    return settingsCache.value;
  }

  /** Read a request body of a known, limited size. Size and type are refused before a byte is read. */
  async function readBody(c, maxBytes, types) {
    const type = (c.req.header('content-type') || '').split(';')[0].trim().toLowerCase();
    if (!types.includes(type)) fail(415, 'unsupported_media_type', `Send the body as ${types.join(' or ')}.`);
    const declared = c.req.header('content-length');
    if (!declared || !/^\d+$/.test(declared)) fail(411, 'length_required', 'Send a Content-Length header.');
    if (Number(declared) > maxBytes) {
      fail(413, 'too_large', `The body is ${declared} bytes; the limit is ${maxBytes}.`, { max_bytes: maxBytes });
    }
    const chunks = [];
    let total = 0;
    const reader = c.req.raw.body?.getReader();
    while (reader) {
      const { done, value } = await reader.read();
      if (done) break;
      total += value.length;
      if (total > maxBytes) {
        await reader.cancel().catch(() => {});
        fail(413, 'too_large', `The body is larger than ${maxBytes} bytes.`, { max_bytes: maxBytes });
      }
      chunks.push(value);
    }
    return Buffer.concat(chunks);
  }

  async function readJson(c) {
    const body = await readBody(c, MAX_JSON_BYTES, ['application/json']);
    try {
      const parsed = JSON.parse(body.toString('utf8'));
      if (parsed === null || typeof parsed !== 'object' || Array.isArray(parsed)) throw new Error('not an object');
      return parsed;
    } catch {
      return fail(400, 'bad_json', 'The body must be a JSON object.');
    }
  }

  async function listedLevel(slug) {
    const level = SLUG.test(slug) && slug.length <= 80 ? await store.getLevel(slug) : null;
    if (!level || level.status !== 'listed') fail(404, 'no_such_level', 'There is no such level.');
    return level;
  }

  const noStore = (c) => c.header('Cache-Control', 'no-store');
  const send = (c, data, name, cache) => new Response(new Blob([data]).stream(), { headers: {
    'content-type': contentType(name), 'content-length': String(data.length), 'cache-control': cache,
    'x-content-type-options': 'nosniff',
    ...(name.endsWith('.zip') ? { 'content-disposition': `attachment; filename="${name}"` } : {}) } });

  // ---------------------------------------------------------------- middleware

  app.use('*', async (c, next) => {
    if (ready) {
      readiness ??= ready();
      await readiness;
    }
    await next();
    c.header('X-Content-Type-Options', 'nosniff');
    c.header('Referrer-Policy', 'no-referrer');
    // Expired counters are deleted as traffic arrives: at most once an hour per instance.
    const time = now();
    if (time - lastPurge >= 3600) {
      lastPurge = time;
      await store.purge(time).catch(() => {});
    }
  });

  // Reads may be fetched by any page; writes carry no CORS headers, so no web page can make them.
  app.use('*', async (c, next) => {
    await next();
    const path = c.req.path;
    if (c.req.method === 'GET' && (path === '/config.json' || (path.startsWith('/v1/') && !path.startsWith('/v1/maintainer')))) {
      c.header('Access-Control-Allow-Origin', '*');
    }
  });

  app.onError((error, c) => {
    if (error instanceof HttpError) {
      if (error.status === 429) c.header('Retry-After', String(Math.max(1, error.extra.retry_after ?? 60)));
      c.header('Cache-Control', 'no-store');
      return c.json({ error: { code: error.code, message: error.message, ...error.extra } }, error.status);
    }
    console.error(error);
    c.header('Cache-Control', 'no-store');
    return c.json({ error: { code: 'server_error', message: 'The server could not handle the request.' } }, 500);
  });

  app.notFound((c) => (c.req.path.startsWith('/v1/')
    ? c.json({ error: { code: 'not_found', message: 'There is no such endpoint.' } }, 404)
    : c.html(notFoundPage(), 404, { 'Content-Security-Policy': PAGE_SECURITY })));

  // ---------------------------------------------------------------- config

  const configDocument = async (c) => {
    const current = await settings();
    c.header('Cache-Control', READ_CACHE);
    return c.json({
      schema: 1,
      api_base: `${base(c)}/v1`,
      index_version: current.index_version,
      min_app_version: current.min_app_version,
      motd: current.motd,
      library: {
        // 'static': read the index and the files from static_index_url's site and lay /v1/stats over it.
        // 'store': everything comes from this server.
        mode: config.filesMode,
        static_index_url: config.filesMode === 'static' ? `${config.staticBaseUrl}/index.json` : null,
        web: base(c),
      },
      features: {
        ratings: current.ratings_enabled, reviews: current.reviews_enabled, submissions: current.uploads_enabled,
        cleared_audio: config.allowClearedAudio,
      },
      limits: { submission_bytes: config.maxSubmissionBytes, review_chars: MAX_REVIEW_CHARS,
        audio_bytes: config.allowClearedAudio ? MAX_AUDIO_BYTES : 0 },
    });
  };
  app.get('/v1/config', configDocument);
  app.get('/config.json', configDocument);
  app.get('/healthz', async (c) => {
    await store.getMeta('index_version');
    noStore(c);
    return c.json({ ok: true });
  });

  // ---------------------------------------------------------------- levels

  function listingQuery(c) {
    const query = c.req.query();
    const out = {};
    if (query.q) out.q = cleanText(query.q, 100);
    if (query.tag) {
      if (!SLUG.test(query.tag)) fail(400, 'bad_query', 'tag must be one lowercase tag.');
      out.tag = query.tag;
    }
    if (query.modkit) {
      if (!['yes', 'no'].includes(query.modkit)) fail(400, 'bad_query', 'modkit must be "yes" or "no".');
      out.modkit = query.modkit === 'yes';
    }
    if (query.sort) {
      if (!SORT_KEYS.includes(query.sort)) fail(400, 'bad_query', `sort must be one of ${SORT_KEYS.join(', ')}.`);
      out.sort = query.sort;
    }
    if (query.order) {
      if (!['asc', 'desc'].includes(query.order)) fail(400, 'bad_query', 'order must be "asc" or "desc".');
      out.order = query.order;
    }
    for (const key of ['limit', 'offset']) {
      if (query[key] === undefined) continue;
      if (!/^\d{1,6}$/.test(query[key])) fail(400, 'bad_query', `${key} must be a whole number.`);
      out[key] = Number(query[key]);
    }
    return out;
  }

  app.get('/v1/levels', async (c) => {
    const listing = await store.listLevels(listingQuery(c));
    c.header('Cache-Control', READ_CACHE);
    return c.json({ index_version: (await settings()).index_version, total: listing.total, limit: listing.limit,
      offset: listing.offset, sort: listing.sort, order: listing.order,
      levels: listing.levels.map((level) => publicLevel(level, where(c))) });
  });

  // The counters alone, for an app that reads the list of levels from the static index.
  app.get('/v1/stats', async (c) => {
    const levels = {};
    for (const row of await store.stats()) levels[row.slug] = { rating: ratingOf(row), downloads: row.downloads };
    c.header('Cache-Control', READ_CACHE);
    return c.json({ index_version: (await settings()).index_version, levels });
  });

  app.get('/v1/levels/:slug', async (c) => {
    const level = await listedLevel(c.req.param('slug'));
    c.header('Cache-Control', READ_CACHE);
    return c.json({ level: publicLevel(level, where(c)) });
  });

  app.get('/v1/levels/:slug/download', async (c) => {
    const level = await listedLevel(c.req.param('slug'));
    const visitor = addressKey(c);
    await limit('download_ip', visitor);
    // Counted once per installation and day; without an installation id, once per address and day.
    await store.countDownload(level.slug, installation(c, false) ?? `address:${visitor}`, now());
    if (level.files_origin === 'static') {
      noStore(c);
      return c.redirect(`${config.staticBaseUrl}/${level.slug}/level.gunkata.zip`, 302);
    }
    const data = await files.get(`levels/${level.slug}/level.gunkata.zip`);
    if (!data) fail(404, 'no_such_file', 'The level file is missing.');
    const response = send(c, data, 'level.gunkata.zip', 'no-store');
    response.headers.set('content-disposition', `attachment; filename="${level.slug}.gunkata.zip"`);
    response.headers.set('x-level-sha256', level.level_sha256);
    return response;
  });

  app.get('/v1/levels/:slug/files/:name', async (c) => {
    const level = await listedLevel(c.req.param('slug'));
    const name = c.req.param('name');
    const known = name === 'manifest.json' || (name === 'cover.png' && level.has_cover) || level.previews.includes(name);
    if (!known) fail(404, 'no_such_file', 'The level has no such file.');
    if (level.files_origin === 'static') {
      c.header('Cache-Control', PAGE_CACHE);
      return c.redirect(fileUrl(level, name, where(c)), 302);
    }
    const data = await files.get(`levels/${level.slug}/${name}`);
    if (!data) fail(404, 'no_such_file', 'The level has no such file.');
    return send(c, data, name, 'public, max-age=300, s-maxage=3600');
  });

  // ---------------------------------------------------------------- ratings and reviews

  app.get('/v1/levels/:slug/reviews', async (c) => {
    const level = await listedLevel(c.req.param('slug'));
    const reviews = (await settings()).reviews_enabled ? await store.listReviews({ slug: level.slug }) : [];
    c.header('Cache-Control', READ_CACHE);
    return c.json({ reviews: reviews.map(({ body, stars, created_at }) => ({ body, stars, created_at })) });
  });

  app.get('/v1/levels/:slug/rating', async (c) => {
    const install = installation(c);
    await limit('read_ip', addressKey(c));
    const level = await listedLevel(c.req.param('slug'));
    noStore(c);
    return c.json({ rating: await store.getRating(level.slug, install),
      review: await store.getOwnReview(level.slug, install), level: { rating: ratingOf(level) } });
  });

  app.put('/v1/levels/:slug/rating', async (c) => {
    const current = await settings();
    if (!current.ratings_enabled) fail(503, 'ratings_disabled', 'Ratings are switched off for now.');
    const install = installation(c);
    const visitor = addressKey(c);
    await limit('rating_ip', visitor);
    await limit('rating_install', install);
    const level = await listedLevel(c.req.param('slug'));
    const body = await readJson(c);
    if (!Number.isInteger(body.stars) || body.stars < 1 || body.stars > 5) {
      fail(422, 'bad_rating', 'stars must be a whole number from 1 to 5.');
    }
    let review = null;
    if (body.review !== undefined && body.review !== null) {
      if (typeof body.review !== 'string') fail(422, 'bad_review', 'review must be text.');
      if ([...body.review].length > MAX_REVIEW_CHARS) {
        fail(422, 'bad_review', `A review is at most ${MAX_REVIEW_CHARS} characters.`);
      }
      review = cleanText(body.review, MAX_REVIEW_CHARS, { lines: true });
    }
    const time = now();
    // A flood of made-up installation ids from one address stops here: only so many may rate for the first time.
    if (!(await store.getRating(level.slug, install))) await limit('rating_new_installs_ip', visitor);
    await store.putRating(level.slug, install, body.stars, time);
    let reviewState = null;
    if (review) {
      if (!current.reviews_enabled) reviewState = { status: 'disabled' };
      else {
        await limit('review_ip', visitor);
        await limit('review_install', install);
        await store.putReview(randomId(), level.slug, install, review, time);
        reviewState = { status: 'pending' };
      }
    }
    noStore(c);
    return c.json({ rating: { stars: body.stars }, review: reviewState,
      level: { rating: ratingOf(await store.getLevel(level.slug)) } });
  });

  app.delete('/v1/levels/:slug/rating', async (c) => {
    const install = installation(c);
    await limit('rating_ip', addressKey(c));
    const level = await listedLevel(c.req.param('slug'));
    const removed = await store.deleteRating(level.slug, install);
    noStore(c);
    return c.json({ removed, level: { rating: ratingOf(await store.getLevel(level.slug)) } });
  });

  // ---------------------------------------------------------------- submissions

  function submissionSummary(manifest, replaces) {
    return { slug: manifest.slug, title: cleanText(manifest.title, 120),
      description: cleanText(manifest.description, 2000, { lines: true }),
      song: { title: cleanText(manifest.song.title, 120), artist: cleanText(manifest.song.artist, 120) },
      mapper: cleanText(manifest.mapper, 120), duration_seconds: manifest.duration_seconds,
      tempo_bpm: manifest.tempo_bpm, tags: manifest.tags, requires: manifest.requires, workout: manifest.workout,
      source_url: manifest.source ? manifest.source.url : null, counts: manifest.counts,
      level_bytes: manifest.files.level_bytes, level_sha256: manifest.files.level_sha256,
      audio_included: manifest.audio.included,
      audio_licence: manifest.audio.included ? manifest.audio.licence : null,
      audio_licence_note: manifest.audio.included ? cleanText(manifest.audio.licence_note, 600) : null,
      replaces_existing: replaces };
  }

  app.post('/v1/submissions', async (c) => {
    if (!(await settings()).uploads_enabled) fail(503, 'uploads_disabled', 'Submissions are switched off for now.');
    const install = installation(c);
    const visitor = addressKey(c);
    // Type and size are refused from the headers alone, and the limits are counted, before the body is read.
    const type = (c.req.header('content-type') || '').split(';')[0].trim().toLowerCase();
    if (type !== 'application/zip') fail(415, 'unsupported_media_type', 'Send the submission as application/zip.');
    const declared = c.req.header('content-length');
    if (declared && /^\d+$/.test(declared) && Number(declared) > config.maxSubmissionBytes) {
      fail(413, 'too_large', `The body is ${declared} bytes; the limit is ${config.maxSubmissionBytes}.`,
        { max_bytes: config.maxSubmissionBytes });
    }
    await limit('submission_ip', visitor);
    await limit('submission_install', install);
    await limit('submission_global', 'all');
    if (await store.countPendingSubmissions() >= config.maxPendingSubmissions) {
      fail(503, 'queue_full', 'The review queue is full. Try again in a few days.');
    }
    const body = await readBody(c, config.maxSubmissionBytes, ['application/zip']);
    if (body.length < 22 || body.readUInt32LE(0) !== 0x04034b50) {
      fail(422, 'invalid_submission', 'The upload is not a ZIP.',
        { problems: [{ code: 'bad_bundle', message: 'The upload does not start as a ZIP file.' }] });
    }
    const bundleHash = sha256(body);
    const twin = await store.findPendingByBundle(bundleHash);
    if (twin) fail(409, 'duplicate_submission', 'These exact files are already waiting for review.');
    const checked = validateBundle(body, { requireSource: config.requireSource, allowAudio: config.allowClearedAudio });
    if (!checked.ok) {
      fail(422, 'invalid_submission', 'The submission did not pass the checks. Nothing was stored.',
        { problems: checked.problems });
    }
    const id = randomId();
    const token = randomToken();
    const manifest = checked.manifest;
    const existing = await store.getLevel(manifest.slug);
    for (const [name, data] of checked.files) await files.put(`submissions/${id}/${name}`, data, contentType(name));
    await store.createSubmission({ id, token_hash: sha256Hex(token), install_hash: install, slug: manifest.slug,
      title: cleanText(manifest.title, 120), summary: submissionSummary(manifest, Boolean(existing)),
      files: [...checked.files.keys()], bundle_sha256: bundleHash, bundle_bytes: body.length,
      audio_state: checked.awaitsAudio ? 'awaited' : 'none', created_at: now() });
    noStore(c);
    return c.json({ id, status: 'pending', status_token: token, status_url: `${base(c)}/v1/submissions/${id}`,
      slug: manifest.slug, audio: checked.awaitsAudio ? { state: 'awaited', file: manifest.files.audio } : null }, 201);
  });

  /** The submission a status token belongs to. The same answer for a wrong id and a wrong token. */
  async function ownSubmission(c) {
    await limit('status_ip', addressKey(c));
    const header = c.req.header('authorization') || '';
    const token = header.startsWith('Bearer ') ? header.slice(7).trim() : '';
    const id = c.req.param('id');
    const submission = /^[0-9a-f]{24}$/.test(id) ? await store.getSubmission(id) : null;
    if (!submission || !token || !matchesAnyHash(token, [submission.token_hash])) {
      fail(404, 'no_such_submission', 'There is no such submission, or the status token is wrong.');
    }
    return submission;
  }

  const statusView = (submission) => ({ id: submission.id, slug: submission.slug, title: submission.title,
    status: submission.status, reason: submission.reason, published: submission.publish_ref,
    audio_state: submission.audio_state, created_at: submission.created_at, decided_at: submission.decided_at });

  app.get('/v1/submissions/:id', async (c) => {
    const submission = await ownSubmission(c);
    noStore(c);
    return c.json({ submission: statusView(submission) });
  });

  app.delete('/v1/submissions/:id', async (c) => {
    const submission = await ownSubmission(c);
    if (!(await store.decideSubmission(submission.id, 'withdrawn', {}, now()))) {
      fail(409, 'already_decided', `The submission is already ${submission.status}.`);
    }
    await files.deletePrefix(`submissions/${submission.id}/`);
    noStore(c);
    return c.json({ submission: statusView(await store.getSubmission(submission.id)) });
  });

  // Cleared audio: only for a submission whose manifest declares the right to share it, and only
  // while ALLOW_CLEARED_AUDIO is on. Everywhere else these answer "audio_disabled".
  async function audioSubmission(c) {
    if (!config.allowClearedAudio) fail(403, 'audio_disabled', 'This server does not accept audio.');
    if (!(await settings()).uploads_enabled) fail(503, 'uploads_disabled', 'Submissions are switched off for now.');
    const submission = await ownSubmission(c);
    if (submission.status !== 'pending' || submission.audio_state === 'none') {
      fail(409, 'audio_not_expected', 'This submission does not wait for audio.');
    }
    const manifest = JSON.parse((await files.get(`submissions/${submission.id}/manifest.json`)).toString('utf8'));
    return { submission, manifest };
  }

  async function acceptAudio(submission, manifest, data) {
    const name = manifest.files.audio;
    const problems = [];
    if (data.length !== manifest.files.audio_bytes) {
      problems.push({ code: 'size_mismatch', message: `${name} is ${data.length} bytes; the manifest says ${manifest.files.audio_bytes}.` });
    }
    if (sha256(data) !== manifest.files.audio_sha256) {
      problems.push({ code: 'hash_mismatch', message: `${name} does not match files.audio_sha256.` });
    }
    const found = hostedAudio(data, manifest.duration_seconds);
    problems.push(...found.problems);
    if (found.name && found.name !== name) {
      problems.push({ code: 'bad_audio_file', message: `${name} holds ${HOSTED_AUDIO_NAMES[found.name]} audio; it must be named ${found.name}.` });
    }
    if (problems.length) {
      await files.delete(`submissions/${submission.id}/${name}`);
      await store.setSubmissionAudio(submission.id, 'awaited', null);
      fail(422, 'invalid_audio', 'The audio did not pass the checks. Nothing was stored.', { problems });
    }
    await files.put(`submissions/${submission.id}/${name}`, data, contentType(name));
    await store.setSubmissionAudio(submission.id, 'stored', name);
  }

  // Where to send the audio: straight to the file store when it offers that (bodies over the
  // platform's request limit cannot pass through a function), else to the PUT route below.
  app.post('/v1/submissions/:id/audio-upload', async (c) => {
    const { submission, manifest } = await audioSubmission(c);
    const key = `submissions/${submission.id}/${manifest.files.audio}`;
    const direct = await files.directUpload?.(key, { maxBytes: MAX_AUDIO_BYTES,
      contentTypes: [contentType(manifest.files.audio)], validForSeconds: 900 });
    noStore(c);
    return c.json(direct ? { upload: direct, then: `${base(c)}/v1/submissions/${submission.id}/audio/complete` }
      : { upload: { kind: 'put', url: `${base(c)}/v1/submissions/${submission.id}/audio`,
        content_type: contentType(manifest.files.audio), max_bytes: MAX_AUDIO_BYTES } });
  });

  app.put('/v1/submissions/:id/audio', async (c) => {
    const { submission, manifest } = await audioSubmission(c);
    const data = await readBody(c, MAX_AUDIO_BYTES, [contentType(manifest.files.audio)]);
    await acceptAudio(submission, manifest, data);
    noStore(c);
    return c.json({ submission: statusView(await store.getSubmission(submission.id)) });
  });

  app.post('/v1/submissions/:id/audio/complete', async (c) => {
    const { submission, manifest } = await audioSubmission(c);
    const data = await files.get(`submissions/${submission.id}/${manifest.files.audio}`);
    if (!data) fail(409, 'audio_missing', 'No audio has arrived for this submission.');
    if (data.length > MAX_AUDIO_BYTES) {
      await files.delete(`submissions/${submission.id}/${manifest.files.audio}`);
      fail(422, 'invalid_audio', 'The audio is too large.',
        { problems: [{ code: 'audio_too_large', message: `The audio is ${data.length} bytes; the limit is ${MAX_AUDIO_BYTES}.` }] });
    }
    await acceptAudio(submission, manifest, data);
    noStore(c);
    return c.json({ submission: statusView(await store.getSubmission(submission.id)) });
  });

  // ---------------------------------------------------------------- maintainer

  const maintainer = new Hono();
  maintainer.use('*', async (c, next) => {
    c.header('Cache-Control', 'no-store');
    if (!config.maintainerTokenHashes.length) {
      fail(503, 'maintainer_disabled', 'No maintainer token is configured on this server.');
    }
    const visitor = addressKey(c);
    const [max, seconds] = config.rateLimits.maintainer_failures_ip;
    if (await store.peek(`maintainer_failures_ip:${visitor}`, seconds, now()) >= max) {
      fail(429, 'rate_limited', 'Too many wrong tokens. Try again later.', { retry_after: seconds });
    }
    const header = c.req.header('authorization') || '';
    const token = header.startsWith('Bearer ') ? header.slice(7).trim() : '';
    if (!token || !matchesAnyHash(token, config.maintainerTokenHashes)) {
      await store.hit(`maintainer_failures_ip:${visitor}`, max, seconds, now());
      c.header('WWW-Authenticate', 'Bearer');
      fail(401, 'unauthorized', 'A valid maintainer token is required.');
    }
    await next();
  });

  const maintainerView = (submission) => ({ ...statusView(submission), summary: submission.summary,
    files: submission.files, bundle_bytes: submission.bundle_bytes, bundle_sha256: submission.bundle_sha256,
    audio_name: submission.audio_name });

  async function anySubmission(c) {
    const id = c.req.param('id');
    const submission = /^[0-9a-f]{24}$/.test(id) ? await store.getSubmission(id) : null;
    if (!submission) fail(404, 'no_such_submission', 'There is no such submission.');
    return submission;
  }

  async function submissionFiles(submission) {
    const loaded = new Map();
    for (const name of submission.files) {
      const data = await files.get(`submissions/${submission.id}/${name}`);
      if (!data) fail(410, 'files_gone', 'The files of this submission have been deleted.');
      loaded.set(name, data);
    }
    return loaded;
  }

  maintainer.get('/submissions', async (c) => {
    const status = c.req.query('status') ?? 'pending';
    if (!['pending', 'accepted', 'rejected', 'withdrawn'].includes(status)) fail(400, 'bad_query', 'Unknown status.');
    return c.json({ submissions: (await store.listSubmissions({ status })).map(maintainerView) });
  });

  maintainer.get('/submissions/:id', async (c) => c.json({ submission: maintainerView(await anySubmission(c)) }));

  // The submission as one ZIP of the packed level folder, for a playtest. Audio is fetched separately.
  maintainer.get('/submissions/:id/bundle', async (c) => {
    const submission = await anySubmission(c);
    const bundle = writeZip(await submissionFiles(submission), { compress: false });
    const response = send(c, bundle, 'bundle.zip', 'no-store');
    response.headers.set('content-disposition', `attachment; filename="${submission.slug}.submission.zip"`);
    return response;
  });

  maintainer.get('/submissions/:id/files/:name', async (c) => {
    const submission = await anySubmission(c);
    const name = c.req.param('name');
    if (!submission.files.includes(name) && name !== submission.audio_name) fail(404, 'no_such_file', 'No such file.');
    const data = await files.get(`submissions/${submission.id}/${name}`);
    if (!data) fail(410, 'files_gone', 'The files of this submission have been deleted.');
    return send(c, data, name, 'no-store');
  });

  maintainer.post('/submissions/:id/accept', async (c) => {
    const submission = await anySubmission(c);
    if (submission.status !== 'pending') fail(409, 'already_decided', `The submission is already ${submission.status}.`);
    if (submission.audio_state === 'awaited') fail(409, 'audio_missing', 'The submission declares audio that has not arrived.');
    const loaded = await submissionFiles(submission);
    if (submission.audio_state === 'stored') {
      loaded.set(submission.audio_name, await files.get(`submissions/${submission.id}/${submission.audio_name}`));
    }
    const manifest = JSON.parse(loaded.get('manifest.json').toString('utf8'));
    const time = now();
    let published;
    try {
      published = await publisher.publish({ manifest, files: loaded, now: time, submissionId: submission.id,
        today: new Date(time * 1000).toISOString().slice(0, 10) });
    } catch (error) {
      console.error(error);
      // Nothing was decided: the submission is still pending and its files are still there.
      fail(502, 'publish_failed', 'Publishing failed, so the submission is still pending. The server log has the cause.');
    }
    if (!(await store.decideSubmission(submission.id, 'accepted', { publishRef: published.ref }, time))) {
      fail(409, 'already_decided', 'The submission was decided by another request.');
    }
    await files.deletePrefix(`submissions/${submission.id}/`);
    settingsCache = null;
    return c.json({ submission: maintainerView(await store.getSubmission(submission.id)), listed: published.listed });
  });

  maintainer.post('/submissions/:id/reject', async (c) => {
    const submission = await anySubmission(c);
    const reason = cleanText((await readJson(c)).reason, MAX_REASON_CHARS, { lines: true });
    if (!reason) fail(422, 'reason_required', 'Give the submitter a reason.');
    if (!(await store.decideSubmission(submission.id, 'rejected', { reason }, now()))) {
      fail(409, 'already_decided', `The submission is already ${submission.status}.`);
    }
    await files.deletePrefix(`submissions/${submission.id}/`);
    return c.json({ submission: maintainerView(await store.getSubmission(submission.id)) });
  });

  maintainer.get('/reviews', async (c) => {
    const status = c.req.query('status') ?? 'pending';
    if (!['pending', 'approved', 'rejected'].includes(status)) fail(400, 'bad_query', 'Unknown status.');
    return c.json({ reviews: await store.listReviews({ status, limit: 200 }) });
  });

  for (const [verb, status] of [['approve', 'approved'], ['reject', 'rejected']]) {
    maintainer.post(`/reviews/:id/${verb}`, async (c) => {
      if (!(await store.moderateReview(c.req.param('id'), status, now()))) fail(404, 'no_such_review', 'No such review.');
      return c.json({ id: c.req.param('id'), status });
    });
  }

  for (const [verb, status] of [['list', 'listed'], ['unlist', 'unlisted']]) {
    maintainer.post(`/levels/:slug/${verb}`, async (c) => {
      if (!(await store.setLevelStatus(c.req.param('slug'), status, now()))) fail(404, 'no_such_level', 'No such level.');
      await store.bumpIndexVersion();
      settingsCache = null;
      return c.json({ slug: c.req.param('slug'), status });
    });
  }

  // Hybrid layout: copy the list of levels from the static index, so that ratings and counts
  // have rows to attach to. Levels that left the index are unlisted; their counters are kept.
  maintainer.post('/levels/sync', async (c) => {
    if (config.filesMode !== 'static') fail(409, 'not_static', 'This server holds the level files itself; there is no index to copy.');
    const response = await fetcher(`${config.staticBaseUrl}/index.json`, { redirect: 'error' });
    if (!response.ok) fail(502, 'index_unreachable', `The static index answered ${response.status}.`);
    const text = await response.text();
    if (text.length > MAX_INDEX_BYTES) fail(502, 'index_unreadable', 'The static index is too large.');
    let index;
    try {
      index = JSON.parse(text);
    } catch {
      index = null;
    }
    if (!index || !Array.isArray(index.levels)) fail(502, 'index_unreadable', 'The static index is not an index.');
    const time = now();
    const slugs = [];
    let skipped = 0;
    for (const entry of index.levels) {
      const level = levelFromIndexEntry(entry);
      if (!level) {
        skipped += 1;
        continue;
      }
      await store.upsertLevel({ ...level, status: 'listed' }, time);
      slugs.push(level.slug);
    }
    const unlisted = await store.unlistStaticExcept(slugs, time);
    await store.bumpIndexVersion();
    settingsCache = null;
    return c.json({ listed: slugs.length, skipped, unlisted });
  });

  maintainer.get('/settings', async (c) => {
    settingsCache = null;
    return c.json({ settings: await settings(), kill_switches: { uploads: config.disableUploads,
      reviews: config.disableReviews, ratings: config.disableRatings } });
  });

  maintainer.put('/settings', async (c) => {
    const body = await readJson(c);
    for (const [key, value] of Object.entries(body)) {
      const kind = SETTINGS[key];
      if (!kind) fail(422, 'bad_setting', `Unknown setting ${JSON.stringify(key)}.`);
      if (kind === 'bool') {
        if (typeof value !== 'boolean') fail(422, 'bad_setting', `${key} must be true or false.`);
        await store.setMeta(`setting:${key}`, value ? '1' : '0');
      } else if (kind === 'version') {
        if (typeof value !== 'string' || !/^\d+\.\d+\.\d+$/.test(value)) fail(422, 'bad_setting', `${key} must look like 1.2.3.`);
        await store.setMeta(`setting:${key}`, value);
      } else {
        if (typeof value !== 'string') fail(422, 'bad_setting', `${key} must be text.`);
        await store.setMeta(`setting:${key}`, cleanText(value, 280));
      }
    }
    settingsCache = null;
    return c.json({ settings: await settings() });
  });

  maintainer.get('/export', async (c) => c.json({ exported_at: now(), ...(await store.exportAll()) }));
  maintainer.post('/purge', async (c) => c.json({ deleted: await store.purge(now()) }));

  app.route('/v1/maintainer', maintainer);

  // ---------------------------------------------------------------- pages

  const html = (c, body, cache = PAGE_CACHE, status = 200) => c.html(body, status, {
    'Cache-Control': cache, 'Content-Security-Policy': PAGE_SECURITY, 'X-Frame-Options': 'DENY' });
  const asset = (body, type) => (c) => c.body(body, 200, { 'Content-Type': type, 'Cache-Control': ASSET_CACHE });
  const pageUrl = (c) => (level, name) => fileUrl(level, name, where(c));

  app.get('/', async (c) => {
    let query;
    try {
      query = listingQuery(c);
    } catch {
      query = {};
    }
    return html(c, libraryPage(await store.listLevels({ ...query, limit: 100 }), query, pageUrl(c)));
  });
  app.get('/levels/:slug', async (c) => {
    const slug = c.req.param('slug');
    const level = SLUG.test(slug) ? await store.getLevel(slug) : null;
    if (!level || level.status !== 'listed') return html(c, notFoundPage(), 'no-store', 404);
    const reviews = (await settings()).reviews_enabled ? await store.listReviews({ slug, limit: 20 }) : [];
    return html(c, levelPage(level, reviews, pageUrl(c), `/v1/levels/${slug}/download`));
  });
  app.get('/privacy', (c) => html(c, privacyPage()));
  app.get('/privacy.txt', (c) => c.text(`${PRIVACY_NOTE.join('\n\n')}\n`, 200, { 'Cache-Control': PAGE_CACHE }));
  app.get('/maintainer', (c) => html(c, maintainerPage(), 'no-store'));
  app.get('/assets/site.css', asset(SITE_CSS, 'text/css; charset=utf-8'));
  app.get('/assets/maintainer.js', asset(MAINTAINER_JS, 'text/javascript; charset=utf-8'));
  app.get('/brand/mark.svg', asset(brand.mark, 'image/svg+xml'));
  app.get('/brand/lockup.svg', asset(brand.lockup, 'image/svg+xml'));
  app.get('/brand/favicon.svg', asset(brand.favicon, 'image/svg+xml'));
  app.get('/favicon.ico', (c) => c.redirect('/brand/favicon.svg', 302));
  app.get('/robots.txt', (c) => c.text('User-agent: *\nDisallow: /v1/\nDisallow: /maintainer\n', 200,
    { 'Cache-Control': ASSET_CACHE }));

  return app;
}
