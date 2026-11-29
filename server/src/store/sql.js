// The data store. One implementation, in SQL, behind the methods the app calls; the database
// it talks to is a libSQL client:
//   - tests and local development: a SQLite file or ":memory:" (openLocal in ./libsql.js)
//   - production: a Turso database over HTTPS (openRemote in ./libsql.js)
// Both speak the same SQL, so what the tests exercise is what production runs.
//
// `db` needs three methods: execute({sql, args}) -> {rows, rowsAffected}, batch([...], 'write')
// (all or nothing) and executeMultiple(sql).
import { MIGRATIONS } from './migrations.js';

const json = (value) => JSON.stringify(value ?? null);
const parse = (text, fallback) => { try { return text == null ? fallback : JSON.parse(text); } catch { return fallback; } };
const day = (seconds) => new Date(seconds * 1000).toISOString().slice(0, 10);

const SORTS = {
  added: 'COALESCE(added, \'\')',
  title: 'title COLLATE NOCASE',
  // A damped mean: three imaginary 3.5-star votes keep one 5-star vote from topping the list.
  rating: '(rating_sum + 10.5) / (rating_count + 3.0)',
  downloads: 'downloads',
  duration: 'duration_seconds',
  tempo: 'COALESCE(tempo_bpm, 0)',
  intensity: 'COALESCE(intensity, 0)',
};
export const SORT_KEYS = Object.keys(SORTS);
const DEFAULT_ORDER = { added: 'desc', title: 'asc', rating: 'desc', downloads: 'desc', duration: 'asc', tempo: 'asc',
  intensity: 'desc' };

function levelFromRow(row) {
  return {
    slug: row.slug, title: row.title, description: row.description,
    song: { title: row.song_title, artist: row.song_artist }, mapper: row.mapper,
    duration_seconds: row.duration_seconds, tempo_bpm: row.tempo_bpm,
    tags: parse(row.tags, []), requires: parse(row.requires, []), requires_modkit: Boolean(row.requires_modkit),
    modkit_game_version: row.game_version, difficulties: parse(row.difficulties, []),
    workout: parse(row.workout, null), source_url: row.source_url, audio_included: Boolean(row.audio_included),
    added: row.added, level_bytes: Number(row.level_bytes), level_sha256: row.level_sha256,
    has_cover: Boolean(row.has_cover), previews: parse(row.previews, []), files_origin: row.files_origin,
    status: row.status, publish_ref: row.publish_ref, downloads: Number(row.downloads),
    rating_sum: Number(row.rating_sum), rating_count: Number(row.rating_count),
    created_at: Number(row.created_at), updated_at: Number(row.updated_at),
  };
}

function submissionFromRow(row) {
  return {
    id: row.id, token_hash: row.token_hash, install_hash: row.install_hash, slug: row.slug, title: row.title,
    summary: parse(row.summary, {}), status: row.status, reason: row.reason, publish_ref: row.publish_ref,
    files: parse(row.files, []), bundle_sha256: row.bundle_sha256, bundle_bytes: Number(row.bundle_bytes),
    audio_state: row.audio_state, audio_name: row.audio_name, created_at: Number(row.created_at),
    decided_at: row.decided_at == null ? null : Number(row.decided_at),
  };
}

export class SqlStore {
  /** @param {{execute: Function, batch: Function, executeMultiple: Function}} db */
  constructor(db) {
    this.db = db;
  }

