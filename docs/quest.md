# Playtest a local Remix on Quest 3 from a Mac

This page is for the Quest. On Steam (PC VR) nothing is copied to a headset: the ZIP goes into `%PUBLIC%\PistolWhip\Sideloads\zip\` on the PC ([steam.md](steam.md), and [CLAUDE.md](../CLAUDE.md), step 11).

The first route for a level you built is now the desktop app: **My levels**, "Add a level I built" (or `python3 tools/add_to_app.py "local-scenes/Song - World.zip"` from the repository), then **Install** with the Quest plugged in (app 0.4.3 or newer; [app/README.md](../app/README.md), "My levels"). It has been tested with the app's stand-ins only, not yet on a real Quest. The manual copies on this page are the fallback.

The Quest 3 version of Pistol Whip plays community Remixes in the headset. Cloudhead also describes copying an unpublished Remix ZIP directly to Quest storage. USB ADB transfer from macOS to a Quest 3 has been verified on Pistol Whip 1.6.0.2. Pistol Whip imported Practice Circuit from **Remixes → Local** and reached the results screen after the 32-second scene. The player confirmed music and obstacle behavior. A separate test displayed regular, armored, mounted, and turret enemies. The player confirmed Practice Circuit 3 plays with visible enemies, music, and obstacles in the same run. The Windows-only Pistol Mix editor is optional for this test. [Pistol Mix FAQ](https://mod.io/g/pistol-whip/r/pistol-mix-faqs) · [Cloudhead support reply on local ZIPs](https://www.reddit.com/r/PistolWhip/comments/1dxiyua/comment/lc2durg/)

## Confirm the headset can play a known scene

1. Update Pistol Whip on the Quest. In the game's **Remixes** tab, subscribe to a scene tagged **Quest**. Try a short scene you already know or use [In The Room Where You Sleep](https://mod.io/g/pistol-whip/m/room-where-sleep).
2. Wait for the download to complete and play it briefly. On the Mac, download the same scene's ZIP from **Download files manually** on its mod.io page. Keep the ZIP intact. If Safari expands it automatically, disable **Open “safe” files after downloading** and download again.
3. Quit Pistol Whip fully. Use one of the USB methods below to copy the known ZIP first. Relaunch Pistol Whip and look specifically under **Remixes → Local**. Once that copy opens and plays, repeat with a Gunkata export. A song appearing under **Subscribed** only confirms the download inside the game. [Cloudhead's Remix download instructions](https://pistolwhip.zendesk.com/hc/en-us/articles/16539865498644-How-to-Download-Remixes-Scenes)

Cloudhead’s manual install guide gives a Windows `Sideloads` location. The folder below exists on the tested Quest 3. The demo and a known community Remix were copied there over USB ADB, and the headset's SHA-256 hashes matched the originals. Browse to it under the headset's **Internal shared storage**. [Cloudhead's manual install guide](https://mod.io/g/pistol-whip/r/how-to-install-custom-scenes) · [Quest local installation walkthrough](https://orentame.com/pistol-whip-enjoy-custom-level/)

```text
Android/data/com.cloudheadgames.pistolwhip/files/CustomLevels/zip/
```

### Option A · Copy over USB with OpenMTP

1. Connect the headset directly to the Mac with a USB-C data cable. Put on the headset and allow USB file access when prompted. If the prompt is missing, check the headset's Notifications panel and try another data cable. [Meta's USB troubleshooting](https://www.meta.com/help/quest/308605304163937/)
2. Open OpenMTP on the Mac and browse the Quest's internal shared storage. If the Pistol Whip `files` directory is visible and writable, enter `CustomLevels/zip`, creating those two subfolders if needed, and copy the ZIP there. OpenMTP supports Quest file transfers. Access to this particular app directory depends on what the headset exposes over USB. [OpenMTP](https://openmtp.ganeshrvel.com/)
3. Check that the copied file has the `.zip` extension and matches the Mac file's size. Close the transfer app, relaunch the game, and check **Remixes → Local**.

### Option B · Copy with USB ADB if file sharing hides the folder

This route uses Meta's Developer Mode and USB debugging on a Mac you trust. If you opt in, use Meta's device setup instructions to enable Developer Mode and Google's macOS Platform Tools to obtain `adb`. Approve the USB debugging prompt in the headset for this Mac. [Meta device setup](https://developers.meta.com/vr/documentation/native/android/mobile-device-setup/) · [Google's Platform Tools download](https://developer.android.com/tools/releases/platform-tools)

First identify the Quest in Terminal and confirm Pistol Whip has created its app folder. If `adb` is outside your `PATH`, use the full path to `platform-tools/adb`.

```sh
adb devices -l
# Replace 5 with the transport_id shown for model:Quest_3.
quest_transport=5
quest_files='/sdcard/Android/data/com.cloudheadgames.pistolwhip/files'
adb -t "$quest_transport" shell "ls -ld '$quest_files'"
```

If the folder exists and is accessible, change the source below to the actual ZIP. Use a unique filename for each playtest. Stop if the device reports a permission error.

```sh
scene_zip='/absolute/path/to/your-scene.zip'
quest_zip_dir='/sdcard/Android/data/com.cloudheadgames.pistolwhip/files/CustomLevels/zip'
unzip -t "$scene_zip" &&
  adb -t "$quest_transport" shell "mkdir -p '$quest_zip_dir'" &&
  adb -t "$quest_transport" push "$scene_zip" "$quest_zip_dir/" &&
  adb -t "$quest_transport" shell "ls -l '$quest_zip_dir'"
