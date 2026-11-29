// The level archive (level.gunkata.zip): entry allow-list, no audio, no programs, no game data,
// and the figures the manifest repeats. Ported from tools/share_level.py (_check_entry,
// _check_level_zip, inspect_level, workout_summary, sequence_bodies, stub_names) and from
// gunkata/scene.py (inspect_scene), which "validate" runs as "gunkata inspect".
import { ZipError, layoutProblems, readDirectory, readEntry, unsafeName } from './zip.js';
import { AUDIO_EXTENSIONS, EXECUTABLE_EXTENSIONS, pngSize, sniffAudio, sniffExecutable, suffix } from './sniff.js';

const MODKIT_OBSTACLE_SETS = ['Hidden'];
const MODKIT_ENEMY_SETS = ['Marines', 'Programs'];
const MODKIT_MATERIAL = /\(DoNotEdit\)LiveMat_(Paint|Flat)_[A-Za-z0-9]+/g;
const TRAILING_COMMA = /"(?:[^"\\]|\\.)*"|,(?=\s*[}\]])/gs;
const MAX_INSPECT_JSON_BYTES = 32 * 1024 * 1024;

const isObject = (value) => value !== null && typeof value === 'object' && !Array.isArray(value);
const has = (object, key) => Object.prototype.hasOwnProperty.call(object, key);
const list = (value) => (Array.isArray(value) ? value : []);
const quote = (text) => JSON.stringify(text);
const decoder = new TextDecoder('utf-8', { fatal: true });

function parseStrict(data) {
  return JSON.parse(decoder.decode(data));
}

function parseLenient(data) {
  const text = decoder.decode(data);
  try {
    return JSON.parse(text);
  } catch {
    // Pistol Mix exports can leave trailing commas; "gunkata inspect" accepts them the same way.
    return JSON.parse(text.replace(TRAILING_COMMA, (found) => (found === ',' ? '' : found)));
  }
}

/** Every object nested anywhere in a parsed JSON value, without recursion. */
function* walk(value) {
  const pending = [value];
  while (pending.length) {
    const item = pending.pop();
    if (Array.isArray(item)) for (const inner of item) pending.push(inner);
    else if (isObject(item)) {
      yield item;
      for (const inner of Object.values(item)) pending.push(inner);
    }
  }
}

/**
 * How many objects in a parsed level file carry part of an enemy sequence definition: any object
 * with an `enemyAction` key, a `playerActionLerp` key, or an `enemySequence` that is not text.
 */
export function sequenceBodies(parsed) {
  let found = 0;
  for (const item of walk(parsed)) {
    if (has(item, 'enemyAction') || has(item, 'playerActionLerp')
        || (has(item, 'enemySequence') && typeof item.enemySequence !== 'string')) found += 1;
  }
  return found;
}

/** The names in a sequence stub, or null when `parsed` is anything but a stub. */
export function stubNames(parsed) {
  if (!isObject(parsed) || Object.keys(parsed).some((key) => key !== 'version' && key !== 'sequences')
      || !Array.isArray(parsed.sequences)) return null;
  const names = [];
  for (const entry of parsed.sequences) {
    const keys = isObject(entry) ? Object.keys(entry) : [];
    if (keys.length !== 1 || keys[0] !== 'name' || typeof entry.name !== 'string' || !entry.name) return null;
    names.push(entry.name);
  }
  return new Set(names).size === names.length ? names : null;
}

/** What a chart asks of the body, per minute, from a level's beat data. */
export function workoutSummary(beats, seconds) {
  let squats = 0;
  let leans = 0;
  let strikes = 0;
  for (const beat of beats) {
    if (!isObject(beat)) continue;
    const things = [...list(beat.obstacles), ...list(beat.dynamicObstacles)].filter(isObject);
    if (things.some((item) => item.type && item.type !== 'Sidestep')) squats += 1;
    const sides = new Set();
    for (const item of things) {
      if (item.type !== 'Sidestep') continue;
      const placement = String(item.placement ?? '');
      let x;
      if (has(item, 'localOffset')) {
        const first = typeof item.localOffset === 'string' ? item.localOffset.split(',')[0].trim()
          : typeof item.localOffset === 'number' ? String(item.localOffset) : 'x';
        x = first === '' ? Number.NaN : Number(first);
        if (Number.isNaN(x)) x = 0;
      } else {
        x = placement.includes('Left') ? -1 : placement.includes('Right') ? 1 : 0;
      }
      sides.add(x < 0 ? 'right' : x > 0 ? 'left' : 'either');
    }
    if (sides.size === 1) leans += 1;
    strikes += list(beat.targets).filter((target) => isObject(target) && target.enemyType === 'Shield').length;
  }
  const minutes = Math.max(seconds, 1) / 60;
  const per = [squats, leans, strikes].map((count) => Math.round((count / minutes) * 10) / 10);
  return { squats_per_minute: per[0], leans_per_minute: per[1], strikes_per_minute: per[2],
    intensity: Math.round((2 * per[0] + per[1] + per[2]) * 10) / 10 };
}

