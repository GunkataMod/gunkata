// The six example levels of the local index clone, when it is there: the files must pass every
// check that does not depend on the sharing format's newer manifest keys. Skipped elsewhere.
import test from 'node:test';
import assert from 'node:assert/strict';
import { existsSync, readFileSync, readdirSync, statSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import path from 'node:path';
import { validateBundle, writeZip } from '../src/validate/bundle.js';
import { inspectLevel, workoutSummary } from '../src/validate/level.js';
import { readDirectory, readEntry } from '../src/validate/zip.js';
import { codes } from './helpers.js';

const CLONE = fileURLToPath(new URL('../../../gunkata-levels/levels/', import.meta.url));
const folders = existsSync(CLONE) ? readdirSync(CLONE).filter((name) => existsSync(path.join(CLONE, name, 'manifest.json'))
  && statSync(path.join(CLONE, name)).isDirectory()) : [];

test('the example levels pass the ported checks', { skip: folders.length ? false : 'no local index clone' }, () => {
  for (const name of folders) {
    const read = (file) => readFileSync(path.join(CLONE, name, file));
    const manifest = JSON.parse(read('manifest.json'));
    const files = new Map(readdirSync(path.join(CLONE, name)).sort().map((file) => [file, read(file)]));
    if (manifest.format === 2) {
      // Bring a format 2 manifest up to format 3 the way "pack" would, then expect a clean pass:
      // counts, requires and sequences in it were written by the Python tool, so this compares the two.
      const archive = files.get(manifest.files.level);
      const inside = new Map(readDirectory(archive).entries.map((entry) => [entry.name, readEntry(archive, entry)]));
      Object.assign(manifest, { format: 3, source: { kind: 'link', url: 'https://example.com/recording' }, tags: [], added: null,
        workout: workoutSummary(inspectLevel(inside).beats, manifest.duration_seconds) });
      manifest.audio.included = false;
      Object.assign(manifest.files, { audio: null, audio_sha256: null, audio_bytes: null });
      files.set('manifest.json', Buffer.from(JSON.stringify(manifest)));
    }
    // The examples may not name a source recording yet; that one rule is left to the submission tests.
    const result = validateBundle(writeZip(files, { compress: false }), { requireSource: false });
    assert.deepEqual(codes(result), [], `${name}: ${JSON.stringify(result.problems.slice(0, 3))}`);
  }
});
