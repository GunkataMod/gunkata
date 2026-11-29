// Every rule the server applies to a submission, by the code it reports.
import test from 'node:test';
import assert from 'node:assert/strict';
import zlib from 'node:zlib';
import { validateBundle, writeZip, sha256 } from '../src/validate/bundle.js';
import { hostedAudio, probeAudio, sniffAudio } from '../src/validate/sniff.js';
import { sourceProblem } from '../src/validate/manifest.js';
import { codes, makeBundle, makeLevelFiles, makePng } from './helpers.js';

const check = (options, settings) => validateBundle(makeBundle(options), settings);
const json = (value) => Buffer.from(JSON.stringify(value));

/** Assert that a changed bundle is refused with exactly this code among its problems. */
function refuses(name, code, options, settings) {
  test(`${code}: ${name}`, () => {
    const result = check(options, settings);
    assert.equal(result.ok, false);
    assert.ok(codes(result).includes(code), `expected ${code}, got ${codes(result).join(', ') || 'no problem'}`);
  });
}

test('a packed level passes, and its files come back for storing', () => {
  const result = check();
  assert.deepEqual(result.problems, []);
  assert.equal(result.ok, true);
  assert.equal(result.slug, 'test-level');
  assert.deepEqual([...result.files.keys()].sort(),
    ['cover.png', 'level.gunkata.zip', 'manifest.json', 'preview-1.png', 'preview-2.png']);
});

test('a level that needs the mod kit passes when the manifest says so', () => {
  const result = check({ level: (files) => files.set('level.pw', json({ sceneDisplayName: 'T', songLocation: 'song.ogg',
    obstacleSet: 'Hidden', enemySet: 'Marines' })) });
  assert.deepEqual(result.problems, []);
  assert.deepEqual(result.manifest.requires, ['obstacleSet:Hidden', 'enemySet:Marines']);
});

// ---- the upload itself
test('bad_bundle: not a ZIP', () => {
  assert.deepEqual(codes(validateBundle(Buffer.from('this is not a zip at all, not even close'))), ['bad_bundle']);
});
test('folder_too_large: too many files, refused before anything is unpacked', () => {
  const many = new Map(Array.from({ length: 40 }, (_, index) => [`preview-${index + 1}.png`, makePng()]));
  assert.deepEqual(codes(validateBundle(writeZip(many))), ['folder_too_large']);
});
test('folder_too_large: declared sizes over the limit (a ZIP bomb at the outer level)', () => {
  const bomb = writeZip(new Map([['manifest.json', Buffer.alloc(30 * 1024 * 1024)]]));
  assert.ok(bomb.length < 100 * 1024);
  assert.deepEqual(codes(validateBundle(bomb)), ['folder_too_large']);
});
refuses('a stray file', 'unexpected_file', { folder: (files) => files.set('notes.txt', Buffer.from('hi')) });
refuses('a file in a subfolder', 'unexpected_file', { folder: (files) => files.set('extra/cover.png', makePng()) });
refuses('a preview the manifest does not list', 'unexpected_file', { folder: (files) => files.set('preview-3.png', makePng()) });
refuses('audio beside the level', 'undeclared_audio', { folder: (files) => files.set('audio.ogg', Buffer.from('OggS')) });
refuses('an oversized manifest', 'file_too_large', { folder: (files) => files.set('manifest.json', Buffer.alloc(300 * 1024, 0x20)) });
refuses('an oversized cover', 'file_too_large', { folder: (files) => files.set('cover.png', Buffer.alloc(3 * 1024 * 1024)) });