function meshTriangles(node) {
  let triangles = 0;
  const pending = [node];
  while (pending.length) {
    const item = pending.pop();
    for (const component of list(item.components)) {
      if (component.type === 'MeshFilter') triangles += Math.floor(list(component.tris).length / 3);
    }
    for (const child of list(item.children)) pending.push(child);
  }
  return triangles;
}

/** Read what the manifest reports from the unpacked files of a level. Throws on a malformed level. */
export function inspectLevel(files) {
  const names = [...files.keys()];
  const level = parseStrict(files.get('level.pw'));
  if (!isObject(level)) throw new Error('level.pw is not an object');
  const requires = [];
  if (MODKIT_OBSTACLE_SETS.includes(level.obstacleSet)) requires.push(`obstacleSet:${level.obstacleSet}`);
  if (MODKIT_ENEMY_SETS.includes(level.enemySet)) requires.push(`enemySet:${level.enemySet}`);
  const families = new Set();
  const propTriangles = new Map();
  let placed = 0;
  for (const name of names.filter((item) => item.endsWith('.pw_art'))) {
    const text = decoder.decode(files.get(name));
    for (const match of text.matchAll(MODKIT_MATERIAL)) families.add(match[1]);
    const art = JSON.parse(text);
    for (const entry of list(art.propsDictionary)) propTriangles.set(entry.key, meshTriangles(entry.object ?? {}));
    for (const prop of [...list(art.staticProps), ...list(art.dynamicProps)]) {
      if (isObject(prop)) placed += meshTriangles(prop);
    }
    for (const kind of ['staticCullingRanges', 'dynamicCullingRanges']) {
      for (const window of list(art[kind])) {
        for (const member of list(window.members)) placed += propTriangles.get(member.name) ?? 0;
      }
    }
  }
  for (const family of [...families].sort()) requires.push(`materials:${family}`);
  let ground = 0;
  const enemies = {};
  const obstacles = {};
  const sequences = [];
  let firstBeats = null;
  for (const name of [...names].sort()) {
    if (name.endsWith('.pw_seq')) {
      for (const entry of list(parseStrict(files.get(name)).sequences)) {
        if (!sequences.includes(entry.name)) sequences.push(entry.name);
      }
    } else if (name.endsWith('.pw_geo')) {
      for (const chunk of list(parseStrict(files.get(name)).chunkData)) ground += Math.floor(list(chunk.tris).length / 3);
    } else if (name.endsWith('.pw_beat')) {
      const difficulty = name.includes('/') ? name.split('/')[0] : (level.difficulty ?? 'Normal');
      const beats = list(parseStrict(files.get(name)).beatData);
      if (firstBeats === null) firstBeats = beats;
      enemies[difficulty] = beats.reduce((sum, beat) => sum + list(beat.targets).length, 0);
      obstacles[difficulty] = beats.reduce(
        (sum, beat) => sum + list(beat.obstacles).length + list(beat.dynamicObstacles).length, 0);
    }
  }
  let modelTriangles = 0;
  for (const count of propTriangles.values()) modelTriangles += count;
  return { level, requires, sequences, beats: firstBeats ?? [],
    counts: { prop_models: propTriangles.size, model_triangles: modelTriangles, placed_triangles: placed,
      ground_triangles: ground, enemies, obstacles } };
}

