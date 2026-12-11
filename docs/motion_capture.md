# Motion capture: how a player moves to a song

A recording mode for the person who plays the levels: put the headset on, play a song, and move to it as Pistol Whip has
taught the body to move. No enemies and no score. The page records the head and both controllers on every displayed
frame, on the song's own timeline, and the analyser turns that into body events (leans, ducks, rises, punches, aim
sweeps and snaps, rests, and the player's own "something should happen here" marks), per bar of the song.

The page has two modes, chosen on its first screen: **Tap the moments** (give the song's moments and stresses with a
key, a pad or a trigger, without saying what each one is: [Tap mode](#tap-mode)) and **Record my movement** (head
and both controllers in VR, below).

It is a prototype: **nobody has run it in a headset yet.** Everything below that concerns the headset is from
documentation or untested. What was checked at the desk is listed under "What has been tested".

## What it is for

The person judges a level by how the body wants to move to the music ("lean on the bass, punch on the snare", "duck
then punch", "a big punch of three when the bass hits"). The hearing tools ([hearing.md](hearing.md)) say where the
sounds are; they cannot say which body move a sound asks for. A recording is a human interpretation of the music in
the game's own physical vocabulary: where he leaned, ducked and punched, how big and how sharp, and where he wanted
something to happen.

A designer uses it as **reference for the choreography of a passage**, in step 4 (design on paper):

- which sounds his body answered at all, and with what (a lean, a duck, a punch, a turn of the gun);
- how big (a 10 cm sway or a 35 cm lean; a half squat or a full duck) and how sharp (a punch at 2 m/s or at 4 m/s,
  a snap of the gun at 600 deg/s);
- what his body repeats on the restatement of a figure, and what grows;
- his marks: moments he flagged without moving.

It is **never copied blindly into a level.** He moved freely, with no targets, no gun weight and no sight lines; a
lean he made on a bass note is a reason to look at that bass note, not an obstacle to place there. The design still
answers to the project's rules (one gun hand, shield guards for punches the design depends on, runners that end in his
path, nobody unseen: CLAUDE.md), to the places, and to the critique. And a recording is one person on one evening:
two takes that agree are a finding, one take is a hint.

## The simplest route: the laptop alone (tap mode)

No headset, no cable, nothing on the network:

```sh
python3 tools/motion_server.py --songs "/path/to/the/songs/folder"
```

Open `http://localhost:8765` in the laptop's own browser, choose **Tap the moments**, pick the song, press
**Play and tap**, and tap with the keys. **Save taps** puts the log in `local-scenes/motion/<song>/`.

## Tap mode

The person gives the moments, not the moves: "this gives me a way to time it out with the stresses without having
to be so specific about what the dodges and everything are, or shots". Every tap is a moment on the song's clock,
in four kinds:

| Kind | Laptop keys | On-screen pads (flat browser) | In VR |
|---|---|---|---|
| tap: a moment, a stress | Space or J | TAP | either trigger |
| big: the strongest hits | K | BIG | either grip |
| held: a sustain, a build, a riser (start and length) | hold Space/J/K longer than 0.3 s | hold the pad | hold the trigger (or grip) |
| change: a section or figure change | L | CHANGE | A or X |

Transport: **P** pause/play, **R** restart, **left/right arrows** 5 s back/forward, **1-9** jump to that tenth of
the song (**0** the start), **[** and **]** set the loop start and end, a click on the waveform bar jumps there. In VR:
**B** pause/play, **hold Y** one second to restart, **thumbstick left/right** 5 s back/forward, **thumbstick press**
while paused starts calibration. Each tap flashes (the pad, or the whole room in VR) and plays a soft tick; the
tick can be turned off.

The waveform bar shows the song with every moment drawn on it (white tap, red big, green held with its length, blue
change), the loop and the play head. **Replay my taps as clicks** plays the song from the play head with a click on
every moment (big lower and louder, change a double click, held a second soft click at its end) and takes no taps.

**Redoing a passage.** Every stretch of playing is a *pass* from where it started to where it stopped (pause, jump,
end). Playing over a stretch again replaces the taps made there before. So: jump to just before the passage, play,
tap it again, pause. Listen-back never replaces anything. **Clear taps** starts the song over on the page (saved logs
stay on the computer).

**Loop mode.** Set a start and an end (type the times, or **Set start here** / **Set end here** while it plays, or
**[** **]**) and press **Loop**. Each time round is one pass, and the passes of a loop are kept side by side: after
each pass the page says how many moments there are, how many were hit in every pass, and their median spread. The
moments a loop stands for are the ones half or more of its passes agree on, at their median time.

### Where it runs

| Place | How | Input timing |
|---|---|---|
| (a) In VR in the headset | **Tap in VR** in tap mode | Controllers are read once a displayed frame; a press is timed at that frame's time (72 to 120 Hz: within 8 to 14 ms after the press, plus the controller's own latency). |
| (b) The headset's flat browser, sitting | the pads, pointed at and clicked with the trigger | The pointer event's own time stamp. If the browser also passes the controllers to the page (`navigator.getGamepads()` outside VR: not known for the Quest browser), triggers, grips, A/X and B work as in VR, timed per animation frame; one press seen both ways counts once. |
| (c) The laptop | keys, or the pads with the mouse | The key or pointer event's own time stamp. Key repeat is ignored. |