// ---- the manifest
refuses('no manifest', 'no_manifest', { folder: (files) => files.delete('manifest.json') });
refuses('manifest is not JSON', 'bad_manifest_json', { folder: (files) => files.set('manifest.json', Buffer.from('{nope')) });
refuses('a key is missing', 'manifest_missing_key', { manifest: (m) => { delete m.workout; } });
refuses('a key has the wrong type', 'manifest_wrong_type', { manifest: (m) => { m.duration_seconds = '60'; } });
refuses('a list holds the wrong type', 'manifest_wrong_type', { manifest: (m) => { m.tags = [1]; } });
refuses('sharing format 2', 'unsupported_format', { manifest: (m) => { m.format = 2; } });
refuses('no source link', 'no_source', { manifest: (m) => { m.source = null; } });
test('no_source is not reported when the server does not require a source', () => {
  assert.equal(check({ manifest: (m) => { m.source = null; } }, { requireSource: false }).ok, true);
});
for (const [name, source] of [
  ['http link', { kind: 'link', url: 'http://example.com/a' }],
  ['credentials in the link', { kind: 'link', url: 'https://user:pw@example.com/a' }],
  ['no host name', { kind: 'link', url: 'https://localhost/a' }],
  ['a space in the link', { kind: 'link', url: 'https://example.com/a b' }],
  ['javascript link', { kind: 'link', url: 'javascript:alert(1)' }],
  ['another kind', { kind: 'file', url: 'https://example.com/a' }],
  ['an extra key', { kind: 'link', url: 'https://example.com/a', note: 'x' }],
  ['a wild offset hint', { kind: 'link', url: 'https://example.com/a', start_offset_hint: 5000 }],
]) refuses(name, 'bad_source', { manifest: (m) => { m.source = source; } });
test('sourceProblem accepts an ordinary https link with a port and an offset hint', () => {
  assert.equal(sourceProblem({ kind: 'link', url: 'https://music.example.com:8443/t?id=1#x', start_offset_hint: -1.5 }), null);
});
refuses('too many tags', 'bad_tags', { manifest: (m) => { m.tags = 'abcdefghi'.split(''); } });
refuses('an upper-case tag', 'bad_tags', { manifest: (m) => { m.tags = ['City']; } });
refuses('a repeated tag', 'bad_tags', { manifest: (m) => { m.tags = ['a', 'a']; } });
refuses('a date that is not a date', 'manifest_value', { manifest: (m) => { m.added = 'yesterday'; } });
refuses('an empty title', 'manifest_value', { manifest: (m) => { m.title = '   '; } });
refuses('an over-long title', 'manifest_value', { manifest: (m) => { m.title = 'x'.repeat(121); } });
refuses('an over-long description', 'manifest_value', { manifest: (m) => { m.description = 'x'.repeat(2001); } });
refuses('an implausible sample rate', 'manifest_value', { manifest: (m) => { m.audio.sample_rate = 100; } });
refuses('an implausible tempo', 'manifest_value', { manifest: (m) => { m.tempo_bpm = 900; } });
refuses('a hash that is not a hash', 'manifest_value', { manifest: (m) => { m.files.level_sha256 = 'abc'; } });
refuses('a slug with capitals', 'bad_slug', { manifest: (m) => { m.slug = 'Test_Level'; } });
refuses('a slug that is a path', 'bad_slug', { manifest: (m) => { m.slug = '../etc'; } });
refuses('too short a song', 'bad_duration', { manifest: (m) => { m.duration_seconds = 5; } });
refuses('a duration the fingerprint does not fit', 'bad_duration', { manifest: (m) => { m.duration_seconds = 90; } });
refuses('other fingerprint parameters', 'unsupported_fingerprint', { manifest: (m) => { m.audio.fingerprint.hop = 100; } });
refuses('frames and rows that disagree', 'bad_fingerprint', { manifest: (m) => { m.audio.fingerprint.band_rows = 7; } });
refuses('a table that is not base64', 'bad_fingerprint', { manifest: (m) => { m.audio.fingerprint.band_table = '!!!!'; } });
refuses('a table that unpacks short', 'bad_fingerprint', { manifest: (m) => {
  m.audio.fingerprint.onset_envelope = zlib.deflateSync(Buffer.alloc(10)).toString('base64'); } });
refuses('a table that unpacks far too long (a bomb in the manifest)', 'bad_fingerprint', { manifest: (m) => {
  m.audio.fingerprint.onset_envelope = zlib.deflateSync(Buffer.alloc(50 * 1024 * 1024)).toString('base64'); } });
refuses('a first onset outside the song', 'bad_fingerprint', { manifest: (m) => { m.audio.fingerprint.first_onset_seconds = 999; } });
refuses('another archive name', 'bad_file_name', { manifest: (m) => { m.files.level = 'x.zip'; } });
refuses('another cover name', 'bad_file_name', { manifest: (m) => { m.files.cover = 'art.png'; } });
refuses('a preview with another name', 'bad_file_name', { manifest: (m) => { m.files.previews = ['shot.png']; } });
refuses('no cover', 'no_cover', { manifest: (m) => { m.files.cover = null; } });
refuses('no preview', 'no_preview', { manifest: (m) => { m.files.previews = []; },
  folder: (files) => { files.delete('preview-1.png'); files.delete('preview-2.png'); } });
