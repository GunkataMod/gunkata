const $ = (id) => document.getElementById(id);
const player = $("audio");
const form = $("settings");
const chart = $("chart");
const context = chart.getContext("2d");
const profiles = {
  cardio: "Steady mix of ducks and sidesteps.",
  intervals: "Alternate active sections and recovery.",
  legs: "More ducks, with sidesteps for variety.",
};
const colors = {
  ink: "#17182b", stripe: "#1a1c30", line: "#33354d", text: "#b5bbd2",
  target: "#ada8ff", duck: "#dbef80", step: "#ffaf8d",
  phase: "#262a48", recovery: "#224044", playhead: "#f1f2fd",
};

let track = { id: null, duration: 32, waveform: [], note: "Original demo track" };
let audioUrl;
let seed = 0;
let draft;
let revision = 0;
let refreshTimer;
let loadingAudio = false;
let exporting = false;
let animation;

function timecode(seconds) {
  const whole = Math.floor(seconds || 0);
  return Math.floor(whole / 60) + ":" + String(whole % 60).padStart(2, "0");
}

function message(text, error = false) {
  $("status").textContent = text;
  $("status").classList.toggle("error", error);
}

async function request(path, body, isFile = false) {
  const response = await fetch(path, {
    method: "POST",
    headers: { "Content-Type": isFile ? "application/octet-stream" : "application/json" },
    body: isFile ? body : JSON.stringify(body),
  });
  const type = response.headers.get("Content-Type") || "";
  if (type.includes("application/zip") && response.ok) return response.blob();
  const data = await response.json();
  if (!response.ok) throw new Error(data.error || "Gunkata could not finish that request.");
  return data;
}

function settings() {
  return {
    duration: track.duration,
    bpm: $("bpm").valueAsNumber,
    offset: $("offset").valueAsNumber,
    density: $("density").valueAsNumber,
    profile: form.elements.profile.value,
    seed,
  };
}

function exportState() {
  $("export").disabled = !draft || loadingAudio || exporting || !form.checkValidity();
}

function refreshDraft(keepMessage = false) {
  const requestRevision = ++revision;
  clearTimeout(refreshTimer);
  draft = null;
  exportState();
  $("density-value").value = $("density").valueAsNumber.toFixed(2) + "×";
  $("profile-help").textContent = profiles[form.elements.profile.value];
  if (loadingAudio) return;
  const inputs = settings();
  if (!Number.isFinite(inputs.bpm) || inputs.bpm < 45 || inputs.bpm > 240 ||
      !Number.isFinite(inputs.offset) || inputs.offset < 0 || inputs.offset >= 60 / inputs.bpm) {
    render();
    message("Enter a BPM from 45 to 240 and a first beat shorter than one beat.", true);
    return;
  }
  refreshTimer = setTimeout(async () => {
    try {
      const result = await request("/api/plan", inputs);
      if (revision !== requestRevision) return;
      draft = result;
      render();
      if (!keepMessage && !exporting) message(track.note);
    } catch (error) {
      if (revision === requestRevision) message(error.message, true);
    } finally {
      exportState();
    }
  }, 95);
}

function visibleRange() {
  const duration = track.duration;
  const span = $("zoom").value === "20" ? Math.min(20, duration) : duration;
  const start = Math.min(duration - span, Math.floor(player.currentTime / span) * span);
  return [Math.max(0, start), span];
}

