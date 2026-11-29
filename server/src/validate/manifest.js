// The manifest of a shared level: schema and value checks.
// Ported from tools/share_level.py (_check_schema, _check_manifest, source_problem, licence_problem).
// Problem codes are the tool's, so the app can show the same messages for both.
import zlib from 'node:zlib';
import { HOSTED_AUDIO_NAMES } from './sniff.js';

export const FORMAT = 3;
export const LEVEL_ZIP = 'level.gunkata.zip';
export const LEVEL_ZIPS = [LEVEL_ZIP, 'level.whipfit.zip'];
export const MAX_PREVIEWS = 6;
export const MAX_NAME_CHARS = 120;
export const MAX_DESCRIPTION_CHARS = 2000;
export const MAX_URL_CHARS = 500;
export const MAX_TAGS = 8;
export const MIN_DURATION_SECONDS = 10;
export const MAX_DURATION_SECONDS = 1200;
export const DURATION_TOLERANCE_SECONDS = 1;
export const AUDIO_LICENCES = ['own work', 'permission', 'CC0-1.0', 'CC-BY-3.0', 'CC-BY-4.0', 'CC-BY-SA-3.0',
  'CC-BY-SA-4.0', 'CC-BY-NC-3.0', 'CC-BY-NC-4.0', 'CC-BY-NC-SA-3.0', 'CC-BY-NC-SA-4.0'];

export const SLUG = /^[a-z0-9]+(?:-[a-z0-9]+)*$/;
export const PREVIEW_NAME = /^preview-[1-9][0-9]?\.png$/;
const TAG = /^[a-z0-9]+(?:-[a-z0-9]+)*$/;
const DATE = /^\d{4}-\d{2}-\d{2}$/;
const SHA256 = /^[0-9a-f]{64}$/;

// Fingerprint version 1 (docs/sharing.md, "The fingerprint").
const FINGERPRINT = { version: 1, sampleRate: 12000, hop: 120, window: 960, floorDb: -60,
  bandEdges: [80, 125, 190, 280, 400, 570, 800, 1120, 1560, 2160, 2950, 3900, 5000] };
const FRAME_RATE = FINGERPRINT.sampleRate / FINGERPRINT.hop;

// Leaf types: 'int', 'number', 'text', 'object', 'bool', 'null'; a list of them means "any of".
const NUMBER = ['number'];
const TEXT_OR_NULL = ['text', 'null'];
const SCHEMA = {
  format: ['int'], slug: ['text'], title: ['text'], description: ['text'],
  song: { title: ['text'], artist: ['text'] }, mapper: ['text'],
  tool: { name: ['text'], version: ['text'] },
  source: ['object', 'null'], tags: [['text']], added: TEXT_OR_NULL,
  workout: { squats_per_minute: NUMBER, leans_per_minute: NUMBER, strikes_per_minute: NUMBER, intensity: NUMBER },
  duration_seconds: NUMBER, tempo_bpm: ['number', 'null'], difficulties: [['text']],
  audio: { file: ['text'], sample_rate: ['int'], channels: ['int'], included: ['bool'], fingerprint: {
    version: ['int'], sample_rate: ['int'], hop: ['int'], window: ['int'], band_edges_hz: [NUMBER],
    floor_db: NUMBER, first_onset_seconds: NUMBER, onset_frames: ['int'], onset_envelope: ['text'],
    band_rows: ['int'], band_table: ['text'] } },
  requires: [['text']], modkit: ['object', 'null'], sequences: [['text']],
  counts: { prop_models: ['int'], model_triangles: ['int'], placed_triangles: ['int'], ground_triangles: ['int'],
    enemies: ['object'], obstacles: ['object'] },
  files: { level: ['text'], level_sha256: ['text'], level_bytes: ['int'], cover: TEXT_OR_NULL, previews: [['text']],
    audio: TEXT_OR_NULL, audio_sha256: TEXT_OR_NULL, audio_bytes: ['int', 'null'] },
};

