# Third-party components in the Gunkata app

Everything the app ships that the Gunkata authors did not write, and the licence it is used under. None is GPL-only. Nothing of Pistol Whip is included: the mod kit works on the player's own copy of the game.

Regenerate the crate list after changing dependencies:

```sh
cd app && cargo metadata --format-version 1 --filter-platform aarch64-apple-darwin   # or: cargo install cargo-about / cargo-license
```

## Programs carried inside the app

| Component | Version here | Licence | Where | Notes |
|---|---|---|---|---|
| Android Debug Bridge (`adb`), from Google's SDK Platform-Tools | 36.0.0 (adb 1.0.41) | Apache-2.0, with the notices in `NOTICE.txt` | `platform-tools/adb`, `platform-tools/NOTICE.txt` | Copied unmodified from the Android SDK on the build machine by `vendor/fetch-adb.sh`. `NOTICE.txt` ships beside it, as the licence requires. On Windows `AdbWinApi.dll` and `AdbWinUsbApi.dll` come from the same package. |
| Mod-kit helper (`gunkata-modkit`) | kit 0.7.0 | see the next table | `helper/gunkata-modkit/` | `modkit/` of this repository frozen with PyInstaller by `helper/build.sh`. |

## Inside the mod-kit helper

| Component | Version | Licence |
|---|---|---|
| CPython (python-build-standalone build) | 3.12.16 | PSF-2.0; the build also carries OpenSSL (Apache-2.0), SQLite (public domain), xz/liblzma (0BSD), zlib, bzip2, libffi (MIT), ncurses/readline replacements (MIT/BSD) as listed in that project's licence files |
| PyInstaller bootloader | 6.22.3 | GPL-2.0-or-later **with the bootloader exception**, which allows distributing the frozen program under any licence. PyInstaller itself is a build tool and is not shipped. |
| numpy | 2.5.5 | BSD-3-Clause (with 0BSD, MIT, Zlib and CC0-1.0 parts). The macOS wheel uses Apple's Accelerate, which is part of the system. Windows and Linux wheels carry OpenBLAS (BSD-3-Clause) and the GCC runtime (GPL with the runtime library exception). |
| UnityPy | 1.25.4 | MIT |
| Pillow | 13.0.0 | MIT-CMU. Imported by UnityPy when it loads; the kit does not touch textures. Its wheel carries libjpeg-turbo (IJG, BSD-3-Clause), libpng (libpng licence), zlib-ng (Zlib), libtiff (libtiff licence), LittleCMS (MIT), libwebp and libsharpyuv (BSD-3-Clause), OpenJPEG (BSD-2-Clause), libavif (BSD-2-Clause, with its AV1 codec under BSD-2-Clause), FreeType (FreeType Licence), HarfBuzz (MIT), brotli (MIT), xz/liblzma (0BSD), libxcb and libXau (MIT). |
| lz4 (Python binding and library) | 4.4.5 | BSD-3-Clause / BSD-2-Clause |
| Brotli | 1.2.1 | MIT |
| texture2ddecoder | 1.0.6 | MIT (wraps decoders under MIT, BSD and Apache-2.0) |
| etcpak (Python binding) | 0.9.15 | MIT (etcpak itself: BSD-3-Clause) |
| astc-encoder-py | 0.1.12 | MIT (Arm's astc-encoder: Apache-2.0) |
| archspec | 0.2.8 | Apache-2.0 OR MIT |
| attrs | 26.1.0 | MIT |
| fsspec | 2026.9.0 | BSD-3-Clause |

Left out on purpose: `fmod_toolkit` and `pyfmodex`, which UnityPy installs for exporting audio. They carry FMOD's library, which may not be redistributed without a licence from Firelight. The helper is built without them (`helper/gunkata-modkit.spec`), and the kit never decodes audio.

## Compiled into the app (Rust crates)

About 300 crates (those the macOS build links; the count differs a little per system), all under MIT, Apache-2.0, BSD, ISC, Zlib, Unicode-3.0, Unlicense, CC0, CDLA-Permissive-2.0 or MPL-2.0. The ones that are not plain "MIT OR Apache-2.0":

| Crates | Licence | Used for |
|---|---|---|
| tauri and its plugins, wry, tao | MIT OR Apache-2.0 | the window |
| symphonia and its format and codec crates (mp3, aac, isomp4, alac, flac, wav/pcm, ogg, vorbis, aiff) | MPL-2.0 | decoding the player's audio. Used unmodified; MPL-2.0 asks that changes to its own files be published, which this project does not make. Source: crates.io. |
| vorbis_rs, aotuv_lancer_vorbis_sys, ogg_next_sys | BSD-3-Clause | Ogg Vorbis encoding. These compile and link **libvorbis with the aoTuV and Lancer patches** and **libogg** (both BSD-3-Clause, Xiph.Org Foundation) into the app. This is the "small bundled encoder": no pure-Rust Vorbis encoder of proven quality exists yet. |
| rustfft, base64, flate2 | MIT OR Apache-2.0 | fingerprint, manifest tables |
| zlib-rs | Zlib | inflate/deflate |
| ureq, rustls, webpki-roots | MIT OR Apache-2.0, ISC, CDLA-Permissive-2.0 (the root certificate list) | downloading the level library and, when the user asks for it, the song helper |
| tauri-plugin-updater, reqwest, hyper, tokio, tar, minisign-verify, rustls-platform-verifier | MIT OR Apache-2.0 (hyper, tokio, minisign-verify: MIT) | automatic updates: reading the update manifest, downloading an update and verifying its signature |
| ring | Apache-2.0 AND ISC | TLS |
| cssparser, selectors, dtoa-short, option-ext | MPL-2.0 | used by Tauri; unmodified |
| icu_* , zerovec, yoke and friends, unicode-ident | Unicode-3.0 | URL and text handling |
| brotli, alloc-no-stdlib, subtle | BSD-3-Clause (brotli also MIT) | Tauri asset compression, constant-time compares |

The system's own web view (WKWebView, WebView2, WebKitGTK) is used and not shipped.

## Not shipped

ffmpeg, Python for audio matching, and numpy outside the helper are no longer used by the app. `tools/share_level.py` still uses numpy and ffmpeg when a level author packs a level; that tool is not part of the app.

## Not bundled: the song helper

yt-dlp (https://github.com/yt-dlp/yt-dlp, the Unlicense) is not part of the app and is not in any of its packages; `release-macos.sh` fails if a file of that name is found inside the bundle. The app downloads it from that project's releases only when the user presses "Install", into the app's data folder, or uses a copy the user already has. `README.md`, "The song", describes it.

The share helper `gunkata-share` in `helper/gunkata-modkit/` is this project's own `tools/share_level.py`, frozen with the Python, numpy and Pillow listed above.