function draw() {
  const width = chart.clientWidth;
  const height = chart.clientHeight;
  if (!width || !height) return;
  const pixelRatio = Math.min(window.devicePixelRatio || 1, 2);
  if (chart.width !== Math.round(width * pixelRatio) ||
      chart.height !== Math.round(height * pixelRatio)) {
    chart.width = Math.round(width * pixelRatio);
    chart.height = Math.round(height * pixelRatio);
  }
  context.setTransform(pixelRatio, 0, 0, pixelRatio, 0, 0);
  const [start, span] = visibleRange();
  const end = start + span;
  const x = (time) => (time - start) / span * width;

  context.fillStyle = colors.ink;
  context.fillRect(0, 0, width, height);
  context.fillStyle = colors.stripe;
  context.fillRect(0, 113, width, 32);
  context.fillRect(0, 177, width, 32);
  context.fillStyle = colors.line;
  for (const y of [24, 81, 113, 145, 177, 209]) context.fillRect(0, y, width, 1);

  if (track.waveform.length) {
    const sampleSpan = track.duration / track.waveform.length;
    const first = Math.max(0, Math.floor(start / sampleSpan));
    const last = Math.min(track.waveform.length, Math.ceil(end / sampleSpan));
    context.fillStyle = "#7772c3";
    for (let i = first; i < last; i++) {
      const amplitude = Math.max(1, Math.pow(track.waveform[i], 0.65) * 25);
      context.fillRect(x(i * sampleSpan), 52 - amplitude,
        Math.max(1, x(sampleSpan + start) - 1), 2 * amplitude);
    }
  }

  const spacing = span / Math.max(2, Math.floor(width / 77));
  const tick = [1, 2, 4, 5, 10, 15, 30, 60, 120, 180, 300].find(step => step >= spacing) || 300;
  context.font = "10px ui-monospace, monospace";
  for (let t = Math.ceil(start / tick) * tick; t < end; t += tick) {
    context.fillStyle = "#ffffff13";
    context.fillRect(x(t), 20, 1, 189);
    context.fillStyle = colors.text;
    context.fillText(timecode(t), x(t) + 5, 16);
  }

  if (draft) {
    for (const phase of draft.phases) {
      if (phase.end <= start || phase.start >= end) continue;
      const left = Math.max(0, x(phase.start));
      const right = Math.min(width, x(phase.end));
      context.fillStyle = phase.name === "Recovery" || phase.name === "Cooldown"
        ? colors.recovery : colors.phase;
      context.fillRect(left, 210, right - left - 1, 23);
      context.fillStyle = colors.text;
      if (right - left > context.measureText(phase.name).width + 12) {
        context.fillText(phase.name, left + 7, 225);
      }
    }
    for (const event of draft.events) {
      if (event.time < start || event.time > end) continue;
      const pos = x(event.time);
      if (event.kind === "target") {
        const row = { left: 92, center: 97, right: 102 }[event.lane];
        context.fillStyle = colors.target;
        context.beginPath();
        context.arc(pos, row, 3, 0, Math.PI * 2);
        context.fill();
      } else if (event.kind === "duck") {
        context.fillStyle = colors.duck;
        context.fillRect(pos - 3, 124, 6, 10);
      } else {
        const row = event.lane === "left" ? 161 : 193;
        context.fillStyle = colors.step;
        context.beginPath();
        context.moveTo(pos, row - 5);
        context.lineTo(pos + 5, row);
        context.lineTo(pos, row + 5);
        context.lineTo(pos - 5, row);
        context.fill();
      }
    }
  }

  if (player.currentTime >= start && player.currentTime <= end) {
    context.fillStyle = colors.playhead;
    context.fillRect(Math.min(width - 1, x(player.currentTime)), 19, 1, 190);
  }
}

function render() {
  $("targets").textContent = draft?.counts.target ?? "–";
  $("ducks").textContent = draft?.counts.duck ?? "–";
  $("steps").textContent = draft?.counts.sidestep ?? "–";
  $("recovery").textContent = draft
    ? Math.round(draft.phases.filter(phase => ["Recovery", "Cooldown"].includes(phase.name))
      .reduce((total, phase) => total + phase.end - phase.start, 0)) + "s"
    : "–";
  draw();
}

function syncTransport() {
  $("elapsed").textContent = timecode(player.currentTime);
  $("seek").value = player.currentTime;
  draw();
}

function playing() {
  syncTransport();
  animation = requestAnimationFrame(playing);
}

$("transport").addEventListener("click", async () => {
  if (!player.paused) {
    player.pause();
    return;
  }
  try {
    await player.play();
  } catch {
    message("This browser could not play the selected audio format.", true);
  }
});
player.addEventListener("play", () => {
  if (animation !== undefined) cancelAnimationFrame(animation);
  $("transport").setAttribute("aria-label", "Pause track");
  playing();
});
player.addEventListener("pause", () => {
  if (animation !== undefined) cancelAnimationFrame(animation);
  animation = undefined;
  $("transport").setAttribute("aria-label", "Play track");
  syncTransport();
});
player.addEventListener("seeked", syncTransport);
player.addEventListener("loadedmetadata", syncTransport);
$("seek").addEventListener("input", () => {
  player.currentTime = $("seek").valueAsNumber;
  syncTransport();
});
chart.addEventListener("click", event => {
  const [start, span] = visibleRange();
  player.currentTime = start + span * event.offsetX / chart.clientWidth;
  syncTransport();
});
$("zoom").addEventListener("change", draw);
new ResizeObserver(draw).observe(chart);

form.addEventListener("submit", event => event.preventDefault());
form.addEventListener("input", event => {
  if (event.target.id === "title") exportState();
  else refreshDraft();
});
$("variation").addEventListener("click", () => {
  seed = crypto.getRandomValues(new Uint32Array(1))[0];
  refreshDraft();
});

