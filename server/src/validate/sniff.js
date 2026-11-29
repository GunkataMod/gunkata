// File-type tests by name and by first bytes, and the PNG and audio readers.
// Ported from tools/share_level.py (png_size, sniff_audio, sniff_executable, probe_audio, hosted_audio).
import zlib from 'node:zlib';

export const AUDIO_EXTENSIONS = new Set(
  ('.ogg .oga .opus .mp3 .mp2 .mpga .wav .wave .flac .m4a .m4b .mp4 .aac .wma .asf .aif .aiff .aifc .ape .wv '
    + '.mka .webm .weba .mid .midi .amr .au .snd .caf .ac3 .dts .tta .3gp .mov').split(' '));
export const EXECUTABLE_EXTENSIONS = new Set(
  '.exe .dll .com .scr .msi .bat .cmd .ps1 .vbs .js .jar .apk .so .dylib .sh .py .app .elf .bin .lnk'.split(' '));

const bytes = (text) => Buffer.from(text, 'latin1');
const AUDIO_MAGIC = [
  [0, bytes('OggS'), 'Ogg'], [0, bytes('RIFF'), 'RIFF (WAV)'], [0, bytes('RF64'), 'RF64 (WAV)'],
  [0, bytes('FORM'), 'AIFF'], [0, bytes('fLaC'), 'FLAC'], [0, bytes('ID3'), 'MP3 (ID3 tag)'],
  [4, bytes('ftyp'), 'MPEG-4'], [0, Buffer.from('3026b2758e66cf11', 'hex'), 'ASF (WMA)'],
  [0, Buffer.from('1a45dfa3', 'hex'), 'Matroska or WebM'], [0, bytes('wvpk'), 'WavPack'],
  [0, bytes('MAC '), "Monkey's Audio"], [0, bytes('.snd'), 'AU'], [0, bytes('caff'), 'CAF'],
  [0, bytes('#!AMR'), 'AMR'], [0, bytes('MThd'), 'MIDI'], [0, bytes('TTA1'), 'TTA'],
];
const EXECUTABLE_MAGIC = [
  [bytes('MZ'), 'Windows program'], [Buffer.from('7f454c46', 'hex'), 'ELF program'], [bytes('#!'), 'script'],
  [Buffer.from('feedface', 'hex'), 'Mach-O program'], [Buffer.from('feedfacf', 'hex'), 'Mach-O program'],
  [Buffer.from('cefaedfe', 'hex'), 'Mach-O program'], [Buffer.from('cffaedfe', 'hex'), 'Mach-O program'],
  [Buffer.from('cafebabe', 'hex'), 'Mach-O or Java program'], [bytes('dex\n'), 'Android program'],
  [Buffer.from('504b0304', 'hex'), 'ZIP archive'],
];
const PNG_MAGIC = Buffer.from('89504e470d0a1a0a', 'hex');

const startsAt = (data, at, magic) => data.length >= at + magic.length
  && data.subarray(at, at + magic.length).equals(magic);

/** Lower-case extension including the dot, as Python's Path(name).suffix gives it. */
export function suffix(name) {
  const base = name.slice(name.lastIndexOf('/') + 1);
  const dot = base.lastIndexOf('.');
  return dot > 0 ? base.slice(dot).toLowerCase() : '';
}

/** Name of the audio container these first bytes belong to, or null. */
export function sniffAudio(head) {
  for (const [at, magic, name] of AUDIO_MAGIC) if (startsAt(head, at, magic)) return name;
  // An MPEG audio frame (MP3, or AAC in ADTS): eleven set bits, then a valid layer, bit rate and sample rate.
  if (head.length >= 3 && head[0] === 0xff && (head[1] & 0xe0) === 0xe0 && (head[1] & 0x18) !== 0x08
      && (head[2] & 0xf0) !== 0xf0 && (head[2] & 0x0c) !== 0x0c) return 'MPEG audio';
  return null;
}

export function sniffExecutable(head) {
  for (const [magic, name] of EXECUTABLE_MAGIC) if (startsAt(head, 0, magic)) return name;
  return null;
}

/** [width, height] of a complete PNG. Throws an Error saying what is wrong with it. */
export function pngSize(data) {
  if (!startsAt(data, 0, PNG_MAGIC)) throw new Error('it does not start as a PNG file');
  let offset = 8;
  let size = null;
  for (;;) {
    if (offset + 12 > data.length) throw new Error('it ends before the end of the image');
    const length = data.readUInt32BE(offset);
    const kind = data.toString('latin1', offset + 4, offset + 8);
    const end = offset + 12 + length;
    if (end > data.length) throw new Error('it ends before the end of the image');
    if ((zlib.crc32(data.subarray(offset + 4, end - 4)) >>> 0) !== data.readUInt32BE(end - 4)) {
      throw new Error('a chunk fails its checksum');
    }
    if (size === null) {
      if (kind !== 'IHDR' || length !== 13) throw new Error('it does not start with an image header');
      size = [data.readUInt32BE(offset + 8), data.readUInt32BE(offset + 12)];
    }
    offset = end;
    if (kind === 'IEND') break;
  }
  if (offset !== data.length) throw new Error(`${data.length - offset} bytes follow the end of the image`);
  return size;
}

// ---------------------------------------------------------------- hosted ("cleared") audio

