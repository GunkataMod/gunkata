// A small ZIP reader that never trusts the archive: sizes are read from the directory and
// checked against limits before any entry is unpacked, each entry is unpacked into a buffer
// capped at its declared size, and bytes that belong to no entry are reported.
//
// It mirrors what tools/share_level.py gets from Python's zipfile plus its own _zip_layout.
import zlib from 'node:zlib';

export class ZipError extends Error {}

const EOCD = 0x06054b50;
const CENTRAL = 0x02014b50;
const LOCAL = 0x04034b50;

function findEnd(buffer) {
  if (buffer.length < 22) throw new ZipError('it is too short to be a ZIP');
  if (buffer.readUInt32LE(buffer.length - 22) === EOCD && buffer.readUInt16LE(buffer.length - 2) === 0) {
    return buffer.length - 22;
  }
  const from = Math.max(0, buffer.length - 22 - 0xffff);
  for (let at = buffer.length - 22; at >= from; at -= 1) {
    if (buffer.readUInt32LE(at) === EOCD) return at;
  }
  throw new ZipError('it has no ZIP end record');
}

/**
 * Read the directory of a ZIP held in memory. Nothing is unpacked.
 * @param {Buffer} buffer
 * @returns {{entries: ZipEntry[], endAt: number, directoryAt: number, directorySize: number,
 *            commentLength: number, unpacked: number}}
 */
export function readDirectory(buffer) {
  const endAt = findEnd(buffer);
  const disk = buffer.readUInt16LE(endAt + 4);
  const count = buffer.readUInt16LE(endAt + 10);
  const directorySize = buffer.readUInt32LE(endAt + 12);
  const statedAt = buffer.readUInt32LE(endAt + 16);
  const commentLength = buffer.readUInt16LE(endAt + 20);
  if (disk !== 0 || count !== buffer.readUInt16LE(endAt + 8)) throw new ZipError('it spans several disks');
  if (count === 0xffff || directorySize === 0xffffffff || statedAt === 0xffffffff) {
    throw new ZipError('it is a ZIP64 archive, which is not accepted');
  }
  // Bytes put in front of an archive shift everything; zipfile corrects for it and so does this,
  // and layoutProblems() then reports them.
  const shift = endAt - directorySize - statedAt;
  if (shift < 0) throw new ZipError('its directory does not fit in the file');
  const directoryAt = statedAt + shift;
  const entries = [];
  let at = directoryAt;
  let unpacked = 0;
  for (let index = 0; index < count; index += 1) {
    if (at + 46 > endAt || buffer.readUInt32LE(at) !== CENTRAL) throw new ZipError('its directory is damaged');
    const flags = buffer.readUInt16LE(at + 8);
    const nameLength = buffer.readUInt16LE(at + 28);
    const extraLength = buffer.readUInt16LE(at + 30);
    const entryCommentLength = buffer.readUInt16LE(at + 32);
    const next = at + 46 + nameLength + extraLength + entryCommentLength;
    if (next > endAt) throw new ZipError('its directory is damaged');
    const rawName = buffer.subarray(at + 46, at + 46 + nameLength);
    const entry = {
      name: rawName.toString(flags & 0x800 ? 'utf8' : 'latin1'),
      flags,
      method: buffer.readUInt16LE(at + 10),
      crc: buffer.readUInt32LE(at + 16),
      packedSize: buffer.readUInt32LE(at + 20),
      size: buffer.readUInt32LE(at + 24),
      extraLength,
      commentLength: entryCommentLength,
      externalAttributes: buffer.readUInt32LE(at + 38),
      headerOffset: buffer.readUInt32LE(at + 42) + shift,
    };
    if (entry.packedSize === 0xffffffff || entry.size === 0xffffffff) {
      throw new ZipError('it is a ZIP64 archive, which is not accepted');
    }
    entry.isDirectory = entry.name.endsWith('/');
    entry.isLink = ((entry.externalAttributes >>> 16) & 0o170000) === 0o120000;
    unpacked += entry.size;
    entries.push(entry);
    at = next;
  }
  return { entries, endAt, directoryAt, directorySize, commentLength, unpacked };
}

function locate(buffer, entry) {
  const at = entry.headerOffset;
  if (at + 30 > buffer.length || buffer.readUInt32LE(at) !== LOCAL) throw new ZipError('its header is missing');
  const nameLength = buffer.readUInt16LE(at + 26);
  const extraLength = buffer.readUInt16LE(at + 28);
  const start = at + 30 + nameLength + extraLength;
  const end = start + entry.packedSize;
  if (end > buffer.length) throw new ZipError('it runs past the end of the file');
  return { start, end, localExtraLength: extraLength };
}

