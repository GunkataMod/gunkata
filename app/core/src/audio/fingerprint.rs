//! The song fingerprint of the sharing format, version 1, and the comparison of a recording with it.
//!
//! Every number here mirrors `tools/share_level.py`. Changing one changes every fingerprint.
use crate::error::{err, Result};
use base64::Engine;
use rustfft::num_complex::Complex;
use rustfft::FftPlanner;
use serde::{Deserialize, Serialize};
use std::io::{Read, Write};

pub const FINGERPRINT_VERSION: u64 = 1;
pub const SR: u32 = 12000;
pub const HOP: usize = 120;
pub const WINDOW: usize = 960;
pub const FRAME_RATE: f64 = SR as f64 / HOP as f64;
pub const BAND_EDGES_HZ: [u32; 13] = [80, 125, 190, 280, 400, 570, 800, 1120, 1560, 2160, 2950, 3900, 5000];
pub const BANDS: usize = BAND_EDGES_HZ.len() - 1;
pub const FLOOR_DB: f32 = -60.0;
pub const COARSE_SECONDS: f64 = 1.0;

pub const MIN_ONSET_SCORE: f64 = 0.35;
pub const MIN_BAND_SCORE: f64 = 0.60;
pub const MAX_SEARCH_SECONDS: f64 = 60.0;

/// Per-frame band levels in dB, `frames` rows of `BANDS` values.
pub struct Levels {
    pub frames: usize,
    pub values: Vec<f32>,
}

impl Levels {
    fn row(&self, frame: usize) -> &[f32] {
        &self.values[frame * BANDS..(frame + 1) * BANDS]
    }
}

/// The fingerprint as the manifest stores it.
#[derive(Debug, Clone, Serialize, Deserialize, PartialEq)]
pub struct Fingerprint {
    pub version: u64,
    pub sample_rate: u32,
    pub hop: usize,
    pub window: usize,
    pub band_edges_hz: Vec<u32>,
    pub floor_db: f64,
    pub first_onset_seconds: f64,
    pub onset_frames: usize,
    pub onset_envelope: String,
    pub band_rows: usize,
    pub band_table: String,
}

/// Round to the nearest integer, halves to the even one, as numpy and Python do.
fn round_even(value: f64) -> f64 {
    value.round_ties_even()
}

pub fn round_to(value: f64, digits: i32) -> f64 {
    let scale = 10f64.powi(digits);
    round_even(value * scale) / scale
}

/// Per-frame level in dB of twelve bands, relative to the recording's own RMS. `mono` is at `SR`.
pub fn band_levels(mono: &[f32]) -> Result<Levels> {
    if mono.len() < WINDOW * 4 {
        return Err(err("too_short", "The audio is too short to fingerprint.", ""));
    }
    let rms = (mono.iter().map(|&sample| sample as f64 * sample as f64).sum::<f64>() / mono.len() as f64).sqrt();
    if rms < 1e-6 {
        return Err(err("silent_audio", "The audio is silent.", ""));
    }
    let rms = rms as f32;
    let frames = 1 + (mono.len() - WINDOW) / HOP;
    let window: Vec<f32> = (0..WINDOW)
        .map(|n| (0.5 - 0.5 * (2.0 * std::f64::consts::PI * n as f64 / (WINDOW - 1) as f64).cos()) as f32).collect();
    let bin_hz = SR as f64 / WINDOW as f64;
    let bins: Vec<(usize, usize)> = BAND_EDGES_HZ.windows(2).map(|edge| {
        let inside = |k: &usize| *k as f64 * bin_hz >= edge[0] as f64 && (*k as f64 * bin_hz) < edge[1] as f64;
        let first = (0..=WINDOW / 2).find(inside).unwrap_or(0);
        let count = (first..=WINDOW / 2).take_while(inside).count();
        (first, first + count)
    }).collect();
    let fft = FftPlanner::<f64>::new().plan_fft_forward(WINDOW);
    let mut scratch = vec![Complex::new(0.0, 0.0); fft.get_inplace_scratch_len()];
    let mut block = vec![Complex::new(0.0, 0.0); WINDOW];
    let floor = 10f32.powf(FLOOR_DB / 10.0);
    let scale = (WINDOW * WINDOW) as f64 / 4.0;
    let mut values = vec![0f32; frames * BANDS];
    for frame in 0..frames {
        let source = &mono[frame * HOP..frame * HOP + WINDOW];
        for ((slot, sample), weight) in block.iter_mut().zip(source).zip(&window) {
            *slot = Complex::new(((sample / rms) * weight) as f64, 0.0);
        }
        fft.process_with_scratch(&mut block, &mut scratch);
        for (band, &(low, high)) in bins.iter().enumerate() {
            let power: f64 = block[low..high].iter().map(|bin| bin.norm_sqr() / scale).sum();
            values[frame * BANDS + band] = 10.0 * (power as f32).max(floor).log10();
        }
    }
    Ok(Levels { frames, values })
}

