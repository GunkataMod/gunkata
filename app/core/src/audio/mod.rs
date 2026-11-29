//! Matching the player's audio to a shared level and building the playable ZIP, without Python or ffmpeg.
//!
//! This is a port of `tools/share_level.py` (`install` and `check`). The fingerprint is the same
//! definition, version 1, so a manifest written by the Python tool validates here and the other way round.
pub mod decode;
pub mod fingerprint;
pub mod levelzip;
pub mod resample;
pub mod share;
pub mod vorbis;
