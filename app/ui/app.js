// The window. All decisions are made by the backend (app/core); this file shows them.
(function () {
  'use strict';
  const tauri = window.__TAURI__;
  const invoke = tauri.core.invoke;
  const dialog = tauri.dialog;
  const View = window.View;

  const state = {
    page: 'device',
    overview: null,       // settings and the tools found on this computer
    devices: null,
    serial: '',
    library: null,
    libraryError: null,
    filter: 'all',
    level: null,          // the library entry being looked at
    audio: '',
    audioReport: null,
    job: null,            // { kind, steps, running, result, error }
    images: new Map(),
  };

  // ---------------------------------------------------------------- small DOM helpers

  function h(tag, attributes, ...children) {
    const node = document.createElement(tag);
    for (const [name, value] of Object.entries(attributes || {})) {
      if (name === 'class') node.className = value;
      else if (name.startsWith('on')) node.addEventListener(name.slice(2), value);
      else if (value === true) node.setAttribute(name, '');
      else if (value !== false && value != null) node.setAttribute(name, value);
    }
    for (const child of children.flat()) {
      if (child == null || child === false) continue;
      node.append(child.nodeType ? child : document.createTextNode(String(child)));
    }
    return node;
  }

  const button = (label, onclick, kind, disabled) => h('button', { class: kind || 'plain', onclick, disabled: !!disabled }, label);

  function errorBox(error, extra) {
    const known = error && typeof error === 'object' && error.message;
    return h('div', { class: 'panel error', role: 'alert' },
      h('p', null, h('strong', null, known ? error.message : 'Something went wrong: ' + String(error))),
      known && error.hint ? h('p', null, error.hint) : null, extra || null);
  }

  function toolLine(status) {
    return h('div', { class: 'panel' },
      h('div', { class: 'row spread' }, h('strong', null, status.name),
        h('span', { class: 'status ' + (status.found ? 'ok' : 'bad') }, status.found ? 'Found' : 'Not found')),
      status.found ? h('p', { class: 'mono' }, status.path + '  (' + status.version + ')') : h('p', null, status.problem),
      status.help.length ? h('ol', null, status.help.map((step) => h('li', null, step))) : null);
  }

  function image(path, className) {
    const node = h('img', { class: className || '', alt: '' });
    if (!path) return h('div', { class: 'nocover ' + (className || '') });
    if (state.images.has(path)) node.src = state.images.get(path);
    else invoke('library_image', { path }).then((url) => { state.images.set(path, url); node.src = url; }).catch(() => {});
    return node;
  }

  function page(name) {
    return document.getElementById('page-' + name);
  }

  function show(name) {
    state.page = name;
    for (const tab of document.querySelectorAll('.tab')) tab.classList.toggle('current', tab.dataset.page === name);
    for (const section of document.querySelectorAll('.page')) section.classList.toggle('current', section.id === 'page-' + name);
    ({ setup: loadSetup, device: loadDevices, library: loadLibrary, installed: loadInstalled, modkit: loadModkit, settings: renderSettings })[name]();
  }

  function headset() {
    return state.devices && state.devices.devices.find((device) => device.serial === state.serial);
  }

  function updateChip() {
    const chip = document.getElementById('headset-chip');
    const device = headset();
    chip.textContent = device ? (device.model || device.serial) + (device.game && device.game.installed ? ' · Pistol Whip ' + device.game.version : '') : 'No headset';
    chip.classList.toggle('ok', !!device);
  }

  // ---------------------------------------------------------------- jobs (long operations)

  function jobPanel(kind) {
    const job = state.job;
    if (!job || job.kind !== kind) return null;
    return h('div', { class: 'panel', 'aria-live': 'polite' },
      h('ol', { class: 'steps' }, job.steps.map((step) => h('li', { class: step.state },
        h('div', null, step.label + (step.state === 'skipped' ? ' (already done)' : '')),
        step.detail ? h('div', { class: 'detail-line' }, step.detail) : null))),
      job.running ? h('div', { class: 'row' },
        button(job.cancelling ? 'Stopping after this step…' : 'Cancel', cancelJob, 'plain', job.cancelling),
        h('span', { class: 'muted small' }, 'Cancelling stops before the next step. A copy to the headset that has started is finished first.')) : null,
      job.result ? h('div', { class: 'panel success' }, h('p', null, h('strong', null, job.result.message)),
        job.result.audio ? h('p', { class: 'small muted' }, 'sha256 ' + job.result.audio.sha256) : null) : null,
      job.error ? errorBox(job.error, job.errorActions ? job.errorActions(job.error) : null) : null);
  }

  async function startJob(kind, request, errorActions) {
    state.job = { kind, steps: [], running: true, result: null, error: null, errorActions };
    try {
      const labels = await invoke('start_job', { kind, serial: request && request.saveOnly ? '' : state.serial, request: request || null });
      state.job.steps = labels.map((label) => ({ label, state: '', detail: '' }));
    } catch (error) {
      state.job.running = false;
      state.job.error = error;
    }
    rerender();
  }

  function cancelJob() {
    if (state.job) state.job.cancelling = true;
    invoke('cancel_job');
    rerender();
  }

  tauri.event.listen('job-progress', (event) => {
    if (!state.job || state.job.kind !== event.payload.kind) return;
    View.applyProgress(state.job.steps, event.payload);
    rerender();
  });

  tauri.event.listen('job-finished', (event) => {
    if (!state.job || state.job.kind !== event.payload.kind) return;
    state.job.running = false;
    state.job.cancelling = false;
    state.job.result = event.payload.ok ? event.payload.result : null;
    state.job.error = event.payload.error;
    if (state.job.kind !== 'install') loadModkit();
    else rerender();
  });

  const busy = () => !!(state.job && state.job.running);

  function rerender() {
    ({ setup: renderSetup, device: renderDevices, library: renderLibrary, installed: () => {}, modkit: renderModkit, settings: () => {} })[state.page]();
  }

  // ---------------------------------------------------------------- Device

  async function loadDevices() {
    page('device').replaceChildren(h('h2', null, 'Device'), h('p', { class: 'lead' }, 'Looking for your headset…'));
    try {
      state.devices = await invoke('devices');
      state.serial = View.pickHeadset(state.devices.devices, state.serial);
      state.deviceError = null;
    } catch (error) {
      state.deviceError = error;
    }
    updateChip();
    renderDevices();
  }

  async function chooseAdb() {
    const picked = await dialog.open({ multiple: false, title: 'Choose the adb program' });
    if (!picked) return;
    state.overview.settings.adb_path = picked;
    await invoke('save_settings', { settings: state.overview.settings });
    loadDevices();
  }

  function deviceRow(device) {
    const game = device.game;
    const gameLine = !device.usable ? null
      : device.error ? errorBox(device.error)
      : !game.installed ? h('p', null, h('span', { class: 'status warn' }, 'Pistol Whip is not installed on it.'), ' Install it from the Meta store and start it once.')
      : h('p', null, h('span', { class: 'status ok' }, 'Pistol Whip ' + game.version),
          game.levels_folder ? '' : ' · start the game once so it creates its level folder',
          game.version === state.devices.supported_modkit_version ? '' : ' · the mod kit needs ' + state.devices.supported_modkit_version + '; stock-game levels work');
    return h('div', { class: 'panel' },
      h('div', { class: 'row spread' },
        h('strong', null, (device.model || 'Android device') + (device.is_quest ? '' : ' (not a Quest)')),
        device.usable
          ? (device.serial === state.serial ? h('span', { class: 'status ok' }, 'In use')
            : button('Use this headset', () => {
              state.serial = device.serial;
              state.modkit = null;
              if (state.overview) {
                state.overview.settings.serial = device.serial;
                invoke('save_settings', { settings: state.overview.settings });
              }
              updateChip();
              renderDevices();
            }))
          : h('span', { class: 'status bad' }, device.state)),
      h('p', { class: 'mono muted' }, device.serial),
      device.usable ? gameLine : h('div', null, h('p', null, device.problem), h('p', null, device.fix)));
  }

  function renderDevices() {
    const root = page('device');
    const data = state.devices;
    const parts = [h('h2', null, 'Device'),
      h('p', { class: 'lead' }, 'The app talks to your headset over USB with adb, Google’s Android tool. A copy comes with the app; if this computer already has adb, that one is used.')];
    if (state.deviceError) parts.push(errorBox(state.deviceError));
    if (data) {
      parts.push(h('h3', null, 'adb'), toolLine(data.adb),
        data.adb.found ? h('p', { class: 'small muted' }, data.adb.bundled ? 'This is the copy that came with the app.' : 'This is the adb already installed on this computer.') : null,
        h('div', { class: 'row' }, button('Look again', loadDevices, 'action'), button('Choose adb…', chooseAdb), button('Show the setup guide', () => show('setup'))));
      if (data.adb.found) {
        parts.push(h('h3', null, 'Connected'));
        if (data.devices.length) parts.push(...data.devices.map(deviceRow));
        else parts.push(h('div', { class: 'panel' }, h('p', null, h('strong', null, 'No headset is connected.')),
          h('ol', null, data.help.map((step) => h('li', null, step)))));
      }
    }
    root.replaceChildren(...parts);
  }

  // ---------------------------------------------------------------- Setup (first run)

  async function loadSetup() {
    if (!state.devices) renderSetup();
    try {
      state.devices = await invoke('devices');
      state.serial = View.pickHeadset(state.devices.devices, state.serial);
      state.deviceError = null;
    } catch (error) {
      state.deviceError = error;
    }
    updateChip();
    if (state.page === 'setup') renderSetup();
  }

  async function finishSetup() {
    if (state.overview) {
      state.overview.settings.setup_done = true;
      if (state.serial) state.overview.settings.serial = state.serial;
      try { await invoke('save_settings', { settings: state.overview.settings }); } catch (error) { /* shown again next start */ }
    }
    document.body.classList.remove('first-run');
    show('library');
  }

  function renderSetup() {
    const data = state.devices;
    const steps = View.setupSteps(data, data ? data.supported_modkit_version : '');
    const complete = steps.every((step) => step.state === 'done');
    const word = { done: 'Done', current: 'Do this now', todo: 'Later' };
    page('setup').replaceChildren(
      h('h2', null, 'Set up your headset'),
      h('p', { class: 'lead' }, 'Four steps, once. You need your own copy of Pistol Whip on a Quest and a USB cable that carries data. Nothing else has to be installed.'),
      state.deviceError ? errorBox(state.deviceError) : null,
      data && !data.adb.found ? errorBox({ message: data.adb.problem, hint: 'Download the app again, or install adb yourself:' }, h('ol', null, data.adb.help.map((line) => h('li', null, line)))) : null,
      h('ol', { class: 'steps setup' }, steps.map((step) => h('li', { class: step.state === 'current' ? 'running' : step.state },
        h('div', { class: 'row spread' }, h('strong', null, step.title), h('span', { class: 'status ' + (step.state === 'done' ? 'ok' : step.state === 'current' ? 'warn' : '') }, word[step.state])),
        h('div', { class: 'detail-line' }, step.detail),
        step.link ? h('div', { class: 'detail-line mono' }, step.link) : null))),
      h('div', { class: 'row' },
        button(data ? 'Look again' : 'Looking…', loadSetup, complete ? 'plain' : 'action', !data && !state.deviceError),
        button(complete ? 'Open the library' : 'Skip for now', finishSetup, complete ? 'action' : 'plain')),
      h('p', { class: 'small muted' }, 'You can come back to this guide from the Device page. The app never changes anything on the headset from this page.'));
  }

  // ---------------------------------------------------------------- Library

  async function loadLibrary(force) {
    if (state.library && !force) return renderLibrary();
    page('library').replaceChildren(h('h2', null, 'Library'), h('p', { class: 'lead' }, 'Loading…'));
    try {
      state.library = await invoke('load_library');
      state.libraryError = null;
    } catch (error) {
      state.library = null;
      state.libraryError = error;
    }
    renderLibrary();
  }

  function tags(level) {
    return level.requires.length
      ? level.requires.map((feature) => h('span', { class: 'tag kit', title: feature }, View.featureName(feature)))
      : [h('span', { class: 'tag' }, 'stock game')];
  }

  function openLevel(level) {
    state.level = level;
    state.audio = '';
    state.audioReport = null;
    state.audioError = null;
    if (!busy()) state.job = null;
    renderLibrary();
  }

  async function chooseAudio() {
    const picked = await dialog.open({ multiple: false, title: 'Choose your copy of the song',
      filters: [{ name: 'Audio', extensions: ['mp3', 'ogg', 'flac', 'wav', 'm4a', 'aac', 'opus', 'aiff'] }] });
    if (!picked) return;
    state.audio = picked;
    state.audioReport = null;
    state.audioError = null;
    state.checking = true;
    renderLibrary();
    try {
      state.audioReport = await invoke('check_audio', { slug: state.level.slug, audio: picked });
    } catch (error) {
      state.audioError = error;
    }
    state.checking = false;
    renderLibrary();
  }

  function installRequest(extra) {
    return Object.assign({ slug: state.level.slug, audio: state.audio, serial: state.serial,
      ignore_requirements: false, replace_existing: false }, extra || {});
  }

  function install(extra) {
    startJob('install', installRequest(extra), (error) => {
      if (error.code === 'needs_modkit') {
        return h('div', { class: 'row' }, button('Open the Mod kit page', () => show('modkit'), 'action'),
          button('Install anyway', () => install(Object.assign({}, extra, { ignore_requirements: true }))));
      }
      if (error.code === 'already_installed') {
        return h('div', { class: 'row' }, button('Replace', () => install(Object.assign({}, extra, { replace_existing: true })), 'action'));
      }
      return null;
    });
  }

  async function saveZip() {
    const target = await dialog.save({ title: 'Save the level ZIP', defaultPath: state.level.title + '.zip',
      filters: [{ name: 'ZIP', extensions: ['zip'] }] });
    if (!target) return;
    startJob('install', Object.assign(installRequest({ serial: '', save_to: target }), { saveOnly: true }));
  }

  function levelDetail(level) {
    const counts = level.counts || {};
    const enemies = Object.entries(counts.enemies || {}).map(([name, count]) => name + ' ' + count).join(', ');
    const device = headset();
    const ready = state.audioReport && !busy();
    return [
      h('div', { class: 'row' }, button('← All levels', () => { state.level = null; renderLibrary(); })),
      h('div', { class: 'detail' },
        image(level.cover, 'cover'),
        h('div', null,
          h('h2', null, level.title),
          h('p', { class: 'muted' }, View.songLine(level) + ' · ' + View.clock(level.duration_seconds)
            + (level.tempo_bpm ? ' · ' + level.tempo_bpm + ' BPM' : '') + ' · mapped by ' + (level.mapper || 'unknown')),
          h('p', null, level.description),
          h('p', null, tags(level)),
          level.requires.length
            ? h('p', { class: 'small muted' }, 'Needs a game patched with the mod kit (see the Mod kit page).')
            : h('p', { class: 'small muted' }, 'Plays on the unmodified game.'),
          h('p', { class: 'small muted' }, [enemies && 'Targets: ' + enemies, counts.placed_triangles && counts.placed_triangles.toLocaleString() + ' scenery triangles']
            .filter(Boolean).join(' · ')))),
      h('div', { class: 'frames' }, level.previews.map((path) => image(path))),
      h('h3', null, '1. Your copy of the song'),
      h('p', { class: 'muted' }, 'Levels are shared without music. Choose your own file of ' + (View.songLine(level) || 'the song')
        + ' (' + View.clock(level.duration_seconds) + '). The app checks it is the same recording and lines it up with the chart; your file is not changed.'),
      h('div', { class: 'row' }, button(state.audio ? 'Choose another file…' : 'Choose audio file…', chooseAudio, state.audio ? 'plain' : 'action', busy() || state.checking),
        h('span', { class: 'mono muted' }, state.audio)),
      state.checking ? h('p', null, 'Listening to it…') : null,
      state.audioReport ? h('div', { class: 'panel success' }, h('p', null, h('strong', null, 'It matches. '), View.audioSummary(state.audioReport))) : null,
      state.audioError ? errorBox(state.audioError) : null,
      h('h3', null, '2. Install'),
      h('p', { class: 'small muted' }, View.sequencesNote(level)),
      device ? h('p', { class: 'muted' }, 'To ' + (device.model || device.serial) + '. The game is closed on the headset before copying.')
        : h('p', null, 'No headset is selected. ', button('Open the Device page', () => show('device'))),
      h('div', { class: 'row' }, button('Install on headset', () => install(), 'action', !ready || !device),
        button('Save as ZIP…', saveZip, 'plain', !ready)),
      jobPanel('install'),
    ];
  }

  function renderLibrary() {
    const root = page('library');
    if (state.level) return root.replaceChildren(...levelDetail(state.level));
    const parts = [h('div', { class: 'row spread' }, h('h2', null, 'Library'), button('Reload', () => { state.images.clear(); loadLibrary(true); }))];
    if (state.libraryError && state.libraryError.code === 'no_library') {
      // Not an error: no public library address is built into this version yet, and the user has not chosen a folder.
      parts.push(h('div', { class: 'panel' },
        h('p', null, h('strong', null, 'There is no public level library yet.')),
        h('p', null, 'When one opens, it will appear here without you doing anything. Until then the app works with a folder of shared levels on this computer, or with the address of a library someone gave you.'),
        h('div', { class: 'row' }, button('Choose a folder or address…', () => show('settings'), 'action'))));
    } else if (state.libraryError) {
      parts.push(errorBox(state.libraryError, h('div', { class: 'row' }, button('Open Settings', () => show('settings'), 'action'))));
    } else if (state.library) {
      const levels = View.filterLevels(state.library.levels, state.filter);
      parts.push(h('p', { class: 'lead' }, (state.library.title || 'Levels') + ' · ' + state.library.levels.length + ' levels, shared without audio and without game data.'),
        h('div', { class: 'row filters' }, [['all', 'All'], ['stock', 'Stock game'], ['kit', 'Needs mod kit']].map(([value, label]) =>
          h('button', { class: 'plain' + (state.filter === value ? ' current' : ''), 'aria-pressed': String(state.filter === value),
            onclick: () => { state.filter = value; renderLibrary(); } }, label))),
        levels.length ? h('div', { class: 'grid' }, levels.map((level) => h('button', { class: 'card', onclick: () => openLevel(level) },
          image(level.cover),
          h('div', { class: 'body' }, h('div', { class: 'title' }, level.title),
            h('div', { class: 'muted small' }, View.songLine(level) + ' · ' + View.clock(level.duration_seconds)),
            h('div', null, tags(level))))))
          : h('p', { class: 'muted' }, 'No levels match this filter.'));
    }
    root.replaceChildren(...parts);
  }

  // ---------------------------------------------------------------- Installed

  async function loadInstalled() {
    const root = page('installed');
    const head = [h('div', { class: 'row spread' }, h('h2', null, 'Installed'), button('Refresh', loadInstalled)),
      h('p', { class: 'lead' }, 'Custom levels in the game’s folder on the headset.')];
    if (!state.serial) {
      return root.replaceChildren(...head, h('div', { class: 'panel' }, h('p', null, 'No headset is selected. '), button('Open the Device page', () => show('device'), 'action')));
    }
    root.replaceChildren(...head, h('p', null, 'Reading the headset…'));
    let levels;
    try {
      levels = await invoke('installed', { serial: state.serial });
    } catch (error) {
      return root.replaceChildren(...head, errorBox(error));
    }
    const notice = h('div');
    const remove = async (level) => {
      const sure = await dialog.confirm('Remove "' + (level.title || level.name) + '" from the headset?\n\nPistol Whip is closed first. Scores for this level kept by the game may be lost.',
        { title: 'Remove level', kind: 'warning' });
      if (!sure) return;
      try {
        await invoke('remove_installed', { serial: state.serial, name: level.name, location: level.location });
        loadInstalled();
      } catch (error) {
        notice.replaceChildren(errorBox(error));
      }
    };
    const rows = levels.map((level) => h('tr', null,
      h('td', null, h('div', null, h('strong', null, level.title || level.name)), h('div', { class: 'mono muted' }, level.name)),
      h('td', null, level.location === 'mix' ? 'Imported' : 'Waiting for the game’s next start'),
      h('td', null, level.requires.length ? level.requires.map((feature) => h('span', { class: 'tag kit' }, View.featureName(feature))) : ''),
      h('td', null, button('Remove', () => remove(level), 'danger'))));
    root.replaceChildren(...head, notice, levels.length
      ? h('table', null, h('thead', null, h('tr', null, h('th', null, 'Level'), h('th', null, 'State'), h('th', null, 'Needs'), h('th', null, ''))), h('tbody', null, rows))
      : h('p', { class: 'muted' }, 'No custom levels on this headset yet.'));
  }

  // ---------------------------------------------------------------- Mod kit

  async function loadModkit() {
    if (!state.modkit) page('modkit').replaceChildren(h('h2', null, 'Mod kit'), h('p', { class: 'lead' }, 'Checking the game file on the headset. The first check takes a few seconds…'));
    state.modkitError = null;
    if (state.serial) {
      try {
        state.modkit = await invoke('modkit_status', { serial: state.serial });
      } catch (error) {
        state.modkit = null;
        state.modkitError = error;
      }
    } else {
      state.modkit = null;
    }
    if (state.page === 'modkit') renderModkit();
  }

  async function confirmPatch() {
    const sure = await dialog.confirm(
      'This replaces the game’s data file on your headset with a patched copy made on this computer from your own file.\n\n'
      + 'Your original is saved on this computer first and is never deleted by the app. "Restore original" puts it back.\n\n'
      + 'The patch is unofficial. Pistol Whip is closed on the headset during the copy (about a minute).', { title: 'Patch my game', kind: 'warning' });
    if (sure) startJob('patch');
  }

  async function confirmRestore() {
    const sure = await dialog.confirm('Copy your original game file back to the headset? Levels that need the mod kit will stop working until you patch again.',
      { title: 'Restore original', kind: 'warning' });
    if (sure) startJob('restore');
  }

  function renderModkit() {
    const root = page('modkit');
    const parts = [h('h2', null, 'Mod kit'),
      h('p', { class: 'lead' }, 'Some levels use things the game does not ship: hidden obstacles, extra prop colours, new enemy sets. The mod kit adds them to your own copy of the game. Nothing of the game is downloaded or shared: the patch is built on this computer from the file on your headset.')];
    const status = state.modkit;
    if (!state.serial) {
      parts.push(h('div', { class: 'panel' }, h('p', null, 'No headset is selected.'), button('Open the Device page', () => show('device'), 'action')));
    } else if (state.modkitError) {
      parts.push(errorBox(state.modkitError), button('Check again', loadModkit));
    } else if (status) {
      const kind = status.file.kind;
      const word = { stock: 'Stock (original game file)', patched: 'Patched', unknown: 'Unknown file', missing: 'Game file missing' }[kind];
      parts.push(h('div', { class: 'panel' },
        h('div', { class: 'row spread' }, h('strong', null, 'Your game'),
          h('span', { class: 'status ' + (kind === 'patched' ? 'ok' : kind === 'stock' ? '' : 'warn') }, word)),
        h('p', null, 'Pistol Whip ' + status.game.version + (status.version_supported ? '' : ' — the mod kit only supports ' + status.supported_version)),
        h('p', null, status.file.label + (status.file.features.length ? ': ' + status.file.features.map(View.featureName).join(', ') : '')),
        status.file.sha256 ? h('p', { class: 'mono muted' }, 'sha256 ' + status.file.sha256) : null,
        kind === 'unknown' ? h('p', null, 'The app does not recognise this file, so it will not use it as a backup. If you patched the game with another tool, restore it with that tool or reinstall Pistol Whip.') : null),
        h('div', { class: 'panel' },
          h('div', { class: 'row spread' }, h('strong', null, 'Backup of your original'),
            h('span', { class: 'status ' + (status.backup_present ? 'ok' : '') }, status.backup_present ? 'On this computer' : 'Not made yet')),
          h('p', { class: 'mono muted' }, status.backup_path),
          h('p', { class: 'small muted' }, 'About 1.5 GB. The app never deletes or overwrites it.')),
        h('div', { class: 'panel' },
          h('div', { class: 'row spread' }, h('strong', null, 'Patcher'),
            h('span', { class: 'status ' + (status.patcher_found ? 'ok' : 'bad') }, status.patcher_found ? 'Ready' : 'Not available')),
          status.patcher_found ? h('p', { class: 'small muted' }, 'Mod kit ' + status.patcher_version + ', built into the app. Nothing else needs installing.')
            : h('p', null, status.patcher_problem + ' Download the app again.'),
          h('p', { class: 'small muted' }, 'A build adds: ' + status.kit_features.map(View.featureName).join(', ')
            + ', themed shots and deaths for the new enemies, and '
            + (status.gun_entry ? 'the Boltgun as its own gun (experimental, set on the Settings page).' : 'a boltgun look and sound for the default pistol.')),
          h('p', { class: 'small muted' }, 'Needs about 5 GB free on this computer while it runs.')));
      if (!status.version_supported) {
        parts.push(h('div', { class: 'panel error' }, h('p', null, h('strong', null, 'This game version cannot be patched.')),
          h('p', null, 'The mod kit is made for Pistol Whip ' + status.supported_version + ' and refuses any other version. Stock-game levels still work.')));
      }
      parts.push(h('div', { class: 'row' },
        button(kind === 'patched' ? 'Patch again' : 'Patch my game', confirmPatch, 'action', busy() || !status.version_supported || !status.patcher_found),
        button('Restore original', confirmRestore, 'plain', busy() || !status.version_supported || !status.backup_present),
        button('Check again', loadModkit, 'plain', busy())),
        busy() && state.job.kind === 'install' ? h('p', null, 'A level is still being installed (Library page). Wait for it to finish, or cancel it there.') : null,
        h('p', { class: 'small muted' }, 'Each step is shown as it runs. If one fails or you cancel, run it again: finished steps are not repeated.'));
    }
    parts.push(jobPanel('patch'), jobPanel('restore'));
    root.replaceChildren(...parts.filter(Boolean));
  }

  // ---------------------------------------------------------------- Settings

  function renderSettings() {
    const root = page('settings');
    const settings = state.overview.settings;
    const notice = h('div');
    const field = (key, label, help, pick) => {
      const input = h('input', { type: 'text', id: 'setting-' + key, value: settings[key] || '', spellcheck: 'false' });
      input.addEventListener('input', () => { settings[key] = input.value; });
      const browse = pick ? button('Browse…', async () => {
        const picked = await dialog.open(pick);
        if (picked) { input.value = picked; settings[key] = picked; }
      }) : null;
      return [h('label', { for: 'setting-' + key }, label), h('p', { class: 'small muted' }, help), h('div', { class: 'row' }, input, browse)];
    };
    const offset = h('input', { type: 'number', id: 'setting-offset', min: '0', max: '60', step: '0.5', value: String(settings.max_offset_seconds) });
    offset.addEventListener('input', () => { settings.max_offset_seconds = Number(offset.value) || 0; });
    const gun = h('input', { type: 'checkbox', id: 'setting-gun', checked: !!settings.modkit_gun_entry });
    gun.addEventListener('change', () => { settings.modkit_gun_entry = gun.checked; });
    const save = async () => {
      try {
        await invoke('save_settings', { settings });
        state.overview = await invoke('overview');
        state.library = null;
        state.images.clear();
        notice.replaceChildren(h('div', { class: 'panel success' }, h('p', null, h('strong', null, 'Saved.'))));
      } catch (error) {
        notice.replaceChildren(errorBox(error));
      }
    };
    root.replaceChildren(
      h('h2', null, 'Settings'),
      h('p', { class: 'lead' }, 'The app sends nothing anywhere. The only address it ever contacts is the level library.'),
      ...field('index_source', 'Level library', 'A folder of packed levels on this computer, or the web address of an index.json. Empty: '
        + (state.overview.public_library ? 'the public library.' : 'the public library, once there is one (none yet).'), { directory: true, title: 'Choose the library folder' }),
      ...field('adb_path', 'adb', 'Leave empty to use the adb on this computer, or the copy inside the app.', { multiple: false, title: 'Choose the adb program' }),
      h('label', { for: 'setting-offset' }, 'Largest start difference (seconds)'),
      h('p', { class: 'small muted' }, 'If the music in your file starts earlier or later than in the charted recording by up to this much, the app trims or pads it. Beyond it the app asks you to look first.'),
      offset,
      h('label', { for: 'setting-gun' }, gun, ' Mod kit: add the Boltgun as its own gun (experimental)'),
      h('p', { class: 'small muted' }, 'Off: the default pistol gets the boltgun look and sound. On: the default pistol stays as it is and a Boltgun is added to the gun case. The second way has not been played in a headset yet. Changing this takes effect the next time you patch.'),
      h('p', null, ''),
      h('div', { class: 'row' }, button('Save', save, 'action')),
      notice,
      h('h3', null, 'Where the app keeps its files'),
      h('p', { class: 'mono muted' }, state.overview.data_dir),
      h('p', { class: 'small muted' }, 'Settings, downloaded levels, built ZIPs, under sequences/ the enemy movements read from your own game, and under modkit/ the backup of your game file. Version ' + state.overview.version + '.'));
  }

  // ---------------------------------------------------------------- start

  async function start() {
    for (const tab of document.querySelectorAll('.tab')) tab.addEventListener('click', () => show(tab.dataset.page));
    try {
      state.overview = await invoke('overview');
      state.serial = state.overview.settings.serial || '';
    } catch (error) {
      page('device').replaceChildren(errorBox(error));
    }
    const firstRun = !!state.overview && !state.overview.settings.setup_done;
    document.body.classList.toggle('first-run', firstRun);
    show(firstRun ? 'setup' : 'library');
    if (firstRun) return;                      // the guide looks for the headset itself
    // Find the headset in the background, so every page knows it without a visit to the Device page.
    invoke('devices').then((found) => {
      if (state.devices) return;
      state.devices = found;
      state.serial = View.pickHeadset(found.devices, state.serial);
      updateChip();
      if (state.page === 'modkit') loadModkit();
      else if (state.page !== 'settings' && state.page !== 'installed') rerender();
      else if (state.page === 'installed') loadInstalled();
    }).catch(() => {});

  }

  start();
})();
