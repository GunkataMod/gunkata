//! Ogg Vorbis out (libvorbis with the aoTuV tuning, compiled into the app) and the little of Ogg read back.
use crate::error::{err, Result};
use std::num::{NonZeroU32, NonZeroU8};
use std::sync::atomic::{AtomicBool, Ordering};
use vorbis_rs::{VorbisBitrateManagementStrategy, VorbisEncoderBuilder};

pub const ENCODER: &str = "libvorbis (aoTuV), built in";
/// The same setting as `-q:a 6`, about 190 kbit/s for stereo.
const QUALITY: f32 = 0.6;
/// Fixed, so the same audio always encodes to the same bytes.
const STREAM_SERIAL: i32 = 0x5748_4654;
const BLOCK_FRAMES: usize = 4096;

fn failed(reason: impl std::fmt::Display) -> crate::error::AppError {
    err("encode_failed", format!("Could not write Ogg Vorbis ({reason})."), "")
}

/// Encode interleaved samples to one Ogg Vorbis stream. Samples are clipped to -1..1.
pub fn encode(samples: &[f32], channels: usize, rate: u32, cancel: Option<&AtomicBool>) -> Result<Vec<u8>> {
    encode_at(samples, channels, rate, QUALITY, cancel)
}

/// As `encode`, at another quality setting (0.4 is about 128 kbit/s for stereo).
pub fn encode_at(samples: &[f32], channels: usize, rate: u32, quality: f32, cancel: Option<&AtomicBool>) -> Result<Vec<u8>> {
    let rate = NonZeroU32::new(rate).ok_or_else(|| failed("the sample rate is zero"))?;
    let channel_count = NonZeroU8::new(channels as u8).ok_or_else(|| failed("no channels"))?;
    let mut builder = VorbisEncoderBuilder::new_with_serial(rate, channel_count, Vec::new(), STREAM_SERIAL);
    builder.bitrate_management_strategy(VorbisBitrateManagementStrategy::QualityVbr { target_quality: quality });
    let mut encoder = builder.build().map_err(failed)?;
    let mut planar: Vec<Vec<f32>> = vec![Vec::with_capacity(BLOCK_FRAMES); channels];
    for block in samples.chunks(BLOCK_FRAMES * channels) {
        if cancel.is_some_and(|flag| flag.load(Ordering::SeqCst)) {
            return Err(err("cancelled", "Cancelled.", ""));
        }
        for channel in &mut planar {
            channel.clear();
        }
        for frame in block.chunks_exact(channels) {
            for (channel, sample) in planar.iter_mut().zip(frame) {
                channel.push(sample.clamp(-1.0, 1.0));
            }
        }
        encoder.encode_audio_block(&planar).map_err(failed)?;
    }
    encoder.finish().map_err(failed)
}

#[derive(Debug, Clone, Copy, PartialEq)]
pub struct OggInfo {
    pub seconds: f64,
    pub rate: u32,
    pub channels: u8,
    /// The last granule position: the number of sample frames in the stream.
    pub frames: i64,
}

/// Length, sample rate and channels of one Ogg Vorbis stream, read from its page headers.
pub fn ogg_info(data: &[u8]) -> Result<OggInfo> {
    let not_vorbis = |text: &str| err("not_vorbis", text, "");
    let mut found: Option<(u32, u8)> = None;
    let mut last: i64 = -1;
    let mut offset = 0;
    while offset + 27 <= data.len() && &data[offset..offset + 4] == b"OggS" {
        let granule = i64::from_le_bytes(data[offset + 6..offset + 14].try_into().expect("eight bytes"));
        let segments = data[offset + 26] as usize;
        let payload = offset + 27 + segments;
        if payload > data.len() {
            break;
        }
        let end = payload + data[offset + 27..payload].iter().map(|&size| size as usize).sum::<usize>();
        if found.is_none() {
            if data.get(payload..payload + 7) != Some(b"\x01vorbis") || payload + 16 > data.len() {
                return Err(not_vorbis("The level audio is not Ogg Vorbis."));
            }
            found = Some((u32::from_le_bytes(data[payload + 12..payload + 16].try_into().expect("four bytes")), data[payload + 11]));
        }
        if granule >= 0 {
            last = last.max(granule);
        }
        offset = end;
    }
    match found {
        Some((rate, channels)) if rate > 0 && last > 0 => Ok(OggInfo { seconds: last as f64 / rate as f64, rate, channels, frames: last }),
        _ => Err(not_vorbis("The level audio is not a complete Ogg Vorbis stream.")),
    }
}