/// How much louder each band got since the previous frame, summed over bands.
pub fn onset_envelope(levels: &Levels) -> Vec<f32> {
    let mut rise = vec![0f32; levels.frames];
    for frame in 1..levels.frames {
        rise[frame] = levels.row(frame).iter().zip(levels.row(frame - 1)).map(|(now, before)| (now - before).max(0.0)).sum();
    }
    rise
}

/// numpy.percentile with linear interpolation.
fn percentile(values: &[f64], percent: f64) -> f64 {
    let mut sorted = values.to_vec();
    sorted.sort_by(|a, b| a.partial_cmp(b).unwrap_or(std::cmp::Ordering::Equal));
    let position = percent / 100.0 * (sorted.len() - 1) as f64;
    let low = position.floor() as usize;
    let high = (low + 1).min(sorted.len() - 1);
    sorted[low] + (sorted[high] - sorted[low]) * (position - low as f64)
}

/// Seconds to the middle of the first frame within 20 dB of the song's loud passages.
pub fn first_onset(levels: &Levels) -> f64 {
    let loudness: Vec<f64> = (0..levels.frames)
        .map(|frame| 10.0 * levels.row(frame).iter().map(|&level| 10f64.powf(level as f64 / 10.0)).sum::<f64>().log10()).collect();
    let threshold = percentile(&loudness, 95.0) - 20.0;
    let first = loudness.iter().position(|&value| value >= threshold).unwrap_or(0);
    round_to((first * HOP) as f64 / SR as f64 + (WINDOW / 2) as f64 / SR as f64, 3)
}

/// Mean band level per second from `start_frame`. Rows that reach outside the recording are silence and not "known".
pub fn coarse_table(levels: &Levels, start_frame: i64, rows: Option<usize>) -> (Vec<f32>, Vec<bool>) {
    let block = (COARSE_SECONDS * FRAME_RATE).round() as i64;
    let rows = rows.unwrap_or_else(|| ((levels.frames as i64 - start_frame) / block).max(0) as usize);
    let mut table = vec![FLOOR_DB; rows * BANDS];
    let mut known = vec![false; rows];
    for row in 0..rows {
        let low = start_frame + row as i64 * block;
        if low >= 0 && low + block <= levels.frames as i64 {
            for band in 0..BANDS {
                let sum: f64 = (low..low + block).map(|frame| levels.values[frame as usize * BANDS + band] as f64).sum();
                table[row * BANDS + band] = (sum / block as f64) as f32;
            }
            known[row] = true;
        }
    }
    (table, known)
}

fn pack(values: impl Iterator<Item = f64>, peak: f64) -> String {
    let bytes: Vec<u8> = values.map(|value| round_even(value / peak * 255.0).clamp(0.0, 255.0) as u8).collect();
    let mut encoder = flate2::write::ZlibEncoder::new(Vec::new(), flate2::Compression::best());
    encoder.write_all(&bytes).expect("writing to memory");
    base64::engine::general_purpose::STANDARD.encode(encoder.finish().expect("writing to memory"))
}

/// The byte table behind a packed field, as numbers 0..255.
pub fn unpack(text: &str) -> Result<Vec<f32>> {
    let damaged = || err("bad_input", "The level's fingerprint is damaged.", "Reload the library and try again.");
    let compressed = base64::engine::general_purpose::STANDARD.decode(text.trim()).map_err(|_| damaged())?;
    let mut bytes = Vec::new();
    flate2::read::ZlibDecoder::new(&compressed[..]).take(64 << 20).read_to_end(&mut bytes).map_err(|_| damaged())?;
    Ok(bytes.into_iter().map(f32::from).collect())
}

