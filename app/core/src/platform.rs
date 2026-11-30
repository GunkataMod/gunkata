//! Everything that differs between macOS, Windows and Linux lives in this file.
use std::env;
use std::path::{Path, PathBuf};
use std::process::Command;

/// Where the home folder is named. Windows sets USERPROFILE; a HOME there comes from some other program
/// (Git Bash, an editor) and may not even be a Windows path, so it is only the fallback.
pub const HOME_VARS: [&str; 2] = if cfg!(windows) { ["USERPROFILE", "HOME"] } else { ["HOME", "USERPROFILE"] };

pub fn home() -> Option<PathBuf> {
    HOME_VARS.iter().find_map(|name| env::var_os(name).filter(|value| !value.is_empty())).map(PathBuf::from)
}

/// `adb` on Unix, `adb.exe` on Windows.
pub fn exe(name: &str) -> String {
    if cfg!(windows) { format!("{name}.exe") } else { name.to_string() }
}

/// A command that does not flash a console window on Windows.
pub fn command(program: &Path) -> Command {
    #[allow(unused_mut)]
    let mut command = Command::new(program);
    #[cfg(windows)]
    {
        use std::os::windows::process::CommandExt;
        command.creation_flags(0x0800_0000); // CREATE_NO_WINDOW
    }
    command
}

/// Where the app keeps settings, downloads, the game-file backup and patcher output.
pub fn data_dir() -> PathBuf {
    if let Some(custom) = env::var_os("GUNKATA_APP_DATA") {
        return PathBuf::from(custom);
    }
    let home = home().unwrap_or_else(|| PathBuf::from("."));
    let (base, name, legacy) = if cfg!(target_os = "macos") {
        (home.join("Library/Application Support"), "Gunkata", "WhipFit")
    } else if cfg!(windows) {
        (env::var_os("APPDATA").map(PathBuf::from).unwrap_or(home), "Gunkata", "WhipFit")
    } else {
        (env::var_os("XDG_DATA_HOME").map(PathBuf::from).unwrap_or_else(|| home.join(".local/share")), "gunkata", "whipfit")
    };
    pick_data_dir(&base, name, legacy)
}

/// The person's Downloads folder, where the app writes the one file they have to find again (a submission).
/// `GUNKATA_DOWNLOADS` names another folder (tests).
pub fn downloads_dir() -> PathBuf {
    if let Some(custom) = env::var_os("GUNKATA_DOWNLOADS") {
        return PathBuf::from(custom);
    }
    #[cfg(windows)]
    if let Some(folder) = windows::downloads() {
        return folder;
    }
    home().unwrap_or_else(|| PathBuf::from(".")).join("Downloads")
}

/// Stop `child` and every process it started. On Windows a program made with PyInstaller as one file (yt-dlp.exe
/// is one) is two processes, a small one that unpacks and the real one it starts; ending only the first leaves the
/// second running, still downloading. `taskkill /T` ends the whole tree. Elsewhere the child is the program itself.
pub fn kill_tree(child: &mut std::process::Child) {
    #[cfg(windows)]
    {
        let system = env::var_os("SystemRoot").map(PathBuf::from).unwrap_or_else(|| PathBuf::from("C:\\Windows"));
        let _ = command(&system.join("System32").join("taskkill.exe")).args(["/PID", &child.id().to_string(), "/T", "/F"])
            .stdin(std::process::Stdio::null()).stdout(std::process::Stdio::null()).stderr(std::process::Stdio::null()).status();
    }
    let _ = child.kill();
}

#[cfg(windows)]
mod windows {
    use std::ffi::c_void;
    use std::os::windows::ffi::OsStringExt;
    use std::path::PathBuf;

    #[repr(C)]
    struct Guid(u32, u16, u16, [u8; 8]);

    /// FOLDERID_Downloads, {374DE290-123F-4565-9164-39C4925E467B}.
    const DOWNLOADS: Guid = Guid(0x374D_E290, 0x123F, 0x4565, [0x91, 0x64, 0x39, 0xC4, 0x92, 0x5E, 0x46, 0x7B]);

    #[link(name = "shell32")]
    extern "system" {
        fn SHGetKnownFolderPath(id: *const Guid, flags: u32, token: *mut c_void, path: *mut *mut u16) -> i32;
    }

    #[link(name = "ole32")]
    extern "system" {
        fn CoTaskMemFree(memory: *mut c_void);
    }

