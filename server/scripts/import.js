// Load a backup written by "npm run export" (or GET /v1/maintainer/export) into the configured
// database, replacing rows with the same key. Level files are not part of a backup: in the hybrid
// layout they live in the index repository.
//   npm run import -- backup.json
import { readFileSync } from 'node:fs';
import { wire } from '../src/wire.js';

const file = process.argv[2];
if (!file) {
  console.error('Usage: npm run import -- backup.json');
  process.exit(2);
}
const { store, describe } = await wire(process.env);
await store.migrate();
console.log(describe);
console.log(`Imported ${await store.importAll(JSON.parse(readFileSync(file, 'utf8')))} rows.`);
