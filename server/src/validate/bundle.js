// A submission is one ZIP holding the files of a packed level folder, flat:
//   manifest.json  level.gunkata.zip  cover.png  preview-1.png ...
// validateBundle applies the rules of "tools/share_level.py validate --strict" to it, in memory.
// The outer ZIP is only a container: after validation the server keeps the files, not the container.
import { createHash } from 'node:crypto';
import zlib from 'node:zlib';
import { ZipError, readDirectory, readEntry, unsafeName } from './zip.js';
import { AUDIO_EXTENSIONS, HOSTED_AUDIO_NAMES, pngSize, suffix } from './sniff.js';
import { LEVEL_ZIP, LEVEL_ZIPS, PREVIEW_NAME, checkManifest } from './manifest.js';
import { checkLevelZip } from './level.js';

/** The tool's limits (docs/sharing.md); the unpacked limit is tighter here to bound a request's memory. */
export const DEFAULT_LIMITS = Object.freeze({
  maxBundleEntries: 16,
  maxLevelZipBytes: 16 * 1024 * 1024,
  maxUnpackedBytes: 64 * 1024 * 1024,
  maxZipEntries: 500,
  maxCoverBytes: 2 * 1024 * 1024,
  maxPreviewBytes: 2 * 1024 * 1024,
  maxManifestBytes: 256 * 1024,
  maxFolderBytes: 24 * 1024 * 1024,
  minImageSide: 64,
  maxImageSide: 4096,
});

export const sha256 = (data) => createHash('sha256').update(data).digest('hex');

/**
 * @param {Buffer} buffer the uploaded bundle
 * @param {{limits?: Partial<typeof DEFAULT_LIMITS>, requireSource?: boolean, allowAudio?: boolean}} [options]
 * @returns {{ok: boolean, problems: {code: string, message: string}[], slug: string|null,
 *            manifest: object|null, files: Map<string, Buffer>, awaitsAudio: boolean}}
 */
export function validateBundle(buffer, options = {}) {
  const limits = { ...DEFAULT_LIMITS, ...options.limits };
  const problems = [];
  const bad = (code, message) => { if (problems.length < 100) problems.push({ code, message }); };
  const result = { ok: false, problems, slug: null, manifest: null, files: new Map(), awaitsAudio: false };

  let directory;
  try {
    directory = readDirectory(buffer);
  } catch (error) {
    bad('bad_bundle', `The upload is not a readable ZIP: ${error.message}.`);
    return result;
  }
  if (directory.entries.length > limits.maxBundleEntries || directory.unpacked > limits.maxFolderBytes) {
    bad('folder_too_large', `The upload declares ${directory.entries.length} files unpacking to ${directory.unpacked} `
      + `bytes; the limits are ${limits.maxBundleEntries} and ${limits.maxFolderBytes}. Nothing in it was read.`);
    return result;
  }
  // Names first: nothing is unpacked unless it is a file "pack" writes.
  const seen = new Set();
  const wanted = [];
  for (const entry of directory.entries) {
    const name = entry.name;
    const known = name === 'manifest.json' || name === 'cover.png' || LEVEL_ZIPS.includes(name) || PREVIEW_NAME.test(name);
    if (unsafeName(name) || entry.isLink || entry.isDirectory || name.includes('/')) {
      bad('unexpected_file', `${JSON.stringify(name)} is not a plain file at the top of the upload.`);
    } else if (seen.has(name)) {
      bad('unexpected_file', `${JSON.stringify(name)} is in the upload more than once.`);
    } else if (!known && (AUDIO_EXTENSIONS.has(suffix(name)) || Object.hasOwn(HOSTED_AUDIO_NAMES, name))) {
      bad('undeclared_audio', `${JSON.stringify(name)} is audio. A submission never carries audio in its upload.`);
    } else if (!known) {
      bad('unexpected_file', `${JSON.stringify(name)} is not a file "pack" writes.`);
    } else {
      wanted.push(entry);
    }
    seen.add(name);
  }
  const files = result.files;
  for (const entry of wanted) {
    const limit = entry.name === 'manifest.json' ? limits.maxManifestBytes
      : entry.name === 'cover.png' ? limits.maxCoverBytes
        : PREVIEW_NAME.test(entry.name) ? limits.maxPreviewBytes : limits.maxLevelZipBytes;
    if (entry.size > limit) {
      bad('file_too_large', `${entry.name} is ${entry.size} bytes; the limit is ${limit}. It was not opened.`);
      continue;
    }
    try {
      files.set(entry.name, readEntry(buffer, entry));
    } catch (error) {
      if (!(error instanceof ZipError)) throw error;
      bad('bad_bundle', `${entry.name} cannot be read from the upload: ${error.message}.`);
    }
  }

  let manifest = null;
  if (!seen.has('manifest.json')) {
    bad('no_manifest', 'There is no manifest.json: this is not a folder written by "pack".');
  } else if (files.has('manifest.json')) {
    let parsed;
    try {
      parsed = JSON.parse(new TextDecoder('utf-8', { fatal: true }).decode(files.get('manifest.json')));
    } catch {
      bad('bad_manifest_json', 'manifest.json is not JSON.');
    }
    if (parsed !== undefined && checkManifest(parsed, bad, options)) manifest = parsed;
  }
  result.manifest = manifest;
  result.slug = manifest ? manifest.slug : null;

  const listed = manifest ? manifest.files.previews.filter((name) => PREVIEW_NAME.test(name)) : [];
  const levelName = manifest && LEVEL_ZIPS.includes(manifest.files.level) ? manifest.files.level
    : LEVEL_ZIPS.find((name) => files.has(name)) ?? LEVEL_ZIP;
  for (const name of files.keys()) {
    const expected = name === 'manifest.json' || name === 'cover.png' || name === levelName || listed.includes(name)
      || (manifest === null && PREVIEW_NAME.test(name));
    if (!expected) bad('unexpected_file', `${JSON.stringify(name)} is not a file the manifest lists.`);
  }

  const images = ['cover.png', ...[...files.keys()].filter((name) => PREVIEW_NAME.test(name)).sort()];
  for (const name of images) {
    if (!files.has(name)) {
      if (!seen.has(name) && (!manifest || manifest.files.cover !== null)) bad('missing_file', `${name} is missing.`);
      continue;
    }
    try {
      const [width, height] = pngSize(files.get(name));
      const inside = (side) => side >= limits.minImageSide && side <= limits.maxImageSide;
      if (!inside(width) || !inside(height)) {
        throw new Error(`it is ${width} x ${height} pixels; each side must be ${limits.minImageSide} to ${limits.maxImageSide}`);
      }
    } catch (error) {
      bad('bad_png', `${name} is not a usable PNG: ${error.message}.`);
    }
  }
  for (const name of listed) {
    if (!seen.has(name)) bad('missing_file', `${name} is listed in files.previews and is missing.`);
  }
  if (manifest === null && ![...seen].some((name) => PREVIEW_NAME.test(name))) {
    bad('no_preview', 'The upload has no preview image.');
  }

  if (!seen.has(levelName)) {
    bad('missing_file', `${levelName} is missing.`);
  } else if (files.has(levelName)) {
    const level = files.get(levelName);
    if (manifest) {
      if (level.length !== manifest.files.level_bytes) {
        bad('size_mismatch', `${levelName} is ${level.length} bytes; the manifest says ${manifest.files.level_bytes}.`);
      }
      if (sha256(level) !== manifest.files.level_sha256) {
        bad('hash_mismatch', `${levelName} does not match files.level_sha256.`);
      }
    }
    checkLevelZip(level, manifest, bad, { maxEntries: limits.maxZipEntries, maxUnpackedBytes: limits.maxUnpackedBytes });
  }
  result.awaitsAudio = Boolean(manifest && manifest.audio.included);
  result.ok = problems.length === 0;
  return result;
}