In all three, a time stamp is turned into song time the same way: `AudioContext.getOutputTimestamp()` gives the
context time leaving the speakers at a `performance.now()` instant; it is carried forward to the input's time stamp,
the song's start is subtracted, and the page's **Audio offset** is taken off. Where `getOutputTimestamp` is missing,
`currentTime - outputLatency` stands in. Bluetooth headphones on a laptop add latency the browser may not report:
calibrate with the same headphones.

### Calibration

Human taps lag or lead the sound. **Calibrate (1 min click track)** plays a click track made in the page (100 BPM,
an accent every four, one minute) and takes taps from whatever input is used (in VR: thumbstick press while paused,
then the trigger). Twenty taps are enough; stop early with the same button. The page stores, in the browser, per
place (vr, flat, desk) and per input (key, pointer, trigger, pad), the median lag and the spread left after
correcting it, and shows them. From then on every tap is stored twice: `t_raw` as it came and `t = t_raw - lag`. The
log carries every stored calibration. The residual spread is the honest precision of that input: moments closer
together than about twice it cannot be told apart.

### The tap log

The same `gunkata-motion/1` format, saved by the same server: `meta.mode` is `tap`, `meta.place` where it was made,
`meta.passes` every pass (`from`, `to`, `loop`), `meta.calibration` the stored calibrations; `columns` are `t_raw,
t, kind, dur, pass, input, big`, one row per tap; `moments` is the page's own merge of the passes, for convenience.

### From taps to moments

```sh
python3 tools/tap_moments.py local-scenes/motion/<song>/<take1>.json [<take2>.json ...] \
  --bpm 120 --offset 0.17 --downbeat 0 \
  --lines local-scenes/song.lines.json --gestures local-scenes/song.gestures2.json \
  --audio local-scenes/song.wav --clip local-scenes/motion/<song>/moments.m4a --make-words local-scenes/words
```

It merges each log's passes as the page does, then lines up several logs (takes) moment by moment (within 80 ms,
`--tol`), and writes:

- `<log>.moments.csv`: every moment with its calibrated time, bar and beat, kind, length, how many takes have it
  and their spread, the loop agreement, the nearest note start from `tools/hear_lines.py` (layer and distance in ms)
  and the nearest gesture from `tools/hear_gestures.py`, each within 250 ms (`--window`);
- `<log>.moments.md`: the same as a table, and per bar the moments by beat ("1: big; 2.5: tap; 3: held 1.5 beats");
- `<log>.moments.cues.txt`: a cue list in the `--moves` form of `tools/cue_track.py`;
- with `--audio` and `--clip`: the song with a click on each of his moments and, with `--words` or `--make-words`,
  the word ("tap", "big", "held", "change") spoken just after it. `--make-words` makes the four words with the Mac's
  own offline voice (`say`). The clip contains the song: it stays in `local-scenes/` and goes back to him only.

`--lag-ms` replaces the stored calibration with one number. A moment heard by him and found by the hearing tools
within a few tens of ms is a strong candidate for a confirmed motif statement (step 2 of CLAUDE.md); a moment with no
measured onset near it is a sound the tools miss, or a stress he feels between notes: both are worth a click clip.

## The pieces