const isObject = (value) => value !== null && typeof value === 'object' && !Array.isArray(value);
const has = (object, key) => Object.prototype.hasOwnProperty.call(object, key);
const KIND_TESTS = {
  // JSON has one number type, so 1.0 passes as a whole number here where Python's reader refuses it.
  int: (value) => Number.isInteger(value),
  number: (value) => typeof value === 'number' && Number.isFinite(value),
  text: (value) => typeof value === 'string',
  object: isObject,
  bool: (value) => typeof value === 'boolean',
  null: (value) => value === null,
};
const KIND_NAMES = { int: 'a whole number', number: 'a number', text: 'text', object: 'an object',
  bool: 'true or false', null: 'null' };

function checkSchema(value, schema, where, bad) {
  if (isObject(schema)) {
    if (!isObject(value)) {
      bad('manifest_wrong_type', `${where || 'the manifest'} must be an object.`);
      return;
    }
    for (const [key, inner] of Object.entries(schema)) {
      const path = where ? `${where}.${key}` : key;
      if (!has(value, key)) bad('manifest_missing_key', `${path} is missing.`);
      else checkSchema(value[key], inner, path, bad);
    }
  } else if (Array.isArray(schema[0])) {
    if (!Array.isArray(value)) {
      bad('manifest_wrong_type', `${where} must be a list.`);
      return;
    }
    value.forEach((item, index) => checkSchema(item, schema[0], `${where}[${index}]`, bad));
  } else if (!schema.some((kind) => KIND_TESTS[kind](value))) {
    bad('manifest_wrong_type', `${where} must be ${schema.map((kind) => KIND_NAMES[kind]).join(' or ')}.`);
  }
}

