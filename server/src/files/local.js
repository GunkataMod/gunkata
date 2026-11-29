// File store in a folder on this machine. For local development.
import { mkdir, readFile, readdir, rm, writeFile } from 'node:fs/promises';
import path from 'node:path';

const SAFE_KEY = /^[a-z0-9][a-z0-9._-]*(\/[a-z0-9][a-z0-9._-]*)*$/i;

/** @implements {import('./memory.js').FileStore} */
export class LocalFiles {
  constructor(root) {
    this.root = path.resolve(root);
  }

  #path(key) {
    if (!SAFE_KEY.test(key) || key.includes('..')) throw new Error(`unsafe file key ${JSON.stringify(key)}`);
    return path.join(this.root, key);
  }

  async put(key, data) {
    const target = this.#path(key);
    await mkdir(path.dirname(target), { recursive: true });
    await writeFile(target, data);
  }

  async get(key) {
    try {
      return await readFile(this.#path(key));
    } catch (error) {
      if (error.code === 'ENOENT' || error.code === 'EISDIR') return null;
      throw error;
    }
  }

  async delete(key) {
    await rm(this.#path(key), { force: true });
  }

  async list(prefix) {
    const folder = this.#path(prefix.replace(/\/+$/, ''));
    try {
      const entries = await readdir(folder, { recursive: true, withFileTypes: true });
      return entries.filter((entry) => entry.isFile())
        .map((entry) => path.relative(this.root, path.join(entry.parentPath ?? entry.path, entry.name)).split(path.sep).join('/'))
        .sort();
    } catch (error) {
      if (error.code === 'ENOENT') return [];
      throw error;
    }
  }

  async deletePrefix(prefix) {
    const keys = await this.list(prefix);
    await rm(this.#path(prefix.replace(/\/+$/, '')), { recursive: true, force: true });
    return keys.length;
  }

  async directUpload() {
    return null;
  }
}
