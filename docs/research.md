Superseded: an earlier workflow that produced weaker levels; see [CLAUDE.md](../CLAUDE.md).

# Gunkata development notes

> Older notes from the first prototype (Gunkata Studio and the workout generator). They are kept as a record of what was tried. To build a level, follow [CLAUDE.md](../CLAUDE.md); for what the game's loader accepts, the last section of [format.md](format.md) is authoritative.

Gunkata's first version has a browser workflow and a CLI. The exporter builds its own scene archive, open stage, poster, and chart. It uses the game's built-in theme sets by reference. The original practice audio is generated at run time. Open an audio file to generate a different scene. Audio is converted to Ogg Vorbis for the ZIP.

For observed format details and the seven difficulty charts across five reference ZIPs, see [format notes](format.md). The official editor is Windows-only. [Official Pistol Mix FAQ](https://mod.io/g/pistol-whip/r/pistol-mix-faqs)

## Validation

- The inspector reads version 0.3 and 0.4 reference archives, including nested difficulties and the trailing commas found in several community scenes.
- The default preview is *Practice Circuit*, a constant-tempo synth loop at 120 BPM. Tests cover chart spacing, deterministic generation, archive references, Ogg timing, invalid files, and read-only inspection.
- On Quest 3, USB ADB transferred Practice Circuit and the community scene Focus with matching SHA-256 hashes. Pistol Whip 1.6.0.2 unpacked both and ran Practice Circuit through the results screen. The player confirmed music and obstacle behavior. Enemies fired but their models were invisible. A second export with a timed entrance and positive wait intervals still had the same visibility issue. See the [playtest steps](quest.md).
- The closer-target diagnostic also showed no models. The community *Focus* test froze in the headset. Beatmap Studio's demo displayed some enemy models. The Enemy Type Test displayed regular, two-hit armored, mounted, and minigun turret enemies. It used an open stage, dark enemy tint, a longer target hold, and no explicit despawn. Practice Circuit 3 uses this combination with the original workout obstacles. The exact field responsible for the original invisibility remains undetermined.
- The official *Shred*, *Religion*, and *Majesty* stats give useful comparisons. The exact movement of those levels still needs to be judged from play. Vengeance adds return fire when the player lands a hit. [Scene list](https://pistolwhip.zendesk.com/hc/en-us/articles/6539617055764-Scene-List) · [Cloudhead's Vengeance description](https://blog.playstation.com/2020/10/05/pistol-whips-the-heartbreaker-trilogy-update-out-today-for-ps-vr/)

## Desktop packaging

The current launch path uses Python, FFmpeg, and a browser so macOS can run the same generation code today. Tauri and Electron are both viable for installers. Tauri is a good fit if we move the core to Rust or bundle a standalone core and want to use the OS web view. Electron is a good fit if shipping the same browser engine on all three platforms proves important for audio preview. Confirm headset compatibility and then pick a packaging path based on install size, audio codecs, and platform testing. [Tauri architecture](https://v2.tauri.app/concept/architecture/) · [Electron overview](https://www.electronjs.org/docs/latest/tutorial/introduction)

## From one scene to a workout library

1. Confirm the exported scene appears under **Remixes → Local**, plays the expected audio, and finishes. Validate target cues, obstacle position and lead time in the game at the planned beats.
2. Compare the practice scene with the user’s usual *Shred*, *Religion*, or *Majesty* settings. Repeat a familiar run with Vengeance and note where the movement feels readable, crowded, or slow.
3. Make a full-song draft from a local copy of Justice's “Genesis”. Confirm the edition and first beat against the waveform, then refine the movement to match the musical phrases. Compare a second song to test whether the rules generalize.
4. Add phrase markers, per-event edits, and multiple tempo sections as needed. Expand toward 10–15 tracks after the first two make a useful workout.