refuses('mod kit named without a requirement', 'modkit_mismatch', { manifest: (m) => { m.modkit = { game_version: '1.6.0.2' }; } });

// ---- audio is never taken unless the server is set to, and then only with a declaration
const declareAudio = (m) => {
  m.audio.included = true;
  m.audio.licence = 'CC0-1.0';
  m.audio.licence_note = 'I recorded this piece myself and release it.';
  Object.assign(m.files, { audio: 'audio.ogg', audio_sha256: 'a'.repeat(64), audio_bytes: 1000 });
};
refuses('audio declared while the server takes none', 'audio_not_accepted', { manifest: declareAudio });
test('declared audio passes the manifest checks only when the server allows it', () => {
  const result = check({ manifest: declareAudio }, { allowAudio: true });
  assert.deepEqual(result.problems, []);
  assert.equal(result.awaitsAudio, true);
});
refuses('audio declared without a licence', 'bad_audio_licence',
  { manifest: (m) => { declareAudio(m); delete m.audio.licence; } }, { allowAudio: true });
refuses('audio declared with a one-word statement', 'bad_audio_licence',
  { manifest: (m) => { declareAudio(m); m.audio.licence_note = 'mine'; } }, { allowAudio: true });
refuses('a hosted audio name without the declaration', 'undeclared_audio', { manifest: (m) => { m.files.audio = 'audio.ogg'; } });

// ---- the files beside the manifest
refuses('the cover is missing', 'missing_file', { folder: (files) => files.delete('cover.png') });
refuses('a listed preview is missing', 'missing_file', { folder: (files) => files.delete('preview-2.png') });
refuses('the level archive is missing', 'missing_file', { folder: (files) => files.delete('level.gunkata.zip') });
refuses('a cover that is not a PNG', 'bad_png', { folder: (files) => files.set('cover.png', Buffer.from('GIF89a')) });
refuses('a PNG with bytes after its end', 'bad_png', { folder: (files) => files.set('cover.png', Buffer.concat([makePng(), Buffer.from('OggS....')])) });
refuses('a PNG with a damaged chunk', 'bad_png', { folder: (files) => { const png = makePng(); png[40] ^= 0xff; files.set('preview-1.png', png); } });
refuses('a tiny image', 'bad_png', { folder: (files) => files.set('cover.png', makePng(8, 8)) });
refuses('an archive of another size than stated', 'size_mismatch', { manifest: (m) => { m.files.level_bytes += 1; } });
refuses('an archive with another hash than stated', 'hash_mismatch', { manifest: (m) => { m.files.level_sha256 = 'b'.repeat(64); } });

// ---- inside the level archive
const withLevelZip = (make) => ({ levelZip: (zip, files) => make(zip, files) });
refuses('the archive is not a ZIP', 'bad_zip', withLevelZip(() => Buffer.from('PK\u0003\u0004 but nothing else here at all')));
refuses('an entry whose data is damaged', 'bad_zip', withLevelZip((zip) => { const copy = Buffer.from(zip); copy[60] ^= 0xff; copy[61] ^= 0xff; return copy; }));
refuses('a ZIP bomb by declared size, refused unopened', 'zip_too_large',
  withLevelZip((zip, files) => writeZip(new Map([...files, ['big.pw_art', Buffer.alloc(70 * 1024 * 1024, 0x20)]]))));
test('zip_too_large is reported alone: nothing in the archive was read', () => {
  const result = check(withLevelZip((zip, files) => writeZip(new Map([...files, ['big.pw_art', Buffer.alloc(70 * 1024 * 1024, 0x20)]]))));
  assert.deepEqual(codes(result), ['zip_too_large']);
});
refuses('too many entries', 'zip_too_large',
  withLevelZip((zip, files) => writeZip([...files, ...Array.from({ length: 600 }, (_, index) => [`p${index}.png`, Buffer.alloc(1)])])));
