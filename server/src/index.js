// Entry point on Vercel: the default export is the Hono app, which the platform runs as one
// function on the Node.js runtime. Local development uses scripts/dev.js instead.
import { wire } from './wire.js';

const { app } = await wire(process.env);

export default app;