| Path | What it is |
|---|---|
| `tools/motion_server.py` | Standard-library server: serves the page and the songs of one folder, receives logs into `local-scenes/motion/<song>/<timestamp>.json`. Binds to 127.0.0.1 by default. |
| `tools/motion_recorder.html` | The recorder: one self-contained WebXR page, plain JavaScript, nothing loaded from the network. Also a desktop rehearsal mode (mouse and keys) for trying the pipeline without a headset. |
| `tools/motion_events.py` | The analyser (numpy, Pillow): events CSV, body score per bar (CSV and Markdown), and a plot of the tracks on the beat grid. |
| `tools/tap_moments.py` | Tap mode's analyser: moments merged across passes and takes, on the grid, beside the measured notes and gestures; CSV, Markdown, cue list, click-and-word clip. |
| `tests/test_motion_server.py`, `tests/test_motion_events.py`, `tests/test_motion_recorder_js.py`, `tests/test_motion_browser.py` | Desk tests (the last one is opt-in: it starts headless Chrome). |

## Privacy

The songs and the logs stay on the person's machines. The server only serves files from the folder it is given, only
audio files directly in it, and binds to localhost: with `adb reverse` the headset reaches it through the adb link
and nothing on the network can. The page loads nothing from the internet and sends the log only to the server it came
from. Logs go to `local-scenes/motion/`, which git ignores. A log is a body recording of a named person against a named
song: never commit it, paste it into a tracked file, or upload it; the publishing line test
(`tests/test_publish_line.py`) forbids the owner's headset recordings in the tree.

## Reaching the page from the headset

WebXR needs a secure context: an HTTPS page, or a page from `localhost`. A page fetched as `http://192.168.x.y:8765`
from the laptop is neither, and the browser will not offer VR on it. The routes:

| Route | What it takes | Notes |
|---|---|---|
| **(a) `adb reverse` over USB** (recommended) | Developer mode on (it already is for this project), the USB cable | The headset's `http://localhost:8765` goes down the cable to the laptop's port 8765. `localhost` is a secure context, and Meta's browser documentation describes exactly this for local development ("Debug Browser Content": `adb reverse tcp:8080 tcp:8080`, then open `localhost:8080` in Browser). No certificate, nothing on the network. The cable is the only cost: it must be long enough to move freely, or use (b). |
| **(b) `adb reverse` over wireless adb** | The same, after switching adb to Wi-Fi once per headset boot | Untethered. Meta's Quest Developer Hub calls ADB over Wi-Fi its preferred link for debugging Browser. `adb reverse` over a TCP adb connection is expected to work (it is a feature of the adb transport, not of USB) but has **not been tried on this headset**. Wi-Fi adb can add network jitter to the log upload; it does not touch the timing of the recording, which is all on the headset. |
| (c) HTTPS on the LAN with a self-signed certificate | `openssl`, the server bound to the laptop's LAN address with `--cert/--key`, the person accepting the warning once in the headset browser | Works without adb at all. Costs: a certificate to make, a warning to click through (Meta's WebXR first-steps page says it can be dismissed), the songs reachable by anyone on that network while the server runs. |
| (d) Browser flag | `chrome://flags`, "Insecure origins treated as secure", with the laptop's `http://IP:PORT` | Reported for the Quest browser by third-party documentation; Meta's own pages do not name the flag. Not verified; plain HTTP on the network. Not recommended. |

Recommendation: **(a)**, falling back to **(b)** if the cable is in the way. For tap mode on the laptop no route is
needed at all (see "The simplest route").

**If the page does not load in the headset.** Every address the page asks for is relative (`api/songs`,
`songs/<name>`, `api/log`), so whatever reaches the page reaches the rest. The usual causes:

- the reverse rule is gone: it lives in the adb connection and disappears when the cable is unplugged, the
  headset sleeps or reboots, or the laptop's adb server restarts. Plug in and run the `adb reverse` command again;
  `adb -s SERIAL reverse --list` must show `tcp:8765 tcp:8765`;
- the server is not running, or on another port (it prints its address);
- the browser resolved `localhost` differently: try `http://127.0.0.1:8765` (also a secure context);
- a large WAV over adb takes a while: the page says "Loading" until the song is decoded. The lead runs the adb commands with the
owner's permission; the owner only opens the browser.

### The lead's commands

A phone may be attached too: always name the headset with `-s`.

```sh
adb devices -l                                   # find the headset's serial (the line with "Quest" in its model)
adb -s SERIAL reverse tcp:8765 tcp:8765          # (a) over USB
adb -s SERIAL reverse --list                     # should list tcp:8765 tcp:8765
```