test('bad_zip: an entry that unpacks to more than it declares is cut off, not unpacked', () => {
  // Declare 100 bytes for a stream that inflates to 50 MB.
  const result = check(withLevelZip((zip, files) => {
    const honest = writeZip(new Map([...files, ['big.pw_art', Buffer.alloc(100, 0x20)]]));
    const bomb = zlib.deflateRawSync(Buffer.alloc(50 * 1024 * 1024, 0x20));
    const small = zlib.deflateRawSync(Buffer.alloc(100, 0x20), { level: 9 });
    const at = honest.indexOf(small);
    assert.ok(at > 0 && bomb.length !== small.length);
    // Splice the bomb in place of the honest stream and fix the sizes that point past it.
    const before = honest.subarray(0, at);
    const after = Buffer.from(honest.subarray(at + small.length));
    const head = Buffer.from(before);
    head.writeUInt32LE(bomb.length, at - 30 - 'big.pw_art'.length + 18);
    const grown = bomb.length - small.length;
    const central = after.indexOf(Buffer.from('504b0102', 'hex'));
    let cursor = central;
    while (after.readUInt32LE(cursor) === 0x02014b50) {
      const nameLength = after.readUInt16LE(cursor + 28);
      if (after.toString('utf8', cursor + 46, cursor + 46 + nameLength) === 'big.pw_art') after.writeUInt32LE(bomb.length, cursor + 20);
      cursor += 46 + nameLength;
    }
    after.writeUInt32LE(after.readUInt32LE(cursor + 16) + grown, cursor + 16);
    return Buffer.concat([head, bomb, after]);
  }));
  assert.ok(codes(result).includes('bad_zip'), codes(result).join(', '));
  assert.match(result.problems.find((problem) => problem.code === 'bad_zip').message, /more than its declared size/);
});
refuses('two entries with one name', 'duplicate_entry', withLevelZip((zip, files) => writeZip([...files, ['level.pw', files.get('level.pw')]])));
refuses('an entry that leaves its folder', 'unsafe_entry', { level: (files) => files.set('../evil.pw', json({})) });
refuses('an absolute entry name', 'unsafe_entry', { level: (files) => files.set('/abs.pw', json({})) });
refuses('a songLocation that is a path', 'unsafe_entry', { level: (files) => files.set('level.pw', json({ sceneDisplayName: 'T', songLocation: '../song.ogg' })) });
refuses('audio by file name', 'audio_in_level', { level: (files) => files.set('song.mp3', Buffer.from('not really audio')) });
refuses('Ogg audio under a level file name', 'audio_in_level', { level: (files) => files.set('extra.pw_art', Buffer.from('OggS\u0000\u0002rest')) });
refuses('WAV audio under a PNG name', 'audio_in_level', { level: (files) => files.set('art.png', Buffer.from('RIFF1234WAVEfmt ')) });
refuses('an MP3 frame under a level file name', 'audio_in_level', { level: (files) => files.set('extra.pw_meta', Buffer.from([0xff, 0xfb, 0x90, 0x64, 0, 0])) });
refuses('MPEG-4 audio under a level file name', 'audio_in_level', { level: (files) => files.set('extra.pw_meta', Buffer.from('\u0000\u0000\u0000 ftypM4A ', 'latin1')) });
refuses('the song itself still in the archive', 'song_in_level', { level: (files) => files.set('song.ogg', Buffer.from('x')) });
refuses('the song under the name level.pw gives', 'song_in_level', { level: (files) => {
  files.set('level.pw', json({ sceneDisplayName: 'T', songLocation: 'track.pw_meta' }));
  files.set('track.pw_meta', json({}));
}, manifest: (m) => { m.audio.file = 'track.pw_meta'; } });
refuses('a Windows program', 'executable_in_level', { level: (files) => files.set('tool.pw_meta', Buffer.from('MZ\u0090\u0000')) });
refuses('a script by name', 'executable_in_level', { level: (files) => files.set('run.sh', Buffer.from('echo')) });
refuses('a ZIP inside the ZIP', 'executable_in_level', { level: (files) => files.set('inner.pw_art', writeZip(new Map([['a', Buffer.alloc(4)]]))) });
refuses('a file of another kind', 'unexpected_entry', { level: (files) => files.set('readme.txt', Buffer.from('hello')) });
refuses('a level file that is not JSON', 'bad_level_entry', { level: (files) => files.set('extra.pw_meta', Buffer.from('<xml/>')) });
refuses('a level file that is not UTF-8', 'bad_level_entry', { level: (files) => files.set('extra.pw_meta', Buffer.from([0x7b, 0x22, 0xc3, 0x28, 0x22, 0x7d])) });
refuses('a damaged PNG in the archive', 'bad_level_entry', { level: (files) => files.set('cover.png', Buffer.from('nope')) });
test('a trailing comma in a level file is accepted, as "gunkata inspect" accepts it', () => {
  assert.equal(check({ level: (files) => files.set('extra.pw_meta', Buffer.from('{"a": [1, 2,], }')) }).ok, true);
});

