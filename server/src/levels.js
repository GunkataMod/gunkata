// Turning a manifest or an index entry into the level record the store keeps, and that record
// into what the API returns.
import { cleanText } from './security.js';
import { MAX_DESCRIPTION_CHARS, MAX_NAME_CHARS, PREVIEW_NAME, SLUG, sourceProblem } from './validate/manifest.js';

const text = (value, limit = MAX_NAME_CHARS) => cleanText(value, limit);
const TAG = /^[a-z0-9]+(?:-[a-z0-9]+)*$/;

function common(entry, filesOrigin) {
  const requires = Array.isArray(entry.requires) ? entry.requires.filter((item) => typeof item === 'string')
    .map((item) => text(item, 60)).slice(0, 20) : [];
  const workout = entry.workout && typeof entry.workout === 'object' ? Object.fromEntries(
    ['squats_per_minute', 'leans_per_minute', 'strikes_per_minute', 'intensity']
      .map((key) => [key, Number.isFinite(entry.workout[key]) ? entry.workout[key] : 0])) : null;
  const source = entry.source && sourceProblem(entry.source) === null ? entry.source.url : null;
  return {
    slug: entry.slug,
    title: text(entry.title) || entry.slug,
    description: cleanText(entry.description, MAX_DESCRIPTION_CHARS, { lines: true }),
    song: { title: text(entry.song?.title), artist: text(entry.song?.artist) },
    mapper: text(entry.mapper),
    duration_seconds: Number(entry.duration_seconds) || 0,
    tempo_bpm: Number.isFinite(entry.tempo_bpm) ? entry.tempo_bpm : null,
    tags: Array.isArray(entry.tags) ? entry.tags.filter((tag) => typeof tag === 'string' && TAG.test(tag)).slice(0, 8) : [],
    requires,
    modkit_game_version: requires.length && entry.modkit ? text(entry.modkit.game_version, 40) || null : null,
    difficulties: Array.isArray(entry.difficulties) ? entry.difficulties.map((item) => text(item, 40)).slice(0, 8) : [],
    workout,
    source_url: source,
    added: typeof entry.added === 'string' && /^\d{4}-\d{2}-\d{2}$/.test(entry.added) ? entry.added : null,
    files_origin: filesOrigin,
  };
}

/** The level record for a manifest whose files this server (or the index repository) holds. */
export function levelFromManifest(manifest, filesOrigin) {
  if (!SLUG.test(manifest.slug ?? '')) throw new Error('the manifest has no usable slug');
  return {
    ...common(manifest, filesOrigin),
    audio_included: Boolean(manifest.audio?.included),
    level_bytes: manifest.files.level_bytes,
    level_sha256: manifest.files.level_sha256,
    has_cover: manifest.files.cover === 'cover.png',
    previews: manifest.files.previews.filter((name) => PREVIEW_NAME.test(name)),
  };
}

/** The level record for one entry of the static index.json. Null when the entry is unusable. */
export function levelFromIndexEntry(entry) {
  if (!entry || typeof entry !== 'object' || !SLUG.test(entry.slug ?? '') || entry.slug.length > 80
      || !/^[0-9a-f]{64}$/.test(entry.level_sha256 ?? '') || !Number.isInteger(entry.level_bytes)) return null;
  const base = (value) => (typeof value === 'string' ? value.slice(value.lastIndexOf('/') + 1) : '');
  return {
    ...common(entry, 'static'),
    audio_included: Boolean(entry.audio_included),
    level_bytes: entry.level_bytes,
    level_sha256: entry.level_sha256,
    has_cover: base(entry.cover) === 'cover.png',
    previews: (Array.isArray(entry.previews) ? entry.previews : []).map(base).filter((name) => PREVIEW_NAME.test(name)),
  };
}

export function ratingOf(level) {
  return { average: level.rating_count ? Math.round((level.rating_sum / level.rating_count) * 100) / 100 : null,
    count: level.rating_count };
}

/** Where a level's files are fetched from. */
export function fileUrl(level, name, { base, staticBaseUrl }) {
  return level.files_origin === 'static' ? `${staticBaseUrl}/${level.slug}/${name}`
    : `${base}/v1/levels/${level.slug}/files/${name}`;
}

/** A level as the API gives it. */
export function publicLevel(level, where) {
  return {
    slug: level.slug, title: level.title, description: level.description, song: level.song, mapper: level.mapper,
    duration_seconds: level.duration_seconds, tempo_bpm: level.tempo_bpm, tags: level.tags,
    requires: level.requires, requires_modkit: level.requires_modkit, modkit_game_version: level.modkit_game_version,
    difficulties: level.difficulties, workout: level.workout,
    source: level.source_url ? { kind: 'link', url: level.source_url } : null,
    audio_included: level.audio_included, added: level.added,
    level_bytes: level.level_bytes, level_sha256: level.level_sha256,
    rating: ratingOf(level), downloads: level.downloads,
    urls: {
      // Always this server: it counts the download, then sends the file or redirects to it.
      download: `${where.base}/v1/levels/${level.slug}/download`,
      manifest: fileUrl(level, 'manifest.json', where),
      cover: level.has_cover ? fileUrl(level, 'cover.png', where) : null,
      previews: level.previews.map((name) => fileUrl(level, name, where)),
      page: `${where.base}/levels/${level.slug}`,
    },
  };
}