```

`adb -t` targets the listed transport ID, which matters when another Android device is attached. Google documents `push` as a file copy. Quest filesystem access and Pistol Whip recognizing the copy are checked in the steps above. [Meta's ADB guide](https://developers.meta.com/vr/documentation/native/android/ts-adb/) · [Android Debug Bridge reference](https://developer.android.com/tools/adb#copyfiles)

## Record the first Gunkata run

- Capture the Pistol Whip version, Horizon OS version, copy method, ZIP name, and whether the scene appears under **Local**.
- Start with the default Style. Confirm the music starts, the environment renders, targets and obstacles appear near their expected beats, and the scene finishes with the correct song length.
- For a second run, look for **Vengeance** under **Styles → Customize**. Cloudhead describes Vengeance as triggering return fire when a shot lands. For each local scene, confirm the UI allows Vengeance and that it actually triggers on a successful hit. Record movement cues that feel too sudden or repetitive and note the song timestamp. Start without the weighted vest while calibrating unfamiliar patterns. [Cloudhead's Styles guide](https://pistolwhip.zendesk.com/hc/en-us/articles/16000793504148-Getting-Started) · [Cloudhead's Vengeance description](https://blog.playstation.com/2020/10/05/pistol-whips-the-heartbreaker-trilogy-update-out-today-for-ps-vr/)

If neither ZIP shows up under **Local**, troubleshoot the copy and path first. If the known ZIP works and the Gunkata ZIP fails, report whether it appears, starts, plays music, or stops early. That distinguishes export problems from file transfer problems. Use in-game subscriptions for existing community Remixes if local access is unavailable. Local playtests can stay on the headset.


## Review a scene without fighting through it

Choose **Bulletproof** before starting a visual pass. Once the scene starts, leave the controllers idle and observe sound, scenery updates, target visibility, obstacles and the ending. A separate active pass is necessary to judge timing and movement. USB can verify the ZIP on disk and relaunch the game. The retail app does not have the development-build integration required for Meta's controller-pose automation. [Cloudhead on Bulletproof](https://www.cloudheadgames.com/post/how-to-play-pistol-whip-everything-you-ve-ever-wanted-to-know) · [Meta XR Operator on Quest](https://developers.meta.com/vr/documentation/unity/meta-xr-operator/quest/)