// ---- no game data: sequence definitions in any spelling
const stubFile = 'Test_sequenceDictionary.pw_seq';
const definition = { name: 'BeatSpawn_Stationary', playerActionLerp: 0.5, enemySequence: [{ enemyAction: 'Spawn', properties: {} }] };
refuses('the built sequence dictionary', 'sequence_data_in_level', { level: (files) => files.set(stubFile, json({ version: '0.4', sequences: [definition] })) });
refuses('one action among names', 'sequence_data_in_level', { level: (files) => files.set(stubFile, json({ version: '0.4', sequences: [{ name: 'A' }, { name: 'B', enemySequence: [{ enemyAction: 'x' }] }] })) });
refuses('a lone timing value', 'sequence_data_in_level', { level: (files) => files.set(stubFile, json({ version: '0.4', sequences: [{ name: 'A', playerActionLerp: 1 }] })) });
refuses('a definition in another level file, at depth', 'sequence_data_in_level', { level: (files) => files.set('extra.pw_meta', json({ a: [{ b: { c: [definition] } }] })) });
refuses('a definition under an escaped key', 'sequence_data_in_level', { level: (files) => files.set('extra.pw_meta', Buffer.from('{"x": {"enemy\\u0041ction": 1}}')) });
refuses('a stub with an extra key', 'sequence_data_in_level', { level: (files) => files.set(stubFile, json({ version: '0.4', sequences: [{ name: 'A' }], more: 1 })) });
refuses('a stub entry with an extra key', 'sequence_data_in_level', { level: (files) => files.set(stubFile, json({ version: '0.4', sequences: [{ name: 'A', id: 3 }] })) });
refuses('a stub with a name twice', 'sequence_data_in_level', { level: (files) => files.set(stubFile, json({ version: '0.4', sequences: [{ name: 'A' }, { name: 'A' }] })) });
test('a target naming its sequence as text is not a definition', () => {
  assert.equal(check().ok, true); // the fixture's targets all carry "enemySequence": "BeatSpawn_Stationary"
});

// ---- bytes that belong to no entry
refuses('bytes before the first entry', 'zip_hidden_data', withLevelZip((zip) => Buffer.concat([Buffer.from('OggS hidden audio'), zip])));
refuses('bytes after the directory', 'zip_hidden_data', withLevelZip((zip) => Buffer.concat([zip, Buffer.from('trailing')])));
refuses('an archive comment', 'zip_hidden_data', withLevelZip((zip) => {
  const copy = Buffer.concat([zip, Buffer.from('hello')]); copy.writeUInt16LE(5, zip.length - 2); return copy; }));
refuses('bytes between the entries and the directory', 'zip_hidden_data', withLevelZip((zip) => {
  const at = zip.readUInt32LE(zip.length - 6);
  const copy = Buffer.concat([zip.subarray(0, at), Buffer.from('HIDDEN!!'), zip.subarray(at)]);
  copy.writeUInt32LE(at + 8, copy.length - 6);
  return copy;
}));
refuses('bytes after a compressed stream', 'zip_hidden_data', withLevelZip((zip, files) => {
  // Store level.pw as a deflate stream followed by eight extra bytes that its packed size covers.
  const data = files.get('level.pw');
  const packed = Buffer.concat([zlib.deflateRawSync(data, { level: 9 }), Buffer.from('HIDDEN!!')]);
  const clean = writeZip(files);
  const original = zlib.deflateRawSync(data, { level: 9 });
  const at = clean.indexOf(original);
  const rest = Buffer.from(clean.subarray(at + original.length));
  const head = Buffer.from(clean.subarray(0, at));
  head.writeUInt32LE(packed.length, 18);
  let cursor = rest.indexOf(Buffer.from('504b0102', 'hex'));
  let first = true;
  while (rest.readUInt32LE(cursor) === 0x02014b50) {
    if (first) rest.writeUInt32LE(packed.length, cursor + 20);
    else rest.writeUInt32LE(rest.readUInt32LE(cursor + 42) + 8, cursor + 42);
    first = false;
    cursor += 46 + rest.readUInt16LE(cursor + 28);
  }
  rest.writeUInt32LE(rest.readUInt32LE(cursor + 16) + 8, cursor + 16);
  return Buffer.concat([head, packed, rest]);
}));