    /// The Downloads folder as Windows knows it: it can be moved (to another drive, say), and then it is not
    /// `%USERPROFILE%\Downloads`. None when Windows does not say.
    pub fn downloads() -> Option<PathBuf> {
        let mut text: *mut u16 = std::ptr::null_mut();
        // SAFETY: the call writes one pointer to a NUL-terminated wide string into `text`, which is read up to
        // its terminator and then freed with CoTaskMemFree, as its documentation asks, whether or not it succeeded.
        unsafe {
            let status = SHGetKnownFolderPath(&DOWNLOADS, 0, std::ptr::null_mut(), &mut text);
            let found = (status >= 0 && !text.is_null()).then(|| {
                let length = (0..).take_while(|&at| *text.add(at) != 0).count();
                PathBuf::from(std::ffi::OsString::from_wide(std::slice::from_raw_parts(text, length)))
            });
            CoTaskMemFree(text.cast());
            found.filter(|folder| folder.is_absolute())
        }
    }
}

/// The ending of the file "Submit a level" writes.
pub const SUBMISSION_SUFFIX: &str = ".gunkata-submission.zip";

/// Whether the app may show `path` in the file manager: anything inside its own data folder, and a
/// submission file in the Downloads folder. Nothing else.
pub fn may_reveal(path: &Path, data: &Path, downloads: &Path) -> bool {
    let folder = if path.is_dir() { path } else { path.parent().unwrap_or(Path::new("")) };
    if !folder.is_dir() {
        return false;
    }
    let submission = path.is_file() && folder == downloads
        && path.file_name().is_some_and(|name| name.to_string_lossy().ends_with(SUBMISSION_SUFFIX));
    folder.starts_with(data) || submission
}

/// The data folder under `base`: `name`, unless only the folder the app used under its former
/// name (`legacy`) exists. That one holds the saved original game file, so it stays in use where it is.
pub fn pick_data_dir(base: &Path, name: &str, legacy: &str) -> PathBuf {
    let (current, old) = (base.join(name), base.join(legacy));
    if !current.exists() && old.is_dir() { old } else { current }
}

/// Folders searched in addition to PATH. A desktop app started from the Dock or the Start
/// menu does not see the PATH a terminal has, so the usual install locations are listed.
fn common_dirs() -> Vec<PathBuf> {
    let mut dirs = Vec::new();
    let home = home();
    if cfg!(windows) {
        for (variable, tail) in [("LOCALAPPDATA", "Android\\Sdk\\platform-tools"), ("APPDATA", "SideQuest\\platform-tools"),
                                 ("USERPROFILE", "platform-tools"), ("USERPROFILE", "scoop\\shims"),
                                 ("ProgramData", "chocolatey\\bin"), ("LOCALAPPDATA", "Microsoft\\WinGet\\Links")] {
            if let Some(base) = env::var_os(variable) {
                dirs.push(PathBuf::from(base).join(tail));
            }
        }
        dirs.push(PathBuf::from("C:\\platform-tools"));
    } else {
        if let Some(home) = &home {
            if cfg!(target_os = "macos") {
                dirs.push(home.join("Library/Android/sdk/platform-tools"));
                dirs.push(home.join("Library/Application Support/SideQuest/platform-tools"));
            } else {
                dirs.push(home.join("Android/Sdk/platform-tools"));
                dirs.push(home.join(".config/SideQuest/platform-tools"));
            }
            dirs.push(home.join("platform-tools"));
            dirs.push(home.join(".local/bin"));
        }
        for fixed in ["/opt/homebrew/bin", "/usr/local/bin", "/usr/bin", "/bin", "/opt/local/bin"] {
            dirs.push(PathBuf::from(fixed));
        }
    }
    dirs
}

/// Every folder a tool may be in: the Android SDK variables, PATH, then the usual places.
pub fn search_dirs() -> Vec<PathBuf> {
    let mut dirs: Vec<PathBuf> = Vec::new();
    for variable in ["ANDROID_HOME", "ANDROID_SDK_ROOT"] {
        if let Some(root) = env::var_os(variable) {
            dirs.push(PathBuf::from(root).join("platform-tools"));
        }
    }
    if let Some(path) = env::var_os("PATH") {
        dirs.extend(env::split_paths(&path));
    }
    dirs.extend(common_dirs());
    dirs
}

static RESOURCES: std::sync::OnceLock<PathBuf> = std::sync::OnceLock::new();