For (b), while still on the cable:

```sh
adb -s SERIAL shell ip -f inet addr show wlan0   # the headset's Wi-Fi address, e.g. 192.168.1.42
adb -s SERIAL tcpip 5555
adb connect 192.168.1.42:5555                    # then unplug the cable
adb -s 192.168.1.42:5555 reverse tcp:8765 tcp:8765
```

Afterwards:

```sh
adb -s SERIAL reverse --remove tcp:8765          # or the IP:5555 serial for (b)
adb disconnect 192.168.1.42:5555                 # (b) only; a reboot also returns the headset to USB adb
```

Optionally the lead can open the page in the headset browser instead of the owner typing it (the package name is the
Quest browser's usual one; untested here):

```sh
adb -s SERIAL shell am start -a android.intent.action.VIEW -d http://localhost:8765/ com.oculus.browser
```

For (c), on the laptop (keep the key out of the repository; `local-scenes/` is ignored):

```sh
openssl req -x509 -newkey rsa:2048 -nodes -days 30 -subj "/CN=gunkata-motion" \
  -addext "subjectAltName=IP:192.168.1.20" \
  -keyout local-scenes/motion/key.pem -out local-scenes/motion/cert.pem
python3 tools/motion_server.py --songs "/path/to/songs" --host 192.168.1.20 \
  --cert local-scenes/motion/cert.pem --key local-scenes/motion/key.pem
# the headset opens https://192.168.1.20:8765 and accepts the warning once
```

## The person's steps

1. On the laptop: `python3 tools/motion_server.py --songs "/path/to/the/songs/folder"`. It prints how many songs it
   found and the address. A song can carry its beat grid for the beat pulse and the per-bar score: a
   `<stem>.grid.json` beside it (`{"bpm": 120, "offset": 0.17, "beats_per_bar": 4}`), or the `<stem>.rhythm.json`
   that `python3 -m gunkata rhythm` writes. Without one, type the BPM and first beat into the page.
2. The lead runs the `adb reverse` command above.
3. In the headset, open the Browser and go to `http://localhost:8765`. Pick the song and wait for "ready".
4. Press **Enter VR and record**. A dim room with a floor grid, a lane marker ahead, a pad on the floor that pulses on
   the beat (brighter on the downbeat) and a panel showing the countdown, then the elapsed time, the bar and the
   number of marks. Stand on the lane facing the marker during the countdown: it sets the lane centre, forward and
   standing height.
5. Move to the song. **A or X** marks a moment ("something should happen here"; the pad flashes yellow). **B** pauses
   and resumes. **Hold Y for a second** to restart from the top: a new take in the same log (the analyser uses the
   last take by default).
6. At the song's end the page leaves VR and sends the log to the laptop; the page shows where it was saved. Leaving VR
   early (the Meta button) also stops and saves. If the save fails, **Download last log** keeps it in the headset's
   downloads.

Tap mode in the headset is the same, with **Tap the moments** on the first screen: either **Tap in VR** (standing or
sitting, controllers as in the table above), or stay in the flat browser, sit, and use the pads.

Time: about five minutes of setup the first time (the server, the adb command, typing the address), then the song's
length per take, plus a minute between takes. One song with two takes is roughly fifteen minutes of his time.

Then, on the laptop:

```sh
python3 tools/motion_events.py local-scenes/motion/<song>/<timestamp>.json
python3 tools/motion_events.py LOG.json --bpm 120 --offset 0.17 --downbeat 0     # the grid from step 2 of CLAUDE.md
```

It writes `<log>.events.csv`, `<log>.bars.csv`, `<log>.bars.md` and `<log>.png` beside the log, all in
`local-scenes/motion/`.

## Timing: how the log is put on the song's clock

Every frame's song time is computed from the audio clock, not from wall time:

- The song plays through Web Audio (`AudioBufferSourceNode`), started at a scheduled context time after the countdown.
- On each frame the page reads `AudioContext.getOutputTimestamp()`: the context time **that is leaving the speakers**
  at a given `performance.now()`. That already includes the output latency the browser knows about. The page
  extrapolates it to the frame's own timestamp (the time WebXR passes to the frame callback, same clock as
  `performance.now()`), subtracts the scheduled start and adds the song position the take started from.