/// The manifest's description of a recording. `mono` is at `SR`.
pub fn fingerprint(mono: &[f32]) -> Result<Fingerprint> {
    let levels = band_levels(mono)?;
    let onsets = onset_envelope(&levels);
    let as_f64: Vec<f64> = onsets.iter().map(|&value| value as f64).collect();
    let mut peak = percentile(&as_f64, 99.9);
    if peak == 0.0 {
        peak = 1.0;
    }
    let (table, _) = coarse_table(&levels, 0, None);
    Ok(Fingerprint {
        version: FINGERPRINT_VERSION, sample_rate: SR, hop: HOP, window: WINDOW, band_edges_hz: BAND_EDGES_HZ.to_vec(),
        floor_db: FLOOR_DB as f64, first_onset_seconds: first_onset(&levels), onset_frames: onsets.len(),
        onset_envelope: pack(as_f64.into_iter(), peak), band_rows: table.len() / BANDS,
        band_table: pack(table.iter().map(|&value| (value - FLOOR_DB) as f64), -FLOOR_DB as f64),
    })
}

/// Where `candidate` best lines up with `reference`: (seconds, score). Positive seconds mean the same
/// sound happens later in the candidate.
pub fn estimate_offset(reference: &[f32], candidate: &[f32]) -> (f64, f64) {
    let centred = |values: &[f32]| -> Vec<f64> {
        let mean = values.iter().map(|&value| value as f64).sum::<f64>() / values.len().max(1) as f64;
        values.iter().map(|&value| value as f64 - mean).collect()
    };
    let (a, b) = (centred(reference), centred(candidate));
    let size = (a.len() + b.len()).next_power_of_two();
    let mut planner = FftPlanner::<f64>::new();
    let spectrum = |values: &[f64], planner: &mut FftPlanner<f64>| {
        let mut buffer: Vec<Complex<f64>> = values.iter().map(|&value| Complex::new(value, 0.0)).collect();
        buffer.resize(size, Complex::new(0.0, 0.0));
        planner.plan_fft_forward(size).process(&mut buffer);
        buffer
    };
    let (fa, fb) = (spectrum(&a, &mut planner), spectrum(&b, &mut planner));
    let mut product: Vec<Complex<f64>> = fa.iter().zip(&fb).map(|(x, y)| x.conj() * y).collect();
    planner.plan_fft_inverse(size).process(&mut product);
    let reach = ((MAX_SEARCH_SECONDS * FRAME_RATE) as i64).min(a.len().max(b.len()) as i64 - 1);
    let values: Vec<f64> = (-reach..=reach).map(|lag| product[lag.rem_euclid(size as i64) as usize].re / size as f64).collect();
    let mut best = 0;
    for (index, value) in values.iter().enumerate() {
        if *value > values[best] {
            best = index;
        }
    }
    let lag = best as i64 - reach;
    // Score over the part the two actually share, so a lead-in does not lower it.
    let low = (-lag).max(0);
    let high = (a.len() as i64).min(b.len() as i64 - lag);
    if ((high - low) as f64) < FRAME_RATE * 5.0 {
        return (lag as f64 / FRAME_RATE, 0.0);
    }
    let x = &a[low as usize..high as usize];
    let y = &b[(low + lag) as usize..(high + lag) as usize];
    let score = correlation(x.iter().copied(), y.iter().copied(), x.len());
    let mut fine = 0.0;
    if best > 0 && best < values.len() - 1 {
        let (left, mid, right) = (values[best - 1], values[best], values[best + 1]);
        let curve = left - 2.0 * mid + right;
        if curve < 0.0 {
            fine = (0.5 * (left - right) / curve).clamp(-0.5, 0.5);
        }
    }
    ((lag as f64 + fine) / FRAME_RATE, score)
}