/// Tell the core where the app's bundled files are. The window calls this once at start with Tauri's resource folder.
/// On Windows Tauri gives that folder in its verbatim form (`\\?\C:\...`, from `canonicalize`); every bundled
/// program's path is built on it, shown to the person and handed to child processes, so it is made plain here.
pub fn set_resource_dir(dir: PathBuf) {
    let _ = RESOURCES.set(simplified(&dir));
}

/// A Windows path without the verbatim prefix, when the plain form means the same file: `\\?\C:\a\b` is
/// `C:\a\b` and `\\?\UNC\server\share\a` is `\\server\share\a`. The verbatim form is what `canonicalize`
/// returns there; it is correct, but it looks wrong to a person and some programs do not accept it (as an
/// argument, or as their own location). It is kept where only it works: a path too long for the plain form, a
/// name Windows reserves (`NUL`, `COM1`), a name ending in a dot or a space, or a `/` inside a name.
pub fn simplified_text(path: &str) -> String {
    let Some(rest) = path.strip_prefix(r"\\?\") else { return path.to_string() };
    let bytes = rest.as_bytes();
    let (plain, names) = if bytes.len() >= 3 && bytes[0].is_ascii_alphabetic() && bytes[1] == b':' && bytes[2] == b'\\' {
        (rest.to_string(), &rest[3..])
    } else if let Some(share) = rest.strip_prefix("UNC\\").filter(|share| !share.is_empty() && !share.starts_with('\\')) {
        (format!("\\\\{share}"), share)
    } else {
        return path.to_string();
    };
    let reserved = |name: &str| {
        let stem = name.split('.').next().unwrap_or("").trim_end_matches(' ').to_ascii_uppercase();
        matches!(stem.as_str(), "CON" | "PRN" | "AUX" | "NUL" | "CONIN$" | "CONOUT$")
            || (stem.len() == 4 && (stem.starts_with("COM") || stem.starts_with("LPT")) && stem.as_bytes()[3].is_ascii_digit())
    };
    let literal = |name: &str| name.ends_with('.') || name.ends_with(' ') || name == "." || name == ".." || reserved(name)
        || name.chars().any(|c| matches!(c, '/' | '<' | '>' | ':' | '"' | '|' | '?' | '*') || c.is_control());
    // 260 is MAX_PATH with its terminator; a folder may be at most 248, so that a file name still fits.
    if plain.encode_utf16().count() >= 248 || names.split('\\').filter(|name| !name.is_empty()).any(literal) {
        return path.to_string();
    }
    plain
}

/// `simplified_text` for a path. Elsewhere than Windows a path is returned as it is.
pub fn simplified(path: &Path) -> PathBuf {
    if cfg!(windows) {
        if let Some(text) = path.to_str() {
            return PathBuf::from(simplified_text(text));
        }
    }
    path.to_path_buf()
}

/// Where a window goes on a screen it must fit on. All in physical pixels.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct Fit {
    /// The size of the window's contents.
    pub width: u32,
    pub height: u32,
    /// The top left corner of the whole window, title bar and borders included.
    pub x: i32,
    pub y: i32,
    /// The wanted size did not fit and was made smaller.
    pub smaller: bool,
}

/// Fit a window whose contents should be `wanted` (width, height) and whose title bar and borders add `frame`
/// into `work`, the part of a screen not taken by the taskbar or the Dock (x, y, width, height), and centre it
/// there. A 1120 x 780 window does not fit a 1024 x 768 screen: it is made as large as the screen allows.
pub fn fit_window(wanted: (u32, u32), frame: (u32, u32), work: (i32, i32, u32, u32)) -> Fit {
    let (room_wide, room_high) = (work.2.saturating_sub(frame.0).max(1), work.3.saturating_sub(frame.1).max(1));
    let (width, height) = (wanted.0.min(room_wide), wanted.1.min(room_high));
    let centred = |start: i32, room: u32, used: u32| start + (room.saturating_sub(used) / 2) as i32;
    Fit { width, height, x: centred(work.0, work.2, width + frame.0), y: centred(work.1, work.3, height + frame.1),
          smaller: (width, height) != wanted }
}

/// Folders the files shipped inside the app may be in: `GUNKATA_RESOURCES`, what the window reported,
/// then where each system's package puts them relative to the program.
fn resource_dirs() -> Vec<PathBuf> {
    let mut dirs = Vec::new();
    if let Some(custom) = env::var_os("GUNKATA_RESOURCES") {
        dirs.push(PathBuf::from(custom));
    }
    if let Some(dir) = RESOURCES.get() {
        dirs.push(dir.clone());
    }
    if let Some(folder) = env::current_exe().ok().and_then(|exe| exe.parent().map(simplified)) {
        dirs.push(folder.join("../Resources"));            // macOS: Gunkata.app/Contents/MacOS/gunkata-app
        dirs.push(folder.join("../lib/Gunkata"));          // Linux packages: /usr/bin/gunkata-app
        dirs.push(folder.clone());                         // Windows: beside the program
    }
    dirs
}