  async #all(sql, args = []) {
    return (await this.db.execute({ sql, args })).rows;
  }

  async #one(sql, args = []) {
    return (await this.#all(sql, args))[0] ?? null;
  }

  async #run(sql, args = []) {
    return (await this.db.execute({ sql, args })).rowsAffected;
  }

  /** Apply every migration that has not run yet. Safe to call at each start. */
  async migrate() {
    await this.db.executeMultiple(
      'CREATE TABLE IF NOT EXISTS schema_migrations (name TEXT PRIMARY KEY, applied_at INTEGER NOT NULL);');
    const done = new Set((await this.#all('SELECT name FROM schema_migrations')).map((row) => row.name));
    const applied = [];
    for (const { name, sql } of MIGRATIONS) {
      if (done.has(name)) continue;
      await this.db.executeMultiple(sql);
      await this.#run('INSERT INTO schema_migrations (name, applied_at) VALUES (?, ?)',
        [name, Math.floor(Date.now() / 1000)]);
      applied.push(name);
    }
    return applied;
  }

  // ---------------------------------------------------------------- settings

  async getMeta(key) {
    const row = await this.#one('SELECT value FROM meta WHERE key = ?', [key]);
    return row ? row.value : null;
  }

  async setMeta(key, value) {
    await this.#run('INSERT INTO meta (key, value) VALUES (?, ?) ON CONFLICT (key) DO UPDATE SET value = excluded.value',
      [key, String(value)]);
  }

  async allMeta() {
    return Object.fromEntries((await this.#all('SELECT key, value FROM meta')).map((row) => [row.key, row.value]));
  }

  /** The index version: a counter that goes up whenever the list of levels changes. */
  async bumpIndexVersion() {
    await this.#run(`INSERT INTO meta (key, value) VALUES ('index_version', '1')
      ON CONFLICT (key) DO UPDATE SET value = CAST(CAST(value AS INTEGER) + 1 AS TEXT)`);
  }

  // ---------------------------------------------------------------- levels

  /** Insert a level or replace its description. Counters and ratings are kept. */
  async upsertLevel(level, now) {
    const search = [level.title, level.song.title, level.song.artist, level.mapper, ...level.tags].join(' ').toLowerCase();
    await this.#run(`INSERT INTO levels (slug, title, description, song_title, song_artist, mapper, duration_seconds,
        tempo_bpm, tags, requires, requires_modkit, game_version, difficulties, workout, intensity, source_url,
        audio_included, added, level_bytes, level_sha256, has_cover, previews, files_origin, status, publish_ref,
        search, created_at, updated_at)
      VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
      ON CONFLICT (slug) DO UPDATE SET title = excluded.title, description = excluded.description,
        song_title = excluded.song_title, song_artist = excluded.song_artist, mapper = excluded.mapper,
        duration_seconds = excluded.duration_seconds, tempo_bpm = excluded.tempo_bpm, tags = excluded.tags,
        requires = excluded.requires, requires_modkit = excluded.requires_modkit, game_version = excluded.game_version,
        difficulties = excluded.difficulties, workout = excluded.workout, intensity = excluded.intensity,
        source_url = excluded.source_url, audio_included = excluded.audio_included,
        added = COALESCE(excluded.added, levels.added), level_bytes = excluded.level_bytes,
        level_sha256 = excluded.level_sha256, has_cover = excluded.has_cover, previews = excluded.previews,
        files_origin = excluded.files_origin, status = excluded.status,
        publish_ref = COALESCE(excluded.publish_ref, levels.publish_ref), search = excluded.search,
        updated_at = excluded.updated_at`,
    [level.slug, level.title, level.description, level.song.title, level.song.artist, level.mapper,
      level.duration_seconds, level.tempo_bpm ?? null, json(level.tags), json(level.requires),
      level.requires.length ? 1 : 0, level.modkit_game_version ?? null, json(level.difficulties),
      level.workout ? json(level.workout) : null, level.workout ? level.workout.intensity : null,
      level.source_url ?? null, level.audio_included ? 1 : 0, level.added ?? null, level.level_bytes,
      level.level_sha256, level.has_cover ? 1 : 0, json(level.previews), level.files_origin,
      level.status ?? 'listed', level.publish_ref ?? null, search, now, now]);
  }

  async getLevel(slug) {
    const row = await this.#one('SELECT * FROM levels WHERE slug = ?', [slug]);
    return row ? levelFromRow(row) : null;
  }

  /**
   * @param {{q?: string, tag?: string, modkit?: boolean, sort?: string, order?: string, limit?: number,
   *          offset?: number, status?: string}} query
   */
  async listLevels(query = {}) {
    const where = ['status = ?'];
    const args = [query.status ?? 'listed'];
    if (query.q) {
      for (const word of query.q.toLowerCase().split(/\s+/).filter(Boolean).slice(0, 6)) {
        where.push("search LIKE ? ESCAPE '\\'");
        args.push(`%${word.replace(/[\\%_]/g, (found) => `\\${found}`)}%`);
      }
    }
    if (query.tag) {
      where.push('EXISTS (SELECT 1 FROM json_each(levels.tags) WHERE json_each.value = ?)');
      args.push(query.tag);
    }
    if (query.modkit !== undefined) {
      where.push('requires_modkit = ?');
      args.push(query.modkit ? 1 : 0);
    }
    const sort = SORTS[query.sort] ? query.sort : 'added';
    const order = (query.order ?? DEFAULT_ORDER[sort]) === 'asc' ? 'ASC' : 'DESC';
    const limit = Math.min(Math.max(Math.trunc(query.limit ?? 50), 1), 100);
    const offset = Math.max(Math.trunc(query.offset ?? 0), 0);
    const filter = where.join(' AND ');
    const total = await this.#one(`SELECT COUNT(*) AS total FROM levels WHERE ${filter}`, args);
    const rows = await this.#all(
      `SELECT * FROM levels WHERE ${filter} ORDER BY ${SORTS[sort]} ${order}, slug ASC LIMIT ? OFFSET ?`,
      [...args, limit, offset]);
    return { total: Number(total.total), limit, offset, sort, order: order.toLowerCase(), levels: rows.map(levelFromRow) };
  }

  /** The counters of every listed level: what the app lays over the static index. */
  async stats() {
    const rows = await this.#all(
      "SELECT slug, downloads, rating_sum, rating_count FROM levels WHERE status = 'listed' ORDER BY slug");
    return rows.map((row) => ({ slug: row.slug, downloads: Number(row.downloads), rating_sum: Number(row.rating_sum),
      rating_count: Number(row.rating_count) }));
  }

  async setLevelStatus(slug, status, now) {
    return (await this.#run('UPDATE levels SET status = ?, updated_at = ? WHERE slug = ?', [status, now, slug])) > 0;
  }

  /** Unlist levels that came from the static index and are no longer in it. */
  async unlistStaticExcept(slugs, now) {
    const marks = slugs.map(() => '?').join(', ') || "''";
    return this.#run(`UPDATE levels SET status = 'unlisted', updated_at = ?
      WHERE files_origin = 'static' AND status = 'listed' AND slug NOT IN (${marks})`, [now, ...slugs]);
  }

  // ---------------------------------------------------------------- ratings and reviews

  async getRating(slug, installHash) {
    const row = await this.#one('SELECT stars, updated_at FROM ratings WHERE level_slug = ? AND install_hash = ?',
      [slug, installHash]);
    return row ? { stars: Number(row.stars), updated_at: Number(row.updated_at) } : null;
  }

  #recount(slug) {
    return { sql: `UPDATE levels SET
        rating_sum = (SELECT COALESCE(SUM(stars), 0) FROM ratings WHERE level_slug = ?1),
        rating_count = (SELECT COUNT(*) FROM ratings WHERE level_slug = ?1) WHERE slug = ?1`, args: [slug] };
  }

  /** One rating per installation and level; a second one replaces the first. */
  async putRating(slug, installHash, stars, now) {
    await this.db.batch([
      { sql: `INSERT INTO ratings (level_slug, install_hash, stars, created_at, updated_at) VALUES (?, ?, ?, ?, ?)
          ON CONFLICT (level_slug, install_hash) DO UPDATE SET stars = excluded.stars, updated_at = excluded.updated_at`,
      args: [slug, installHash, stars, now, now] },
      this.#recount(slug),
    ], 'write');
  }

  async deleteRating(slug, installHash) {
    const results = await this.db.batch([
      { sql: 'DELETE FROM ratings WHERE level_slug = ? AND install_hash = ?', args: [slug, installHash] },
      { sql: 'DELETE FROM reviews WHERE level_slug = ? AND install_hash = ?', args: [slug, installHash] },
      this.#recount(slug),
    ], 'write');
    return results[0].rowsAffected > 0;
  }

  /** A new or changed review goes back to "pending": nothing a reader sees is unmoderated. */
  async putReview(id, slug, installHash, body, now) {
    await this.#run(`INSERT INTO reviews (id, level_slug, install_hash, body, status, created_at) VALUES (?, ?, ?, ?, 'pending', ?)
      ON CONFLICT (level_slug, install_hash) DO UPDATE SET body = excluded.body, status = 'pending',
        created_at = excluded.created_at, moderated_at = NULL`, [id, slug, installHash, body, now]);
  }

  async getOwnReview(slug, installHash) {
    const row = await this.#one('SELECT body, status FROM reviews WHERE level_slug = ? AND install_hash = ?',
      [slug, installHash]);
    return row ? { body: row.body, status: row.status } : null;
  }

  async listReviews({ slug, status = 'approved', limit = 50 }) {
    const rows = await this.#all(`SELECT reviews.id, reviews.level_slug, reviews.body, reviews.status, reviews.created_at,
        ratings.stars FROM reviews LEFT JOIN ratings ON ratings.level_slug = reviews.level_slug
          AND ratings.install_hash = reviews.install_hash
      WHERE reviews.status = ? ${slug ? 'AND reviews.level_slug = ?' : ''} ORDER BY reviews.created_at DESC LIMIT ?`,
    slug ? [status, slug, limit] : [status, limit]);
    return rows.map((row) => ({ id: row.id, level: row.level_slug, body: row.body, status: row.status,
      stars: row.stars == null ? null : Number(row.stars), created_at: Number(row.created_at) }));
  }

  async moderateReview(id, status, now) {
    return (await this.#run('UPDATE reviews SET status = ?, moderated_at = ? WHERE id = ?', [status, now, id])) > 0;
  }

  // ---------------------------------------------------------------- downloads

  /** Count a download unless this installation already fetched this level today. */
  async countDownload(slug, installHash, now) {
    const marked = await this.#run(
      'INSERT INTO download_marks (level_slug, install_hash, day) VALUES (?, ?, ?) ON CONFLICT DO NOTHING',
      [slug, installHash, day(now)]);
    if (!marked) return false;
    await this.#run('UPDATE levels SET downloads = downloads + 1 WHERE slug = ?', [slug]);
    return true;
  }

  // ---------------------------------------------------------------- rate limits

  /**
   * Count one event against a fixed window. Returns whether it is within the limit.
   * @returns {Promise<{allowed: boolean, count: number, limit: number, retryAfter: number}>}
   */
  async hit(key, limit, windowSeconds, now) {
    const start = Math.floor(now / windowSeconds) * windowSeconds;
    const row = await this.#one(`INSERT INTO rate_limits (key, window_start, count, expires_at) VALUES (?, ?, 1, ?)
      ON CONFLICT (key, window_start) DO UPDATE SET count = count + 1 RETURNING count`,
    [key, start, start + windowSeconds]);
    const count = Number(row.count);
    return { allowed: count <= limit, count, limit, retryAfter: start + windowSeconds - now };
  }

  /** The count so far in the current window, without adding to it. */
  async peek(key, windowSeconds, now) {
    const start = Math.floor(now / windowSeconds) * windowSeconds;
    const row = await this.#one('SELECT count FROM rate_limits WHERE key = ? AND window_start = ?', [key, start]);
    return row ? Number(row.count) : 0;
  }

  /** Delete what has expired: rate-limit windows that have passed and download marks older than two days. */
  async purge(now) {
    const limits = await this.#run('DELETE FROM rate_limits WHERE expires_at <= ?', [now]);
    const marks = await this.#run('DELETE FROM download_marks WHERE day < ?', [day(now - 2 * 86400)]);
    return { rate_limits: limits, download_marks: marks };
  }

  // ---------------------------------------------------------------- submissions

  async createSubmission(submission) {
    await this.#run(`INSERT INTO submissions (id, token_hash, install_hash, slug, title, summary, status, files,
        bundle_sha256, bundle_bytes, audio_state, created_at) VALUES (?, ?, ?, ?, ?, ?, 'pending', ?, ?, ?, ?, ?)`,
    [submission.id, submission.token_hash, submission.install_hash, submission.slug, submission.title,
      json(submission.summary), json(submission.files), submission.bundle_sha256, submission.bundle_bytes,
      submission.audio_state ?? 'none', submission.created_at]);
  }

  async getSubmission(id) {
    const row = await this.#one('SELECT * FROM submissions WHERE id = ?', [id]);
    return row ? submissionFromRow(row) : null;
  }

  async listSubmissions({ status = 'pending', limit = 100 } = {}) {
    const rows = await this.#all('SELECT * FROM submissions WHERE status = ? ORDER BY created_at ASC LIMIT ?',
      [status, limit]);
    return rows.map(submissionFromRow);
  }

  async countPendingSubmissions() {
    return Number((await this.#one("SELECT COUNT(*) AS total FROM submissions WHERE status = 'pending'")).total);
  }

  async findPendingByBundle(bundleSha256) {
    const row = await this.#one("SELECT id FROM submissions WHERE bundle_sha256 = ? AND status = 'pending'",
      [bundleSha256]);
    return row ? row.id : null;
  }

  /** Move a pending submission to its final state. False when it was not pending any more. */
  async decideSubmission(id, status, { reason = null, publishRef = null } = {}, now) {
    return (await this.#run(`UPDATE submissions SET status = ?, reason = ?, publish_ref = ?, decided_at = ?
      WHERE id = ? AND status = 'pending'`, [status, reason, publishRef, now, id])) > 0;
  }

  async setSubmissionAudio(id, state, name) {
    await this.#run('UPDATE submissions SET audio_state = ?, audio_name = ? WHERE id = ?', [state, name, id]);
  }

  // ---------------------------------------------------------------- backup

  /** Everything worth keeping, as plain rows. Rate-limit counters and download marks are left out. */
  async exportAll() {
    const tables = {};
    for (const table of ['meta', 'levels', 'ratings', 'reviews', 'submissions']) {
      tables[table] = (await this.#all(`SELECT * FROM ${table}`)).map((row) => ({ ...row }));
    }
    return tables;
  }

  /**
   * Load a document written by exportAll into this database, replacing rows with the same key.
   * For restoring a backup or moving to another host. All or nothing.
   */
  async importAll(tables) {
    const statements = [];
    for (const table of ['meta', 'levels', 'ratings', 'reviews', 'submissions']) {
      for (const row of tables[table] ?? []) {
        const columns = Object.keys(row);
        if (!columns.length || !columns.every((column) => /^[a-z_][a-z0-9_]*$/.test(column))) {
          throw new Error(`a row of ${table} has unusable column names`);
        }
        statements.push({ sql: `INSERT OR REPLACE INTO ${table} (${columns.join(', ')}) VALUES (${columns.map(() => '?').join(', ')})`,
          args: columns.map((column) => row[column]) });
      }
    }
    if (statements.length) await this.db.batch(statements, 'write');
    return statements.length;
  }
}