// ---- the level as a level
refuses('no level.pw', 'not_a_level', { level: (files) => files.delete('level.pw') });
refuses('art that cannot be read as a level', 'bad_level', { level: (files) => files.set('Test_SharedArt.pw_art', json({ propsDictionary: [null] })) });
refuses('requirements the level files do not give', 'requires_mismatch', { manifest: (m) => { m.requires = ['obstacleSet:Hidden']; m.modkit = { game_version: '1.6.0.2' }; } });
refuses('a mod-kit level passed off as a stock one', 'requires_mismatch', {
  level: (files) => files.set('Test_SharedArt.pw_art', json({ propsDictionary: [], material: '(DoNotEdit)LiveMat_Paint_Red' })),
  manifest: (m) => { m.requires = []; m.modkit = null; } });
refuses('counts that are not the level\'s', 'metadata_mismatch', { manifest: (m) => { m.counts.enemies.Normal += 1; } });
refuses('sequences that are not the level\'s', 'metadata_mismatch', { manifest: (m) => { m.sequences = ['Other']; } });
refuses('a workout that is not the level\'s', 'metadata_mismatch', { manifest: (m) => { m.workout.squats_per_minute += 5; } });
refuses('a level without a scene name', 'inspect_failed', { level: (files) => files.set('level.pw', json({ songLocation: 'song.ogg' })) });
refuses('a chart without targets', 'inspect_failed', { level: (files) => files.set('Test.pw_beat', json({ beatData: [{ time: 0, targets: [], obstacles: [] }] })) });
refuses('beat data that is not a list', 'inspect_failed', { level: (files) => files.set('Test.pw_beat', json({ beatData: 5 })) });

// ---- cleared audio files
function oggPage(granule, payload) {
  const head = Buffer.alloc(27 + 1);
  head.write('OggS', 0, 'latin1');
  head.writeBigInt64LE(BigInt(granule), 6);
  head[26] = 1;
  head[27] = payload.length;
  return Buffer.concat([head, payload]);
}
const vorbisHead = () => { const head = Buffer.alloc(30); head.write('\u0001vorbis', 0, 'latin1'); head[11] = 2; head.writeUInt32LE(48000, 12); return head; };
const vorbis = (seconds, padding = 100) => Buffer.concat([oggPage(0, vorbisHead()), oggPage(48000 * seconds, Buffer.alloc(padding))]);

test('probeAudio reads the length of Ogg Vorbis and of MP3, and refuses everything else', () => {
  assert.deepEqual(probeAudio(vorbis(60)), ['Ogg Vorbis', 60]);
  const frame = Buffer.alloc(417); // MPEG-1 layer III, 128 kbit/s, 44.1 kHz: 417 bytes, 1152 samples
  frame.writeUInt32BE(0xfffb9000, 0);
  const [kind, seconds] = probeAudio(Buffer.concat(Array.from({ length: 100 }, () => frame)));
  assert.equal(kind, 'MP3');
  assert.ok(Math.abs(seconds - (100 * 1152) / 44100) < 1e-9);
  assert.throws(() => probeAudio(Buffer.from('RIFF....WAVEfmt ')), /not Ogg Vorbis, Ogg Opus or MP3/);
  assert.throws(() => probeAudio(Buffer.concat([vorbis(60), Buffer.from('junk after the stream')])), /not a complete Ogg stream/);
  assert.equal(sniffAudio(vorbis(1).subarray(0, 16)), 'Ogg');
});
test('hostedAudio reports a wrong length and too high a bit rate', () => {
  assert.deepEqual(hostedAudio(vorbis(60), 60), { name: 'audio.ogg', problems: [] });
  assert.deepEqual(hostedAudio(vorbis(30), 60).problems.map((problem) => problem.code), ['audio_duration']);
  const dense = Buffer.concat([oggPage(0, vorbisHead()), ...Array.from({ length: 200 }, (_, index) => oggPage(index === 199 ? 48000 : -1, Buffer.alloc(255)))]);
  assert.ok(hostedAudio(dense, 1).problems.some((problem) => problem.code === 'audio_bitrate'));
  assert.equal(hostedAudio(Buffer.from('fLaC'), 60).problems[0].code, 'bad_audio_file');
});
test('writeZip gives the same bytes for the same files', () => {
  assert.equal(sha256(writeZip(makeLevelFiles())), sha256(writeZip(makeLevelFiles())));
});
