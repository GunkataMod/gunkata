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
pub fn set_resource_dir(dir: PathBuf) {
    let _ = RESOURCES.set(dir);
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
    if let Some(folder) = env::current_exe().ok().and_then(|exe| exe.parent().map(Path::to_path_buf)) {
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
