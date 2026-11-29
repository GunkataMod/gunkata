// Local development server. Data goes to ./.data (a SQLite file and a folder); nothing leaves this machine.
//   npm run seed      import the example levels from the local index clone
//   npm run dev       serve http://localhost:8787
import { serve } from '@hono/node-server';
import { createHash } from 'node:crypto';
import { wire } from '../src/wire.js';

const env = { ...process.env };
if (!env.MAINTAINER_TOKEN_SHA256) {
  // A fixed token for the local machine only. Production reads the digest of a random one.
  env.MAINTAINER_TOKEN_SHA256 = createHash('sha256').update('local-maintainer-token').digest('hex');
  console.log('Maintainer token for this local server: local-maintainer-token');
}
const { app, describe } = await wire(env);
const port = Number(env.PORT || 8787);
serve({ fetch: app.fetch, port, hostname: '127.0.0.1' }, () => {
  console.log(`Gunkata server on http://localhost:${port}  (${describe})`);
});
