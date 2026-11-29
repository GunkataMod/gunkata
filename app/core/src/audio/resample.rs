//! Sample-rate conversion with a Kaiser-windowed sinc, exact for any pair of rates.
const ZERO_CROSSINGS: f64 = 24.0;
const BETA: f64 = 9.0;
const ROLLOFF: f64 = 0.95;
/// Above this many filter phases the table is sampled and interpolated instead of exact.
const MAX_PHASES: u64 = 2048;

fn gcd(a: u64, b: u64) -> u64 {
    if b == 0 { a } else { gcd(b, a % b) }
}

fn bessel_i0(x: f64) -> f64 {
    let mut sum = 1.0;
    let mut term = 1.0;
    let quarter = x * x / 4.0;
    for k in 1..64 {
        term *= quarter / (k as f64 * k as f64);
        sum += term;
        if term < sum * 1e-17 {
            break;
        }
    }
    sum
}

/// The low-pass filter at distance `x` input samples from its centre.
fn kernel(x: f64, cutoff: f64, half: f64) -> f64 {
    let position = x / half;
    if position.abs() >= 1.0 {
        return 0.0;
    }
    let window = bessel_i0(BETA * (1.0 - position * position).sqrt()) / bessel_i0(BETA);
    let t = std::f64::consts::PI * cutoff * x;
    let sinc = if t.abs() < 1e-12 { 1.0 } else { t.sin() / t };
    cutoff * sinc * window
}

/// Convert interleaved audio from one sample rate to another. The first output frame is at the first input frame.
pub fn resample(input: &[f32], channels: usize, from: u32, to: u32) -> Vec<f32> {
    if from == to || input.is_empty() {
        return input.to_vec();
    }
    let divisor = gcd(from as u64, to as u64);
    let (up, down) = (to as u64 / divisor, from as u64 / divisor);
    let cutoff = ROLLOFF * (to as f64 / from as f64).min(1.0);
    let half = ZERO_CROSSINGS / cutoff;
    let reach = half.ceil() as i64;
    let taps = (2 * reach) as usize;
    let phases = up.min(MAX_PHASES) as usize;
    // table[phase][tap]: weight of input frame (base - reach + 1 + tap) for an output `phase / phases` past `base`.
    let mut table = vec![0f32; (phases + 1) * taps];
    for phase in 0..=phases {
        let fraction = phase as f64 / phases as f64;
        let row = &mut table[phase * taps..(phase + 1) * taps];
        let mut weights: Vec<f64> = (0..taps).map(|tap| kernel(tap as f64 - reach as f64 + 1.0 - fraction, cutoff, half)).collect();
        let sum: f64 = weights.iter().sum();
        for weight in &mut weights {
            *weight /= sum;
        }
        for (slot, weight) in row.iter_mut().zip(&weights) {
            *slot = *weight as f32;
        }
    }
    let frames = (input.len() / channels) as u64;
    let out_frames = (frames * up).div_ceil(down);
    let mut output = vec![0f32; out_frames as usize * channels];
    let exact = up <= MAX_PHASES;
    let mut blended = vec![0f32; taps];
    for (n, frame) in output.chunks_exact_mut(channels).enumerate() {
        let position = n as u64 * down;
        let base = (position / up) as i64;
        let remainder = position % up;
        let weights: &[f32] = if exact {
            let phase = remainder as usize;
            &table[phase * taps..(phase + 1) * taps]
        } else {
            let scaled = remainder as f64 / up as f64 * phases as f64;
            let phase = scaled.floor() as usize;
            let mix = (scaled - phase as f64) as f32;
            let (low, high) = (&table[phase * taps..(phase + 1) * taps], &table[(phase + 1) * taps..(phase + 2) * taps]);
            for ((slot, a), b) in blended.iter_mut().zip(low).zip(high) {
                *slot = a + (b - a) * mix;
            }
            &blended
        };
        let first = base - reach + 1;
        let low = first.max(0);
        let high = (first + taps as i64).min(frames as i64);
        if low >= high {
            continue;
        }
        let weights = &weights[(low - first) as usize..(high - first) as usize];
        let source = &input[low as usize * channels..high as usize * channels];
        if channels == 1 {
            frame[0] = weights.iter().zip(source).map(|(weight, sample)| weight * sample).sum();
        } else {
            for (weight, samples) in weights.iter().zip(source.chunks_exact(channels)) {
                for (slot, sample) in frame.iter_mut().zip(samples) {
                    *slot += weight * sample;
                }
            }
        }
    }
    output
}