// ---------------------------------------------------------------- writing a ZIP

const DOS_DATE = 0x0021; // 1980-01-01, the date "pack" gives every entry

/**
 * Write a ZIP with nothing in it but its entries: no extra fields, comments or descriptors,
 * fixed dates, entries in the order given. The same files always give the same bytes.
 * @param {Iterable<[string, Buffer]>} entries
 * @param {{compress?: boolean}} [options]
 */
export function writeZip(entries, options = {}) {
  const parts = [];
  const central = [];
  let offset = 0;
  for (const [name, data] of entries) {
    const nameBytes = Buffer.from(name, 'utf8');
    const packed = options.compress === false ? data : zlib.deflateRawSync(data, { level: 9 });
    const method = options.compress === false ? 0 : 8;
    const head = Buffer.alloc(30);
    head.writeUInt32LE(0x04034b50, 0);
    head.writeUInt16LE(20, 4);
    head.writeUInt16LE(0x0800, 6);
    head.writeUInt16LE(method, 8);
    head.writeUInt16LE(0, 10);
    head.writeUInt16LE(DOS_DATE, 12);
    head.writeUInt32LE(zlib.crc32(data) >>> 0, 14);
    head.writeUInt32LE(packed.length, 18);
    head.writeUInt32LE(data.length, 22);
    head.writeUInt16LE(nameBytes.length, 26);
    const record = Buffer.alloc(46);
    record.writeUInt32LE(0x02014b50, 0);
    record.writeUInt16LE(20, 4);
    head.copy(record, 6, 4, 30);
    record.writeUInt32LE(offset, 42);
    parts.push(head, nameBytes, packed);
    central.push(record, nameBytes);
    offset += 30 + nameBytes.length + packed.length;
  }
  const directory = Buffer.concat(central);
  const end = Buffer.alloc(22);
  end.writeUInt32LE(0x06054b50, 0);
  end.writeUInt16LE(central.length / 2, 8);
  end.writeUInt16LE(central.length / 2, 10);
  end.writeUInt32LE(directory.length, 12);
  end.writeUInt32LE(offset, 16);
  return Buffer.concat([...parts, directory, end]);
}
