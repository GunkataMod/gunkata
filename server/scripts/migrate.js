// Apply the migrations in ./migrations to the configured database (the local file unless
// TURSO_DATABASE_URL is set). The server also does this when it starts.
import { wire } from '../src/wire.js';

const { store, describe } = await wire(process.env);
const applied = await store.migrate();
console.log(describe);
console.log(applied.length ? `Applied: ${applied.join(', ')}` : 'Nothing to apply.');
