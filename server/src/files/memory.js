// File store kept in memory. For tests.
/**
 * Every file store has these methods. Keys are paths like "submissions/<id>/cover.png".
 * @typedef {object} FileStore
 * @property {(key: string, data: Buffer, contentType: string) => Promise<void>} put
 * @property {(key: string) => Promise<Buffer|null>} get
 * @property {(key: string) => Promise<void>} delete
 * @property {(prefix: string) => Promise<string[]>} list
 * @property {(prefix: string) => Promise<number>} deletePrefix
 * @property {(key: string, constraints: {maxBytes: number, contentTypes: string[], validForSeconds: number})
 *            => Promise<object|null>} [directUpload] a way for a client to send a large file straight to the
 *            store, or null when uploads go through this server
 */
export class MemoryFiles {
  constructor() {
    /** @type {Map<string, {data: Buffer, contentType: string}>} */
    this.items = new Map();
  }

  async put(key, data, contentType) {
    this.items.set(key, { data: Buffer.from(data), contentType });
  }

  async get(key) {
    return this.items.get(key)?.data ?? null;
  }

  async delete(key) {
    this.items.delete(key);
  }

  async list(prefix) {
    return [...this.items.keys()].filter((key) => key.startsWith(prefix)).sort();
  }

  async deletePrefix(prefix) {
    const keys = await this.list(prefix);
    for (const key of keys) this.items.delete(key);
    return keys.length;
  }

  async directUpload() {
    return null;
  }
}
