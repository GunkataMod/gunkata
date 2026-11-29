// Test fixtures: a small synthetic level, packed the way "tools/share_level.py pack" packs one,
// and an app wired to an in-memory database and file store with a clock the test controls.
import { createHash } from 'node:crypto';
import zlib from 'node:zlib';
import { createApp } from '../src/app.js';
import { loadConfig } from '../src/config.js';
import { openLocal } from '../src/store/libsql.js';
import { MemoryFiles } from '../src/files/memory.js';
import { StorePublisher } from '../src/publish/store.js';
import { sha256, writeZip } from '../src/validate/bundle.js';
import { inspectLevel, workoutSummary } from '../src/validate/level.js';

export const MAINTAINER_TOKEN = 'test-maintainer-token-0123456789abcdef';
export const INSTALL_A = 'install-aaaaaaaaaaaaaaaaaaaaaa';
export const INSTALL_B = 'install-bbbbbbbbbbbbbbbbbbbbbb';
export const START = 1_800_000_000; // a fixed "now", in seconds

function chunk(kind, data) {
  const body = Buffer.concat([Buffer.from(kind, 'latin1'), data]);
  const out = Buffer.alloc(body.length + 8);
  out.writeUInt32BE(data.length, 0);
  body.copy(out, 4);
  out.writeUInt32BE(zlib.crc32(body) >>> 0, body.length + 4);
  return out;
}

/** A valid grey PNG of the given size. */
export function makePng(width = 64, height = 64) {
  const header = Buffer.alloc(13);
  header.writeUInt32BE(width, 0);
  header.writeUInt32BE(height, 4);
  header[8] = 8; // bit depth; colour type 0 (grey), no interlace
  const pixels = zlib.deflateSync(Buffer.alloc((width + 1) * height, 0x40));
  return Buffer.concat([Buffer.from('89504e470d0a1a0a', 'hex'), chunk('IHDR', header), chunk('IDAT', pixels),
    chunk('IEND', Buffer.alloc(0))]);
}

const jsonFile = (value) => Buffer.from(JSON.stringify(value), 'utf8');

/** The files of a small level without its song and with a sequence stub. `change` may edit the map. */
export function makeLevelFiles(change = () => {}) {
  const beats = [];
  for (let index = 0; index < 40; index += 1) {
    beats.push({ time: index * 0.5,
      targets: [{ enemyType: index % 5 === 0 ? 'Shield' : 'Normal', enemySequence: 'BeatSpawn_Stationary' }],
      obstacles: index % 8 === 0 ? [{ type: 'Sidestep', placement: 'Left' }] : index % 10 === 0 ? [{ type: 'Limbo' }] : [] });
  }
  const files = new Map([
    ['level.pw', jsonFile({ sceneDisplayName: 'Test Level', songLocation: 'song.ogg', difficulty: 'Normal',
      obstacleSet: 'Default', enemySet: 'Default' })],
    ['Test.pw_beat', jsonFile({ beatData: beats })],
    ['Test.pw_event', jsonFile({ events: [] })],
    ['Test.pw_geo', jsonFile({ chunkData: [{ tris: [0, 1, 2, 2, 1, 3] }] })],
    ['Test_sequenceDictionary.pw_seq', jsonFile({ version: '0.4', sequences: [{ name: 'BeatSpawn_Stationary' }] })],
    ['Test_SharedArt.pw_art', jsonFile({
      propsDictionary: [{ key: 'crate', object: { components: [{ type: 'MeshFilter', tris: [0, 1, 2, 0, 2, 3] }], children: [] } }],
      staticProps: [], dynamicProps: [],
      staticCullingRanges: [{ members: [{ name: 'crate' }, { name: 'crate' }] }] })],
    ['cover.png', makePng(64, 64)],
  ]);
  change(files);
  return files;
}

const packTable = (length) => zlib.deflateSync(Buffer.alloc(length, 1)).toString('base64');

/** The manifest "pack" would write for these level files. */
export function makeManifest(levelZip, levelFiles, overrides = {}) {
  const duration = 60;
  const frames = duration * 100;
  let found;
  try {
    found = inspectLevel(levelFiles);
  } catch {
    found = inspectLevel(makeLevelFiles()); // the test broke the level on purpose: describe the intact one
  }
  return {
    format: 3, slug: 'test-level', title: 'Test Song - Test Level', description: 'A small level for the tests.',
    song: { title: 'Test Song', artist: 'Test Artist' }, mapper: 'Tester',
    tool: { name: 'gunkata-share', version: '3.0.0' },
    source: { kind: 'link', url: 'https://example.com/music/test-song' }, tags: ['test', 'city'], added: '2026-11-01',
    workout: workoutSummary(found.beats, duration),
    duration_seconds: duration, tempo_bpm: 120, difficulties: ['Normal'],
    audio: { file: 'song.ogg', sample_rate: 48000, channels: 2, included: false, fingerprint: {
      version: 1, sample_rate: 12000, hop: 120, window: 960,
      band_edges_hz: [80, 125, 190, 280, 400, 570, 800, 1120, 1560, 2160, 2950, 3900, 5000], floor_db: -60,
      first_onset_seconds: 0.5, onset_frames: frames, onset_envelope: packTable(frames),
      band_rows: duration, band_table: packTable(duration * 12) } },
    requires: found.requires, modkit: found.requires.length ? { game_version: '1.6.0.2' } : null,
    sequences: found.sequences, counts: found.counts,
    files: { level: 'level.gunkata.zip', level_sha256: sha256(levelZip), level_bytes: levelZip.length,
      cover: 'cover.png', previews: ['preview-1.png', 'preview-2.png'], audio: null, audio_sha256: null,
      audio_bytes: null },
    ...overrides,
  };
}