/// First existing file at `relative` (`/` separated) under one of `dirs`.
pub fn find_resource(dirs: &[PathBuf], relative: &str) -> Option<PathBuf> {
    dirs.iter().map(|dir| dir.join(relative)).find(|candidate| candidate.is_file())
}

/// A file shipped inside the app, by its path under the resource folder.
pub fn resource(relative: &str) -> Option<PathBuf> {
    find_resource(&resource_dirs(), relative)
}

/// The adb that ships inside the app (Android platform-tools, Apache 2.0).
pub fn bundled_adb() -> Option<PathBuf> {
    resource(&format!("platform-tools/{}", exe("adb")))
}

/// The frozen mod-kit patcher that ships inside the app.
pub fn bundled_modkit_helper() -> Option<PathBuf> {
    resource(&format!("helper/gunkata-modkit/{}", exe("gunkata-modkit")))
}

/// First existing file called `name` (with `.exe` on Windows) in `dirs`.
pub fn find_in(name: &str, dirs: &[PathBuf]) -> Option<PathBuf> {
    let file = exe(name);
    dirs.iter().map(|dir| dir.join(&file)).find(|candidate| candidate.is_file())
}

pub fn find_tool(name: &str) -> Option<PathBuf> {
    find_in(name, &search_dirs())
}

pub const PLATFORM_TOOLS_URL: &str = "https://developer.android.com/tools/releases/platform-tools";

/// How to get adb on this system, as steps for a person. Only needed when the copy inside the app is
/// missing (a build made without it): the app never downloads anything.
pub fn adb_install_help() -> Vec<String> {
    let mut steps = vec![format!("Download \"SDK Platform-Tools\" for your system from Google: {PLATFORM_TOOLS_URL}")];
    if cfg!(target_os = "macos") {
        steps.push("Unzip it, for example into your home folder, so that ~/platform-tools/adb exists. With Homebrew you can instead run: brew install android-platform-tools".into());
    } else if cfg!(windows) {
        steps.push("Unzip it, for example to C:\\platform-tools, so that C:\\platform-tools\\adb.exe exists.".into());
        steps.push("If the headset is not listed afterwards, install Meta's \"Oculus ADB Drivers\" from developers.meta.com.".into());
    } else {
        steps.push("Unzip it into your home folder, or install your distribution's package (android-tools, adb or android-sdk-platform-tools).".into());
    }
    steps.push("Press \"Look again\", or use \"Choose adb...\" and pick the file yourself.".into());
    steps
}

/// The share helper that ships inside the app: tools/share_level.py, frozen beside the mod-kit helper.
pub fn bundled_share_helper() -> Option<PathBuf> {
    resource(&format!("helper/gunkata-modkit/{}", exe("gunkata-share")))
}

/// Show a file in the system's file manager with the file selected, so it can be dragged from there.
/// Where the file manager cannot select (Linux), and under `GUNKATA_OPENER`, its folder is opened.
pub fn reveal_file(file: &Path) -> std::io::Result<()> {
    let quiet = |command: &mut Command| command.stdin(std::process::Stdio::null()).stdout(std::process::Stdio::null()).stderr(std::process::Stdio::null()).spawn().map(|_| ());
    if env::var_os("GUNKATA_OPENER").is_none() {
        if cfg!(target_os = "macos") {
            return quiet(Command::new("open").arg("-R").arg(file));
        }
        #[cfg(windows)]
        {
            // Explorer reads its own command line: the path goes in quotes after "/select,", not the whole
            // argument in quotes (which is what passing it as one argument would give for a path with a space).
            // Explorer also wants backslashes. A file name cannot hold a quote, so none needs escaping.
            use std::os::windows::process::CommandExt;
            let mut select = std::ffi::OsString::from("/select,\"");
            select.push(file.to_string_lossy().replace('/', "\\"));
            select.push("\"");
            return quiet(command(Path::new("explorer.exe")).raw_arg(select));
        }
    }
    open_external(&file.parent().unwrap_or(Path::new(".")).to_string_lossy())
}