- Where `getOutputTimestamp` is missing or not yet running, it falls back to `currentTime - outputLatency` (or
  `baseLatency`).
- **Audio offset (ms)** on the page is a correction on top: the delay of the sound reaching his ears beyond what the
  browser reports (headset speakers, Bluetooth headphones). Positive values move the log earlier in the song. It is
  stored in the log (`meta.audio_offset_ms`), with the browser's own `baseLatency` and `outputLatency`.
- Paused frames are logged with `paused = 1` and a frozen song time; the analyser drops them.

To measure the offset: record a take on a click track (a metronome file in the songs folder with a `.grid.json`) and
punch on every click. The analyser prints `punch peaks against the nearest beat: median … ms`. A steady lag there is
the audio latency plus his habit (players punch slightly early or late), so set the page's offset from it only if it is
large (beyond about 30 ms) and the same on two takes.

## The log

`gunkata-motion/1` JSON: `meta` (song, mode, grid, latencies, user agent, frame rate), `columns` and `rows` (one row
per frame: song time `t`, frame time `tf` in ms, `take`, `paused`, head position and orientation, then for each hand
`l`/`r` the grip pose and the aim (target-ray) pose as position + quaternion, trigger and squeeze values, a pressed
buttons bitmask in the xr-standard order, and the thumbstick), `marks` and `events` (pause, resume, restart). Poses
are in the `local-floor` reference space: metres, y up, forward -z, rounded to 0.1 mm. A four-minute song at 72 to 90
Hz is about 20 000 rows and a few megabytes.

## What the analyser finds

The lane frame comes from the countdown (the median head position is the lane centre, its heading is forward, its
height is standing height). All tracks are resampled to 100 Hz and lightly smoothed (50 ms).

| Event | Rule (every threshold is an option) |
|---|---|
| `lean` | head more than 12 cm off the lane centre for at least 0.15 s: side, peak time, amplitude, duration |
| `duck` | head more than 15 cm below standing height: deepest time, depth, duration |
| `rise` | the fastest upward head speed coming out of each duck |
| `punch` | a peak of hand speed relative to the head above 1.6 m/s, with at least 15 cm of reach into it, not moving back toward the body: hand, peak time, speed, direction (forward, left, right, up, down) |
| `snap` | gun-hand yaw rate above 250 deg/s: direction, rate, turn in 0.2 s |
| `sweep` | a one-way turn of the gun hand above 40 deg/s and over 20 degrees: travel, from and to |
| `rest` | head under 0.1 m/s and both hands under 0.25 m/s (relative to the head) for a second or more |
| `mark` | his A/X presses |

The body score per bar: the largest lean left and right and the deepest duck (cm), punches per hand, the gun hand's
yaw travel, widest one-way swing and reversals, snaps, the share of the bar spent at rest, and marks. The plot draws
lean, duck depth, both hands' speed and the gun's yaw against the beat grid, eight bars a strip, with the events and
marks on it.

The thresholds are first guesses from the game's vocabulary, tested on synthetic motion only. The first real take
should be read against the plot before any number from it is trusted.

## Comparing a level with his recording

