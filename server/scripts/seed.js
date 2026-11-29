// Import packed level folders into the LOCAL development store: files into ./.data/files, rows
// into ./.data/gunkata.db. The source folder is only read.
//   npm run seed                      the example levels of the local index clone
//   npm run seed -- /path/to/levels   another folder of packed levels
// It refuses to run against a remote database.
import { readFile, readdir, stat } from 'node:fs/promises';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { wire } from '../src/wire.js';
import { levelFromManifest } from '../src/levels.js';
import { contentType } from '../src/publish/store.js';
import { validateBundle, writeZip } from '../src/validate/bundle.js';
import { PREVIEW_NAME } from '../src/validate/manifest.js';
import { inspectLevel, workoutSummary } from '../src/validate/level.js';
import { readDirectory, readEntry } from '../src/validate/zip.js';

const DEFAULT_SOURCE = fileURLToPath(new URL('../../../gunkata-levels/levels/', import.meta.url));

if (process.env.TURSO_DATABASE_URL || process.env.VERCEL) {
  console.error('The seed script writes to the local development store only. Unset TURSO_DATABASE_URL.');
  process.exit(2);
}
const source = path.resolve(process.argv[2] || DEFAULT_SOURCE);
const { store, files, describe } = await wire({ ...process.env, FILES_MODE: 'store' });
await store.migrate();
console.log(`Seeding from ${source}\n${describe}`);

const now = Math.floor(Date.now() / 1000);
let imported = 0;
for (const name of (await readdir(source)).sort()) {
  const folder = path.join(source, name);
  if (name.startsWith('.') || !(await stat(folder)).isDirectory()) continue;
  let manifest;
  try {
    manifest = JSON.parse(await readFile(path.join(folder, 'manifest.json'), 'utf8'));
  } catch {
    console.log(`  skipped ${name}: no readable manifest.json`);
    continue;
  }
  const wanted = (await readdir(folder)).filter((file) => ['manifest.json', 'cover.png', manifest.files.level].includes(file)
    || PREVIEW_NAME.test(file)).sort();
  const loaded = new Map();
  for (const file of wanted) loaded.set(file, await readFile(path.join(folder, file)));
  // The same checks a submission gets, as a report: a trusted local folder is imported either way.
  const report = validateBundle(writeZip(loaded, { compress: false }), { requireSource: false });
  const codes = [...new Set(report.problems.map((problem) => problem.code))];
  // Folders packed before sharing format 3 lack its newer keys; they are filled with empty values.
  let workout = manifest.workout;
  if (!workout) {
    const archive = loaded.get(manifest.files.level);
    const inside = new Map(readDirectory(archive).entries.map((entry) => [entry.name, readEntry(archive, entry)]));
    workout = workoutSummary(inspectLevel(inside).beats, manifest.duration_seconds);
  }
  const level = levelFromManifest({ ...manifest, workout, slug: name, files: { previews: [], ...manifest.files } }, 'store');
  await files.deletePrefix(`levels/${name}/`);
  for (const [file, data] of loaded) await files.put(`levels/${name}/${file}`, data, contentType(file));
  await store.upsertLevel({ ...level, added: level.added ?? new Date(now * 1000).toISOString().slice(0, 10) }, now);
  imported += 1;
  console.log(`  ${name}: ${loaded.size} files, sharing format ${manifest.format}`
    + (codes.length ? `; validation notes: ${codes.join(', ')}` : '; passes validation'));
}
await store.bumpIndexVersion();
console.log(`Imported ${imported} levels.`);
