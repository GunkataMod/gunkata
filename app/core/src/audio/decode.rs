//! Reading the player's audio file: mp3, flac, wav, ogg vorbis, m4a (aac or alac), with pure-Rust decoders.
use crate::error::{err, Result};
use std::path::Path;
use symphonia::core::audio::SampleBuffer;
use symphonia::core::codecs::{DecoderOptions, CODEC_TYPE_NULL};
use symphonia::core::errors::Error;
use symphonia::core::formats::FormatOptions;
use symphonia::core::io::MediaSourceStream;
use symphonia::core::meta::MetadataOptions;
use symphonia::core::probe::Hint;

/// Decoded audio at the file's own sample rate, interleaved.
pub struct Decoded {
    pub rate: u32,
    pub channels: usize,
    pub samples: Vec<f32>,
}

impl Decoded {
    pub fn frames(&self) -> usize {
        self.samples.len() / self.channels.max(1)
    }

    /// The mean of the channels.
    pub fn mono(&self) -> Vec<f32> {
        if self.channels == 1 {
            return self.samples.clone();
        }
        let scale = 1.0 / self.channels as f32;
        self.samples.chunks_exact(self.channels).map(|frame| frame.iter().sum::<f32>() * scale).collect()
    }

    /// Two channels, interleaved: mono is doubled, anything wider keeps its first two channels.
    pub fn stereo(&self) -> Vec<f32> {
        match self.channels {
            1 => self.samples.iter().flat_map(|&sample| [sample, sample]).collect(),
            2 => self.samples.clone(),
            _ => self.samples.chunks_exact(self.channels).flat_map(|frame| [frame[0], frame[1]]).collect(),
        }
    }
}

fn unreadable(path: &Path, reason: impl std::fmt::Display) -> crate::error::AppError {
    let name = path.file_name().map(|name| name.to_string_lossy().to_string()).unwrap_or_default();
    err("unreadable_audio", format!("Could not read {name}: {reason}"),
        "Pick an mp3, ogg, flac, wav or m4a file without copy protection.")
}

/// Decode the first audio track of a file.
pub fn decode_file(path: &Path) -> Result<Decoded> {
    let file = std::fs::File::open(path).map_err(|error| unreadable(path, error))?;
    let stream = MediaSourceStream::new(Box::new(file), Default::default());
    let mut hint = Hint::new();
    if let Some(extension) = path.extension().and_then(|extension| extension.to_str()) {
        hint.with_extension(&extension.to_lowercase());
    }
    let options = FormatOptions { enable_gapless: true, ..Default::default() };
    let probed = symphonia::default::get_probe().format(&hint, stream, &options, &MetadataOptions::default())
        .map_err(|_| unreadable(path, "it is not an audio format this app reads"))?;
    let mut format = probed.format;
    let track = format.tracks().iter().find(|track| track.codec_params.codec != CODEC_TYPE_NULL)
        .ok_or_else(|| unreadable(path, "no audio stream"))?;
    let track_id = track.id;
    let mut decoder = symphonia::default::get_codecs().make(&track.codec_params, &DecoderOptions::default())
        .map_err(|_| unreadable(path, "its audio codec is not supported"))?;
    let mut rate = track.codec_params.sample_rate.unwrap_or(0);
    let mut channels = track.codec_params.channels.map(|channels| channels.count()).unwrap_or(0);
    let mut samples: Vec<f32> = Vec::new();
    let mut buffer: Option<SampleBuffer<f32>> = None;
    loop {
        let packet = match format.next_packet() {
            Ok(packet) => packet,
            Err(Error::IoError(_)) | Err(Error::ResetRequired) => break,
            Err(error) => {
                if samples.is_empty() {
                    return Err(unreadable(path, error));
                }
                break;
            }
        };
        if packet.track_id() != track_id {
            continue;
        }
        match decoder.decode(&packet) {
            Ok(decoded) => {
                let spec = *decoded.spec();
                if samples.is_empty() {
                    rate = spec.rate;
                    channels = spec.channels.count();
                } else if spec.rate != rate || spec.channels.count() != channels {
                    return Err(unreadable(path, "its sample rate or channel count changes part way through"));
                }
                if buffer.as_ref().map_or(true, |buffer| buffer.capacity() < decoded.capacity() * channels) {
                    buffer = Some(SampleBuffer::<f32>::new(decoded.capacity() as u64, spec));
                }
                let buffer = buffer.as_mut().expect("just made");
                buffer.copy_interleaved_ref(decoded);
                samples.extend_from_slice(buffer.samples());
            }
            // A damaged packet: skip it, as players do.
            Err(Error::DecodeError(_)) => continue,
            Err(Error::IoError(_)) => break,
            Err(error) => return Err(unreadable(path, error)),
        }
    }
    if samples.is_empty() || rate == 0 || channels == 0 {
        return Err(unreadable(path, "no audio stream"));
    }
    Ok(Decoded { rate, channels, samples })
}
