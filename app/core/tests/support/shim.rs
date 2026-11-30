//! A stand-in launcher for the tests (tests/backend.rs). It is never part of the app.
//!
//! The tests need small programs that stand in for adb, the mod-kit helper, the share helper and yt-dlp: each
//! sets a few variables and runs a Python file with the arguments it was given. On macOS and Linux that is a
//! three-line shell script. Windows runs no shell scripts, so there the tests copy this program and append what
//! it should do to the copy, as JSON followed by the JSON's length (8 bytes, little endian) and `GKSHIM01`:
//!
//! ```text
//! {"run": ["python", "C:\\...\\fake_adb.py"],        the program and its first arguments; this one's own follow
//!  "env": {"FAKE_ADB_HOME": "C:\\..."},              variables to set
//!  "env_files": {"NAME": ["C:\\...\\file", "x"]}}    variables read from a file when it is run ("x" when there is none)
//! {"print": "one line"}                              or: print this and leave
//! ```
//!
//! One file, so a test can serve it as a download and run the copy that arrives. `GUNKATA_TEST_SHIM=1` makes
//! the tests use it on macOS and Linux too.
use std::io::{Read, Seek, SeekFrom};
use std::process::Command;

const MAGIC: &[u8; 8] = b"GKSHIM01";

fn spec() -> Result<serde_json::Value, String> {
    let path = std::env::current_exe().map_err(|error| format!("no path to itself: {error}"))?;
    let mut file = std::fs::File::open(&path).map_err(|error| format!("{}: {error}", path.display()))?;
    let mut tail = [0u8; 16];
    file.seek(SeekFrom::End(-16)).and_then(|_| file.read_exact(&mut tail)).map_err(|error| error.to_string())?;
    if &tail[8..] != MAGIC {
        return Err(format!("{} has nothing appended to it", path.display()));
    }
    let length = u64::from_le_bytes(tail[..8].try_into().expect("8 bytes"));
    let mut text = vec![0u8; length as usize];
    file.seek(SeekFrom::End(-16 - length as i64)).and_then(|_| file.read_exact(&mut text)).map_err(|error| error.to_string())?;
    serde_json::from_slice(&text).map_err(|error| error.to_string())
}

fn main() {
    let spec = spec().unwrap_or_else(|error| {
        eprintln!("test shim: {error}");
        std::process::exit(126)
    });
    if let Some(text) = spec["print"].as_str() {
        println!("{text}");
        return;
    }
    let run: Vec<&str> = spec["run"].as_array().map(|parts| parts.iter().filter_map(|part| part.as_str()).collect()).unwrap_or_default();
    let Some((program, first)) = run.split_first() else {
        eprintln!("test shim: nothing to run");
        std::process::exit(126)
    };
    let mut command = Command::new(program);
    command.args(first).args(std::env::args_os().skip(1));
    for (name, value) in spec["env"].as_object().into_iter().flatten() {
        command.env(name, value.as_str().unwrap_or_default());
    }
    for (name, entry) in spec["env_files"].as_object().into_iter().flatten() {
        let read = std::fs::read_to_string(entry[0].as_str().unwrap_or_default()).ok().map(|text| text.trim_end_matches(['\r', '\n']).to_string());
        command.env(name, read.unwrap_or_else(|| entry[1].as_str().unwrap_or_default().to_string()));
    }
    #[cfg(unix)]
    {
        use std::os::unix::process::CommandExt;
        eprintln!("test shim: could not start {program}: {}", command.exec());
        std::process::exit(127)
    }
    #[cfg(not(unix))]
    match command.status() {
        Ok(status) => std::process::exit(status.code().unwrap_or(1)),
        Err(error) => {
            eprintln!("test shim: could not start {program}: {error}");
            std::process::exit(127)
        }
    }
}
