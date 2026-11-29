// Write every table worth keeping as one JSON document on standard output.
//   npm run export > backup-2026-01-31.json
// Reads the configured database directly; over HTTP, GET /v1/maintainer/export gives the same document.
import { wire } from '../src/wire.js';

const { store } = await wire(process.env);
await store.migrate();
process.stdout.write(`${JSON.stringify({ exported_at: Math.floor(Date.now() / 1000), ...(await store.exportAll()) }, null, 1)}\n`);