/// Hand an https address to the system's browser, or a folder to its file manager. `GUNKATA_OPENER`
/// names a program to run instead (tests). Nothing else is ever opened this way.
pub fn open_external(target: &str) -> std::io::Result<()> {
    let mut command = if let Some(custom) = env::var_os("GUNKATA_OPENER") {
        Command::new(custom)
    } else if cfg!(target_os = "macos") {
        Command::new("open")
    } else if cfg!(windows) {
        let mut command = command(Path::new("rundll32"));
        command.arg("url.dll,FileProtocolHandler");
        command
    } else {
        Command::new("xdg-open")
    };
    command.arg(target).stdin(std::process::Stdio::null()).stdout(std::process::Stdio::null()).stderr(std::process::Stdio::null()).spawn().map(|_| ())
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn a_verbatim_path_is_shown_and_passed_on_plain() {
        for (verbatim, plain) in [
            (r"\\?\C:\Users\Ann\AppData\Local\Gunkata\platform-tools\adb.exe", r"C:\Users\Ann\AppData\Local\Gunkata\platform-tools\adb.exe"),
            (r"\\?\d:\Program Files\Gunkata", r"d:\Program Files\Gunkata"),
            (r"\\?\C:\", r"C:\"),
            (r"\\?\UNC\server\share\Gunkata\adb.exe", r"\\server\share\Gunkata\adb.exe"),
            (r"\\?\C:\Users\Ann.B\my.app\adb.exe", r"C:\Users\Ann.B\my.app\adb.exe"),
        ] {
            assert_eq!(simplified_text(verbatim), plain);
            assert_eq!(simplified_text(plain), plain, "a plain path stays as it is");
        }
    }

    #[test]
    fn a_path_only_the_verbatim_form_can_name_is_kept() {
        let long = format!(r"\\?\C:\{}\adb.exe", "a".repeat(250));
        for kept in [r"\\?\C:\Users\nul\adb.exe", r"\\?\C:\Users\COM1.txt", r"\\?\C:\Users\Ann.\adb.exe", r"\\?\C:\Users\Ann \adb.exe",
                     r"\\?\C:\Users\a/b\adb.exe", r"\\?\C:\Users\..\adb.exe", r"\\?\Volume{4c1b02c1-d990-11dc-99ae-806e6f6e6963}\adb.exe",
                     r"\\?\UNC\", r"\\?\C:relative", r"\\.\COM1", long.as_str(), "/Applications/Gunkata.app/Contents/Resources", ""] {
            assert_eq!(simplified_text(kept), kept);
        }
    }

    #[test]
    fn the_resource_folder_is_plain_on_windows_and_untouched_elsewhere() {
        let given = Path::new(r"\\?\C:\Program Files\Gunkata");
        let expected = if cfg!(windows) { r"C:\Program Files\Gunkata" } else { r"\\?\C:\Program Files\Gunkata" };
        assert_eq!(simplified(given), PathBuf::from(expected));
        #[cfg(windows)]
        {
            // What `canonicalize` gives for a real folder comes back as a path that names the same folder.
            let folder = std::env::temp_dir().canonicalize().unwrap();
            let plain = simplified(&folder);
            assert!(!plain.to_string_lossy().starts_with(r"\\?\"), "{plain:?}");
            assert_eq!(plain.canonicalize().unwrap(), folder);
        }
    }

    #[test]
    fn a_window_is_made_to_fit_a_small_screen() {
        // 1024 x 768 with a 40 pixel taskbar; the title bar and borders add 16 x 39.
        let fit = fit_window((1120, 780), (16, 39), (0, 0, 1024, 728));
        assert_eq!(fit, Fit { width: 1008, height: 689, x: 0, y: 0, smaller: true });
        // Room to spare: the wanted size, centred in the work area (which starts below a menu bar here).
        let fit = fit_window((1120, 780), (0, 28), (0, 25, 1920, 1055));
        assert_eq!(fit, Fit { width: 1120, height: 780, x: 400, y: 148, smaller: false });
        // A second screen to the left has negative coordinates; only the height is short.
        let fit = fit_window((1120, 780), (16, 39), (-1280, 0, 1280, 680));
        assert_eq!((fit.width, fit.height, fit.x, fit.y, fit.smaller), (1120, 641, -1208, 0, true));
        // A work area smaller than the frame is nonsense, and must not panic or give an empty window.
        let fit = fit_window((1120, 780), (16, 39), (0, 0, 10, 10));
        assert!(fit.width >= 1 && fit.height >= 1);
    }
}
