//! Just enough ZIP to rebuild a level: read every entry as stored, write them back with one changed or added.
//!
//! Entries that are not touched keep their compressed bytes, so nothing in them can change. Timestamps
//! are fixed, so the same inputs always give the same file.
use crate::error::{err, Result};
use std::io::{Read, Write};

#[derive(Debug, Clone)]
pub struct Entry {
    pub name: String,
    /// 0 stored, 8 deflate.
    pub method: u16,
    pub flags: u16,
    pub crc32: u32,
    pub uncompressed_size: u32,
    /// The entry's bytes exactly as the archive holds them.
    pub raw: Vec<u8>,
    /// The central directory's external attributes (the Unix file type and mode in the high 16 bits). Read, never written.
    pub external: u32,
}

fn bad(what: &str) -> crate::error::AppError {
    err("bad_input", format!("The level ZIP could not be read: {what}."), "Reload the library and try again.")
}

fn u16_at(data: &[u8], at: usize) -> Result<u16> {
    data.get(at..at + 2).map(|bytes| u16::from_le_bytes([bytes[0], bytes[1]])).ok_or_else(|| bad("it is cut short"))
}

fn u32_at(data: &[u8], at: usize) -> Result<u32> {
    data.get(at..at + 4).map(|bytes| u32::from_le_bytes([bytes[0], bytes[1], bytes[2], bytes[3]])).ok_or_else(|| bad("it is cut short"))
}

fn end_record(data: &[u8]) -> Result<usize> {
    let floor = data.len().saturating_sub(22 + 65535);
    (floor..=data.len().saturating_sub(22)).rev().find(|&at| data[at..].starts_with(b"PK\x05\x06"))
        .ok_or_else(|| bad("it is not a ZIP"))
}

/// How many entries the archive's directory says it holds, read without copying any of them.
pub fn count(data: &[u8]) -> Result<usize> {
    Ok(u16_at(data, end_record(data)? + 10)? as usize)
}

/// Every entry of an archive, in central-directory order. Entries may not share bytes: together they can never be
/// more than the archive itself, so a directory that names the same bytes many times is refused before it is copied.
pub fn read(data: &[u8]) -> Result<Vec<Entry>> {
    let end = end_record(data)?;
    let count = u16_at(data, end + 10)? as usize;
    let mut at = u32_at(data, end + 16)? as usize;
    if count == 0xFFFF || at == 0xFFFF_FFFF {
        return Err(bad("ZIP64 archives are not supported"));
    }
    let mut entries = Vec::with_capacity(count);
    let mut total: usize = 0;
    for _ in 0..count {
        if u32_at(data, at)? != 0x0201_4b50 {
            return Err(bad("its directory is damaged"));
        }
        let flags = u16_at(data, at + 8)?;
        let method = u16_at(data, at + 10)?;
        let crc32 = u32_at(data, at + 16)?;
        let compressed = u32_at(data, at + 20)? as usize;
        let uncompressed_size = u32_at(data, at + 24)?;
        let (name_len, extra_len, comment_len) = (u16_at(data, at + 28)? as usize, u16_at(data, at + 30)? as usize, u16_at(data, at + 32)? as usize);
        let external = u32_at(data, at + 38)?;
        let local = u32_at(data, at + 42)? as usize;
        let name = data.get(at + 46..at + 46 + name_len).ok_or_else(|| bad("it is cut short"))?;
        let name = String::from_utf8(name.to_vec()).map_err(|_| bad("an entry name is not UTF-8"))?;
        if flags & 1 != 0 || (method != 0 && method != 8) {
            return Err(bad("an entry is encrypted or uses an unusual compression"));
        }
        if u32_at(data, local)? != 0x0403_4b50 {
            return Err(bad("an entry is damaged"));
        }
        let start = local + 30 + u16_at(data, local + 26)? as usize + u16_at(data, local + 28)? as usize;
        total = total.saturating_add(compressed);
        if total > data.len() {
            return Err(bad("its entries overlap"));
        }
        let raw = data.get(start..start + compressed).ok_or_else(|| bad("it is cut short"))?.to_vec();
        entries.push(Entry { name, method, flags, crc32, uncompressed_size, raw, external });
        at += 46 + name_len + extra_len + comment_len;
    }
    Ok(entries)
}

