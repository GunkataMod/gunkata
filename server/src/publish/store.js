// Publishing an accepted submission when this server holds the level files itself
// (FILES_MODE=store: local development, or a deployment that does not use the index repository).
import { levelFromManifest } from '../levels.js';

export const CONTENT_TYPES = { '.json': 'application/json', '.png': 'image/png', '.zip': 'application/zip',
  '.ogg': 'audio/ogg', '.opus': 'audio/ogg', '.mp3': 'audio/mpeg' };
export const contentType = (name) => CONTENT_TYPES[name.slice(name.lastIndexOf('.'))] ?? 'application/octet-stream';

export class StorePublisher {
  constructor({ store, files }) {
    this.store = store;
    this.files = files;
  }

  /**
   * @param {{manifest: object, files: Map<string, Buffer>, now: number, today: string}} accepted
   * @returns {Promise<{listed: boolean, ref: string|null}>}
   */
  async publish({ manifest, files, now, today }) {
    const slug = manifest.slug;
    await this.files.deletePrefix(`levels/${slug}/`);
    for (const [name, data] of files) await this.files.put(`levels/${slug}/${name}`, data, contentType(name));
    const level = levelFromManifest(manifest, 'store');
    await this.store.upsertLevel({ ...level, added: level.added ?? today, status: 'listed' }, now);
    await this.store.bumpIndexVersion();
    return { listed: true, ref: null };
  }
}