/** Why `source` is not a usable link record, or null. No network is used. */
export function sourceProblem(source) {
  if (!isObject(source)) return 'source must be an object with "kind" and "url"';
  if (Object.keys(source).some((key) => !['kind', 'url', 'start_offset_hint'].includes(key))) {
    return 'source has keys other than kind, url and start_offset_hint';
  }
  if (source.kind !== 'link') return 'source.kind must be "link"';
  const url = source.url;
  if (typeof url !== 'string' || !url || [...url].length > MAX_URL_CHARS) {
    return `source.url must be text of at most ${MAX_URL_CHARS} characters`;
  }
  // eslint-disable-next-line no-control-regex
  if (/[\u0000- \u007f]/.test(url)) return 'source.url contains a space or control character';
  const match = /^([a-zA-Z][a-zA-Z0-9+.-]*):\/\/([^/?#]*)/.exec(url);
  if (!match || match[1].toLowerCase() !== 'https') return 'source.url must start with https://';
  let authority = match[2];
  if (authority.includes('@')) return 'source.url must not carry a user name or password';
  const port = /:(\d*)$/.exec(authority);
  if (port) {
    if (port[1] && Number(port[1]) > 65535) return 'source.url is not a well-formed address';
    authority = authority.slice(0, port.index);
  }
  const host = authority.toLowerCase();
  if (!host.replace(/^\.+|\.+$/g, '').includes('.') || !/^[a-z0-9.-]+$/.test(host)) {
    return 'source.url has no proper host name';
  }
  const hint = source.start_offset_hint;
  if (hint !== undefined && hint !== null && (typeof hint !== 'number' || !Number.isFinite(hint)
      || hint < -600 || hint > 600)) {
    return 'source.start_offset_hint must be a number of seconds between -600 and 600';
  }
  return null;
}

function licenceProblem(licence, note) {
  if (!AUDIO_LICENCES.includes(licence)) return `audio.licence must be one of: ${AUDIO_LICENCES.join(', ')}`;
  const length = typeof note === 'string' ? [...note.trim()].length : -1;
  if (length < 20 || length > 600) {
    return 'audio.licence_note must say in a sentence why you may share this recording (20 to 600 characters)';
  }
  return null;
}

/** Bytes a packed fingerprint table unpacks to, reading no more than one past `expected`. */
function tableLength(text, expected) {
  if (text.length % 4 !== 0 || !/^[A-Za-z0-9+/]*={0,2}$/.test(text)) throw new Error('it is not base64');
  const packed = Buffer.from(text, 'base64');
  let result;
  try {
    result = zlib.inflateSync(packed, { maxOutputLength: expected + 1, info: true });
  } catch (error) {
    throw new Error(error.code === 'ERR_BUFFER_TOO_LARGE' ? 'it is longer than declared' : 'it is not zlib data');
  }
  if (result.engine.bytesWritten !== packed.length) throw new Error('it has bytes after its end');
  return result.buffer.length;
}

const chars = (text) => [...text].length;

/**
 * Check a parsed manifest. Returns true when the schema passed, so that checks which compare
 * the manifest with the files may read its values.
 * @param {unknown} manifest
 * @param {(code: string, message: string) => void} bad
 * @param {{requireSource?: boolean, allowAudio?: boolean}} options
 */
export function checkManifest(manifest, bad, options = {}) {
  let schemaProblems = 0;
  const count = (code, message) => { schemaProblems += 1; bad(code, message); };
  checkSchema(manifest, SCHEMA, '', count);
  if (!schemaProblems && manifest.format !== FORMAT) {
    count('unsupported_format', `format is ${manifest.format}; this server checks format ${FORMAT}.`);
  }
  if (schemaProblems) return false;

  const source = manifest.source;
  if (source === null) {
    if (options.requireSource !== false) {
      bad('no_source', 'source is null: the level does not say where the recording it was charted to can be '
        + 'found. Add it with "set-source FOLDER --source-url https://...".');
    }
  } else {
    const problem = sourceProblem(source);
    if (problem) bad('bad_source', `${problem}.`);
  }
  const tags = manifest.tags;
  if (tags.length > MAX_TAGS || new Set(tags).size !== tags.length
      || !tags.every((tag) => TAG.test(tag) && tag.length <= 24)) {
    bad('bad_tags', `tags must be up to ${MAX_TAGS} different lowercase words (letters, digits, hyphens; `
      + 'at most 24 characters each).');
  }
  if (manifest.added !== null && !DATE.test(manifest.added)) {
    bad('manifest_value', 'added must be a date as YYYY-MM-DD, or null.');
  }
  const declared = manifest.audio;
  const hosted = manifest.files.audio;
  if (declared.included) {
    if (!options.allowAudio) {
      bad('audio_not_accepted', 'audio.included is true, and this server does not take levels with audio. '
        + 'Share the level without it; players supply their own copy of the song.');
    }
    const problem = licenceProblem(declared.licence, declared.licence_note);
    if (problem) bad('bad_audio_licence', `audio.included is true, so ${problem}.`);
    if (!has(HOSTED_AUDIO_NAMES, hosted ?? '')) {
      bad('bad_file_name', `files.audio is ${JSON.stringify(hosted)}; it must be one of `
        + `${Object.keys(HOSTED_AUDIO_NAMES).join(', ')}.`);
    }
    if (!SHA256.test(manifest.files.audio_sha256 || '')) {
      bad('manifest_value', 'files.audio_sha256 is not 64 lowercase hexadecimal digits.');
    }
  } else if (hosted !== null || has(declared, 'licence') || has(declared, 'licence_note')) {
    bad('undeclared_audio', 'audio.included is false, so files.audio must be null and audio must carry no '
      + 'licence: a level hosts audio only with the declaration that it may be shared.');
  }
  const slug = manifest.slug;
  if (!SLUG.test(slug) || slug.length > 80) {
    bad('bad_slug', `slug ${JSON.stringify(slug)} must be lowercase letters, digits and single hyphens, at most 80 long.`);
  }
  const texts = [['title', manifest.title, MAX_NAME_CHARS], ['description', manifest.description, MAX_DESCRIPTION_CHARS],
    ['song.title', manifest.song.title, MAX_NAME_CHARS], ['song.artist', manifest.song.artist, MAX_NAME_CHARS],
    ['mapper', manifest.mapper, MAX_NAME_CHARS]];
  for (const [name, text, limit] of texts) {
    if (chars(text) > limit) bad('manifest_value', `${name} is ${chars(text)} characters; the limit is ${limit}.`);
  }
  if (!manifest.title.trim()) bad('manifest_value', 'title is empty.');
  if (declared.sample_rate < 8000 || declared.sample_rate > 192000 || declared.channels < 1 || declared.channels > 8) {
    bad('manifest_value', 'audio.sample_rate or audio.channels is not a plausible value.');
  }
  if (manifest.tempo_bpm !== null && (manifest.tempo_bpm < 20 || manifest.tempo_bpm > 400)) {
    bad('manifest_value', `tempo_bpm ${manifest.tempo_bpm} is not a plausible tempo.`);
  }

  const duration = manifest.duration_seconds;
  if (duration < MIN_DURATION_SECONDS || duration > MAX_DURATION_SECONDS) {
    bad('bad_duration', `duration_seconds ${duration} is outside ${MIN_DURATION_SECONDS} to ${MAX_DURATION_SECONDS}.`);
  }
  const stored = declared.fingerprint;
  const edges = stored.band_edges_hz;
  if (stored.version !== FINGERPRINT.version || stored.sample_rate !== FINGERPRINT.sampleRate
      || stored.hop !== FINGERPRINT.hop || stored.window !== FINGERPRINT.window
      || stored.floor_db !== FINGERPRINT.floorDb || edges.length !== FINGERPRINT.bandEdges.length
      || edges.some((edge, index) => edge !== FINGERPRINT.bandEdges[index])) {
    bad('unsupported_fingerprint', `The fingerprint parameters are not those of version ${FINGERPRINT.version}.`);
  } else {
    const frames = stored.onset_frames;
    const rows = stored.band_rows;
    const frameLimit = Math.floor((MAX_DURATION_SECONDS + DURATION_TOLERANCE_SECONDS) * FRAME_RATE);
    if (frames <= 0 || frames > frameLimit || rows !== Math.floor(frames / FRAME_RATE)) {
      bad('bad_fingerprint', `onset_frames ${frames} and band_rows ${rows} do not describe one recording.`);
    } else {
      const tables = [['onset_envelope', frames], ['band_table', rows * (FINGERPRINT.bandEdges.length - 1)]];
      for (const [name, expected] of tables) {
        try {
          const found = tableLength(stored[name], expected);
          if (found !== expected) {
            bad('bad_fingerprint', `${name} unpacks to ${found} bytes; the manifest declares ${expected}.`);
          }
        } catch (error) {
          bad('bad_fingerprint', `${name} does not unpack: ${error.message}.`);
        }
      }
      if (Math.abs(frames / FRAME_RATE - duration) > DURATION_TOLERANCE_SECONDS) {
        bad('bad_duration', `duration_seconds ${duration} does not fit a fingerprint of ${(frames / FRAME_RATE).toFixed(1)} s.`);
      }
    }
    if (stored.first_onset_seconds < 0 || stored.first_onset_seconds > Math.max(duration, 0)) {
      bad('bad_fingerprint', 'first_onset_seconds is outside the song.');
    }
  }

  const files = manifest.files;
  if (!LEVEL_ZIPS.includes(files.level)) {
    bad('bad_file_name', `files.level is ${JSON.stringify(files.level)}; it must be the bare name ${LEVEL_ZIP}.`);
  }
  if (!SHA256.test(files.level_sha256)) bad('manifest_value', 'files.level_sha256 is not 64 lowercase hexadecimal digits.');
  if (files.cover === null) bad('no_cover', 'The level has no cover (files.cover is null).');
  else if (files.cover !== 'cover.png') {
    bad('bad_file_name', `files.cover is ${JSON.stringify(files.cover)}; it must be cover.png.`);
  }
  const previews = files.previews;
  if (!previews.length) bad('no_preview', 'The level has no preview image (files.previews is empty).');
  if (previews.length > MAX_PREVIEWS || new Set(previews).size !== previews.length
      || !previews.every((name) => PREVIEW_NAME.test(name))) {
    bad('bad_file_name', `files.previews must be up to ${MAX_PREVIEWS} different names like preview-1.png.`);
  }

  const requires = manifest.requires;
  const kit = manifest.modkit;
  const version = kit ? kit.game_version : null;
  if (requires.length && !(typeof version === 'string' && version.trim())) {
    bad('modkit_mismatch', 'requires is not empty, so modkit.game_version must name a game version.');
  }
  if (!requires.length && kit !== null) bad('modkit_mismatch', 'requires is empty, so modkit must be null.');
  return true;
}