export const HOSTED_AUDIO_NAMES = { 'audio.ogg': 'Ogg Vorbis', 'audio.opus': 'Ogg Opus', 'audio.mp3': 'MP3' };
export const MAX_AUDIO_BYTES = 12 * 1024 * 1024;
export const MAX_AUDIO_BITS_PER_SECOND = 192_000;
const DURATION_TOLERANCE_SECONDS = 1.0;

function oggPages(data) {
  let first = null;
  let last = -1n;
  let offset = 0;
  while (offset + 27 <= data.length && data.toString('latin1', offset, offset + 4) === 'OggS') {
    const granule = data.readBigInt64LE(offset + 6);
    const segments = data[offset + 26];
    const payload = offset + 27 + segments;
    if (payload > data.length) break;
    let size = 0;
    for (let index = offset + 27; index < payload; index += 1) size += data[index];
    const end = payload + size;
    if (end > data.length) break;
    if (first === null) first = data.subarray(payload, end);
    if (granule >= 0n && granule > last) last = granule;
    offset = end;
  }
  return { first, last: Number(last), complete: offset === data.length && first !== null };
}

const MP3_RATES = { 3: [44100, 48000, 32000], 2: [22050, 24000, 16000], 0: [11025, 12000, 8000] };
const MP3_KBPS = {
  true: [0, 32, 40, 48, 56, 64, 80, 96, 112, 128, 160, 192, 224, 256, 320],
  false: [0, 8, 16, 24, 32, 40, 48, 56, 64, 80, 96, 112, 128, 144, 160],
};

function mp3Seconds(data) {
  let offset = 0;
  if (data.toString('latin1', 0, 3) === 'ID3' && data.length > 10) {
    offset = 10 + (((data[6] & 0x7f) << 21) | ((data[7] & 0x7f) << 14) | ((data[8] & 0x7f) << 7) | (data[9] & 0x7f));
  }
  const tagged = data.length >= 128 && data.toString('latin1', data.length - 128, data.length - 125) === 'TAG';
  const end = data.length - (tagged ? 128 : 0);
  let seconds = 0;
  let frames = 0;
  while (offset + 4 <= end) {
    const head = data.readUInt32BE(offset);
    const version = (head >>> 19) & 3;
    const layer = (head >>> 17) & 3;
    const bitrate = (head >>> 12) & 15;
    const rate = (head >>> 10) & 3;
    if (head >>> 21 !== 0x7ff || version === 1 || layer !== 1 || bitrate === 0 || bitrate === 15 || rate === 3) {
      return null;
    }
    const hertz = MP3_RATES[version][rate];
    const kbps = MP3_KBPS[version === 3][bitrate];
    const samples = version === 3 ? 1152 : 576;
    offset += Math.floor((samples / 8) * kbps * 1000 / hertz) + ((head >>> 9) & 1);
    seconds += samples / hertz;
    frames += 1;
  }
  return frames >= 10 && offset === end ? seconds : null;
}

/** [format name, seconds] of Ogg Vorbis, Ogg Opus or MP3. Throws an Error for anything else. */
export function probeAudio(data) {
  if (data.toString('latin1', 0, 4) === 'OggS') {
    const { first, last, complete } = oggPages(data);
    if (!complete || last <= 0) throw new Error('it is not a complete Ogg stream');
    if (first.toString('latin1', 0, 7) === '\u0001vorbis' && first.length >= 16) {
      const rate = first.readUInt32LE(12);
      if (!rate) throw new Error('its Vorbis header has no sample rate');
      return ['Ogg Vorbis', last / rate];
    }
    if (first.toString('latin1', 0, 8) === 'OpusHead' && first.length >= 12) {
      return ['Ogg Opus', Math.max(0, last - first.readUInt16LE(10)) / 48000];
    }
    throw new Error('it is an Ogg file with neither Vorbis nor Opus in it');
  }
  const seconds = mp3Seconds(data);
  if (seconds === null) {
    throw new Error('it is not Ogg Vorbis, Ogg Opus or MP3 (uncompressed and lossless audio are not accepted)');
  }
  return ['MP3', seconds];
}

/** Check audio that is to be hosted beside a level: {name, problems: [{code, message}]}. */
export function hostedAudio(data, seconds) {
  let kind;
  let length;
  try {
    [kind, length] = probeAudio(data);
  } catch (error) {
    return { name: null, problems: [{ code: 'bad_audio_file', message: `The audio is not accepted: ${error.message}.` }] };
  }
  const name = Object.keys(HOSTED_AUDIO_NAMES).find((key) => HOSTED_AUDIO_NAMES[key] === kind);
  const problems = [];
  if (data.length > MAX_AUDIO_BYTES) {
    problems.push({ code: 'audio_too_large', message: `The audio is ${data.length} bytes; the limit is ${MAX_AUDIO_BYTES}.` });
  }
  const rate = (data.length * 8) / Math.max(length, 0.001);
  if (rate > MAX_AUDIO_BITS_PER_SECOND) {
    problems.push({ code: 'audio_bitrate', message: `The audio averages ${Math.round(rate / 1000)} kbit/s; the limit is ${MAX_AUDIO_BITS_PER_SECOND / 1000}.` });
  }
  if (Math.abs(length - seconds) > DURATION_TOLERANCE_SECONDS) {
    problems.push({ code: 'audio_duration', message: `The audio runs ${length.toFixed(1)} s; the manifest says ${seconds.toFixed(1)} s.` });
  }
  return { name, problems };
}