/**
 * A submission bundle. Each option changes one stage:
 *   level(files)      edit the level files before they are zipped
 *   levelZip(buffer)  replace the level archive (the manifest then describes the replacement)
 *   manifest(object)  edit the manifest after it was computed
 *   folder(files)     edit the files of the bundle before it is zipped
 */
export function makeBundle(options = {}) {
  const levelFiles = makeLevelFiles(options.level);
  let levelZip = writeZip(levelFiles);
  if (options.levelZip) levelZip = options.levelZip(levelZip, levelFiles);
  const manifest = makeManifest(levelZip, levelFiles);
  if (options.manifest) options.manifest(manifest);
  const folder = new Map([
    ['manifest.json', Buffer.from(JSON.stringify(manifest, null, 1))],
    ['level.gunkata.zip', levelZip],
    ['cover.png', makePng(128, 128)],
    ['preview-1.png', makePng(96, 64)],
    ['preview-2.png', makePng(96, 64)],
  ]);
  if (options.folder) options.folder(folder, manifest);
  return writeZip(folder, { compress: false });
}

export const codes = (result) => [...new Set(result.problems.map((problem) => problem.code))].sort();

/** An app over fresh in-memory stores. `clock.now` is the time the app sees. */
export async function makeApp(environment = {}, parts = {}) {
  const config = loadConfig({
    HASH_SECRET: 'test-secret-test-secret-test-secret-0123',
    MAINTAINER_TOKEN_SHA256: createHash('sha256').update(MAINTAINER_TOKEN).digest('hex'),
    PUBLIC_BASE_URL: 'https://levels.test', TRUST_PROXY: '1', ...environment });
  const store = parts.store ?? openLocal(':memory:');
  await store.migrate();
  const files = parts.files ?? new MemoryFiles();
  const clock = { now: START };
  const publisher = parts.publisher ? parts.publisher({ store, files, config }) : new StorePublisher({ store, files });
  const app = createApp({ store, files, config, publisher, now: () => clock.now, fetch: parts.fetch, settingsTtl: 0 });

  /** Send a request. `as` is the caller: {install, ip, token, maintainer}. */
  async function call(method, path, { as = {}, json, body, headers = {} } = {}) {
    const all = { 'x-real-ip': as.ip ?? '203.0.113.7', ...headers };
    if (as.install) all['x-gunkata-install'] = as.install;
    if (as.token) all.authorization = `Bearer ${as.token}`;
    if (as.maintainer) all.authorization = `Bearer ${as.maintainer === true ? MAINTAINER_TOKEN : as.maintainer}`;
    let payload = body;
    if (json !== undefined) {
      payload = Buffer.from(JSON.stringify(json));
      all['content-type'] = 'application/json';
    }
    if (payload !== undefined && all['content-length'] === undefined) all['content-length'] = String(payload.length);
    const response = await app.request(`https://levels.test${path}`, { method, headers: all, body: payload });
    const type = response.headers.get('content-type') || '';
    const data = type.includes('json') ? await response.json() : Buffer.from(await response.arrayBuffer());
    return { status: response.status, headers: response.headers, data };
  }

  const submit = (bundle, as = { install: INSTALL_A }, headers = {}) => call('POST', '/v1/submissions',
    { as, body: bundle, headers: { 'content-type': 'application/zip', ...headers } });

  /** Put a listed level straight into the store. */
  async function addLevel(slug = 'test-level', overrides = {}) {
    const levelFiles = makeLevelFiles();
    const levelZip = writeZip(levelFiles);
    const manifest = makeManifest(levelZip, levelFiles, { slug, ...overrides });
    await publisher.publish({ manifest, now: clock.now, today: '2026-11-01', submissionId: '0'.repeat(24),
      files: new Map([['manifest.json', Buffer.from(JSON.stringify(manifest))], ['level.gunkata.zip', levelZip],
        ['cover.png', makePng()], ['preview-1.png', makePng()], ['preview-2.png', makePng()]]) });
    return manifest;
  }

  return { app, store, files, config, clock, call, submit, addLevel };
}