$("audio-file").addEventListener("change", async event => {
  const [file] = event.target.files;
  event.target.value = "";
  if (!file || loadingAudio || exporting) return;
  loadingAudio = true;
  player.pause();
  ++revision;
  clearTimeout(refreshTimer);
  exportState();
  message("Reading the track and estimating its tempo…");
  try {
    const result = await request("/api/audio", file, true);
    const title = file.name.replace(/\.[^.]+$/, "").slice(0, 72) || "Untitled workout";
    const note = result.confidence === "low" ? "Low confidence tempo. Check the beat grid."
      : "Estimated beat grid. Adjust tempo and first beat if needed.";
    track = { ...result, note };
    $("bpm").value = result.bpm;
    $("offset").value = result.offset;
    $("title").value = title;
    $("track-title").textContent = title;
    $("track-note").textContent = "Your audio file";
    $("track-duration").textContent = timecode(result.duration);
    $("seek").max = result.duration;
    if (audioUrl) URL.revokeObjectURL(audioUrl);
    audioUrl = URL.createObjectURL(file);
    player.src = audioUrl;
    refreshTimer = undefined;
    loadingAudio = false;
    refreshDraft();
  } catch (error) {
    loadingAudio = false;
    message(error.message, true);
    refreshDraft(true);
  }
});

$("export").addEventListener("click", async () => {
  exporting = true;
  exportState();
  message("Encoding audio and packing the scene…");
  try {
    const title = $("title").value.trim();
    const archive = await request("/api/export", { ...settings(), title, audio_id: track.id });
    const link = document.createElement("a");
    link.href = URL.createObjectURL(archive);
    link.download = (title.replace(/[^\p{L}\p{N} -]/gu, "").trim() || "Gunkata Remix") + ".zip";
    link.click();
    setTimeout(() => URL.revokeObjectURL(link.href), 30000);
    message("Remix ZIP saved. Next, test it in Quest 3 Remixes › Local.");
  } catch (error) {
    message(error.message, true);
  } finally {
    exporting = false;
    exportState();
  }
});

for (const tab of ["arrange", "inspect"]) {
  $(tab + "-tab").addEventListener("click", () => {
    for (const panel of ["arrange", "inspect"]) {
      $(panel).hidden = panel !== tab;
      $(panel + "-tab").setAttribute("aria-pressed", String(panel === tab));
    }
    if (tab === "inspect") player.pause();
    else draw();
  });
}

function reportSection(title, body) {
  const section = document.createElement("section");
  const heading = document.createElement("h3");
  heading.textContent = title;
  const content = document.createElement("pre");
  content.textContent = body;
  section.append(heading, content);
  $("report").append(section);
}

$("scene-file").addEventListener("change", async event => {
  const [file] = event.target.files;
  event.target.value = "";
  if (!file) return;
  const id = (event.target.dataset.request = String(Number(event.target.dataset.request || 0) + 1));
  $("inspect-status").textContent = "Reading the scene archive…";
  $("inspect-status").classList.remove("error");
  $("report").replaceChildren();
  try {
    const scene = await request("/api/scene", file, true);
    if (event.target.dataset.request !== id) return;
    $("scene-title").textContent = scene.scene_name || file.name;
    $("inspect-status").textContent = scene.beat_data.length + " beat-data files across " +
      scene.files.length + " archive entries.";
    for (const beat of scene.beat_data) {
      const counts = (entries) => Object.entries(entries).map(([key, value]) => key + " × " + value).join(", ") || "None";
      reportSection(beat.file, [
        beat.targets + " targets · " + beat.obstacles + " obstacles · " + beat.entries + " timed entries",
        "Target types   " + counts(beat.enemy_types),
        "Obstacle types " + counts(beat.obstacle_types),
        "Placements     " + counts(beat.obstacle_placements),
        ...(beat.activity_windows?.length ? ["", "Activity by 30-second window",
          ...beat.activity_windows.map(window => timecode(window.start) + "   " +
            window.targets + " targets · " + window.obstacles + " obstacles")] : []),
      ].join("\n"));
    }
    if (scene.warnings.length) reportSection("Archive notes", scene.warnings.join("\n"));
    reportSection("Files", scene.files.join("\n"));
  } catch (error) {
    if (event.target.dataset.request !== id) return;
    $("scene-title").textContent = "Could not read that Remix";
    $("inspect-status").textContent = error.message;
    $("inspect-status").classList.add("error");
  }
});

async function loadDemoWaveform() {
  try {
    const raw = await (await fetch("/demo.wav")).arrayBuffer();
    // The bundled demo is always a mono PCM WAV with a 44-byte header.
    const view = new DataView(raw);
    const length = (view.byteLength - 44) / 2;
    const size = Math.ceil(length / 320);
    const peaks = [];
    for (let i = 0; i < length; i += size) {
      let peak = 0;
      for (let j = i; j < Math.min(i + size, length); j++) {
        peak = Math.max(peak, Math.abs(view.getInt16(44 + 2 * j, true)));
      }
      peaks.push(peak / 32768);
    }
    if (track.id === null) {
      audioUrl = URL.createObjectURL(new Blob([raw], { type: "audio/wav" }));
      player.src = audioUrl;
      track.waveform = peaks;
      draw();
    }
  } catch {
    // The chart and manual tempo controls are still usable.
  }
}

refreshDraft();
loadDemoWaveform();