/** The port of "gunkata inspect": warnings, a scene name, and targets in some beat file. */
function checkInspect(files, duplicateNames, bad) {
  const warnings = [];
  let sceneName = null;
  let targets = 0;
  let beatFiles = 0;
  if (duplicateNames) warnings.push('Archive contains duplicate filenames');
  for (const [name, data] of files) {
    const lower = name.toLowerCase();
    if (!lower.endsWith('.pw') && !lower.endsWith('.pw_beat')) continue;
    if (data.length > MAX_INSPECT_JSON_BYTES) {
      warnings.push(`${name}: skipped; exceeds 32 MiB JSON limit`);
      continue;
    }
    let parsed;
    try {
      parsed = parseLenient(data);
    } catch {
      warnings.push(`${name}: could not read JSON`);
      continue;
    }
    if (!isObject(parsed)) {
      warnings.push(`${name}: expected a JSON object`);
      continue;
    }
    if (lower.endsWith('.pw') && typeof parsed.sceneDisplayName === 'string') sceneName = parsed.sceneDisplayName;
    if (!has(parsed, 'beatData')) continue;
    if (!Array.isArray(parsed.beatData)) {
      warnings.push(`${name}: beatData is not a list`);
      continue;
    }
    beatFiles += 1;
    parsed.beatData.forEach((entry, index) => {
      if (!isObject(entry)) {
        warnings.push(`${name}: entry ${index} is not an object`);
        return;
      }
      for (const field of ['targets', 'obstacles']) {
        const items = has(entry, field) ? entry[field] : [];
        if (!Array.isArray(items)) warnings.push(`${name}: entry ${index} ${field} is not a list`);
        else {
          const objects = items.filter(isObject).length;
          if (objects !== items.length) warnings.push(`${name}: entry ${index} has non-object ${field}`);
          if (field === 'targets') targets += objects;
        }
      }
    });
  }
  if (!beatFiles) warnings.push('No readable .pw_beat beatData found; format or archive may differ');
  for (const warning of warnings.slice(0, 20)) bad('inspect_failed', `"gunkata inspect" warns: ${quote(warning)}.`);
  if (!sceneName) bad('inspect_failed', '"gunkata inspect" found no scene name in level.pw.');
  if (!targets) bad('inspect_failed', '"gunkata inspect" found no targets in any beat file.');
}

/** One file inside the level ZIP: no audio, no program, and only level JSON or PNG images. */
function checkEntry(name, data, bad) {
  const extension = suffix(name);
  const head = data.subarray(0, 16);
  let kind = sniffAudio(head);
  if (kind || AUDIO_EXTENSIONS.has(extension)) {
    bad('audio_in_level', `The level ZIP holds audio: ${quote(name)} `
      + (kind ? `starts as ${kind} data.` : 'has an audio file name.'));
    return;
  }
  kind = sniffExecutable(head);
  if (kind || EXECUTABLE_EXTENSIONS.has(extension)) {
    bad('executable_in_level', `The level ZIP holds a program or archive: ${quote(name)}`
      + (kind ? ` starts as a ${kind}.` : '.'));
    return;
  }
  if (extension === '.png') {
    try {
      pngSize(data);
    } catch (error) {
      bad('bad_level_entry', `${quote(name)} in the level ZIP is not a clean PNG: ${error.message}.`);
    }
  } else if (extension === '.pw' || extension.startsWith('.pw_')) {
    let parsed;
    try {
      parsed = parseLenient(data);
      if (parsed === null || typeof parsed !== 'object') throw new Error('not an object');
    } catch {
      bad('bad_level_entry', `${quote(name)} in the level ZIP is not JSON.`);
      return;
    }
    const bodies = sequenceBodies(parsed);
    if (bodies) {
      bad('sequence_data_in_level', `${quote(name)} in the level ZIP holds enemy sequence definitions (${bodies} `
        + "objects with actions or timing). They are the game's data: a shared level carries sequence names only. "
        + 'Pack the level again with the current tool.');
    } else if (extension === '.pw_seq' && stubNames(parsed) === null) {
      bad('sequence_data_in_level', `${quote(name)} in the level ZIP is not a list of sequence names: it must be `
        + '{"version": ..., "sequences": [{"name": ...}]} and nothing more.');
    }
  } else {
    bad('unexpected_entry', `${quote(name)} in the level ZIP is neither a .pw level file nor a PNG.`);
  }
}

function sameJson(left, right) {
  if (left === right) return true;
  if (Array.isArray(left) || Array.isArray(right)) {
    return Array.isArray(left) && Array.isArray(right) && left.length === right.length
      && left.every((item, index) => sameJson(item, right[index]));
  }
  if (isObject(left) && isObject(right)) {
    const keys = Object.keys(left);
    return keys.length === Object.keys(right).length && keys.every((key) => has(right, key) && sameJson(left[key], right[key]));
  }
  return false;
}

