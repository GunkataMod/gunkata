// The two ways to open the database behind SqlStore.
import { mkdirSync } from 'node:fs';
import path from 'node:path';
import { createClient } from '@libsql/client';
import { SqlStore } from './sql.js';

/** A SQLite file on this machine, or ":memory:". For tests and local development. */
export function openLocal(file = ':memory:') {
  if (file !== ':memory:') mkdirSync(path.dirname(path.resolve(file)), { recursive: true });
  return new SqlStore(createClient({ url: file === ':memory:' ? ':memory:' : `file:${path.resolve(file)}` }));
}

/**
 * A Turso (libSQL) database over HTTPS. For production.
 * The Marketplace integration sets TURSO_DATABASE_URL and TURSO_AUTH_TOKEN.
 * `create` is the client factory; tests pass a stand-in so that nothing is sent anywhere.
 */
export function openRemote({ url, authToken }, create = createClient) {
  if (!/^(libsql|https):\/\//.test(url || '')) throw new Error('TURSO_DATABASE_URL must be a libsql:// or https:// address');
  if (!authToken) throw new Error('TURSO_AUTH_TOKEN is not set');
  return new SqlStore(create({ url, authToken }));
}