The body model ([body.md](body.md)) says what a chart asks of the body: `python3 -m gunkata.body.skeleton` on a design
folder or a ZIP gives the strip of leans, squats, whips and aim, and `gunkata.body.score` the effort per eight-bar
window. The recording gives what his body did freely to the same song. Read them side by side, bar by bar (both count
bars on the song's grid; note the body tools count from 0 where the design and this analyser count from 1):

- **Where they agree**, the level asks for what the music already asked of him.
- **Where he moved and the level is still**, a sound got a body answer from him and none from the level: a candidate
  for the passage's cell, or a confirmed motif without its answer.
- **Where the level moves him and he was still**, the level may be fighting the music, or filling a rest he took.
- **Size and sharpness**: a level that asks for a 35 cm duck where he made a 10 cm dip, or a gun sweep of 90 degrees
  where his gun barely turned, is a choice to make on purpose.
- **Marks** are a direct list of "something should happen here" moments: check each against the design's bars.

The comparison is a prompt for the designer, not a gate: no number from a recording passes or fails a level.

## What has been tested, and what has not

At the desk:

- The server: song list and grid sidecars, song files, path traversal and symlinks refused, logs written under a
  sanitised song folder, bad logs refused, localhost binding (`tests/test_motion_server.py`).
- The page's logic under Node: the audio clock mapping (output timestamp, fallback, pause, offset, restart), button
  edges (mark, pause, hold-to-restart), the row layout, missing controllers, a simulated desktop rehearsal whose log
  the analyser reads (`tests/test_motion_recorder_js.py`). The page's WebXR script is syntax-checked, not run.
- The analyser on synthetic motion: a sine lean, a squat, a punch, an aim snap, a rest and a mark, in a lane faced
  straight and turned 70 degrees; pauses and takes; per-bar scores (`tests/test_motion_events.py`).
- The real page end to end in headless desktop Chrome in desktop rehearsal mode, with a generated tone: page served,
  song decoded and played through Web Audio, scripted lean, punch and mark logged at 60 Hz, log posted and analysed
  (`GUNKATA_BROWSER_TEST=1 python3 -m unittest tests.test_motion_browser`).

Tap mode at the desk: the tap logic under Node (press, hold over 0.3 s, a press closed by the end of its pass,
replacing a range, loop agreement, calibration on a known lag) with the page's merge and the analyser's merge
compared on the same log; the analyser on synthetic taps with a known 45 ms lag (`tests/test_tap_moments.py`:
calibration, replaced passes, loops, agreement across takes, nearest note and gesture, bars, the clip with words);
and the real page in headless Chrome driven by key events: taps, a big one, a held one, a change, a jump back that
replaced the first stretch, the log saved and merged (`GUNKATA_BROWSER_TEST=1 python3 -m unittest
tests.test_motion_browser`). In practice, tap mode on the laptop is the one part used by a person: one player tapped
four songs that way, and their taps fed the body scores of the levels built since (within about 15 ms of the measured
stresses on average). Recording in VR, and tap mode in the headset browser, have never been tried in a headset.

Not verified without a headset; the likely failure points:

- **Entering VR at all**: the WebXR render path (layer, views, the text panel texture) has never run. A shader or
  framebuffer mistake shows as a black or frozen view.
- **Audio in the session**: whether the Quest browser keeps playing Web Audio once the immersive session starts, and
  whether the click on "Enter VR" counts as the gesture that unlocks audio (the page resumes the context inside that
  click, before requesting the session).
- **`getOutputTimestamp` and `outputLatency` on the Quest browser**: whether they are implemented and honest. If not,
  the fallback is used and the offset must be measured (the click-track take above).
- **Controller mapping**: the page assumes the xr-standard order for Touch controllers (0 trigger, 1 squeeze,
  3 thumbstick, 4 A/X, 5 B/Y). If a button does nothing, that mapping is wrong for this browser.
- **Hand tracking** instead of controllers gives no gamepad: no marks, and hand poses only if a grip space is offered.
- **The frame rate** the browser gives an immersive page (72, 90 or 120 Hz) and whether long sessions drop frames.
- **The upload** of a several-megabyte log at the end, over adb reverse; **Download** is the fallback.
- **`adb reverse` over wireless adb** (route b) on this headset.
- **The analyser's thresholds** on a real body.
- **Tap mode in the flat headset browser**: whether pointer events on the pads come with useful time stamps, and
  whether the controllers are visible to `navigator.getGamepads()` there (if not, only the pads work).
- **Calibration in VR** (thumbstick press while paused) and the room flash.

## Sources (public documentation)

- Meta, "Debug Browser Content" (browser remote debugging): `adb reverse` for a local port, then open `localhost` in
  Browser. https://developers.meta.com/horizon/documentation/web/browser-remote-debugging/
- Meta, "WebXR first steps": reaching a development server by IP or ADB port forwarding; the certificate warning.
  https://developers.meta.com/horizon/documentation/web/webxr-first-steps
- Meta, "Porting from WebVR to WebXR": Browser allows WebXR on localhost without SSL for development.
  https://developer.oculus.com/documentation/web/port-vr-xr
- Meta, Quest Developer Hub and Browser: ADB over Wi-Fi.
  https://developers.meta.com/horizon/documentation/web/browser-mqdh/
- MDN, "WebXR permissions and security": secure context requirement.
  https://developer.mozilla.org/en-US/docs/Web/API/WebXR_Device_API/Permissions_and_security
- NVIDIA CloudXR client setup (third party): the `chrome://flags` insecure-origin route on Quest Browser.
  https://docs.nvidia.com/cloudxr-sdk/latest/usr_guide/cloudxr_js/client_setup.html