// Python and JavaScript round a half differently in the last place, so a tenth is allowed.
const sameWorkout = (stated, real) => Object.keys(real).every(
  (key) => Math.abs(stated[key] - real[key]) <= (key === 'intensity' ? 0.4001 : 0.1001));

/**
 * Open the level archive and check its entries.
 * @param {Buffer} buffer the bytes of level.gunkata.zip
 * @param {object|null} manifest the manifest when its schema passed, else null
 * @param {(code: string, message: string) => void} bad
 * @param {{maxEntries: number, maxUnpackedBytes: number}} limits
 */
export function checkLevelZip(buffer, manifest, bad, limits) {
  let directory;
  try {
    directory = readDirectory(buffer);
  } catch (error) {
    bad('bad_zip', `level.gunkata.zip is not a readable ZIP: ${error.message}.`);
    return;
  }
  if (directory.entries.length > limits.maxEntries || directory.unpacked > limits.maxUnpackedBytes) {
    bad('zip_too_large', `level.gunkata.zip declares ${directory.entries.length} entries unpacking to `
      + `${directory.unpacked} bytes; the limits are ${limits.maxEntries} and ${limits.maxUnpackedBytes}. `
      + 'Nothing in it was read.');
    return;
  }
  const names = directory.entries.map((entry) => entry.name);
  const repeated = [...new Set(names.filter((name, index) => names.indexOf(name) !== index))].sort();
  for (const name of repeated) bad('duplicate_entry', `The level ZIP has more than one entry named ${quote(name)}.`);
  const files = new Map();
  let readable = true;
  for (const entry of directory.entries) {
    const reason = unsafeName(entry.name);
    if (reason || entry.isLink) {
      bad('unsafe_entry', `Entry ${quote(entry.name)} in the level ZIP ${reason || 'is a symbolic link'}.`);
    }
    if (entry.isDirectory) {
      if (entry.size) bad('unexpected_entry', `Folder entry ${quote(entry.name)} in the level ZIP carries data.`);
      continue;
    }
    let data;
    try {
      data = readEntry(buffer, entry);
    } catch (error) {
      if (!(error instanceof ZipError)) throw error;
      bad('bad_zip', `Entry ${quote(entry.name)} in the level ZIP cannot be read: ${error.message}.`);
      readable = false;
      continue;
    }
    checkEntry(entry.name, data, bad);
    files.set(entry.name, data);
  }
  for (const problem of layoutProblems(buffer, directory)) bad('zip_hidden_data', `level.gunkata.zip: ${problem}.`);
  if (!readable) return;
  if (!files.has('level.pw')) {
    bad('not_a_level', 'The level ZIP has no level.pw.');
    return;
  }
  let found;
  let song;
  try {
    found = inspectLevel(files);
    song = found.level.songLocation || 'song.ogg';
    if (typeof song !== 'string') throw new Error('songLocation is not text');
  } catch (error) {
    bad('bad_level', `The level files cannot be read (${error.message}).`);
    return;
  }
  if (names.includes(song)) bad('song_in_level', `The level ZIP still holds its song, ${quote(song)}.`);
  if (unsafeName(song) || song.includes('/')) {
    bad('unsafe_entry', `songLocation in level.pw is ${quote(song)}; it must be a bare file name.`);
  }
  if (manifest) {
    if (!sameJson(manifest.requires, found.requires)) {
      bad('requires_mismatch', `requires is ${quote(manifest.requires)}; the level files give ${quote(found.requires)}.`);
    }
    const mismatched = [];
    if (!sameJson(manifest.counts, found.counts)) mismatched.push('counts');
    if (!sameJson(manifest.difficulties, Object.keys(found.counts.enemies).sort())) mismatched.push('difficulties');
    if (!sameJson(manifest.sequences, found.sequences)) mismatched.push('sequences');
    if (!sameWorkout(manifest.workout, workoutSummary(found.beats, manifest.duration_seconds))) mismatched.push('workout');
    if (manifest.audio.file !== song) mismatched.push('audio.file');
    if (mismatched.length) {
      bad('metadata_mismatch', `${mismatched.join(', ')} in the manifest ${mismatched.length === 1 ? 'does' : 'do'} `
        + 'not match the level files.');
    }
  }
  checkInspect(files, repeated.length > 0, bad);
}