/// Correlation of two sequences after removing each one's mean.
fn correlation(x: impl Iterator<Item = f64> + Clone, y: impl Iterator<Item = f64> + Clone, count: usize) -> f64 {
    if count == 0 {
        return 0.0;
    }
    let mean_x = x.clone().sum::<f64>() / count as f64;
    let mean_y = y.clone().sum::<f64>() / count as f64;
    let (mut xy, mut xx, mut yy) = (0.0, 0.0, 0.0);
    for (p, q) in x.zip(y) {
        let (p, q) = (p - mean_x, q - mean_y);
        xy += p * q;
        xx += p * p;
        yy += q * q;
    }
    let denominator = (xx * yy).sqrt();
    if denominator > 0.0 { xy / denominator } else { 0.0 }
}

/// Correlation of the per-second band tables once the candidate is shifted by the offset.
/// `reference` is in dB above the floor, `rows` rows of `BANDS`.
pub fn band_score(reference: &[f32], rows: usize, levels: &Levels, offset_seconds: f64) -> f64 {
    let start = round_even(offset_seconds * FRAME_RATE) as i64;
    let (table, known) = coarse_table(levels, start, Some(rows));
    let used: Vec<usize> = (0..rows).filter(|&row| known[row]).collect();
    if used.len() < 10 {
        return 0.0;
    }
    // The fingerprint is stored in 8 bits; quantise the candidate the same way.
    let step = (-FLOOR_DB / 255.0) as f64;
    let (mut xy, mut xx, mut yy) = (0.0, 0.0, 0.0);
    // Per band, so the shape every song shares (more bass than treble) cancels.
    for band in 0..BANDS {
        let x: Vec<f64> = used.iter().map(|&row| reference[row * BANDS + band] as f64).collect();
        let y: Vec<f64> = used.iter().map(|&row| round_even((table[row * BANDS + band] - FLOOR_DB) as f64 / step) * step).collect();
        let mean_x = x.iter().sum::<f64>() / x.len() as f64;
        let mean_y = y.iter().sum::<f64>() / y.len() as f64;
        for (p, q) in x.iter().zip(&y) {
            let (p, q) = (p - mean_x, q - mean_y);
            xy += p * q;
            xx += p * p;
            yy += q * q;
        }
    }
    let denominator = (xx * yy).sqrt();
    if denominator > 0.0 { xy / denominator } else { 0.0 }
}

#[derive(Debug, Clone, PartialEq)]
pub struct Comparison {
    pub offset_seconds: f64,
    pub onset_score: f64,
    pub band_score: f64,
    pub first_onset_seconds: f64,
    pub matches: bool,
}

/// Compare a manifest fingerprint with a recording decoded to mono at `SR`.
pub fn compare(stored: &serde_json::Value, mono: &[f32]) -> Result<Comparison> {
    let edges: Vec<u64> = stored["band_edges_hz"].as_array().map(|edges| edges.iter().filter_map(|edge| edge.as_u64()).collect()).unwrap_or_default();
    if stored["version"].as_u64() != Some(FINGERPRINT_VERSION) || stored["sample_rate"].as_u64() != Some(SR as u64)
        || stored["hop"].as_u64() != Some(HOP as u64) || edges != BAND_EDGES_HZ.iter().map(|&edge| edge as u64).collect::<Vec<_>>() {
        return Err(err("unsupported_fingerprint", "This level was packed with a different fingerprint version. Update share_level.py (or the app) and try again.", ""));
    }
    let levels = band_levels(mono)?;
    let reference_onsets = unpack(stored["onset_envelope"].as_str().unwrap_or(""))?;
    let rows = stored["band_rows"].as_u64().unwrap_or(0) as usize;
    let step = -FLOOR_DB / 255.0;
    let reference_table: Vec<f32> = unpack(stored["band_table"].as_str().unwrap_or(""))?.into_iter().map(|value| value * step).collect();
    if reference_onsets.is_empty() || reference_table.len() != rows * BANDS {
        return Err(err("bad_input", "The level's fingerprint is damaged.", "Reload the library and try again."));
    }
    let (offset, onset_score) = estimate_offset(&reference_onsets, &onset_envelope(&levels));
    let bands = band_score(&reference_table, rows, &levels, offset);
    Ok(Comparison {
        offset_seconds: round_to(offset, 4), onset_score: round_to(onset_score, 3), band_score: round_to(bands, 3),
        first_onset_seconds: first_onset(&levels), matches: onset_score >= MIN_ONSET_SCORE && bands >= MIN_BAND_SCORE,
    })
}