impl Entry {
    /// A new entry holding `content`, stored or deflated.
    pub fn new(name: &str, content: &[u8], method: u16) -> Entry {
        let raw = if method == 8 {
            let mut encoder = flate2::write::DeflateEncoder::new(Vec::new(), flate2::Compression::default());
            encoder.write_all(content).expect("writing to memory");
            encoder.finish().expect("writing to memory")
        } else {
            content.to_vec()
        };
        let flags = if name.is_ascii() { 0 } else { 0x800 };
        Entry { name: name.to_string(), method: if method == 8 { 8 } else { 0 }, flags, crc32: crc32(content), uncompressed_size: content.len() as u32, raw, external: 0 }
    }

    /// The entry's content, checked against its CRC.
    pub fn content(&self) -> Result<Vec<u8>> {
        // Never more than the entry says it holds (and one byte to tell): a small entry cannot unpack into a large one.
        let content = if self.method == 8 {
            let mut out = Vec::with_capacity((self.uncompressed_size as usize).min(1 << 20));
            flate2::read::DeflateDecoder::new(&self.raw[..]).take(self.uncompressed_size as u64 + 1).read_to_end(&mut out).map_err(|_| bad("an entry is damaged"))?;
            out
        } else {
            self.raw.clone()
        };
        if content.len() as u64 > self.uncompressed_size as u64 {
            return Err(bad("an entry is larger than it says"));
        }
        if crc32(&content) != self.crc32 {
            return Err(bad("an entry fails its checksum"));
        }
        Ok(content)
    }
}

pub fn crc32(data: &[u8]) -> u32 {
    let mut crc = flate2::Crc::new();
    crc.update(data);
    crc.sum()
}

/// An archive of these entries, in this order.
pub fn write(entries: &[Entry]) -> Vec<u8> {
    const DOS_DATE: u16 = 0x0021; // 1980-01-01, the date Python's zipfile gives an entry without one
    let mut out = Vec::new();
    let mut directory = Vec::new();
    for entry in entries {
        let offset = out.len() as u32;
        let flags = entry.flags & 0x0806; // keep the UTF-8 name bit and the deflate level bits; sizes are in the header
        let mut fixed = Vec::new();
        fixed.extend(20u16.to_le_bytes());
        fixed.extend(flags.to_le_bytes());
        fixed.extend(entry.method.to_le_bytes());
        fixed.extend(0u16.to_le_bytes());
        fixed.extend(DOS_DATE.to_le_bytes());
        fixed.extend(entry.crc32.to_le_bytes());
        fixed.extend((entry.raw.len() as u32).to_le_bytes());
        fixed.extend(entry.uncompressed_size.to_le_bytes());
        fixed.extend((entry.name.len() as u16).to_le_bytes());
        fixed.extend(0u16.to_le_bytes());
        out.extend(0x0403_4b50u32.to_le_bytes());
        out.extend(&fixed);
        out.extend(entry.name.as_bytes());
        out.extend(&entry.raw);
        directory.extend(0x0201_4b50u32.to_le_bytes());
        directory.extend((20u16 | 3 << 8).to_le_bytes());
        directory.extend(&fixed);
        directory.extend([0u8; 2 + 2 + 2 + 4]); // comment length, disk, internal and external attributes
        directory.extend(offset.to_le_bytes());
        directory.extend(entry.name.as_bytes());
    }
    let start = out.len() as u32;
    out.extend(&directory);
    out.extend(0x0605_4b50u32.to_le_bytes());
    out.extend([0u8; 4]);
    out.extend((entries.len() as u16).to_le_bytes());
    out.extend((entries.len() as u16).to_le_bytes());
    out.extend((directory.len() as u32).to_le_bytes());
    out.extend(start.to_le_bytes());
    out.extend(0u16.to_le_bytes());
    out
}