/** Unpack one entry, never producing more than its declared size. */
export function readEntry(buffer, entry) {
  if (entry.flags & 0x01) throw new ZipError('it is encrypted');
  const { start, end } = locate(buffer, entry);
  const packed = buffer.subarray(start, end);
  let data;
  if (entry.method === 0) {
    if (entry.packedSize !== entry.size) throw new ZipError('its stored size differs from its declared size');
    data = packed;
  } else if (entry.method === 8) {
    try {
      data = zlib.inflateRawSync(packed, { maxOutputLength: entry.size + 1 });
    } catch (error) {
      throw new ZipError(error.code === 'ERR_BUFFER_TOO_LARGE'
        ? 'it unpacks to more than its declared size' : 'its compressed data is damaged');
    }
    if (data.length !== entry.size) throw new ZipError('it unpacks to a different size than declared');
  } else {
    throw new ZipError('it uses a compression other than stored or deflate');
  }
  if ((zlib.crc32(data) >>> 0) !== entry.crc) throw new ZipError('it fails its checksum');
  return data;
}

/**
 * Problems with where the bytes of a ZIP sit: anything that is not an entry "pack" would have
 * written. A reader skips bytes before the first entry, between entries, after a compressed
 * stream and after the directory, so audio could ride there unseen.
 */
export function layoutProblems(buffer, directory) {
  const problems = [];
  let position = 0;
  const ordered = [...directory.entries].sort((a, b) => a.headerOffset - b.headerOffset);
  for (const entry of ordered) {
    const at = entry.headerOffset;
    const hasHeader = at + 30 <= buffer.length && buffer.readUInt32LE(at) === LOCAL;
    if (at !== position || !hasHeader) {
      problems.push(`${at - position} bytes sit before entry ${JSON.stringify(entry.name)}`);
      if (!hasHeader) return problems;
    }
    let located;
    try {
      located = locate(buffer, entry);
    } catch {
      problems.push(`entry ${JSON.stringify(entry.name)} runs past the end of the file`);
      return problems;
    }
    if (entry.flags & 0x08 || located.localExtraLength || entry.extraLength || entry.commentLength) {
      problems.push(`entry ${JSON.stringify(entry.name)} has a data descriptor, extra field or comment`);
    }
    const packed = buffer.subarray(located.start, located.end);
    let complete = true;
    if (entry.method === 0) {
      complete = entry.packedSize === entry.size;
    } else if (entry.method === 8) {
      try {
        const result = zlib.inflateRawSync(packed, { maxOutputLength: entry.size + 1, info: true });
        complete = result.buffer.length === entry.size && result.engine.bytesWritten === packed.length;
      } catch {
        complete = false;
      }
    } else {
      problems.push(`entry ${JSON.stringify(entry.name)} uses a compression other than stored or deflate`);
    }
    if (!complete) problems.push(`entry ${JSON.stringify(entry.name)} holds bytes beyond its declared contents`);
    position = located.end;
  }
  if (directory.commentLength !== 0 || directory.endAt !== buffer.length - 22) {
    problems.push('the file does not end with an empty-comment ZIP end record');
  } else if (position !== directory.directoryAt
      || directory.directoryAt + directory.directorySize + 22 !== buffer.length) {
    problems.push('bytes sit between the last entry and the directory, or after it');
  }
  return problems;
}

/** Why a ZIP entry name must not be unpacked, or null. */
export function unsafeName(name) {
  const trimmed = name.replace(/\/+$/, '');
  if (!name || name.startsWith('/') || name.includes('\\') || name.includes(':')) {
    return 'is absolute or uses a backslash or colon';
  }
  if (trimmed.split('/').some((part) => part === '' || part === '.' || part === '..')) {
    return 'leaves or repeats its folder';
  }
  // eslint-disable-next-line no-control-regex
  if (/[\u0000-\u001f\u007f]/.test(name)) return 'has a control character';
  return null;
}

/**
 * @typedef {object} ZipEntry
 * @property {string} name
 * @property {number} flags
 * @property {number} method
 * @property {number} crc
 * @property {number} packedSize
 * @property {number} size
 * @property {number} headerOffset
 * @property {boolean} isDirectory
 * @property {boolean} isLink
 */
