// Choose the database, the file store and the publisher from the environment, and build the app.
import path from 'node:path';
import { loadConfig } from './config.js';
import { createApp } from './app.js';
import { openLocal, openRemote } from './store/libsql.js';
import { LocalFiles } from './files/local.js';
import { StorePublisher } from './publish/store.js';
import { GitHubPublisher } from './publish/github.js';
import { ManualPublisher } from './publish/manual.js';

/**
 * @param {Record<string, string|undefined>} env
 * @returns {Promise<{app: import('hono').Hono, store: object, files: object, config: object, describe: string}>}
 */
export async function wire(env = process.env) {
  const config = loadConfig(env);
  const dataDir = path.resolve(env.DATA_DIR || '.data');
  const onVercel = Boolean(env.VERCEL);

  let store;
  let database;
  if (env.TURSO_DATABASE_URL) {
    store = openRemote({ url: env.TURSO_DATABASE_URL, authToken: env.TURSO_AUTH_TOKEN });
    database = 'Turso';
  } else if (onVercel) {
    throw new Error('TURSO_DATABASE_URL is not set: connect the database to the project (docs/server.md).');
  } else {
    store = openLocal(path.join(dataDir, 'gunkata.db'));
    database = `SQLite file in ${dataDir}`;
  }

  let files;
  let storage;
  if (env.BLOB_READ_WRITE_TOKEN || env.BLOB_STORE_ID) {
    // Loaded only when it is used, so local development needs neither the package's network code nor a token.
    const { VercelBlobFiles } = await import('./files/vercel-blob.js');
    files = new VercelBlobFiles();
    storage = 'Vercel Blob (private)';
  } else if (onVercel) {
    throw new Error('No Blob store is connected to the project (docs/server.md).');
  } else {
    files = new LocalFiles(path.join(dataDir, 'files'));
    storage = `folder ${path.join(dataDir, 'files')}`;
  }

  const publisher = config.filesMode === 'store' ? new StorePublisher({ store, files })
    : config.github ? new GitHubPublisher({ store, github: config.github }) : new ManualPublisher({ store });
  const app = createApp({ store, files, config, publisher, ready: () => store.migrate() });
  return { app, store, files, config,
    describe: `database: ${database}; files: ${storage}; level files: ${config.filesMode}; publisher: ${publisher.constructor.name}` };
}
